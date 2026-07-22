# Clean Architecture

> **Дата:** 2025-11-27 (дата последнего изменения)

Проект организован по принципам Clean Architecture с четким разделением слоев.

## Структура слоев

```
src/
├── app/              # Application Layer (Handlers, Workers, Bot)
│   ├── bot/          # Telegram bot handlers & flows
│   └── workers/      # Background job workers (RQ)
│
├── domain/           # Domain Layer (Business Logic)
│   ├── analytics/    # Анализ выписок
│   ├── generator/    # Генерация выписок
│   ├── parser/       # Парсинг Excel/TXT
│   ├── renderer/     # Рендеринг Excel
│   ├── models/       # Domain models (DTOs)
│   └── services/     # Domain services
│
├── infrastructure/   # Infrastructure Layer (External dependencies)
│   ├── db/           # PostgreSQL (SQLAlchemy async)
│   ├── redis/        # Redis client & RQ queues
│   ├── s3/           # MinIO/S3 storage
│   └── telegram/     # Telegram API client
│
├── providers/        # External API Providers
│   ├── checko/       # Checko API integration
│   └── adapters/     # API response adapters
│
└── shared/           # Shared Utilities
    ├── logger.py     # Centralized logging
    ├── validation.py # Common validators
    └── io_1c.py      # 1C format I/O utilities
```

## Описание слоев

### 1. Application Layer (`src/app/`)

**Назначение:** Orchestration, обработка входящих запросов, координация use cases.

**Компоненты:**
- **Bot handlers** (`src/app/bot/handlers/`) - обработчики команд и сообщений Telegram
- **Flows** (`src/app/bot/flows/`) - сложные многошаговые сценарии
- **Workers** (`src/app/workers/`) - фоновые задачи (RQ workers)

**Правила:**
- Не содержит бизнес-логики
- Координирует вызовы domain-сервисов
- Управляет транзакциями и сессиями
- Обрабатывает ошибки и форматирует ответы

**Пример:**
```python
# src/app/workers/analyze_statement.py
async def process_txt_file(s3_key: str, chat_id: int):
    # 1. Загрузить файл из S3
    content = download_file(s3_key)

    # 2. Распарсить (domain layer)
    parsed = parse_1c_txt(content)

    # 3. Обогатить данными (domain service)
    enriched = await enrich_counterparties(parsed)

    # 4. Сгенерировать отчет (domain layer)
    excel_path = generate_analytics_excel(enriched)

    # 5. Загрузить в S3 и отправить пользователю
    upload_file(excel_path, ...)
    notify_user(chat_id, ...)
```

---

### 2. Domain Layer (`src/domain/`)

**Назначение:** Чистая бизнес-логика, независимая от фреймворков и инфраструктуры.

**Компоненты:**

#### 2.1 Parser (`src/domain/parser/`)
Парсинг входящих данных:
- **TXT** - банковские выписки 1С (формат ClientBankExchange)
- **Excel** - пользовательские шаблоны для генерации

```python
# Пример: парсинг TXT выписки
from src.domain.parser.txt import parse_1c_txt

header, sections, documents = parse_1c_txt(file_content)
# header: метаданные (счет, период, организация)
# sections: секции документов (СекцияДокумент, СекцияРасчСчет)
# documents: список платежных документов
```

#### 2.2 Generator (`src/domain/generator/`)
Генерация синтетических банковских выписок:
- Создание правдоподобных платежей (входящие/исходящие/налоги/комиссии)
- Балансировка оборотов и остатков
- Валидация критериев (соответствие требованиям банка)

```python
# Пример: генерация выписки
from src.domain.generator.statement_generator import generate_statement

result = generate_statement(
    criteria=user_criteria,  # параметры из Excel
    counterparties=cp_pool,  # пул контрагентов
    period=(start_date, end_date)
)
# result.txt_content: файл в формате 1С
# result.documents: список сгенерированных документов
```

#### 2.3 Analytics (`src/domain/analytics/`)
Анализ и агрегация данных:
- **aggregator.py** - группировка операций по категориям
- **monthly_balance_calc.py** - расчет ежемесячных балансов
- **short_summary.py** - краткая сводка по выписке
- **report_generator.py** - создание аналитических отчетов

#### 2.4 Renderer (`src/domain/renderer/`)
Рендеринг Excel-файлов:
- **xlsx_renderer.py** - заполнение шаблонов Excel
- **passport_builder.py** - построение структуры паспорта выписки
- **fill_operations.py** - вставка операций в таблицу

#### 2.5 Models (`src/domain/models/`)
Domain models (dataclasses):
- **company.py** - CompanyProfileDTO, FinanceYearDTO, RiskFlagsDTO
- **counterparties.py** - Counterparty, BankAccount (business models)

#### 2.6 Services (`src/domain/services/`)
Domain-сервисы:
- **counterparty_ingest** - загрузка контрагентов в БД + обогащение через Checko API
- **cp_enrichment** - обогащение данных контрагентов из внутренней БД
- **analyzer_statement** - оркестрация анализа выписки

**Правила:**
- Нет зависимостей от фреймворков (aiogram, FastAPI, etc)
- Нет прямых вызовов БД (только через репозитории, переданные извне)
- Чистые функции и сервисы
- Тестируемость без моков инфраструктуры

---

### 3. Infrastructure Layer (`src/infrastructure/`)

**Назначение:** Реализация технических деталей (БД, файлы, внешние API).

**Компоненты:**

#### 3.1 Database (`src/infrastructure/db/`)
PostgreSQL с SQLAlchemy 2.0 (async):

```
db/
├── engine.py              # Создание async engine
├── models/                # ORM модели (SQLAlchemy)
│   ├── base.py
│   ├── counterpartyes.py  # Таблицы counterparty, bank_account
│   ├── checko_key.py      # Таблица cheko_keys (API ключи)
│   └── telegram_users.py  # Таблица telegram_users
├── repositories/          # Repository pattern
│   ├── base.py
│   ├── counterparty.py    # CRUD для контрагентов
│   ├── checko_key_repo.py # Управление Checko API ключами
│   └── telegram_user_repo.py
├── mappers/               # ORM ↔ Domain models
│   ├── company_mapper.py  # CompanyProfileDTO ↔ Counterparty ORM
│   └── bank_account_upsert.py
└── alembic/               # Миграции БД
    └── versions/
```

**Пример репозитория:**
```python
# src/infrastructure/db/repositories/counterparty.py
class CounterpartyRepository:
    async def get_or_create_by_inn(self, inn: str, **kwargs) -> Counterparty:
        # Атомарная вставка/выборка контрагента по ИНН
        ...

    async def merge_api_profile(self, dto: CompanyProfileDTO) -> None:
        # Обновление полей из API (Checko)
        ...
```

#### 3.2 Redis (`src/infrastructure/redis/`)
RQ (Redis Queue) для фоновых задач:
- `client.py` - Redis client
- `rq.py` - очереди RQ (gen_statement, analyzer_statement, tg_outbound)

#### 3.3 S3 (`src/infrastructure/s3/`)
MinIO/S3 для хранения файлов:
- `client.py` - boto3 client для загрузки/скачивания файлов

#### 3.4 External (`src/infrastructure/external/`)
- `google_drive.py` - интеграция с Google Drive (опционально)
- `excel_exporter.py` - экспорт данных в Excel

---

### 4. Providers Layer (`src/providers/`)

**Назначение:** Интеграция с внешними API.

#### Checko API (`src/providers/checko/`)
Обогащение данных о контрагентах:
- `client.py` - HTTP-клиент (requests + circuit breaker)
- `checko_service.py` - высокоуровневый сервис с управлением ключами
- `errors.py` - специфичные исключения (CheckoHttpError, KeyPoolExhausted)

#### Adapters (`src/providers/adapters/`)
Преобразование ответов API в domain models:
- `checko_adapter.py` - Checko JSON → CompanyProfileDTO

**Пример:**
```python
from src.providers.checko.checko_service import CheckoService

async def enrich_company(inn: str):
    async with session_factory() as session:
        svc = CheckoService(
            session,
            base_url="https://api.checko.ru/v2",
            timeout_read=20.0,
        )
        result = await svc.fetch_contractor_card(
            inn=inn,
            include_finances=True
        )
        # result.model: CompanyProfileDTO
        # result.billing_units: сколько единиц API потрачено
```

---

### 5. Shared Layer (`src/shared/`)

Утилиты, используемые во всех слоях:
- `logger.py` - настройка loguru
- `io_1c.py` - чтение/запись формата 1С
- `validation.py` - валидаторы (ИНН, БИК, счета)
- `redis_idem.py` - идемпотентность задач

---

## Dependency Flow (Правило зависимостей)

```
┌─────────────┐
│ Application │  ← зависит от domain
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   Domain    │  ← не зависит ни от чего
└──────┬──────┘
       ▲
       │ использует
┌──────┴──────┐
│Infrastructure│  ← реализует интерфейсы domain
└─────────────┘
```

**Ключевое правило:** Domain не знает об Infrastructure!
- Domain определяет интерфейсы (например, "нужен репозиторий с методом `get_by_inn`")
- Infrastructure реализует эти интерфейсы (SQLAlchemy репозиторий)
- Application связывает их через Dependency Injection

---

## Пример полного flow

### Use case: Анализ TXT-выписки

```python
# 1. Application layer: обработчик Telegram
@router.message(F.document)
async def handle_txt_file(message: Message):
    # Скачать файл
    file_path = await message.bot.download(...)

    # Загрузить в S3
    s3_key = upload_file(file_path, ...)

    # Поставить задачу в очередь
    job = q_analyze.enqueue(
        "src.app.workers.analyze_statement.process",
        s3_key=s3_key,
        chat_id=message.chat.id
    )

# 2. Worker (Application layer)
async def process(s3_key: str, chat_id: int):
    # Скачать из S3
    content = download_file(s3_key)

    # 3. Domain layer: парсинг
    from src.domain.parser.txt import parse_1c_txt
    header, sections, docs = parse_1c_txt(content)

    # 4. Domain service: обогащение через БД
    from src.domain.services.cp_enrichment import enrich_counterparties
    async with session_factory() as session:
        enriched = await enrich_counterparties(session, docs)

    # 5. Domain layer: аналитика
    from src.domain.analytics.report_generator import generate_report
    report = generate_report(enriched, header, sections)

    # 6. Domain layer: рендеринг Excel
    from src.domain.renderer.xlsx_renderer import render_analytics_xlsx
    excel_path = render_analytics_xlsx(report)

    # 7. Infrastructure: загрузка в S3
    result_key = upload_file(excel_path, ...)

    # 8. Application: отправка пользователю
    await bot.send_document(chat_id, result_key)
```

---

## Преимущества такой архитектуры

1. **Тестируемость** - domain-логика тестируется без БД и сети
2. **Гибкость** - можно заменить PostgreSQL на MongoDB без изменения domain
3. **Понятность** - четкое разделение ответственности
4. **Масштабируемость** - workers можно запускать независимо
5. **Переиспользование** - domain-код можно использовать в других проектах
