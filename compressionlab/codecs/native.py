"""Stdlib and optional native C-extension compression codec wrappers."""
from __future__ import annotations

import bz2
import gzip
import lzma
import zlib
from dataclasses import dataclass
from typing import Callable, Dict, Optional

# Optional native C-extension codecs (graceful degradation if missing)
try:
    import zstandard as _zstd
    ZSTD_AVAILABLE = True
except ImportError:
    _zstd = None  # type: ignore[assignment]
    ZSTD_AVAILABLE = False

try:
    import brotli as _brotli
    BROTLI_AVAILABLE = True
except ImportError:
    _brotli = None  # type: ignore[assignment]
    BROTLI_AVAILABLE = False

try:
    import lz4.frame as _lz4_frame
    LZ4_AVAILABLE = True
except ImportError:
    _lz4_frame = None  # type: ignore[assignment]
    LZ4_AVAILABLE = False


@dataclass(frozen=True)
class CodecSpec:
    """Unified codec descriptor supporting pure-Python, stdlib C, and optional C libraries."""

    codec_id: str
    name: str
    algorithm: str
    level: Optional[int]
    family: str  # "baseline" | "pure_python" | "stdlib_c" | "optional_c"
    description: str
    compress: Callable[[bytes], bytes]
    decompress: Callable[[bytes], bytes]
    available: bool = True
    unavailable_reason: Optional[str] = None


def _make_store() -> CodecSpec:
    return CodecSpec(
        codec_id="store",
        name="Store (Baseline)",
        algorithm="store",
        level=0,
        family="baseline",
        description="Uncompressed identity copy (1.000x, 8.000 bpb reference baseline).",
        compress=lambda d: bytes(d),
        decompress=lambda d: bytes(d),
    )


def _make_zlib(level: int, label: str, desc: str) -> CodecSpec:
    return CodecSpec(
        codec_id=f"zlib-{level}",
        name=f"zlib ({label})",
        algorithm="zlib",
        level=level,
        family="stdlib_c",
        description=desc,
        compress=lambda d, lvl=level: zlib.compress(d, level=lvl),
        decompress=zlib.decompress,
    )


def _make_gzip(level: int, label: str, desc: str) -> CodecSpec:
    # mtime=0 makes gzip output deterministic across repeated runs/timestamps!
    return CodecSpec(
        codec_id=f"gzip-{level}",
        name=f"Gzip ({label})",
        algorithm="gzip",
        level=level,
        family="stdlib_c",
        description=desc,
        compress=lambda d, lvl=level: gzip.compress(d, compresslevel=lvl, mtime=0),
        decompress=gzip.decompress,
    )


def _make_bz2(level: int, label: str, desc: str) -> CodecSpec:
    return CodecSpec(
        codec_id=f"bz2-{level}",
        name=f"bzip2 ({label})",
        algorithm="bz2",
        level=level,
        family="stdlib_c",
        description=desc,
        compress=lambda d, lvl=level: bz2.compress(d, compresslevel=lvl),
        decompress=bz2.decompress,
    )


def _make_lzma(level: int, label: str, desc: str) -> CodecSpec:
    return CodecSpec(
        codec_id=f"lzma-{level}",
        name=f"LZMA ({label})",
        algorithm="lzma",
        level=level,
        family="stdlib_c",
        description=desc,
        compress=lambda d, lvl=level: lzma.compress(d, preset=lvl),
        decompress=lzma.decompress,
    )


def _make_zstd(level: int, label: str, desc: str) -> CodecSpec:
    if not ZSTD_AVAILABLE:
        def _missing(_d: bytes) -> bytes:
            raise RuntimeError("zstandard is not installed (pip install zstandard)")
        return CodecSpec(
            codec_id=f"zstd-{level}",
            name=f"Zstd ({label})",
            algorithm="zstd",
            level=level,
            family="optional_c",
            description=desc,
            compress=_missing,
            decompress=_missing,
            available=False,
            unavailable_reason="Install optional package 'zstandard'",
        )

    cctx = _zstd.ZstdCompressor(level=level)
    dctx = _zstd.ZstdDecompressor()
    return CodecSpec(
        codec_id=f"zstd-{level}",
        name=f"Zstd ({label})",
        algorithm="zstd",
        level=level,
        family="optional_c",
        description=desc,
        compress=cctx.compress,
        decompress=dctx.decompress,
        available=True,
    )


def _make_brotli(level: int, label: str, desc: str) -> CodecSpec:
    if not BROTLI_AVAILABLE:
        def _missing(_d: bytes) -> bytes:
            raise RuntimeError("brotli is not installed (pip install brotli)")
        return CodecSpec(
            codec_id=f"brotli-{level}",
            name=f"Brotli ({label})",
            algorithm="brotli",
            level=level,
            family="optional_c",
            description=desc,
            compress=_missing,
            decompress=_missing,
            available=False,
            unavailable_reason="Install optional package 'brotli'",
        )

    return CodecSpec(
        codec_id=f"brotli-{level}",
        name=f"Brotli ({label})",
        algorithm="brotli",
        level=level,
        family="optional_c",
        description=desc,
        compress=lambda d, q=level: _brotli.compress(d, quality=q),
        decompress=_brotli.decompress,
        available=True,
    )


def _make_lz4(codec_id: str, name: str, level: int, desc: str) -> CodecSpec:
    if not LZ4_AVAILABLE:
        def _missing(_d: bytes) -> bytes:
            raise RuntimeError("lz4 is not installed (pip install lz4)")
        return CodecSpec(
            codec_id=codec_id,
            name=name,
            algorithm="lz4",
            level=level,
            family="optional_c",
            description=desc,
            compress=_missing,
            decompress=_missing,
            available=False,
            unavailable_reason="Install optional package 'lz4'",
        )

    comp_level = _lz4_frame.COMPRESSIONLEVEL_MINHC if level == 9 else (
        _lz4_frame.COMPRESSIONLEVEL_MAX if level == 12 else _lz4_frame.COMPRESSIONLEVEL_MIN
    )
    return CodecSpec(
        codec_id=codec_id,
        name=name,
        algorithm="lz4",
        level=level,
        family="optional_c",
        description=desc,
        compress=lambda d, lvl=comp_level: _lz4_frame.compress(d, compression_level=lvl),
        decompress=_lz4_frame.decompress,
        available=True,
    )


def build_native_registry() -> Dict[str, CodecSpec]:
    specs = [
        _make_store(),
        _make_zlib(1, "Level 1", "DEFLATE fast (stdlib C)."),
        _make_zlib(6, "Level 6", "DEFLATE default balanced (stdlib C)."),
        _make_zlib(9, "Level 9", "DEFLATE maximum (stdlib C)."),
        _make_gzip(1, "Level 1", "RFC 1952 gzip fast, deterministic mtime=0 (stdlib C)."),
        _make_gzip(6, "Level 6", "RFC 1952 gzip default, deterministic mtime=0 (stdlib C)."),
        _make_gzip(9, "Level 9", "RFC 1952 gzip maximum, deterministic mtime=0 (stdlib C)."),
        _make_bz2(1, "Level 1", "BWT + MTF + Huffman, 100 KB block (stdlib C)."),
        _make_bz2(5, "Level 5", "BWT + MTF + Huffman, 500 KB block (stdlib C)."),
        _make_bz2(9, "Level 9", "BWT + MTF + Huffman, 900 KB block (stdlib C)."),
        _make_lzma(0, "Preset 0", "XZ/LZMA2 fast preset (stdlib C)."),
        _make_lzma(6, "Preset 6", "XZ/LZMA2 default preset (stdlib C)."),
        _make_lzma(9, "Preset 9", "XZ/LZMA2 maximum preset (stdlib C)."),
        _make_lz4("lz4-fast", "LZ4 (Fast)", 0, "Ultra-fast LZ77 frame codec (optional C)."),
        _make_lz4("lz4-hc", "LZ4 (HC)", 9, "High-compression LZ4 frame codec (optional C)."),
        _make_zstd(1, "Level 1", "Zstandard fast (optional C)."),
        _make_zstd(3, "Level 3", "Zstandard default (optional C)."),
        _make_zstd(10, "Level 10", "Zstandard high ratio (optional C)."),
        _make_zstd(19, "Level 19", "Zstandard very high ratio (optional C)."),
        _make_brotli(1, "Quality 1", "Brotli fast web compression (optional C)."),
        _make_brotli(6, "Quality 6", "Brotli balanced web compression (optional C)."),
        _make_brotli(11, "Quality 11", "Brotli maximum web compression (optional C)."),
    ]
    return {s.codec_id: s for s in specs}
