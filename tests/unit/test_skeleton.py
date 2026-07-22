"""Skeleton sanity test — replace with real tests."""


def test_shared_imports():
    from src.shared import config, exceptions  # noqa: F401
    from src.shared.log_config import get_logger

    assert get_logger(__name__) is not None
