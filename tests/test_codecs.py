"""Lossless round-trip and corrupt-stream tests for ALL codecs."""
from __future__ import annotations

import hashlib
import random
import unittest

from compressionlab.codecs import list_codecs
from compressionlab.codecs.pure import (
    bwt_mtf_compress,
    bwt_mtf_decompress,
    huffman_compress,
    huffman_decompress,
    lz77_compress,
    lz77_decompress,
    rle_compress,
    rle_decompress,
)
from compressionlab.corpora import generate_corpus


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class TestAllCodecsRoundTrip(unittest.TestCase):
    def setUp(self) -> None:
        self.cases = {
            "empty": b"",
            "one_byte_ascii": b"Z",
            "one_byte_null": b"\x00",
            "two_bytes_extremes": b"\x00\xff",
            "run_boundary_128": b"A" * 128 + b"B" * 130 + b"C" * 131 + b"D" * 3,
            "all_256_bytes": bytes(range(256)),
            "all_256_repeated": bytes(range(256)) * 8,
            "binary_mixed": bytes([0x00, 0xFF, 0x00, 0x00, 0x00, 0xAA, 0x55, 0xFE]) * 250,
            "unicode_utf8": "Shannon Entropy: H₀(X) ≥ H₁(Xₜ|Xₜ₋₁) — 日本語 🚀\n".encode("utf-8") * 40,
            "skewed_english": generate_corpus("skewed_english", size=4096, seed=7),
            "periodic_dna": generate_corpus("periodic_dna", size=4096, seed=7),
            "structured_json": generate_corpus("structured_json", size=4096, seed=7),
            "binary_telemetry": generate_corpus("binary_telemetry", size=4096, seed=7),
            "random_prng": random.Random(1337).randbytes(4096),
            "large_repetitive": (b"0123456789ABCDEF" * 2048),  # 32 KiB (> BWT 8 KiB & LZ77 4 KiB windows!)
        }

    def test_roundtrip_every_available_codec(self) -> None:
        codecs = list_codecs(include_unavailable=False)
        self.assertGreaterEqual(len(codecs), 16)
        for spec in codecs:
            for case_name, payload in self.cases.items():
                with self.subTest(codec=spec.codec_id, case=case_name):
                    compressed = spec.compress(payload)
                    self.assertIsInstance(compressed, bytes)
                    decompressed = spec.decompress(compressed)
                    self.assertEqual(len(decompressed), len(payload))
                    self.assertEqual(_sha256(decompressed), _sha256(payload))
                    self.assertEqual(decompressed, payload)

    def test_large_repetitive_stdlib_codecs(self) -> None:
        payload = b"COMPRESSIONLAB" * 10_000  # 140 KB
        expected_hash = _sha256(payload)
        for spec in list_codecs():
            if spec.family in ("stdlib_c", "optional_c"):
                with self.subTest(codec=spec.codec_id):
                    c = spec.compress(payload)
                    self.assertLess(len(c), len(payload) // 20)
                    rt = spec.decompress(c)
                    self.assertEqual(_sha256(rt), expected_hash)

    def test_packbits_rle_worst_case_bound(self) -> None:
        # Incompressible bytes must NOT double (classic naive RLE bug).
        rng_data = random.Random(99).randbytes(8192)
        c = rle_compress(rng_data)
        self.assertLess(len(c), int(len(rng_data) * 1.02))  # ~0.78% overhead + 8B header

    def test_huffman_beats_raw_on_skewed_and_approaches_h0(self) -> None:
        data = b"A" * 5000 + b"B" * 2000 + b"C" * 1000 + b"D" * 1000
        c = huffman_compress(data)
        bpb = (len(c) * 8) / len(data)
        self.assertLess(bpb, 2.0)

    def test_lz77_and_bwt_beat_h0_on_periodic_dna(self) -> None:
        data = b"ACGT" * 2048  # H0 = 2.0 bpb, H1 = 0.0 bpb
        huff_size = len(huffman_compress(data))
        lz_size = len(lz77_compress(data))
        bwt_size = len(bwt_mtf_compress(data))
        self.assertLess(lz_size, huff_size // 2)
        self.assertLess(bwt_size, huff_size // 10)

    def test_corrupt_and_truncated_streams_raise_value_error(self) -> None:
        sample = b"hello world hello world hello world" * 10
        pairs = [
            ("rle", rle_compress(sample), rle_decompress),
            ("huffman", huffman_compress(sample), huffman_decompress),
            ("lz77", lz77_compress(sample), lz77_decompress),
            ("bwt-mtf", bwt_mtf_compress(sample), bwt_mtf_decompress),
        ]
        for name, blob, dec in pairs:
            with self.subTest(codec=name, kind="bad_magic"):
                with self.assertRaises(ValueError):
                    dec(b"XXXX" + blob[4:])
            with self.subTest(codec=name, kind="short_header"):
                with self.assertRaises(ValueError):
                    dec(b"CL")
            with self.subTest(codec=name, kind="truncated_payload"):
                with self.assertRaises(ValueError):
                    dec(blob[:-1])

    def test_bwt_multi_block_exact_boundary(self) -> None:
        # Test exact 8192-byte block boundary and 8193 bytes.
        for size in (8191, 8192, 8193, 16384):
            payload = generate_corpus("binary_telemetry", size=size, seed=11)
            self.assertEqual(bwt_mtf_decompress(bwt_mtf_compress(payload)), payload)

    def test_malformed_huffman_duplicate_and_oversubscribed_tables_rejected(self) -> None:
        import struct

        # Duplicate symbol 'A' (0x41) with length 1
        dup = b"CLPH" + struct.pack(">I", 2) + bytes([0x02, 1, 0x41, 1, 0x41, 1, 0x00])
        with self.assertRaises(ValueError):
            huffman_decompress(dup)

        # Over-subscribed code lengths: 3 symbols all of length 1 (impossible binary prefix code!)
        oversub = b"CLPH" + struct.pack(">I", 3) + bytes([0x02, 2, 0x41, 1, 0x42, 1, 0x43, 1, 0x00])
        with self.assertRaises(ValueError):
            huffman_decompress(oversub)

    def test_malformed_bwt_oversized_block_header_rejected(self) -> None:
        import struct

        evil = b"CLPB" + struct.pack(">I", 100) + struct.pack(">IIII", 99_999, 0, 1, 1) + b"\x00"
        with self.assertRaises(ValueError):
            bwt_mtf_decompress(evil)


if __name__ == "__main__":
    unittest.main()
