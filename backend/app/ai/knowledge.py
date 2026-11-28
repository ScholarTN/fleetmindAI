"""
Company knowledge base with BM25 retrieval.

Documents (Markdown, text or PDF) are split into heading-aware chunks and
indexed in memory. BM25 is fast, dependency-free and transparent — ideal for
policy/regulation lookups where exact terms ("30-minute break", "34-hour
restart") matter. Uploaded files are persisted to UPLOAD_DIR and re-indexed.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import settings
from app.core.logging import logger

STOPWORDS = set(
    "a an and are as at be by for from has have how i if in into is it its of on or our should that the their "
    "then there these this to was what when where which who why will with you your can do does my me we".split()
)
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


@dataclass
class Chunk:
    id: str
    source: str
    title: str
    text: str
    tokens: list[str] = field(default_factory=list)


def _split_markdown(source: str, text: str, max_chars: int = 1200) -> list[Chunk]:
    chunks: list[Chunk] = []
    doc_title = source
    current_title, buffer = source, []

    def flush():
        body = "\n".join(buffer).strip()
        if not body:
            return
        for i in range(0, len(body), max_chars):
            part = body[i:i + max_chars]
            title = current_title if current_title != doc_title else doc_title
            chunks.append(Chunk(f"{source}#{len(chunks)}", source, title, part))

    for line in text.splitlines():
        m = re.match(r"^(#{1,3})\s+(.*)", line)
        if m:
            flush()
            buffer = []
            if m.group(1) == "#":
                doc_title = m.group(2).strip()
                current_title = doc_title
            else:
                current_title = f"{doc_title} › {m.group(2).strip()}"
        else:
            buffer.append(line)
    flush()
    return chunks


def _read_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


class KnowledgeBase:
    k1, b = 1.5, 0.75

    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self.df: Counter = Counter()
        self.avg_len = 0.0
        self.documents: dict[str, dict] = {}
        self._loaded = False

    def directories(self) -> list[Path]:
        base = Path(__file__).resolve().parents[2]
        dirs = [Path(settings.KNOWLEDGE_DIR), Path(settings.UPLOAD_DIR) / "knowledge"]
        return [d if d.is_absolute() else base / d for d in dirs]

    def load(self) -> None:
        self.chunks, self.documents = [], {}
        for directory in self.directories():
            if not directory.exists():
                continue
            for path in sorted(directory.iterdir()):
                if path.suffix.lower() not in (".md", ".txt", ".pdf"):
                    continue
                try:
                    self.add_document(path.name, _read_file(path), reindex=False,
                                      uploaded="uploads" in path.parts)
                except Exception as exc:  # pragma: no cover
                    logger.warning("Could not index %s: %s", path, exc)
        self._reindex()
        self._loaded = True
        logger.info("Knowledge base: %d documents, %d chunks", len(self.documents), len(self.chunks))

    def add_document(self, name: str, text: str, reindex: bool = True, uploaded: bool = True) -> int:
        self.chunks = [c for c in self.chunks if c.source != name]
        new = _split_markdown(name, text)
        for c in new:
            c.tokens = tokenize(f"{c.title} {c.title} {c.text}")  # title terms weigh double
        self.chunks.extend(new)
        title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), name)
        self.documents[name] = {"name": name, "title": title, "chunks": len(new),
                                "characters": len(text), "uploaded": uploaded}
        if reindex:
            self._reindex()
        return len(new)

    def _reindex(self) -> None:
        self.df = Counter()
        for c in self.chunks:
            self.df.update(set(c.tokens))
        self.avg_len = sum(len(c.tokens) for c in self.chunks) / len(self.chunks) if self.chunks else 0

    def search(self, query: str, k: int = 4) -> list[dict]:
        if not self._loaded:
            self.load()
        q = tokenize(query)
        if not q or not self.chunks:
            return []
        n = len(self.chunks)
        scored = []
        for c in self.chunks:
            tf = Counter(c.tokens)
            score = 0.0
            for term in q:
                if term not in tf:
                    continue
                idf = math.log(1 + (n - self.df[term] + 0.5) / (self.df[term] + 0.5))
                denom = tf[term] + self.k1 * (1 - self.b + self.b * len(c.tokens) / (self.avg_len or 1))
                score += idf * tf[term] * (self.k1 + 1) / denom
            if score > 0:
                scored.append((score, c))
        scored.sort(key=lambda x: -x[0])
        return [{"title": c.title, "source": c.source, "text": c.text.strip(), "score": round(s, 3)}
                for s, c in scored[:k]]

    def list_documents(self) -> list[dict]:
        if not self._loaded:
            self.load()
        return sorted(self.documents.values(), key=lambda d: d["title"])


knowledge_base = KnowledgeBase()
