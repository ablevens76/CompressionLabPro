"""Rigorous sequential compression benchmarking with warmup, statistics, memory, and SHA-256."""
from __future__ import annotations

import hashlib
import math
import statistics
import time
import tracemalloc
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence

from compressionlab.analysis import EntropyAnalysis, analyze_bytes
from compressionlab.codecs import CodecSpec, get_codec, list_codecs
from compressionlab.corpora import CORPORA, DEFAULT_CORPUS_SIZE, generate_corpus


def sha256_hex(data: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()


@dataclass
class CodecBenchmarkResult:
    """Measured metrics for one codec on one input payload."""

    codec_id: str
    name: str
    algorithm: str
    level: Optional[int]
    family: str
    description: str
    available: bool
    error: Optional[str]
    original_size: int
    compressed_size: int
    ratio: float
    space_savings_pct: float
    bits_per_byte: float
    overhead_vs_h0_bpb: float
    overhead_vs_h1_bpb: float
    h0_efficiency_pct: Optional[float]
    expanded: bool
    trials: int
    warmup: int
    loops_per_trial: int
    comp_time_mean_s: float
    comp_time_median_s: float
    comp_time_std_s: float
    comp_time_min_s: float
    comp_time_max_s: float
    decomp_time_mean_s: float
    decomp_time_median_s: float
    decomp_time_std_s: float
    decomp_time_min_s: float
    decomp_time_max_s: float
    compress_throughput_mbps: float
    decompress_throughput_mbps: float
    peak_python_heap_compress_bytes: int
    peak_python_heap_decompress_bytes: int
    sha256_original: str
    sha256_roundtrip: str
    verified_lossless: bool
    is_pareto_optimal: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class CorpusBenchmarkEntry:
    """Full entropy analysis + all codec results for one named dataset/corpus."""

    label: str
    source_type: str  # "corpus" | "file" | "bytes"
    description: str
    expected_lesson: str
    analysis: EntropyAnalysis
    results: List[CodecBenchmarkResult]
    winner_ratio_codec: Optional[str]
    winner_speed_codec: Optional[str]
    pareto_codecs: List[str] = field(default_factory=list)

    def to_dict(self, include_distribution: bool = True) -> Dict[str, object]:
        return {
            "label": self.label,
            "source_type": self.source_type,
            "description": self.description,
            "expected_lesson": self.expected_lesson,
            "analysis": self.analysis.to_dict(include_distribution=include_distribution),
            "winner_ratio_codec": self.winner_ratio_codec,
            "winner_speed_codec": self.winner_speed_codec,
            "pareto_codecs": self.pareto_codecs,
            "results": [r.to_dict() for r in self.results],
        }


@dataclass
class BenchmarkReport:
    """Container for a full CompressionLab Pro benchmarking session."""

    schema_version: str
    tool_version: str
    generated_at_utc: str
    python_version: str
    platform_info: str
    trials: int
    warmup: int
    seed: int
    entries: List[CorpusBenchmarkEntry]
    notes: List[str]

    def to_dict(self, include_distribution: bool = True) -> Dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "tool_version": self.tool_version,
            "generated_at_utc": self.generated_at_utc,
            "python_version": self.python_version,
            "platform_info": self.platform_info,
            "trials": self.trials,
            "warmup": self.warmup,
            "seed": self.seed,
            "notes": self.notes,
            "entries": [e.to_dict(include_distribution=include_distribution) for e in self.entries],
        }


def _stats(samples: Sequence[float]) -> tuple[float, float, float, float, float]:
    if not samples:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    mean_v = statistics.fmean(samples)
    median_v = statistics.median(samples)
    std_v = statistics.stdev(samples) if len(samples) >= 2 else 0.0
    return mean_v, median_v, std_v, min(samples), max(samples)


def mark_pareto_frontier(results: Sequence[CodecBenchmarkResult]) -> List[str]:
    """Flag codecs that lie on the (ratio, compress_throughput_mbps) Pareto frontier.

    A verified, non-error codec A is dominated if another verified codec B satisfies
    B.ratio >= A.ratio AND B.compress_throughput_mbps >= A.compress_throughput_mbps
    with at least one strict inequality.
    """
    candidates = [r for r in results if r.available and r.error is None and r.verified_lossless]
    for r in results:
        r.is_pareto_optimal = False

    frontier: List[str] = []
    for a in candidates:
        dominated = False
        for b in candidates:
            if b is a:
                continue
            ge_ratio = b.ratio >= a.ratio
            ge_speed = b.compress_throughput_mbps >= a.compress_throughput_mbps
            strict = (b.ratio > a.ratio) or (b.compress_throughput_mbps > a.compress_throughput_mbps)
            if ge_ratio and ge_speed and strict:
                dominated = True
                break
        if not dominated:
            a.is_pareto_optimal = True
            frontier.append(a.codec_id)
    return frontier


def _measure_heap_peak(fn, arg: bytes) -> int:
    """Measure peak Python heap allocation in bytes (does NOT include C malloc)."""
    was_tracing = tracemalloc.is_tracing()
    if was_tracing:
        tracemalloc.reset_peak()
        _ = fn(arg)
        _, peak = tracemalloc.get_traced_memory()
        return int(peak)
    tracemalloc.start()
    try:
        _ = fn(arg)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return int(peak)


def _error_result(spec: CodecSpec, orig_size: int, sha_orig: str, msg: str, trials: int, warmup: int) -> CodecBenchmarkResult:
    return CodecBenchmarkResult(
        codec_id=spec.codec_id,
        name=spec.name,
        algorithm=spec.algorithm,
        level=spec.level,
        family=spec.family,
        description=spec.description,
        available=spec.available,
        error=msg,
        original_size=orig_size,
        compressed_size=0,
        ratio=0.0,
        space_savings_pct=0.0,
        bits_per_byte=0.0,
        overhead_vs_h0_bpb=0.0,
        overhead_vs_h1_bpb=0.0,
        h0_efficiency_pct=None,
        expanded=False,
        trials=trials,
        warmup=warmup,
        loops_per_trial=1,
        comp_time_mean_s=0.0,
        comp_time_median_s=0.0,
        comp_time_std_s=0.0,
        comp_time_min_s=0.0,
        comp_time_max_s=0.0,
        decomp_time_mean_s=0.0,
        decomp_time_median_s=0.0,
        decomp_time_std_s=0.0,
        decomp_time_min_s=0.0,
        decomp_time_max_s=0.0,
        compress_throughput_mbps=0.0,
        decompress_throughput_mbps=0.0,
        peak_python_heap_compress_bytes=0,
        peak_python_heap_decompress_bytes=0,
        sha256_original=sha_orig,
        sha256_roundtrip="",
        verified_lossless=False,
        is_pareto_optimal=False,
    )


def benchmark_single_codec(
    data: bytes,
    spec: CodecSpec,
    analysis: EntropyAnalysis,
    sha_orig: str,
    *,
    trials: int = 5,
    warmup: int = 1,
    measure_memory: bool = True,
) -> CodecBenchmarkResult:
    """Benchmark one codec sequentially with warmup, perf_counter trials, and SHA-256."""
    orig_size = len(data)
    if not spec.available:
        return _error_result(
            spec,
            orig_size,
            sha_orig,
            spec.unavailable_reason or "Codec unavailable",
            trials,
            warmup,
        )

    try:
        # Warmup iterations discarded before timing; estimate duration for adaptive batching
        compressed = b""
        decompressed = b""
        warmup_comp_dt = 0.0
        warmup_decomp_dt = 0.0
        for _ in range(max(0, warmup)):
            wt0 = time.perf_counter()
            compressed = spec.compress(data)
            warmup_comp_dt = max(warmup_comp_dt, time.perf_counter() - wt0)
            wt1 = time.perf_counter()
            decompressed = spec.decompress(compressed)
            warmup_decomp_dt = max(warmup_decomp_dt, time.perf_counter() - wt1)

        # For sub-millisecond ops (e.g. store, lz4, zstd), batch loops per trial to reduce
        # timer quantization jitter while keeping slow codecs at loops=1.
        if warmup > 0:
            min_dt = max(min(warmup_comp_dt, warmup_decomp_dt), 1e-7)
            target_bracket_s = 0.0005  # 500 us per trial bracket
            loops_per_trial = 1 if min_dt >= target_bracket_s else min(500, max(1, int(target_bracket_s / min_dt)))
        else:
            loops_per_trial = 1

        comp_times: List[float] = []
        decomp_times: List[float] = []
        for _ in range(max(1, trials)):
            t0 = time.perf_counter()
            for _ in range(loops_per_trial):
                compressed = spec.compress(data)
            t1 = time.perf_counter()
            comp_times.append(max(0.0, (t1 - t0) / loops_per_trial))

            t2 = time.perf_counter()
            for _ in range(loops_per_trial):
                decompressed = spec.decompress(compressed)
            t3 = time.perf_counter()
            decomp_times.append(max(0.0, (t3 - t2) / loops_per_trial))

        sha_rt = sha256_hex(decompressed)
        verified = (len(decompressed) == orig_size) and (decompressed == data) and (sha_rt == sha_orig)

        if measure_memory:
            peak_comp = _measure_heap_peak(spec.compress, data)
            peak_decomp = _measure_heap_peak(spec.decompress, compressed)
        else:
            peak_comp = 0
            peak_decomp = 0

    except Exception as exc:  # noqa: BLE001 — capture per-codec failure without aborting suite
        return _error_result(spec, orig_size, sha_orig, f"{type(exc).__name__}: {exc}", trials, warmup)

    comp_size = len(compressed)
    if orig_size == 0:
        ratio = 1.0 if comp_size == 0 else 0.0
        savings_pct = 0.0
        bpb = 0.0
        h0_eff = None
        expanded = comp_size > 0
    else:
        ratio = (orig_size / comp_size) if comp_size > 0 else math.inf
        savings_pct = ((orig_size - comp_size) / orig_size) * 100.0
        bpb = (comp_size * 8.0) / orig_size
        # Can exceed 100% for dictionary/context coders because H0 ignores inter-byte correlation.
        h0_eff = ((analysis.entropy_h0 / bpb) * 100.0) if (analysis.entropy_h0 > 0.0 and bpb > 0.0) else None
        expanded = comp_size > orig_size

    c_mean, c_med, c_std, c_min, c_max = _stats(comp_times)
    d_mean, d_med, d_std, d_min, d_max = _stats(decomp_times)

    mb_size = orig_size / 1_000_000.0
    comp_mbps = (mb_size / c_med) if (c_med > 0.0 and orig_size > 0) else 0.0
    decomp_mbps = (mb_size / d_med) if (d_med > 0.0 and orig_size > 0) else 0.0

    return CodecBenchmarkResult(
        codec_id=spec.codec_id,
        name=spec.name,
        algorithm=spec.algorithm,
        level=spec.level,
        family=spec.family,
        description=spec.description,
        available=True,
        error=None,
        original_size=orig_size,
        compressed_size=comp_size,
        ratio=ratio,
        space_savings_pct=savings_pct,
        bits_per_byte=bpb,
        overhead_vs_h0_bpb=bpb - analysis.entropy_h0 if orig_size > 0 else 0.0,
        overhead_vs_h1_bpb=bpb - analysis.entropy_h1 if orig_size > 0 else 0.0,
        h0_efficiency_pct=h0_eff,
        expanded=expanded,
        trials=max(1, trials),
        warmup=max(0, warmup),
        loops_per_trial=loops_per_trial,
        comp_time_mean_s=c_mean,
        comp_time_median_s=c_med,
        comp_time_std_s=c_std,
        comp_time_min_s=c_min,
        comp_time_max_s=c_max,
        decomp_time_mean_s=d_mean,
        decomp_time_median_s=d_med,
        decomp_time_std_s=d_std,
        decomp_time_min_s=d_min,
        decomp_time_max_s=d_max,
        compress_throughput_mbps=comp_mbps,
        decompress_throughput_mbps=decomp_mbps,
        peak_python_heap_compress_bytes=peak_comp,
        peak_python_heap_decompress_bytes=peak_decomp,
        sha256_original=sha_orig,
        sha256_roundtrip=sha_rt,
        verified_lossless=verified,
    )


def benchmark_data(
    data: bytes,
    *,
    label: str = "input",
    source_type: str = "bytes",
    description: str = "",
    expected_lesson: str = "",
    codec_ids: Optional[Sequence[str]] = None,
    trials: int = 5,
    warmup: int = 1,
    measure_memory: bool = True,
    include_unavailable: bool = False,
) -> CorpusBenchmarkEntry:
    """Analyze and sequentially benchmark codecs on ``data``."""
    if trials < 1:
        raise ValueError("trials must be >= 1.")
    if warmup < 0:
        raise ValueError("warmup must be >= 0.")

    if codec_ids is not None:
        specs = [get_codec(cid) for cid in codec_ids]
    else:
        specs = list_codecs(include_unavailable=include_unavailable)

    avail_ids = [s.codec_id for s in specs if s.available]
    analysis = analyze_bytes(data, available_codecs=avail_ids)
    sha_orig = sha256_hex(data)

    results = [
        benchmark_single_codec(
            data,
            spec,
            analysis,
            sha_orig,
            trials=trials,
            warmup=warmup,
            measure_memory=measure_memory,
        )
        for spec in specs
    ]

    # Sort primarily by compressed_size ascending (so even empty inputs order cleanly),
    # tie-breaking by median compression time ascending.
    results.sort(
        key=lambda r: (
            0 if (r.available and r.error is None and r.verified_lossless) else 1,
            r.compressed_size if (r.available and r.error is None) else math.inf,
            r.comp_time_median_s,
        )
    )

    pareto_ids = mark_pareto_frontier(results)
    valid = [r for r in results if r.available and r.error is None and r.verified_lossless]
    winner_ratio = valid[0].codec_id if valid else None
    non_store_valid = [r for r in valid if r.codec_id != "store"] or valid
    winner_speed = (
        max(non_store_valid, key=lambda r: r.compress_throughput_mbps).codec_id
        if non_store_valid
        else None
    )

    return CorpusBenchmarkEntry(
        label=label,
        source_type=source_type,
        description=description,
        expected_lesson=expected_lesson,
        analysis=analysis,
        results=results,
        winner_ratio_codec=winner_ratio,
        winner_speed_codec=winner_speed,
        pareto_codecs=pareto_ids,
    )


def benchmark_corpus(
    corpus_id: str,
    *,
    size: int = DEFAULT_CORPUS_SIZE,
    seed: int = 42,
    codec_ids: Optional[Sequence[str]] = None,
    trials: int = 5,
    warmup: int = 1,
    measure_memory: bool = True,
) -> CorpusBenchmarkEntry:
    spec = CORPORA[corpus_id] if corpus_id in CORPORA else None
    if spec is None:
        valid = ", ".join(CORPORA.keys())
        raise ValueError(f"Unknown corpus '{corpus_id}'. Available: {valid}")
    payload = generate_corpus(corpus_id, size=size, seed=seed)
    return benchmark_data(
        payload,
        label=spec.corpus_id,
        source_type="corpus",
        description=spec.description,
        expected_lesson=spec.expected_lesson,
        codec_ids=codec_ids,
        trials=trials,
        warmup=warmup,
        measure_memory=measure_memory,
    )


def create_report(
    entries: List[CorpusBenchmarkEntry],
    *,
    trials: int,
    warmup: int,
    seed: int = 42,
) -> BenchmarkReport:
    import platform
    import sys

    from compressionlab import __version__

    return BenchmarkReport(
        schema_version="2.1",
        tool_version=__version__,
        generated_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        python_version=sys.version.split()[0],
        platform_info=platform.platform(),
        trials=trials,
        warmup=warmup,
        seed=seed,
        entries=entries,
        notes=[
            "Throughput is reported in decimal MB/s (10^6 bytes/second) using median time.perf_counter() duration; sub-millisecond codecs use adaptive inner-loop batching (up to 500 loops/trial) to minimize timer quantization jitter.",
            "Benchmarks execute sequentially per codec after warmup runs to avoid thread/GIL contention.",
            "Peak memory uses tracemalloc: captures pure-Python heap AND CPython stdlib codecs routed through PyMem_RawMalloc (zlib, bz2, lzma — explaining lzma-9's ~673 MiB dictionary reservation), whereas external C extensions using raw malloc (zstandard, brotli, lz4) report only Python wrapper allocations.",
            "H0 efficiency (%) = (H0 / achieved_bpb) * 100 and may exceed 100% when context/dictionary coders exploit inter-byte correlations invisible to zero-order H0.",
            "Empirical Markov entropy H1(X_t | X_{t-1}) suffers downward finite-sample bias when bigram count << K^2; see h1_bias_warning.",
            "Every codec output is round-trip verified bit-for-bit against SHA-256 of the original input.",
        ],
    )
