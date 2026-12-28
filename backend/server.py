"""Hardened FastAPI server for CompressionLab Pro.

Run from the repository root:
    python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import os
from typing import List, Optional

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.algorithms import ALGORITHMS
from backend.engine import CompressionEngine
from compressionlab import __version__
from compressionlab.corpora import CORPORA, DEFAULT_CORPUS_SIZE, generate_corpus, list_corpora


MAX_UPLOAD_BYTES = int(os.environ.get("CLP_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))  # 10 MiB
DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
ALLOWED_ORIGINS = [
    o.strip() for o in os.environ.get("CLP_CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()
]

app = FastAPI(title="CompressionLab Pro", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

engine = CompressionEngine(trials=3, warmup=1, measure_memory=True)


class AnalysisResponse(BaseModel):
    filename: str
    sha256: str
    size: int
    size_mb: float
    entropy: float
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


class CompressionResponse(BaseModel):
    algorithm_id: str
    algorithm_name: str
    family: str
    original_size: int
    compressed_size: int
    ratio: float
    space_savings_pct: float
    bits_per_byte: float
    overhead_vs_h0_bpb: float
    overhead_vs_h1_bpb: float
    expanded: bool
    compression_time: float
    decompression_time: float
    comp_time_std_s: float
    throughput_mbps: float
    decompress_throughput_mbps: float
    peak_python_heap_compress_bytes: int
    entropy: float
    entropy_h1: float
    sha256_original: str
    sha256_roundtrip: str
    verified_lossless: bool
    is_pareto_optimal: bool
    error: Optional[str] = None
    filename: str


class BenchmarkResponse(BaseModel):
    filename: str
    analysis: AnalysisResponse
    results: List[CompressionResponse]
    total_algorithms: int
    best_algorithm: Optional[str]
    best_ratio: float


async def _read_upload_bounded(upload: UploadFile) -> bytes:
    """Read uploaded bytes in chunks, aborting with HTTP 413 if limit exceeded."""
    chunks: List[bytes] = []
    total = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Upload exceeds maximum allowed size ({MAX_UPLOAD_BYTES} bytes).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


async def _extract_payload(file: Optional[UploadFile], text: Optional[str]) -> tuple[bytes, str]:
    if file is not None:
        data = await _read_upload_bounded(file)
        name = os.path.basename(file.filename or "upload.bin")
        return data, name
    if text is not None:
        data = text.encode("utf-8")
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Text payload exceeds maximum allowed size ({MAX_UPLOAD_BYTES} bytes).",
            )
        return data, "text_input"
    raise HTTPException(status_code=400, detail="No file or text provided.")


@app.get("/")
async def root():
    return {
        "name": "CompressionLab Pro",
        "version": __version__,
        "max_upload_bytes": MAX_UPLOAD_BYTES,
        "description": "Entropy-driven compression analysis and benchmarking suite (SHA-256 verified).",
    }


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/algorithms")
async def list_algorithms():
    return {
        "algorithms": [{"id": cid, **cfg} for cid, cfg in ALGORITHMS.items()],
    }


@app.get("/api/corpora")
async def api_list_corpora():
    return {
        "corpora": [
            {
                "id": s.corpus_id,
                "name": s.name,
                "category": s.category,
                "description": s.description,
                "expected_lesson": s.expected_lesson,
            }
            for s in list_corpora()
        ]
    }


@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze_file(file: Optional[UploadFile] = File(None), text: Optional[str] = Form(None)):
    data, filename = await _extract_payload(file, text)
    analysis = engine.analyze(data)
    analysis["filename"] = filename
    return analysis


@app.post("/api/compress", response_model=CompressionResponse)
async def compress_file(
    file: Optional[UploadFile] = File(None),
    text: Optional[str] = Form(None),
    algorithm: str = Form(...),
):
    data, filename = await _extract_payload(file, text)
    try:
        result = engine.compress(data, algorithm)
        result["filename"] = filename
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/api/benchmark", response_model=BenchmarkResponse)
async def benchmark_algorithms(
    file: Optional[UploadFile] = File(None),
    text: Optional[str] = Form(None),
    algorithms: Optional[str] = Form(None),
):
    data, filename = await _extract_payload(file, text)
    algo_list = [a.strip() for a in algorithms.split(",") if a.strip()] if algorithms else None
    try:
        results = engine.benchmark_all(data, algo_list)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    for res in results:
        res["filename"] = filename
    analysis = engine.analyze(data)
    analysis["filename"] = filename
    return {
        "filename": filename,
        "analysis": analysis,
        "results": results,
        "total_algorithms": len(results),
        "best_algorithm": results[0]["algorithm_name"] if results else None,
        "best_ratio": results[0]["ratio"] if results else 0.0,
    }


@app.post("/api/benchmark/corpus/{corpus_id}", response_model=BenchmarkResponse)
async def benchmark_synthetic_corpus(corpus_id: str, size: int = DEFAULT_CORPUS_SIZE, seed: int = 42):
    if corpus_id not in CORPORA:
        raise HTTPException(status_code=404, detail=f"Unknown corpus: {corpus_id}")
    if size < 0 or size > min(MAX_UPLOAD_BYTES, 2 * 1024 * 1024):
        raise HTTPException(status_code=400, detail="Corpus size must be between 0 and 2 MiB.")
    data = generate_corpus(corpus_id, size=size, seed=seed)
    results = engine.benchmark_all(data)
    for res in results:
        res["filename"] = f"corpus:{corpus_id}"
    analysis = engine.analyze(data)
    analysis["filename"] = f"corpus:{corpus_id}"
    return {
        "filename": f"corpus:{corpus_id}",
        "analysis": analysis,
        "results": results,
        "total_algorithms": len(results),
        "best_algorithm": results[0]["algorithm_name"] if results else None,
        "best_ratio": results[0]["ratio"] if results else 0.0,
    }


@app.post("/api/batch")
async def batch_compress(
    files: List[UploadFile] = File(...),
    algorithm: Optional[str] = Form(None),
):
    if len(files) > 20:
        raise HTTPException(status_code=400, detail="Maximum 20 files per batch request.")
    file_data = []
    total = 0
    for f in files:
        content = await _read_upload_bounded(f)
        total += len(content)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Combined batch upload exceeds limit.")
        file_data.append((os.path.basename(f.filename or "upload.bin"), content))
    try:
        results = engine.compress_batch(file_data, algorithm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return {"results": results, "total_files": len(results)}


if __name__ == "__main__":
    host = os.environ.get("CLP_HOST", "127.0.0.1")
    port = int(os.environ.get("CLP_PORT", "8000"))
    reload_flag = os.environ.get("CLP_RELOAD", "0") == "1"
    uvicorn.run("backend.server:app", host=host, port=port, reload=reload_flag)
