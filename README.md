<div align="center">

![CompressionLab Pro Banner](docs/assets/banner.svg)

<p>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white" />
  <img alt="Zero Required Deps" src="https://img.shields.io/badge/Core%20Deps-Zero%20(Stdlib)-34d399" />
  <img alt="SHA-256 Verified" src="https://img.shields.io/badge/Integrity-SHA--256%20Verified-22d3ee" />
  <img alt="Offline Ready" src="https://img.shields.io/badge/Dashboard-100%25%20Offline%20HTML-a78bfa" />
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-fbbf24" />
</p>

**Entropy-driven lossless compression analysis, educational reference codecs, Pareto-frontier benchmarking, and a self-contained interactive HTML dashboard — zero required dependencies, zero paid API keys, 100% offline.**

</div>

> **Repository note:** An empty GitHub repository (`CLP`) references CompressionLabPro v2.0. This upgraded **CompressionLab Pro v2.1.0** codebase supersedes it with a working zero-dependency engine, tests, pure-Python & pure-TS codecs, interactive dashboard, and hardened API.

---

## Why This Exists

Most compression "benchmarks" throw a single `time.time()` around `gzip` and declare a winner. CompressionLab Pro lets you **see the information theory directly**:

1. **Why Huffman stops at $H_0$** — pure-Python Canonical Huffman hits `4.628 bpb` on English prose ($H_0 = 4.549$) and `2.009 bpb` on periodic DNA ($H_0 = 2.000$).
2. **Why dictionary & context coders break below $H_0$** — `LZ77`, `BWT + MTF`, `bzip2`, `zlib`, `Zstd`, `Brotli`, and `LZMA` exploit inter-byte correlations quantified by **first-order conditional (Markov) entropy $H_1(X_t \mid X_{t-1})$** and higher-order periodicity.
3. **Why no codec beats randomness** — on seeded uniform PRNG bytes ($H_0 \approx 7.99$ bpb), **every single real lossless codec expands the data** by the Shannon source-coding theorem and pigeonhole principle — and `store` rightfully wins!

---

## Architecture

```mermaid
flowchart LR
    Input["File or 6 Seeded Corpora"] --> Analysis["analysis.py<br/>H0, Miller-Madow, H1 Markov,<br/>MI, Chi-Square, Bias Warning"]
    Input --> Codecs["codecs/<br/>Pure-Python + Stdlib C + Optional C"]
    Analysis --> Engine["benchmark.py<br/>Sequential Warmup + Adaptive Loops<br/>perf_counter + tracemalloc + SHA-256"]
    Codecs --> Engine
    Engine --> Reports["reports.py<br/>JSON · CSV · Markdown · Offline HTML SVG"]
    Engine --> API["backend/server.py<br/>Hardened FastAPI Adapter (Optional)"]
    API --> UI["App.tsx + lib/compressionLab.ts<br/>Offline-First Browser Workbench"]
```

---

## Quickstart (Zero Installs Required!)

Run directly with **Python 3.9+ standard library** from the repository root:

```bash
# List all available pure-Python, stdlib C, and optional C codecs
python -m compressionlab codecs

# List the 6 deterministic synthetic corpora
python -m compressionlab corpora

# Analyze a file's Shannon H0, Markov H1, chi-square uniformity, and recommendation
python -m compressionlab analyze README.md

# Benchmark ALL 6 corpora and generate JSON, CSV, Markdown, and an interactive HTML dashboard
python -m compressionlab benchmark --corpus all --size 16384 --trials 5 --warmup 1 \
  --json docs/benchmark_results.json \
  --csv docs/benchmark_results.csv \
  --md docs/BENCHMARK_REPORT.md \
  --html docs/dashboard.html
```

Open [`docs/dashboard.html`](docs/dashboard.html) directly in any browser — **zero CDN calls, zero server required**, featuring:
- Interactive corpus tabs & dark/light theme toggle
- Inline SVG **Bits/Byte vs $H_0$, $H_1$, and 8.0 raw** bar chart
- Inline SVG **Pareto Frontier** log-scale throughput vs ratio scatter plot with hover tooltips
- Interactive **256-bin byte frequency histogram**
- **Cross-corpus space-savings heatmap**
- Sortable/filterable codec table (`Pure Python`, `Stdlib C`, `Optional C`, `Pareto Only`) + client-side JSON/CSV download

### Optional Native C Codecs & FastAPI Server

Core CLI and reports need zero external packages. To add `zstd`, `brotli`, `lz4`, and the HTTP API:

```bash
pip install -r backend/requirements.txt
# Run from the REPOSITORY ROOT (fixes legacy cd-backend ModuleNotFoundError):
python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000
```

### Optional Offline-First React / Vite Workbench

`App.tsx` now runs `store`, `rle`, `huffman`, `lz77`, and `bwt-mtf` **locally inside the browser** via `lib/compressionLab.ts` (zero AI Studio CDNs, zero API key leakage), with an optional toggle to connect to the FastAPI backend for native C codecs:

```bash
npm install
npm run lint   # tsc --noEmit (strict mode)
npm run build  # vite production build
npm run dev    # local dev server on 127.0.0.1:3000
```

---

## Codec Lineup

| Family | Codecs | Notes |
|---|---|---|
| **Baseline** | `store` | Uncompressed `1.000x` / `8.000 bpb` reference so expansion is unmistakable |
| **Pure Python** | `rle`, `huffman`, `lz77`, `bwt-mtf` | Educational, self-describing headers, magic/corruption validation, zero deps |
| **Stdlib C** | `zlib` (1/6/9), `gzip` (1/6/9, `mtime=0`), `bz2` (1/5/9), `lzma` (0/6/9) | Always available on Python 3.9+ |
| **Optional C** | `lz4-fast`, `lz4-hc`, `zstd` (1/3/10/19), `brotli` (1/6/11) | Gracefully detected when installed |

---

## Mathematical & Measurement Rigor

- **Zero-order Shannon entropy:** $H_0(X) = -\sum p(x)\log_2 p(x)$ (bits/byte, $[0, 8]$).
- **Miller-Madow bias correction:** $\hat{H}_{0,\text{MM}} = \min\!\left(8,\; H_0 + \frac{K - 1}{2N\ln 2}\right)$.
- **First-order conditional (Markov) entropy:** $H_1(X_t \mid X_{t-1}) = H(X_{t-1}, X_t) - H(X_{t-1})$, with mutual information $I = H(X_t) - H_1 \ge 0$.
- **Finite-sample honesty:** Plug-in $H_1$ suffers severe downward bias when bigram observations $N-1 \ll K^2$; the suite explicitly emits `h1_bias_warning` whenever $(N-1)/K^2 < 5$ (for example, on 16 KiB uniform PRNG bytes where $K=256 \Rightarrow K^2=65{,}536$, empirical $H_1$ artificially drops to `5.77` bpb despite $H_0 = 7.99$!).
- **Uniformity test:** Pearson $\chi^2$ ($\text{df}=255$) with Wilson-Hilferty normal $z$-score, gated to $N \ge 1280$ so expected bin count $\ge 5$.
- **Throughput & timing:** Sequential per-codec execution with discarded warmup, multi-trial `time.perf_counter()` stats (`mean`, `median`, `std`, `min`, `max`), decimal **MB/s ($10^6$ B/s)**, and adaptive inner-loop batching for sub-millisecond codecs.
- **Memory caveat:** `tracemalloc` captures Python heap **and** CPython stdlib codecs routed through `PyMem_RawMalloc` (`zlib`, `bz2`, `lzma` — visibly showing `lzma-9`'s ~673 MiB dictionary reservation!), whereas external C extensions (`zstandard`, `brotli`, `lz4`) using raw `malloc` report only Python wrapper overhead.
- **Lossless verification:** Every trial round-trip is verified bit-for-bit via exact length, equality, and `SHA-256` digest match.

Full measured tables for all 6 corpora live in [`docs/BENCHMARK_REPORT.md`](docs/BENCHMARK_REPORT.md) and [`docs/dashboard.html`](docs/dashboard.html).

---

## Hidden High-Leverage Uses

- **CI regression guard for storage pipelines:** Export `--json` reports on representative payloads to catch compression-ratio or throughput regressions in pull requests.
- **Pre-encryption / pre-compression triage:** Run `compressionlab analyze <blob>` to distinguish already-compressed/encrypted blobs ($H_0 \ge 7.85$, uniform $\chi^2$, recommend `store`) from logs/JSON/telemetry before wasting cloud CPU.
- **Teaching information theory visually:** Hand students `docs/dashboard.html` to contrast `constant`, `periodic_dna`, `structured_json`, and `random_prng` side-by-side with live `bpb` vs $H_0$/$H_1$ lines.

---

## Testing & Verification

```bash
# Python zero-dependency unit suite (entropy math, all codecs, malformed headers, stats, CLI, XSS/CSV safety)
python -m unittest discover -s tests -v

# Zero-dependency TypeScript engine tests (Node 22+/24 native strip-types)
node --test tests/compressionLab.test.ts
```

See [`docs/UPGRADE_AUDIT.md`](docs/UPGRADE_AUDIT.md) for the complete forensic audit and Round 1 → Critique 1 → Round 2 engineering log.

---

## Credits & License

- **Author:** Aaron Blevens ([`ablevens76`](https://github.com/ablevens76))
- **AI Engineering Partner:** Google Antigravity
- **License:** [MIT](LICENSE)
