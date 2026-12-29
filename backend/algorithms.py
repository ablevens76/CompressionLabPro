"""Backward-compatible codec wrappers using perf_counter, SHA-256, and graceful fallbacks."""
from __future__ import annotations

import hashlib
import time
from typing import Dict, Optional, Tuple

from compressionlab.codecs import (
    BROTLI_AVAILABLE,
    CODEC_REGISTRY,
    LZ4_AVAILABLE,
    ZSTD_AVAILABLE,
    get_codec,
)


def sha256_hash(data: bytes) -> str:
    """Calculate SHA-256 digest (replaces legacy MD5 check)."""
    return hashlib.sha256(data).hexdigest()


class CompressionResult:
    """Measured result of a single compression + lossless SHA-256 round-trip."""

    def __init__(
        self,
        algorithm: str,
        level: Optional[int],
        original_size: int,
        compressed_size: int,
        compression_time: float,
        decompression_time: float,
        verified: bool,
        sha256_original: str = "",
        sha256_roundtrip: str = "",
    ) -> None:
        self.algorithm = algorithm
        self.level = level
        self.original_size = original_size
        self.compressed_size = compressed_size
        self.compression_time = compression_time
        self.decompression_time = decompression_time
        self.verified = verified
        self.sha256_original = sha256_original
        self.sha256_roundtrip = sha256_roundtrip
        if original_size == 0:
            self.ratio = 1.0 if compressed_size == 0 else 0.0
            self.bits_per_byte = 0.0
            self.space_savings_pct = 0.0
        else:
            self.ratio = (original_size / compressed_size) if compressed_size > 0 else 0.0
            self.bits_per_byte = (compressed_size * 8.0) / original_size
            self.space_savings_pct = ((original_size - compressed_size) / original_size) * 100.0
        # Decimal MB/s (10^6 bytes/s) using monotonic perf_counter duration
        self.throughput = ((original_size / 1_000_000.0) / compression_time) if compression_time > 0 else 0.0
        self.decomp_throughput = ((original_size / 1_000_000.0) / decompression_time) if decompression_time > 0 else 0.0


def _run_codec(data: bytes, codec_id: str) -> Tuple[bytes, float, float, bool, str, str]:
    spec = get_codec(codec_id)
    if not spec.available:
        raise RuntimeError(spec.unavailable_reason or f"{codec_id} is not available")
    t0 = time.perf_counter()
    compressed = spec.compress(data)
    comp_time = max(0.0, time.perf_counter() - t0)

    t1 = time.perf_counter()
    decompressed = spec.decompress(compressed)
    decomp_time = max(0.0, time.perf_counter() - t1)

    orig_hash = sha256_hash(data)
    rt_hash = sha256_hash(decompressed)
    verified = (len(decompressed) == len(data)) and (decompressed == data) and (orig_hash == rt_hash)
    return compressed, comp_time, decomp_time, verified, orig_hash, rt_hash


def compress_with_algorithm(data: bytes, algorithm: str, level: Optional[int] = None) -> CompressionResult:
    """Compress ``data`` using a registry codec ID or ``(algorithm, level)`` pair."""
    if algorithm in CODEC_REGISTRY and level is None:
        codec_id = algorithm
    elif algorithm == "lz4":
        codec_id = "lz4-hc" if (level is not None and level > 0) else "lz4-fast"
    elif level is not None and f"{algorithm}-{level}" in CODEC_REGISTRY:
        codec_id = f"{algorithm}-{level}"
    elif algorithm in CODEC_REGISTRY:
        codec_id = algorithm
    else:
        raise ValueError(f"Unknown algorithm: {algorithm!r} (level={level!r})")

    spec = get_codec(codec_id)
    compressed, comp_time, decomp_time, verified, orig_hash, rt_hash = _run_codec(data, codec_id)
    return CompressionResult(
        algorithm=spec.algorithm,
        level=spec.level,
        original_size=len(data),
        compressed_size=len(compressed),
        compression_time=comp_time,
        decompression_time=decomp_time,
        verified=verified,
        sha256_original=orig_hash,
        sha256_roundtrip=rt_hash,
    )


ALGORITHMS: Dict[str, Dict[str, object]] = {
    cid: {
        "name": spec.name,
        "algorithm": spec.algorithm,
        "level": spec.level,
        "family": spec.family,
        "description": spec.description,
        "available": spec.available,
    }
    for cid, spec in CODEC_REGISTRY.items()
}

__all__ = [
    "ALGORITHMS",
    "CompressionResult",
    "ZSTD_AVAILABLE",
    "BROTLI_AVAILABLE",
    "LZ4_AVAILABLE",
    "sha256_hash",
    "compress_with_algorithm",
]
