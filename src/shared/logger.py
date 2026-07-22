"""
Unified logging system based on loguru.

Provides:
- Automatic log rotation (by time and size)
- Moscow timezone
- Separate error logs with full tracebacks
- Separate generation logs (for quick analysis)
- Module-level filtering via LOG_LEVEL_<MODULE> env vars
- Hot-reload config via .logging.yaml (без рестарта контейнеров)
- Color output support
- Backward compatible API with old logger

Log files:
- {date}.log          — main log (global LOG_LEVEL)
- errors_{date}.log   — only ERROR+ with tracebacks
- generation_{date}.log — only generator/worker logs (DEBUG level)

Hot-reload конфигурации:
    Создайте src/.logging.yaml — файл перечитывается каждые 60 секунд.
    Приоритет: ENV vars > .logging.yaml > глобальный LOG_LEVEL.
"""

import inspect
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from loguru import logger

# Constants
DEFAULT_LOG_LEVEL = "DEBUG"
DEFAULT_LOG_DAYS = 7
DEFAULT_TIMEZONE = "Europe/Moscow"
DEFAULT_MAX_BYTES = "10 MB"

# Module prefixes that go to generation log
_GENERATION_MODULES = (
    "src.domain.generator",
    "src.app.workers.gen_statement",
    "src.app.workers.analyze_statement",
    "src.domain.parser",
)

# Global state
_configured = False

# ── Hot-reload YAML config (cached, TTL 60s) ────────────────────────────
_yaml_cache: Optional[Dict[str, Any]] = None
_yaml_cache_time: float = 0.0
_YAML_CACHE_TTL: float = float(os.getenv("LOG_YAML_CACHE_TTL", "60"))

# Paths to check for .logging.yaml (Docker → local src → project root)
_YAML_CONFIG_PATHS = (
    Path("/app/src/.logging.yaml"),
    Path("/app/.logging.yaml"),
)


def _resolve_yaml_paths() -> tuple:
    """Resolve YAML config paths including CWD-based (lazy, called once)."""
    cwd = Path.cwd()
    return _YAML_CONFIG_PATHS + (
        cwd / "src" / ".logging.yaml",
        cwd / ".logging.yaml",
    )


def _get_yaml_config_cached() -> Optional[Dict[str, Any]]:
    """
    Read .logging.yaml with TTL-based cache for hot-reload without container restart.

    File is re-read every LOG_YAML_CACHE_TTL seconds (default 60).
    Returns parsed YAML dict or None if file not found.
    """
    global _yaml_cache, _yaml_cache_time

    now = time.monotonic()
    if now - _yaml_cache_time < _YAML_CACHE_TTL:
        return _yaml_cache

    _yaml_cache_time = now

    for config_path in _resolve_yaml_paths():
        if config_path.exists():
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    _yaml_cache = yaml.safe_load(f)
                    return _yaml_cache
            except Exception:
                pass

    _yaml_cache = None
    return None


def _get_logs_dir() -> Path:
    """Get logs directory (Docker or local)."""
    base_dir = Path("/app/src") if Path("/app/src").exists() else Path.cwd() / "src"
    logs_dir = base_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    # Pre-touch today's log files: loguru's rotation handler calls
    # os.stat()/os.getxattr() on the target file before first write and
    # crashes with FileNotFoundError if the file doesn't exist yet.
    today = datetime.now().strftime("%Y-%m-%d")
    for prefix in ("", "errors_", "generation_"):
        try:
            (logs_dir / f"{prefix}{today}.log").touch(exist_ok=True)
        except OSError:
            pass
    return logs_dir


def _get_module_env_level(module_name: str) -> Optional[str]:
    """Check if module has a specific log level override.

    Priority (highest → lowest):
    1. LOG_LEVEL_<MODULE> env var
    2. .logging.yaml config file (hot-reloadable, cached 60s)

    Hierarchy walk for both sources:
    src.domain.generator.payments.incoming → checks:
      DOMAIN_GENERATOR_PAYMENTS_INCOMING → ... → DOMAIN_GENERATOR → DOMAIN
    """
    clean = re.sub(r"^src\.", "", module_name)
    parts = clean.split(".")

    # 1. ENV vars (highest priority)
    for i in range(len(parts), 0, -1):
        env_key = "LOG_LEVEL_" + "_".join(parts[:i]).upper()
        val = os.environ.get(env_key)
        if val:
            return val.upper()

    # 2. YAML config (hot-reload without restart)
    config = _get_yaml_config_cached()
    if config and "modules" in config.get("levels", {}):
        modules_config = config["levels"]["modules"]
        for i in range(len(parts), 0, -1):
            key = ".".join(parts[:i])
            if key in modules_config:
                return str(modules_config[key]).upper()

    return None


def _module_filter(global_level: str):
    """Create a filter function that respects per-module LOG_LEVEL_<MODULE> env vars.

    If LOG_LEVEL_GENERATOR=DEBUG is set, messages from src.domain.generator.*
    will pass even if global LOG_LEVEL=WARNING.
    """
    level_numbers = {
        "TRACE": 5, "DEBUG": 10, "INFO": 20,
        "SUCCESS": 25, "WARNING": 30, "ERROR": 40, "CRITICAL": 50,
    }
    global_num = level_numbers.get(global_level.upper(), 20)

    def _filter(record: dict) -> bool:
        record_level = record["level"].no

        # Check if module has specific level override
        module = record.get("extra", {}).get("module", "") or record["name"] or ""
        module_level = _get_module_env_level(module)

        if module_level:
            threshold = level_numbers.get(module_level, global_num)
        else:
            threshold = global_num

        return record_level >= threshold

    return _filter


def _generation_filter(record: dict) -> bool:
    """Filter: only generation-related modules, DEBUG+."""
    module = record.get("extra", {}).get("module", "") or record["name"] or ""
    return any(module.startswith(prefix) for prefix in _GENERATION_MODULES)


def _configure_logger() -> None:
    """Configure loguru logger with rotation, module filtering, and separate logs."""
    global _configured
    if _configured:
        return

    logs_dir = _get_logs_dir()
    global_level = os.getenv("LOG_LEVEL", DEFAULT_LOG_LEVEL).upper()

    # Remove default handler
    logger.remove()

    # Determine if we should use colors
    use_colors = (
        os.getenv("LOG_RICH", "").lower() in ("1", "true", "yes") or sys.stderr.isatty()
    )

    fmt_console = (
        "<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    fmt_file = "[{time:HH:mm:ss}] [{level}] [{name}:{line}] {message}"

    # ── Console handler (with module-level filtering) ────────────────────
    logger.add(
        sys.stderr,
        format=fmt_console,
        level=0,  # Accept all, filtering done by _module_filter
        filter=_module_filter(global_level),
        colorize=use_colors,
        enqueue=True,
    )

    # Каждый sink имеет свой потолок (size-rotation + compression + retention).
    # Суммарно logs/ ограничен ~1 ГБ: main 200 MB + errors 50 MB + generation 750 MB.
    _MAIN_ROTATION = os.getenv("LOG_MAIN_ROTATION", "100 MB")
    _MAIN_RETENTION = int(os.getenv("LOG_MAIN_RETENTION", "2"))
    _ERRORS_ROTATION = os.getenv("LOG_ERRORS_ROTATION", "25 MB")
    _ERRORS_RETENTION = int(os.getenv("LOG_ERRORS_RETENTION", "2"))
    _GEN_ROTATION = os.getenv("LOG_GEN_ROTATION", "250 MB")
    _GEN_RETENTION = int(os.getenv("LOG_GEN_RETENTION", "3"))

    # ── Main log file (with module-level filtering) ──────────────────────
    logger.add(
        logs_dir / "{time:YYYY-MM-DD}.log",
        format=fmt_file,
        level=0,
        filter=_module_filter(global_level),
        rotation=_MAIN_ROTATION,
        retention=_MAIN_RETENTION,
        compression="zip",
        encoding="utf-8",
        enqueue=True,
    )

    # ── Error log file (only ERROR+ with tracebacks) ─────────────────────
    logger.add(
        logs_dir / "errors_{time:YYYY-MM-DD}.log",
        format=fmt_file,
        level="ERROR",
        rotation=_ERRORS_ROTATION,
        retention=_ERRORS_RETENTION,
        compression="zip",
        encoding="utf-8",
        backtrace=True,
        diagnose=True,
        enqueue=True,
    )

    # ── Generation log file (DEBUG for generator/parser/workers) ─────────
    logger.add(
        logs_dir / "generation_{time:YYYY-MM-DD}.log",
        format=fmt_file,
        level="DEBUG",
        filter=_generation_filter,
        rotation=_GEN_ROTATION,
        retention=_GEN_RETENTION,
        compression="zip",
        encoding="utf-8",
        enqueue=True,
    )

    _configured = True


def get_named_logger(
    name: Optional[str] = None,
    level: Optional[str] = None,
    mode: Optional[str] = None,
    cleanup_days: Optional[int] = None,
    use_rich: Optional[bool] = None,
) -> Any:
    """
    Get a named logger instance.

    Args:
        name: Logger name (auto-detected from caller if None)
        level: Log level (not used, kept for backward compatibility)
        mode: Mode (not used, kept for backward compatibility)
        cleanup_days: Days to keep logs (not used, kept for backward compatibility)
        use_rich: Use rich formatting (not used, kept for backward compatibility)

    Returns:
        Logger instance bound to the specified name
    """
    # Auto-detect name from caller
    if name is None:
        frame = inspect.stack()[1]
        module = inspect.getmodule(frame[0])
        name = Path(module.__file__).stem if module and module.__file__ else "__main__"

    # Ensure logger is configured
    _configure_logger()

    # Return logger bound to this name
    return logger.bind(name=name)


def setup_logger(level: str = "DEBUG", mode: str = "all", cleanup_days: int = 3, use_rich: Optional[bool] = None) -> None:
    """
    Global logger setup (backward compatibility).

    In loguru-based implementation, this just ensures logger is configured.
    """
    _configure_logger()


# Patch logger with exception() method for backward compatibility
def _exception_wrapper(self: Any, msg: str, *args: Any, **kwargs: Any) -> None:
    """
    Log exception with short message to console and full traceback to error log.

    This mimics the old logger behavior:
    - Short message with "см. errors.log" to console
    - Full traceback to errors.log
    """
    # Short message to console/main log
    self.opt(depth=1).error(f"❗ {msg} — см. errors.log", *args, **kwargs)

    # Full traceback to error log (will be caught by ERROR-level handler)
    # The exception info is already in the context if called during exception
    self.opt(exception=True, depth=1).error(f"{msg}", *args, **kwargs)


# Add custom exception method to logger
logger.exception = lambda msg, *args, **kwargs: _exception_wrapper(  # type: ignore[method-assign]
    logger, msg, *args, **kwargs
)
