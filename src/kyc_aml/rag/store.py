"""Vector store on Qdrant (open-source vector database).

    index:   chunk text --embed--> vector --upsert--> Qdrant (vector + payload)
    search:  question  --embed--> vector --nearest neighbours (cosine)--> top-k chunks

The payload keeps the chunk text and metadata, so a search hit can be cited.
Payload filters (e.g. doc_id, later tenant_id) narrow the search before ranking.
"""
import uuid

from pydantic import BaseModel
from qdrant_client import QdrantClient, models

from kyc_aml.config import settings
from kyc_aml.rag.chunking import Chunk
from kyc_aml.rag.embeddings import Embedder, get_embedder


class Hit(BaseModel):
    chunk: Chunk
    score: float


class PolicyStore:
    def __init__(self, client: QdrantClient, embedder: Embedder, prefix: str = "policies"):
        self.client = client
        self.embedder = embedder
        # One collection per embedder: vectors from different models are not comparable
        self.collection = f"{prefix}_{embedder.name}"

    def ensure_collection(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(size=self.embedder.dim,
                                                   distance=models.Distance.COSINE),
            )

    def index(self, chunks: list[Chunk]) -> int:
        self.ensure_collection()
        vectors = self.embedder.embed([f"{c.doc_title}. {c.section}. {c.text}" for c in chunks])
        points = [
            models.PointStruct(
                # deterministic id: re-indexing the same chunk overwrites it, no duplicates
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, c.chunk_id)),
                vector=v,
                payload=c.model_dump(),
            )
            for c, v in zip(chunks, vectors, strict=True)
        ]
        self.client.upsert(self.collection, points=points)
        return len(points)

    def search(self, query: str, k: int = 4, doc_id: str | None = None,
               tenant_id: str | None = None) -> list[Hit]:
        """tenant_id given -> only that tenant's policies + global ones (tenant isolation)."""
        self.ensure_collection()
        must = []
        if doc_id:
            must.append(models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id)))
        if tenant_id:
            must.append(models.FieldCondition(
                key="tenant_id", match=models.MatchAny(any=[tenant_id, "global"])))
        flt = models.Filter(must=must) if must else None
        res = self.client.query_points(
            self.collection, query=self.embedder.embed([query])[0], limit=k, query_filter=flt,
        )
        return [Hit(chunk=Chunk(**p.payload), score=p.score) for p in res.points]


_store: PolicyStore | None = None


def get_store() -> PolicyStore:
    """One shared store per process (embedded Qdrant allows a single client per folder)."""
    global _store
    if _store is None:
        client = (QdrantClient(url=settings.qdrant_url) if settings.qdrant_url
                  else QdrantClient(path=settings.qdrant_path))
        _store = PolicyStore(client, get_embedder(settings.embedder))
    return _store
