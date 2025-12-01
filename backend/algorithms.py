"""
Compression Algorithms Module
==============================
Wrappers for real compression algorithms with lossless verification.

All algorithms guarantee bit-perfect decompression (verified via MD5).
"""

import hashlib
import zstandard as zstd
import gzip
import lzma
import time
from typing import Dict, Any, Tuple

try:
    import brotli
    BROTLI_AVAILABLE = True
except ImportError:
    BROTLI_AVAILABLE = False
    print("Warning: Brotli not available. Install with: pip install brotli")

try:
    import lz4.frame
    LZ4_AVAILABLE = True
except ImportError:
    LZ4_AVAILABLE = False
    print("Warning: LZ4 not available. Install with: pip install lz4")


class CompressionResult:
    """Result of a compression operation"""
    def __init__(self, algorithm: str, level: int, original_size: int, 
                 compressed_size: int, compression_time: float, 
                 decompression_time: float, verified: bool):
        self.algorithm = algorithm
        self.level = level
        self.original_size = original_size
        self.compressed_size = compressed_size
        self.compression_time = compression_time
        self.decompression_time = decompression_time
        self.verified = verified
        self.ratio = original_size / compressed_size if compressed_size > 0 else 0
        self.throughput = (original_size / (1024 * 1024)) / compression_time if compression_time > 0 else 0
        self.efficiency = self.ratio / compression_time if compression_time > 0 else 0


def md5_hash(data: bytes) -> str:
    """Calculate MD5 hash of data"""
    return hashlib.md5(data).hexdigest()


def compress_zstd(data: bytes, level: int = 22) -> Tuple[bytes, float, float, bool]:
    """Compress with Zstandard"""
    # Compress
    start = time.time()
    cctx = zstd.ZstdCompressor(level=level)
    compressed = cctx.compress(data)
    compression_time = time.time() - start
    
    # Decompress and verify
    start = time.time()
    dctx = zstd.ZstdDecompressor()
    decompressed = dctx.decompress(compressed)
    decompression_time = time.time() - start
    
    verified = md5_hash(data) == md5_hash(decompressed)
    
    return compressed, compression_time, decompression_time, verified


def compress_brotli(data: bytes, level: int = 11) -> Tuple[bytes, float, float, bool]:
    """Compress with Brotli"""
    if not BROTLI_AVAILABLE:
        raise RuntimeError("Brotli is not installed")
    
    # Compress
    start = time.time()
    compressed = brotli.compress(data, quality=level)
    compression_time = time.time() - start
    
    # Decompress and verify
    start = time.time()
    decompressed = brotli.decompress(compressed)
    decompression_time = time.time() - start
    
    verified = md5_hash(data) == md5_hash(decompressed)
    
    return compressed, compression_time, decompression_time, verified


def compress_lz4(data: bytes, high_compression: bool = False) -> Tuple[bytes, float, float, bool]:
    """Compress with LZ4"""
    if not LZ4_AVAILABLE:
        raise RuntimeError("LZ4 is not installed")
    
    # Compress
    start = time.time()
    if high_compression:
        compressed = lz4.frame.compress(data, compression_level=lz4.frame.COMPRESSIONLEVEL_MAX)
    else:
        compressed = lz4.frame.compress(data)
    compression_time = time.time() - start
    
    # Decompress and verify
    start = time.time()
    decompressed = lz4.frame.decompress(compressed)
    decompression_time = time.time() - start
    
    verified = md5_hash(data) == md5_hash(decompressed)
    
    return compressed, compression_time, decompression_time, verified


def compress_lzma(data: bytes, level: int = 9) -> Tuple[bytes, float, float, bool]:
    """Compress with LZMA (XZ)"""
    # Compress
    start = time.time()
    compressed = lzma.compress(data, preset=level)
    compression_time = time.time() - start
    
    # Decompress and verify
    start = time.time()
    decompressed = lzma.decompress(compressed)
    decompression_time = time.time() - start
    
    verified = md5_hash(data) == md5_hash(decompressed)
    
    return compressed, compression_time, decompression_time, verified


def compress_gzip(data: bytes, level: int = 9) -> Tuple[bytes, float, float, bool]:
    """Compress with Gzip"""
    # Compress
    start = time.time()
    compressed = gzip.compress(data, compresslevel=level)
    compression_time = time.time() - start
    
    # Decompress and verify
    start = time.time()
    decompressed = gzip.decompress(compressed)
    decompression_time = time.time() - start
    
    verified = md5_hash(data) == md5_hash(decompressed)
    
    return compressed, compression_time, decompression_time, verified


def compress_with_algorithm(data: bytes, algorithm: str, level: int = None) -> CompressionResult:
    """
    Compress data with specified algorithm and return detailed results.
    
    Args:
        data: Data to compress
        algorithm: Algorithm name (zstd, brotli, lz4, lzma, gzip)
        level: Compression level (optional, uses defaults if not specified)
    
    Returns:
        CompressionResult with performance metrics and verification status
    """
    original_size = len(data)
    
    if algorithm == 'zstd':
        level = level if level is not None else 22
        compressed, comp_time, decomp_time, verified = compress_zstd(data, level)
    elif algorithm == 'brotli':
        level = level if level is not None else 11
        compressed, comp_time, decomp_time, verified = compress_brotli(data, level)
    elif algorithm == 'lz4':
        level = 1 if level is None else level
        high_comp = level > 0
        compressed, comp_time, decomp_time, verified = compress_lz4(data, high_comp)
    elif algorithm == 'lzma':
        level = level if level is not None else 9
        compressed, comp_time, decomp_time, verified = compress_lzma(data, level)
    elif algorithm == 'gzip':
        level = level if level is not None else 9
        compressed, comp_time, decomp_time, verified = compress_gzip(data, level)
    else:
        raise ValueError(f"Unknown algorithm: {algorithm}")
    
    return CompressionResult(
        algorithm=algorithm,
        level=level,
        original_size=original_size,
        compressed_size=len(compressed),
        compression_time=comp_time,
        decompression_time=decomp_time,
        verified=verified
    )


# Algorithm Definitions
ALGORITHMS = {
    'zstd-1': {'name': 'Zstandard Fast', 'algorithm': 'zstd', 'level': 1, 'description': 'Fast compression, good ratio'},
    'zstd-3': {'name': 'Zstandard Default', 'algorithm': 'zstd', 'level': 3, 'description': 'Balanced speed/ratio'},
    'zstd-10': {'name': 'Zstandard High', 'algorithm': 'zstd', 'level': 10, 'description': 'Higher ratio, slower'},
    'zstd-19': {'name': 'Zstandard Very High', 'algorithm': 'zstd', 'level': 19, 'description': 'Very high ratio'},
    'zstd-22': {'name': 'Zstandard Ultra', 'algorithm': 'zstd', 'level': 22, 'description': 'Maximum compression'},
    
    'brotli-1': {'name': 'Brotli Fast', 'algorithm': 'brotli', 'level': 1, 'description': 'Fast web compression'},
    'brotli-6': {'name': 'Brotli Default', 'algorithm': 'brotli', 'level': 6, 'description': 'Balanced web compression'},
    'brotli-11': {'name': 'Brotli Maximum', 'algorithm': 'brotli', 'level': 11, 'description': 'Maximum web compression'},
    
    'lz4': {'name': 'LZ4 Fast', 'algorithm': 'lz4', 'level': 0, 'description': 'Extremely fast, lower ratio'},
    'lz4-hc': {'name': 'LZ4 High Compression', 'algorithm': 'lz4', 'level': 1, 'description': 'Slower LZ4, better ratio'},
    
    'lzma-0': {'name': 'LZMA Fast', 'algorithm': 'lzma', 'level': 0, 'description': 'Faster LZMA'},
    'lzma-6': {'name': 'LZMA Default', 'algorithm': 'lzma', 'level': 6, 'description': 'Standard LZMA'},
    'lzma-9': {'name': 'LZMA Maximum', 'algorithm': 'lzma', 'level': 9, 'description': 'Maximum LZMA compression'},
    
    'gzip-1': {'name': 'Gzip Fast', 'algorithm': 'gzip', 'level': 1, 'description': 'Fast legacy compression'},
    'gzip-6': {'name': 'Gzip Default', 'algorithm': 'gzip', 'level': 6, 'description': 'Standard gzip'},
    'gzip-9': {'name': 'Gzip Maximum', 'algorithm': 'gzip', 'level': 9, 'description': 'Maximum gzip compression'},
}
