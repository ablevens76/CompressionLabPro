"""
Compression Engine
==================
Core engine for benchmarking compression algorithms.
"""

import os
from typing import Dict, Any, List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from backend.algorithms import compress_with_algorithm, ALGORITHMS, CompressionResult
from backend.analysis import calculate_shannon_entropy, recommend_algorithm


class CompressionEngine:
    def __init__(self, threads: int = 4):
        self.threads = threads
    
    def analyze(self, data: bytes) -> Dict[str, Any]:
        """
        Analyze data characteristics.
        
        Returns entropy, size, and algorithm recommendation.
        """
        entropy = calculate_shannon_entropy(data)
        size = len(data)
        recommendation = recommend_algorithm(entropy, size)
        
        return {
            'entropy': entropy,
            'size': size,
            'size_mb': size / (1024 * 1024),
            'recommendation': recommendation,
            'compressibility': self._estimate_compressibility(entropy)
        }
    
    def _estimate_compressibility(self, entropy: float) -> str:
        """Estimate compressibility based on entropy"""
        if entropy < 2.0:
            return 'Excellent (Very low entropy)'
        elif entropy < 5.0:
            return 'Good (Low entropy)'
        elif entropy < 7.0:
            return 'Moderate (Medium entropy)'
        elif entropy < 7.5:
            return 'Fair (High entropy)'
        else:
            return 'Poor (Very high entropy)'
    
    def compress(self, data: bytes, algorithm_id: str) -> Dict[str, Any]:
        """
        Compress data with specified algorithm.
        
        Args:
            data: Data to compress
            algorithm_id: Algorithm ID from ALGORITHMS dict
        
        Returns:
            Dictionary with compression results and metrics
        """
        if algorithm_id not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm: {algorithm_id}")
        
        algo_config = ALGORITHMS[algorithm_id]
        
        # Compress
        result = compress_with_algorithm(
            data,
            algo_config['algorithm'],
            algo_config['level']
        )
        
        # Calculate entropy
        entropy = calculate_shannon_entropy(data)
        
        # Sample data for visualization (first 100 bytes)
        sample_size = min(100, len(data))
        original_sample = list(data[:sample_size])
        
        return {
            'algorithm_id': algorithm_id,
            'algorithm_name': algo_config['name'],
            'original_size': result.original_size,
            'compressed_size': result.compressed_size,
            'ratio': result.ratio,
            'compression_time': result.compression_time,
            'decompression_time': result.decompression_time,
            'throughput_mbps': result.throughput,
            'efficiency': result.efficiency,
            'entropy': entropy,
            'verified_lossless': result.verified,
            'original_sample': original_sample,
            'filename': 'data'
        }
    
    def benchmark_all(self, data: bytes, selected_algorithms: List[str] = None) -> List[Dict[str, Any]]:
        """
        Benchmark multiple algorithms on the same data.
        
        Args:
            data: Data to compress
            selected_algorithms: List of algorithm IDs to test (None = all)
        
        Returns:
            List of results sorted by compression ratio (descending)
        """
        if selected_algorithms is None:
            selected_algorithms = list(ALGORITHMS.keys())
        
        results = []
        
        # Run benchmarks in parallel
        with ThreadPoolExecutor(max_workers=self.threads) as executor:
            futures = {
                executor.submit(self.compress, data, algo_id): algo_id
                for algo_id in selected_algorithms
            }
            
            for future in as_completed(futures):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    algo_id = futures[future]
                    print(f"Error benchmarking {algo_id}: {e}")
        
        # Sort by compression ratio (descending)
        results.sort(key=lambda x: x['ratio'], reverse=True)
        
        return results
    
    def compress_batch(self, files: List[Tuple[str, bytes]], 
                       algorithm_id: str = None) -> List[Dict[str, Any]]:
        """
        Compress multiple files.
        
        Args:
            files: List of (filename, data) tuples
            algorithm_id: Algorithm to use (None = auto-select based on entropy)
        
        Returns:
            List of compression results
        """
        results = []
        
        for filename, data in files:
            if algorithm_id is None:
                # Auto-select based on entropy
                analysis = self.analyze(data)
                selected_algo = analysis['recommendation']
            else:
                selected_algo = algorithm_id
            
            result = self.compress(data, selected_algo)
            result['filename'] = filename
            results.append(result)
        
        return results
