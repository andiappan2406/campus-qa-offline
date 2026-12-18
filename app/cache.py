import re
from functools import wraps
from threading import RLock
import time
import numpy as np
from typing import Any, Dict, List, Optional, Tuple


def _synchronized(method):
    @wraps(method)
    def guarded(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return guarded


class SemanticCache:
    """
    Two-tier high-performance cache for FAQ, policies, and common institutional queries:
      - L0 Reflex Cache: O(1) exact normalized string lookup (~0.002 ms, zero embedding overhead).
      - L1 Semantic Vector Cache: BLAS matrix multiplication (matrix @ query_vec) for sub-ms
        semantic similarity matching across paraphrased queries.
    Personal data queries never touch this -- they are always answered fresh from relational SQL.
    """

    def __init__(self, model, similarity_threshold: float = 0.85, max_size: int = 500):
        self._lock = RLock()
        self.model = model
        self.threshold = float(similarity_threshold)
        self.max_size = int(max_size)
        self.entries: List[Dict[str, Any]] = []
        self._vectors: Optional[np.ndarray] = None  # 2D matrix shape: (N, D)
        self._exact_index: Dict[Tuple[str, bool], int] = {}

        # Self-observing telemetry counters
        self.l0_hits: int = 0
        self.l1_hits: int = 0
        self.misses: int = 0

    @staticmethod
    def _normalize_key(question: str) -> str:
        return re.sub(r"\s+", " ", question.lower().strip().rstrip("?.! "))

    def _cosine_similarity(self, v1: np.ndarray, v2: np.ndarray) -> float:
        """Fallback scalar cosine similarity."""
        dot = float(np.dot(v1, v2))
        norm_v1 = float(np.linalg.norm(v1))
        norm_v2 = float(np.linalg.norm(v2))
        if norm_v1 == 0 or norm_v2 == 0:
            return 0.0
        return dot / (norm_v1 * norm_v2)

    @_synchronized
    def lookup(self, question: str, use_llm: bool = False, *, exact_only: bool = False) -> Optional[Dict[str, Any]]:
        if not self.entries:
            self.misses += 1
            return None

        # Tier L0: O(1) Normalized Exact Reflex Lookup (zero embedding compute)
        norm_q = self._normalize_key(question)
        exact_idx = self._exact_index.get((norm_q, use_llm))
        if exact_idx is not None and 0 <= exact_idx < len(self.entries):
            entry = self.entries[exact_idx]
            entry["hits"] = entry.get("hits", 0) + 1
            entry["last_accessed"] = time.time()
            self.l0_hits += 1
            return {
                "question": entry["question"],
                "answer": entry["answer"],
                "sources": entry["sources"],
                "confidence": entry["confidence"],
                "similarity_score": 1.0,
                "cache_tier": "L0_REFLEX",
            }

        if exact_only or self.model is None:
            self.misses += 1
            return None

        # Tier L1: Vectorized Semantic Similarity Lookup
        query_vec = self.model.encode([question], convert_to_numpy=True)[0]

        if self._vectors is not None and len(self.entries) == len(self._vectors):
            sims = np.dot(self._vectors, query_vec)
            best_idx = -1
            best_score = -1.0

            for idx, entry in enumerate(self.entries):
                if entry.get("use_llm", False) == use_llm:
                    score = float(sims[idx])
                    if score >= self.threshold and score > best_score:
                        best_score = score
                        best_idx = idx

            if best_idx >= 0:
                entry = self.entries[best_idx]
                entry["hits"] = entry.get("hits", 0) + 1
                entry["last_accessed"] = time.time()
                self.l1_hits += 1
                return {
                    "question": entry["question"],
                    "answer": entry["answer"],
                    "sources": entry["sources"],
                    "confidence": entry["confidence"],
                    "similarity_score": round(best_score, 4),
                    "cache_tier": "L1_SEMANTIC",
                }
        else:
            for entry in self.entries:
                if entry.get("use_llm", False) != use_llm:
                    continue
                sim = self._cosine_similarity(query_vec, entry["vector"])
                if sim >= self.threshold:
                    entry["hits"] = entry.get("hits", 0) + 1
                    entry["last_accessed"] = time.time()
                    self.l1_hits += 1
                    return entry

        self.misses += 1
        return None

    def _rebuild_exact_index(self) -> None:
        self._exact_index = {
            (self._normalize_key(e["question"]), e.get("use_llm", False)): idx
            for idx, e in enumerate(self.entries)
        }

    @_synchronized
    def store(
        self,
        question: str,
        answer: str,
        sources: Any,
        confidence: float,
        use_llm: bool = False,
    ) -> None:
        if not question.strip():
            return

        norm_q = self._normalize_key(question)
        # Avoid duplicate exact entries
        existing_idx = self._exact_index.get((norm_q, use_llm))
        if existing_idx is not None and 0 <= existing_idx < len(self.entries):
            self.entries[existing_idx]["answer"] = answer
            self.entries[existing_idx]["sources"] = sources
            self.entries[existing_idx]["confidence"] = confidence
            self.entries[existing_idx]["last_accessed"] = time.time()
            return

        vector = self.model.encode([question], convert_to_numpy=True)[0] if self.model is not None else None

        # Evict least-recently-used entry if capacity reached
        if len(self.entries) >= self.max_size:
            lru_idx = min(
                range(len(self.entries)),
                key=lambda i: self.entries[i].get("last_accessed", 0.0),
            )
            self.entries.pop(lru_idx)
            if self._vectors is not None and len(self._vectors) > lru_idx:
                self._vectors = np.delete(self._vectors, lru_idx, axis=0)
            self._rebuild_exact_index()

        now = time.time()
        new_entry = {
            "vector": vector,
            "question": question,
            "answer": answer,
            "sources": sources,
            "confidence": confidence,
            "use_llm": use_llm,
            "hits": 0,
            "created_at": now,
            "last_accessed": now,
        }
        new_idx = len(self.entries)
        self.entries.append(new_entry)
        self._exact_index[(norm_q, use_llm)] = new_idx

        if vector is None:
            return
        v_2d = vector.reshape(1, -1)
        if self._vectors is None or len(self._vectors) == 0:
            self._vectors = v_2d
        else:
            self._vectors = np.vstack([self._vectors, v_2d])

    @_synchronized
    def invalidate_by_keyword(self, keyword: str) -> int:
        """Selectively invalidates cached entries matching a keyword (e.g. after PDF upload/dedup)."""
        kw = keyword.lower().strip()
        if not kw or not self.entries:
            return 0
        keep_indices = [
            idx for idx, e in enumerate(self.entries)
            if kw not in e["question"].lower() and kw not in e["answer"].lower()
        ]
        removed = len(self.entries) - len(keep_indices)
        if removed > 0:
            self.entries = [self.entries[i] for i in keep_indices]
            if self._vectors is not None and len(keep_indices) > 0:
                self._vectors = self._vectors[keep_indices]
            else:
                self._vectors = None
            self._rebuild_exact_index()
        return removed

    @_synchronized
    def get_stats(self) -> Dict[str, Any]:
        total_lookups = self.l0_hits + self.l1_hits + self.misses
        hit_rate = ((self.l0_hits + self.l1_hits) / total_lookups * 100.0) if total_lookups > 0 else 0.0
        return {
            "entries": len(self.entries),
            "max_size": self.max_size,
            "l0_reflex_hits": self.l0_hits,
            "l1_semantic_hits": self.l1_hits,
            "misses": self.misses,
            "hit_rate_percent": round(hit_rate, 2),
        }

    @_synchronized
    def clear(self) -> None:
        """Reset cache entries."""
        self.entries.clear()
        self._vectors = None
        self._exact_index.clear()

    @_synchronized
    def __len__(self) -> int:
        return len(self.entries)
