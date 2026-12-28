"""Unified codec registry combining pure-Python, stdlib C, and optional C codecs."""
from __future__ import annotations

from typing import Dict, List

from compressionlab.codecs.native import (
    BROTLI_AVAILABLE,
    LZ4_AVAILABLE,
    ZSTD_AVAILABLE,
    CodecSpec,
    build_native_registry,
)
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


def _build_registry() -> Dict[str, CodecSpec]:
    registry: Dict[str, CodecSpec] = {}
    native = build_native_registry()
    # Baseline first
    registry["store"] = native.pop("store")

    # Educational pure-Python reference codecs
    for spec in (
        CodecSpec(
            codec_id="rle",
            name="RLE (PackBits)",
            algorithm="rle",
            level=0,
            family="pure_python",
            description="Tagged byte run-length coding; worst-case +0.78% vs +100% naive RLE.",
            compress=rle_compress,
            decompress=rle_decompress,
        ),
        CodecSpec(
            codec_id="huffman",
            name="Huffman (Canonical)",
            algorithm="huffman",
            level=0,
            family="pure_python",
            description="Zero-order prefix-free entropy coder illustrating the H0 Shannon bound.",
            compress=huffman_compress,
            decompress=huffman_decompress,
        ),
        CodecSpec(
            codec_id="lz77",
            name="LZ77 / LZSS (4 KB)",
            algorithm="lz77",
            level=0,
            family="pure_python",
            description="Sliding-window dictionary coder with 3-byte hash chains & flag bytes.",
            compress=lz77_compress,
            decompress=lz77_decompress,
        ),
        CodecSpec(
            codec_id="bwt-mtf",
            name="BWT + MTF + RLE + Huff",
            algorithm="bwt-mtf",
            level=0,
            family="pure_python",
            description="8 KB block Burrows-Wheeler (prefix-doubling SA) + MTF + RLE + Huffman.",
            compress=bwt_mtf_compress,
            decompress=bwt_mtf_decompress,
        ),
    ):
        registry[spec.codec_id] = spec

    # Stdlib and optional C codecs
    registry.update(native)
    return registry


CODEC_REGISTRY: Dict[str, CodecSpec] = _build_registry()


def get_codec(codec_id: str) -> CodecSpec:
    if codec_id not in CODEC_REGISTRY:
        valid = ", ".join(CODEC_REGISTRY.keys())
        raise ValueError(f"Unknown codec '{codec_id}'. Available: {valid}")
    return CODEC_REGISTRY[codec_id]


def list_codecs(*, include_unavailable: bool = False) -> List[CodecSpec]:
    specs = list(CODEC_REGISTRY.values())
    if include_unavailable:
        return specs
    return [s for s in specs if s.available]


__all__ = [
    "CodecSpec",
    "CODEC_REGISTRY",
    "ZSTD_AVAILABLE",
    "BROTLI_AVAILABLE",
    "LZ4_AVAILABLE",
    "get_codec",
    "list_codecs",
]
