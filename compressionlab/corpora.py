"""Reproducible synthetic benchmark corpora illustrating distinct entropy regimes."""
from __future__ import annotations

import json
import math
import random
import struct
from dataclasses import dataclass
from typing import Callable, Dict, List


DEFAULT_CORPUS_SIZE = 16_384


@dataclass(frozen=True)
class CorpusSpec:
    """Metadata and generator for a deterministic synthetic corpus."""

    corpus_id: str
    name: str
    category: str
    description: str
    expected_lesson: str
    generator: Callable[[int, int], bytes]


def _gen_constant(size: int, seed: int) -> bytes:
    del seed
    return b"A" * size


def _gen_skewed_english(size: int, seed: int) -> bytes:
    rng = random.Random(seed + 101)
    templates = (
        "Entropy measures the average information content of each symbol emitted by a discrete source. ",
        "Lossless compression cannot shrink every possible input because of the pigeonhole principle. ",
        "Huffman coding assigns shorter bitstrings to frequent bytes while preserving prefix-free decoding. ",
        "Sliding-window LZ77 replaces repeated phrases with backward distance and match length tokens. ",
        "Burrows-Wheeler transform groups identical contexts so move-to-front emits clusters of zeros. ",
        "First-order Markov entropy exposes sequential redundancy that zero-order H0 completely misses. ",
        "Benchmarking throughput requires monotonic perf_counter timing, warmup runs, and multi-trial stats. ",
        "SHA-256 round-trip verification confirms bit-for-bit lossless reconstruction after every trial. ",
    )
    chunks: List[bytes] = []
    total = 0
    while total < size:
        line = rng.choice(templates)
        if rng.random() < 0.25:
            line = f"[{rng.randint(10, 99)}] {line}"
        encoded = line.encode("ascii")
        chunks.append(encoded)
        total += len(encoded)
    return b"".join(chunks)[:size]


def _gen_periodic_dna(size: int, seed: int) -> bytes:
    """Periodic 4-base DNA motif with sparse seeded point mutations (H0~2.0, H1<<H0)."""
    rng = random.Random(seed + 202)
    motif = "ACGTTGCATGCA" * 4 + "GGATCCGAATTC" * 2
    bases = "ACGT"
    out = bytearray()
    idx = 0
    motif_len = len(motif)
    while len(out) < size:
        ch = motif[idx % motif_len]
        if rng.random() < 0.015:
            ch = rng.choice(bases)
        out.append(ord(ch))
        idx += 1
    return bytes(out[:size])


def _gen_structured_json(size: int, seed: int) -> bytes:
    rng = random.Random(seed + 303)
    statuses = ("ok", "ok", "ok", "cached", "retry")
    nodes = ("iad-01", "ord-02", "sfo-03", "fra-04")
    records: List[str] = []
    total = 0
    seq = 1
    while total < size:
        rec = json.dumps(
            {
                "id": seq,
                "node": rng.choice(nodes),
                "status": rng.choice(statuses),
                "entropy_h0": round(rng.uniform(3.8, 5.2), 3),
                "latency_ms": round(rng.uniform(0.8, 12.5), 2),
                "verified": True,
            },
            separators=(",", ":"),
        )
        line = rec + "\n"
        records.append(line)
        total += len(line)
        seq += 1
    return "".join(records).encode("utf-8")[:size]


def _gen_binary_telemetry(size: int, seed: int) -> bytes:
    """Framed big-endian sensor packets including 0x00 and 0xFF bytes."""
    rng = random.Random(seed + 404)
    out = bytearray()
    seq = 0
    while len(out) < size:
        wave = int(12000 * math.sin(seq * 0.08))
        noise = rng.randint(-15, 15)
        sample = max(-32768, min(32767, wave + noise))
        flags = 0xFF if (seq % 16 == 0) else (0x00 if (seq % 4 == 0) else 0x01)
        # 8-byte packet: sync(0xAA), flags, uint16 seq, int16 sample, uint16 checksum
        chk = (0xAA + flags + (seq & 0xFF) + (sample & 0xFF)) & 0xFFFF
        out.extend(struct.pack(">BBHhH", 0xAA, flags, seq & 0xFFFF, sample, chk))
        seq += 1
    return bytes(out[:size])


def _gen_random_prng(size: int, seed: int) -> bytes:
    """Seeded high-entropy pseudo-random bytes near 8.0 bpb (incompressible limit)."""
    rng = random.Random(seed + 2026)
    return rng.randbytes(size)


CORPORA: Dict[str, CorpusSpec] = {
    "constant": CorpusSpec(
        corpus_id="constant",
        name="Constant Run",
        category="Extreme Redundancy",
        description="Single repeated ASCII byte (0x41 'A'). H0 = 0.0 bpb, H1 = 0.0 bpb.",
        expected_lesson="RLE and block/LZ codecs collapse payload to framing overhead only.",
        generator=_gen_constant,
    ),
    "skewed_english": CorpusSpec(
        corpus_id="skewed_english",
        name="Technical Prose",
        category="Natural Language",
        description="Seeded English sentences about information theory with skewed letter/phrase frequencies.",
        expected_lesson="Huffman nears H0, while LZ77/BWT/Zstd/LZMA break far below H0 using phrase context.",
        generator=_gen_skewed_english,
    ),
    "periodic_dna": CorpusSpec(
        corpus_id="periodic_dna",
        name="Periodic DNA (1.5% SNP)",
        category="Sequential Structure",
        description="4-symbol DNA motif (72-base repeat) with 1.5% seeded SNP mutations. H0 ~ 2.0 bpb, lower lag-1 H1 plus long-range motif periodicity.",
        expected_lesson="Huffman hits the 2.0 bpb H0 floor; dictionary/context codecs exploit the repeating motif far below both H0 and lag-1 H1.",
        generator=_gen_periodic_dna,
    ),
    "structured_json": CorpusSpec(
        corpus_id="structured_json",
        name="JSON Telemetry Lines",
        category="Structured Data",
        description="NDJSON service metrics with repeated schema keys, enums, and floating-point values.",
        expected_lesson="Dictionary coders eliminate repeated JSON keys far better than byte-frequency coders.",
        generator=_gen_structured_json,
    ),
    "binary_telemetry": CorpusSpec(
        corpus_id="binary_telemetry",
        name="Binary Sensor Packets",
        category="Binary Stream",
        description="8-byte big-endian framed packets containing 0x00, 0xFF, counters, and noisy sine wave.",
        expected_lesson="Verifies binary safety and shows how BWT/LZ exploit cross-packet field periodicity.",
        generator=_gen_binary_telemetry,
    ),
    "random_prng": CorpusSpec(
        corpus_id="random_prng",
        name="PRNG Random Bytes",
        category="Incompressible Limit",
        description="Seeded uniform pseudo-random bytes (H0 ~ 7.99 bpb).",
        expected_lesson="Demonstrates Shannon's limit and pigeonhole principle: every real codec expands data; store wins.",
        generator=_gen_random_prng,
    ),
}


def list_corpora() -> List[CorpusSpec]:
    return list(CORPORA.values())


def generate_corpus(corpus_id: str, size: int = DEFAULT_CORPUS_SIZE, seed: int = 42) -> bytes:
    """Generate deterministic bytes for a built-in synthetic corpus."""
    if corpus_id not in CORPORA:
        valid = ", ".join(CORPORA.keys())
        raise ValueError(f"Unknown corpus '{corpus_id}'. Available: {valid}")
    if size < 0:
        raise ValueError("Corpus size must be non-negative.")
    return CORPORA[corpus_id].generator(size, seed)


def generate_all_corpora(size: int = DEFAULT_CORPUS_SIZE, seed: int = 42) -> Dict[str, bytes]:
    return {cid: spec.generator(size, seed) for cid, spec in CORPORA.items()}
