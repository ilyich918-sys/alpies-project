"""
Продвинутая конфигурация логирования с управлением уровнями по модулям.

Возможности:
- Настройка уровня логирования для каждого модуля через переменные окружения
- Динамическое изменение уровней в runtime
- Иерархическая конфигурация (например, src.domain.* применяется ко всем модулям domain)
- Простое включение/выключение для отладки конкретных компонентов

Переменные окружения:
    LOG_LEVEL - Глобальный уровень логирования (по умолчанию: INFO для prod, DEBUG для dev)
    LOG_LEVEL_<МОДУЛЬ> - Уровень для конкретного модуля (например, LOG_LEVEL_GENERATOR=DEBUG)

    Примеры:
        LOG_LEVEL=INFO                          # Все модули на уровне INFO
        LOG_LEVEL_GENERATOR=DEBUG               # domain.generator.* на уровне DEBUG
        LOG_LEVEL_PARSER=WARNING                # domain.parser.* на уровне WARNING
        LOG_LEVEL_WORKERS_GEN_STATEMENT=TRACE   # app.workers.gen_statement.* на уровне TRACE

Использование:
    # В вашем модуле
    from src.shared.log_config import get_logger

    logger = get_logger(__name__)  # Автоматически учитывает LOG_LEVEL_<МОДУЛЬ>
    logger.debug(f"Это сообщение учитывает настройку LOG_LEVEL_<МОДУЛЬ>")

Конфигурационный файл (опционально):
    Создайте .logging.yaml в корне проекта:

    levels:
      default: INFO
      modules:
        generator: DEBUG
        parser: WARNING
        workers.gen_statement: TRACE
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from loguru import logger

# Кеш для маппинга имён модулей в переменные окружения
# Конвертирует src.domain.generator -> GENERATOR, src.app.workers.gen_statement -> WORKERS_GEN_STATEMENT
_MODULE_ENV_CACHE: Dict[str, str] = {}


def _module_to_env_name(module_name: str) -> str:
    """
    Конвертировать имя модуля в имя переменной окружения.

    Примеры:
        src.domain.generator -> GENERATOR
        src.app.workers.gen_statement -> WORKERS_GEN_STATEMENT
        src.infrastructure.db.repositories -> INFRASTRUCTURE_DB_REPOSITORIES

    Args:
        module_name: Имя Python модуля (например, "src.domain.generator")

    Returns:
        Суффикс переменной окружения (например, "GENERATOR")
    """
    if module_name in _MODULE_ENV_CACHE:
        return _MODULE_ENV_CACHE[module_name]

    # Убираем префикс src. если присутствует
    clean_name = re.sub(r"^src\.", "", module_name)

    # Конвертируем точки в подчёркивания и в верхний регистр
    env_name = clean_name.replace(".", "_").upper()

    _MODULE_ENV_CACHE[module_name] = env_name
    return env_name


def _load_config_file() -> Optional[Dict[str, Any]]:
    """
    Загрузить конфигурацию логирования из .logging.yaml.

    Использует кешированный reader из logger.py (TTL 60s) для hot-reload
    без рестарта контейнеров. Проверяет пути:
    - /app/src/.logging.yaml (Docker volume)
    - src/.logging.yaml (локально)
    - .logging.yaml (корень проекта, backward compat)

    Returns:
        Dict с конфигурацией или None если файл не существует
    """
    try:
        from src.shared.logger import _get_yaml_config_cached
        return _get_yaml_config_cached()
    except ImportError:
        pass

    # Fallback: прямое чтение
    for base in (Path("/app/src"), Path.cwd() / "src", Path.cwd()):
        config_path = base / ".logging.yaml"
        if config_path.exists():
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    return yaml.safe_load(f)
            except Exception as e:
                logger.warning(f"Не удалось загрузить .logging.yaml: {e}")
                return None

    return None


def _get_module_level(module_name: str, config: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """
    Получить уровень логирования для конкретного модуля.

    Приоритет (от высшего к низшему):
    1. Переменная окружения LOG_LEVEL_<МОДУЛЬ>
    2. Конфигурационный файл .logging.yaml
    3. Иерархический родительский модуль (например, src.domain для src.domain.generator)
    4. Глобальный LOG_LEVEL

    Args:
        module_name: Имя Python модуля
        config: Опциональный предзагруженный config dict

    Returns:
        Строка с уровнем логирования или None для использования по умолчанию
    """
    # 1. Проверяем переменную окружения для точного совпадения
    env_name = _module_to_env_name(module_name)
    env_var = f"LOG_LEVEL_{env_name}"
    if env_var in os.environ:
        return os.environ[env_var].upper()

    # 2. Проверяем конфигурационный файл
    if config is None:
        config = _load_config_file()

    if config and "modules" in config.get("levels", {}):
        # Сначала пробуем точное совпадение
        clean_name = re.sub(r"^src\.", "", module_name)
        modules_config = config["levels"]["modules"]

        if clean_name in modules_config:
            return modules_config[clean_name].upper()

        # Пробуем иерархическое совпадение (например, "domain" подходит для "domain.generator")
        parts = clean_name.split(".")
        for i in range(len(parts), 0, -1):
            parent = ".".join(parts[:i])
            if parent in modules_config:
                return modules_config[parent].upper()

    # 3. Проверяем иерархические переменные окружения
    parts = module_name.split(".")
    for i in range(len(parts) - 1, 0, -1):
        parent_module = ".".join(parts[:i])
        parent_env = _module_to_env_name(parent_module)
        parent_var = f"LOG_LEVEL_{parent_env}"
        if parent_var in os.environ:
            return os.environ[parent_var].upper()

    # 4. Возвращаем None для использования глобального значения по умолчанию
    return None


def get_logger(module_name: str) -> Any:
    """
    Получить экземпляр логгера с конфигурацией для конкретного модуля.

    Это главная точка входа для получения логгеров с поддержкой уровней по модулям.

    Args:
        module_name: Имя модуля (обычно __name__)

    Returns:
        Экземпляр логгера, настроенный для модуля

    Пример:
        ```python
        from src.shared.log_config import get_logger

        logger = get_logger(__name__)
        logger.debug(f"Дебаг сообщение для модуля")
        ```
    """
    # Убеждаемся что базовый логгер настроен
    from src.shared.logger import _configure_logger
    _configure_logger()

    # Получаем уровень для модуля
    module_level = _get_module_level(module_name)

    # Создаём логгер привязанный к модулю
    module_logger = logger.bind(module=module_name)

    # Модульная фильтрация реализована через _module_filter в logger.py.
    # Каждый handler проверяет LOG_LEVEL_<MODULE> через record["extra"]["module"].
    if module_level:
        module_logger = module_logger.bind(expected_level=module_level)

    return module_logger


def set_module_level(module_name: str, level: str) -> None:
    """
    Динамически установить уровень логирования для модуля в runtime.

    Это полезно для отладки - вы можете включить подробное логирование для конкретных
    модулей без перезапуска приложения.

    Args:
        module_name: Имя модуля (например, "src.domain.generator")
        level: Уровень логирования (DEBUG, INFO, WARNING, ERROR)

    Пример:
        ```python
        from src.shared.log_config import set_module_level

        # Включить debug логирование для генератора
        set_module_level("src.domain.generator", "DEBUG")

        # Отключить подробное логирование для парсера
        set_module_level("src.domain.parser", "WARNING")
        ```
    """
    env_name = _module_to_env_name(module_name)
    os.environ[f"LOG_LEVEL_{env_name}"] = level.upper()
    logger.info(f"Установлен уровень логирования для {module_name} = {level.upper()}")


def get_current_levels() -> Dict[str, str]:
    """
    Получить текущие уровни логирования для всех настроенных модулей.

    Returns:
        Dict, маппящий имена модулей на их уровни логирования

    Пример:
        ```python
        from src.shared.log_config import get_current_levels

        levels = get_current_levels()
        logger.info(f"Текущие уровни: {levels}")
        # {'generator': 'DEBUG', 'parser': 'WARNING', 'default': 'INFO'}
        ```
    """
    levels = {}

    # Получаем уровень по умолчанию
    levels["default"] = os.getenv("LOG_LEVEL", "INFO").upper()

    # Получаем уровни для конкретных модулей из окружения
    for key, value in os.environ.items():
        if key.startswith("LOG_LEVEL_") and key != "LOG_LEVEL":
            module_suffix = key[len("LOG_LEVEL_"):]
            # Конвертируем обратно в имя модуля (приблизительно)
            module_name = module_suffix.lower().replace("_", ".")
            levels[module_name] = value.upper()

    # Получаем уровни из конфигурационного файла
    config = _load_config_file()
    if config and "modules" in config.get("levels", {}):
        for module, level in config["levels"]["modules"].items():
            if module not in levels:
                levels[module] = level.upper()

    return levels


def reset_module_level(module_name: str) -> None:
    """
    Сбросить уровень логирования модуля к значению по умолчанию (удалить переопределение).

    Args:
        module_name: Имя модуля для сброса

    Пример:
        ```python
        from src.shared.log_config import reset_module_level

        reset_module_level("src.domain.generator")
        ```
    """
    env_name = _module_to_env_name(module_name)
    env_var = f"LOG_LEVEL_{env_name}"
    if env_var in os.environ:
        del os.environ[env_var]
        logger.info(f"Сброшен уровень логирования для {module_name} на значение по умолчанию")


# Удобные функции для частых сценариев отладки

def enable_debug_all() -> None:
    """Включить уровень DEBUG для всех модулей."""
    os.environ["LOG_LEVEL"] = "DEBUG"
    logger.info("Включено DEBUG логирование глобально")


def enable_trace_all() -> None:
    """Включить уровень TRACE для всех модулей (очень подробный)."""
    os.environ["LOG_LEVEL"] = "TRACE"
    logger.info("Включено TRACE логирование глобально")


def enable_generator_debug() -> None:
    """Включить DEBUG логирование для всех модулей генератора."""
    set_module_level("src.domain.generator", "DEBUG")


def enable_parser_debug() -> None:
    """Включить DEBUG логирование для всех модулей парсера."""
    set_module_level("src.domain.parser", "DEBUG")


def enable_worker_debug(worker_name: str = "gen_statement") -> None:
    """
    Включить DEBUG логирование для конкретного воркера.

    Args:
        worker_name: Имя воркера (например, "gen_statement", "analyze_statement")
    """
    set_module_level(f"src.app.workers.{worker_name}", "DEBUG")


def disable_verbose_logging() -> None:
    """Установить все модули на уровень WARNING (только предупреждения и ошибки)."""
    os.environ["LOG_LEVEL"] = "WARNING"
    logger.info("Отключено подробное логирование (уровень WARNING)")


# Пресеты модулей для частых сценариев отладки

DEBUG_PRESETS = {
    "generation": [
        "src.domain.generator",
        "src.app.workers.gen_statement",
    ],
    "parsing": [
        "src.domain.parser",
        "src.app.workers.parse_web_statement",
    ],
    "analytics": [
        "src.domain.analytics",
        "src.app.workers.analyze_statement",
    ],
    "bot": [
        "src.app.bot",
    ],
    "api": [
        "src.app.web",
    ],
    "database": [
        "src.infrastructure.db",
    ],
}


def enable_preset(preset_name: str, level: str = "DEBUG") -> None:
    """
    Включить конкретный уровень логирования для пресета группы модулей.

    Args:
        preset_name: Имя пресета (generation, parsing, analytics, bot, api, database)
        level: Уровень логирования для установки

    Пример:
        ```python
        from src.shared.log_config import enable_preset

        # Отладка всех модулей связанных с генерацией
        enable_preset("generation", "DEBUG")

        # Трассировка всех модулей парсинга
        enable_preset("parsing", "TRACE")
        ```
    """
    if preset_name not in DEBUG_PRESETS:
        raise ValueError(
            f"Неизвестный пресет: {preset_name}. "
            f"Доступны: {', '.join(DEBUG_PRESETS.keys())}"
        )

    for module in DEBUG_PRESETS[preset_name]:
        set_module_level(module, level)

    logger.info(f"Включено логирование {level} для пресета '{preset_name}'")
