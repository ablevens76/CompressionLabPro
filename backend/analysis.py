"""
Data Analysis Module
====================
Shannon entropy calculation and algorithm recommendation.
"""

import numpy as np


def calculate_shannon_entropy(data: bytes) -> float:
    """
    Calculates the Shannon entropy of the given data.
    Formula: H(X) = -sum(p(x) * log2(p(x)))
    
    Returns:
        Entropy in bits per byte (0.0 to 8.0)
    """
    if not data:
        return 0.0
    
    # Count byte occurrences
    counts = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256)
    
    # Calculate probabilities
    probabilities = counts[counts > 0] / len(data)
    
    # Calculate entropy
    entropy = -np.sum(probabilities * np.log2(probabilities))
    
    return float(entropy)


def recommend_algorithm(entropy: float, size: int) -> str:
    """
    Recommend best compression algorithm based on data characteristics.
    
    Args:
        entropy: Shannon entropy (0-8 bits/byte)
        size: File size in bytes
    
    Returns:
        Algorithm ID (key from ALGORITHMS dict)
    
    Recommendation Logic:
    - Very low entropy (< 2.0): LZ4 for speed
    - Low entropy (< 5.0): Zstd-3 for balance
    - Medium entropy (< 7.0): Zstd-10 for better ratio
    - High entropy (< 7.5): Zstd-19 for maximum effort
    - Very high entropy (>= 7.5): Zstd-22 ultra (nearly incompressible)
    
    Size considerations:
    - Small files (< 10KB): Use faster algorithms (overhead matters)
    - Large files (> 10MB): Use slower, better ratio algorithms
    """
    size_kb = size / 1024
    
    # Very small files: favor speed
    if size_kb < 10:
        if entropy < 5.0:
            return 'lz4'  # Very fast for small, compressible files
        else:
            return 'zstd-3'  # Balanced for small files
    
    # Medium files (10KB - 10MB)
    elif size_kb < 10240:
        if entropy < 2.0:
            return 'lz4'  # Extremely compressible
        elif entropy < 5.0:
            return 'zstd-3'  # Low entropy, balanced speed
        elif entropy < 7.0:
            return 'zstd-10'  # Medium entropy, better ratio
        elif entropy < 7.5:
            return 'zstd-19'  # High entropy, high effort
        else:
            return 'zstd-22'  # Very high entropy, maximum effort
    
    # Large files (> 10MB): favor ratio over speed
    else:
        if entropy < 5.0:
            return 'zstd-10'  # Good balance for large, compressible files
        elif entropy < 7.0:
            return 'zstd-19'  # High ratio for medium entropy
        else:
            return 'zstd-22'  # Maximum effort for tough data


def analyze_file_characteristics(data: bytes) -> dict:
    """
    Comprehensive file analysis.
    
    Returns:
        Dictionary with entropy, size, recommendations, and statistics
    """
    entropy = calculate_shannon_entropy(data)
    size = len(data)
    recommendation = recommend_algorithm(entropy, size)
    
    # Byte distribution statistics
    byte_counts = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256)
    unique_bytes = np.count_nonzero(byte_counts)
    most_common_byte = int(np.argmax(byte_counts))
    most_common_count = int(byte_counts[most_common_byte])
    
    return {
        'entropy': entropy,
        'size': size,
        'size_mb': size / (1024 * 1024),
        'recommendation': recommendation,
        'unique_bytes': unique_bytes,
        'most_common_byte': most_common_byte,
        'most_common_count': most_common_count,
        'byte_distribution': byte_counts.tolist()
    }
