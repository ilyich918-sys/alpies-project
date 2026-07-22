"""
Fake implementation of ICache for testing.

This provides an in-memory cache that can be used in tests
without requiring actual Redis infrastructure.
"""

import time
import fnmatch
from typing import Any, Optional

from src.domain.interfaces import ICache


class FakeCache(ICache):
    """
    In-memory fake cache for testing.

    Features:
    - Stores values in memory (dict)
    - Supports TTL expiration
    - Pattern matching for clear()
    - Fast and deterministic

    Example:
        cache = FakeCache()
        await cache.set("key", "value", ttl=60)
        assert await cache.get("key") == "value"
    """

    def __init__(self):
        """Initialize fake cache with empty storage."""
        # Storage: {key: {"value": value, "expires_at": timestamp}}
        self.storage: dict[str, dict] = {}

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        if key not in self.storage:
            return None

        entry = self.storage[key]

        # Check expiration
        if entry["expires_at"] is not None and time.time() > entry["expires_at"]:
            del self.storage[key]
            return None

        return entry["value"]

    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None
    ) -> bool:
        """Set value in cache."""
        expires_at = None
        if ttl is not None:
            expires_at = time.time() + ttl

        self.storage[key] = {
            "value": value,
            "expires_at": expires_at,
        }

        return True

    async def delete(self, key: str) -> bool:
        """Delete value from cache."""
        if key not in self.storage:
            return False

        del self.storage[key]
        return True

    async def exists(self, key: str) -> bool:
        """Check if key exists (not expired)."""
        value = await self.get(key)
        return value is not None

    async def clear(self, pattern: Optional[str] = None) -> int:
        """Clear cache entries."""
        if pattern is None:
            # Clear all
            count = len(self.storage)
            self.storage.clear()
            return count

        # Clear by pattern
        keys_to_delete = [
            key for key in self.storage.keys()
            if fnmatch.fnmatch(key, pattern)
        ]

        for key in keys_to_delete:
            del self.storage[key]

        return len(keys_to_delete)

    async def get_many(self, keys: list[str]) -> dict[str, Any]:
        """Get multiple values from cache."""
        result = {}
        for key in keys:
            value = await self.get(key)
            if value is not None:
                result[key] = value
        return result

    async def set_many(
        self,
        items: dict[str, Any],
        ttl: Optional[int] = None
    ) -> bool:
        """Set multiple values in cache."""
        for key, value in items.items():
            await self.set(key, value, ttl=ttl)
        return True

    async def incr(self, key: str, amount: int = 1) -> int:
        """Increment numeric value."""
        value = await self.get(key)

        if value is None:
            new_value = amount
        else:
            if not isinstance(value, (int, float)):
                raise ValueError(f"Cannot increment non-numeric value: {type(value)}")
            new_value = value + amount

        await self.set(key, new_value)
        return new_value

    async def expire(self, key: str, ttl: int) -> bool:
        """Set/update expiration time for a key."""
        if key not in self.storage:
            return False

        self.storage[key]["expires_at"] = time.time() + ttl
        return True

    async def ttl(self, key: str) -> Optional[int]:
        """Get remaining time-to-live for a key."""
        if key not in self.storage:
            return -1

        entry = self.storage[key]
        if entry["expires_at"] is None:
            return None

        remaining = int(entry["expires_at"] - time.time())
        return max(0, remaining)

    # ===== Test Helper Methods =====

    def clear_all(self) -> None:
        """Clear all cache entries (test helper)."""
        self.storage.clear()

    def get_all_keys(self) -> list[str]:
        """Get all keys (test helper)."""
        return list(self.storage.keys())

    def size(self) -> int:
        """Get number of entries (test helper)."""
        return len(self.storage)
