"""Report exporters (JSON, CSV, Markdown) and self-contained interactive HTML dashboard."""
from __future__ import annotations

import csv
import io
import json
from typing import Dict, List

from compressionlab.benchmark import BenchmarkReport, CodecBenchmarkResult, CorpusBenchmarkEntry


def _sanitize_json_obj(obj: object) -> object:
    """Replace non-finite floats (NaN/Inf) with None for RFC 8259 strict JSON."""
    if isinstance(obj, float):
        if obj != obj or obj in (float("inf"), float("-inf")):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: _sanitize_json_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_json_obj(v) for v in obj]
    return obj


def _safe_csv_cell(value: object) -> object:
    """Neutralize spreadsheet formula injection on string cells."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def render_json(report: BenchmarkReport, *, include_distribution: bool = True, indent: int = 2) -> str:
    payload = _sanitize_json_obj(report.to_dict(include_distribution=include_distribution))
    return json.dumps(payload, indent=indent, allow_nan=False)


def render_csv(report: BenchmarkReport) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "label",
            "source_type",
            "original_size",
            "entropy_h0_bpb",
            "entropy_h1_bpb",
            "mutual_info_bpb",
            "h1_bias_warning",
            "recommended_codec",
            "codec_id",
            "codec_name",
            "family",
            "available",
            "compressed_size",
            "ratio",
            "space_savings_pct",
            "bits_per_byte",
            "overhead_vs_h0_bpb",
            "overhead_vs_h1_bpb",
            "h0_efficiency_pct",
            "expanded",
            "is_pareto_optimal",
            "trials",
            "warmup",
            "loops_per_trial",
            "comp_time_median_s",
            "comp_time_mean_s",
            "comp_time_std_s",
            "decomp_time_median_s",
            "compress_throughput_mbps",
            "decompress_throughput_mbps",
            "peak_python_heap_compress_bytes",
            "peak_python_heap_decompress_bytes",
            "verified_lossless",
            "sha256_original",
            "sha256_roundtrip",
            "error",
        ]
    )
    for entry in report.entries:
        a = entry.analysis
        for r in entry.results:
            writer.writerow(
                [
                    _safe_csv_cell(entry.label),
                    _safe_csv_cell(entry.source_type),
                    r.original_size,
                    f"{a.entropy_h0:.6f}",
                    f"{a.entropy_h1:.6f}",
                    f"{a.mutual_info_bpb:.6f}",
                    a.h1_bias_warning,
                    _safe_csv_cell(a.recommendation),
                    _safe_csv_cell(r.codec_id),
                    _safe_csv_cell(r.name),
                    _safe_csv_cell(r.family),
                    r.available,
                    r.compressed_size,
                    f"{r.ratio:.6f}" if r.ratio != float("inf") else "",
                    f"{r.space_savings_pct:.4f}",
                    f"{r.bits_per_byte:.6f}",
                    f"{r.overhead_vs_h0_bpb:.6f}",
                    f"{r.overhead_vs_h1_bpb:.6f}",
                    f"{r.h0_efficiency_pct:.4f}" if r.h0_efficiency_pct is not None else "",
                    r.expanded,
                    r.is_pareto_optimal,
                    r.trials,
                    r.warmup,
                    r.loops_per_trial,
                    f"{r.comp_time_median_s:.9f}",
                    f"{r.comp_time_mean_s:.9f}",
                    f"{r.comp_time_std_s:.9f}",
                    f"{r.decomp_time_median_s:.9f}",
                    f"{r.compress_throughput_mbps:.4f}",
                    f"{r.decompress_throughput_mbps:.4f}",
                    r.peak_python_heap_compress_bytes,
                    r.peak_python_heap_decompress_bytes,
                    r.verified_lossless,
                    r.sha256_original,
                    r.sha256_roundtrip,
                    _safe_csv_cell(r.error or ""),
                ]
            )
    return buf.getvalue()


def _fmt_ratio(r: CodecBenchmarkResult) -> str:
    if r.original_size == 0:
        return "N/A"
    if r.ratio == float("inf"):
        return "inf"
    return f"{r.ratio:.3f}x"


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.2f} KiB"
    return f"{n / (1024 * 1024):.2f} MiB"


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def render_markdown(report: BenchmarkReport) -> str:
    lines: List[str] = [
        "# CompressionLab Pro — Benchmark Report",
        "",
        f"- **Generated (UTC)**: `{report.generated_at_utc}`",
        f"- **Tool / Schema**: `v{report.tool_version}` (schema `{report.schema_version}`)",
        f"- **Runtime**: Python `{report.python_version}` on `{_md_escape(report.platform_info)}`",
        f"- **Protocol**: `{report.warmup}` warmup + `{report.trials}` timed trials per codec (sequential, `time.perf_counter()`, SHA-256 verified)",
        "",
    ]

    for entry in report.entries:
        a = entry.analysis
        lines.extend(
            [
                f"## Dataset: `{_md_escape(entry.label)}`",
                "",
                f"- **Size**: `{a.size:,}` bytes ({_fmt_bytes(a.size)})",
                f"- **Shannon $H_0$**: `{a.entropy_h0:.4f}` bpb (Miller-Madow: `{a.entropy_h0_miller_madow:.4f}` bpb, theoretical bound: `{a.h0_bound_bytes:,}` B)",
                f"- **Markov $H_1(X_t \\mid X_{{t-1}})$**: `{a.entropy_h1:.4f}` bpb (mutual info $I$: `{a.mutual_info_bpb:.4f}` bpb"
                + (", ⚠️ finite-sample bias warning" if a.h1_bias_warning else "")
                + ")",
                f"- **Compressibility**: {a.compressibility}",
                f"- **Recommended codec**: `{a.recommendation}` — {_md_escape(a.recommendation_reason)}",
                f"- **Best size**: `{entry.winner_ratio_codec}` | **Fastest non-store**: `{entry.winner_speed_codec}` | **Pareto frontier**: `{', '.join(entry.pareto_codecs)}`",
                "",
                "| Codec | Family | Size (B) | Ratio | Savings | bpb | vs H0 | vs H1 | Comp MB/s | Decomp MB/s | Traced Heap* | Pareto | SHA-256 |",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|",
            ]
        )
        for r in entry.results:
            if not r.available or r.error:
                lines.append(
                    f"| {_md_escape(r.name)} | `{r.family}` | — | — | — | — | — | — | — | — | — | — | ERR: {_md_escape(r.error or 'unavailable')} |"
                )
                continue
            sav = f"{r.space_savings_pct:+.1f}%"
            flag = "★" if r.is_pareto_optimal else ""
            ok = "PASS" if r.verified_lossless else "FAIL"
            exp_note = " (exp)" if r.expanded else ""
            lines.append(
                f"| {_md_escape(r.name)} | `{r.family}` | {r.compressed_size:,} | {_fmt_ratio(r)} | {sav}{exp_note} | "
                f"{r.bits_per_byte:.3f} | {r.overhead_vs_h0_bpb:+.3f} | {r.overhead_vs_h1_bpb:+.3f} | "
                f"{r.compress_throughput_mbps:.2f} | {r.decompress_throughput_mbps:.2f} | "
                f"{_fmt_bytes(r.peak_python_heap_compress_bytes)} | {flag} | {ok} |"
            )
        lines.append("")

    lines.append("## Methodology Notes")
    lines.append("")
    for note in report.notes:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)


def _safe_json_for_script(obj: Dict[str, object]) -> str:
    """Serialize JSON safely for inline ``<script type="application/json">`` embedding."""
    raw = json.dumps(_sanitize_json_obj(obj), separators=(",", ":"), allow_nan=False)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_html_dashboard(report: BenchmarkReport) -> str:
    """Generate a self-contained, zero-CDN interactive HTML benchmark dashboard."""
    data_json = _safe_json_for_script(report.to_dict(include_distribution=True))
    return _DASHBOARD_TEMPLATE.replace("__CLP_EMBEDDED_JSON__", data_json)


_DASHBOARD_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>CompressionLab Pro — Interactive Benchmark Dashboard</title>
<style>
  :root {
    --bg: #070b1a;
    --surface: #0f162e;
    --surface-2: #162040;
    --surface-3: #1d2952;
    --border: #25335e;
    --text: #e8eefc;
    --muted: #93a4cc;
    --accent: #22d3ee;
    --accent-2: #a78bfa;
    --good: #34d399;
    --warn: #fbbf24;
    --bad: #fb7185;
    --orange: #fb923c;
    --shadow: 0 18px 42px rgba(0, 0, 0, 0.35);
    --font-sans: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
  }
  [data-theme="light"] {
    --bg: #f4f7fc;
    --surface: #ffffff;
    --surface-2: #eef3fb;
    --surface-3: #e3ebf7;
    --border: #cbd7ea;
    --text: #0f172a;
    --muted: #475569;
    --accent: #0284c7;
    --accent-2: #6d28d9;
    --good: #059669;
    --warn: #b45309;
    --bad: #e11d48;
    --orange: #c2410c;
    --shadow: 0 10px 28px rgba(15, 23, 42, 0.08);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: var(--font-sans);
    background:
      radial-gradient(circle at 12% 0%, rgba(34, 211, 238, 0.09), transparent 36%),
      radial-gradient(circle at 88% 8%, rgba(167, 139, 250, 0.09), transparent 34%),
      var(--bg);
    color: var(--text);
    line-height: 1.5;
    min-height: 100vh;
  }
  .wrap { max-width: 1380px; margin: 0 auto; padding: 1.5rem 1.25rem 3rem; }
  header.hero {
    display: flex; flex-wrap: wrap; gap: 1rem; align-items: center; justify-content: space-between;
    background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
    padding: 1.25rem 1.5rem; box-shadow: var(--shadow); margin-bottom: 1.25rem;
  }
  .brand { display: flex; align-items: center; gap: 0.9rem; }
  .brand-mark {
    width: 44px; height: 44px; border-radius: 12px;
    background: linear-gradient(135deg, var(--accent), var(--accent-2));
    display: grid; place-items: center; flex-shrink: 0;
  }
  h1 { font-size: 1.35rem; letter-spacing: -0.02em; }
  .subtitle { color: var(--muted); font-size: 0.85rem; }
  .meta-line { font-family: var(--font-mono); font-size: 0.75rem; color: var(--muted); margin-top: 0.25rem; }
  .hero-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
  button, .pill {
    font-family: var(--font-sans); font-size: 0.8rem; font-weight: 600;
    border-radius: 8px; border: 1px solid var(--border); background: var(--surface-2);
    color: var(--text); padding: 0.45rem 0.8rem; cursor: pointer; transition: 140ms ease;
  }
  button:hover, .pill:hover { border-color: var(--accent); color: var(--accent); }
  button:focus-visible, input:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .pill.active { background: var(--accent); border-color: var(--accent); color: #05111f; }
  .tabs { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 1.25rem; }
  .tab {
    border-radius: 10px; padding: 0.55rem 0.95rem; border: 1px solid var(--border);
    background: var(--surface); color: var(--muted); cursor: pointer; font-weight: 600; font-size: 0.84rem;
  }
  .tab.active {
    background: var(--surface-3); color: var(--accent); border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent) inset;
  }
  .lesson-banner {
    background: var(--surface); border: 1px solid var(--border); border-left: 4px solid var(--accent);
    border-radius: 12px; padding: 0.95rem 1.2rem; margin-bottom: 1.25rem;
    display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.75rem; align-items: center;
  }
  .lesson-banner strong { color: var(--accent); }
  .lesson-text { font-size: 0.9rem; color: var(--text); }
  .lesson-sub { font-size: 0.8rem; color: var(--muted); margin-top: 0.2rem; }
  .rec-chip {
    font-family: var(--font-mono); font-size: 0.78rem; padding: 0.35rem 0.65rem;
    border-radius: 999px; background: rgba(52, 211, 153, 0.14); color: var(--good);
    border: 1px solid var(--good); white-space: nowrap;
  }
  .kpi-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 0.85rem; margin-bottom: 1.25rem;
  }
  .kpi {
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
    padding: 0.9rem 1rem;
  }
  .kpi-label { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
  .kpi-val { font-family: var(--font-mono); font-size: 1.35rem; font-weight: 700; margin-top: 0.25rem; }
  .kpi-note { font-size: 0.75rem; color: var(--muted); margin-top: 0.2rem; }
  .warn-text { color: var(--warn); }
  .good-text { color: var(--good); }
  .bad-text { color: var(--bad); }
  .accent-text { color: var(--accent); }
  .charts-grid {
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1rem; margin-bottom: 1.25rem;
  }
  @media (max-width: 980px) { .charts-grid { grid-template-columns: 1fr; } }
  .panel {
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    padding: 1.1rem 1.2rem; margin-bottom: 1.25rem; box-shadow: var(--shadow);
  }
  .charts-grid .panel { margin-bottom: 0; }
  .panel-head {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 0.6rem; margin-bottom: 0.8rem;
  }
  .panel-title { font-size: 0.98rem; font-weight: 700; letter-spacing: -0.01em; }
  .panel-sub { font-size: 0.78rem; color: var(--muted); }
  svg.chart { width: 100%; height: auto; display: block; overflow: visible; }
  .legend { display: flex; flex-wrap: wrap; gap: 0.75rem; font-size: 0.75rem; color: var(--muted); margin-top: 0.4rem; }
  .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 0.35rem; vertical-align: middle; }
  .controls { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
  input[type="search"] {
    background: var(--surface-2); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 0.42rem 0.7rem; font-size: 0.82rem; min-width: 190px;
  }
  .table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 10px; }
  table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
  th, td { padding: 0.52rem 0.65rem; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }
  th {
    background: var(--surface-2); color: var(--muted); font-size: 0.72rem;
    text-transform: uppercase; letter-spacing: 0.05em; cursor: pointer; user-select: none;
    position: sticky; top: 0;
  }
  th:hover { color: var(--accent); }
  th:first-child, td:first-child, th.left, td.left { text-align: left; }
  td.mono { font-family: var(--font-mono); }
  tbody tr:hover { background: var(--surface-2); }
  .badge {
    display: inline-block; padding: 0.12rem 0.45rem; border-radius: 999px; font-size: 0.7rem;
    font-weight: 700; font-family: var(--font-mono); border: 1px solid transparent;
  }
  .b-pure { background: rgba(167, 139, 250, 0.16); color: var(--accent-2); border-color: rgba(167, 139, 250, 0.45); }
  .b-stdlib { background: rgba(34, 211, 238, 0.14); color: var(--accent); border-color: rgba(34, 211, 238, 0.4); }
  .b-opt { background: rgba(251, 146, 60, 0.14); color: var(--orange); border-color: rgba(251, 146, 60, 0.4); }
  .b-base { background: rgba(147, 164, 204, 0.16); color: var(--muted); border-color: var(--border); }
  .b-pass { background: rgba(52, 211, 153, 0.14); color: var(--good); border-color: rgba(52, 211, 153, 0.4); }
  .b-fail { background: rgba(251, 113, 133, 0.16); color: var(--bad); border-color: rgba(251, 113, 133, 0.45); }
  .b-pareto { background: rgba(251, 191, 36, 0.16); color: var(--warn); border-color: rgba(251, 191, 36, 0.45); }
  .heatmap td.hm { font-family: var(--font-mono); font-size: 0.76rem; font-weight: 600; text-align: center; }
  ul.notes { padding-left: 1.2rem; color: var(--muted); font-size: 0.82rem; display: grid; gap: 0.3rem; }
  footer { text-align: center; color: var(--muted); font-size: 0.78rem; margin-top: 1.5rem; }
  .tooltip {
    position: fixed; pointer-events: none; z-index: 50;
    background: var(--surface-3); border: 1px solid var(--accent); color: var(--text);
    padding: 0.45rem 0.65rem; border-radius: 8px; font-size: 0.75rem; font-family: var(--font-mono);
    box-shadow: var(--shadow); opacity: 0; transition: opacity 100ms ease; max-width: 280px;
  }
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
          <rect x="3" y="5" width="7" height="14" rx="2" fill="#05111f" opacity="0.9"/>
          <rect x="12" y="9" width="4" height="10" rx="1.5" fill="#05111f" opacity="0.75"/>
          <rect x="18" y="12" width="3" height="7" rx="1" fill="#05111f" opacity="0.6"/>
          <path d="M11 4L20 4M17 1.5L20 4L17 6.5" stroke="#05111f" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
      <div>
        <h1>CompressionLab Pro — Interactive Benchmark Dashboard</h1>
        <p class="subtitle">Zero-dependency offline report · Shannon H<sub>0</sub>, Markov H<sub>1</sub>, Pareto Frontier &amp; SHA-256 Verified</p>
        <div class="meta-line" id="metaLine"></div>
      </div>
    </div>
    <div class="hero-actions">
      <button type="button" id="btnExportCsv">Export CSV</button>
      <button type="button" id="btnExportJson">Export JSON</button>
      <button type="button" id="btnTheme">Light Mode</button>
    </div>
  </header>

  <nav class="tabs" id="corpusTabs" aria-label="Dataset selector"></nav>
  <section class="lesson-banner" id="lessonBanner"></section>
  <section class="kpi-grid" id="kpiGrid"></section>

  <section class="charts-grid">
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">Achieved Bits/Byte vs Shannon Bounds</div>
          <div class="panel-sub">Dashed vertical lines show H<sub>1</sub> Markov, H<sub>0</sub> Shannon, and 8.0 bpb raw</div>
        </div>
      </div>
      <div id="bpbChartWrap"></div>
      <div class="legend">
        <span><span class="dot" style="background:var(--accent-2)"></span>Pure Python</span>
        <span><span class="dot" style="background:var(--accent)"></span>Stdlib C</span>
        <span><span class="dot" style="background:var(--orange)"></span>Optional C</span>
        <span><span class="dot" style="background:var(--muted)"></span>Baseline</span>
        <span><span class="dot" style="background:var(--bad)"></span>Expanded (&gt;8 bpb)</span>
      </div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">Pareto Frontier: Ratio vs Compress Speed</div>
          <div class="panel-sub">Log-scale decimal MB/s (10<sup>6</sup> B/s); gold line links Pareto-optimal codecs</div>
        </div>
      </div>
      <div id="paretoChartWrap"></div>
      <div class="legend">
        <span><span class="dot" style="background:var(--warn)"></span>Pareto-optimal</span>
        <span>Hover points for exact ratio, median latency &amp; SHA-256 status</span>
      </div>
    </div>
  </section>

  <section class="panel" style="margin-top:1.25rem;">
    <div class="panel-head">
      <div>
        <div class="panel-title">256-Byte Frequency Distribution</div>
        <div class="panel-sub" id="histSubtitle">Dashed horizontal line marks uniform expectation (N / 256)</div>
      </div>
    </div>
    <div id="histChartWrap"></div>
  </section>

  <section class="panel">
    <div class="panel-head">
      <div>
        <div class="panel-title">Detailed Codec Benchmark Matrix</div>
        <div class="panel-sub">Click any column header to sort · All codecs round-trip verified via SHA-256</div>
      </div>
      <div class="controls">
        <input type="search" id="searchInput" placeholder="Filter codecs..." aria-label="Filter codecs" />
        <button type="button" class="pill active" data-family="all">All</button>
        <button type="button" class="pill" data-family="pure_python">Pure Python</button>
        <button type="button" class="pill" data-family="stdlib_c">Stdlib C</button>
        <button type="button" class="pill" data-family="optional_c">Optional C</button>
        <button type="button" class="pill" data-family="pareto">Pareto Only</button>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr id="resultsHeader">
            <th data-sort="name">Codec</th>
            <th data-sort="family" class="left">Family</th>
            <th data-sort="compressed_size">Size (B)</th>
            <th data-sort="ratio">Ratio</th>
            <th data-sort="space_savings_pct">Savings</th>
            <th data-sort="bits_per_byte">bpb</th>
            <th data-sort="overhead_vs_h0_bpb">vs H<sub>0</sub></th>
            <th data-sort="overhead_vs_h1_bpb">vs H<sub>1</sub></th>
            <th data-sort="compress_throughput_mbps">Comp MB/s</th>
            <th data-sort="decompress_throughput_mbps">Decomp MB/s</th>
            <th data-sort="peak_python_heap_compress_bytes">Traced Heap*</th>
            <th data-sort="is_pareto_optimal">Pareto</th>
            <th data-sort="verified_lossless">SHA-256</th>
          </tr>
        </thead>
        <tbody id="resultsBody"></tbody>
      </table>
    </div>
  </section>

  <section class="panel" id="heatmapPanel">
    <div class="panel-head">
      <div>
        <div class="panel-title">Cross-Corpus Space Savings Heatmap (%)</div>
        <div class="panel-sub">Green = strong savings · Neutral = near 0% · Red = expansion (negative savings)</div>
      </div>
    </div>
    <div class="table-wrap">
      <table class="heatmap" id="heatmapTable"></table>
    </div>
  </section>

  <section class="panel">
    <div class="panel-head">
      <div class="panel-title">Scientific &amp; Measurement Methodology Notes</div>
    </div>
    <ul class="notes" id="notesList"></ul>
  </section>

  <footer>CompressionLab Pro · Offline static dashboard generated by Aaron Blevens (ablevens76) suite · Zero external CDN dependencies</footer>
</div>
<div class="tooltip" id="tooltip" role="status" aria-live="polite"></div>

<script id="clp-data" type="application/json">__CLP_EMBEDDED_JSON__</script>
<script>
(function () {
  "use strict";
  var SVG_NS = "http://www.w3.org/2000/svg";
  var report = JSON.parse(document.getElementById("clp-data").textContent);
  var activeIdx = 0;
  var familyFilter = "all";
  var searchQuery = "";
  var sortKey = "compressed_size";
  var sortDir = 1;
  var tooltip = document.getElementById("tooltip");

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    }
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function svgEl(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    }
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }
  function fmtBytes(n) {
    if (n < 1024) return n + " B";
    if (n < 1048576) return (n / 1024).toFixed(2) + " KiB";
    return (n / 1048576).toFixed(2) + " MiB";
  }
  function fmtRatio(r) {
    if (r.original_size === 0) return "N/A";
    if (r.ratio === null || r.ratio === undefined) return "inf";
    return r.ratio.toFixed(3) + "x";
  }
  function familyColor(r) {
    if (r.expanded) return "var(--bad)";
    if (r.family === "pure_python") return "var(--accent-2)";
    if (r.family === "stdlib_c") return "var(--accent)";
    if (r.family === "optional_c") return "var(--orange)";
    return "var(--muted)";
  }
  function familyBadge(family) {
    if (family === "pure_python") return ["Pure Py", "badge b-pure"];
    if (family === "stdlib_c") return ["Stdlib C", "badge b-stdlib"];
    if (family === "optional_c") return ["Opt C", "badge b-opt"];
    return ["Baseline", "badge b-base"];
  }
  function showTip(evt, text) {
    tooltip.textContent = text;
    tooltip.style.opacity = "1";
    var x = Math.min(window.innerWidth - 295, evt.clientX + 14);
    var y = Math.max(8, evt.clientY - 12);
    tooltip.style.left = x + "px";
    tooltip.style.top = y + "px";
  }
  function hideTip() { tooltip.style.opacity = "0"; }

  // Header metadata
  document.getElementById("metaLine").textContent =
    "v" + report.tool_version + " · Python " + report.python_version +
    " · " + report.warmup + " warmup + " + report.trials + " trials · seed=" + report.seed +
    " · " + report.generated_at_utc;

  // Theme toggle
  document.getElementById("btnTheme").addEventListener("click", function () {
    var root = document.documentElement;
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    this.textContent = next === "dark" ? "Light Mode" : "Dark Mode";
  });

  // Export helpers
  function downloadText(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }
  document.getElementById("btnExportJson").addEventListener("click", function () {
    downloadText("compressionlab_report.json", JSON.stringify(report, null, 2), "application/json");
  });
  document.getElementById("btnExportCsv").addEventListener("click", function () {
    var cols = ["label","codec_id","family","original_size","compressed_size","ratio","space_savings_pct","bits_per_byte","overhead_vs_h0_bpb","overhead_vs_h1_bpb","compress_throughput_mbps","decompress_throughput_mbps","peak_python_heap_compress_bytes","is_pareto_optimal","verified_lossless"];
    var csvCell = function (v) {
      var s = v === null || v === undefined ? "" : String(v);
      if (s && "=+-@\t\r".indexOf(s[0]) >= 0) s = "'" + s;
      return '"' + s.replace(/"/g, '""') + '"';
    };
    var rows = [cols.join(",")];
    report.entries.forEach(function (e) {
      e.results.forEach(function (r) {
        rows.push(cols.map(function (c) {
          return csvCell(c === "label" ? e.label : r[c]);
        }).join(","));
      });
    });
    downloadText("compressionlab_report.csv", rows.join("\n"), "text/csv");
  });

  // Notes
  var notesList = document.getElementById("notesList");
  (report.notes || []).forEach(function (n) {
    notesList.appendChild(el("li", null, n));
  });

  function renderTabs() {
    var tabs = document.getElementById("corpusTabs");
    clear(tabs);
    report.entries.forEach(function (entry, idx) {
      var btn = el("button", { type: "button", class: idx === activeIdx ? "tab active" : "tab" }, entry.label);
      btn.addEventListener("click", function () {
        activeIdx = idx;
        renderActive();
      });
      tabs.appendChild(btn);
    });
  }

  function renderBanner(entry) {
    var a = entry.analysis;
    var banner = document.getElementById("lessonBanner");
    clear(banner);
    var left = el("div");
    var t = el("div", { class: "lesson-text" });
    t.appendChild(el("strong", null, entry.label + " — "));
    t.appendChild(document.createTextNode(entry.description || (fmtBytes(a.size) + " dataset")));
    left.appendChild(t);
    if (entry.expected_lesson) {
      left.appendChild(el("div", { class: "lesson-sub" }, "Insight: " + entry.expected_lesson));
    }
    left.appendChild(el("div", { class: "lesson-sub" }, "Recommendation rationale: " + a.recommendation_reason));
    banner.appendChild(left);
    banner.appendChild(el("span", { class: "rec-chip" }, "REC: " + a.recommendation));
  }

  function renderKpis(entry) {
    var a = entry.analysis;
    var grid = document.getElementById("kpiGrid");
    clear(grid);
    var best = entry.results.find(function (r) { return r.codec_id === entry.winner_ratio_codec; });
    var cards = [
      ["Payload Size", fmtBytes(a.size), a.size.toLocaleString() + " bytes · " + (a.is_likely_binary ? "Binary" : "Text-like"), "accent-text"],
      ["Shannon H₀", a.entropy_h0.toFixed(4) + " bpb", "MM-corr: " + a.entropy_h0_miller_madow.toFixed(4) + " · bound: " + fmtBytes(a.h0_bound_bytes), ""],
      ["Markov H₁", a.entropy_h1.toFixed(4) + " bpb", (a.h1_bias_warning ? "Bias warning (low coverage)" : "MI gain: " + a.mutual_info_bpb.toFixed(3) + " bpb"), a.h1_bias_warning ? "warn-text" : "good-text"],
      ["Redundancy", a.redundancy_h0_pct.toFixed(1) + "%", a.redundancy_h0_bpb.toFixed(3) + " bpb vs 8.0 · avg run " + a.avg_run_length.toFixed(2) + " B", ""],
      ["Uniformity χ²", a.chi_square_valid && a.chi_square_uniform !== null ? a.chi_square_uniform.toFixed(1) : "N/A", a.chi_square_valid ? ("df=255 · z=" + (a.chi_square_z_score >= 0 ? "+" : "") + a.chi_square_z_score.toFixed(2)) : "Needs ≥ 1280 bytes", ""],
      ["Best Codec", best ? best.codec_id : "—", best ? (fmtRatio(best) + " · " + best.bits_per_byte.toFixed(3) + " bpb") : "", best && best.expanded ? "bad-text" : "good-text"]
    ];
    cards.forEach(function (c) {
      var box = el("div", { class: "kpi" });
      box.appendChild(el("div", { class: "kpi-label" }, c[0]));
      box.appendChild(el("div", { class: "kpi-val " + c[3] }, c[1]));
      box.appendChild(el("div", { class: "kpi-note" }, c[2]));
      grid.appendChild(box);
    });
  }

  function renderBpbChart(entry) {
    var wrap = document.getElementById("bpbChartWrap");
    clear(wrap);
    var a = entry.analysis;
    var items = entry.results.filter(function (r) { return r.available && !r.error; }).slice().sort(function (x, y) {
      return x.bits_per_byte - y.bits_per_byte;
    });
    if (!items.length) { wrap.textContent = "No benchmark results."; return; }
    var rowH = 20, padL = 148, padR = 54, padT = 22, padB = 22, w = 620;
    var plotW = w - padL - padR;
    var h = padT + items.length * rowH + padB;
    var maxBpb = Math.max(8.5, a.entropy_h0 + 0.5);
    items.forEach(function (r) { if (r.bits_per_byte > maxBpb) maxBpb = Math.min(12.0, r.bits_per_byte + 0.5); });
    var xOf = function (v) { return padL + Math.min(maxBpb, Math.max(0, v)) / maxBpb * plotW; };

    var svg = svgEl("svg", { class: "chart", viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": "Achieved bits per byte chart" });
    // Grid ticks
    for (var g = 0; g <= Math.floor(maxBpb); g += 2) {
      var gx = xOf(g);
      svg.appendChild(svgEl("line", { x1: gx, y1: padT, x2: gx, y2: h - padB, stroke: "var(--border)", "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: gx, y: h - 6, fill: "var(--muted)", "font-size": 10, "text-anchor": "middle" }, g + " bpb"));
    }
    // Bars
    items.forEach(function (r, idx) {
      var y = padT + idx * rowH;
      var bw = Math.max(2, xOf(r.bits_per_byte) - padL);
      svg.appendChild(svgEl("text", { x: padL - 6, y: y + 13, fill: "var(--text)", "font-size": 10.5, "text-anchor": "end", "font-family": "var(--font-mono)" }, r.codec_id));
      var rect = svgEl("rect", { x: padL, y: y + 3, width: bw, height: rowH - 6, rx: 3, fill: familyColor(r), opacity: r.is_pareto_optimal ? 1 : 0.78 });
      rect.addEventListener("mousemove", function (ev) {
        showTip(ev, r.name + "\n" + r.bits_per_byte.toFixed(3) + " bpb (" + fmtBytes(r.compressed_size) + ")\nvs H₀: " + (r.overhead_vs_h0_bpb >= 0 ? "+" : "") + r.overhead_vs_h0_bpb.toFixed(3));
      });
      rect.addEventListener("mouseleave", hideTip);
      svg.appendChild(rect);
      svg.appendChild(svgEl("text", { x: Math.min(w - 4, padL + bw + 5), y: y + 13, fill: r.expanded ? "var(--bad)" : "var(--muted)", "font-size": 9.5, "font-family": "var(--font-mono)" }, r.bits_per_byte.toFixed(2)));
    });
    // Reference lines: merge/stagger H1 and H0 labels cleanly when close
    var refs = Math.abs(a.entropy_h0 - a.entropy_h1) < 0.45
      ? [
          [a.entropy_h0, "H₀=H₁≈" + a.entropy_h0.toFixed(2), "var(--accent)", 0],
          [8.0, "8.0 raw", "var(--bad)", 12]
        ]
      : [
          [a.entropy_h1, "H₁ " + a.entropy_h1.toFixed(2), "var(--good)", 12],
          [a.entropy_h0, "H₀ " + a.entropy_h0.toFixed(2), "var(--accent)", 0],
          [8.0, "8.0 raw", "var(--bad)", 12]
        ];
    refs.forEach(function (ref) {
      var rx = xOf(ref[0]);
      svg.appendChild(svgEl("line", { x1: rx, y1: padT - 4, x2: rx, y2: h - padB, stroke: ref[2], "stroke-width": 1.6, "stroke-dasharray": "4,3" }));
      svg.appendChild(svgEl("text", { x: Math.max(padL + 22, rx), y: 10 + (ref[3] ? 8 : 0), fill: ref[2], "font-size": 9.5, "font-weight": 700, "text-anchor": "middle" }, ref[1]));
    });
    wrap.appendChild(svg);
  }

  function renderParetoChart(entry) {
    var wrap = document.getElementById("paretoChartWrap");
    clear(wrap);
    var items = entry.results.filter(function (r) { return r.available && !r.error && r.codec_id !== "store" && r.compress_throughput_mbps > 0; });
    if (!items.length) { wrap.textContent = "No throughput data."; return; }
    var w = 620, h = 420, padL = 58, padR = 24, padT = 20, padB = 42;
    var plotW = w - padL - padR, plotH = h - padT - padB;
    var logSpeeds = items.map(function (r) { return Math.log10(Math.max(1e-3, r.compress_throughput_mbps)); });
    var minX = Math.floor(Math.min.apply(null, logSpeeds) * 2) / 2 - 0.1;
    var maxX = Math.ceil(Math.max.apply(null, logSpeeds) * 2) / 2 + 0.1;
    if (maxX - minX < 0.8) maxX = minX + 0.8;
    var ratios = items.map(function (r) { return r.ratio || 1; });
    var useLogY = (Math.max.apply(null, ratios) / Math.max(0.1, Math.min.apply(null, ratios))) > 12;
    var yVal = function (v) { return useLogY ? Math.log10(Math.max(0.1, v)) : v; };
    var ys = ratios.map(yVal);
    var minY = Math.min.apply(null, ys);
    var maxY = Math.max.apply(null, ys);
    var padY = (maxY - minY) * 0.12 || 0.5;
    minY -= padY; maxY += padY;
    var xOf = function (s) { return padL + (Math.log10(Math.max(1e-3, s)) - minX) / (maxX - minX) * plotW; };
    var yOf = function (r) { return padT + plotH - (yVal(r) - minY) / (maxY - minY) * plotH; };

    var svg = svgEl("svg", { class: "chart", viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": "Pareto frontier scatter plot" });
    // Axes grid
    for (var tx = Math.ceil(minX); tx <= Math.floor(maxX); tx++) {
      var gx = padL + (tx - minX) / (maxX - minX) * plotW;
      svg.appendChild(svgEl("line", { x1: gx, y1: padT, x2: gx, y2: padT + plotH, stroke: "var(--border)", "stroke-width": 1 }));
      var lbl = Math.pow(10, tx);
      svg.appendChild(svgEl("text", { x: gx, y: padT + plotH + 16, fill: "var(--muted)", "font-size": 10, "text-anchor": "middle" }, lbl >= 1 ? lbl.toFixed(0) : lbl.toFixed(2)));
    }
    for (var i = 0; i <= 4; i++) {
      var frac = i / 4;
      var gy = padT + plotH - frac * plotH;
      var val = minY + frac * (maxY - minY);
      var disp = useLogY ? Math.pow(10, val) : val;
      svg.appendChild(svgEl("line", { x1: padL, y1: gy, x2: w - padR, y2: gy, stroke: "var(--border)", "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: padL - 7, y: gy + 4, fill: "var(--muted)", "font-size": 10, "text-anchor": "end" }, disp >= 100 ? disp.toFixed(0) + "x" : disp.toFixed(2) + "x"));
    }
    svg.appendChild(svgEl("text", { x: padL + plotW / 2, y: h - 6, fill: "var(--muted)", "font-size": 11, "text-anchor": "middle" }, "Compress Throughput — MB/s (10⁶ B/s, log₁₀ scale)"));
    svg.appendChild(svgEl("text", { x: 14, y: padT + plotH / 2, fill: "var(--muted)", "font-size": 11, "text-anchor": "middle", transform: "rotate(-90 14 " + (padT + plotH / 2) + ")" }, "Compression Ratio" + (useLogY ? " (log₁₀)" : "")));

    // Pareto line
    var paretoPts = items.filter(function (r) { return r.is_pareto_optimal; }).sort(function (a, b) {
      return a.compress_throughput_mbps - b.compress_throughput_mbps;
    });
    if (paretoPts.length > 1) {
      var d = paretoPts.map(function (r, idx) { return (idx === 0 ? "M" : "L") + xOf(r.compress_throughput_mbps).toFixed(1) + "," + yOf(r.ratio || 1).toFixed(1); }).join(" ");
      svg.appendChild(svgEl("path", { d: d, fill: "none", stroke: "var(--warn)", "stroke-width": 2, "stroke-dasharray": "5,4" }));
    } else if (entry.pareto_codecs && entry.pareto_codecs.length === 1 && entry.pareto_codecs[0] === "store") {
      svg.appendChild(svgEl("text", { x: padL + plotW / 2, y: padT + 18, fill: "var(--warn)", "font-size": 11, "font-weight": 700, "text-anchor": "middle" }, "Store (1.000x) dominates all codecs — Shannon limit / pigeonhole expansion"));
    }
    items.forEach(function (r) {
      var cx = xOf(r.compress_throughput_mbps);
      var cy = yOf(r.ratio || 1);
      var circ = svgEl("circle", {
        cx: cx, cy: cy, r: r.is_pareto_optimal ? 6.5 : 4.8,
        fill: r.is_pareto_optimal ? "var(--warn)" : familyColor(r),
        stroke: "var(--surface)", "stroke-width": 1.6
      });
      circ.addEventListener("mousemove", function (ev) {
        showTip(ev, r.name + (r.is_pareto_optimal ? " ★ Pareto" : "") + "\nRatio: " + fmtRatio(r) + " (" + r.bits_per_byte.toFixed(3) + " bpb)\nComp: " + r.compress_throughput_mbps.toFixed(2) + " MB/s\nDecomp: " + r.decompress_throughput_mbps.toFixed(2) + " MB/s\nSHA-256: " + (r.verified_lossless ? "PASS" : "FAIL"));
      });
      circ.addEventListener("mouseleave", hideTip);
      svg.appendChild(circ);
      if (r.is_pareto_optimal) {
        svg.appendChild(svgEl("text", { x: cx + 8, y: cy + 3, fill: "var(--text)", "font-size": 9.5, "font-family": "var(--font-mono)" }, r.codec_id));
      }
    });
    wrap.appendChild(svg);
  }

  function renderHistogram(entry) {
    var wrap = document.getElementById("histChartWrap");
    clear(wrap);
    var dist = entry.analysis.byte_distribution || [];
    if (!dist.length) { wrap.textContent = "No histogram data."; return; }
    var maxC = Math.max(1, Math.max.apply(null, dist));
    var expected = entry.analysis.size / 256;
    var w = 1040, h = 155, padL = 44, padR = 12, padT = 14, padB = 22;
    var plotW = w - padL - padR, plotH = h - padT - padB;
    var bw = plotW / 256;
    var svg = svgEl("svg", { class: "chart", viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": "256-bin byte frequency histogram" });
    dist.forEach(function (cnt, b) {
      if (cnt <= 0) return;
      var bh = (cnt / maxC) * plotH;
      var rect = svgEl("rect", { x: padL + b * bw, y: padT + plotH - bh, width: Math.max(1, bw - 0.3), height: bh, fill: "var(--accent)", opacity: 0.85 });
      rect.addEventListener("mousemove", function (ev) {
        var ch = (b >= 32 && b < 127) ? (" '" + String.fromCharCode(b) + "'") : "";
        showTip(ev, "Byte 0x" + b.toString(16).toUpperCase().padStart(2, "0") + ch + "\nCount: " + cnt + " (" + ((cnt / Math.max(1, entry.analysis.size)) * 100).toFixed(2) + "%)");
      });
      rect.addEventListener("mouseleave", hideTip);
      svg.appendChild(rect);
    });
    if (expected > 0 && expected <= maxC) {
      var ey = padT + plotH - (expected / maxC) * plotH;
      svg.appendChild(svgEl("line", { x1: padL, y1: ey, x2: w - padR, y2: ey, stroke: "var(--warn)", "stroke-width": 1.3, "stroke-dasharray": "4,3" }));
    }
    [0, 64, 128, 192, 255].forEach(function (b) {
      svg.appendChild(svgEl("text", { x: padL + b * bw, y: h - 5, fill: "var(--muted)", "font-size": 9.5, "text-anchor": "middle" }, "0x" + b.toString(16).toUpperCase().padStart(2, "0")));
    });
    svg.appendChild(svgEl("text", { x: padL - 5, y: padT + 8, fill: "var(--muted)", "font-size": 9.5, "text-anchor": "end" }, String(maxC)));
    svg.appendChild(svgEl("text", { x: padL - 5, y: padT + plotH, fill: "var(--muted)", "font-size": 9.5, "text-anchor": "end" }, "0"));
    document.getElementById("histSubtitle").textContent =
      entry.analysis.unique_bytes + "/256 unique bytes · perplexity 2^H₀ = " +
      entry.analysis.effective_alphabet_size.toFixed(1) + " · dashed line = uniform (" + expected.toFixed(1) + "/bin)";
    wrap.appendChild(svg);
  }

  function renderTable(entry) {
    var body = document.getElementById("resultsBody");
    clear(body);
    var rows = entry.results.filter(function (r) {
      if (familyFilter === "pareto" && !r.is_pareto_optimal) return false;
      if (familyFilter !== "all" && familyFilter !== "pareto" && r.family !== familyFilter) return false;
      if (searchQuery) {
        var hay = (r.codec_id + " " + r.name + " " + r.family).toLowerCase();
        if (hay.indexOf(searchQuery) < 0) return false;
      }
      return true;
    }).slice();
    rows.sort(function (a, b) {
      var av = a[sortKey], bv = b[sortKey];
      if (av === null || av === undefined) av = sortDir > 0 ? Infinity : -Infinity;
      if (bv === null || bv === undefined) bv = sortDir > 0 ? Infinity : -Infinity;
      if (typeof av === "string") return av.localeCompare(bv) * sortDir;
      return (av > bv ? 1 : av < bv ? -1 : 0) * sortDir;
    });
    rows.forEach(function (r) {
      var tr = el("tr");
      var tdName = el("td", { class: "left" });
      tdName.appendChild(el("strong", null, r.name));
      tdName.appendChild(el("div", { style: "font-size:0.72rem;color:var(--muted);font-family:var(--font-mono)" }, r.codec_id));
      tr.appendChild(tdName);
      var fb = familyBadge(r.family);
      var tdFam = el("td", { class: "left" });
      tdFam.appendChild(el("span", { class: fb[1] }, fb[0]));
      tr.appendChild(tdFam);

      if (!r.available || r.error) {
        var tdErr = el("td", { colspan: "11", class: "left bad-text mono" }, r.error || "unavailable");
        tr.appendChild(tdErr);
        body.appendChild(tr);
        return;
      }
      tr.appendChild(el("td", { class: "mono" }, r.compressed_size.toLocaleString()));
      tr.appendChild(el("td", { class: "mono" + (r.expanded ? " bad-text" : " accent-text") }, fmtRatio(r)));
      tr.appendChild(el("td", { class: "mono" + (r.space_savings_pct < 0 ? " bad-text" : " good-text") }, (r.space_savings_pct >= 0 ? "+" : "") + r.space_savings_pct.toFixed(1) + "%"));
      tr.appendChild(el("td", { class: "mono" }, r.bits_per_byte.toFixed(3)));
      tr.appendChild(el("td", { class: "mono" }, (r.overhead_vs_h0_bpb >= 0 ? "+" : "") + r.overhead_vs_h0_bpb.toFixed(3)));
      tr.appendChild(el("td", { class: "mono" }, (r.overhead_vs_h1_bpb >= 0 ? "+" : "") + r.overhead_vs_h1_bpb.toFixed(3)));
      tr.appendChild(el("td", { class: "mono" }, r.compress_throughput_mbps.toFixed(2)));
      tr.appendChild(el("td", { class: "mono" }, r.decompress_throughput_mbps.toFixed(2)));
      tr.appendChild(el("td", { class: "mono" }, fmtBytes(r.peak_python_heap_compress_bytes)));
      var tdP = el("td");
      if (r.is_pareto_optimal) tdP.appendChild(el("span", { class: "badge b-pareto" }, "★"));
      else tdP.textContent = "—";
      tr.appendChild(tdP);
      var tdV = el("td");
      tdV.appendChild(el("span", { class: r.verified_lossless ? "badge b-pass" : "badge b-fail" }, r.verified_lossless ? "PASS" : "FAIL"));
      tr.appendChild(tdV);
      body.appendChild(tr);
    });
  }

  function renderHeatmap() {
    var table = document.getElementById("heatmapTable");
    clear(table);
    var panel = document.getElementById("heatmapPanel");
    if (report.entries.length < 2) { panel.style.display = "none"; return; }
    panel.style.display = "block";
    var codecIds = [];
    var seen = {};
    report.entries.forEach(function (e) {
      e.results.forEach(function (r) {
        if (!seen[r.codec_id] && r.available && !r.error) { seen[r.codec_id] = true; codecIds.push(r.codec_id); }
      });
    });
    var thead = el("thead");
    var hr = el("tr");
    hr.appendChild(el("th", { class: "left" }, "Codec"));
    report.entries.forEach(function (e) { hr.appendChild(el("th", null, e.label)); });
    thead.appendChild(hr);
    table.appendChild(thead);

    var tbody = el("tbody");
    codecIds.forEach(function (cid) {
      var tr = el("tr");
      tr.appendChild(el("td", { class: "left mono" }, cid));
      report.entries.forEach(function (e) {
        var r = e.results.find(function (x) { return x.codec_id === cid; });
        var td = el("td", { class: "hm" });
        if (!r || !r.available || r.error) {
          td.textContent = "—";
        } else {
          var s = r.space_savings_pct;
          td.textContent = (s >= 0 ? "+" : "") + s.toFixed(1) + "%";
          if (s > 0) {
            var alpha = Math.min(0.55, 0.08 + (s / 100) * 0.47);
            td.style.background = "rgba(52, 211, 153, " + alpha.toFixed(2) + ")";
          } else if (s < 0) {
            var neg = Math.min(0.55, 0.14 + (Math.min(30, -s) / 30) * 0.41);
            td.style.background = "rgba(251, 113, 133, " + neg.toFixed(2) + ")";
          }
        }
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
  }

  function renderActive() {
    var entry = report.entries[activeIdx];
    if (!entry) return;
    renderTabs();
    renderBanner(entry);
    renderKpis(entry);
    renderBpbChart(entry);
    renderParetoChart(entry);
    renderHistogram(entry);
    renderTable(entry);
  }

  // Filter & sort listeners
  document.querySelectorAll(".pill[data-family]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".pill[data-family]").forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");
      familyFilter = btn.getAttribute("data-family");
      renderTable(report.entries[activeIdx]);
    });
  });
  document.getElementById("searchInput").addEventListener("input", function () {
    searchQuery = this.value.trim().toLowerCase();
    renderTable(report.entries[activeIdx]);
  });
  document.querySelectorAll("#resultsHeader th[data-sort]").forEach(function (th) {
    th.addEventListener("click", function () {
      var key = th.getAttribute("data-sort");
      if (sortKey === key) sortDir *= -1;
      else { sortKey = key; sortDir = key === "ratio" || key === "space_savings_pct" || key.indexOf("throughput") >= 0 ? -1 : 1; }
      renderTable(report.entries[activeIdx]);
    });
  });

  renderHeatmap();
  renderActive();
})();
</script>
</body>
</html>
"""
