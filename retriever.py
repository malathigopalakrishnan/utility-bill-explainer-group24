"""
Lightweight BM25 Knowledge-Base Retriever for Synthetic Utility Tariff
Policies and Billing Line-Item Explanations.

Module Owner: Member 2 (Tariff Knowledge Base & Grounded Retrieval)
Course: Conversational AI (S1-26_AIMLCZG521) - Group 24
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

GLOSSARY_FILE = Path(__file__).parent / "data" / "tariff_glossary.json"

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "if", "in", "is", "it", "me", "my", "of",
    "on", "or", "please", "tell", "that", "the", "this", "to", "what",
    "when", "where", "which", "who", "will", "with", "would", "you", "your",
}

SYNONYM_MAP = {
    "kwh": "unit",
    "units": "unit",
    "power": "energy",
    "fee": "charge",
    "fees": "charge",
    "charges": "charge",
    "standing": "fixed",
    "rent": "fixed",
    "gst": "tax",
    "duty": "tax",
    "taxes": "tax",
    "surcharge": "tax",
    "increase": "higher",
    "increased": "higher",
    "spike": "higher",
    "jump": "higher",
    "expensive": "higher",
    "cut": "reduce",
    "decrease": "reduce",
    "lower": "reduce",
    "saving": "savings",
    "save": "savings",
    "complaint": "dispute",
    "overcharged": "dispute",
    "wrong": "dispute",
    "checklist": "plan",
    "tips": "plan",
}


def tokenize(text: str) -> list[str]:
    """Normalize, strip stopwords, and apply domain synonym canonicalization."""
    raw_tokens = re.findall(r"[a-z0-9%]+", text.lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        if tok in STOPWORDS:
            continue
        tokens.append(SYNONYM_MAP.get(tok, tok))
    return tokens


class TariffRetriever:
    """Pure-Python BM25 retriever over the synthetic tariff policy glossary."""

    def __init__(
        self,
        glossary_path: Path = GLOSSARY_FILE,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.glossary_path = glossary_path
        self.k1 = k1
        self.b = b
        self.documents: list[dict[str, Any]] = []
        self._doc_tokens: list[list[str]] = []
        self._doc_freqs: Counter[str] = Counter()
        self._avg_doc_len: float = 0.0
        self._load_and_index()

    def _load_and_index(self) -> None:
        if not self.glossary_path.exists():
            raise FileNotFoundError(
                f"Tariff glossary not found at {self.glossary_path}"
            )
        with open(self.glossary_path, "r", encoding="utf-8") as file:
            self.documents = json.load(file)

        self._doc_tokens = []
        self._title_tokens: list[set[str]] = []
        self._doc_freqs = Counter()
        for doc in self.documents:
            title_tokens = tokenize(doc.get("title", ""))
            keyword_tokens = tokenize(" ".join(doc.get("keywords", [])))
            content_tokens = tokenize(doc.get("content", ""))
            # Field-weighted BM25F representation: title (3x), keywords (2x), body (1x)
            tokens = (title_tokens * 3) + (keyword_tokens * 2) + content_tokens
            self._doc_tokens.append(tokens)
            self._title_tokens.append(set(title_tokens))
            for term in set(tokens):
                self._doc_freqs[term] += 1

        total_len = sum(len(t) for t in self._doc_tokens)
        self._avg_doc_len = total_len / len(self._doc_tokens) if self._doc_tokens else 1.0

    def _idf(self, term: str) -> float:
        n_docs = len(self.documents)
        df = self._doc_freqs.get(term, 0)
        return math.log(1 + (n_docs - df + 0.5) / (df + 0.5))

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.1,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k policy documents relevant to a user query."""
        query_tokens = tokenize(query)
        if not query_tokens or not self.documents:
            return []

        scored: list[tuple[float, dict[str, Any]]] = []
        query_set = set(query_tokens)
        for doc, doc_tokens, title_set in zip(
            self.documents, self._doc_tokens, self._title_tokens
        ):
            if not doc_tokens:
                continue
            tf_counts = Counter(doc_tokens)
            doc_len = len(doc_tokens)
            score = 0.0
            for q_term in query_tokens:
                tf = tf_counts.get(q_term, 0)
                if tf == 0:
                    continue
                idf = self._idf(q_term)
                denom = tf + self.k1 * (
                    1 - self.b + self.b * (doc_len / self._avg_doc_len)
                )
                score += idf * (tf * (self.k1 + 1)) / denom

            # Boost documents whose title tokens closely match the query terms
            title_overlap = len(query_set & title_set)
            if title_overlap > 0 and title_set:
                score += 1.5 * (title_overlap / len(title_set)) + 0.5 * title_overlap

            if score >= min_score:
                scored.append(
                    (
                        score,
                        {
                            "doc_id": doc["doc_id"],
                            "title": doc["title"],
                            "category": doc["category"],
                            "content": doc["content"],
                            "score": round(score, 4),
                        },
                    )
                )

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:top_k]]


_DEFAULT_RETRIEVER: TariffRetriever | None = None


def get_retriever() -> TariffRetriever:
    """Lazily return the shared TariffRetriever instance."""
    global _DEFAULT_RETRIEVER
    if _DEFAULT_RETRIEVER is None:
        _DEFAULT_RETRIEVER = TariffRetriever()
    return _DEFAULT_RETRIEVER


def retrieve_policy_context(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Convenience helper to retrieve top-k grounded tariff policy passages."""
    return get_retriever().retrieve(query, top_k=top_k)
