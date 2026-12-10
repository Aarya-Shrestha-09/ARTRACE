"""
ArtTrace access control and abuse limits.

- Owner tokens: each upload gets a random token; only its SHA-256 hash is stored.
- Admin key: optional, for listing all reports and managing legacy reports.
- Per-IP rate limit and a cap on concurrent analyses.
"""

import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status

from app.config import settings
from app.models import Report


def new_owner_token() -> tuple[str, str]:
    """Return (token to give the uploader, hash to store)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def is_admin(admin_key: str | None) -> bool:
    return bool(settings.admin_api_key) and bool(admin_key) and secrets.compare_digest(
        admin_key, settings.admin_api_key
    )


def require_admin(admin_key: str | None) -> None:
    if not is_admin(admin_key):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin key required.")


def require_owner(
    report: Report, owner_token: str | None, admin_key: str | None, user_id: str | None = None
) -> None:
    """Allow the report's owner or an admin. Same 404 as a missing report, so IDs can't be probed.

    A piece saved to a vault belongs to that account alone: not even the admin key opens it.
    """
    if report.user_id is not None:
        if user_id is not None and secrets.compare_digest(user_id, report.user_id):
            return
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Report '{report.id}' not found.")
    if is_admin(admin_key):
        return
    if (
        owner_token
        and report.owner_token_hash
        and secrets.compare_digest(hash_token(owner_token), report.owner_token_hash)
    ):
        return
    raise HTTPException(status.HTTP_404_NOT_FOUND, f"Report '{report.id}' not found.")


# shortcut: in-memory, per process; behind a proxy or with several workers,
# rate limit at the proxy (or Redis) and trust X-Forwarded-For there instead.
_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()
_MAX_KEYS = 50_000  # above this, idle keys are swept so the table can't grow forever


def _recent(key: str, now: float) -> deque:
    """Hits for key in the last minute (caller holds the lock). Forgets idle keys."""
    q = _hits[key]
    while q and now - q[0] > 60:
        q.popleft()
    if len(_hits) > _MAX_KEYS:
        for k in [k for k, v in _hits.items() if not v or now - v[-1] > 60]:
            del _hits[k]
        q = _hits[key]
    return q


def _too_many(retry_after: int = 60) -> HTTPException:
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        "Too many requests. Please wait a minute and try again.",
        headers={"Retry-After": str(retry_after)},
    )


def check_rate_limit(client_key: str, limit: int | None = None) -> None:
    """Count this request against client_key; 429 once it passes `limit` a minute."""
    limit = settings.rate_limit_per_minute if limit is None else limit
    now = time.monotonic()
    with _hits_lock:
        q = _recent(client_key, now)
        if len(q) >= limit:
            raise _too_many()
        q.append(now)


def require_under_limit(client_key: str, limit: int) -> None:
    """429 if client_key already has `limit` hits this minute. Records nothing."""
    now = time.monotonic()
    with _hits_lock:
        q = _recent(client_key, now)
        over = len(q) >= limit
        if not q:
            del _hits[client_key]
    if over:
        raise _too_many()


def record_hit(client_key: str) -> None:
    with _hits_lock:
        _hits[client_key].append(time.monotonic())


analysis_slots = threading.BoundedSemaphore(settings.max_concurrent_analyses)

# Every waiting upload holds one of the server's ~40 worker threads, which sign-in,
# reports and the vault share. Capping the queue keeps threads free for them.
_queued = 0
_queued_lock = threading.Lock()


def acquire_analysis_slot(timeout: float = 60) -> bool:
    """Wait for an analysis slot. False if the queue is full or the wait timed out."""
    global _queued
    with _queued_lock:
        if _queued >= settings.max_queued_analyses:
            return False
        _queued += 1
    try:
        return analysis_slots.acquire(timeout=timeout)
    finally:
        with _queued_lock:
            _queued -= 1
