"""Tests for benchmark runner statistics, Pareto frontier, memory, and corpora."""
from __future__ import annotations

import unittest

from compressionlab.benchmark import benchmark_corpus, benchmark_data, sha256_hex
from compressionlab.corpora import generate_corpus, list_corpora


class TestBenchmarkAndCorpora(unittest.TestCase):
    def test_corpora_deterministic_and_unique(self) -> None:
        specs = list_corpora()
        self.assertEqual(len(specs), 6)
        for spec in specs:
            a = generate_corpus(spec.corpus_id, size=2048, seed=42)
            b = generate_corpus(spec.corpus_id, size=2048, seed=42)
            self.assertEqual(len(a), 2048)
            self.assertEqual(a, b)
            self.assertEqual(sha256_hex(a), sha256_hex(b))

    def test_invalid_corpus_or_size(self) -> None:
        with self.assertRaises(ValueError):
            generate_corpus("does_not_exist")
        with self.assertRaises(ValueError):
            generate_corpus("constant", size=-5)

    def test_benchmark_stats_and_sha256_verification(self) -> None:
        entry = benchmark_corpus(
            "periodic_dna",
            size=4096,
            seed=42,
            codec_ids=["store", "rle", "huffman", "lz77", "zlib-6"],
            trials=4,
            warmup=1,
            measure_memory=True,
        )
        self.assertEqual(len(entry.results), 5)
        self.assertTrue(all(r.verified_lossless for r in entry.results))
        self.assertTrue(all(r.trials == 4 and r.warmup == 1 for r in entry.results))
        self.assertTrue(all(r.comp_time_std_s >= 0.0 for r in entry.results))
        self.assertTrue(all(r.comp_time_min_s <= r.comp_time_median_s <= r.comp_time_max_s for r in entry.results))
        self.assertGreater(len(entry.pareto_codecs), 0)

        # Store baseline must be exactly 1.0x and 8.0 bpb
        store = next(r for r in entry.results if r.codec_id == "store")
        self.assertAlmostEqual(store.ratio, 1.0, places=9)
        self.assertAlmostEqual(store.bits_per_byte, 8.0, places=9)
        self.assertAlmostEqual(store.space_savings_pct, 0.0, places=9)
        self.assertFalse(store.expanded)

        # Pure-Python codec must record > 0 Python heap peak bytes
        lz = next(r for r in entry.results if r.codec_id == "lz77")
        self.assertGreater(lz.peak_python_heap_compress_bytes, 0)

    def test_incompressible_random_marks_expansion_and_store_wins(self) -> None:
        entry = benchmark_corpus(
            "random_prng",
            size=16_384,
            seed=42,
            codec_ids=["store", "rle", "huffman", "lz77", "zlib-6", "bz2-9", "lzma-6"],
            trials=2,
            warmup=1,
            measure_memory=False,
        )
        self.assertEqual(entry.winner_ratio_codec, "store")
        non_store = [r for r in entry.results if r.codec_id != "store"]
        self.assertTrue(all(r.expanded for r in non_store))
        self.assertTrue(all(r.space_savings_pct < 0.0 for r in non_store))
        self.assertTrue(all(r.bits_per_byte > 8.0 for r in non_store))
        self.assertEqual(entry.analysis.recommendation, "store")

    def test_empty_input_benchmark_safe(self) -> None:
        entry = benchmark_data(
            b"",
            label="empty",
            codec_ids=["store", "rle", "huffman", "lz77", "bwt-mtf", "zlib-6", "gzip-6"],
            trials=2,
            warmup=0,
            measure_memory=True,
        )
        self.assertTrue(all(r.verified_lossless for r in entry.results))
        self.assertEqual(entry.winner_ratio_codec, "store")
        store = next(r for r in entry.results if r.codec_id == "store")
        self.assertEqual(store.compressed_size, 0)
        self.assertFalse(store.expanded)

    def test_invalid_trials_or_warmup(self) -> None:
        with self.assertRaises(ValueError):
            benchmark_data(b"abc", trials=0)
        with self.assertRaises(ValueError):
            benchmark_data(b"abc", warmup=-1)


if __name__ == "__main__":
    unittest.main()
