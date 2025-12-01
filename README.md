# CompressionLab Pro

Entropy-Driven Compression Algorithm Benchmarking Suite.

## Features
- **Real Algorithm Benchmarking**: Zstandard, Brotli, LZ4, LZMA, Gzip.
- **Entropy Analysis**: Shannon entropy calculation and compressibility estimation.
- **Scientific UI**: High-end professional interface with dark mode and data visualization.
- **Lossless Verification**: MD5 integrity checks for all operations.

## Installation

### Prerequisites
- Python 3.9+
- Node.js 18+

### 1. Backend Setup
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend Setup
```bash
# In the root directory
npm install
npm run dev
```

## Usage
1. Open http://localhost:3000
2. Upload a file to analyze its entropy.
3. Run benchmarks to compare compression algorithms.
