# Источники Alpies — полный реестр

Документ описывает **все источники** конвейера (`config/sources.yaml`): как мы с каждым
работаем, полные ссылки, и честный статус — включая те, что работают частично или не
работают. Обновлено: 2026-07-24.

Источник правды — `config/sources.yaml` и код `content_extractor`. Если разойдётся с этим
текстом — верно то, что в коде/конфиге.

---

## Как устроен сбор

Два способа получить материал:

1. **RSS** (`rss_url`) — читаем ленту, из неё берём заголовки и ссылки. Тело каждой статьи
   **дочитывается отдельно** по её URL (см. дочитку ниже).
2. **SITE** (`method: site`, `listing_url`) — не-RSS сайты. Работает `content_extractor`:
   - **discover** — на listing-странице находит ссылки на статьи;
   - **extract** — по каждой ссылке дочитывает тело.

**Принцип: судим ТЕЛО статьи, не заголовок.** Материал без дочитанного тела в конвейер
(скоринг/решения) не идёт — он показывается отдельным блоком «не дочитано».

### Дочитка тела — эскалация тиров

Для каждой статьи тело берётся с эскалацией (дешёвое → дорогое), пока не получится:

| Тир | Что | Когда |
|----|-----|-------|
| 0 | static (обычный HTTP) | по умолчанию |
| 1 | Playwright (headless-браузер) | если статики мало / JS-рендер |
| 2 | camoufox (anti-detect, `CE_CAMOUFOX=1`) | против Cloudflare/Akamai/DataDome |
| 3 | внешний unblocker | не подключён |

Извлечение текста — `trafilatura`; если вернула огрызок — LLM-fallback (нужен `OPENAI_API_KEY`).
Рабочий тир по домену запоминается (дальше сразу с него).

### Discovery на site-источниках — два режима

- **По паттерну** (`article_pattern`, regex) — задан из примера статьи → discovery
  **детерминированный, без LLM**. Предпочтительно (быстро, дёшево, точно).
- **Через LLM** (паттерн не задан) — LLM выбирает ссылки-статьи из listing, паттерн
  выводится автоматически и кэшируется. Требует `OPENAI_API_KEY`.

### Особые механики

- **PDF-дочитка** (`body_from_pdf: true` либо прямой `.pdf` URL) — когда HTML пустой каркас,
  а текст в PDF: находим ссылку на PDF → скачиваем → извлекаем текст (`pypdf`). См. Минэк.
- **Двухуровневый обход** (`section_pattern`) — для сайтов-каталогов: хаб → разделы → статьи.
  См. World Bank.

---

## RSS-источники (13, включены)

Тело дочитывается по URL статьи (эскалация тиров).

| id | Источник | RSS-лента | Язык | Надёжность |
|----|----------|-----------|------|-----------|
| `cbr` | Банк России | https://cbr.ru/rss/RssNews | ru | high |
| `rbc` | РБК | https://rssexport.rbc.ru/rbcnews/news/30/full.rss | ru | medium |
| `interfax` | Интерфакс | https://www.interfax.ru/rss | ru | high |
| `kommersant` | Коммерсант | https://www.kommersant.ru/RSS/news.xml | ru | medium |
| `tass_economics` | ТАСС Экономика | https://tass.ru/rss/v2.xml | ru | medium |
| `finam_conews` | Финам Новости компаний | https://www.finam.ru/analysis/conews/rsspoint/ | ru | medium |
| `investing_market_overview` | Investing.com Обзор рынка | https://ru.investing.com/rss/market_overview.rss | ru | medium |
| `investing_fx` | Investing.com Валютный рынок | https://ru.investing.com/rss/news_1.rss | ru | medium |
| `investing_economy` | Investing.com Экономика | https://ru.investing.com/rss/news_14.rss | ru | medium |
| `federal_reserve` | Federal Reserve / FOMC | https://www.federalreserve.gov/feeds/press_all.xml | en | high |
| `ecb` | European Central Bank | https://www.ecb.europa.eu/rss/press.html | en | high |
| `us_bls` | U.S. Bureau of Labor Statistics | https://www.bls.gov/feed/bls_latest.rss | en | high |
| `eia` | U.S. Energy Information Administration | https://www.eia.gov/rss/press_rss.xml | en | high |

---

## SITE-источники (20, включены)

Легенда статуса: ✅ проверено живьём (сессия 24.07.2026) · 🟢 включён (верифицирован ранее
масштабным прогоном, в эту сессию не перепроверялся) · ⚠️ работает частично · ❌ не берётся.

| id | Источник | listing_url | Discovery | Статус |
|----|----------|-------------|-----------|--------|
| `fns_site` | ФНС России | https://www.nalog.gov.ru/rn77/news/activities_fts/ | паттерн `/news/[^/]+/\d+/?$` | ✅ 2 статьи, тело ≤2037 симв |
| `nkr_site` | НКР | https://ratings.ru/ratings/press-releases/ | паттерн `/ratings/press-releases/[^/]+/?$` | ✅ 2 статьи, 10474 симв |
| `prime_site` | Прайм | https://1prime.ru/news/ | паттерн `/\d{8}/[^/]+\.html$` | ✅ 2 статьи, 3492 симв |
| `forbes_site` | Forbes | https://www.forbes.ru/ | паттерн `/\d{5,}-[a-z0-9-]+$` | ✅ статьи любых разделов |
| `world_bank_site` | World Bank | https://blogs.worldbank.org/en/blogs | 2-уровневый (см. ниже) | ✅ 2 статьи, 6–7к симв |
| `minec_site` | Минэкономразвития | https://economy.gov.ru | LLM + **PDF-дочитка** | ✅ 2 статьи, тело из PDF |
| `wgc_site` | World Gold Council | https://www.gold.org/goldhub/research | паттерн `/goldhub/research/[^/]+/[^/]+/?$` | ✅ 2 статьи, 4594 симв |
| `minfin_site` | Минфин России | https://minfin.gov.ru | LLM | ❌ блок (HTTP 503 антибот) |
| `vedomosti_site` | Ведомости | https://www.vedomosti.ru | LLM | 🟢 включён |
| `moex_site` | Московская биржа | https://www.moex.com/ru/news/ | паттерн `/n\d+` (браузер) | ✅ 4 статьи, с датой |
| `frank_media_site` | Frank Media | https://frankmedia.ru/news | LLM | 🟢 включён |
| `bcs_express_site` | БКС Экспресс | https://bcs-express.ru/category | LLM | 🟢 включён |
| `bis_site` | Bank for International Settlements | https://www.bis.org/press/pressrels.htm | паттерн `/press/p<date>.htm` (браузер) | ✅ discover+дата ок (сегодня пусто) |
| `reuters_site` | Reuters | https://www.reuters.com/markets/ | паттерн `-\d{4}-\d{2}-\d{2}/?$` | ❌ блок (HTTP 401) |
| `raexpert_site` | Эксперт РА | https://raexpert.ru/researches/ | паттерн `/researches/[^/]+/[^/]+/?$` | 🟢 включён |
| `nra_site` | НРА | https://www.ra-national.ru/novosti-nra | паттерн `/novosti-nra/[^/]+/?$` | 🟢 включён |
| `acra_site` | АКРА | https://www.acra-ratings.ru/press-releases/ | паттерн `/press-releases/\d+/?$` | 🟢 включён |
| `lbma_site` | LBMA | https://www.lbma.org.uk | LLM | ⚠️ частично (см. ниже) |
| `sec_site` | U.S. SEC | https://www.sec.gov/newsroom/press-releases | паттерн `/newsroom/press-releases/\d{4}-\d+-[^/]+$` | ❌ 0 (см. ниже) |
| `imf_site` | International Monetary Fund | https://www.imf.org/en/News/Articles | LLM | ❌ 0 (см. ниже) |

### Детали особых источников

**Минэк (`minec_site`) — PDF-дочитка.** На страницах эконом-обзоров HTML — пустой каркас
(дата + навигация), весь текст в прикреплённом PDF. Флаг `body_from_pdf: true` заставляет
брать PDF со страницы, даже если из HTML вытащилось немного. Discovery статей пока через LLM
(нет паттерна) — нужен `OPENAI_API_KEY`. Пример статьи:
`https://economy.gov.ru/material/directions/makroec/ekonomicheskie_obzory/o_dinamike_promyshlennogo_proizvodstva_iyul_2026_goda.html`
→ PDF: `https://economy.gov.ru/material/file/download/<hash>/2026_07_22.pdf`.

**World Bank (`world_bank_site`) — двухуровневый обход.** Блоги на поддомене
`blogs.worldbank.org`. Хаб `https://blogs.worldbank.org/en/blogs` — это КАТАЛОГ разделов
(статей на нём нет). Обход: хаб → разделы `/en/<blog>` (`section_pattern`) → статьи
`/en/<blog>/<slug>` (`article_pattern`). Пример статьи:
`https://blogs.worldbank.org/en/allaboutfinance/from-data-to-inference--why-ai-governance-matters-for-central-banks`.
Общего RSS у блогов нет.

**Forbes (`forbes_site`) — расширенная лента.** Раньше брали только `/svoi-biznes`; теперь
listing — главная `https://www.forbes.ru/`, паттерн `/\d{5,}-[a-z0-9-]+$` матчит статьи
любого раздела (`/tekhnologii`, `/investicii`, `/milliardery`…). Пример:
`https://www.forbes.ru/tekhnologii/565389-amd-investiruet-v-anthropic-do-5-mlrd-...`.

**Источники с паттерном** (ФНС, НКР, Прайм, WGC, Reuters, Эксперт РА, НРА, АКРА, Forbes) —
discovery без LLM: regex задан из примера статьи, работает детерминированно.

---

## Работает частично / не работает

### ⚠️ LBMA (`lbma_site`) — тянет не то

Сейчас `listing_url: https://www.lbma.org.uk` отдаёт обычные HTML-статьи раздела
`/articles/...` (живой прогон: 2 статьи, ~1152 симв). Но **задача была** собирать
**PDF-отчёты** LBMA, лежащие прямыми PDF на `cdn.lbma.org.uk`, напр.:
`https://cdn.lbma.org.uk/downloads/Publications/2026/ASM-Report-2026/ASM-Report_final170626.pdf`.
Движок PDF-дочитки готов (прямой `.pdf` берётся автоматически), но **listing нужно нацелить
на страницу PDF-публикаций** — на `/publications` и `/alchemist` ссылок на PDF в статике нет
(JS-рендер). Нужен точный URL страницы со списком PDF либо разбор браузерным тиром.

### ❌ SEC (`sec_site`) — блокировка фетча

Паттерн `/newsroom/press-releases/\d{4}-\d+-[^/]+$` задан верно (из структуры URL
пресс-релизов), но `sec.gov` **режет наш фетч антиботом** — живой прогон вернул 0 материалов.
Проблема в доступе, не в паттерне. Пример целевой статьи:
`https://www.sec.gov/newsroom/press-releases/2026-68-sec-announces-departure-...`.
Что нужно: проверить с другого IP / браузерного тира (у тебя локально может пройти) либо
тир-3 unblocker.

### ❌ IMF (`imf_site`) — HTTP 403

`imf.org` отдаёт **403 Forbidden** на фетч — 0 материалов. Кроме того, публикации/WEO у IMF —
это **прямые PDF**, напр.:
`https://www.imf.org/-/media/files/publications/weo/2025/october/english/text.pdf`.
Движок PDF готов; нужно (а) обойти блокировку доступа и (б) нацелить listing на страницу
публикаций, откуда собираются ссылки на PDF (текущий `…/en/News/Articles` — это HTML-новости).

---

## Отключённые и недоступные (из `config/sources.yaml`)

**DISABLED — достижимы, но нужен ТОЧНЫЙ listing-url** (не base_url); проверялись масштабным
прогоном + ручной доводкой:
Bank of England, NY Fed, OPEC (отдаёт имя сайта), Росстат, ICE, U.S. Treasury, BEA, CME.

**HARD — discover находит статьи, но тело не извлекается:**
- Казначейство (`roskazna.gov.ru/press/\d+`) — SPA, тело статьи не в DOM (тонкие пресс-заметки:
  заголовок + вложение). Нужен LLM-fallback или CSS-селектор.

**BLOCKED — антибот / хаб, своими силами не берётся (нужен тир-3 unblocker):**
government.ru (TLS/гео), ЕМИСС (хаб), e-disclosure (ServicePipe), Bloomberg.

---

## Проблемы и что дорабатывать (снимок 2026-07-24)

Живой прогон всех site-источников + фильтр по дате подсветил слабые места. Дата
извлекается почти везде (14 site + 13 RSS); «старых» в прогоне — это норм (дата нашлась,
статья просто не сегодняшняя). Реальные проблемы:

**По дате:**
- ~~MOEX (`moex_site`)~~ — **РЕШЕНО (2026-07-24).** Проблема была не в дате, а в discovery:
  лента `/ru/news/` JS-рендерная, LLM хватал CSS-ассеты (у них нет даты). Фикс — точный
  `article_pattern: '/n\d+(?:[?#]|$)'` + браузерный тир: теперь тянет реальные статьи `/n<id>`,
  дата берётся trafilatura (проверено: 4 статьи сегодня, 0 без даты).

**По сбору:**
- ~~BIS (`bis_site`)~~ — **РЕШЕНО (2026-07-24).** Лента JS-рендерная, `/press/index.htm`
  редиректит на `pressrels.htm`. Фикс — listing→`pressrels.htm` + `article_pattern:
  '/press/p\d+\w*\.htm'` + браузер. Discover находит статьи `/press/p<YYMMDD>.htm`, дата из
  trafilatura (проверено). Сегодняшних нет — норм (свежее от 28.06).
- **Минфин (`minfin_site`)** — ❌ **ЗАБЛОКИРОВАН.** `minfin.gov.ru` отдаёт HTTP 503 +
  крошечную заглушку (антибот Qrator-типа); **camoufox не пробивает** (тир 2 → те же 3КБ).
  Нужен тир-3 unblocker или проверка с твоей стороны (у тебя IP может не блокироваться).
- **Reuters (`reuters_site`)** — ❌ **ЗАБЛОКИРОВАН.** HTTP 401 + крошечный ответ (бот/пейволл).
  То же: тир-3 unblocker или другой доступ.
- **SEC (`sec_site`)** — ❌ антибот sec.gov режет фетч (см. выше).
- **IMF (`imf_site`)** — ❌ HTTP 403 (см. выше).

**Прочее:**
- **LBMA (`lbma_site`)** — тянет HTML-статьи `/articles/`, а не PDF-отчёты (см. «частично» выше).
- **Часовой пояс EN-источников** — сейчас дефолт UTC (RU→Москва). Сама дата статьи берётся из
  её timestamp (корректно), но граница «сегодня» для EN по UTC → у Fed/SEC/ECB и т.п. около их
  полуночи возможен сдвиг на день. Фикс: проставить `timezone` в конфиге (Fed/SEC→America/New_York,
  ECB→Europe/Berlin, WGC/LBMA→Europe/London, BIS→Europe/Zurich).

## Как проверить живьём

Быстрый прогон одного/нескольких источников через реальный пайплайн — см.
`collect_one_source` в `src/app/pipeline/site_ingest.py`. Полный UX (конструктор с результатом
по каждому шагу и блоком «не дочитано») — запуск приложения, см. `README.md`. Источникам с
LLM-discovery и PDF-Минэку нужен `OPENAI_API_KEY` (кладётся в `.env`).
