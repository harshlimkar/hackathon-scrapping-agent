"""Helpers for filtering Tamil Nadu/Chennai-based hackathons."""

from __future__ import annotations

from config.settings import TAMIL_NADU_LOCATION_KEYWORDS


def is_tamil_nadu_hackathon(*chunks: str) -> bool:
    """Return True when any provided text hints the event is in Tamil Nadu."""
    haystack = " ".join((chunk or "") for chunk in chunks).lower()
    if not haystack.strip():
        return False
    return any(keyword in haystack for keyword in TAMIL_NADU_LOCATION_KEYWORDS)
