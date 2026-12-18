import unittest
import time
import numpy as np
from app.db_manager import db_manager
from app.cache import SemanticCache
from app.router.symbolic import SymbolicGatekeeper
from app.router import get_router, RouterInput
from app.placement_engine import (
    suggest_students_for_opening,
    suggest_openings_for_student,
    normalize_skill,
)

class MockModel:
    def __init__(self, dim=384):
        self.dim = dim
    def encode(self, texts, convert_to_numpy=True):
        np.random.seed(42)
        vecs = np.random.randn(len(texts), self.dim).astype(np.float32)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs / norms

class TestPerformanceBenchmarks(unittest.TestCase):
    def test_database_health_status_caching(self):
        """Verify health status caching serves sub-millisecond repeated probes."""
        h1 = db_manager.get_health_status(force_refresh=True)
        self.assertTrue(h1.connected)

        t0 = time.perf_counter()
        for _ in range(100):
            h_cached = db_manager.get_health_status(force_refresh=False)
            self.assertEqual(h_cached.connected, True)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0 / 100.0
        print(f"\n  [Benchmark] DB Health Cached Probe: {elapsed_ms:.4f} ms/probe")
        self.assertLess(elapsed_ms, 0.1)

    def test_vectorized_semantic_cache_speed(self):
        """Verify vectorized semantic cache lookup throughput across 200 items."""
        mock_model = MockModel()
        cache = SemanticCache(mock_model, similarity_threshold=0.85, max_size=500)

        for i in range(200):
            cache.store(f"Question number {i} about campus policies", f"Answer {i}", [], 0.95)

        self.assertEqual(len(cache), 200)

        t0 = time.perf_counter()
        lookups = 200
        for i in range(lookups):
            cache.lookup(f"Question number {i} about campus policies")
        total_time_ms = (time.perf_counter() - t0) * 1000.0
        avg_lookup_ms = total_time_ms / lookups
        ops_sec = lookups * 1000.0 / total_time_ms
        print(f"  [Benchmark] Vectorized Cache Lookup: {avg_lookup_ms:.4f} ms/lookup ({ops_sec:.0f} lookups/sec)")
        self.assertLess(avg_lookup_ms, 1.0)

    def test_precompiled_symbolic_gatekeeper_throughput(self):
        """Verify pre-compiled symbolic gatekeeper throughput across 1,000 queries."""
        gatekeeper = SymbolicGatekeeper()
        queries = [
            "What is my attendance percentage?",
            "What is my current GPA in semester 3?",
            "What are the library timings and holiday schedule?",
            "Is my attendance enough for semester exams according to college policy?",
            "Who is the head of CSE department?",
            "Suggest students for Google backend role",
            "Which company roles match my profile?",
            "Hello there, good morning!",
        ]

        t0 = time.perf_counter()
        iterations = 125  # 125 * 8 = 1,000 queries
        for _ in range(iterations):
            for q in queries:
                gatekeeper.analyze(q)
        total_queries = iterations * len(queries)
        total_time_sec = time.perf_counter() - t0
        qps = total_queries / total_time_sec
        avg_ms = (total_time_sec / total_queries) * 1000.0
        print(f"  [Benchmark] Pre-Compiled Symbolic Gatekeeper: {qps:.0f} QPS ({avg_ms:.3f} ms/query)")
        self.assertGreater(qps, 500)

    def test_placement_engine_matching_speed(self):
        """Verify candidate-to-role matching throughput with memoization."""
        t0 = time.perf_counter()
        iterations = 50
        for _ in range(iterations):
            suggest_students_for_opening("OPN-GOOG-01", top_n=5)
            suggest_openings_for_student("U101", top_n=5)
        total_ops = iterations * 2
        total_time_ms = (time.perf_counter() - t0) * 1000.0
        avg_ms = total_time_ms / total_ops
        print(f"  [Benchmark] Placement Engine Match Rate: {avg_ms:.3f} ms/evaluation")
        self.assertLess(avg_ms, 35.0)

if __name__ == "__main__":
    unittest.main()
