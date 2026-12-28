import React, { useRef, useState } from 'react';
import {
  CORPUS_PRESETS,
  analyzeBytes,
  generateCorpus,
  runBrowserBenchmark,
  type BrowserCodecResult,
  type EntropyProfile,
} from './lib/compressionLab';

type EngineMode = 'local' | 'api';

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(2)} KiB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MiB`;
}

function formatTime(sec: number): string {
  if (sec < 0.001) return `${(sec * 1_000_000).toFixed(0)} µs`;
  if (sec < 1) return `${(sec * 1000).toFixed(2)} ms`;
  return `${sec.toFixed(2)} s`;
}

function ByteHistogram({ distribution, total }: { distribution: number[]; total: number }) {
  const maxC = Math.max(1, ...distribution);
  const expected = total / 256;
  const w = 960;
  const h = 130;
  const padL = 38;
  const padR = 10;
  const padT = 10;
  const padB = 20;
  const pw = w - padL - padR;
  const ph = h - padT - padB;
  const bw = pw / 256;

  return (
    <svg className="mini-chart" viewBox={`0 0 ${w} ${h}`} role="img" aria-label="256-bin byte frequency histogram">
      {distribution.map((c, b) => {
        if (c <= 0) return null;
        const bh = (c / maxC) * ph;
        return (
          <rect
            key={b}
            x={padL + b * bw}
            y={padT + ph - bh}
            width={Math.max(1, bw - 0.2)}
            height={bh}
            fill="#22d3ee"
            opacity="0.86"
          />
        );
      })}
      {expected > 0 && expected <= maxC && (
        <line
          x1={padL}
          y1={padT + ph - (expected / maxC) * ph}
          x2={w - padR}
          y2={padT + ph - (expected / maxC) * ph}
          stroke="#fbbf24"
          strokeWidth="1.4"
          strokeDasharray="4,3"
        />
      )}
      {[0, 64, 128, 192, 255].map((b) => (
        <text key={b} x={padL + b * bw} y={h - 4} fill="#93a4cc" fontSize="10" textAnchor="middle">
          0x{b.toString(16).toUpperCase().padStart(2, '0')}
        </text>
      ))}
    </svg>
  );
}

function BpbChart({ results, h0, h1 }: { results: BrowserCodecResult[]; h0: number; h1: number }) {
  const sorted = [...results].sort((a, b) => a.bits_per_byte - b.bits_per_byte);
  const maxBpb = Math.max(8.5, h0 + 0.5, ...sorted.map((r) => Math.min(12, r.bits_per_byte + 0.5)));
  const w = 960;
  const rowH = 26;
  const padL = 170;
  const padR = 60;
  const padT = 26;
  const padB = 22;
  const pw = w - padL - padR;
  const h = padT + sorted.length * rowH + padB;
  const xOf = (v: number) => padL + (Math.min(maxBpb, Math.max(0, v)) / maxBpb) * pw;

  return (
    <svg className="mini-chart" viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Achieved bits per byte versus Shannon bounds">
      {sorted.map((r, i) => {
        const y = padT + i * rowH;
        const bw = Math.max(2, xOf(r.bits_per_byte) - padL);
        const fill = r.expanded ? '#fb7185' : r.family === 'pure_ts' ? '#a78bfa' : r.family === 'baseline' ? '#64748b' : '#22d3ee';
        return (
          <g key={r.algorithm_id}>
            <text x={padL - 8} y={y + 17} fill="#e8eefc" fontSize="11.5" textAnchor="end" fontFamily="ui-monospace, monospace">
              {r.algorithm_id}
            </text>
            <rect x={padL} y={y + 5} width={bw} height={rowH - 10} rx="4" fill={fill} opacity="0.9" />
            <text x={padL + bw + 6} y={y + 17} fill={r.expanded ? '#fb7185' : '#93a4cc'} fontSize="11" fontFamily="ui-monospace, monospace">
              {r.bits_per_byte.toFixed(2)} bpb
            </text>
          </g>
        );
      })}
      {[
        { v: h1, label: `H1 ${h1.toFixed(2)}`, color: '#34d399', y: 12 },
        { v: h0, label: `H0 ${h0.toFixed(2)}`, color: '#22d3ee', y: 22 },
        { v: 8, label: '8.0 raw', color: '#fb7185', y: 12 },
      ].map((ref) => (
        <g key={ref.label}>
          <line x1={xOf(ref.v)} y1={padT - 2} x2={xOf(ref.v)} y2={h - padB} stroke={ref.color} strokeWidth="1.6" strokeDasharray="4,3" />
          <text x={xOf(ref.v)} y={ref.y} fill={ref.color} fontSize="10" fontWeight="700" textAnchor="middle">
            {ref.label}
          </text>
        </g>
      ))}
    </svg>
  );
}

export function App() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [mode, setMode] = useState<EngineMode>('local');
  const [payloadName, setPayloadName] = useState<string | null>(null);
  const [payloadBytes, setPayloadBytes] = useState<Uint8Array | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [profile, setProfile] = useState<EntropyProfile | null>(null);
  const [results, setResults] = useState<BrowserCodecResult[]>([]);

  const loadBytes = (name: string, bytes: Uint8Array) => {
    setPayloadName(name);
    setPayloadBytes(bytes);
    setErrorMsg(null);
    setResults([]);
    setProfile(analyzeBytes(bytes));
  };

  const handleFile = async (file: File) => {
    if (file.size > 10 * 1024 * 1024) {
      setErrorMsg('Please choose a file <= 10 MiB for interactive benchmarking.');
      return;
    }
    const buf = new Uint8Array(await file.arrayBuffer());
    loadBytes(file.name, buf);
  };

  const handlePreset = (corpusId: string) => {
    const data = generateCorpus(corpusId, 8192, 42);
    loadBytes(`corpus:${corpusId}`, data);
  };

  const handleAnalyze = async () => {
    if (!payloadBytes) return;
    setErrorMsg(null);
    if (mode === 'local') {
      setProfile(analyzeBytes(payloadBytes));
      return;
    }
    setIsRunning(true);
    try {
      const fd = new FormData();
      const copy = new Uint8Array(payloadBytes);
      fd.append('file', new Blob([copy]), payloadName ?? 'input.bin');
      const res = await fetch('/api/analyze', { method: 'POST', body: fd });
      if (!res.ok) throw new Error(`API returned HTTP ${res.status}`);
      const data = await res.json();
      setProfile(data as EntropyProfile);
    } catch (err) {
      setErrorMsg(`FastAPI backend unavailable (${err instanceof Error ? err.message : 'network error'}). Switch to Local Offline mode.`);
    } finally {
      setIsRunning(false);
    }
  };

  const handleBenchmark = async () => {
    if (!payloadBytes) return;
    setErrorMsg(null);
    setIsRunning(true);
    try {
      if (mode === 'local') {
        const out = await runBrowserBenchmark(payloadBytes);
        setProfile(out.profile);
        setResults(out.results);
      } else {
        const fd = new FormData();
        const copy = new Uint8Array(payloadBytes);
        fd.append('file', new Blob([copy]), payloadName ?? 'input.bin');
        const res = await fetch('/api/benchmark', { method: 'POST', body: fd });
        if (!res.ok) throw new Error(`API returned HTTP ${res.status}`);
        const data = await res.json();
        setProfile(data.analysis as EntropyProfile);
        setResults(data.results as BrowserCodecResult[]);
      }
    } catch (err) {
      setErrorMsg(`Benchmark failed (${err instanceof Error ? err.message : 'error'}). Local Offline mode needs no backend.`);
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand-row">
          <svg width="42" height="42" viewBox="0 0 64 64" aria-hidden="true">
            <rect x="2" y="2" width="60" height="60" rx="14" fill="#0d1838" stroke="#22d3ee" strokeWidth="2.4" />
            <rect x="12" y="16" width="12" height="34" rx="3" fill="#22d3ee" />
            <rect x="28" y="24" width="10" height="26" rx="2.5" fill="#38bdf8" />
            <rect x="42" y="34" width="10" height="16" rx="2" fill="#34d399" />
            <path d="M27 14 L51 14 M45 9 L51 14 L45 19" fill="none" stroke="#fbbf24" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <div>
            <h1 className="brand-title">CompressionLab Pro</h1>
            <p className="brand-sub">Offline-first Shannon H<sub>0</sub> / Markov H<sub>1</sub> &amp; lossless codec workbench</p>
          </div>
        </div>
        <div className="mode-toggle" role="group" aria-label="Execution engine mode">
          <button type="button" className={`mode-btn ${mode === 'local' ? 'active' : ''}`} onClick={() => setMode('local')}>
            Local Offline (Zero Backend)
          </button>
          <button type="button" className={`mode-btn ${mode === 'api' ? 'active' : ''}`} onClick={() => setMode('api')}>
            FastAPI Native C Codecs
          </button>
        </div>
      </header>

      <main>
        <section className="panel">
          <div className="panel-header">
            <h2 className="panel-title">1. Choose a File or Built-In Synthetic Corpus</h2>
            <span className="muted" style={{ fontSize: '0.8rem' }}>
              {mode === 'local' ? 'Runs store, RLE, Huffman, LZ77, BWT+MTF locally in TS' : 'Uses /api/* (zlib, gzip, bz2, lzma, zstd, brotli, lz4)'}
            </span>
          </div>

          <input
            ref={inputRef}
            type="file"
            style={{ display: 'none' }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleFile(f);
            }}
          />
          <button
            type="button"
            className={`dropzone ${isDragging ? 'dragging' : ''}`}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragging(false);
              const f = e.dataTransfer.files?.[0];
              if (f) void handleFile(f);
            }}
          >
            <strong style={{ fontSize: '1.02rem', color: '#22d3ee' }}>
              {payloadName ?? 'Click or drag & drop any file (max 10 MiB)'}
            </strong>
            <span className="muted" style={{ fontSize: '0.84rem' }}>
              {payloadBytes ? `${formatBytes(payloadBytes.length)} loaded (${payloadBytes.length.toLocaleString()} bytes)` : 'Or pick one of the 6 reproducible entropy corpora below'}
            </span>
          </button>

          <div className="preset-row" aria-label="Built-in synthetic corpora">
            {CORPUS_PRESETS.map((c) => (
              <button key={c.id} type="button" className="chip" onClick={() => handlePreset(c.id)} title={c.lesson}>
                {c.name}
              </button>
            ))}
          </div>

          <div className="actions-row">
            <button type="button" className="btn" onClick={() => void handleAnalyze()} disabled={!payloadBytes || isRunning}>
              Analyze Entropy
            </button>
            <button type="button" className="btn btn-primary" onClick={() => void handleBenchmark()} disabled={!payloadBytes || isRunning}>
              {isRunning ? 'Running Benchmark...' : 'Run Benchmark (SHA-256 Verified)'}
            </button>
          </div>

          {errorMsg && <div className="error-box" role="alert">{errorMsg}</div>}
        </section>

        {profile && (
          <section className="panel">
            <div className="panel-header">
              <h2 className="panel-title">2. Information-Theoretic Profile</h2>
              <span className="badge badge-pass">{profile.recommendation.toUpperCase()}</span>
            </div>
            <div className="kpi-grid">
              <div className="kpi">
                <div className="kpi-label">Shannon H₀</div>
                <div className="kpi-val accent">{profile.entropy_h0.toFixed(4)}</div>
                <div className="kpi-sub">bits/byte · MM: {profile.entropy_h0_miller_madow.toFixed(4)}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Markov H₁</div>
                <div className={`kpi-val ${profile.h1_bias_warning ? 'warn' : 'good'}`}>{profile.entropy_h1.toFixed(4)}</div>
                <div className="kpi-sub">
                  {profile.h1_bias_warning ? 'Low bigram coverage warning' : `MI gain: ${profile.mutual_info_bpb.toFixed(3)} bpb`}
                </div>
              </div>
              <div className="kpi">
                <div className="kpi-label">H₀ Min Bound</div>
                <div className="kpi-val">{formatBytes(profile.h0_bound_bytes)}</div>
                <div className="kpi-sub">Redundancy: {profile.redundancy_h0_pct.toFixed(1)}%</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Uniformity χ²</div>
                <div className="kpi-val">{profile.chi_square_valid && profile.chi_square_uniform !== null ? profile.chi_square_uniform.toFixed(1) : 'N/A'}</div>
                <div className="kpi-sub">{profile.chi_square_valid ? `z = ${(profile.chi_square_z_score ?? 0).toFixed(2)} (df=255)` : 'Needs ≥ 1280 bytes'}</div>
              </div>
            </div>
            <div className="rationale-box">
              <strong>{profile.compressibility}:</strong> {profile.recommendation_reason}
            </div>
            <div style={{ marginTop: '1rem' }}>
              <ByteHistogram distribution={profile.byte_distribution} total={profile.size} />
            </div>
          </section>
        )}

        {results.length > 0 && profile && (
          <section className="panel">
            <div className="panel-header">
              <h2 className="panel-title">3. Benchmark Results &amp; Bits/Byte vs Shannon Bounds</h2>
              <span className="muted" style={{ fontSize: '0.8rem' }}>{results.length} codecs tested · sorted by compressed size</span>
            </div>

            <div style={{ marginBottom: '1rem' }}>
              <BpbChart results={results} h0={profile.entropy_h0} h1={profile.entropy_h1} />
            </div>

            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th className="left">Codec</th>
                    <th>Size (B)</th>
                    <th>Ratio</th>
                    <th>Savings</th>
                    <th>bpb</th>
                    <th>vs H₀</th>
                    <th>vs H₁</th>
                    <th>Time</th>
                    <th>Comp MB/s</th>
                    <th>Pareto</th>
                    <th>Verified</th>
                  </tr>
                </thead>
                <tbody>
                  {results.map((r) => (
                    <tr key={r.algorithm_id}>
                      <td className="left">
                        <strong>{r.algorithm_name}</strong>
                        <div className="muted" style={{ fontSize: '0.74rem' }}>{r.algorithm_id}</div>
                      </td>
                      <td>{r.compressed_size.toLocaleString()}</td>
                      <td className={r.expanded ? 'bad' : 'accent'}>
                        {r.original_size === 0 ? 'N/A' : `${r.ratio.toFixed(3)}x`}
                      </td>
                      <td className={r.space_savings_pct < 0 ? 'bad' : 'good'}>
                        {r.space_savings_pct >= 0 ? '+' : ''}{r.space_savings_pct.toFixed(1)}%
                      </td>
                      <td>{r.bits_per_byte.toFixed(3)}</td>
                      <td>{r.overhead_vs_h0_bpb >= 0 ? '+' : ''}{r.overhead_vs_h0_bpb.toFixed(3)}</td>
                      <td>{r.overhead_vs_h1_bpb >= 0 ? '+' : ''}{r.overhead_vs_h1_bpb.toFixed(3)}</td>
                      <td>{formatTime(r.compression_time)}</td>
                      <td>{r.throughput_mbps.toFixed(2)}</td>
                      <td>{r.is_pareto_optimal ? <span className="badge badge-pareto">★</span> : '—'}</td>
                      <td>
                        <span className={`badge ${r.verified_lossless ? 'badge-pass' : 'badge-fail'}`}>
                          {r.verified_lossless ? 'PASS' : 'FAIL'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>

      <footer>
        CompressionLab Pro · Zero external CDN dependencies · MIT License (Aaron Blevens / ablevens76)
      </footer>
    </div>
  );
}

export default App;
