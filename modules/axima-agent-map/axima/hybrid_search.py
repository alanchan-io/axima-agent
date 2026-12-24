# -*- coding: utf-8 -*-
"""混合检索：关键字 BM25 + 向量语义 / Hybrid search: keyword BM25 + vector semantics

用纯标准库实现 BM25 关键字检索，并以「字符 bigram Jaccard」作为轻量语义
近似（可替换为真实 embedding 向量），两路结果按 alpha 加权合并。
Implements BM25 keyword search with the stdlib only, and uses character-bigram
Jaccard as a lightweight semantic approximation (replaceable with real
embeddings), then fuses both result lists with an alpha weight.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import List, Tuple


class HybridSearch:
    """BM25 + 语义近似的混合检索器 / Hybrid BM25 + semantic-approximation retriever."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.documents: List[str] = []
        self.doc_tokens: List[List[str]] = []
        self.doc_len: List[int] = []
        self.avgdl: float = 0.0
        self.df: Counter = Counter()
        self.bigrams: List[set] = []
        self.N: int = 0

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """词元化（小写） / Tokenize into lowercase words."""
        return [t.lower() for t in re.findall(r"\w+", text)]

    @staticmethod
    def _char_bigrams(text: str, n: int = 2) -> set:
        """字符 n-gram 集合，用作轻量语义指纹 / Char n-gram set as a semantic fingerprint."""
        compact = re.sub(r"\s+", "", text.lower())
        return {compact[i:i + n] for i in range(len(compact) - n + 1)}

    def index(self, documents: List[str]) -> "HybridSearch":
        """索引文档集合 / Index a collection of documents."""
        self.documents = list(documents)
        self.N = len(self.documents)
        self.doc_tokens = []
        self.doc_len = []
        self.df = Counter()
        self.bigrams = []

        for doc in self.documents:
            toks = self._tokenize(doc)
            self.doc_tokens.append(toks)
            self.doc_len.append(len(toks))
            self.df.update(set(toks))
            self.bigrams.append(self._char_bigrams(doc))
        self.avgdl = sum(self.doc_len) / self.N if self.N else 0.0
        return self

    def _bm25_scores(self, query_tokens: List[str]) -> List[float]:
        """计算每篇文档的 BM25 分数 / Compute BM25 scores for every document."""
        scores: List[float] = []
        k1, b = self.k1, self.b
        for i, toks in enumerate(self.doc_tokens):
            tf = Counter(toks)
            score = 0.0
            for q in query_tokens:
                if q not in tf:
                    continue
                df = self.df.get(q, 0)
                idf = math.log(1.0 + (self.N - df + 0.5) / (df + 0.5))
                freq = tf[q]
                dl = self.doc_len[i]
                norm = 1 - b + b * (dl / self.avgdl) if self.avgdl else 1.0
                denom = freq + k1 * norm
                score += idf * (freq * (k1 + 1)) / denom
            scores.append(score)
        return scores

    def _semantic_scores(self, query: str) -> List[float]:
        """字符 bigram Jaccard 相似度 / Character-bigram Jaccard similarity."""
        qb = self._char_bigrams(query)
        scores: List[float] = []
        for bg in self.bigrams:
            if not qb or not bg:
                scores.append(0.0)
            else:
                scores.append(len(qb & bg) / len(qb | bg))
        return scores

    @staticmethod
    def _normalize(scores: List[float]) -> List[float]:
        """min-max 归一化到 [0, 1] / Min-max normalize into [0, 1]."""
        if not scores:
            return []
        lo, hi = min(scores), max(scores)
        if hi == lo:
            return [1.0 if hi > 0 else 0.0] * len(scores)
        return [(s - lo) / (hi - lo) for s in scores]

    def search(self, query: str, top_k: int = 5, alpha: float = 0.5) -> List[Tuple[int, float, str]]:
        """混合检索，返回 ``(文档下标, 分数, 原文)`` 列表 / Hybrid search.

        ``alpha`` 为 BM25 权重，``1-alpha`` 为语义近似权重。
        ``alpha`` weights BM25; ``1-alpha`` weights the semantic approximation.
        """
        if not self.documents:
            return []
        query_tokens = self._tokenize(query)
        bm = self._normalize(self._bm25_scores(query_tokens))
        sem = self._normalize(self._semantic_scores(query))
        combined = [alpha * b + (1 - alpha) * s for b, s in zip(bm, sem)]
        order = sorted(range(len(combined)), key=lambda i: -combined[i])
        return [(i, combined[i], self.documents[i]) for i in order[:top_k]]


if __name__ == "__main__":
    docs = [
        "def login(user, password): retry authentication up to 3 times on failure",
        "def render_report(data): format a table and return html",
        "def logout(session): clear the session cookie and redirect",
        "class DatabasePool: manage connections and retries",
    ]
    hs = HybridSearch().index(docs)
    for idx, score, text in hs.search("login retry", top_k=2, alpha=0.6):
        print("[%.3f] %s" % (score, text))
