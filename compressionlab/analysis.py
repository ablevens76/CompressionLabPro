"""Information-theoretic byte analysis for CompressionLab Pro.

Computes exact zero-order Shannon entropy H0, Miller-Madow bias-corrected H0,
first-order conditional (Markov) entropy H1(X_t | X_{t-1}), mutual information
I(X_{t-1}; X_t), chi-square uniformity statistics, run-length diagnostics,
theoretical asymptotic bounds, and pigeonhole-aware codec recommendations.

Zero third-party dependencies (pure Python 3.9+ stdlib).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Sequence, Tuple


LN_2 = math.log(2.0)


def _byte_counts(data: bytes) -> List[int]:
    """Return exact 256-entry frequency histogram using C-speed bytes.count."""
    if not data:
        return [0] * 256
    return [data.count(b) for b in range(256)]


def _entropy_from_counts(counts: Sequence[int], total: int) -> float:
    """Compute Shannon entropy in bits/symbol from non-negative counts."""
    if total <= 0:
        return 0.0
    inv_total = 1.0 / total
    h = 0.0
    for c in counts:
        if c > 0:
            p = c * inv_total
            h -= p * math.log2(p)
    if h <= 0.0:
        return 0.0
    return min(8.0, h)


def calculate_shannon_entropy(data: bytes) -> float:
    """Calculate zero-order Shannon entropy H0(X) in bits per byte [0.0, 8.0]."""
    if not data:
        return 0.0
    counts = _byte_counts(data)
    return _entropy_from_counts(counts, len(data))


def calculate_conditional_entropy_h1(data: bytes) -> Tuple[float, float, float, float]:
    """Calculate first-order Markov entropy metrics for adjacent byte pairs.

    Returns:
        (h1_conditional, h_joint, h_prev, mutual_info)
        where:
          h1_conditional = H(X_t | X_{t-1}) = H(X_{t-1}, X_t) - H(X_{t-1})
          mutual_info    = I(X_{t-1}; X_t) = H(X_t) - H(X_t | X_{t-1}) >= 0
    For len(data) < 2, returns (H0, H0, H0, 0.0).
    """
    n = len(data)
    if n < 2:
        h0 = calculate_shannon_entropy(data)
        return h0, h0, h0, 0.0

    # Use packed 16-bit bigram integer keys (prev << 8) | curr.
    # For large inputs, dictionary counts stay sparse and memory-bounded.
    pair_counts: Dict[int, int] = {}
    prev_counts = [0] * 256
    next_counts = [0] * 256

    mv = memoryview(data)
    prev = mv[0]
    for curr in mv[1:]:
        prev_counts[prev] += 1
        next_counts[curr] += 1
        key = (prev << 8) | curr
        pair_counts[key] = pair_counts.get(key, 0) + 1
        prev = curr

    m = n - 1
    h_prev = _entropy_from_counts(prev_counts, m)
    h_next = _entropy_from_counts(next_counts, m)

    inv_m = 1.0 / m
    h_joint = 0.0
    for c in pair_counts.values():
        p = c * inv_m
        h_joint -= p * math.log2(p)

    # Clamp small floating-point rounding residuals so 0 <= H1 <= min(H_next, 8.0)
    h1 = max(0.0, min(h_next, h_joint - h_prev))
    mutual_info = max(0.0, h_next - h1)
    return h1, h_joint, h_prev, mutual_info


def _wilson_hilferty_z(chi2: float, df: int) -> float:
    """Normal approximation z-score for chi-square statistic (accurate for df=255)."""
    if df <= 0 or chi2 <= 0.0:
        return 0.0
    term = 2.0 / (9.0 * df)
    return ((chi2 / df) ** (1.0 / 3.0) - (1.0 - term)) / math.sqrt(term)


def _run_length_stats(data: bytes) -> Tuple[int, float]:
    """Return (run_count, average_run_length) for consecutive identical bytes."""
    n = len(data)
    if n == 0:
        return 0, 0.0
    runs = 1
    prev = data[0]
    for b in data[1:]:
        if b != prev:
            runs += 1
            prev = b
    return runs, n / runs


def _non_printable_ratio(counts: Sequence[int], total: int) -> float:
    """Fraction of bytes outside printable ASCII + common whitespace (tab/LF/CR)."""
    if total <= 0:
        return 0.0
    printable = counts[9] + counts[10] + counts[13]
    for b in range(32, 127):
        printable += counts[b]
    return max(0.0, min(1.0, 1.0 - printable / total))


def _pick_available(preferred: Sequence[str], available: Optional[Sequence[str]]) -> str:
    """Choose the first preferred codec ID present in available, or preferred[0]."""
    if not available:
        return preferred[0]
    avail_set = set(available)
    for codec_id in preferred:
        if codec_id in avail_set:
            return codec_id
    return preferred[0] if preferred else "store"


def recommend_algorithm(
    entropy: float,
    size: int,
    *,
    h1: Optional[float] = None,
    mutual_info: float = 0.0,
    avg_run_length: float = 1.0,
    h1_bias_warning: bool = False,
    available_codecs: Optional[Sequence[str]] = None,
) -> Tuple[str, str]:
    """Recommend a codec ID and rationale grounded in information theory.

    Respects Shannon's source coding theorem and the pigeonhole principle:
    high-entropy / tiny payloads recommend 'store' rather than wasting CPU
    at maximum compression levels on incompressible data.
    """
    if size <= 0:
        return "store", "Empty payload (0 bytes): framing overhead exceeds any possible savings."

    if size < 64:
        if avg_run_length >= 8.0:
            cid = _pick_available(("rle", "zlib-1", "store"), available_codecs)
            return cid, "Tiny highly repetitive payload: lightweight run encoding or store minimizes header overhead."
        return "store", "Tiny payload (<64 B): codec framing/header overhead usually outweighs compression gains."

    effective_h1 = entropy if h1 is None else h1
    incompressible = entropy >= 7.85 and (h1_bias_warning or effective_h1 >= 7.6)
    if incompressible:
        return (
            "store",
            "Near-uniform high entropy (>=7.85 bpb): by the pigeonhole principle and Shannon's limit, "
            "lossless codecs cannot reliably shrink this data and will likely expand it.",
        )

    if avg_run_length >= 4.0 and entropy < 2.5:
        cid = _pick_available(("lz4-fast", "rle", "zlib-1", "zstd-1"), available_codecs)
        return (
            cid,
            f"Long identical-byte runs (avg {avg_run_length:.2f} B) with low H0: fast run/LZ coding yields extreme ratios at minimal CPU cost.",
        )

    if not h1_bias_warning and mutual_info >= 1.0 and effective_h1 < 2.0:
        cid = _pick_available(("zstd-10", "lzma-6", "bz2-9", "zlib-9", "lz77"), available_codecs)
        return (
            cid,
            f"Strong Markov correlation (I={mutual_info:.2f} bpb, H1={effective_h1:.2f} bpb << H0={entropy:.2f} bpb): "
            "context/dictionary coders far outperform memoryless symbol coders.",
        )

    if entropy < 2.0:
        cid = _pick_available(("lz4-fast", "zstd-1", "zlib-1", "rle"), available_codecs)
        return cid, "Very low entropy (<2.0 bpb): fast codecs capture almost all redundancy rapidly."

    if entropy < 5.5:
        if size > 1_000_000:
            cid = _pick_available(("zstd-10", "lzma-6", "bz2-5", "zlib-6"), available_codecs)
            return cid, "Large low-to-moderate entropy payload: balanced dictionary/context coding optimizes size and speed."
        cid = _pick_available(("zstd-3", "zlib-6", "brotli-6", "bz2-5"), available_codecs)
        return cid, "Low-to-moderate entropy (structured/text-like): balanced LZ + entropy coder offers strong ratio and throughput."

    if entropy < 7.85:
        cid = _pick_available(("zstd-10", "lzma-6", "brotli-6", "zlib-9"), available_codecs)
        return cid, "Elevated entropy (5.5-7.85 bpb): higher-order match/context modeling extracts remaining subtle structure."

    return "store", "High entropy stream: prefer storing uncompressed unless domain pre-transforms apply."


def estimate_compressibility(entropy: float, h1: float, size: int, h1_bias_warning: bool) -> str:
    """Human-readable compressibility class accounting for H0 and H1."""
    if size == 0:
        return "Empty (no data)"
    effective = entropy if h1_bias_warning else min(entropy, h1 + 0.5)
    if entropy >= 7.85 and (h1_bias_warning or h1 >= 7.6):
        return "Incompressible (near Shannon limit)"
    if effective < 1.5:
        return "Extreme (very low entropy / strong structure)"
    if effective < 3.5:
        return "Excellent (low entropy or high predictability)"
    if effective < 5.5:
        return "Good (moderate-low entropy)"
    if effective < 7.0:
        return "Moderate (mixed entropy)"
    return "Low (high entropy, limited redundancy)"


@dataclass
class EntropyAnalysis:
    """Serializable information-theoretic profile for a byte sequence."""

    size: int
    size_mb: float
    entropy_h0: float
    entropy_h0_miller_madow: float
    entropy_h1: float
    entropy_joint: float
    mutual_info_bpb: float
    redundancy_h0_bpb: float
    redundancy_h0_pct: float
    effective_alphabet_size: float
    h0_bound_bytes: int
    h1_bound_bytes: int
    unique_bytes: int
    most_common_byte: Optional[int]
    most_common_count: int
    most_common_pct: float
    mean_byte: float
    chi_square_uniform: Optional[float]
    chi_square_z_score: Optional[float]
    chi_square_valid: bool
    run_count: int
    avg_run_length: float
    non_printable_pct: float
    is_likely_binary: bool
    bigram_count: int
    bigram_sufficiency_ratio: float
    h1_bias_warning: bool
    recommendation: str
    recommendation_reason: str
    compressibility: str
    byte_distribution: List[int]

    def to_dict(self, include_distribution: bool = True) -> Dict[str, object]:
        payload = asdict(self)
        if not include_distribution:
            payload.pop("byte_distribution", None)
        return payload


def analyze_bytes(
    data: bytes,
    *,
    available_codecs: Optional[Sequence[str]] = None,
) -> EntropyAnalysis:
    """Compute a comprehensive, JSON-safe entropy profile for ``data``."""
    size = len(data)
    counts = _byte_counts(data)
    h0 = _entropy_from_counts(counts, size)
    unique_bytes = sum(1 for c in counts if c > 0)

    if size > 0:
        mm_bias = (unique_bytes - 1) / (2.0 * size * LN_2)
        h0_mm = min(8.0, h0 + mm_bias)
        most_common_byte = max(range(256), key=lambda b: counts[b])
        most_common_count = counts[most_common_byte]
        most_common_pct = (most_common_count / size) * 100.0
        mean_byte = sum(b * counts[b] for b in range(256)) / size
    else:
        h0_mm = 0.0
        most_common_byte = None
        most_common_count = 0
        most_common_pct = 0.0
        mean_byte = 0.0

    h1, h_joint, _h_prev, mutual_info = calculate_conditional_entropy_h1(data)

    # Bigram plug-in bias check: empirical H1 collapses when observations << K^2.
    bigram_count = max(0, size - 1)
    effective_bigram_space = max(1, unique_bytes * unique_bytes)
    sufficiency_ratio = bigram_count / effective_bigram_space if size >= 2 else 0.0
    h1_bias_warning = size < 2 or sufficiency_ratio < 5.0

    # Chi-square goodness-of-fit against uniform distribution over 256 byte values.
    # Rule of thumb: expected count per bin >= 5 => N >= 1280.
    chi_valid = size >= 1280
    if chi_valid:
        expected = size / 256.0
        chi2 = sum(((c - expected) ** 2) / expected for c in counts)
        chi_z = _wilson_hilferty_z(chi2, 255)
    else:
        chi2 = None
        chi_z = None

    run_count, avg_run_length = _run_length_stats(data)
    non_print_ratio = _non_printable_ratio(counts, size)
    is_likely_binary = size > 0 and (counts[0] > 0 or non_print_ratio > 0.30)

    h0_bound = math.ceil((size * h0) / 8.0) if size > 0 else 0
    h1_bound = math.ceil((size * h1) / 8.0) if size > 0 else 0
    redundancy_bpb = max(0.0, 8.0 - h0) if size > 0 else 0.0
    redundancy_pct = (redundancy_bpb / 8.0) * 100.0 if size > 0 else 0.0
    eff_alpha = (2.0 ** h0) if size > 0 else 0.0

    rec_id, rec_reason = recommend_algorithm(
        h0,
        size,
        h1=h1,
        mutual_info=mutual_info,
        avg_run_length=avg_run_length,
        h1_bias_warning=h1_bias_warning,
        available_codecs=available_codecs,
    )
    comp_label = estimate_compressibility(h0, h1, size, h1_bias_warning)

    return EntropyAnalysis(
        size=size,
        size_mb=size / 1_000_000.0,
        entropy_h0=h0,
        entropy_h0_miller_madow=h0_mm,
        entropy_h1=h1,
        entropy_joint=h_joint,
        mutual_info_bpb=mutual_info,
        redundancy_h0_bpb=redundancy_bpb,
        redundancy_h0_pct=redundancy_pct,
        effective_alphabet_size=eff_alpha,
        h0_bound_bytes=h0_bound,
        h1_bound_bytes=h1_bound,
        unique_bytes=unique_bytes,
        most_common_byte=most_common_byte,
        most_common_count=most_common_count,
        most_common_pct=most_common_pct,
        mean_byte=mean_byte,
        chi_square_uniform=chi2,
        chi_square_z_score=chi_z,
        chi_square_valid=chi_valid,
        run_count=run_count,
        avg_run_length=avg_run_length,
        non_printable_pct=non_print_ratio * 100.0,
        is_likely_binary=is_likely_binary,
        bigram_count=bigram_count,
        bigram_sufficiency_ratio=sufficiency_ratio,
        h1_bias_warning=h1_bias_warning,
        recommendation=rec_id,
        recommendation_reason=rec_reason,
        compressibility=comp_label,
        byte_distribution=counts,
    )
