"""Thread-safe LRU cache with TTL support for SentinelOS."""
from __future__ import annotations
import threading
import time
from collections import OrderedDict
from typing import Any, Optional
from core.logging.logger import get_logger
log = get_logger(__name__)

class SentinelCache:
    """In-memory LRU cache with automatic TTL expiry."""

    def __init__(self, max_size: int = 512) -> None:
        """Initialise cache.

        Args:
            max_size: Maximum number of entries.
        """
        self._cache: OrderedDict = OrderedDict()
        self._ttls: dict = {}
        self._lock = threading.Lock()
        self._max = max_size

    def get(self, key: str) -> Optional[Any]:
        """Retrieve a cached value.

        Args:
            key: Cache key.

        Returns:
            Cached value or None if expired/missing.
        """
        with self._lock:
            if key not in self._cache:
                return None
            if self._ttls.get(key, float("inf")) < time.time():
                del self._cache[key]
                del self._ttls[key]
                return None
            self._cache.move_to_end(key)
            return self._cache[key]

    def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        """Store a value with TTL.

        Args:
            key: Cache key.
            value: Value to store.
            ttl_seconds: Time-to-live in seconds.
        """
        with self._lock:
            self._cache[key] = value
            self._ttls[key] = time.time() + ttl_seconds
            self._cache.move_to_end(key)
            if len(self._cache) > self._max:
                oldest = next(iter(self._cache))
                del self._cache[oldest]
                self._ttls.pop(oldest, None)

    def invalidate(self, key: str) -> None:
        """Remove a cache entry.

        Args:
            key: Cache key to remove.
        """
        with self._lock:
            self._cache.pop(key, None)
            self._ttls.pop(key, None)

    def clear(self) -> None:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()
            self._ttls.clear()
