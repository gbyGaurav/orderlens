"""Custom BM25 implementation without heavy external libraries."""

import math
import re
from collections import Counter
from dataclasses import dataclass

from orderlens.store import ChunkRecord

# Common English stop words
STOP_WORDS = {
    "a",
    "about",
    "above",
    "after",
    "again",
    "against",
    "all",
    "am",
    "an",
    "and",
    "any",
    "are",
    "aren't",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "below",
    "between",
    "both",
    "but",
    "by",
    "can",
    "can't",
    "cannot",
    "could",
    "couldn't",
    "did",
    "didn't",
    "do",
    "does",
    "doesn't",
    "doing",
    "don't",
    "down",
    "during",
    "each",
    "few",
    "for",
    "from",
    "further",
    "had",
    "hadn't",
    "has",
    "hasn't",
    "have",
    "haven't",
    "having",
    "he",
    "he'd",
    "he'll",
    "he's",
    "her",
    "here",
    "here's",
    "hers",
    "herself",
    "him",
    "himself",
    "his",
    "how",
    "how's",
    "i",
    "i'd",
    "i'll",
    "i'm",
    "i've",
    "if",
    "in",
    "into",
    "is",
    "isn't",
    "it",
    "it's",
    "its",
    "itself",
    "let's",
    "me",
    "more",
    "most",
    "mustn't",
    "my",
    "myself",
    "no",
    "nor",
    "not",
    "of",
    "off",
    "on",
    "once",
    "only",
    "or",
    "other",
    "ought",
    "our",
    "ours",
    "ourselves",
    "out",
    "over",
    "own",
    "same",
    "shan't",
    "she",
    "she'd",
    "she'll",
    "she's",
    "should",
    "shouldn't",
    "so",
    "some",
    "such",
    "than",
    "that",
    "that's",
    "the",
    "their",
    "theirs",
    "them",
    "themselves",
    "then",
    "there",
    "there's",
    "these",
    "they",
    "they'd",
    "they'll",
    "they're",
    "they've",
    "this",
    "those",
    "through",
    "to",
    "too",
    "under",
    "until",
    "up",
    "very",
    "was",
    "wasn't",
    "we",
    "we'd",
    "we'll",
    "we're",
    "we've",
    "were",
    "weren't",
    "what",
    "what's",
    "when",
    "when's",
    "where",
    "where's",
    "which",
    "while",
    "who",
    "who's",
    "whom",
    "why",
    "why's",
    "with",
    "won't",
    "would",
    "wouldn't",
    "you",
    "you'd",
    "you'll",
    "you're",
    "you've",
    "your",
    "yours",
    "yourself",
    "yourselves",
}


def tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase alphanumeric tokens preserving unit/model numbers."""
    text = text.lower()
    # Normalize ± or +/-
    text = text.replace("±", "+-")
    # Match words, alphanumeric tags, dimensions like 6061, 7075, 304, 316, 0.05mm
    tokens = re.findall(r"[a-z0-9]+(?:[.\-_/][a-z0-9]+)*", text)
    return [t for t in tokens if len(t) > 1 and t not in STOP_WORDS]


@dataclass
class BM25Result:
    chunk: ChunkRecord
    score: float


class BM25Index:
    """In-memory BM25 index built from ChunkRecord objects."""

    def __init__(self, chunks: list[ChunkRecord], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.n_docs = len(chunks)

        self.doc_lengths: list[int] = []
        self.doc_token_counts: list[Counter[str]] = []
        self.df: dict[str, int] = {}

        total_length = 0
        for chunk in chunks:
            # Index both heading (with extra weight) and content
            heading_tokens = tokenize(chunk.heading) * 2
            content_tokens = tokenize(chunk.content)
            all_tokens = heading_tokens + content_tokens

            doc_len = len(all_tokens)
            self.doc_lengths.append(doc_len)
            total_length += doc_len

            counts = Counter(all_tokens)
            self.doc_token_counts.append(counts)
            for token in counts.keys():
                self.df[token] = self.df.get(token, 0) + 1

        self.avg_doc_len = (total_length / self.n_docs) if self.n_docs > 0 else 1.0

        # Precompute IDF for all observed terms
        self.idf: dict[str, float] = {}
        for token, freq in self.df.items():
            # Standard BM25 IDF formulation: ln((N - df + 0.5) / (df + 0.5) + 1)
            idf_val = math.log(((self.n_docs - freq + 0.5) / (freq + 0.5)) + 1.0)
            self.idf[token] = max(idf_val, 0.01)

    def search(self, query: str, top_k: int = 5) -> list[BM25Result]:
        """Search the index with a query and return top_k ranked chunks."""
        if not self.chunks:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        scores: list[float] = [0.0] * self.n_docs

        for q_tok in query_tokens:
            if q_tok not in self.idf:
                continue
            idf_val = self.idf[q_tok]

            for i in range(self.n_docs):
                f = self.doc_token_counts[i].get(q_tok, 0)
                if f > 0:
                    doc_len = self.doc_lengths[i]
                    numerator = f * (self.k1 + 1.0)
                    denominator = f + self.k1 * (
                        1.0 - self.b + self.b * (doc_len / self.avg_doc_len)
                    )
                    scores[i] += idf_val * (numerator / denominator)

        # Pair scores with chunks and filter zero scores
        scored_pairs = [
            BM25Result(chunk=self.chunks[i], score=round(scores[i], 4))
            for i in range(self.n_docs)
            if scores[i] > 0.0
        ]
        scored_pairs.sort(key=lambda x: x.score, reverse=True)
        return scored_pairs[:top_k]
