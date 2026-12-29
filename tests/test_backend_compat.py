"""Tests for upgraded backward-compatible ``backend`` modules and API guards."""
from __future__ import annotations

import json
import unittest

from backend.algorithms import ALGORITHMS, compress_with_algorithm, sha256_hash
from backend.analysis import analyze_file_characteristics, calculate_shannon_entropy
from backend.engine import CompressionEngine


class TestBackendCompat(unittest.TestCase):
    def test_analysis_is_json_serializable_without_numpy(self) -> None:
        data = b"ABRACADABRA" * 100
        info = analyze_file_characteristics(data)
        self.assertAlmostEqual(info["entropy"], calculate_shannon_entropy(data), places=12)
        parsed = json.loads(json.dumps(info, allow_nan=False))
        self.assertEqual(parsed["size"], len(data))
        self.assertEqual(len(parsed["byte_distribution"]), 256)

    def test_compress_with_algorithm_uses_sha256(self) -> None:
        data = b"compression test payload " * 100
        res = compress_with_algorithm(data, "zlib", 6)
        self.assertTrue(res.verified)
        self.assertEqual(res.sha256_original, sha256_hash(data))
        self.assertEqual(res.sha256_roundtrip, sha256_hash(data))
        self.assertGreater(res.ratio, 1.0)
        self.assertGreater(res.compression_time, 0.0)

    def test_engine_sequential_and_rejects_unknown(self) -> None:
        engine = CompressionEngine(trials=2, warmup=1, measure_memory=False)
        self.assertIn("huffman", ALGORITHMS)
        results = engine.benchmark_all(b"ABCD" * 200, ["store", "rle", "zlib-6"])
        self.assertEqual(len(results), 3)
        self.assertTrue(all(r["verified_lossless"] for r in results))
        with self.assertRaises(ValueError):
            engine.benchmark_all(b"abc", ["nonexistent-codec"])


if __name__ == "__main__":
    unittest.main()
