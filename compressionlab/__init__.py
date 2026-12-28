"""CompressionLab Pro — Entropy-driven compression analysis and benchmarking suite."""
from __future__ import annotations

__version__ = "2.1.0"

from compressionlab.analysis import (
    EntropyAnalysis,
    analyze_bytes,
    calculate_conditional_entropy_h1,
    calculate_shannon_entropy,
    recommend_algorithm,
)
from compressionlab.benchmark import (
    BenchmarkReport,
    CodecBenchmarkResult,
    benchmark_corpus,
    benchmark_data,
    mark_pareto_frontier,
    sha256_hex,
)
from compressionlab.codecs import (
    CodecSpec,
    get_codec,
    list_codecs,
)
from compressionlab.corpora import (
    CorpusSpec,
    generate_all_corpora,
    generate_corpus,
    list_corpora,
)

__all__ = [
    "__version__",
    "EntropyAnalysis",
    "analyze_bytes",
    "calculate_shannon_entropy",
    "calculate_conditional_entropy_h1",
    "recommend_algorithm",
    "CodecSpec",
    "get_codec",
    "list_codecs",
    "CorpusSpec",
    "list_corpora",
    "generate_corpus",
    "generate_all_corpora",
    "CodecBenchmarkResult",
    "BenchmarkReport",
    "benchmark_data",
    "benchmark_corpus",
    "mark_pareto_frontier",
    "sha256_hex",
]
