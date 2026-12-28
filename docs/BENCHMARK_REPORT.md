# CompressionLab Pro — Benchmark Report

- **Generated (UTC)**: `2026-12-28T01:26:46+00:00`
- **Tool / Schema**: `v2.1.0` (schema `2.1`)
- **Runtime**: Python `3.9.6` on `Windows-10-10.0.19045-SP0`
- **Protocol**: `1` warmup + `5` timed trials per codec (sequential, `time.perf_counter()`, SHA-256 verified)

## Dataset: `constant`

- **Size**: `16,384` bytes (16.00 KiB)
- **Shannon $H_0$**: `0.0000` bpb (Miller-Madow: `0.0000` bpb, theoretical bound: `0` B)
- **Markov $H_1(X_t \mid X_{t-1})$**: `0.0000` bpb (mutual info $I$: `0.0000` bpb)
- **Compressibility**: Extreme (very low entropy / strong structure)
- **Recommended codec**: `lz4-fast` — Long identical-byte runs (avg 16384.00 B) with low H0: fast run/LZ coding yields extreme ratios at minimal CPU cost.
- **Best size**: `huffman` | **Fastest non-store**: `lz4-fast` | **Pareto frontier**: `huffman, brotli-6, zstd-3, lz4-fast, store`

| Codec | Family | Size (B) | Ratio | Savings | bpb | vs H0 | vs H1 | Comp MB/s | Decomp MB/s | Traced Heap* | Pareto | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| Huffman (Canonical) | `pure_python` | 10 | 1638.400x | +99.9% | 0.005 | +0.005 | +0.005 | 6.89 | 10402.54 | 2.50 KiB | ★ | PASS |
| Brotli (Quality 6) | `optional_c` | 13 | 1260.308x | +99.9% | 0.006 | +0.006 | +0.006 | 701.03 | 533.06 | 32.11 KiB | ★ | PASS |
| Brotli (Quality 11) | `optional_c` | 13 | 1260.308x | +99.9% | 0.006 | +0.006 | +0.006 | 8.99 | 483.30 | 32.11 KiB |  | PASS |
| Zstd (Level 19) | `optional_c` | 18 | 910.222x | +99.9% | 0.009 | +0.009 | +0.009 | 527.42 | 3991.92 | 16.15 KiB |  | PASS |
| Zstd (Level 3) | `optional_c` | 19 | 862.316x | +99.9% | 0.009 | +0.009 | +0.009 | 6561.43 | 4058.14 | 16.15 KiB | ★ | PASS |
| Zstd (Level 1) | `optional_c` | 19 | 862.316x | +99.9% | 0.009 | +0.009 | +0.009 | 6524.60 | 4050.99 | 16.15 KiB |  | PASS |
| Zstd (Level 10) | `optional_c` | 19 | 862.316x | +99.9% | 0.009 | +0.009 | +0.009 | 3180.82 | 3990.97 | 16.15 KiB |  | PASS |
| Brotli (Quality 1) | `optional_c` | 22 | 744.727x | +99.9% | 0.011 | +0.011 | +0.011 | 2457.60 | 534.26 | 32.15 KiB |  | PASS |
| zlib (Level 6) | `stdlib_c` | 40 | 409.600x | +99.8% | 0.020 | +0.020 | +0.020 | 212.78 | 400.70 | 277.81 KiB |  | PASS |
| zlib (Level 9) | `stdlib_c` | 40 | 409.600x | +99.8% | 0.020 | +0.020 | +0.020 | 147.71 | 398.02 | 277.81 KiB |  | PASS |
| bzip2 (Level 5) | `stdlib_c` | 46 | 356.174x | +99.7% | 0.022 | +0.022 | +0.022 | 152.92 | 327.03 | 4.13 MiB |  | PASS |
| bzip2 (Level 1) | `stdlib_c` | 46 | 356.174x | +99.7% | 0.022 | +0.022 | +0.022 | 147.94 | 295.47 | 1.07 MiB |  | PASS |
| bzip2 (Level 9) | `stdlib_c` | 46 | 356.174x | +99.7% | 0.022 | +0.022 | +0.022 | 146.02 | 316.64 | 7.18 MiB |  | PASS |
| Gzip (Level 6) | `stdlib_c` | 52 | 315.077x | +99.7% | 0.025 | +0.025 | +0.025 | 189.24 | 248.02 | 278.71 KiB |  | PASS |
| Gzip (Level 9) | `stdlib_c` | 52 | 315.077x | +99.7% | 0.025 | +0.025 | +0.025 | 185.00 | 245.49 | 278.71 KiB |  | PASS |
| zlib (Level 1) | `stdlib_c` | 96 | 170.667x | +99.4% | 0.047 | +0.047 | +0.047 | 1075.77 | 1259.82 | 277.81 KiB |  | PASS |
| LZ4 (Fast) | `optional_c` | 98 | 167.184x | +99.4% | 0.048 | +0.048 | +0.048 | 7830.59 | 8336.28 | 16.15 KiB | ★ | PASS |
| LZ4 (HC) | `optional_c` | 98 | 167.184x | +99.4% | 0.048 | +0.048 | +0.048 | 2722.47 | 8598.62 | 16.15 KiB |  | PASS |
| BWT + MTF + RLE + Huff | `pure_python` | 106 | 154.566x | +99.4% | 0.052 | +0.052 | +0.052 | 5.54 | 3.41 | 89.07 KiB |  | PASS |
| Gzip (Level 1) | `stdlib_c` | 108 | 151.704x | +99.3% | 0.053 | +0.053 | +0.053 | 492.01 | 406.35 | 278.71 KiB |  | PASS |
| LZMA (Preset 0) | `stdlib_c` | 120 | 136.533x | +99.3% | 0.059 | +0.059 | +0.059 | 51.27 | 200.29 | 2.71 MiB |  | PASS |
| LZMA (Preset 6) | `stdlib_c` | 120 | 136.533x | +99.3% | 0.059 | +0.059 | +0.059 | 4.46 | 204.39 | 93.09 MiB |  | PASS |
| LZMA (Preset 9) | `stdlib_c` | 120 | 136.533x | +99.3% | 0.059 | +0.059 | +0.059 | 1.32 | 180.71 | 673.09 MiB |  | PASS |
| RLE (PackBits) | `pure_python` | 262 | 62.534x | +98.4% | 0.128 | +0.128 | +0.128 | 18.74 | 253.31 | 982 B |  | PASS |
| LZ77 / LZSS (4 KB) | `pure_python` | 1,945 | 8.424x | +88.1% | 0.950 | +0.950 | +0.950 | 2.11 | 9.56 | 5.36 KiB |  | PASS |
| Store (Baseline) | `baseline` | 16,384 | 1.000x | +0.0% | 8.000 | +8.000 | +8.000 | 104623.24 | 110852.50 | 0 B | ★ | PASS |

## Dataset: `skewed_english`

- **Size**: `16,384` bytes (16.00 KiB)
- **Shannon $H_0$**: `4.5494` bpb (Miller-Madow: `4.5516` bpb, theoretical bound: `9,318` B)
- **Markov $H_1(X_t \mid X_{t-1})$**: `3.1560` bpb (mutual info $I$: `1.3931` bpb)
- **Compressibility**: Good (moderate-low entropy)
- **Recommended codec**: `zstd-3` — Low-to-moderate entropy (structured/text-like): balanced LZ + entropy coder offers strong ratio and throughput.
- **Best size**: `brotli-11` | **Fastest non-store**: `lz4-fast` | **Pareto frontier**: `brotli-11, brotli-6, zlib-9, zlib-6, zstd-10, zstd-1, lz4-fast, store`

| Codec | Family | Size (B) | Ratio | Savings | bpb | vs H0 | vs H1 | Comp MB/s | Decomp MB/s | Traced Heap* | Pareto | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| Brotli (Quality 11) | `optional_c` | 764 | 21.445x | +95.3% | 0.373 | -4.176 | -2.783 | 0.58 | 1000.86 | 32.84 KiB | ★ | PASS |
| Brotli (Quality 6) | `optional_c` | 879 | 18.639x | +94.6% | 0.429 | -4.120 | -2.727 | 27.30 | 1539.44 | 32.95 KiB | ★ | PASS |
| zlib (Level 9) | `stdlib_c` | 935 | 17.523x | +94.3% | 0.457 | -4.093 | -2.699 | 136.49 | 756.42 | 277.81 KiB | ★ | PASS |
| zlib (Level 6) | `stdlib_c` | 937 | 17.486x | +94.3% | 0.458 | -4.092 | -2.699 | 150.60 | 735.10 | 277.81 KiB | ★ | PASS |
| Zstd (Level 19) | `optional_c` | 937 | 17.486x | +94.3% | 0.458 | -4.092 | -2.699 | 1.05 | 2348.56 | 16.15 KiB |  | PASS |
| Zstd (Level 10) | `optional_c` | 941 | 17.411x | +94.3% | 0.459 | -4.090 | -2.697 | 175.37 | 2665.73 | 16.15 KiB | ★ | PASS |
| Gzip (Level 9) | `stdlib_c` | 947 | 17.301x | +94.2% | 0.462 | -4.087 | -2.694 | 109.87 | 238.35 | 278.71 KiB |  | PASS |
| Gzip (Level 6) | `stdlib_c` | 949 | 17.264x | +94.2% | 0.463 | -4.086 | -2.693 | 112.51 | 211.68 | 278.71 KiB |  | PASS |
| Zstd (Level 1) | `optional_c` | 985 | 16.634x | +94.0% | 0.481 | -4.068 | -2.675 | 1349.59 | 2617.25 | 16.15 KiB | ★ | PASS |
| Zstd (Level 3) | `optional_c` | 996 | 16.450x | +93.9% | 0.486 | -4.063 | -2.670 | 1118.36 | 2553.02 | 16.15 KiB |  | PASS |
| Brotli (Quality 1) | `optional_c` | 1,019 | 16.079x | +93.8% | 0.498 | -4.052 | -2.658 | 1002.69 | 1593.00 | 33.12 KiB |  | PASS |
| zlib (Level 1) | `stdlib_c` | 1,023 | 16.016x | +93.8% | 0.500 | -4.050 | -2.657 | 435.89 | 805.11 | 277.81 KiB |  | PASS |
| Gzip (Level 1) | `stdlib_c` | 1,035 | 15.830x | +93.7% | 0.505 | -4.044 | -2.651 | 315.32 | 345.22 | 278.71 KiB |  | PASS |
| LZMA (Preset 0) | `stdlib_c` | 1,044 | 15.693x | +93.6% | 0.510 | -4.040 | -2.646 | 37.19 | 218.45 | 2.71 MiB |  | PASS |
| LZMA (Preset 6) | `stdlib_c` | 1,048 | 15.634x | +93.6% | 0.512 | -4.038 | -2.644 | 2.85 | 126.88 | 93.09 MiB |  | PASS |
| LZMA (Preset 9) | `stdlib_c` | 1,048 | 15.634x | +93.6% | 0.512 | -4.038 | -2.644 | 0.96 | 146.85 | 673.09 MiB |  | PASS |
| bzip2 (Level 1) | `stdlib_c` | 1,295 | 12.652x | +92.1% | 0.632 | -3.917 | -2.524 | 10.13 | 58.14 | 1.07 MiB |  | PASS |
| bzip2 (Level 9) | `stdlib_c` | 1,295 | 12.652x | +92.1% | 0.632 | -3.917 | -2.524 | 9.25 | 60.59 | 7.18 MiB |  | PASS |
| bzip2 (Level 5) | `stdlib_c` | 1,295 | 12.652x | +92.1% | 0.632 | -3.917 | -2.524 | 8.60 | 54.31 | 4.13 MiB |  | PASS |
| LZ4 (HC) | `optional_c` | 1,328 | 12.337x | +91.9% | 0.648 | -3.901 | -2.508 | 378.65 | 6200.56 | 17.36 KiB |  | PASS |
| LZ4 (Fast) | `optional_c` | 1,456 | 11.253x | +91.1% | 0.711 | -3.838 | -2.445 | 3658.00 | 6103.84 | 17.48 KiB | ★ | PASS |
| LZ77 / LZSS (4 KB) | `pure_python` | 2,766 | 5.923x | +83.1% | 1.351 | -3.199 | -1.805 | 1.68 | 7.94 | 444.73 KiB |  | PASS |
| BWT + MTF + RLE + Huff | `pure_python` | 2,901 | 5.648x | +82.3% | 1.417 | -3.133 | -1.740 | 0.38 | 1.35 | 1.19 MiB |  | PASS |
| Huffman (Canonical) | `pure_python` | 9,478 | 1.729x | +42.2% | 4.628 | +0.079 | +1.472 | 2.59 | 0.79 | 25.85 KiB |  | PASS |
| Store (Baseline) | `baseline` | 16,384 | 1.000x | +0.0% | 8.000 | +3.451 | +4.844 | 111153.32 | 112373.11 | 0 B | ★ | PASS |
| RLE (PackBits) | `pure_python` | 16,520 | 0.992x | -0.8% (exp) | 8.066 | +3.517 | +4.910 | 3.43 | 316.60 | 33.60 KiB |  | PASS |

## Dataset: `periodic_dna`

- **Size**: `16,384` bytes (16.00 KiB)
- **Shannon $H_0$**: `2.0000` bpb (Miller-Madow: `2.0001` bpb, theoretical bound: `4,096` B)
- **Markov $H_1(X_t \mid X_{t-1})$**: `1.6621` bpb (mutual info $I$: `0.3379` bpb)
- **Compressibility**: Excellent (low entropy or high predictability)
- **Recommended codec**: `lz4-fast` — Very low entropy (<2.0 bpb): fast codecs capture almost all redundancy rapidly.
- **Best size**: `brotli-11` | **Fastest non-store**: `lz4-fast` | **Pareto frontier**: `brotli-11, zstd-19, brotli-6, lzma-0, zstd-1, lz4-fast, store`

| Codec | Family | Size (B) | Ratio | Savings | bpb | vs H0 | vs H1 | Comp MB/s | Decomp MB/s | Traced Heap* | Pareto | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| Brotli (Quality 11) | `optional_c` | 413 | 39.671x | +97.5% | 0.202 | -1.798 | -1.460 | 0.40 | 928.27 | 32.50 KiB | ★ | PASS |
| Zstd (Level 19) | `optional_c` | 481 | 34.062x | +97.1% | 0.235 | -1.765 | -1.427 | 0.93 | 2645.99 | 16.15 KiB | ★ | PASS |
| Brotli (Quality 6) | `optional_c` | 483 | 33.921x | +97.1% | 0.236 | -1.764 | -1.426 | 50.72 | 1836.39 | 32.57 KiB | ★ | PASS |
| Zstd (Level 10) | `optional_c` | 551 | 29.735x | +96.6% | 0.269 | -1.731 | -1.393 | 9.07 | 2900.48 | 16.15 KiB |  | PASS |
| LZMA (Preset 0) | `stdlib_c` | 552 | 29.681x | +96.6% | 0.270 | -1.730 | -1.393 | 55.63 | 358.74 | 2.71 MiB | ★ | PASS |
| LZMA (Preset 6) | `stdlib_c` | 552 | 29.681x | +96.6% | 0.270 | -1.730 | -1.393 | 2.91 | 236.76 | 93.09 MiB |  | PASS |
| LZMA (Preset 9) | `stdlib_c` | 552 | 29.681x | +96.6% | 0.270 | -1.730 | -1.393 | 0.88 | 216.86 | 673.09 MiB |  | PASS |
| zlib (Level 9) | `stdlib_c` | 578 | 28.346x | +96.5% | 0.282 | -1.718 | -1.380 | 25.77 | 1120.72 | 277.81 KiB |  | PASS |
| Zstd (Level 1) | `optional_c` | 580 | 28.248x | +96.5% | 0.283 | -1.717 | -1.379 | 1271.90 | 2133.95 | 16.15 KiB | ★ | PASS |
| Gzip (Level 9) | `stdlib_c` | 590 | 27.769x | +96.4% | 0.288 | -1.712 | -1.374 | 24.48 | 262.50 | 278.71 KiB |  | PASS |
| bzip2 (Level 1) | `stdlib_c` | 615 | 26.641x | +96.2% | 0.300 | -1.700 | -1.362 | 7.31 | 82.21 | 1.07 MiB |  | PASS |
| bzip2 (Level 9) | `stdlib_c` | 615 | 26.641x | +96.2% | 0.300 | -1.700 | -1.362 | 7.21 | 86.30 | 7.18 MiB |  | PASS |
| bzip2 (Level 5) | `stdlib_c` | 615 | 26.641x | +96.2% | 0.300 | -1.700 | -1.362 | 5.83 | 65.02 | 4.13 MiB |  | PASS |
| Zstd (Level 3) | `optional_c` | 627 | 26.131x | +96.2% | 0.306 | -1.694 | -1.356 | 1025.91 | 1833.11 | 16.15 KiB |  | PASS |
| zlib (Level 6) | `stdlib_c` | 691 | 23.711x | +95.8% | 0.337 | -1.663 | -1.325 | 110.58 | 1114.24 | 277.81 KiB |  | PASS |
| Gzip (Level 6) | `stdlib_c` | 703 | 23.306x | +95.7% | 0.343 | -1.657 | -1.319 | 95.23 | 371.80 | 278.71 KiB |  | PASS |
| LZ4 (HC) | `optional_c` | 1,155 | 14.185x | +93.0% | 0.564 | -1.436 | -1.098 | 277.73 | 5080.75 | 17.19 KiB |  | PASS |
| BWT + MTF + RLE + Huff | `pure_python` | 1,249 | 13.118x | +92.4% | 0.610 | -1.390 | -1.052 | 0.36 | 2.20 | 1.19 MiB |  | PASS |
| Brotli (Quality 1) | `optional_c` | 1,413 | 11.595x | +91.4% | 0.690 | -1.310 | -0.972 | 797.66 | 967.18 | 33.51 KiB |  | PASS |
| zlib (Level 1) | `stdlib_c` | 1,496 | 10.952x | +90.9% | 0.730 | -1.270 | -0.932 | 476.17 | 904.81 | 277.81 KiB |  | PASS |
| Gzip (Level 1) | `stdlib_c` | 1,508 | 10.865x | +90.8% | 0.736 | -1.264 | -0.926 | 293.09 | 338.34 | 278.71 KiB |  | PASS |
| LZ77 / LZSS (4 KB) | `pure_python` | 2,318 | 7.068x | +85.9% | 1.132 | -0.868 | -0.530 | 1.24 | 8.19 | 42.00 KiB |  | PASS |
| LZ4 (Fast) | `optional_c` | 2,802 | 5.847x | +82.9% | 1.368 | -0.632 | -0.294 | 1964.12 | 3355.09 | 18.79 KiB | ★ | PASS |
| Huffman (Canonical) | `pure_python` | 4,114 | 3.982x | +74.9% | 2.009 | +0.009 | +0.347 | 3.31 | 1.73 | 10.91 KiB |  | PASS |
| Store (Baseline) | `baseline` | 16,384 | 1.000x | +0.0% | 8.000 | +6.000 | +6.338 | 113149.17 | 113149.17 | 0 B | ★ | PASS |
| RLE (PackBits) | `pure_python` | 16,505 | 0.993x | -0.7% (exp) | 8.059 | +6.059 | +6.397 | 3.68 | 227.40 | 33.07 KiB |  | PASS |

## Dataset: `structured_json`

- **Size**: `16,384` bytes (16.00 KiB)
- **Shannon $H_0$**: `4.7110` bpb (Miller-Madow: `4.7127` bpb, theoretical bound: `9,649` B)
- **Markov $H_1(X_t \mid X_{t-1})$**: `1.9139` bpb (mutual info $I$: `2.7971` bpb)
- **Compressibility**: Excellent (low entropy or high predictability)
- **Recommended codec**: `zstd-10` — Strong Markov correlation (I=2.80 bpb, H1=1.91 bpb << H0=4.71 bpb): context/dictionary coders far outperform memoryless symbol coders.
- **Best size**: `bz2-1` | **Fastest non-store**: `lz4-fast` | **Pareto frontier**: `bz2-1, zstd-10, zlib-9, zlib-6, zstd-1, lz4-fast, store`

| Codec | Family | Size (B) | Ratio | Savings | bpb | vs H0 | vs H1 | Comp MB/s | Decomp MB/s | Traced Heap* | Pareto | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| bzip2 (Level 1) | `stdlib_c` | 1,417 | 11.562x | +91.4% | 0.692 | -4.019 | -1.222 | 13.12 | 88.92 | 1.07 MiB | ★ | PASS |
| bzip2 (Level 5) | `stdlib_c` | 1,417 | 11.562x | +91.4% | 0.692 | -4.019 | -1.222 | 12.92 | 79.42 | 4.13 MiB |  | PASS |
| bzip2 (Level 9) | `stdlib_c` | 1,417 | 11.562x | +91.4% | 0.692 | -4.019 | -1.222 | 12.87 | 80.83 | 7.18 MiB |  | PASS |
| Brotli (Quality 11) | `optional_c` | 1,532 | 10.695x | +90.6% | 0.748 | -3.963 | -1.166 | 0.81 | 669.76 | 33.59 KiB |  | PASS |
| Zstd (Level 19) | `optional_c` | 1,602 | 10.227x | +90.2% | 0.782 | -3.929 | -1.132 | 2.02 | 1414.00 | 16.15 KiB |  | PASS |
| LZMA (Preset 6) | `stdlib_c` | 1,668 | 9.823x | +89.8% | 0.814 | -3.897 | -1.099 | 2.56 | 120.68 | 93.09 MiB |  | PASS |
| LZMA (Preset 9) | `stdlib_c` | 1,668 | 9.823x | +89.8% | 0.814 | -3.897 | -1.099 | 0.89 | 121.27 | 673.09 MiB |  | PASS |
| Zstd (Level 10) | `optional_c` | 1,700 | 9.638x | +89.6% | 0.830 | -3.881 | -1.084 | 49.49 | 1528.62 | 16.15 KiB | ★ | PASS |
| Brotli (Quality 6) | `optional_c` | 1,778 | 9.215x | +89.1% | 0.868 | -3.843 | -1.046 | 24.40 | 1046.90 | 33.83 KiB |  | PASS |
| zlib (Level 9) | `stdlib_c` | 1,801 | 9.097x | +89.0% | 0.879 | -3.832 | -1.034 | 57.28 | 898.30 | 277.81 KiB | ★ | PASS |
| Gzip (Level 9) | `stdlib_c` | 1,813 | 9.037x | +88.9% | 0.885 | -3.826 | -1.029 | 53.87 | 349.34 | 278.71 KiB |  | PASS |
| zlib (Level 6) | `stdlib_c` | 1,921 | 8.529x | +88.3% | 0.938 | -3.773 | -0.976 | 108.61 | 868.77 | 277.81 KiB | ★ | PASS |
| Gzip (Level 6) | `stdlib_c` | 1,933 | 8.476x | +88.2% | 0.944 | -3.767 | -0.970 | 97.56 | 344.31 | 278.71 KiB |  | PASS |
| LZMA (Preset 0) | `stdlib_c` | 2,028 | 8.079x | +87.6% | 0.990 | -3.721 | -0.924 | 35.02 | 142.63 | 2.71 MiB |  | PASS |
| Zstd (Level 1) | `optional_c` | 2,115 | 7.747x | +87.1% | 1.033 | -3.678 | -0.881 | 638.75 | 1258.99 | 16.15 KiB | ★ | PASS |
| Zstd (Level 3) | `optional_c` | 2,195 | 7.464x | +86.6% | 1.072 | -3.639 | -0.842 | 534.52 | 1246.75 | 16.15 KiB |  | PASS |
| BWT + MTF + RLE + Huff | `pure_python` | 2,215 | 7.397x | +86.5% | 1.082 | -3.629 | -0.832 | 0.52 | 1.69 | 1.16 MiB |  | PASS |
| zlib (Level 1) | `stdlib_c` | 2,570 | 6.375x | +84.3% | 1.255 | -3.456 | -0.659 | 289.90 | 762.64 | 277.81 KiB |  | PASS |
| Gzip (Level 1) | `stdlib_c` | 2,582 | 6.345x | +84.2% | 1.261 | -3.450 | -0.653 | 204.93 | 308.11 | 278.71 KiB |  | PASS |
| Brotli (Quality 1) | `optional_c` | 2,674 | 6.127x | +83.7% | 1.306 | -3.405 | -0.608 | 519.76 | 718.25 | 34.74 KiB |  | PASS |
| LZ4 (HC) | `optional_c` | 2,913 | 5.624x | +82.2% | 1.422 | -3.289 | -0.492 | 224.11 | 4645.35 | 18.90 KiB |  | PASS |
| LZ77 / LZSS (4 KB) | `pure_python` | 3,048 | 5.375x | +81.4% | 1.488 | -3.223 | -0.426 | 0.93 | 7.54 | 262.57 KiB |  | PASS |
| LZ4 (Fast) | `optional_c` | 3,936 | 4.163x | +76.0% | 1.922 | -2.789 | +0.008 | 1644.38 | 2841.16 | 19.90 KiB | ★ | PASS |
| Huffman (Canonical) | `pure_python` | 9,811 | 1.670x | +40.1% | 4.791 | +0.079 | +2.877 | 2.60 | 0.77 | 24.32 KiB |  | PASS |
| Store (Baseline) | `baseline` | 16,384 | 1.000x | +0.0% | 8.000 | +3.289 | +6.086 | 109372.50 | 109372.50 | 0 B | ★ | PASS |
| RLE (PackBits) | `pure_python` | 16,518 | 0.992x | -0.8% (exp) | 8.065 | +3.354 | +6.152 | 3.85 | 307.72 | 33.46 KiB |  | PASS |

## Dataset: `binary_telemetry`

- **Size**: `16,384` bytes (16.00 KiB)
- **Shannon $H_0$**: `6.0977` bpb (Miller-Madow: `6.1090` bpb, theoretical bound: `12,489` B)
- **Markov $H_1(X_t \mid X_{t-1})$**: `4.6056` bpb (mutual info $I$: `1.4923` bpb, ⚠️ finite-sample bias warning)
- **Compressibility**: Moderate (mixed entropy)
- **Recommended codec**: `zstd-10` — Elevated entropy (5.5-7.85 bpb): higher-order match/context modeling extracts remaining subtle structure.
- **Best size**: `lzma-6` | **Fastest non-store**: `lz4-fast` | **Pareto frontier**: `lzma-6, zstd-19, lzma-0, brotli-6, zstd-10, zstd-3, zstd-1, lz4-fast, store`

| Codec | Family | Size (B) | Ratio | Savings | bpb | vs H0 | vs H1 | Comp MB/s | Decomp MB/s | Traced Heap* | Pareto | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| LZMA (Preset 6) | `stdlib_c` | 9,036 | 1.813x | +44.8% | 4.412 | -1.686 | -0.193 | 3.10 | 27.07 | 93.09 MiB | ★ | PASS |
| LZMA (Preset 9) | `stdlib_c` | 9,036 | 1.813x | +44.8% | 4.412 | -1.686 | -0.193 | 0.90 | 26.55 | 673.09 MiB |  | PASS |
| Zstd (Level 19) | `optional_c` | 9,444 | 1.735x | +42.4% | 4.611 | -1.486 | +0.006 | 9.61 | 485.93 | 16.15 KiB | ★ | PASS |
| LZMA (Preset 0) | `stdlib_c` | 10,080 | 1.625x | +38.5% | 4.922 | -1.176 | +0.316 | 12.67 | 29.15 | 2.72 MiB | ★ | PASS |
| Brotli (Quality 11) | `optional_c` | 10,517 | 1.558x | +35.8% | 5.135 | -0.962 | +0.530 | 0.50 | 105.13 | 42.37 KiB |  | PASS |
| Brotli (Quality 6) | `optional_c` | 11,517 | 1.423x | +29.7% | 5.624 | -0.474 | +1.018 | 13.43 | 160.71 | 43.34 KiB | ★ | PASS |
| bzip2 (Level 1) | `stdlib_c` | 11,973 | 1.368x | +26.9% | 5.846 | -0.252 | +1.241 | 8.32 | 27.37 | 1.08 MiB |  | PASS |
| bzip2 (Level 9) | `stdlib_c` | 11,973 | 1.368x | +26.9% | 5.846 | -0.252 | +1.241 | 8.27 | 26.53 | 7.18 MiB |  | PASS |
| bzip2 (Level 5) | `stdlib_c` | 11,973 | 1.368x | +26.9% | 5.846 | -0.252 | +1.241 | 8.11 | 25.89 | 4.13 MiB |  | PASS |
| Zstd (Level 10) | `optional_c` | 12,155 | 1.348x | +25.8% | 5.935 | -0.163 | +1.329 | 46.56 | 553.51 | 16.15 KiB | ★ | PASS |
| Zstd (Level 3) | `optional_c` | 12,280 | 1.334x | +25.0% | 5.996 | -0.102 | +1.390 | 108.48 | 559.03 | 16.15 KiB | ★ | PASS |
| zlib (Level 9) | `stdlib_c` | 12,323 | 1.330x | +24.8% | 6.017 | -0.081 | +1.411 | 23.71 | 201.23 | 277.81 KiB |  | PASS |
| zlib (Level 6) | `stdlib_c` | 12,323 | 1.330x | +24.8% | 6.017 | -0.081 | +1.411 | 23.55 | 203.57 | 277.81 KiB |  | PASS |
| Gzip (Level 9) | `stdlib_c` | 12,335 | 1.328x | +24.7% | 6.023 | -0.075 | +1.417 | 29.06 | 162.86 | 278.71 KiB |  | PASS |
| Gzip (Level 6) | `stdlib_c` | 12,335 | 1.328x | +24.7% | 6.023 | -0.075 | +1.417 | 28.85 | 157.80 | 278.71 KiB |  | PASS |
| zlib (Level 1) | `stdlib_c` | 12,376 | 1.324x | +24.5% | 6.043 | -0.055 | +1.437 | 51.07 | 235.33 | 277.81 KiB |  | PASS |
| Gzip (Level 1) | `stdlib_c` | 12,388 | 1.323x | +24.4% | 6.049 | -0.049 | +1.443 | 47.36 | 148.54 | 278.71 KiB |  | PASS |
| Zstd (Level 1) | `optional_c` | 12,483 | 1.313x | +23.8% | 6.095 | -0.003 | +1.490 | 221.53 | 722.29 | 16.15 KiB | ★ | PASS |
| Brotli (Quality 1) | `optional_c` | 12,693 | 1.291x | +22.5% | 6.198 | +0.100 | +1.592 | 184.45 | 175.28 | 44.52 KiB |  | PASS |
| Huffman (Canonical) | `pure_python` | 13,083 | 1.252x | +20.1% | 6.388 | +0.290 | +1.783 | 2.20 | 0.54 | 50.84 KiB |  | PASS |
| BWT + MTF + RLE + Huff | `pure_python` | 13,636 | 1.202x | +16.8% | 6.658 | +0.560 | +2.053 | 0.36 | 0.42 | 1.19 MiB |  | PASS |
| LZ77 / LZSS (4 KB) | `pure_python` | 14,392 | 1.138x | +12.2% | 7.027 | +0.930 | +2.422 | 0.84 | 3.38 | 2.55 MiB |  | PASS |
| LZ4 (HC) | `optional_c` | 14,928 | 1.098x | +8.9% | 7.289 | +1.191 | +2.683 | 112.78 | 2911.95 | 30.64 KiB |  | PASS |
| LZ4 (Fast) | `optional_c` | 15,338 | 1.068x | +6.4% | 7.489 | +1.392 | +2.884 | 591.81 | 3281.85 | 31.04 KiB | ★ | PASS |
| Store (Baseline) | `baseline` | 16,384 | 1.000x | +0.0% | 8.000 | +1.902 | +3.394 | 113462.60 | 113149.17 | 0 B | ★ | PASS |
| RLE (PackBits) | `pure_python` | 16,520 | 0.992x | -0.8% (exp) | 8.066 | +1.969 | +3.461 | 3.82 | 303.69 | 32.76 KiB |  | PASS |

## Dataset: `random_prng`

- **Size**: `16,384` bytes (16.00 KiB)
- **Shannon $H_0$**: `7.9874` bpb (Miller-Madow: `7.9987` bpb, theoretical bound: `16,359` B)
- **Markov $H_1(X_t \mid X_{t-1})$**: `5.7679` bpb (mutual info $I$: `2.2195` bpb, ⚠️ finite-sample bias warning)
- **Compressibility**: Incompressible (near Shannon limit)
- **Recommended codec**: `store` — Near-uniform high entropy (>=7.85 bpb): by the pigeonhole principle and Shannon's limit, lossless codecs cannot reliably shrink this data and will likely expand it.
- **Best size**: `store` | **Fastest non-store**: `lz4-fast` | **Pareto frontier**: `store`

| Codec | Family | Size (B) | Ratio | Savings | bpb | vs H0 | vs H1 | Comp MB/s | Decomp MB/s | Traced Heap* | Pareto | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| Store (Baseline) | `baseline` | 16,384 | 1.000x | +0.0% | 8.000 | +0.013 | +2.232 | 108359.79 | 108359.79 | 0 B | ★ | PASS |
| Brotli (Quality 1) | `optional_c` | 16,388 | 1.000x | -0.0% (exp) | 8.002 | +0.015 | +2.234 | 312.22 | 7592.87 | 48.13 KiB |  | PASS |
| Brotli (Quality 6) | `optional_c` | 16,388 | 1.000x | -0.0% (exp) | 8.002 | +0.015 | +2.234 | 23.19 | 7243.29 | 48.10 KiB |  | PASS |
| Brotli (Quality 11) | `optional_c` | 16,388 | 1.000x | -0.0% (exp) | 8.002 | +0.015 | +2.234 | 0.58 | 4654.55 | 48.10 KiB |  | PASS |
| Zstd (Level 1) | `optional_c` | 16,394 | 0.999x | -0.1% (exp) | 8.005 | +0.017 | +2.237 | 1966.24 | 20726.75 | 16.15 KiB |  | PASS |
| Zstd (Level 3) | `optional_c` | 16,394 | 0.999x | -0.1% (exp) | 8.005 | +0.017 | +2.237 | 1519.19 | 20879.72 | 16.15 KiB |  | PASS |
| Zstd (Level 10) | `optional_c` | 16,394 | 0.999x | -0.1% (exp) | 8.005 | +0.017 | +2.237 | 363.90 | 21523.40 | 16.15 KiB |  | PASS |
| Zstd (Level 19) | `optional_c` | 16,394 | 0.999x | -0.1% (exp) | 8.005 | +0.017 | +2.237 | 17.93 | 19655.12 | 16.15 KiB |  | PASS |
| zlib (Level 1) | `stdlib_c` | 16,395 | 0.999x | -0.1% (exp) | 8.005 | +0.018 | +2.237 | 85.03 | 2717.63 | 293.81 KiB |  | PASS |
| zlib (Level 9) | `stdlib_c` | 16,395 | 0.999x | -0.1% (exp) | 8.005 | +0.018 | +2.237 | 83.83 | 2803.21 | 293.81 KiB |  | PASS |
| zlib (Level 6) | `stdlib_c` | 16,395 | 0.999x | -0.1% (exp) | 8.005 | +0.018 | +2.237 | 83.03 | 2774.26 | 293.81 KiB |  | PASS |
| LZ4 (Fast) | `optional_c` | 16,407 | 0.999x | -0.1% (exp) | 8.011 | +0.024 | +2.243 | 4707.60 | 9856.25 | 32.08 KiB |  | PASS |
| LZ4 (HC) | `optional_c` | 16,407 | 0.999x | -0.1% (exp) | 8.011 | +0.024 | +2.243 | 132.32 | 9873.09 | 32.08 KiB |  | PASS |
| Gzip (Level 1) | `stdlib_c` | 16,407 | 0.999x | -0.1% (exp) | 8.011 | +0.024 | +2.243 | 78.06 | 480.67 | 294.71 KiB |  | PASS |
| Gzip (Level 9) | `stdlib_c` | 16,407 | 0.999x | -0.1% (exp) | 8.011 | +0.024 | +2.243 | 77.24 | 486.17 | 294.71 KiB |  | PASS |
| Gzip (Level 6) | `stdlib_c` | 16,407 | 0.999x | -0.1% (exp) | 8.011 | +0.024 | +2.243 | 76.78 | 485.13 | 294.71 KiB |  | PASS |
| LZMA (Preset 0) | `stdlib_c` | 16,444 | 0.996x | -0.4% (exp) | 8.029 | +0.042 | +2.261 | 11.90 | 720.18 | 2.73 MiB |  | PASS |
| LZMA (Preset 6) | `stdlib_c` | 16,444 | 0.996x | -0.4% (exp) | 8.029 | +0.042 | +2.261 | 2.77 | 412.00 | 93.11 MiB |  | PASS |
| LZMA (Preset 9) | `stdlib_c` | 16,444 | 0.996x | -0.4% (exp) | 8.029 | +0.042 | +2.261 | 1.10 | 356.64 | 673.11 MiB |  | PASS |
| RLE (PackBits) | `pure_python` | 16,520 | 0.992x | -0.8% (exp) | 8.066 | +0.079 | +2.298 | 3.90 | 316.22 | 33.60 KiB |  | PASS |
| bzip2 (Level 1) | `stdlib_c` | 16,851 | 0.972x | -2.9% (exp) | 8.228 | +0.241 | +2.460 | 7.32 | 25.99 | 1.08 MiB |  | PASS |
| bzip2 (Level 9) | `stdlib_c` | 16,851 | 0.972x | -2.9% (exp) | 8.228 | +0.241 | +2.460 | 7.13 | 24.95 | 7.19 MiB |  | PASS |
| bzip2 (Level 5) | `stdlib_c` | 16,851 | 0.972x | -2.9% (exp) | 8.228 | +0.241 | +2.460 | 7.13 | 24.98 | 4.14 MiB |  | PASS |
| Huffman (Canonical) | `pure_python` | 16,906 | 0.969x | -3.2% (exp) | 8.255 | +0.267 | +2.487 | 2.07 | 0.58 | 51.94 KiB |  | PASS |
| BWT + MTF + RLE + Huff | `pure_python` | 17,562 | 0.933x | -7.2% (exp) | 8.575 | +0.588 | +2.807 | 0.37 | 0.44 | 1.20 MiB |  | PASS |
| LZ77 / LZSS (4 KB) | `pure_python` | 18,438 | 0.889x | -12.5% (exp) | 9.003 | +1.015 | +3.235 | 1.26 | 3.42 | 2.97 MiB |  | PASS |

## Methodology Notes

- Throughput is reported in decimal MB/s (10^6 bytes/second) using median time.perf_counter() duration; sub-millisecond codecs use adaptive inner-loop batching (up to 500 loops/trial) to minimize timer quantization jitter.
- Benchmarks execute sequentially per codec after warmup runs to avoid thread/GIL contention.
- Peak memory uses tracemalloc: captures pure-Python heap AND CPython stdlib codecs routed through PyMem_RawMalloc (zlib, bz2, lzma — explaining lzma-9's ~673 MiB dictionary reservation), whereas external C extensions using raw malloc (zstandard, brotli, lz4) report only Python wrapper allocations.
- H0 efficiency (%) = (H0 / achieved_bpb) * 100 and may exceed 100% when context/dictionary coders exploit inter-byte correlations invisible to zero-order H0.
- Empirical Markov entropy H1(X_t | X_{t-1}) suffers downward finite-sample bias when bigram count << K^2; see h1_bias_warning.
- Every codec output is round-trip verified bit-for-bit against SHA-256 of the original input.
