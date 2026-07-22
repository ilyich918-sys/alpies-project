"""
Fake implementation of IStorage for testing.

This provides an in-memory storage that can be used in tests
without requiring actual S3/MinIO infrastructure.
"""

import io
from pathlib import Path
from typing import BinaryIO, Optional
from datetime import datetime
import hashlib

from src.domain.interfaces import IStorage


class FakeStorage(IStorage):
    """
    In-memory fake storage for testing.

    Features:
    - Stores files in memory (dict)
    - Supports all IStorage operations
    - Fast and deterministic
    - No actual file I/O

    Example:
        storage = FakeStorage()
        await storage.upload_file(Path("test.txt"), "bucket", "key")
        assert await storage.exists("bucket", "key")
    """

    def __init__(self):
        """Initialize fake storage with empty storage."""
        # Storage: {bucket: {object_name: {data, metadata}}}
        self.storage: dict[str, dict[str, dict]] = {}

    async def upload_file(
        self,
        file_path: Path,
        bucket: str,
        object_name: Optional[str] = None,
        content_type: Optional[str] = None
    ) -> str:
        """Upload a file."""
        if object_name is None:
            object_name = file_path.name

        # Read file
        with open(file_path, "rb") as f:
            data = f.read()

        # Store
        if bucket not in self.storage:
            self.storage[bucket] = {}

        self.storage[bucket][object_name] = {
            "data": data,
            "size": len(data),
            "content_type": content_type or "application/octet-stream",
            "last_modified": datetime.utcnow(),
            "etag": self._compute_etag(data),
        }

        return object_name

    async def upload_fileobj(
        self,
        file_obj: BinaryIO,
        bucket: str,
        object_name: str,
        content_type: Optional[str] = None
    ) -> str:
        """Upload a file-like object."""
        data = file_obj.read()

        if bucket not in self.storage:
            self.storage[bucket] = {}

        self.storage[bucket][object_name] = {
            "data": data,
            "size": len(data),
            "content_type": content_type or "application/octet-stream",
            "last_modified": datetime.utcnow(),
            "etag": self._compute_etag(data),
        }

        return object_name

    async def download_file(
        self,
        bucket: str,
        object_name: str,
        destination: Path
    ) -> Path:
        """Download a file."""
        if not await self.exists(bucket, object_name):
            raise FileNotFoundError(f"Object {bucket}/{object_name} not found")

        data = self.storage[bucket][object_name]["data"]

        # Write to file
        destination.parent.mkdir(parents=True, exist_ok=True)
        with open(destination, "wb") as f:
            f.write(data)

        return destination

    async def download_fileobj(
        self,
        bucket: str,
        object_name: str,
        file_obj: BinaryIO
    ) -> None:
        """Download file to a file-like object."""
        if not await self.exists(bucket, object_name):
            raise FileNotFoundError(f"Object {bucket}/{object_name} not found")

        data = self.storage[bucket][object_name]["data"]
        file_obj.write(data)

    async def get_url(
        self,
        bucket: str,
        object_name: str,
        expires_in: int = 3600
    ) -> str:
        """Get presigned URL."""
        if not await self.exists(bucket, object_name):
            raise FileNotFoundError(f"Object {bucket}/{object_name} not found")

        # Return fake URL
        return f"http://fake-storage/{bucket}/{object_name}?expires={expires_in}"

    async def delete(
        self,
        bucket: str,
        object_name: str
    ) -> bool:
        """Delete an object."""
        if bucket not in self.storage:
            return False

        if object_name not in self.storage[bucket]:
            return False

        del self.storage[bucket][object_name]
        return True

    async def exists(
        self,
        bucket: str,
        object_name: str
    ) -> bool:
        """Check if object exists."""
        return bucket in self.storage and object_name in self.storage[bucket]

    async def list_objects(
        self,
        bucket: str,
        prefix: Optional[str] = None,
        max_keys: int = 1000
    ) -> list[dict]:
        """List objects in bucket."""
        if bucket not in self.storage:
            return []

        objects = []
        for object_name, metadata in self.storage[bucket].items():
            if prefix and not object_name.startswith(prefix):
                continue

            objects.append({
                "key": object_name,
                "size": metadata["size"],
                "last_modified": metadata["last_modified"],
                "etag": metadata["etag"],
            })

            if len(objects) >= max_keys:
                break

        return objects

    async def get_metadata(
        self,
        bucket: str,
        object_name: str
    ) -> dict:
        """Get object metadata."""
        if not await self.exists(bucket, object_name):
            raise FileNotFoundError(f"Object {bucket}/{object_name} not found")

        metadata = self.storage[bucket][object_name]
        return {
            "size": metadata["size"],
            "last_modified": metadata["last_modified"],
            "content_type": metadata["content_type"],
            "etag": metadata["etag"],
        }

    # ===== Test Helper Methods =====

    def _compute_etag(self, data: bytes) -> str:
        """Compute ETag for data."""
        return hashlib.md5(data).hexdigest()

    def clear(self, bucket: Optional[str] = None) -> None:
        """Clear storage (test helper)."""
        if bucket:
            if bucket in self.storage:
                self.storage[bucket] = {}
        else:
            self.storage.clear()

    def get_all_buckets(self) -> list[str]:
        """Get all bucket names (test helper)."""
        return list(self.storage.keys())

    def get_data(self, bucket: str, object_name: str) -> Optional[bytes]:
        """Get raw data for an object (test helper)."""
        if not self.storage.get(bucket, {}).get(object_name):
            return None
        return self.storage[bucket][object_name]["data"]
