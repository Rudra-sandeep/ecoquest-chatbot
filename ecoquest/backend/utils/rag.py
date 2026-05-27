from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from utils.config import get_knowledge_base_path, get_supported_topics

try:
    from langchain_core.documents import Document as LCDocument
except Exception:
    LCDocument = None

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except Exception:
    RecursiveCharacterTextSplitter = None


@dataclass
class RagChunk:
    page_content: str
    metadata: dict[str, Any]


class RagIndex:
    """A lightweight retrieval index that uses LangChain document splitting.

    The retriever is intentionally dependency-light so it works in local/dev
    environments while still following a LangChain-compatible document flow.
    """

    def __init__(self):
        self._cache: dict[str, list[RagChunk]] = {}
        self._global: list[RagChunk] = []

    def refresh(self):
        self._cache = {}
        self._global = []
        for topic in get_supported_topics():
            chunks = self._build_topic_chunks(topic)
            self._cache[topic] = chunks
            self._global.extend(chunks)

    def get_chunks(self, topic: str | None) -> list[RagChunk]:
        if not self._cache:
            self.refresh()
        if topic and topic in self._cache:
            return self._cache[topic]
        return self._global

    def retrieve(self, *, query: str, topic: str | None, k: int = 5) -> list[RagChunk]:
        chunks = self.get_chunks(topic)
        if not chunks:
            return []
        scored = []
        query_tokens = _tokenize(query)
        for idx, chunk in enumerate(chunks):
            score = _score_chunk(query_tokens, query, chunk.page_content)
            if score > 0:
                scored.append((score, idx, chunk))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [item[2] for item in scored[:k]]

    def _build_topic_chunks(self, topic: str) -> list[RagChunk]:
        kb_path = get_knowledge_base_path(topic)
        if not Path(kb_path).exists():
            return []

        try:
            with open(kb_path, "r") as f:
                payload = json.load(f)
        except Exception:
            return []

        base_docs: list[RagChunk] = []
        modules = payload.get("modules", [])
        for m_idx, module in enumerate(modules):
            module_title = module.get("title", f"Module {m_idx + 1}")
            submodules = module.get("submodules", [])
            for l_idx, lesson in enumerate(submodules):
                lesson_title = lesson.get("title", f"Lesson {l_idx + 1}")
                content = str(lesson.get("content", "")).strip()
                if not content:
                    continue
                text = (
                    f"Topic: {topic}\n"
                    f"Module: {module_title}\n"
                    f"Lesson: {lesson_title}\n"
                    f"Content: {content}"
                )
                metadata = {
                    "topic": topic,
                    "module_index": m_idx,
                    "lesson_index": l_idx,
                    "module_title": module_title,
                    "lesson_title": lesson_title,
                }
                base_docs.append(RagChunk(page_content=text, metadata=metadata))

        return _split_chunks(base_docs)


def _split_chunks(chunks: list[RagChunk]) -> list[RagChunk]:
    if not chunks:
        return []
    if RecursiveCharacterTextSplitter is None:
        # Fallback: no langchain splitter available, return original docs.
        return chunks

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=900,
        chunk_overlap=140,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    if LCDocument is None:
        split_chunks: list[RagChunk] = []
        for chunk in chunks:
            for text in splitter.split_text(chunk.page_content):
                split_chunks.append(RagChunk(page_content=text, metadata=chunk.metadata))
        return split_chunks

    docs = [LCDocument(page_content=chunk.page_content, metadata=chunk.metadata) for chunk in chunks]
    split_docs = splitter.split_documents(docs)
    return [RagChunk(page_content=doc.page_content, metadata=dict(doc.metadata)) for doc in split_docs]


def _tokenize(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-zA-Z0-9]+", text.lower())
        if len(token) > 2 and token not in {"the", "and", "for", "with", "that", "this"}
    }


def _score_chunk(query_tokens: set[str], query: str, content: str) -> float:
    hay = content.lower()
    chunk_tokens = _tokenize(hay)
    overlap = len(query_tokens.intersection(chunk_tokens))
    phrase_bonus = 1.5 if query.lower() in hay else 0.0
    return overlap + phrase_bonus


_RAG_INDEX = RagIndex()


def retrieve_context(query: str, topic: str | None = None, k: int = 5) -> list[dict[str, Any]]:
    chunks = _RAG_INDEX.retrieve(query=query, topic=topic, k=k)
    results: list[dict[str, Any]] = []
    for chunk in chunks:
        results.append({"content": chunk.page_content, "metadata": chunk.metadata})
    return results
