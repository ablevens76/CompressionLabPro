"""
CompressionLab Pro - API Server
================================
FastAPI server for compression algorithm benchmarking.
"""

from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import uvicorn

from backend.engine import CompressionEngine
from backend.algorithms import ALGORITHMS

app = FastAPI(title="CompressionLab Pro", version="2.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize engine
engine = CompressionEngine(threads=4)


# Response Models
class AnalysisResponse(BaseModel):
    entropy: float
    size: int
    size_mb: float
    recommendation: str
    compressibility: str


class CompressionResponse(BaseModel):
    algorithm_id: str
    algorithm_name: str
    original_size: int
    compressed_size: int
    ratio: float
    compression_time: float
    decompression_time: float
    throughput_mbps: float
    efficiency: float
    entropy: float
    verified_lossless: bool
    filename: str
    original_sample: List[int]


class BenchmarkResponse(BaseModel):
    results: List[CompressionResponse]
    total_algorithms: int
    best_algorithm: str
    best_ratio: float


@app.get("/")
async def root():
    return {
        "name": "CompressionLab Pro",
        "version": "2.0.0",
        "description": "Professional compression algorithm benchmarking suite"
    }


@app.get("/api/algorithms")
async def list_algorithms():
    """Get list of available compression algorithms"""
    return {
        "algorithms": [
            {
                "id": algo_id,
                **algo_config
            }
            for algo_id, algo_config in ALGORITHMS.items()
        ]
    }


@app.post("/api/analyze")
async def analyze_file(file: UploadFile = File(None), text: str = Form(None)):
    """
    Analyze file characteristics (entropy, size, compressibility estimate).
    """
    if file:
        data = await file.read()
        filename = file.filename
    elif text:
        data = text.encode('utf-8')
        filename = "text_input"
    else:
        raise HTTPException(status_code=400, detail="No file or text provided")
    
    analysis = engine.analyze(data)
    analysis['filename'] = filename
    
    return analysis


@app.post("/api/compress")
async def compress_file(
    file: UploadFile = File(None),
    text: str = Form(None),
    algorithm: str = Form(...)
):
    """
    Compress file with specified algorithm.
    """
    if file:
        data = await file.read()
        filename = file.filename
    elif text:
        data = text.encode('utf-8')
        filename = "text_input"
    else:
        raise HTTPException(status_code=400, detail="No file or text provided")
    
    try:
        result = engine.compress(data, algorithm)
        result['filename'] = filename
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/benchmark")
async def benchmark_algorithms(
    file: UploadFile = File(None),
    text: str = Form(None),
    algorithms: Optional[str] = Form(None)
):
    """
    Benchmark multiple compression algorithms on the same data.
    
    Args:
        file: File to compress
        text: Text to compress
        algorithms: Comma-separated list of algorithm IDs (optional, defaults to all)
    """
    if file:
        data = await file.read()
        filename = file.filename
    elif text:
        data = text.encode('utf-8')
        filename = "text_input"
    else:
        raise HTTPException(status_code=400, detail="No file or text provided")
    
    # Parse algorithm list
    if algorithms:
        algo_list = [a.strip() for a in algorithms.split(',')]
    else:
        algo_list = None
    
    results = engine.benchmark_all(data, algo_list)
    
    # Update filenames
    for result in results:
        result['filename'] = filename
    
    return {
        "results": results,
        "total_algorithms": len(results),
        "best_algorithm": results[0]['algorithm_name'] if results else None,
        "best_ratio": results[0]['ratio'] if results else 0
    }


@app.post("/api/batch")
async def batch_compress(
    files: List[UploadFile] = File(...),
    algorithm: Optional[str] = Form(None)
):
    """
    Compress multiple files.
    
    Args:
        files: List of files to compress
        algorithm: Algorithm to use (optional, auto-selects if not specified)
    """
    file_data = []
    for file in files:
        content = await file.read()
        file_data.append((file.filename, content))
    
    results = engine.compress_batch(file_data, algorithm)
    
    return {
        "results": results,
        "total_files": len(results)
    }


if __name__ == "__main__":
    uvicorn.run("backend.server:app", host="0.0.0.0", port=8000, reload=True)
