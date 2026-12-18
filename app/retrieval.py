import heapq
import json
from collections import Counter, defaultdict
import math
import os
import re
from typing import Any, Dict, List, Optional
import faiss
import numpy as np
from fastembed import TextEmbedding

MODEL_NAME = "BAAI/bge-small-en-v1.5"

STOP_WORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are", "aren't",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but", "by",
    "can't", "cannot", "could", "couldn't", "did", "didn't", "do", "does", "doesn't", "doing", "don't",
    "down", "during", "each", "few", "for", "from", "further", "had", "hadn't", "has", "hasn't", "have",
    "haven't", "having", "he", "he'd", "he'll", "he's", "her", "here", "here's", "hers", "herself", "him",
    "himself", "his", "how", "how's", "i", "i'd", "i'll", "i'm", "i've", "if", "in", "into", "is", "isn't",
    "it", "it's", "its", "itself", "let's", "me", "more", "most", "mustn't", "my", "myself", "no", "nor",
    "not", "of", "off", "on", "once", "only", "or", "other", "ought", "our", "ours", "ourselves", "out",
    "over", "own", "same", "shan't", "she", "she'd", "she'll", "she's", "should", "shouldn't", "so", "some",
    "such", "than", "that", "that's", "the", "their", "theirs", "them", "themselves", "then", "there",
    "there's", "these", "they", "they'd", "they'll", "they're", "they've", "this", "those", "through", "to",
    "too", "under", "until", "up", "very", "was", "wasn't", "we", "we'd", "we'll", "we're", "we've", "were",
    "weren't", "what", "what's", "when", "when's", "where", "where's", "which", "while", "who", "who's",
    "whom", "why", "why's", "with", "won't", "would", "wouldn't", "you", "you'd", "you'll", "you're", "you've",
    "your", "yours", "yourself", "yourselves"
}


INSTITUTIONAL_TYPO_MAP: Dict[str, str] = {
    "librery": "library", "libary": "library", "lib": "library",
    "timngs": "timings", "timng": "timing", "timin": "timing", "tmings": "timings",
    "attendane": "attendance", "attendence": "attendance", "atendance": "attendance", "attndance": "attendance", "attandance": "attendance",
    "hostle": "hostel", "hostal": "hostel", "curfiew": "curfew", "curfwe": "curfew",
    "sholarship": "scholarship", "scholarshp": "scholarship", "concesion": "concession",
    "advisr": "advisor", "mentr": "mentor", "profesor": "professor", "faclty": "faculty",
    "reglaton": "regulation", "regulatons": "regulations", "syllabs": "syllabus", "sylabus": "syllabus",
    "disipline": "discipline", "raging": "ragging", "antiragging": "anti-ragging",
    "examintion": "examination", "timtable": "timetable", "arer": "arrear", "arear": "arrear",
    "placment": "placement", "placemnt": "placement", "intership": "internship",
    "condonaton": "condonation", "medicl": "medical", "canten": "canteen",
}

INSTITUTIONAL_SYNONYM_EXPANSIONS: Dict[str, str] = {
    "hod": "hod head of department",
    "od": "od on-duty",
    "cgpa": "cgpa gpa",
    "sgpa": "sgpa gpa",
    "arrear": "arrear backlog",
    "arrears": "arrears backlogs",
    "wifi": "wifi internet network",
    "mess": "mess dining hostel",
    "tuition": "tuition fee",
    "bus": "bus transport",
    "bunk": "attendance shortage",
    "detained": "attendance debarment exam eligibility",
}


def _light_stem(token: str) -> str:
    """Lightweight morphological normalizer for English institutional vocabulary."""
    if len(token) <= 3:
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("ings") and len(token) > 5:
        return token[:-4]
    if token.endswith("ing") and len(token) > 4:
        return token[:-3]
    if token.endswith("ations") and len(token) > 7:
        return token[:-6] + "ate"
    if token.endswith("ation") and len(token) > 6:
        return token[:-5] + "ate"
    if token.endswith("es") and len(token) > 4 and not token.endswith(("sses", "uses", "ises")):
        return token[:-2]
    if token.endswith("s") and len(token) > 3 and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def normalize_institutional_query(query: str) -> str:
    tokens = re.findall(r"\b[\w\-']+\b", query)
    expanded: List[str] = []
    for tok in tokens:
        low = tok.lower()
        fixed = INSTITUTIONAL_TYPO_MAP.get(low, tok)
        fixed_low = fixed.lower()
        if fixed_low in INSTITUTIONAL_SYNONYM_EXPANSIONS:
            expanded.append(INSTITUTIONAL_SYNONYM_EXPANSIONS[fixed_low])
        else:
            expanded.append(fixed)
    res = " ".join(expanded)
    return res if res else query


class BM25Retriever:
    """
    In-memory BM25 Okapi lexical retriever with stop-word filtering and light stemming.
    Provides fast, exact keyword, acronym, and identifier matching
    (inspired by Elasticsearch, Cohere, and Pinecone sparse index).
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus_size = 0
        self.avg_dl = 0.0
        self.doc_lengths: List[int] = []
        self.postings: Dict[str, List[tuple[int, int]]] = {}
        self.idf: Dict[str, float] = {}

    @staticmethod
    def tokenize(text: str) -> List[str]:
        tokens = [tok for tok in re.findall(r"\w+", text.lower()) if len(tok) > 1]
        return [_light_stem(tok) for tok in tokens if tok not in STOP_WORDS]

    def fit(self, texts: List[str]) -> None:
        self.corpus_size = len(texts)
        self.doc_lengths = []
        self.postings = defaultdict(list)

        for index, text in enumerate(texts):
            tokens = self.tokenize(text)
            self.doc_lengths.append(len(tokens))
            for term, frequency in Counter(tokens).items():
                self.postings[term].append((index, frequency))

        self.avg_dl = sum(self.doc_lengths) / max(self.corpus_size, 1)
        self.idf = {
            term: math.log(1.0 + (self.corpus_size - len(entries) + 0.5) / (len(entries) + 0.5))
            for term, entries in self.postings.items()
        }

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        scores: Dict[int, float] = defaultdict(float)
        for term in self.tokenize(query):
            if term not in self.idf:
                continue
            for index, frequency in self.postings[term]:
                normalizer = 1.0 - self.b + self.b * self.doc_lengths[index] / max(self.avg_dl, 1.0)
                score = self.idf[term] * (frequency * (self.k1 + 1.0)) / (frequency + self.k1 * normalizer)
                scores[index] += score

        best = heapq.nsmallest(top_k, scores, key=lambda index: (-scores[index], index))
        return [{"idx": index, "score": scores[index]} for index in best]


class FastEmbedWrapper:
    """
    Lightweight ONNX-based embedding wrapper (no PyTorch needed).
    Lazy-loaded to guarantee instantaneous server startup without hanging on network.
    Always returns L2-normalized vectors so that IndexFlatIP == cosine similarity.
    """

    def __init__(self, model_name: str = MODEL_NAME):
        self.model_name = model_name
        self._model = None

    @property
    def model(self):
        if self._model is None:
            try:
                self._model = TextEmbedding(model_name=self.model_name, threads=4, local_files_only=True)
            except Exception as e:
                print(f"[FastEmbed] Model load deferred/error: {e}")
                return None
        return self._model

    def encode(self, texts, convert_to_numpy: bool = True):
        m = self.model
        if m is not None:
            try:
                embeddings = list(m.embed(texts))
                arr = np.array(embeddings, dtype=np.float32)
                norms = np.linalg.norm(arr, axis=1, keepdims=True)
                arr = arr / np.where(norms == 0, 1e-10, norms)
                return arr if convert_to_numpy else arr.tolist()
            except Exception as e:
                print(f"[FastEmbed] Encode error: {e}")

        # Fallback dummy embeddings for non-blocking operation
        dim = 384
        arr = np.zeros((len(texts), dim), dtype=np.float32)
        return arr if convert_to_numpy else arr.tolist()


class DocumentRetriever:
    """
    Hybrid Retriever combining:
    1. Dense semantic search via FAISS + FastEmbed (Cosine IndexFlatIP)
    2. Sparse lexical search via BM25
    3. Reciprocal Rank Fusion (RRF) for robust precision on keywords and semantics
    """

    def __init__(
        self,
        index_path: str = "data/policy_index.faiss",
        meta_path: str = "data/policy_metadata.json",
        *, allow_default_paths: bool = True,
    ):
        base_data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
        if allow_default_paths and not os.path.exists(index_path):
            cand = os.path.join(base_data_dir, os.path.basename(index_path))
            if os.path.exists(cand):
                index_path = cand
        if allow_default_paths and not os.path.exists(meta_path):
            cand = os.path.join(base_data_dir, os.path.basename(meta_path))
            if os.path.exists(cand):
                meta_path = cand

        self.index = None
        self.documents: List[Dict[str, Any]] = []
        self.bm25 = BM25Retriever()
        self.model: Optional[FastEmbedWrapper] = None

        try:
            self.model = FastEmbedWrapper(MODEL_NAME)
        except Exception as e:
            print(f"[Retriever] Warning: Could not initialize embedding model — {e}")

        try:
            with open(meta_path, encoding="utf-8") as f:
                self.documents = json.load(f)
            # Initialize BM25 corpus over all documents
            doc_texts = [f"{d.get('source', '')} {d.get('text', '')}" for d in self.documents]
            self.bm25.fit(doc_texts)
            index = faiss.read_index(index_path)
            if index.ntotal == len(self.documents):
                self.index = index
            print(f"[Retriever] Loaded {len(self.documents)} documents into FAISS and BM25 index.")
        except Exception as e:
            print(f"[Retriever] Warning: Could not load FAISS index — {e}")
            print("[Retriever] Run `python app/ingestion.py` to build the index.")

    def search(
        self,
        query: str,
        top_k: int = 2,
        min_score: float = 0.58,
        enable_hybrid: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Executes Hybrid Retrieval (Dense Vector + BM25 Lexical with Reciprocal Rank Fusion).
        Returns top_k matching documents with source snippets and confidence scores.
        """
        if not self.documents:
            return []

        search_query = normalize_institutional_query(query)

        # ── 1. Dense Vector Search ───────────────────────────────────────────
        dense_ranked: List[Dict[str, Any]] = []
        if self.index is not None and self.model is not None:
            try:
                query_vec = self.model.encode([search_query], convert_to_numpy=True)
                search_k = min(max(top_k * 3, 10), len(self.documents))
                scores, indices = self.index.search(query_vec, search_k)
                for i, idx in enumerate(indices[0]):
                    if 0 <= idx < len(self.documents):
                        v_score = float(scores[0][i])
                        dense_ranked.append({
                            "idx": int(idx),
                            "vector_score": v_score,
                            "dense_rank": i + 1,
                        })
            except Exception as e:
                print(f"[Retriever] Dense vector search warning: {e}")

        # ── 2. Sparse BM25 Search ────────────────────────────────────────────
        sparse_ranked = self.bm25.search(search_query, top_k=min(max(top_k * 3, 10), len(self.documents)))
        for i, item in enumerate(sparse_ranked):
            item["sparse_rank"] = i + 1

        # Check if query has any grounding support
        best_vector = max((d["vector_score"] for d in dense_ranked), default=0.0)
        best_bm25 = max((s["score"] for s in sparse_ranked), default=0.0)

        # High-precision grounding filter:
        # If no keywords matched in the institutional corpus (bm25 == 0.0),
        # require strong dense semantic alignment (>= 0.70) to prevent false positives
        # (e.g. external person queries like "who is sundar pichai" falsely matching faculty)
        if best_bm25 <= 0.0 and best_vector < 0.70:
            return []

        if best_vector < min_score and best_bm25 <= 0.0:
            return []

        # ── 3. Reciprocal Rank Fusion (RRF) ──────────────────────────────────
        rrf_k = 60
        fused_scores: Dict[int, float] = {}
        meta_info: Dict[int, Dict[str, Any]] = {}

        for item in dense_ranked:
            idx = item["idx"]
            fused_scores[idx] = fused_scores.get(idx, 0.0) + (0.5 / (rrf_k + item["dense_rank"]))
            meta_info[idx] = {
                "vector_score": item["vector_score"],
                "dense_rank": item["dense_rank"],
                "sparse_rank": None,
                "bm25_score": 0.0,
            }

        for item in sparse_ranked:
            idx = item["idx"]
            fused_scores[idx] = fused_scores.get(idx, 0.0) + (0.5 / (rrf_k + item["sparse_rank"]))
            if idx not in meta_info:
                meta_info[idx] = {
                    "vector_score": 0.0,
                    "dense_rank": None,
                    "sparse_rank": item["sparse_rank"],
                    "bm25_score": item["score"],
                }
            else:
                meta_info[idx]["sparse_rank"] = item["sparse_rank"]
                meta_info[idx]["bm25_score"] = item["score"]

        # ── 4. Cross-Signal Reranking (RRF + Query Coverage + Bigram Overlap) ─
        q_tokens = BM25Retriever.tokenize(search_query)
        q_token_set = set(q_tokens)
        q_bigrams = {f"{q_tokens[i]} {q_tokens[i+1]}" for i in range(len(q_tokens) - 1)}

        candidates: List[Dict[str, Any]] = []
        sorted_indices = sorted(fused_scores.keys(), key=lambda idx: fused_scores[idx], reverse=True)

        for idx in sorted_indices[: max(top_k * 3, 6)]:
            doc = self.documents[idx]
            info = meta_info[idx]
            v_score = info["vector_score"]
            bm_score = info["bm25_score"]

            # Must have either acceptable vector similarity or clear BM25 keyword presence
            if bm_score <= 0.0 and v_score < 0.70:
                continue
            if v_score < min_score and bm_score < 1.0:
                continue

            doc_text = doc.get("text", "")
            doc_tokens = BM25Retriever.tokenize(doc_text)
            doc_token_set = set(doc_tokens)
            doc_bigrams = {f"{doc_tokens[i]} {doc_tokens[i+1]}" for i in range(len(doc_tokens) - 1)}

            coverage = (len(q_token_set & doc_token_set) / len(q_token_set)) if q_token_set else 0.0
            bigram_ratio = (len(q_bigrams & doc_bigrams) / len(q_bigrams)) if q_bigrams else 0.0

            # Blend dense cosine, BM25 presence, term coverage, and phrase overlap
            bm_boost = min(bm_score / 12.0, 0.08) if bm_score > 0 else 0.0
            rerank_boost = bm_boost + (0.06 * coverage) + (0.05 * bigram_ratio)
            hybrid_score = max(v_score, round(min(v_score + rerank_boost, 0.99), 4))

            candidates.append({
                "record_id": doc["id"],
                "source": doc["source"],
                "snippet": doc_text,
                "score": hybrid_score,
                "vector_score": round(v_score, 4),
                "bm25_score": round(bm_score, 2),
                "dense_rank": info["dense_rank"],
                "sparse_rank": info["sparse_rank"],
                "retrieval_method": "hybrid_rrf",
                "pdf_metadata": doc.get("pdf_metadata"),
                "parent_id": doc.get("parent_id"),
                "_rerank_key": fused_scores[idx] + (0.02 * coverage) + (0.02 * bigram_ratio),
            })

        candidates.sort(key=lambda c: (c["_rerank_key"], c["score"]), reverse=True)
        for c in candidates:
            c.pop("_rerank_key", None)

        return candidates[:top_k]

    def add_documents(self, new_docs: List[Dict[str, Any]]) -> int:
        """
        Dynamically adds new documents/chunks (e.g., from an uploaded PDF database)
        into the live FAISS index and BM25 index in memory.
        """
        if not new_docs or self.model is None:
            return 0

        texts = [
            f"{doc.get('search_context', '')} {doc.get('text', '')}".strip()
            for doc in new_docs
        ]
        new_vecs = self.model.encode(texts, convert_to_numpy=True)

        if self.index is None:
            dim = new_vecs.shape[1]
            self.index = faiss.IndexFlatIP(dim)

        self.index.add(new_vecs)
        self.documents.extend(new_docs)

        # Re-fit BM25 with updated document corpus
        all_texts = [f"{d.get('source', '')} {d.get('text', '')}" for d in self.documents]
        self.bm25.fit(all_texts)
        print(f"[Retriever] Ingested {len(new_docs)} new document chunks. Total indexed: {len(self.documents)}")
        return len(new_docs)

    def remove_documents_by_prefix(self, prefix: str) -> int:
        """
        Removes documents matching ID prefix (e.g. 'pdf_<id>') and rebuilds the FAISS index.
        """
        kept_docs = [d for d in self.documents if not str(d.get("id", "")).startswith(prefix)]
        removed_count = len(self.documents) - len(kept_docs)
        if removed_count == 0:
            return 0

        self.documents = kept_docs
        if self.documents and self.model is not None:
            all_texts = [f"{d.get('source', '')} {d.get('text', '')}" for d in self.documents]
            vecs = self.model.encode(all_texts, convert_to_numpy=True)
            dim = vecs.shape[1]
            self.index = faiss.IndexFlatIP(dim)
            self.index.add(vecs)
            self.bm25.fit(all_texts)
        else:
            self.index = None
            self.bm25.fit([])

        print(f"[Retriever] Removed {removed_count} chunks with prefix '{prefix}'. Remaining: {len(self.documents)}")
        return removed_count
