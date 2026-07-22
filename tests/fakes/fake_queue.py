"""
Fake implementation of IQueue for testing.

This provides an in-memory queue that can be used in tests
without requiring actual Redis or RQ infrastructure.
"""

import uuid
from typing import Any, Optional
from datetime import datetime

from src.domain.interfaces import IQueue, JobStatus


class FakeQueue(IQueue):
    """
    In-memory fake queue for testing.

    Features:
    - Stores jobs in memory
    - Supports all IQueue operations
    - Can simulate job failures
    - Fast and deterministic

    Example:
        queue = FakeQueue()
        job_id = await queue.enqueue("task", arg=123)
        status = await queue.get_status(job_id)
        assert status == JobStatus.QUEUED
    """

    def __init__(self):
        """Initialize fake queue with empty storage."""
        self.jobs: dict[str, dict] = {}
        self.queues: dict[str, list[str]] = {"default": []}

    async def enqueue(
        self,
        func: str,
        *args: Any,
        job_id: Optional[str] = None,
        timeout: Optional[int] = None,
        **kwargs: Any
    ) -> str:
        """
        Enqueue a task.

        Args:
            func: Function path
            *args: Positional arguments
            job_id: Optional job ID
            timeout: Optional timeout
            **kwargs: Keyword arguments

        Returns:
            Job ID
        """
        if job_id is None:
            job_id = str(uuid.uuid4())

        self.jobs[job_id] = {
            "id": job_id,
            "func": func,
            "args": args,
            "kwargs": kwargs,
            "timeout": timeout,
            "status": JobStatus.QUEUED,
            "result": None,
            "error": None,
            "created_at": datetime.utcnow(),
            "started_at": None,
            "finished_at": None,
        }

        # Add to queue
        queue_name = kwargs.get("queue", "default")
        if queue_name not in self.queues:
            self.queues[queue_name] = []
        self.queues[queue_name].append(job_id)

        return job_id

    async def get_status(self, job_id: str) -> JobStatus:
        """
        Get job status.

        Args:
            job_id: Job ID

        Returns:
            Job status

        Raises:
            ValueError: If job not found
        """
        if job_id not in self.jobs:
            raise ValueError(f"Job {job_id} not found")

        return self.jobs[job_id]["status"]

    async def get_result(self, job_id: str) -> Any:
        """
        Get job result.

        Args:
            job_id: Job ID

        Returns:
            Job result

        Raises:
            ValueError: If job not found or not completed
        """
        if job_id not in self.jobs:
            raise ValueError(f"Job {job_id} not found")

        job = self.jobs[job_id]
        if job["status"] != JobStatus.FINISHED:
            raise ValueError(f"Job {job_id} not finished (status: {job['status']})")

        return job["result"]

    async def cancel(self, job_id: str) -> bool:
        """
        Cancel a job.

        Args:
            job_id: Job ID

        Returns:
            True if canceled, False if already completed/failed
        """
        if job_id not in self.jobs:
            return False

        job = self.jobs[job_id]
        if job["status"] in (JobStatus.FINISHED, JobStatus.FAILED, JobStatus.CANCELED):
            return False

        job["status"] = JobStatus.CANCELED
        job["finished_at"] = datetime.utcnow()
        return True

    async def get_queue_size(self, queue_name: str = "default") -> int:
        """
        Get queue size.

        Args:
            queue_name: Queue name

        Returns:
            Number of jobs in queue
        """
        if queue_name not in self.queues:
            return 0

        return len(self.queues[queue_name])

    # ===== Test Helper Methods =====

    def mark_as_started(self, job_id: str) -> None:
        """Mark job as started (test helper)."""
        if job_id in self.jobs:
            self.jobs[job_id]["status"] = JobStatus.STARTED
            self.jobs[job_id]["started_at"] = datetime.utcnow()

    def mark_as_finished(self, job_id: str, result: Any = None) -> None:
        """Mark job as finished (test helper)."""
        if job_id in self.jobs:
            self.jobs[job_id]["status"] = JobStatus.FINISHED
            self.jobs[job_id]["result"] = result
            self.jobs[job_id]["finished_at"] = datetime.utcnow()

    def mark_as_failed(self, job_id: str, error: str = "Test error") -> None:
        """Mark job as failed (test helper)."""
        if job_id in self.jobs:
            self.jobs[job_id]["status"] = JobStatus.FAILED
            self.jobs[job_id]["error"] = error
            self.jobs[job_id]["finished_at"] = datetime.utcnow()

    def clear(self) -> None:
        """Clear all jobs (test helper)."""
        self.jobs.clear()
        self.queues = {"default": []}

    def get_all_jobs(self) -> list[dict]:
        """Get all jobs (test helper)."""
        return list(self.jobs.values())

    def get_job(self, job_id: str) -> Optional[dict]:
        """Get job details (test helper)."""
        return self.jobs.get(job_id)
