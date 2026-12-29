"""CLI runner for CompressionLab Pro (`python -m compressionlab`)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from compressionlab import __version__
from compressionlab.analysis import analyze_bytes
from compressionlab.benchmark import (
    CorpusBenchmarkEntry,
    benchmark_corpus,
    benchmark_data,
    create_report,
    sha256_hex,
)
from compressionlab.codecs import list_codecs
from compressionlab.corpora import DEFAULT_CORPUS_SIZE, list_corpora
from compressionlab.reports import (
    render_csv,
    render_html_dashboard,
    render_json,
    render_markdown,
)


DEFAULT_MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MiB safeguard


def _read_bounded_file(path_str: str, max_bytes: int) -> bytes:
    path = Path(path_str)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")
    size = path.stat().st_size
    if size > max_bytes:
        raise ValueError(
            f"File '{path.name}' ({size} bytes) exceeds safety limit ({max_bytes} bytes). "
            "Pass --max-bytes to override."
        )
    return path.read_bytes()


def _parse_codec_list(raw: Optional[str]) -> Optional[List[str]]:
    if not raw:
        return None
    items = [c.strip() for c in raw.split(",") if c.strip()]
    return items if items else None


def _write_output(path_str: str, content: str) -> None:
    out_path = Path(path_str)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")


def _cmd_codecs(_args: argparse.Namespace) -> int:
    for spec in list_codecs(include_unavailable=True):
        status = "available" if spec.available else f"unavailable ({spec.unavailable_reason})"
        print(f"{spec.codec_id:<12} [{spec.family:<11}] {spec.name:<26} {status}")
    return 0


def _cmd_corpora(_args: argparse.Namespace) -> int:
    for spec in list_corpora():
        print(f"{spec.corpus_id:<18} [{spec.category:<20}] {spec.name} — {spec.description}")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    data = _read_bounded_file(args.file, args.max_bytes)
    avail = [c.codec_id for c in list_codecs()]
    analysis = analyze_bytes(data, available_codecs=avail)
    if args.json:
        payload = analysis.to_dict(include_distribution=args.include_distribution)
        payload["file"] = os.path.basename(args.file)
        payload["sha256"] = sha256_hex(data)
        print(json.dumps(payload, indent=2))
        return 0

    print(f"File: {os.path.basename(args.file)} ({analysis.size:,} bytes)")
    print(f"SHA-256: {sha256_hex(data)}")
    print(f"Shannon H0:            {analysis.entropy_h0:.4f} bits/byte (Miller-Madow: {analysis.entropy_h0_miller_madow:.4f})")
    print(f"Markov H1 (X_t|X_t-1): {analysis.entropy_h1:.4f} bits/byte (MI gain: {analysis.mutual_info_bpb:.4f} bpb)")
    if analysis.h1_bias_warning:
        print(f"  [!] H1 finite-sample bias warning (bigram coverage ratio={analysis.bigram_sufficiency_ratio:.2f}x < 5.0x)")
    print(f"Theoretical H0 bound:  {analysis.h0_bound_bytes:,} bytes | H1 bound: {analysis.h1_bound_bytes:,} bytes")
    print(f"Redundancy vs 8 bpb:   {analysis.redundancy_h0_bpb:.4f} bpb ({analysis.redundancy_h0_pct:.2f}%)")
    print(f"Unique bytes:          {analysis.unique_bytes}/256 (perplexity: {analysis.effective_alphabet_size:.2f})")
    if analysis.chi_square_valid and analysis.chi_square_uniform is not None:
        print(f"Uniformity chi-square: {analysis.chi_square_uniform:.2f} (df=255, z={analysis.chi_square_z_score:+.2f})")
    else:
        print("Uniformity chi-square: N/A (requires >= 1280 bytes for expected bin count >= 5)")
    print(f"Runs / avg run length: {analysis.run_count:,} / {analysis.avg_run_length:.2f} bytes")
    print(f"Compressibility:       {analysis.compressibility}")
    print(f"Recommendation:        {analysis.recommendation} — {analysis.recommendation_reason}")
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    codec_ids = _parse_codec_list(args.codecs)
    entries: List[CorpusBenchmarkEntry] = []

    if args.file:
        data = _read_bounded_file(args.file, args.max_bytes)
        entries.append(
            benchmark_data(
                data,
                label=os.path.basename(args.file),
                source_type="file",
                description=f"User input file ({len(data):,} bytes).",
                codec_ids=codec_ids,
                trials=args.trials,
                warmup=args.warmup,
                measure_memory=not args.no_memory,
            )
        )
    else:
        if args.corpus == "all":
            selected = [s.corpus_id for s in list_corpora()]
        else:
            selected = [c.strip() for c in args.corpus.split(",") if c.strip()]
        for cid in selected:
            entries.append(
                benchmark_corpus(
                    cid,
                    size=args.size,
                    seed=args.seed,
                    codec_ids=codec_ids,
                    trials=args.trials,
                    warmup=args.warmup,
                    measure_memory=not args.no_memory,
                )
            )

    report = create_report(entries, trials=args.trials, warmup=args.warmup, seed=args.seed)
    wrote_any = False

    if args.json_out:
        _write_output(args.json_out, render_json(report))
        print(f"Wrote JSON report -> {args.json_out}")
        wrote_any = True
    if args.csv_out:
        _write_output(args.csv_out, render_csv(report))
        print(f"Wrote CSV report  -> {args.csv_out}")
        wrote_any = True
    if args.md_out:
        _write_output(args.md_out, render_markdown(report))
        print(f"Wrote MD report   -> {args.md_out}")
        wrote_any = True
    if args.html_out:
        _write_output(args.html_out, render_html_dashboard(report))
        print(f"Wrote HTML dash   -> {args.html_out}")
        wrote_any = True

    if not wrote_any or args.stdout:
        print(render_markdown(report))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="compressionlab",
        description="CompressionLab Pro — Entropy-driven compression analysis & benchmarking suite.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_codecs = sub.add_parser("codecs", help="List available pure-Python, stdlib, and optional C codecs.")
    p_codecs.set_defaults(func=_cmd_codecs)

    p_corpora = sub.add_parser("corpora", help="List built-in reproducible synthetic benchmark corpora.")
    p_corpora.set_defaults(func=_cmd_corpora)

    p_analyze = sub.add_parser("analyze", help="Compute H0, H1 Markov entropy, uniformity, and recommendation for a file.")
    p_analyze.add_argument("file", help="Path to input file.")
    p_analyze.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_analyze.add_argument("--include-distribution", action="store_true", help="Include 256-bin histogram in JSON output.")
    p_analyze.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_FILE_BYTES, help="Safety cap in bytes.")
    p_analyze.set_defaults(func=_cmd_analyze)

    p_bench = sub.add_parser("benchmark", help="Benchmark codecs on a file or built-in synthetic corpora.")
    target = p_bench.add_mutually_exclusive_group()
    target.add_argument("--file", help="Path to input file.")
    target.add_argument("--corpus", default="all", help="Corpus ID, comma-separated IDs, or 'all' (default).")
    p_bench.add_argument("--size", type=int, default=DEFAULT_CORPUS_SIZE, help="Synthetic corpus size in bytes.")
    p_bench.add_argument("--seed", type=int, default=42, help="Deterministic PRNG seed for corpora.")
    p_bench.add_argument("--codecs", help="Comma-separated codec IDs (default: all available).")
    p_bench.add_argument("--trials", type=int, default=5, help="Measured trials per codec (default: 5).")
    p_bench.add_argument("--warmup", type=int, default=1, help="Warmup iterations discarded before timing (default: 1).")
    p_bench.add_argument("--no-memory", action="store_true", help="Skip tracemalloc heap peak measurement.")
    p_bench.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_FILE_BYTES, help="Input file safety cap in bytes.")
    p_bench.add_argument("--json", dest="json_out", help="Write JSON report to path.")
    p_bench.add_argument("--csv", dest="csv_out", help="Write CSV report to path.")
    p_bench.add_argument("--md", dest="md_out", help="Write Markdown report to path.")
    p_bench.add_argument("--html", dest="html_out", help="Write self-contained HTML interactive dashboard to path.")
    p_bench.add_argument("--stdout", action="store_true", help="Also print Markdown summary to stdout.")
    p_bench.set_defaults(func=_cmd_benchmark)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
