"""Sequential, scientifically accurate CompressionEngine wrapping ``compressionlab``."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from compressionlab.analysis import analyze_bytes
from compressionlab.benchmark import benchmark_data, sha256_hex
from compressionlab.codecs import CODEC_REGISTRY, get_codec, list_codecs


class CompressionEngine:
    """Analyzes and benchmarks compression codecs sequentially (zero thread contention)."""

    def __init__(self, trials: int = 3, warmup: int = 1, measure_memory: bool = True) -> None:
        if trials < 1:
            raise ValueError("trials must be >= 1")
        if warmup < 0:
            raise ValueError("warmup must be >= 0")
        self.trials = trials
        self.warmup = warmup
        self.measure_memory = measure_memory

    def analyze(self, data: bytes) -> Dict[str, Any]:
        avail = [c.codec_id for c in list_codecs()]
        profile = analyze_bytes(data, available_codecs=avail)
        payload = profile.to_dict(include_distribution=True)
        payload["entropy"] = profile.entropy_h0
        payload["sha256"] = sha256_hex(data)
        return payload

    def compress(self, data: bytes, algorithm_id: str) -> Dict[str, Any]:
        if algorithm_id not in CODEC_REGISTRY:
            raise ValueError(f"Unknown algorithm: {algorithm_id}")
        spec = get_codec(algorithm_id)
        if not spec.available:
            raise RuntimeError(spec.unavailable_reason or f"{algorithm_id} unavailable")

        entry = benchmark_data(
            data,
            label="data",
            codec_ids=[algorithm_id],
            trials=self.trials,
            warmup=self.warmup,
            measure_memory=self.measure_memory,
        )
        res = entry.results[0]
        if res.error:
            raise RuntimeError(res.error)
        return self._format_result(res, entry.analysis.entropy_h0, entry.analysis.entropy_h1, "data")

    def benchmark_all(
        self,
        data: bytes,
        selected_algorithms: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]:
        if selected_algorithms is not None:
            invalid = [cid for cid in selected_algorithms if cid not in CODEC_REGISTRY]
            if invalid:
                raise ValueError(f"Unknown algorithm ID(s): {', '.join(invalid)}")
        entry = benchmark_data(
            data,
            label="data",
            codec_ids=selected_algorithms,
            trials=self.trials,
            warmup=self.warmup,
            measure_memory=self.measure_memory,
            include_unavailable=False,
        )
        return [
            self._format_result(r, entry.analysis.entropy_h0, entry.analysis.entropy_h1, "data")
            for r in entry.results
        ]

    def compress_batch(
        self,
        files: List[Tuple[str, bytes]],
        algorithm_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if algorithm_id is not None and algorithm_id not in CODEC_REGISTRY:
            raise ValueError(f"Unknown algorithm: {algorithm_id}")
        results: List[Dict[str, Any]] = []
        for filename, data in files:
            chosen = algorithm_id if algorithm_id is not None else self.analyze(data)["recommendation"]
            res = self.compress(data, chosen)
            res["filename"] = filename
            results.append(res)
        return results

    @staticmethod
    def _format_result(r: Any, entropy_h0: float, entropy_h1: float, filename: str) -> Dict[str, Any]:
        return {
            "algorithm_id": r.codec_id,
            "algorithm_name": r.name,
            "family": r.family,
            "original_size": r.original_size,
            "compressed_size": r.compressed_size,
            "ratio": r.ratio if r.ratio != float("inf") else 0.0,
            "space_savings_pct": r.space_savings_pct,
            "bits_per_byte": r.bits_per_byte,
            "overhead_vs_h0_bpb": r.overhead_vs_h0_bpb,
            "overhead_vs_h1_bpb": r.overhead_vs_h1_bpb,
            "expanded": r.expanded,
            "compression_time": r.comp_time_median_s,
            "decompression_time": r.decomp_time_median_s,
            "comp_time_std_s": r.comp_time_std_s,
            "throughput_mbps": r.compress_throughput_mbps,
            "decompress_throughput_mbps": r.decompress_throughput_mbps,
            "peak_python_heap_compress_bytes": r.peak_python_heap_compress_bytes,
            "entropy": entropy_h0,
            "entropy_h1": entropy_h1,
            "sha256_original": r.sha256_original,
            "sha256_roundtrip": r.sha256_roundtrip,
            "verified_lossless": r.verified_lossless,
            "is_pareto_optimal": r.is_pareto_optimal,
            "error": r.error,
            "filename": filename,
        }
