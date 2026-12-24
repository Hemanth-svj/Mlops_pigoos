"""TF-IDF / Cosine similarity retriever over verified agricultural & veterinary RAG docs."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

KB_DIR = Path(__file__).resolve().parent / "knowledge_base"

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "how", "in", "is", "it", "of", "on", "or", "that", "the", "this", "to", "what",
    "when", "where", "which", "who", "why", "with", "can", "do", "does", "should",
    "my", "our", "me", "please", "tell", "about", "pig", "pigs", "swine", "farm",
}

SYNONYM_MAP = {
    "pregnant": "pregnancy gestation",
    "gestation": "pregnancy pregnant farrowing",
    "birth": "farrowing parturition",
    "farrow": "farrowing",
    "piglets": "piglet",
    "babies": "piglet",
    "newborn": "piglet colostrum",
    "heat": "estrus breeding",
    "mate": "mating breeding",
    "shot": "vaccine vaccination",
    "shots": "vaccine vaccination",
    "immunization": "vaccination vaccine",
    "vaccines": "vaccine vaccination",
    "sick": "disease warning symptoms",
    "ill": "disease warning symptoms",
    "illness": "disease warning symptoms",
    "scours": "diarrhea enteric",
    "cough": "respiratory",
    "sanitation": "biosecurity disinfection cleaning",
    "disinfect": "disinfection cleaning biosecurity",
    "food": "feed feeding nutrition",
    "diet": "feeding nutrition",
    "water": "water drinking",
    "pen": "housing pen environment",
    "barn": "housing environment",
}


@dataclass(frozen=True)
class KnowledgeChunk:
    chunk_id: str
    doc_title: str
    section_title: str
    organization: str
    url: str
    topic: str
    content: str


@dataclass(frozen=True)
class RetrievalHit:
    chunk: KnowledgeChunk
    score: float


def _tokenize(text: str, *, expand_synonyms: bool = False) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    tokens: list[str] = []
    for w in words:
        if len(w) <= 1 or w in STOPWORDS:
            continue
        tokens.append(w)
        if w.endswith("s") and len(w) > 4:
            tokens.append(w[:-1])
        if expand_synonyms and w in SYNONYM_MAP:
            tokens.extend(SYNONYM_MAP[w].split())
    return tokens


class SwineKnowledgeRetriever:
    """In-memory TF-IDF vector store over curated Markdown farming references."""

    def __init__(self, kb_dir: Path | None = None) -> None:
        self.kb_dir = kb_dir or KB_DIR
        self.chunks: list[KnowledgeChunk] = []
        self._doc_freqs: Counter[str] = Counter()
        self._chunk_vectors: list[dict[str, float]] = []
        self._load_and_index()

    def _parse_markdown_file(self, path: Path) -> list[KnowledgeChunk]:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        doc_title = path.stem.replace("_", " ").title()
        organization = "Verified Agricultural Reference"
        url = ""
        topic = path.stem

        sections: list[tuple[str, list[str]]] = []
        cur_sec = "Overview"
        cur_lines: list[str] = []

        for line in lines:
            if line.startswith("# "):
                doc_title = line[2:].strip()
            elif line.startswith("Source-Organization:"):
                organization = line.split(":", 1)[1].strip()
            elif line.startswith("Source-URL:"):
                url = line.split(":", 1)[1].strip()
            elif line.startswith("Topic:"):
                topic = line.split(":", 1)[1].strip()
            elif line.startswith("## "):
                if cur_lines:
                    sections.append((cur_sec, cur_lines))
                cur_sec = line[3:].strip()
                cur_lines = []
            else:
                if line.strip():
                    cur_lines.append(line.strip())

        if cur_lines:
            sections.append((cur_sec, cur_lines))

        parsed: list[KnowledgeChunk] = []
        for idx, (sec_title, body_lines) in enumerate(sections, start=1):
            parsed.append(
                KnowledgeChunk(
                    chunk_id=f"{path.stem}__{idx}",
                    doc_title=doc_title,
                    section_title=sec_title,
                    organization=organization,
                    url=url,
                    topic=topic,
                    content="\n".join(body_lines),
                )
            )
        return parsed

    def _load_and_index(self) -> None:
        if not self.kb_dir.exists():
            return
        for md_file in sorted(self.kb_dir.glob("*.md")):
            self.chunks.extend(self._parse_markdown_file(md_file))

        tokenized_docs: list[list[str]] = []
        for ch in self.chunks:
            combined = f"{ch.doc_title} {ch.section_title} {ch.topic.replace('_', ' ')} {ch.content}"
            toks = _tokenize(combined, expand_synonyms=False)
            tokenized_docs.append(toks)
            for term in set(toks):
                self._doc_freqs[term] += 1

        n_docs = max(1, len(self.chunks))
        self._chunk_vectors = []
        for toks in tokenized_docs:
            tf = Counter(toks)
            vec: dict[str, float] = {}
            norm_sq = 0.0
            for term, count in tf.items():
                idf = math.log((1 + n_docs) / (1 + self._doc_freqs[term])) + 1.0
                weight = (1.0 + math.log(count)) * idf
                vec[term] = weight
                norm_sq += weight * weight
            norm = math.sqrt(norm_sq) or 1.0
            for term in vec:
                vec[term] /= norm
            self._chunk_vectors.append(vec)

    def search(self, query: str, top_k: int = 3, min_score: float = 0.14) -> list[RetrievalHit]:
        if not self.chunks or not query.strip():
            return []

        q_toks = _tokenize(query, expand_synonyms=True)
        if not q_toks:
            return []

        n_docs = max(1, len(self.chunks))
        q_tf = Counter(q_toks)
        q_vec: dict[str, float] = {}
        norm_sq = 0.0
        for term, count in q_tf.items():
            if term not in self._doc_freqs:
                continue
            idf = math.log((1 + n_docs) / (1 + self._doc_freqs[term])) + 1.0
            w = (1.0 + math.log(count)) * idf
            q_vec[term] = w
            norm_sq += w * w

        if norm_sq == 0.0:
            return []
        q_norm = math.sqrt(norm_sq)
        for term in q_vec:
            q_vec[term] /= q_norm

        scored: list[RetrievalHit] = []
        for chunk, doc_vec in zip(self.chunks, self._chunk_vectors):
            dot = sum(q_w * doc_vec.get(term, 0.0) for term, q_w in q_vec.items())
            if dot >= min_score:
                scored.append(RetrievalHit(chunk=chunk, score=round(dot, 4)))

        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:top_k]

    @property
    def document_count(self) -> int:
        if not self.kb_dir.exists():
            return 0
        return len(list(self.kb_dir.glob("*.md")))
