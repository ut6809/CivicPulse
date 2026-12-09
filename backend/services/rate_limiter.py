"""Thread-safe in-memory sliding-window rate limiter with trusted-proxy IP resolution."""

from collections import defaultdict, deque
import ipaddress
import threading
import time
from typing import Deque, Dict, List, Tuple

from fastapi import HTTPException, Request, status

from backend.config import get_settings


class SlidingWindowRateLimiter:
    """Bounded per-key sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        """Clear all tracked rate-limit buckets (useful in isolated tests)."""
        with self._lock:
            self._buckets.clear()

    def check(self, scope: str, key: str, max_requests: int, window_seconds: int) -> None:
        """Record a request timestamp and raise HTTP 429 if limit is exceeded."""
        now = time.monotonic()
        cutoff = now - max(1, window_seconds)
        bucket_key = (scope, key)

        with self._lock:
            bucket = self._buckets[bucket_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded for {scope}. Please retry in {retry_after}s.",
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)


_rate_limiter = SlidingWindowRateLimiter()


def get_rate_limiter() -> SlidingWindowRateLimiter:
    return _rate_limiter


def _is_trusted_proxy(peer_ip: str, trusted_proxies: List[str]) -> bool:
    """Check whether peer_ip matches an explicitly configured trusted proxy IP or CIDR."""
    if not peer_ip or not trusted_proxies:
        return False
    try:
        addr = ipaddress.ip_address(peer_ip)
    except ValueError:
        return peer_ip in trusted_proxies

    for entry in trusted_proxies:
        try:
            if "/" in entry:
                if addr in ipaddress.ip_network(entry, strict=False):
                    return True
            elif addr == ipaddress.ip_address(entry):
                return True
        except ValueError:
            if peer_ip == entry:
                return True
    return False


def extract_client_ip(request: Request) -> str:
    """Resolve client IP from socket peer, trusting X-Forwarded-For only from configured proxies."""
    peer_ip = request.client.host if request.client else "unknown"
    trusted = get_settings().trusted_proxies
    if _is_trusted_proxy(peer_ip, trusted):
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            # Take the right-most untrusted hop or client-supplied hop from trusted proxy
            hops = [h.strip() for h in forwarded.split(",") if h.strip()]
            for hop in reversed(hops):
                if not _is_trusted_proxy(hop, trusted):
                    return hop
            if hops:
                return hops[0]
    return peer_ip
