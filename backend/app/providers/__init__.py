"""Unified music provider adapters, resilience primitives, and cross-provider deduplication."""

from app.providers.base import (
    compute_canonical_id,
    compute_canonical_key,
    deduplicate_canonical_tracks,
    ensure_track_identity,
)
from app.providers.resilience import AsyncRateLimiter, CircuitBreaker, ResilientHttpClient, TTLCache

__all__ = [
    "AsyncRateLimiter",
    "CircuitBreaker",
    "ResilientHttpClient",
    "TTLCache",
    "compute_canonical_id",
    "compute_canonical_key",
    "deduplicate_canonical_tracks",
    "ensure_track_identity",
]
