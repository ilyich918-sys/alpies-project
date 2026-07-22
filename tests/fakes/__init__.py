"""
Fake implementations of domain interfaces for testing.

These fakes provide in-memory implementations that are:
- Fast (no I/O)
- Deterministic (no external dependencies)
- Easy to inspect and control in tests

Usage:
    from tests.fakes import FakeQueue, FakeStorage, FakeCache

    # In test
    queue = FakeQueue()
    job_id = await queue.enqueue("task", arg=123)
    queue.mark_as_finished(job_id, result="done")

    # With DI container
    container = Container()
    container.queue.override(providers.Singleton(FakeQueue))
"""

from tests.fakes.fake_cache import FakeCache
from tests.fakes.fake_queue import FakeQueue
from tests.fakes.fake_storage import FakeStorage

__all__ = [
    "FakeCache",
    "FakeQueue",
    "FakeStorage",
]
