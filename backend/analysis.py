"""Backward-compatible analysis module delegating to ``compressionlab.analysis``."""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

from compressionlab.analysis import (
    analyze_bytes,
    calculate_conditional_entropy_h1,
    calculate_shannon_entropy,
    recommend_algorithm as _recommend_with_reason,
)
from compressionlab.codecs import list_codecs


def recommend_algorithm(
    entropy: float,
    size: int,
    *,
    available_codecs: Optional[Sequence[str]] = None,
) -> str:
    """Return recommended codec ID grounded in Shannon entropy & pigeonhole principle."""
    avail = available_codecs if available_codecs is not None else [c.codec_id for c in list_codecs()]
    codec_id, _reason = _recommend_with_reason(entropy, size, available_codecs=avail)
    return codec_id


def analyze_file_characteristics(data: bytes) -> Dict[str, Any]:
    """Return comprehensive, strictly JSON-serializable entropy & byte statistics."""
    avail = [c.codec_id for c in list_codecs()]
    profile = analyze_bytes(data, available_codecs=avail)
    payload = profile.to_dict(include_distribution=True)
    # Preserve legacy key alias 'entropy' alongside 'entropy_h0'
    payload["entropy"] = profile.entropy_h0
    return payload


__all__ = [
    "calculate_shannon_entropy",
    "calculate_conditional_entropy_h1",
    "recommend_algorithm",
    "analyze_file_characteristics",
    "analyze_bytes",
]
