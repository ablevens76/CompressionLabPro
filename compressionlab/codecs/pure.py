"""Educational pure-Python lossless reference codecs (zero external dependencies).

Each codec produces a self-describing binary stream with a 4-byte magic header
and big-endian original length, so decompression is standalone, deterministic,
and strictly validates truncated/corrupted inputs.

Included codecs:
  - rle     : PackBits-style tagged byte run-length encoding (worst-case +0.78%)
  - huffman : Canonical Huffman coding with compact (symbol, length) header
  - lz77    : Sliding-window LZ77/LZSS (4 KB window, 3-byte hash chain, flag bytes)
  - bwt-mtf : Blocked BWT (prefix-doubling SA) + MTF + RLE + Canonical Huffman
"""
from __future__ import annotations

import heapq
import struct
from collections import defaultdict
from typing import Dict, List, Tuple


_MAGIC_RLE = b"CLPR"
_MAGIC_HUFF = b"CLPH"
_MAGIC_LZ77 = b"CLPL"
_MAGIC_BWT = b"CLPB"

_LZ77_WINDOW = 4096
_LZ77_MIN_MATCH = 3
_LZ77_MAX_MATCH = 18
_LZ77_MAX_CHAIN = 16

_BWT_BLOCK_SIZE = 8192


# ---------------------------------------------------------------------------
# 1. PackBits-style Run-Length Encoding (RLE)
# ---------------------------------------------------------------------------
# Control byte:
#   0x00..0x7F -> copy (ctrl + 1) literal bytes (1..128)
#   0x80..0xFF -> repeat next byte (ctrl - 0x80 + 3) times (3..130)

def _rle_encode_raw(data: bytes) -> bytes:
    n = len(data)
    if n == 0:
        return b""
    out = bytearray()
    i = 0
    lit_start = 0

    def _flush_literals(end: int) -> None:
        nonlocal lit_start
        pos = lit_start
        while pos < end:
            chunk = min(128, end - pos)
            out.append(chunk - 1)
            out.extend(data[pos : pos + chunk])
            pos += chunk
        lit_start = end

    while i < n:
        # Check for repeat run of at least 3 identical bytes
        b = data[i]
        run_end = i + 1
        max_run = min(n, i + 130)
        while run_end < max_run and data[run_end] == b:
            run_end += 1
        run_len = run_end - i
        if run_len >= 3:
            if i > lit_start:
                _flush_literals(i)
            out.append(0x80 + (run_len - 3))
            out.append(b)
            i = run_end
            lit_start = i
        else:
            i += 1
            if i - lit_start == 128:
                _flush_literals(i)

    if n > lit_start:
        _flush_literals(n)
    return bytes(out)


def _rle_decode_raw(payload: bytes, expected_len: int) -> bytes:
    out = bytearray()
    i = 0
    plen = len(payload)
    while i < plen:
        ctrl = payload[i]
        i += 1
        if ctrl < 0x80:
            count = ctrl + 1
            if i + count > plen:
                raise ValueError("Truncated RLE literal run.")
            out.extend(payload[i : i + count])
            i += count
        else:
            count = (ctrl - 0x80) + 3
            if i >= plen:
                raise ValueError("Truncated RLE repeat byte.")
            out.extend(bytes((payload[i],)) * count)
            i += 1
        if len(out) > expected_len:
            raise ValueError("RLE decoded output exceeds declared length.")
    if len(out) != expected_len:
        raise ValueError(f"RLE length mismatch: expected {expected_len}, got {len(out)}.")
    return bytes(out)


def rle_compress(data: bytes) -> bytes:
    return _MAGIC_RLE + struct.pack(">I", len(data)) + _rle_encode_raw(data)


def rle_decompress(blob: bytes) -> bytes:
    if len(blob) < 8 or blob[:4] != _MAGIC_RLE:
        raise ValueError("Invalid RLE header.")
    orig_len = struct.unpack(">I", blob[4:8])[0]
    return _rle_decode_raw(blob[8:], orig_len)


# ---------------------------------------------------------------------------
# 2. Canonical Huffman Coding
# ---------------------------------------------------------------------------

def _canonical_codes(lengths: List[Tuple[int, int]]) -> Dict[int, Tuple[int, int]]:
    """Build canonical code map {symbol: (code_int, bit_len)} sorted by (len, sym)."""
    ordered = sorted(lengths, key=lambda item: (item[1], item[0]))
    seen_syms = set()
    codes: Dict[int, Tuple[int, int]] = {}
    code = 0
    prev_len = 0
    for sym, bit_len in ordered:
        if sym in seen_syms:
            raise ValueError(f"Duplicate symbol {sym:#x} in Huffman code-length table.")
        if not (0 <= sym <= 255) or bit_len <= 0 or bit_len > 255:
            raise ValueError("Invalid symbol or code length in Huffman table.")
        seen_syms.add(sym)
        if bit_len > prev_len:
            code <<= bit_len - prev_len
            prev_len = bit_len
        if code >= (1 << bit_len):
            raise ValueError("Over-subscribed canonical Huffman code-length table.")
        codes[sym] = (code, bit_len)
        code += 1
    return codes


def _huffman_encode_raw(data: bytes) -> bytes:
    n = len(data)
    if n == 0:
        return b"\x00"

    counts = [data.count(b) for b in range(256)]
    active = [(b, c) for b, c in enumerate(counts) if c > 0]
    if len(active) == 1:
        return bytes((0x01, active[0][0]))

    # Deterministic min-heap: (freq, min_symbol, node_id, node_payload)
    heap: List[Tuple[int, int, int, object]] = []
    node_id = 0
    for sym, freq in active:
        heapq.heappush(heap, (freq, sym, node_id, sym))
        node_id += 1

    while len(heap) > 1:
        f1, s1, _id1, left = heapq.heappop(heap)
        f2, s2, _id2, right = heapq.heappop(heap)
        heapq.heappush(heap, (f1 + f2, min(s1, s2), node_id, (left, right)))
        node_id += 1

    # Iterative stack traversal avoids recursion limits on skewed distributions
    lengths: List[Tuple[int, int]] = []
    stack: List[Tuple[object, int]] = [(heap[0][3], 0)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node, int):
            lengths.append((node, max(1, depth)))
        else:
            left, right = node  # type: ignore[misc]
            stack.append((right, depth + 1))
            stack.append((left, depth + 1))

    if any(bit_len > 255 for _, bit_len in lengths):
        raise ValueError("Huffman code length exceeded 255-bit header capacity.")

    codes = _canonical_codes(lengths)

    # Header: mode(0x02) + sym_count_minus_1(1B) + sorted (sym, len) pairs
    ordered_lengths = sorted(lengths, key=lambda item: (item[1], item[0]))
    out = bytearray()
    out.append(0x02)
    out.append(len(ordered_lengths) - 1)
    for sym, bit_len in ordered_lengths:
        out.append(sym)
        out.append(bit_len)

    # Pack bitstream MSB-first
    acc = 0
    nbits = 0
    for b in data:
        code, bit_len = codes[b]
        acc = (acc << bit_len) | code
        nbits += bit_len
        while nbits >= 8:
            nbits -= 8
            out.append((acc >> nbits) & 0xFF)
            acc &= (1 << nbits) - 1
    if nbits > 0:
        out.append((acc << (8 - nbits)) & 0xFF)

    return bytes(out)


def _huffman_decode_raw(payload: bytes, expected_len: int) -> bytes:
    if not payload:
        raise ValueError("Truncated Huffman stream.")
    mode = payload[0]
    if mode == 0x00:
        if expected_len != 0:
            raise ValueError("Huffman empty-mode stream disagrees with declared length.")
        return b""
    if mode == 0x01:
        if len(payload) < 2:
            raise ValueError("Truncated single-symbol Huffman stream.")
        return bytes((payload[1],)) * expected_len
    if mode != 0x02:
        raise ValueError(f"Unknown Huffman mode byte: {mode:#x}")
    if len(payload) < 2:
        raise ValueError("Truncated Huffman symbol count.")

    sym_count = payload[1] + 1
    pos = 2
    end_table = pos + sym_count * 2
    if end_table > len(payload):
        raise ValueError("Truncated Huffman code-length table.")

    lengths: List[Tuple[int, int]] = []
    for _ in range(sym_count):
        sym = payload[pos]
        bit_len = payload[pos + 1]
        if bit_len == 0:
            raise ValueError("Invalid zero-length Huffman code.")
        lengths.append((sym, bit_len))
        pos += 2

    codes = _canonical_codes(lengths)
    # Build canonical decode table keyed by (bit_len, code) and sorted lengths
    # plus fast bit-by-bit prefix lookup via dict of (code, depth) -> sym.
    rev_table: Dict[Tuple[int, int], int] = {(code, bit_len): sym for sym, (code, bit_len) in codes.items()}
    min_len = min(bit_len for _, bit_len in lengths)
    max_len = max(bit_len for _, bit_len in lengths)

    # Optimized canonical bounds per bit length for O(1)-step decoding
    out = bytearray()
    code_acc = 0
    cur_len = 0
    data_len = len(payload)
    while len(out) < expected_len:
        if pos >= data_len:
            raise ValueError("Truncated Huffman bitstream.")
        byte_val = payload[pos]
        pos += 1
        for shift in range(7, -1, -1):
            code_acc = (code_acc << 1) | ((byte_val >> shift) & 1)
            cur_len += 1
            if cur_len >= min_len:
                sym = rev_table.get((code_acc, cur_len))
                if sym is not None:
                    out.append(sym)
                    code_acc = 0
                    cur_len = 0
                    if len(out) == expected_len:
                        break
                elif cur_len > max_len:
                    raise ValueError("Corrupt Huffman bitstream (invalid prefix code).")

    return bytes(out)


def huffman_compress(data: bytes) -> bytes:
    return _MAGIC_HUFF + struct.pack(">I", len(data)) + _huffman_encode_raw(data)


def huffman_decompress(blob: bytes) -> bytes:
    if len(blob) < 8 or blob[:4] != _MAGIC_HUFF:
        raise ValueError("Invalid Huffman header.")
    orig_len = struct.unpack(">I", blob[4:8])[0]
    return _huffman_decode_raw(blob[8:], orig_len)


# ---------------------------------------------------------------------------
# 3. Sliding-Window LZ77 / LZSS (hash-chained, 4 KB window, flag bytes)
# ---------------------------------------------------------------------------
# Each group starts with 1 flag byte (LSB-first for up to 8 tokens):
#   bit = 0 -> literal byte (1B)
#   bit = 1 -> match token (2B big-endian): ((dist - 1) << 4) | (length - 3)
#              dist in [1, 4096], length in [3, 18]

def lz77_compress(data: bytes) -> bytes:
    n = len(data)
    out = bytearray(_MAGIC_LZ77 + struct.pack(">I", n))
    if n == 0:
        return bytes(out)

    hash_chains: Dict[bytes, List[int]] = defaultdict(list)
    i = 0
    flag_pos = 0
    flags = 0
    bit_idx = 0

    def _start_group() -> None:
        nonlocal flag_pos, flags, bit_idx
        flag_pos = len(out)
        out.append(0)
        flags = 0
        bit_idx = 0

    def _flush_group() -> None:
        out[flag_pos] = flags

    _start_group()
    while i < n:
        best_len = 0
        best_dist = 0
        if i + _LZ77_MIN_MATCH <= n:
            key = data[i : i + 3]
            chain = hash_chains.get(key)
            if chain:
                max_len = min(_LZ77_MAX_MATCH, n - i)
                for prev in reversed(chain):
                    dist = i - prev
                    if dist > _LZ77_WINDOW:
                        break
                    # Check match length byte-by-byte (supports overlapping RLE copies)
                    mlen = 0
                    while mlen < max_len and data[prev + mlen] == data[i + mlen]:
                        mlen += 1
                    if mlen > best_len:
                        best_len = mlen
                        best_dist = dist
                        if best_len == max_len:
                            break

        if best_len >= _LZ77_MIN_MATCH:
            # Record intermediate positions inside hash table for future matches
            limit = min(best_len, n - i - 2)
            for k in range(limit):
                kkey = data[i + k : i + k + 3]
                c = hash_chains[kkey]
                c.append(i + k)
                if len(c) > _LZ77_MAX_CHAIN:
                    del c[0]
            token = ((best_dist - 1) << 4) | (best_len - _LZ77_MIN_MATCH)
            out.append((token >> 8) & 0xFF)
            out.append(token & 0xFF)
            flags |= 1 << bit_idx
            i += best_len
        else:
            if i + 3 <= n:
                key = data[i : i + 3]
                c = hash_chains[key]
                c.append(i)
                if len(c) > _LZ77_MAX_CHAIN:
                    del c[0]
            out.append(data[i])
            i += 1

        bit_idx += 1
        if bit_idx == 8:
            _flush_group()
            if i < n:
                _start_group()

    if bit_idx > 0:
        _flush_group()
    return bytes(out)


def lz77_decompress(blob: bytes) -> bytes:
    if len(blob) < 8 or blob[:4] != _MAGIC_LZ77:
        raise ValueError("Invalid LZ77 header.")
    orig_len = struct.unpack(">I", blob[4:8])[0]
    if orig_len == 0:
        return b""

    out = bytearray()
    pos = 8
    blen = len(blob)
    while len(out) < orig_len:
        if pos >= blen:
            raise ValueError("Truncated LZ77 flag byte.")
        flags = blob[pos]
        pos += 1
        for bit_idx in range(8):
            if len(out) == orig_len:
                break
            if (flags >> bit_idx) & 1:
                if pos + 2 > blen:
                    raise ValueError("Truncated LZ77 match token.")
                token = (blob[pos] << 8) | blob[pos + 1]
                pos += 2
                dist = (token >> 4) + 1
                length = (token & 0x0F) + _LZ77_MIN_MATCH
                if dist > len(out):
                    raise ValueError("Invalid LZ77 back-reference distance.")
                # Byte-by-byte copy handles overlapping matches (dist < length)
                for _ in range(length):
                    out.append(out[-dist])
            else:
                if pos >= blen:
                    raise ValueError("Truncated LZ77 literal byte.")
                out.append(blob[pos])
                pos += 1
            if len(out) > orig_len:
                raise ValueError("LZ77 output exceeds declared length.")
    return bytes(out)


# ---------------------------------------------------------------------------
# 4. Blocked BWT (prefix-doubling SA) + MTF + RLE + Canonical Huffman
# ---------------------------------------------------------------------------

def _bwt_forward(block: bytes) -> Tuple[int, bytes]:
    """Compute cyclic Burrows-Wheeler Transform in O(n log^2 n) worst case."""
    n = len(block)
    if n <= 1:
        return 0, block
    ranks = list(block)
    if len(set(ranks)) == 1:
        return 0, block

    indices = list(range(n))
    k = 1
    while k < n:
        shift = (max(ranks) + 1).bit_length()
        # Sort cyclic positions by integer-packed pair (rank[i], rank[(i+k) % n])
        pairs = [(ranks[i] << shift) | ranks[(i + k) % n] for i in range(n)]
        indices.sort(key=pairs.__getitem__)

        new_ranks = [0] * n
        cur_rank = 0
        prev_pair = pairs[indices[0]]
        new_ranks[indices[0]] = 0
        for idx in indices[1:]:
            p = pairs[idx]
            if p != prev_pair:
                cur_rank += 1
                prev_pair = p
            new_ranks[idx] = cur_rank
        ranks = new_ranks
        if cur_rank == n - 1:
            break
        k <<= 1

    last_col = bytearray(n)
    primary_idx = 0
    for pos, sa_idx in enumerate(indices):
        if sa_idx == 0:
            primary_idx = pos
        last_col[pos] = block[(sa_idx - 1) % n]
    return primary_idx, bytes(last_col)


def _bwt_inverse(primary_idx: int, last_col: bytes) -> bytes:
    """Exact O(n) LF-mapping inverse Burrows-Wheeler Transform."""
    n = len(last_col)
    if n == 0:
        return b""
    if not (0 <= primary_idx < n):
        raise ValueError("Invalid BWT primary index.")

    counts = [0] * 256
    for b in last_col:
        counts[b] += 1

    starts = [0] * 256
    total = 0
    for b in range(256):
        starts[b] = total
        total += counts[b]

    seen = [0] * 256
    lf = [0] * n
    for i, b in enumerate(last_col):
        lf[i] = starts[b] + seen[b]
        seen[b] += 1

    out = bytearray(n)
    idx = primary_idx
    for pos in range(n - 1, -1, -1):
        out[pos] = last_col[idx]
        idx = lf[idx]
    return bytes(out)


def _mtf_encode(data: bytes) -> bytes:
    alphabet = list(range(256))
    out = bytearray(len(data))
    for i, b in enumerate(data):
        pos = alphabet.index(b)
        out[i] = pos
        if pos > 0:
            del alphabet[pos]
            alphabet.insert(0, b)
    return bytes(out)


def _mtf_decode(data: bytes) -> bytes:
    alphabet = list(range(256))
    out = bytearray(len(data))
    for i, pos in enumerate(data):
        val = alphabet[pos]
        out[i] = val
        if pos > 0:
            del alphabet[pos]
            alphabet.insert(0, val)
    return bytes(out)


def bwt_mtf_compress(data: bytes) -> bytes:
    n = len(data)
    out = bytearray(_MAGIC_BWT + struct.pack(">I", n))
    if n == 0:
        return bytes(out)

    for start in range(0, n, _BWT_BLOCK_SIZE):
        block = data[start : start + _BWT_BLOCK_SIZE]
        primary_idx, bwt_bytes = _bwt_forward(block)
        mtf_bytes = _mtf_encode(bwt_bytes)
        rle_bytes = _rle_encode_raw(mtf_bytes)
        huff_bytes = _huffman_encode_raw(rle_bytes)
        # Store block header: raw_block_len(4B), primary_idx(4B), rle_len(4B), payload_len(4B)
        out.extend(struct.pack(">IIII", len(block), primary_idx, len(rle_bytes), len(huff_bytes)))
        out.extend(huff_bytes)
    return bytes(out)


def bwt_mtf_decompress(blob: bytes) -> bytes:
    if len(blob) < 8 or blob[:4] != _MAGIC_BWT:
        raise ValueError("Invalid BWT+MTF header.")
    orig_len = struct.unpack(">I", blob[4:8])[0]
    if orig_len == 0:
        return b""

    out = bytearray()
    pos = 8
    blen = len(blob)
    while len(out) < orig_len:
        if pos + 16 > blen:
            raise ValueError("Truncated BWT+MTF block header.")
        raw_len, primary_idx, rle_len, payload_len = struct.unpack(">IIII", blob[pos : pos + 16])
        pos += 16
        if raw_len == 0 or raw_len > _BWT_BLOCK_SIZE or raw_len > (orig_len - len(out)):
            raise ValueError("Invalid BWT+MTF block length.")
        if pos + payload_len > blen:
            raise ValueError("Truncated BWT+MTF block payload.")
        huff_bytes = blob[pos : pos + payload_len]
        pos += payload_len

        rle_bytes = _huffman_decode_raw(huff_bytes, rle_len)
        mtf_bytes = _rle_decode_raw(rle_bytes, raw_len)
        bwt_bytes = _mtf_decode(mtf_bytes)
        out.extend(_bwt_inverse(primary_idx, bwt_bytes))
        if len(out) > orig_len:
            raise ValueError("BWT+MTF output exceeds declared length.")
    return bytes(out)
