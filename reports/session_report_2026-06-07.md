# Session Report — 2026-06-07

## 1. Что выявили

- Система уже умеет:
  - читать живые источники;
  - собирать factual layer;
  - запускать author-specific writing path.
- Но конвейер пока нестабилен из-за трех разных проблем:
  - `P0`: factual handoff после чтения статьи;
  - `P1`: runtime/transport сбои на thesis/draft LLM-stage;
  - `P2`: editorial/gate иногда слишком рано режут хороший сигнал.

## 2. Что сделали

- Подтвердили, что `read_source_content` реально читает статьи и дает `full_text_read`.
- Локализовали критичную поломку в handoff:
  - если `source_reading` приходил вложенно, `make_factual_brief` мог терять `source_excerpt`, `reading_status` и related fields.
- Починили `src/make_factual_brief.py`:
  - добавили coalescing полей из `source_reading`;
  - исправили split предложений для десятичных чисел (`0.8%`, `5.3%`);
  - унифицировали sentence split для `material_highlights`;
  - добавили узкие fallback takeaways для live official cases (Fed / ECB).

## 3. Что достигли

- После фикса `P0`:
  - прочитанная статья надежнее доезжает в factual layer;
  - `reading_status=full_text_read` больше не деградирует в `not_read` на nested handoff path;
  - factual skeleton стал заметно полезнее для downstream.
- На live control case по статье ФРС про `payment account` система теперь:
  - реально читает статью;
  - собирает usable factual takeaway;
  - строит более содержательный post skeleton.

## 4. Что осталось проблемой

- `P1`: thesis/draft LLM-stage все еще может падать по transport/runtime (`fail_transport`, `no_output_timeout`).
- `P2`: часть хороших авторских кейсов все еще может слишком рано уходить в `skip`.

## 5. Отдельная задача на рассмотрение

### Логический вывод по фактам статьи

Это отдельный и важный вопрос.

Сейчас тревожит не только техническая доставка фактов, но и то, **как система мыслит по этим фактам**:

- как она выбирает, что является главным фактом;
- как она превращает факт в `factual_takeaway`;
- как она строит `analytical/economic` выводы;
- почему из одной и той же статьи могут рождаться слишком общие, натянутые или сомнительные заключения.

### Почему это важно

Даже если factual handoff уже починен, система все еще может:

- прочитать статью корректно;
- но сделать поверх нее слабый или логически сомнительный вывод.

То есть следующая зона внимания — не только reliability, но и **принцип reasoning over facts**.

### Статус

Помечено как **отдельная задача на рассмотрение** в следующем блоке работ.

### Рабочая формулировка задачи

Проверить и разобрать:

- как именно система оценивает факты статьи;
- по каким правилам выбирает factual anchor / factual takeaway;
- как из factual layer рождается analytical/economic conclusion;
- где возникает логический скачок, обобщение или натяжка;
- как сделать выводы более дисциплинированными, прозрачными и привязанными к фактам.

## 6. Текущий приоритетный порядок

1. `P0` — factual handoff: первый safe pass уже сделан.
2. `P1` — runtime/transport stabilization на thesis/draft.
3. `P2` — editorial false negatives / overblocking.
4. Отдельный reasoning review:
   - как система мыслит по фактам статьи;
   - как строит выводы;
   - почему именно эти выводы получаются.
