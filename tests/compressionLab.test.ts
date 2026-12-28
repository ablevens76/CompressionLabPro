import assert from 'node:assert/strict';
import test from 'node:test';

import {
  analyzeBytes,
  bwtMtfCompress,
  bwtMtfDecompress,
  generateCorpus,
  huffmanCompress,
  huffmanDecompress,
  lz77Compress,
  lz77Decompress,
  rleCompress,
  rleDecompress,
  runBrowserBenchmark,
} from '../lib/compressionLab.ts';

function assertBytesEqual(actual: Uint8Array, expected: Uint8Array, label: string): void {
  assert.equal(actual.length, expected.length, `${label}: length mismatch`);
  for (let i = 0; i < expected.length; i++) {
    if (actual[i] !== expected[i]) {
      assert.fail(`${label}: mismatch at index ${i} (got ${actual[i]}, expected ${expected[i]})`);
    }
  }
}

test('Shannon H0 and Markov H1 exact math', () => {
  const empty = analyzeBytes(new Uint8Array(0));
  assert.equal(empty.entropy_h0, 0);
  assert.equal(empty.recommendation, 'store');

  const uniform = new Uint8Array(256 * 10);
  for (let i = 0; i < uniform.length; i++) uniform[i] = i % 256;
  const uProf = analyzeBytes(uniform);
  assert.ok(Math.abs(uProf.entropy_h0 - 8) < 1e-9);
  assert.equal(uProf.recommendation, 'store');

  const dna = new TextEncoder().encode('ACGT'.repeat(500));
  const dProf = analyzeBytes(dna);
  assert.ok(Math.abs(dProf.entropy_h0 - 2) < 1e-9);
  assert.ok(dProf.entropy_h1 < 1e-6);
  assert.ok(dProf.mutual_info_bpb > 1.99);
});

test('Pure-TS codecs lossless round-trip on edge cases and corpora', () => {
  const codecs: Array<[string, (d: Uint8Array) => Uint8Array, (d: Uint8Array) => Uint8Array]> = [
    ['rle', rleCompress, rleDecompress],
    ['huffman', huffmanCompress, huffmanDecompress],
    ['lz77', lz77Compress, lz77Decompress],
    ['bwt-mtf', bwtMtfCompress, bwtMtfDecompress],
  ];
  const samples: Array<[string, Uint8Array]> = [
    ['empty', new Uint8Array(0)],
    ['one', Uint8Array.from([0x00])],
    ['two', Uint8Array.from([0x00, 0xff])],
    ['constant', generateCorpus('constant', 1024, 42)],
    ['dna', generateCorpus('periodic_dna', 2048, 42)],
    ['binary', generateCorpus('binary_telemetry', 2048, 42)],
    ['random', generateCorpus('random_prng', 2048, 42)],
  ];
  for (const [cname, comp, dec] of codecs) {
    for (const [sname, payload] of samples) {
      assertBytesEqual(dec(comp(payload)), payload, `${cname}:${sname}`);
    }
  }
});

test('Offline browser benchmark reports SHA-256 verification and expansion on random bytes', async () => {
  const rnd = generateCorpus('random_prng', 4096, 42);
  const { profile, results } = await runBrowserBenchmark(rnd);
  assert.equal(profile.recommendation, 'store');
  assert.equal(results.length, 5);
  assert.ok(results.every((r) => r.verified_lossless));
  assert.equal(results[0].algorithm_id, 'store');
  assert.ok(results.filter((r) => r.algorithm_id !== 'store').every((r) => r.expanded));
});

test('Pure-TS decoders reject invalid magic headers', () => {
  const bad = new Uint8Array([0x58, 0x58, 0x58, 0x58, 0, 0, 0, 1, 0]);
  assert.throws(() => rleDecompress(bad));
  assert.throws(() => huffmanDecompress(bad));
  assert.throws(() => lz77Decompress(bad));
  assert.throws(() => bwtMtfDecompress(bad));
});
