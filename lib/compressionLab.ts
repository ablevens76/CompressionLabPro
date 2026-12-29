/**
 * Zero-dependency TypeScript entropy analysis, synthetic corpora, and
 * educational lossless reference codecs for offline browser execution.
 */

export interface EntropyProfile {
  size: number;
  entropy_h0: number;
  entropy_h0_miller_madow: number;
  entropy_h1: number;
  mutual_info_bpb: number;
  redundancy_h0_pct: number;
  effective_alphabet_size: number;
  h0_bound_bytes: number;
  h1_bound_bytes: number;
  unique_bytes: number;
  avg_run_length: number;
  chi_square_uniform: number | null;
  chi_square_z_score: number | null;
  chi_square_valid: boolean;
  h1_bias_warning: boolean;
  is_likely_binary: boolean;
  recommendation: string;
  recommendation_reason: string;
  compressibility: string;
  byte_distribution: number[];
}

export interface BrowserCodecResult {
  algorithm_id: string;
  algorithm_name: string;
  family: string;
  original_size: number;
  compressed_size: number;
  ratio: number;
  space_savings_pct: number;
  bits_per_byte: number;
  overhead_vs_h0_bpb: number;
  overhead_vs_h1_bpb: number;
  expanded: boolean;
  compression_time: number;
  decompression_time: number;
  throughput_mbps: number;
  decompress_throughput_mbps: number;
  verified_lossless: boolean;
  is_pareto_optimal: boolean;
  sha256_original?: string;
  sha256_roundtrip?: string;
}

const LN_2 = Math.log(2);

function entropyFromCounts(counts: Iterable<number>, total: number): number {
  if (total <= 0) return 0;
  let h = 0;
  for (const c of counts) {
    if (c > 0) {
      const p = c / total;
      h -= p * Math.log2(p);
    }
  }
  return Math.max(0, Math.min(8, h));
}

function wilsonHilfertyZ(chi2: number, df: number): number {
  if (df <= 0 || chi2 <= 0) return 0;
  const term = 2 / (9 * df);
  return (Math.cbrt(chi2 / df) - (1 - term)) / Math.sqrt(term);
}

export function analyzeBytes(data: Uint8Array): EntropyProfile {
  const n = data.length;
  const counts = new Array<number>(256).fill(0);
  for (let i = 0; i < n; i++) counts[data[i]]++;

  const h0 = entropyFromCounts(counts, n);
  let unique = 0;
  let nonPrintable = 0;
  for (let b = 0; b < 256; b++) {
    if (counts[b] > 0) unique++;
    const printable = b === 9 || b === 10 || b === 13 || (b >= 32 && b < 127);
    if (!printable) nonPrintable += counts[b];
  }

  const h0MM = n > 0 ? Math.min(8, h0 + (unique - 1) / (2 * n * LN_2)) : 0;

  let h1 = h0;
  let mutualInfo = 0;
  if (n >= 2) {
    const prevCounts = new Uint32Array(256);
    const nextCounts = new Uint32Array(256);
    const pairCounts = new Map<number, number>();
    let prev = data[0];
    for (let i = 1; i < n; i++) {
      const curr = data[i];
      prevCounts[prev]++;
      nextCounts[curr]++;
      const key = (prev << 8) | curr;
      pairCounts.set(key, (pairCounts.get(key) ?? 0) + 1);
      prev = curr;
    }
    const m = n - 1;
    const hPrev = entropyFromCounts(prevCounts, m);
    const hNext = entropyFromCounts(nextCounts, m);
    const hJoint = entropyFromCounts(pairCounts.values(), m);
    h1 = Math.max(0, Math.min(hNext, hJoint - hPrev));
    mutualInfo = Math.max(0, hNext - h1);
  }

  let runs = n > 0 ? 1 : 0;
  for (let i = 1; i < n; i++) {
    if (data[i] !== data[i - 1]) runs++;
  }
  const avgRun = runs > 0 ? n / runs : 0;

  const bigramSpace = Math.max(1, unique * unique);
  const h1BiasWarning = n < 2 || (n - 1) / bigramSpace < 5;

  const chiValid = n >= 1280;
  let chi2: number | null = null;
  let chiZ: number | null = null;
  if (chiValid) {
    const expected = n / 256;
    let sum = 0;
    for (let b = 0; b < 256; b++) {
      const diff = counts[b] - expected;
      sum += (diff * diff) / expected;
    }
    chi2 = sum;
    chiZ = wilsonHilfertyZ(sum, 255);
  }

  let recommendation = 'store';
  let reason = 'Empty payload (0 bytes): framing overhead exceeds payload.';
  let compressibility = 'Empty (no data)';

  if (n > 0) {
    const incompressible = h0 >= 7.85 && (h1BiasWarning || h1 >= 7.6);
    if (n < 64) {
      recommendation = avgRun >= 8 ? 'rle' : 'store';
      reason = 'Tiny payload (<64 B): framing overhead typically exceeds savings.';
    } else if (incompressible) {
      recommendation = 'store';
      reason = 'Near-uniform high entropy (>=7.85 bpb): pigeonhole principle prevents reliable lossless shrinkage.';
    } else if (avgRun >= 4 && h0 < 2.5) {
      recommendation = 'rle';
      reason = `Long byte runs (avg ${avgRun.toFixed(2)} B): RLE/LZ coding achieves extreme ratios immediately.`;
    } else if (!h1BiasWarning && mutualInfo >= 1.0 && h1 < 2.0) {
      recommendation = 'bwt-mtf';
      reason = `Strong Markov gain (I=${mutualInfo.toFixed(2)} bpb, H1=${h1.toFixed(2)} << H0=${h0.toFixed(2)}): context/dictionary coders beat Huffman.`;
    } else if (h0 < 5.5) {
      recommendation = 'lz77';
      reason = 'Low-to-moderate entropy: dictionary/LZ coding balances ratio and speed.';
    } else {
      recommendation = 'bwt-mtf';
      reason = 'Elevated entropy: higher-order context transform extracts remaining subtle structure.';
    }

    const eff = h1BiasWarning ? h0 : Math.min(h0, h1 + 0.5);
    if (incompressible) compressibility = 'Incompressible (near Shannon limit)';
    else if (eff < 1.5) compressibility = 'Extreme (very low entropy / strong structure)';
    else if (eff < 3.5) compressibility = 'Excellent (low entropy or high predictability)';
    else if (eff < 5.5) compressibility = 'Good (moderate-low entropy)';
    else if (eff < 7.0) compressibility = 'Moderate (mixed entropy)';
    else compressibility = 'Low (high entropy, limited redundancy)';
  }

  return {
    size: n,
    entropy_h0: h0,
    entropy_h0_miller_madow: h0MM,
    entropy_h1: h1,
    mutual_info_bpb: mutualInfo,
    redundancy_h0_pct: n > 0 ? ((8 - h0) / 8) * 100 : 0,
    effective_alphabet_size: n > 0 ? Math.pow(2, h0) : 0,
    h0_bound_bytes: n > 0 ? Math.ceil((n * h0) / 8) : 0,
    h1_bound_bytes: n > 0 ? Math.ceil((n * h1) / 8) : 0,
    unique_bytes: unique,
    avg_run_length: avgRun,
    chi_square_uniform: chi2,
    chi_square_z_score: chiZ,
    chi_square_valid: chiValid,
    h1_bias_warning: h1BiasWarning,
    is_likely_binary: n > 0 && (counts[0] > 0 || nonPrintable / n > 0.3),
    recommendation,
    recommendation_reason: reason,
    compressibility,
    byte_distribution: counts,
  };
}

// ---------------------------------------------------------------------------
// Seeded PRNG & synthetic corpora (offline presets)
// ---------------------------------------------------------------------------
function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface CorpusPreset {
  id: string;
  name: string;
  lesson: string;
}

export const CORPUS_PRESETS: CorpusPreset[] = [
  { id: 'constant', name: 'Constant Run', lesson: 'H0 = 0.0 bpb: RLE collapses payload to header overhead.' },
  { id: 'skewed_english', name: 'Technical Prose', lesson: 'Huffman nears H0; LZ77 & BWT beat H0 via phrase context.' },
  { id: 'periodic_dna', name: 'Periodic DNA', lesson: 'H0 ~ 2.0 bpb yet H1 << H0: Markov correlation wins.' },
  { id: 'structured_json', name: 'JSON Telemetry', lesson: 'Repeated schema keys heavily favor dictionary coding.' },
  { id: 'binary_telemetry', name: 'Binary Sensor', lesson: 'Contains 0x00/0xFF bytes; validates binary lossless safety.' },
  { id: 'random_prng', name: 'PRNG Random', lesson: 'Near 8.0 bpb: pigeonhole limit makes every codec expand.' },
];

export function generateCorpus(corpusId: string, size = 8192, seed = 42): Uint8Array {
  const out = new Uint8Array(Math.max(0, size));
  if (size === 0) return out;
  const rng = mulberry32(seed);
  const enc = new TextEncoder();

  if (corpusId === 'constant') {
    out.fill(0x41);
    return out;
  }
  if (corpusId === 'random_prng') {
    for (let i = 0; i < size; i++) out[i] = Math.floor(rng() * 256);
    return out;
  }
  if (corpusId === 'periodic_dna') {
    const motif = 'ACGTTGCATGCAACGTTGCATGCAACGTTGCATGCAACGTTGCATGCAGGATCCGAATTCGGATCCGAATTC';
    const bases = ['A', 'C', 'G', 'T'];
    for (let i = 0; i < size; i++) {
      const ch = rng() < 0.015 ? bases[Math.floor(rng() * 4)] : motif[i % motif.length];
      out[i] = ch.charCodeAt(0);
    }
    return out;
  }
  if (corpusId === 'binary_telemetry') {
    let seq = 0;
    let pos = 0;
    while (pos < size) {
      const wave = Math.max(-32768, Math.min(32767, Math.round(12000 * Math.sin(seq * 0.08) + (rng() * 30 - 15))));
      const flags = seq % 16 === 0 ? 0xff : seq % 4 === 0 ? 0x00 : 0x01;
      const pkt = [0xaa, flags, (seq >> 8) & 0xff, seq & 0xff, (wave >> 8) & 0xff, wave & 0xff, 0, (0xaa + flags + seq) & 0xff];
      for (const b of pkt) {
        if (pos >= size) break;
        out[pos++] = b;
      }
      seq++;
    }
    return out;
  }
  const parts: string[] = [];
  let len = 0;
  if (corpusId === 'structured_json') {
    const nodes = ['iad-01', 'ord-02', 'sfo-03', 'fra-04'];
    const statuses = ['ok', 'ok', 'ok', 'cached', 'retry'];
    let seq = 1;
    while (len < size) {
      const line = `{"id":${seq++},"node":"${nodes[Math.floor(rng() * nodes.length)]}","status":"${statuses[Math.floor(rng() * statuses.length)]}","h0":${(3.8 + rng() * 1.4).toFixed(3)},"verified":true}\n`;
      parts.push(line);
      len += line.length;
    }
  } else {
    const sents = [
      'Entropy measures average information content per symbol from a discrete source. ',
      'Lossless compression cannot shrink every input due to the pigeonhole principle. ',
      'Huffman coding assigns shorter codes to frequent bytes preserving prefix freedom. ',
      'Sliding-window LZ77 replaces repeated phrases with distance and length tokens. ',
      'Burrows-Wheeler transform clusters contexts so move-to-front produces zero runs. ',
    ];
    while (len < size) {
      const s = sents[Math.floor(rng() * sents.length)];
      parts.push(s);
      len += s.length;
    }
  }
  out.set(enc.encode(parts.join('')).subarray(0, size));
  return out;
}

// ---------------------------------------------------------------------------
// Pure-TS Educational Lossless Codecs (matching Python framing concepts)
// ---------------------------------------------------------------------------
function writeU32BE(buf: number[], val: number): void {
  buf.push((val >>> 24) & 0xff, (val >>> 16) & 0xff, (val >>> 8) & 0xff, val & 0xff);
}
function readU32BE(arr: Uint8Array, offset: number): number {
  return ((arr[offset] << 24) | (arr[offset + 1] << 16) | (arr[offset + 2] << 8) | arr[offset + 3]) >>> 0;
}

export function rleEncodeRaw(data: Uint8Array): Uint8Array {
  const n = data.length;
  const out: number[] = [];
  let i = 0;
  let litStart = 0;
  const flush = (end: number) => {
    let pos = litStart;
    while (pos < end) {
      const chunk = Math.min(128, end - pos);
      out.push(chunk - 1);
      for (let k = 0; k < chunk; k++) out.push(data[pos + k]);
      pos += chunk;
    }
    litStart = end;
  };
  while (i < n) {
    const b = data[i];
    let runEnd = i + 1;
    const maxRun = Math.min(n, i + 130);
    while (runEnd < maxRun && data[runEnd] === b) runEnd++;
    const runLen = runEnd - i;
    if (runLen >= 3) {
      if (i > litStart) flush(i);
      out.push(0x80 + (runLen - 3), b);
      i = runEnd;
      litStart = i;
    } else {
      i++;
      if (i - litStart === 128) flush(i);
    }
  }
  if (n > litStart) flush(n);
  return Uint8Array.from(out);
}

export function rleDecodeRaw(payload: Uint8Array, expectedLen: number): Uint8Array {
  const out = new Uint8Array(expectedLen);
  let op = 0;
  let i = 0;
  while (i < payload.length) {
    const ctrl = payload[i++];
    if (ctrl < 0x80) {
      const count = ctrl + 1;
      if (i + count > payload.length || op + count > expectedLen) throw new Error('Corrupt RLE literal run');
      out.set(payload.subarray(i, i + count), op);
      i += count;
      op += count;
    } else {
      const count = ctrl - 0x80 + 3;
      if (i >= payload.length || op + count > expectedLen) throw new Error('Corrupt RLE repeat run');
      const val = payload[i++];
      out.fill(val, op, op + count);
      op += count;
    }
  }
  if (op !== expectedLen) throw new Error('RLE length mismatch');
  return out;
}

export function rleCompress(data: Uint8Array): Uint8Array {
  const head = [0x43, 0x4c, 0x50, 0x52];
  writeU32BE(head, data.length);
  const raw = rleEncodeRaw(data);
  const res = new Uint8Array(head.length + raw.length);
  res.set(head, 0);
  res.set(raw, head.length);
  return res;
}

function hasMagic(blob: Uint8Array, m0: number, m1: number, m2: number, m3: number): boolean {
  return blob.length >= 8 && blob[0] === m0 && blob[1] === m1 && blob[2] === m2 && blob[3] === m3;
}

export function rleDecompress(blob: Uint8Array): Uint8Array {
  if (!hasMagic(blob, 0x43, 0x4c, 0x50, 0x52)) throw new Error('Invalid RLE header');
  const len = readU32BE(blob, 4);
  return rleDecodeRaw(blob.subarray(8), len);
}

interface HuffNode {
  freq: number;
  minSym: number;
  sym?: number;
  left?: HuffNode;
  right?: HuffNode;
}

function buildCanonicalCodes(lengths: Array<[number, number]>): Map<number, [number, number]> {
  const ordered = lengths.slice().sort((a, b) => a[1] - b[1] || a[0] - b[0]);
  const seen = new Set<number>();
  const map = new Map<number, [number, number]>();
  let code = 0;
  let prevLen = 0;
  for (const [sym, bitLen] of ordered) {
    if (seen.has(sym) || bitLen <= 0 || bitLen > 31) throw new Error('Invalid Huffman table');
    seen.add(sym);
    if (bitLen > prevLen) {
      code <<= bitLen - prevLen;
      prevLen = bitLen;
    }
    if (code >= (1 << bitLen)) throw new Error('Over-subscribed Huffman table');
    map.set(sym, [code, bitLen]);
    code++;
  }
  return map;
}

function huffmanEncodeRaw(data: Uint8Array): Uint8Array {
  if (data.length === 0) return Uint8Array.from([0x00]);
  const counts = new Uint32Array(256);
  for (let i = 0; i < data.length; i++) counts[data[i]]++;
  const nodes: HuffNode[] = [];
  for (let b = 0; b < 256; b++) {
    if (counts[b] > 0) nodes.push({ freq: counts[b], minSym: b, sym: b });
  }
  if (nodes.length === 1) return Uint8Array.from([0x01, nodes[0].minSym]);

  while (nodes.length > 1) {
    nodes.sort((a, b) => a.freq - b.freq || a.minSym - b.minSym);
    const left = nodes.shift()!;
    const right = nodes.shift()!;
    nodes.push({
      freq: left.freq + right.freq,
      minSym: Math.min(left.minSym, right.minSym),
      left,
      right,
    });
  }
  const lengths: Array<[number, number]> = [];
  const stack: Array<[HuffNode, number]> = [[nodes[0], 0]];
  while (stack.length > 0) {
    const [node, depth] = stack.pop()!;
    if (node.sym !== undefined) lengths.push([node.sym, Math.max(1, depth)]);
    else {
      stack.push([node.right!, depth + 1]);
      stack.push([node.left!, depth + 1]);
    }
  }
  const ordered = lengths.slice().sort((a, b) => a[1] - b[1] || a[0] - b[0]);
  const codes = buildCanonicalCodes(ordered);
  const out: number[] = [0x02, ordered.length - 1];
  for (const [sym, bitLen] of ordered) out.push(sym, bitLen);
  let acc = 0;
  let nbits = 0;
  for (let i = 0; i < data.length; i++) {
    const [code, bitLen] = codes.get(data[i])!;
    // Write bit-by-bit MSB-first to stay safe within 32-bit JS bitwise limits
    for (let s = bitLen - 1; s >= 0; s--) {
      acc = (acc << 1) | ((code >>> s) & 1);
      nbits++;
      if (nbits === 8) {
        out.push(acc);
        acc = 0;
        nbits = 0;
      }
    }
  }
  if (nbits > 0) out.push((acc << (8 - nbits)) & 0xff);
  return Uint8Array.from(out);
}

function huffmanDecodeRaw(payload: Uint8Array, expectedLen: number): Uint8Array {
  if (payload.length === 0) throw new Error('Truncated Huffman stream');
  const mode = payload[0];
  if (mode === 0x00) {
    if (expectedLen !== 0) throw new Error('Huffman empty mismatch');
    return new Uint8Array(0);
  }
  if (mode === 0x01) {
    const out = new Uint8Array(expectedLen);
    out.fill(payload[1]);
    return out;
  }
  if (mode !== 0x02) throw new Error('Invalid Huffman mode');
  const symCount = payload[1] + 1;
  let pos = 2;
  const lengths: Array<[number, number]> = [];
  for (let i = 0; i < symCount; i++) {
    lengths.push([payload[pos], payload[pos + 1]]);
    pos += 2;
  }
  const codes = buildCanonicalCodes(lengths);
  // Decode via canonical length-indexed prefix trie (handles arbitrary bit lengths safely)
  interface TrieNode { sym?: number; z?: TrieNode; o?: TrieNode; }
  const root: TrieNode = {};
  for (const [sym, [code, bitLen]] of codes.entries()) {
    let cur = root;
    for (let s = bitLen - 1; s >= 0; s--) {
      const bit = (code >>> s) & 1;
      if (bit === 0) {
        if (!cur.z) cur.z = {};
        cur = cur.z;
      } else {
        if (!cur.o) cur.o = {};
        cur = cur.o;
      }
    }
    cur.sym = sym;
  }
  const out = new Uint8Array(expectedLen);
  let op = 0;
  let cur = root;
  while (op < expectedLen) {
    if (pos >= payload.length) throw new Error('Truncated Huffman bitstream');
    const byteVal = payload[pos++];
    for (let shift = 7; shift >= 0; shift--) {
      const bit = (byteVal >>> shift) & 1;
      const next = bit === 0 ? cur.z : cur.o;
      if (!next) throw new Error('Corrupt Huffman code');
      cur = next;
      if (cur.sym !== undefined) {
        out[op++] = cur.sym;
        cur = root;
        if (op === expectedLen) break;
      }
    }
  }
  return out;
}

export function huffmanCompress(data: Uint8Array): Uint8Array {
  const head = [0x43, 0x4c, 0x50, 0x48];
  writeU32BE(head, data.length);
  const raw = huffmanEncodeRaw(data);
  const res = new Uint8Array(head.length + raw.length);
  res.set(head, 0);
  res.set(raw, head.length);
  return res;
}

export function huffmanDecompress(blob: Uint8Array): Uint8Array {
  if (!hasMagic(blob, 0x43, 0x4c, 0x50, 0x48)) throw new Error('Invalid Huffman header');
  return huffmanDecodeRaw(blob.subarray(8), readU32BE(blob, 4));
}

export function lz77Compress(data: Uint8Array): Uint8Array {
  const n = data.length;
  const out: number[] = [0x43, 0x4c, 0x50, 0x4c];
  writeU32BE(out, n);
  if (n === 0) return Uint8Array.from(out);

  const WINDOW = 4096;
  const MIN_M = 3;
  const MAX_M = 18;
  const MAX_CHAIN = 16;
  const chains = new Map<number, number[]>();

  let i = 0;
  let flagPos = out.length;
  out.push(0);
  let flags = 0;
  let bitIdx = 0;

  while (i < n) {
    let bestLen = 0;
    let bestDist = 0;
    if (i + MIN_M <= n) {
      const key = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2];
      const chain = chains.get(key);
      if (chain) {
        const maxLen = Math.min(MAX_M, n - i);
        for (let ci = chain.length - 1; ci >= 0; ci--) {
          const prev = chain[ci];
          const dist = i - prev;
          if (dist > WINDOW) break;
          let ml = 0;
          while (ml < maxLen && data[prev + ml] === data[i + ml]) ml++;
          if (ml > bestLen) {
            bestLen = ml;
            bestDist = dist;
            if (bestLen === maxLen) break;
          }
        }
      }
    }
    if (bestLen >= MIN_M) {
      const limit = Math.min(bestLen, n - i - 2);
      for (let k = 0; k < limit; k++) {
        const pos = i + k;
        const key = (data[pos] << 16) | (data[pos + 1] << 8) | data[pos + 2];
        let c = chains.get(key);
        if (!c) { c = []; chains.set(key, c); }
        c.push(pos);
        if (c.length > MAX_CHAIN) c.shift();
      }
      const token = ((bestDist - 1) << 4) | (bestLen - MIN_M);
      out.push((token >>> 8) & 0xff, token & 0xff);
      flags |= 1 << bitIdx;
      i += bestLen;
    } else {
      if (i + 3 <= n) {
        const key = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2];
        let c = chains.get(key);
        if (!c) { c = []; chains.set(key, c); }
        c.push(i);
        if (c.length > MAX_CHAIN) c.shift();
      }
      out.push(data[i++]);
    }
    bitIdx++;
    if (bitIdx === 8) {
      out[flagPos] = flags;
      if (i < n) {
        flagPos = out.length;
        out.push(0);
        flags = 0;
        bitIdx = 0;
      }
    }
  }
  if (bitIdx > 0 && bitIdx < 8) out[flagPos] = flags;
  return Uint8Array.from(out);
}

export function lz77Decompress(blob: Uint8Array): Uint8Array {
  if (!hasMagic(blob, 0x43, 0x4c, 0x50, 0x4c)) throw new Error('Invalid LZ77 header');
  const origLen = readU32BE(blob, 4);
  const out = new Uint8Array(origLen);
  let op = 0;
  let pos = 8;
  while (op < origLen) {
    if (pos >= blob.length) throw new Error('Truncated LZ77 flags');
    const flags = blob[pos++];
    for (let b = 0; b < 8 && op < origLen; b++) {
      if ((flags >>> b) & 1) {
        if (pos + 2 > blob.length) throw new Error('Truncated LZ77 match');
        const token = (blob[pos] << 8) | blob[pos + 1];
        pos += 2;
        const dist = (token >>> 4) + 1;
        const len = (token & 0x0f) + 3;
        if (dist > op || op + len > origLen) throw new Error('Invalid LZ77 back-reference');
        for (let k = 0; k < len; k++) out[op + k] = out[op + k - dist];
        op += len;
      } else {
        if (pos >= blob.length) throw new Error('Truncated LZ77 literal');
        out[op++] = blob[pos++];
      }
    }
  }
  return out;
}

function bwtForward(block: Uint8Array): [number, Uint8Array] {
  const n = block.length;
  if (n <= 1) return [0, block.slice()];
  let allSame = true;
  for (let i = 1; i < n; i++) if (block[i] !== block[0]) { allSame = false; break; }
  if (allSame) return [0, block.slice()];

  const ranks = new Int32Array(n);
  for (let i = 0; i < n; i++) ranks[i] = block[i];
  const indices = new Int32Array(n);
  for (let i = 0; i < n; i++) indices[i] = i;
  const newRanks = new Int32Array(n);

  for (let k = 1; k < n; k <<= 1) {
    indices.sort((a, b) => {
      const ra = ranks[a];
      const rb = ranks[b];
      if (ra !== rb) return ra - rb;
      return ranks[(a + k) % n] - ranks[(b + k) % n];
    });
    let cur = 0;
    newRanks[indices[0]] = 0;
    for (let i = 1; i < n; i++) {
      const prev = indices[i - 1];
      const curr = indices[i];
      if (ranks[prev] !== ranks[curr] || ranks[(prev + k) % n] !== ranks[(curr + k) % n]) cur++;
      newRanks[curr] = cur;
    }
    ranks.set(newRanks);
    if (cur === n - 1) break;
  }
  const lastCol = new Uint8Array(n);
  let primaryIdx = 0;
  for (let p = 0; p < n; p++) {
    const sa = indices[p];
    if (sa === 0) primaryIdx = p;
    lastCol[p] = block[(sa - 1 + n) % n];
  }
  return [primaryIdx, lastCol];
}

function bwtInverse(primaryIdx: number, lastCol: Uint8Array): Uint8Array {
  const n = lastCol.length;
  if (n === 0) return new Uint8Array(0);
  const counts = new Uint32Array(256);
  for (let i = 0; i < n; i++) counts[lastCol[i]]++;
  const starts = new Uint32Array(256);
  let sum = 0;
  for (let b = 0; b < 256; b++) { starts[b] = sum; sum += counts[b]; }
  const seen = new Uint32Array(256);
  const lf = new Uint32Array(n);
  for (let i = 0; i < n; i++) {
    const b = lastCol[i];
    lf[i] = starts[b] + seen[b]++;
  }
  const out = new Uint8Array(n);
  let idx = primaryIdx;
  for (let p = n - 1; p >= 0; p--) {
    out[p] = lastCol[idx];
    idx = lf[idx];
  }
  return out;
}

function mtfEncode(data: Uint8Array): Uint8Array {
  const alpha = Array.from({ length: 256 }, (_, i) => i);
  const out = new Uint8Array(data.length);
  for (let i = 0; i < data.length; i++) {
    const b = data[i];
    const pos = alpha.indexOf(b);
    out[i] = pos;
    if (pos > 0) { alpha.splice(pos, 1); alpha.unshift(b); }
  }
  return out;
}

function mtfDecode(data: Uint8Array): Uint8Array {
  const alpha = Array.from({ length: 256 }, (_, i) => i);
  const out = new Uint8Array(data.length);
  for (let i = 0; i < data.length; i++) {
    const pos = data[i];
    const val = alpha[pos];
    out[i] = val;
    if (pos > 0) { alpha.splice(pos, 1); alpha.unshift(val); }
  }
  return out;
}

export function bwtMtfCompress(data: Uint8Array): Uint8Array {
  const BLOCK = 4096;
  const out: number[] = [0x43, 0x4c, 0x50, 0x42];
  writeU32BE(out, data.length);
  for (let s = 0; s < data.length; s += BLOCK) {
    const block = data.subarray(s, Math.min(data.length, s + BLOCK));
    const [primary, bwt] = bwtForward(block);
    const mtf = mtfEncode(bwt);
    const rle = rleEncodeRaw(mtf);
    const huff = huffmanEncodeRaw(rle);
    writeU32BE(out, block.length);
    writeU32BE(out, primary);
    writeU32BE(out, rle.length);
    writeU32BE(out, huff.length);
    for (let i = 0; i < huff.length; i++) out.push(huff[i]);
  }
  return Uint8Array.from(out);
}

export function bwtMtfDecompress(blob: Uint8Array): Uint8Array {
  if (!hasMagic(blob, 0x43, 0x4c, 0x50, 0x42)) throw new Error('Invalid BWT+MTF header');
  const origLen = readU32BE(blob, 4);
  const out = new Uint8Array(origLen);
  let pos = 8;
  let op = 0;
  while (op < origLen) {
    if (pos + 16 > blob.length) throw new Error('Truncated BWT+MTF block header');
    const rawLen = readU32BE(blob, pos);
    const primary = readU32BE(blob, pos + 4);
    const rleLen = readU32BE(blob, pos + 8);
    const payLen = readU32BE(blob, pos + 12);
    pos += 16;
    if (rawLen === 0 || rawLen > 4096 || rawLen > origLen - op || pos + payLen > blob.length) {
      throw new Error('Invalid BWT+MTF block bounds');
    }
    const huff = blob.subarray(pos, pos + payLen);
    pos += payLen;
    const rle = huffmanDecodeRaw(huff, rleLen);
    const mtf = rleDecodeRaw(rle, rawLen);
    const bwt = mtfDecode(mtf);
    const orig = bwtInverse(primary, bwt);
    out.set(orig, op);
    op += orig.length;
  }
  return out;
}

function bytesEqual(a: Uint8Array, b: Uint8Array): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

async function sha256Hex(data: Uint8Array): Promise<string | undefined> {
  try {
    if (globalThis.crypto && globalThis.crypto.subtle) {
      const digest = await globalThis.crypto.subtle.digest('SHA-256', data as BufferSource);
      return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
    }
  } catch {
    return undefined;
  }
  return undefined;
}

const BROWSER_CODECS: Array<{
  id: string;
  name: string;
  family: string;
  compress: (d: Uint8Array) => Uint8Array;
  decompress: (d: Uint8Array) => Uint8Array;
}> = [
  { id: 'store', name: 'Store (Baseline)', family: 'baseline', compress: (d) => d.slice(), decompress: (d) => d.slice() },
  { id: 'rle', name: 'RLE (PackBits)', family: 'pure_ts', compress: rleCompress, decompress: rleDecompress },
  { id: 'huffman', name: 'Huffman (Canonical)', family: 'pure_ts', compress: huffmanCompress, decompress: huffmanDecompress },
  { id: 'lz77', name: 'LZ77 / LZSS (4 KB)', family: 'pure_ts', compress: lz77Compress, decompress: lz77Decompress },
  { id: 'bwt-mtf', name: 'BWT + MTF + RLE + Huff', family: 'pure_ts', compress: bwtMtfCompress, decompress: bwtMtfDecompress },
];

export async function runBrowserBenchmark(data: Uint8Array): Promise<{ profile: EntropyProfile; results: BrowserCodecResult[] }> {
  const profile = analyzeBytes(data);
  const shaOrig = await sha256Hex(data);
  const results: BrowserCodecResult[] = [];

  for (const codec of BROWSER_CODECS) {
    // One warmup discarded
    let comp = codec.compress(data);
    let rt = codec.decompress(comp);

    const t0 = performance.now();
    comp = codec.compress(data);
    const compSec = Math.max(1e-6, (performance.now() - t0) / 1000);

    const t1 = performance.now();
    rt = codec.decompress(comp);
    const decompSec = Math.max(1e-6, (performance.now() - t1) / 1000);

    const shaRt = await sha256Hex(rt);
    const verified = bytesEqual(data, rt) && (!shaOrig || !shaRt || shaOrig === shaRt);
    const origSize = data.length;
    const compSize = comp.length;
    const ratio = origSize === 0 ? (compSize === 0 ? 1 : 0) : compSize > 0 ? origSize / compSize : 0;
    const bpb = origSize > 0 ? (compSize * 8) / origSize : 0;
    const mb = origSize / 1_000_000;

    results.push({
      algorithm_id: codec.id,
      algorithm_name: codec.name,
      family: codec.family,
      original_size: origSize,
      compressed_size: compSize,
      ratio,
      space_savings_pct: origSize > 0 ? ((origSize - compSize) / origSize) * 100 : 0,
      bits_per_byte: bpb,
      overhead_vs_h0_bpb: origSize > 0 ? bpb - profile.entropy_h0 : 0,
      overhead_vs_h1_bpb: origSize > 0 ? bpb - profile.entropy_h1 : 0,
      expanded: compSize > origSize,
      compression_time: compSec,
      decompression_time: decompSec,
      throughput_mbps: origSize > 0 ? mb / compSec : 0,
      decompress_throughput_mbps: origSize > 0 ? mb / decompSec : 0,
      verified_lossless: verified,
      is_pareto_optimal: false,
      sha256_original: shaOrig,
      sha256_roundtrip: shaRt,
    });
  }

  results.sort((a, b) => a.compressed_size - b.compressed_size || a.compression_time - b.compression_time);
  for (const a of results) {
    let dominated = false;
    for (const b of results) {
      if (a === b) continue;
      if (b.ratio >= a.ratio && b.throughput_mbps >= a.throughput_mbps && (b.ratio > a.ratio || b.throughput_mbps > a.throughput_mbps)) {
        dominated = true;
        break;
      }
    }
    a.is_pareto_optimal = !dominated;
  }

  return { profile, results };
}
