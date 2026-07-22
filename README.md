# Alpies — конструктор редакционного пайплайна

Настройщик крутит критерии каждого шага (**сбор → нормализация → дедуп → сигнал →
скоринг → решение → формат → драфт**) и видит результат на каждом шаге. Судим тело
статьи, а не заголовок: материал без дочитанного текста в конвейер не идёт.

Полное проектное описание — [`docs/alpies/DESIGN.md`](docs/alpies/DESIGN.md).

## Стек

Python 3.11, PostgreSQL 17, FastAPI + Jinja2/HTMX (серверный рендеринг конструктора),
Loguru, Pydantic v2, SQLAlchemy 2.0 (async), Alembic.

## Архитектура (Clean Architecture)

```
src/
├── app/            # Точки входа (НЕ бизнес-логика)
│   └── web/alpies/ # ← конструктор: FastAPI + Jinja/HTMX (точка входа app.py)
├── domain/         # Бизнес-логика (ядро, НЕ зависит от infrastructure)
│   └── pipeline/   # ← контракт Step, модели, config, steps/ (score, signal, ...)
├── infrastructure/ # Внешние зависимости: db/ (SQLAlchemy async, Alembic), fetch/
├── providers/      # Внешние API-клиенты (llm/ — порт: Anthropic / OpenAI)
└── shared/         # Generic-утилиты (log_config, content_extractor, ...)
```

Каждый шаг пайплайна — **чистая функция** с единым контрактом
`run(input, config) -> StepResult(output, trace)`. `trace` объясняет, *какие критерии
сработали и как* — без него настройка вслепую. Критерии живут в config-моделях
(Pydantic), а не хардкодятся в коде. Подробнее —
[`docs/architecture/clean_architecture.md`](docs/architecture/clean_architecture.md).

## Запуск (dev)

```bash
# 0. Один раз: браузер для дочитки тел JS-сайтов (Playwright).
.venv/bin/python -m playwright install chromium

# 1. Поднять БД (отдельный контейнер, порт 5435):
docker compose -f build/docker-compose.alpies.yml up -d

# 2. Применить миграции:
cd src/infrastructure/db && \
  DATABASE_URL=postgresql+asyncpg://alpies:alpies@127.0.0.1:5435/alpies \
  PYTHONPATH="$(git rev-parse --show-toplevel)" ../../../.venv/bin/alembic upgrade head && cd -

# 3. Запустить конструктор (живой RSS + персист прогонов):
DATABASE_URL=postgresql+asyncpg://alpies:alpies@127.0.0.1:5435/alpies \
  RSS_INSECURE_SSL=1 \
  .venv/bin/uvicorn src.app.web.alpies.app:app --reload   # → http://127.0.0.1:8010
```

Живой RSS — `config/sources.yaml`. Прогон можно сохранить (снимок входа + критериев)
и загрузить из истории — пересчёт идёт на замороженных данных.

**Дочитка тел:** при фетче тело каждой статьи дочитывается по её URL
(статика → Playwright → camoufox при `CE_CAMOUFOX=1`). Материал без тела показывается
отдельным блоком «не дочитано». Первый фетч дольше (минуты), дальше — из кэша.

## Тесты

```bash
.venv/bin/python -m pytest tests/unit/ -x -q      # unit
.venv/bin/python -m pytest tests/ --cov=src       # всё с покрытием
```
