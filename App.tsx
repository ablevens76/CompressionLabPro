import React, { useState } from 'react';
import './index.css';
import { Upload, Activity, CheckCircle, AlertCircle, BarChart2 } from 'lucide-react';

interface BenchmarkResult {
  algorithm_id: string;
  algorithm_name: string;
  original_size: number;
  compressed_size: number;
  ratio: number;
  compression_time: number;
  decompression_time: number;
  throughput_mbps: number;
  efficiency: number;
  entropy: number;
  verified_lossless: boolean;
  filename: string;
}

function App() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [results, setResults] = useState<BenchmarkResult[]>([]);
  const [analysis, setAnalysis] = useState<any>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
      setResults([]);
      setAnalysis(null);
    }
  };

  const handleAnalyze = async () => {
    if (!selectedFile) return;

    setIsRunning(true);
    try {
      const formData = new FormData();
      formData.append('file', selectedFile);

      const response = await fetch('/api/analyze', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) throw new Error('Analysis failed');

      const data = await response.json();
      setAnalysis(data);
    } catch (e) {
      console.error(e);
      alert('Analysis failed');
    }
    setIsRunning(false);
  };

  const handleBenchmark = async () => {
    if (!selectedFile) return;

    setIsRunning(true);
    setResults([]);

    try {
      const formData = new FormData();
      formData.append('file', selectedFile);

      const response = await fetch('/api/benchmark', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) throw new Error('Benchmark failed');

      const data = await response.json();
      setResults(data.results);
    } catch (e) {
      console.error(e);
      alert('Benchmark failed');
    }
    setIsRunning(false);
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(2)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  const formatTime = (seconds: number) => {
    if (seconds < 0.001) return `${(seconds * 1000000).toFixed(0)} μs`;
    if (seconds < 1) return `${(seconds * 1000).toFixed(2)} ms`;
    return `${seconds.toFixed(2)} s`;
  };

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header">
        <h1 className="app-title">CompressionLab Pro</h1>
        <p className="app-subtitle">Entropy-Driven Algorithm Benchmarking Suite v2.0</p>
      </header>

      {/* Main Content */}
      <main className="app-main">
        {/* File Upload Panel */}
        <div className="panel">
          <div className="panel-header">
            <h2 className="panel-title">File Input</h2>
          </div>

          <div className="file-upload" onClick={() => document.getElementById('file-input')?.click()}>
            <input
              id="file-input"
              type="file"
              onChange={handleFileChange}
              style={{ display: 'none' }}
            />
            <Upload size={48} style={{ color: 'var(--accent-primary)', marginBottom: '1rem' }} />
            {selectedFile ? (
              <>
                <p style={{ color: 'var(--accent-primary)', fontSize: '1.1rem', fontWeight: 600 }}>
                  {selectedFile.name}
                </p>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginTop: '0.5rem' }}>
                  {formatSize(selectedFile.size)}
                </p>
              </>
            ) : (
              <>
                <p style={{ color: 'var(--text-primary)', fontSize: '1.1rem' }}>
                  Click to upload file
                </p>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginTop: '0.5rem' }}>
                  Any file type accepted
                </p>
              </>
            )}
          </div>

          <div className="flex gap-md" style={{ marginTop: '1rem' }}>
            <button
              className="btn btn-secondary"
              onClick={handleAnalyze}
              disabled={!selectedFile || isRunning}
              style={{ flex: 1 }}
            >
              <Activity size={18} style={{ marginRight: '0.5rem', display: 'inline' }} />
              Analyze Entropy
            </button>
            <button
              className="btn btn-primary"
              onClick={handleBenchmark}
              disabled={!selectedFile || isRunning}
              style={{ flex: 1 }}
            >
              <BarChart2 size={18} style={{ marginRight: '0.5rem', display: 'inline' }} />
              {isRunning ? 'Running...' : 'Run Benchmark'}
            </button>
          </div>
        </div>

        {/* Analysis Results */}
        {analysis && (
          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Entropy Analysis</h2>
            </div>

            <div className="flex gap-md">
              <div className="metric" style={{ flex: 1 }}>
                <div className="metric-value">{analysis.entropy.toFixed(4)}</div>
                <div className="metric-label">Shannon Entropy (bits/byte)</div>
              </div>
              <div className="metric" style={{ flex: 1 }}>
                <div className="metric-value">{formatSize(analysis.size)}</div>
                <div className="metric-label">File Size</div>
              </div>
              <div className="metric" style={{ flex: 1 }}>
                <div className="metric-value" style={{ fontSize: '1.2rem', color: 'var(--accent-success)' }}>
                  {analysis.recommendation.toUpperCase()}
                </div>
                <div className="metric-label">Recommended Algorithm</div>
              </div>
            </div>

            <div style={{ marginTop: '1rem', padding: '1rem', background: 'var(--bg-tertiary)', borderRadius: 'var(--radius-sm)' }}>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
                <strong>Compressibility:</strong> {analysis.compressibility}
              </p>
            </div>
          </div>
        )}

        {/* Benchmark Results */}
        {results.length > 0 && (
          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Benchmark Results</h2>
              <span className="badge badge-success">{results.length} Algorithms Tested</span>
            </div>

            <div style={{ maxHeight: '500px', overflowY: 'auto', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)' }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th style={{ position: 'sticky', top: 0, background: 'var(--bg-tertiary)', zIndex: 1 }}>Algorithm</th>
                    <th style={{ textAlign: 'right', position: 'sticky', top: 0, background: 'var(--bg-tertiary)', zIndex: 1 }}>Ratio</th>
                    <th style={{ textAlign: 'right', position: 'sticky', top: 0, background: 'var(--bg-tertiary)', zIndex: 1 }}>Compressed Size</th>
                    <th style={{ textAlign: 'right', position: 'sticky', top: 0, background: 'var(--bg-tertiary)', zIndex: 1 }}>Time</th>
                    <th style={{ textAlign: 'right', position: 'sticky', top: 0, background: 'var(--bg-tertiary)', zIndex: 1 }}>Throughput</th>
                    <th style={{ textAlign: 'center', position: 'sticky', top: 0, background: 'var(--bg-tertiary)', zIndex: 1 }}>Verified</th>
                  </tr>
                </thead>
                <tbody>
                  {results.map((result, idx) => (
                    <tr key={idx}>
                      <td>
                        <strong style={{ color: idx === 0 ? 'var(--accent-success)' : 'var(--text-primary)' }}>
                          {result.algorithm_name}
                        </strong>
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 600, color: 'var(--accent-primary)' }}>
                        {result.ratio.toFixed(4)}x
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        {formatSize(result.compressed_size)}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        {formatTime(result.compression_time)}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        {result.throughput_mbps.toFixed(2)} MB/s
                      </td>
                      <td style={{ textAlign: 'center' }}>
                        {result.verified_lossless ? (
                          <CheckCircle size={18} style={{ color: 'var(--accent-success)' }} />
                        ) : (
                          <AlertCircle size={18} style={{ color: 'var(--accent-error)' }} />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {results.length > 0 && (
              <div style={{ marginTop: '1.5rem', borderTop: '1px solid var(--border-color)', paddingTop: '1rem' }}>
                <h3 style={{ fontSize: '0.9rem', color: 'var(--accent-primary)', marginBottom: '0.5rem' }}>
                  WINNER: {results[0].algorithm_name}
                </h3>
                <div className="flex gap-md">
                  <p className="text-small text-muted">
                    <strong>Best Ratio:</strong> {results[0].ratio.toFixed(4)}x
                  </p>
                  <p className="text-small text-muted">
                    <strong>Size Reduction:</strong> {formatSize(results[0].original_size - results[0].compressed_size)}
                  </p>
                  <p className="text-small text-muted">
                    <strong>Entropy:</strong> {results[0].entropy.toFixed(4)} bits/byte
                  </p>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Instructions */}
        {!selectedFile && (
          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Getting Started</h2>
            </div>
            <div style={{ color: 'var(--text-secondary)' }}>
              <ol style={{ paddingLeft: '1.5rem', lineHeight: '1.8' }}>
                <li>Upload any file (text, binary, image, compressed, etc.)</li>
                <li>Click "Analyze Entropy" to see file characteristics</li>
                <li>Click "Run Benchmark" to test all compression algorithms</li>
                <li>Review the results sorted by compression ratio</li>
                <li>All algorithms are verified lossless (MD5 integrity check)</li>
              </ol>
              <div style={{ marginTop: '1.5rem', padding: '1rem', background: 'var(--bg-tertiary)', borderRadius: 'var(--radius-sm)' }}>
                <p style={{ fontSize: '0.85rem' }}>
                  <strong style={{ color: 'var(--accent-primary)' }}>Available Algorithms:</strong><br />
                  Zstandard (Levels 1, 3, 10, 19, 22), Brotli (Levels 1, 6, 11), LZ4, LZMA (Levels 0, 6, 9), Gzip (Levels 1, 6, 9)
                </p>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
