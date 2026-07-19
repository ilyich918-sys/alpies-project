# Commands

Короткая шпаргалка по ежедневной работе с проектом.

## Ежедневный запуск

Полный daily workflow:

```bash
python3 src/run_daily_workflow.py
```

Что делает:
- запускает основной pipeline
- обновляет `idea_radar`
- обновляет `development_queue`
- обновляет `promotion_queue`
- обновляет `semi_auto_editorial`
- обновляет `evergreen_queue`
- обновляет `evergreen_drafts`
- при наличии env отправляет `publish` в тестовый Telegram-канал
- печатает краткий итог дня

## Профиль автора

Показать текущий профиль автора:

```bash
python3 src/show_author_profile.py
```

Поменять ось характера:

```bash
python3 src/set_author_axis.py hawkish_vs_dovish 8
```

Примеры:

```bash
python3 src/set_author_axis.py state_trusting_vs_state_skeptical 9
python3 src/set_author_axis.py investor_vs_trader 7
python3 src/set_author_axis.py orthodoxy_vs_contrarian 8
```

## Отдельные этапы

Только основной pipeline:

```bash
python3 src/main.py
```

Проверить и продвинуть темы из `development_queue`:

```bash
python3 src/validate_and_promote.py
```

Запустить полуавтоматический editorial review:

```bash
python3 src/process_promotion_queue.py
```

Собрать evergreen-очередь:

```bash
python3 src/generate_evergreen_queue.py
```

Собрать evergreen-драфты:

```bash
python3 src/generate_evergreen_drafts.py
```

Telegram test send отдельно:

```bash
python3 src/telegram_sender.py
```

## Telegram test channel

Для тестовой отправки нужны env-переменные:

```bash
export TELEGRAM_ENABLE_TEST_SEND=1
export TELEGRAM_BOT_TOKEN=...
export TELEGRAM_TEST_CHAT_ID=...
```

Если они не заданы, Telegram-шаг просто пропускается без ошибки.

## Куда смотреть результат

Основной run:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/runs/latest.json)

Idea radar:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/idea_radar/latest.json)

Development queue:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/development_queue/latest.json)

Promotion queue:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/promotion_queue/latest.json)

Semi-auto editorial:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/semi_auto_editorial/latest.json)

Evergreen queue:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/evergreen_queue/latest.json)

Evergreen drafts:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/evergreen_drafts/latest.json)

Telegram test:
- [latest.json](/Users/user/Desktop/Альпы1.0/data/telegram_test/latest.json)

## Как читать итог дня

`publish`
- темы, которые система уже считает достаточно зрелыми для полноценного материала

`editorial watchlist`
- темы, которые важны, но пока требуют следующего подтверждения или более сильной реакции

`Idea radar`
- темы, углы и сигналы, которые стоит держать в поле зрения

`Quick review`
- короткий список тем, которые система уже считает достойными быстрого человеческого взгляда

## Безопасный рабочий ритм

1. Смотри профиль автора:

```bash
python3 src/show_author_profile.py
```

2. При необходимости подкрути оси:

```bash
python3 src/set_author_axis.py investor_vs_trader 6
```

3. Запусти день:

```bash
python3 src/run_daily_workflow.py
```

4. Сначала читай `Daily Summary`, потом уже при необходимости открывай JSON-артефакты.
