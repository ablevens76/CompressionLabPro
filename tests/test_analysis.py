"""Rigorous tests for Shannon H0, Markov H1, chi-square, bounds, and recommendations."""
from __future__ import annotations

import json
import math
import random
import unittest

from compressionlab.analysis import (
    analyze_bytes,
    calculate_conditional_entropy_h1,
    calculate_shannon_entropy,
    recommend_algorithm,
)


class TestEntropyAnalysis(unittest.TestCase):
    def test_empty_bytes(self) -> None:
        a = analyze_bytes(b"")
        self.assertEqual(a.size, 0)
        self.assertEqual(a.entropy_h0, 0.0)
        self.assertEqual(a.entropy_h0_miller_madow, 0.0)
        self.assertEqual(a.entropy_h1, 0.0)
        self.assertEqual(a.mutual_info_bpb, 0.0)
        self.assertEqual(a.unique_bytes, 0)
        self.assertIsNone(a.most_common_byte)
        self.assertEqual(a.h0_bound_bytes, 0)
        self.assertEqual(a.h1_bound_bytes, 0)
        self.assertFalse(a.chi_square_valid)
        self.assertIsNone(a.chi_square_uniform)
        self.assertEqual(a.recommendation, "store")

    def test_single_byte_and_constant(self) -> None:
        a1 = analyze_bytes(b"\x00")
        self.assertEqual(a1.entropy_h0, 0.0)
        self.assertEqual(a1.unique_bytes, 1)
        self.assertEqual(a1.most_common_byte, 0)
        self.assertTrue(a1.h1_bias_warning)

        ac = analyze_bytes(b"A" * 4096)
        self.assertEqual(ac.entropy_h0, 0.0)
        self.assertEqual(ac.entropy_h0_miller_madow, 0.0)
        self.assertEqual(ac.entropy_h1, 0.0)
        self.assertEqual(ac.avg_run_length, 4096.0)
        self.assertEqual(ac.redundancy_h0_pct, 100.0)
        self.assertAlmostEqual(ac.effective_alphabet_size, 1.0, places=9)

    def test_exact_uniform_256(self) -> None:
        data = bytes(range(256)) * 16  # 4096 bytes, exact uniform counts=16 each
        a = analyze_bytes(data)
        self.assertAlmostEqual(a.entropy_h0, 8.0, places=12)
        self.assertAlmostEqual(a.effective_alphabet_size, 256.0, places=9)
        self.assertEqual(a.h0_bound_bytes, 4096)
        self.assertTrue(a.chi_square_valid)
        self.assertIsNotNone(a.chi_square_uniform)
        assert a.chi_square_uniform is not None
        self.assertAlmostEqual(a.chi_square_uniform, 0.0, places=9)
        self.assertEqual(a.recommendation, "store")

    def test_exact_binary_50_50_and_skewed(self) -> None:
        self.assertAlmostEqual(calculate_shannon_entropy(b"\x00\xff" * 500), 1.0, places=12)
        # 75% 'A', 25% 'B' => -0.75 log2(0.75) - 0.25 log2(0.25)
        expected = -(0.75 * math.log2(0.75) + 0.25 * math.log2(0.25))
        data = b"A" * 300 + b"B" * 100
        self.assertAlmostEqual(calculate_shannon_entropy(data), expected, places=12)

    def test_periodic_dna_h1_collapses_below_h0(self) -> None:
        data = b"ACGT" * 1000  # 4000 bytes
        h0 = calculate_shannon_entropy(data)
        h1, h_joint, h_prev, mi = calculate_conditional_entropy_h1(data)
        self.assertAlmostEqual(h0, 2.0, places=12)
        self.assertAlmostEqual(h_prev, 2.0, places=6)
        self.assertAlmostEqual(h_joint, 2.0, places=6)
        self.assertAlmostEqual(h1, 0.0, places=6)
        self.assertAlmostEqual(mi, 2.0, places=6)

        a = analyze_bytes(data, available_codecs=["store", "rle", "huffman", "lz77", "zlib-9"])
        self.assertFalse(a.h1_bias_warning)
        self.assertIn(a.recommendation, {"zstd-10", "lzma-6", "bz2-9", "zlib-9", "lz77"})

    def test_random_prng_incompressible_and_bias_warning(self) -> None:
        # Small random sample triggers bigram sufficiency bias warning
        small = random.Random(1).randbytes(1024)
        a_small = analyze_bytes(small)
        self.assertTrue(a_small.h1_bias_warning)
        self.assertGreater(a_small.entropy_h0, 7.6)

        # Larger random sample approaches 8.0 bpb and recommends 'store'
        large = random.Random(2).randbytes(32_768)
        a_large = analyze_bytes(large)
        self.assertGreater(a_large.entropy_h0, 7.98)
        self.assertTrue(a_large.chi_square_valid)
        self.assertIsNotNone(a_large.chi_square_z_score)
        self.assertLess(abs(a_large.chi_square_z_score or 99.0), 4.0)
        self.assertEqual(a_large.recommendation, "store")

    def test_miller_madow_increases_entropy_estimate(self) -> None:
        data = bytes(range(100))  # K=100, N=100
        a = analyze_bytes(data)
        self.assertGreater(a.entropy_h0_miller_madow, a.entropy_h0)
        self.assertLessEqual(a.entropy_h0_miller_madow, 8.0)

    def test_json_serializable_strict(self) -> None:
        a = analyze_bytes(b"\x00\x01\x02hello" * 200)
        encoded = json.dumps(a.to_dict(), allow_nan=False)
        decoded = json.loads(encoded)
        self.assertEqual(decoded["size"], a.size)
        self.assertIsInstance(decoded["unique_bytes"], int)

    def test_recommend_tiny_payload_store(self) -> None:
        cid, reason = recommend_algorithm(1.5, 12, avg_run_length=1.2)
        self.assertEqual(cid, "store")
        self.assertIn("Tiny", reason)


if __name__ == "__main__":
    unittest.main()
