"""Split policy documents into chunks.

Why chunk? An embedding represents ONE idea well. A whole 5-page policy as one vector
is blurry; one section per vector lets search find the exact rule. We split on markdown
headings first (keeps a rule together), then by size with overlap for long sections.
"""
import re
from pathlib import Path

from pydantic import BaseModel


class Chunk(BaseModel):
    chunk_id: str
    tenant_id: str = "global"  # "global" = shared policy, else visible to one tenant only
    doc_id: str
    doc_title: str
    section: str
    text: str


def chunk_markdown(doc_id: str, md: str, max_chars: int = 1200, overlap: int = 150,
                   tenant_id: str = "global") -> list[Chunk]:
    title_match = re.search(r"^# (.+)$", md, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else doc_id
    parts = re.split(r"^## ", md, flags=re.MULTILINE)
    chunks: list[Chunk] = []
    for part in parts[1:] if len(parts) > 1 else parts:
        section, _, body = part.partition("\n")
        body = body.strip()
        start = 0
        while start < len(body):
            piece = body[start:start + max_chars]
            n = len(chunks)
            prefix = "" if tenant_id == "global" else f"{tenant_id}/"
            chunks.append(Chunk(chunk_id=f"{prefix}{doc_id}#{n}", doc_id=doc_id, tenant_id=tenant_id,
                                doc_title=title,
                                section=section.strip(), text=piece))
            if start + max_chars >= len(body):
                break
            start += max_chars - overlap
    return chunks


def load_policy_dir(folder: str | Path, tenant_id: str = "global") -> list[Chunk]:
    out: list[Chunk] = []
    for path in sorted(Path(folder).glob("*.md")):
        out.extend(chunk_markdown(path.stem, path.read_text(encoding="utf-8"), tenant_id=tenant_id))
    return out


def load_all_policies() -> list[Chunk]:
    """Global policies + every tenant's own policies (configs/tenants/<t>/policies)."""
    chunks = load_policy_dir("data/policies")
    for d in sorted(Path("configs/tenants").glob("*/policies")):
        chunks.extend(load_policy_dir(d, tenant_id=d.parent.name))
    return chunks
