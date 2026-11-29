"""Embeddings: text -> vector of numbers, so "similar meaning" = "close vectors".

FastEmbedEmbedder: a real open-source model (BAAI/bge-small-en-v1.5, 384 dims) that runs
locally on CPU via ONNX. First use downloads ~70 MB.
HashEmbedder: feature hashing of words. No model, no download, deterministic. It only
matches shared words (lexical), not meaning, so use it for tests/offline only.
"""
import hashlib
import math
import re
from typing import Protocol


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashEmbedder:
    name = "hash"
    dim = 512

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                if len(w) < 3:
                    continue
                h = int(hashlib.md5(w.encode()).hexdigest(), 16)
                v[h % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out


class FastEmbedEmbedder:
    name = "bge-small"
    dim = 384

    def __init__(self, model: str = "BAAI/bge-small-en-v1.5"):
        from fastembed import TextEmbedding  # imported lazily: heavy

        self.model = TextEmbedding(model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self.model.embed(texts)]


def get_embedder(name: str) -> Embedder:
    return FastEmbedEmbedder() if name == "fastembed" else HashEmbedder()
