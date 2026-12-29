# CompressionLab Pro — Upgrade & Forensic Audit Log

## Scope
Repository: `CompressionLabPro` (`ablevens76`)
Upgraded version: `2.1.0`

> Note: A separate empty GitHub repository (`CLP`) references "CompressionLabPro v2.0". `CLP` was intentionally left untouched; this upgraded `CompressionLabPro` v2.1.0 repository supersedes it with a complete zero-dependency Python engine, educational pure-Python reference codecs, interactive static HTML dashboard, hardened FastAPI adapter, and offline-first React/TypeScript workbench.

---

## Original Intent vs. Pre-Upgrade Reality

| Area | Original Intent | Pre-Upgrade Reality (Exact File Citations) |
|---|---|---|
| **Timing & Stats** | Accurate throughput benchmarking | `backend/algorithms.py` used coarse, non-monotonic `time.time()` (zero-second readings on fast codecs on Windows), single cold run, no warmup, no mean/median/std, no `tracemalloc` memory tracking, and dimensionally bogus `efficiency = ratio / compression_time` (units `s^-1`). |
| **Integrity** | Lossless verification | `backend/algorithms.py` and `README.md` used deprecated `hashlib.md5` instead of `hashlib.sha256`. |
| **Codec Coverage** | Multi-algorithm suite | `backend/algorithms.py` had unguarded top-level `import zstandard as zstd` (hard crash if missing), omitted stdlib `zlib` and `bz2`, and lacked educational pure-Python codecs (`RLE`, `Huffman`, `LZ77`, `BWT+MTF`). |
| **Concurrency** | Fast parallel benchmarks | `backend/engine.py::benchmark_all` ran CPU-bound codecs concurrently inside `ThreadPoolExecutor(max_workers=4)`, causing GIL/cache/CPU contention that corrupted wall-clock timings and throughput. |
| **Entropy Analysis** | Entropy-driven recommendation | `backend/analysis.py` computed only zero-order `H0`, required `numpy` solely for `bincount`/`log2`, returned non-JSON-serializable `numpy.int64` for `unique_bytes`, mishandled empty inputs, and recommended `zstd-22` ("maximum effort") on incompressible `>=7.5 bpb` data instead of acknowledging Shannon's limit / pigeonhole principle (`store`). |
| **API Security & Correctness** | Production FastAPI backend | `backend/server.py` set `allow_origins=["*"]` with `allow_credentials=True`, had unbounded `await file.read()` (DoS/OOM), ignored empty text `""` (`if text:`), never attached declared Pydantic `response_model`s, bound `0.0.0.0` with `reload=True`, and `README.md` gave a broken command (`cd backend && python -m uvicorn server:app` -> `ModuleNotFoundError: No module named 'backend'`). |
| **Frontend & Offline Use** | Interactive scientific UI | `index.html` depended on `cdn.tailwindcss.com` and `aistudiocdn.com` importmap; `index.css` imported Google Fonts CDN and trapped scrolling via `body { overflow: hidden }`; `vite.config.ts` leaked `process.env.GEMINI_API_KEY` into the client bundle; `package.json` shipped unused `@google/genai`, `react-markdown`, `recharts` bloat; `App.tsx` had no visualizations, used `any` typing, popped `alert()`, and failed completely without a running backend. |
| **Verification & Repo Hygiene** | Professional OSS suite | Zero unit tests, zero CI workflow, zero `LICENSE`, zero `.gitignore`, zero built-in reproducible corpora, zero CLI/HTML/CSV/MD reporting. |

---

## Round 1 Transformation
1. Created zero-dependency Python 3.9+ package `compressionlab/`:
   - `analysis.py`: Exact `H0`, Miller-Madow bias-corrected `H0`, first-order conditional Markov `H1(X_t | X_{t-1})`, joint entropy, mutual information `I`, bigram sufficiency bias warning, Wilson-Hilferty chi-square uniformity test (`N >= 1280`), run-length diagnostics, binary heuristic, theoretical `H0`/`H1` byte bounds, and pigeonhole-aware recommendations (`store` for empty, tiny, or incompressible streams).
   - `codecs/pure.py`: Self-describing, standalone pure-Python reference codecs with magic headers: PackBits-style `rle` (+0.78% worst-case), canonical `huffman` (single-symbol mode + iterative tree build), hash-chained 4 KB sliding-window `lz77`/`lzss`, and 8 KB blocked `bwt-mtf` (prefix-doubling suffix array + LF-mapping inverse + MTF + RLE + canonical Huffman).
   - `codecs/native.py`: `store` baseline, stdlib C codecs (`zlib` 1/6/9, deterministic `gzip` 1/6/9 `mtime=0`, `bz2` 1/5/9, `lzma` 0/6/9), and gracefully detected optional C codecs (`lz4`, `zstd`, `brotli`).
   - `corpora.py`: 6 reproducible seeded synthetic corpora (`constant`, `skewed_english`, `periodic_dna`, `structured_json`, `binary_telemetry`, `random_prng`).
   - `benchmark.py`: Sequential execution, warmup runs, multi-trial `time.perf_counter()` stats (mean/median/std/min/max), decimal MB/s (`10^6 B/s`), `tracemalloc` peak memory pass (separated from timing!), SHA-256 lossless round-trip verification, `expanded` detection, and `(ratio, throughput)` Pareto frontier marking.
   - `reports.py`: Strict RFC 8259 JSON, formula-injection-safe CSV, Markdown tables, and a zero-CDN self-contained interactive static HTML dashboard (inline SVG bpb-vs-bounds bar chart, Pareto log-scatter plot, 256-bin histogram, cross-corpus heatmap, sorting/filtering, theme toggle, XSS-escaped JSON script embedding, DOM-safe rendering with zero `innerHTML`).
   - `cli.py` + `__main__.py`: `codecs`, `corpora`, `analyze`, `benchmark` subcommands with `--max-bytes` safety cap.
2. Upgraded `backend/` as a thin, hardened FastAPI adapter with bounded chunked reads (HTTP 413), proper CORS config, `response_model`s, empty-text fix, corpus endpoints, SHA-256, and zero `numpy` requirement.
3. Cleaned and upgraded the React/Vite/TS workbench (`App.tsx`, `index.html`, `index.css`, `package.json`, `tsconfig.json`, `vite.config.ts`, `lib/compressionLab.ts`): removed all AI Studio CDNs, unused deps, and `GEMINI_API_KEY` injection leak; enabled 100% offline in-browser analysis and pure-TS reference codecs plus optional FastAPI native-C mode.
4. Added handcrafted custom SVG assets (`docs/assets/banner.svg`, `docs/assets/icon.svg`), `LICENSE` (MIT), `.gitignore`, `.github/workflows/ci.yml`, `pyproject.toml`, and comprehensive Python + Node TS unit tests.

---

## Critique 1 Findings (Adversarial Review)
1. **Empirical `tracemalloc` note inaccuracy**: Real measurements revealed `lzma-9` reported `673.09 MiB`, `lzma-6` `93.09 MiB`, `bz2-9` `7.18 MiB`, and `zlib-6` `277.81 KiB` — proving CPython's stdlib codecs route through `PyMem_RawMalloc` (tracked by `tracemalloc`), whereas third-party C extensions (`zstd`, `brotli`, `lz4`) mostly bypass it (`16-48 KiB`). Methodology wording originally lumped all C codecs together.
2. **Timer quantization on sub-microsecond codecs**: `store` reported `81,920 MB/s` from a single ~0.2 us bracket on Windows. Needed adaptive inner-loop batching for ultra-fast ops.
3. **Malformed Huffman & BWT bounds hardening**: Python and TS Huffman decoders should explicitly reject duplicate symbols and over-subscribed canonical code tables; BWT decoders should reject block headers declaring `raw_len > block_size` or exceeding remaining length; TS decoders should validate 4-byte magic headers.
4. **Scientific phrasing precision on `periodic_dna`**: With 1.5% SNP mutations across a 72-base motif, lag-1 `H1` drops from `2.00` to `1.66` bpb while long-range motif periodicity lets `brotli-11` reach `0.202` bpb. Clarified description so lag-1 vs higher-order context is crystal clear.
5. **HTML dashboard SVG polish**: On `constant` (`H0 = H1 = 0.0`), reference labels overlapped; on `random_prng` (`store` sole Pareto winner), scatter plot lacked an explicit Shannon-limit annotation; column label renamed `Traced Heap*` to reflect `PyMem_RawMalloc` accuracy.
6. **Test assertion bugs**: `a.chi_square_uniform or -1.0` treated valid `0.0` as falsy; `assertNotIn("http://", html)` flagged the local W3C SVG XML namespace `http://www.w3.org/2000/svg`.

---

## Round 2 Hardening Fixes
- Updated `compressionlab/benchmark.py` with adaptive inner-loop batching (`loops_per_trial` up to 500 targeting >=500 us/bracket when `warmup > 0`, honoring `warmup=0` strictly with `loops_per_trial=1`) and corrected the `tracemalloc` methodology note to distinguish `PyMem_RawMalloc` (stdlib C) vs raw `malloc` (external C).
- Hardened `compressionlab/codecs/pure.py` and `lib/compressionLab.ts` against duplicate/over-subscribed Huffman tables, oversized BWT block headers, and missing magic checks; added unit tests for all malformed inputs.
- Refined `compressionlab/corpora.py` `periodic_dna` explanation.
- Polished `compressionlab/reports.py` SVG label staggering (`|H0 - H1| < 0.45`), sole-`store` Pareto banner annotation, `loops_per_trial` CSV column, and `Traced Heap*` header.
- Fixed the two test assertions in `tests/test_analysis.py` and `tests/test_cli_reports.py` (strict regex allowlist accepting only `http://www.w3.org/2000/svg`), added Node TS magic-rejection test.
- Regenerated `docs/dashboard.html`, `docs/BENCHMARK_REPORT.md`, `docs/benchmark_results.json`, and `docs/benchmark_results.csv` with Round 2 code.

---

## Final Verification Snapshot
- `python -m unittest discover -s tests -v` -> **31/31 passed** (`1.932s`)
- `node --test tests/compressionLab.test.ts` -> **4/4 passed** (`193.5ms`)
- `npm run lint` (`tsc --noEmit`, strict mode) -> **exit 0, 0 errors**
- `npm run build` (`vite build`) -> **exit 0, built in 776ms** (`dist/index.html` 0.52 kB, `dist/assets/index-*.css` 5.03 kB, `dist/assets/index-*.js` 249.35 kB / 79.18 kB gzipped; zero CDN/API-key/MD5 markers in `dist/`)
- `docs/dashboard.html` inline JS -> `node --check` **exit 0**; 6 datasets x 26 codecs; only URI present is `http://www.w3.org/2000/svg`
- `docs/assets/banner.svg` & `docs/assets/icon.svg` -> valid XML via `xml.etree.ElementTree`
- `backend.server` routes verified directly (root, health, algorithms=26, corpora=6, empty text=0/`store`, bogus codec=HTTP 400, corpus benchmark=26 codecs)
