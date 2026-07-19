import re

from author_profile import get_voice_preferences, get_writing_profile


FORMAT_BLUEPRINTS = {
    "hyper_note": {
        "goal": "зафиксировать важный факт быстро и без лишнего шума",
        "opening_mode": "factual_hook",
        "opening_stems": [
            "Смысл тут простой:",
            "По сути здесь произошло вот что:",
        ],
        "bridge_stems": [
            "Для рынка здесь важно следующее:",
        ],
        "closing_stems": [
            "Дальше важен уже не шум, а подтверждение.",
            "Теперь важно не переоценить первый импульс.",
        ],
        "structure": [
            "сначала один ясный факт",
            "потом один смысловой вывод",
        ],
        "must_do": [
            "писать коротко и плотно",
            "не тащить длинную аналитику",
        ],
        "must_avoid": [
            "расплывчатые вступления",
            "риторические разгоны",
        ],
    },
    "short_note": {
        "goal": "дать компактный, но содержательный комментарий без перегруза",
        "opening_mode": "what_changed_hook",
        "opening_stems": [
            "Если коротко, изменилось вот что:",
            "Здесь важно не все сразу, а одна ключевая вещь:",
        ],
        "bridge_stems": [
            "Для рынка это важно потому, что",
            "Если переводить это на нормальный язык, то",
        ],
        "closing_stems": [
            "Дальше рынок будет сверять эту логику с новыми данными.",
            "Теперь важнее всего понять, получит ли этот сигнал продолжение.",
            "Следующий шаг здесь уже за новыми цифрами и реакцией рынка.",
        ],
        "structure": [
            "сначала что произошло",
            "потом почему это имеет значение",
            "в конце что смотреть дальше",
        ],
        "must_do": [
            "удерживать один главный нерв темы",
            "писать нормальным русским языком",
        ],
        "must_avoid": [
            "канцелярит",
            "общие фразы без предмета",
        ],
    },
    "macro_digest": {
        "goal": "переварить плотный материал и собрать его в ясный авторский обзор",
        "opening_mode": "tension_hook",
        "opening_stems": [
            "Нерв темы сейчас в том, что",
            "Смысл этого сюжета сейчас в том, что",
        ],
        "bridge_stems": [
            "Главные опоры здесь такие:",
            "Если собрать ключевые факты вместе, получается следующее:",
            "В самом прогнозе важны несколько опор:",
        ],
        "numbers_stems": [
            "Ключевые цифры здесь такие:",
            "В цифрах история выглядит так:",
            "По числам эта история сейчас выглядит так:",
        ],
        "scenario_stems": [
            "Сценарно история выглядит так:",
            "По базовому и риск-сценарию расклад сейчас такой:",
            "Если смотреть на сценарии, видно следующее:",
        ],
        "secondary_stems": [
            "Есть и второй важный слой:",
            "Отдельно здесь стоит вынести еще одну вещь:",
            "Кроме прямого сюжета, здесь важен и следующий слой:",
        ],
        "reader_stems": [
            "Для читателя это важно потому, что",
            "Если переводить это на более практический язык, получается так:",
        ],
        "closing_stems": [
            "Именно здесь у темы сейчас главный нерв.",
            "Вот в этом месте история и становится по-настоящему рыночной.",
            "На этом месте сухой прогноз уже превращается в рыночный сигнал.",
        ],
        "structure": [
            "сначала назвать нерв темы",
            "потом собрать материал в короткую карту",
            "затем показать важные цифры и сценарии",
            "потом перевести смысл на язык читателя и рынка",
            "в конце дать ясный вывод",
        ],
        "must_do": [
            "удерживать факты, цифры и сценарии вместе",
            "собирать смысл, а не dump данных",
            "переводить макроязык на обычный русский",
        ],
        "must_avoid": [
            "пересказ заголовка вместо материала",
            "сухой отчетный тон",
            "английские вставки без необходимости",
        ],
    },
    "market_note": {
        "goal": "дать живой рыночный комментарий с авторским углом",
        "opening_mode": "factual_hook",
        "opening_stems": [
            "Для рынка здесь главное вот что:",
            "Здесь важен не сам заголовок, а то, что за ним стоит:",
        ],
        "bridge_stems": [
            "Ключевой рыночный канал здесь такой:",
        ],
        "closing_stems": [
            "Дальше важно смотреть, подтвердит ли рынок этот ход.",
            "Теперь вопрос в том, превратится ли это в устойчивый рыночный сюжет.",
        ],
        "structure": [
            "назвать событие",
            "показать рыночный канал",
            "оставить точку наблюдения",
        ],
        "must_do": [
            "делать акцент на передаче сигнала в активы",
        ],
        "must_avoid": [
            "пустую драматизацию",
        ],
    },
    "watchlist_note": {
        "goal": "оставить тему в поле зрения без ложной уверенности",
        "opening_mode": "what_changed_hook",
        "opening_stems": [
            "Тему уже стоит держать в поле зрения:",
            "Сейчас важнее зафиксировать сюжет, чем делать сильный вывод:",
        ],
        "bridge_stems": [
            "Пока здесь не хватает следующего:",
        ],
        "closing_stems": [
            "Решающий вывод здесь лучше делать уже по подтверждению.",
            "Пока здесь важнее дисциплина наблюдения, чем сильный тезис.",
        ],
        "structure": [
            "зафиксировать тему",
            "обозначить, чего пока не хватает",
            "сказать, что прояснит ситуацию дальше",
        ],
        "must_do": [
            "быть честным про уровень неопределенности",
        ],
        "must_avoid": [
            "делать вид, что вывод уже готов",
        ],
    },
}


FORMAT_CADENCE = {
    "macro_digest": ["balanced", "explainer", "firm"],
    "short_note": ["compact", "balanced"],
    "hyper_note": ["compact"],
    "market_note": ["balanced", "firm"],
    "watchlist_note": ["cautious", "compact"],
}

_RUN_RHETORICAL_MEMORY = {}


def get_writing_blueprint(format_type):
    return FORMAT_BLUEPRINTS.get(format_type, FORMAT_BLUEPRINTS["short_note"])


def _pick_cadence(format_type, seed):
    options = FORMAT_CADENCE.get(format_type, ["balanced"])
    return options[seed % len(options)]


def render_writing_school_prompt(format_type):
    writing_profile = get_writing_profile()
    voice_preferences = get_voice_preferences()
    blueprint = get_writing_blueprint(format_type)

    preferred_text_goals = "; ".join(writing_profile.get("preferred_text_goals", []))
    forbidden_moves = "; ".join(writing_profile.get("forbidden_moves", []))
    preferred_authorial_moves = "; ".join(
        writing_profile.get("preferred_authorial_moves", [])
    )
    reasoning_signature = "; ".join(writing_profile.get("reasoning_signature", []))
    preferred_argument_moves = "; ".join(
        writing_profile.get("preferred_argument_moves", [])
    )
    conclusion_style = writing_profile.get("conclusion_style", {})
    preferred_opening_modes = ", ".join(
        writing_profile.get("preferred_opening_modes", [])
    )
    prefer_phrases = ", ".join(voice_preferences.get("prefer_phrases", []))
    avoid_phrases = ", ".join(voice_preferences.get("avoid_phrases", []))
    structure = "; ".join(blueprint.get("structure", []))
    must_do = "; ".join(blueprint.get("must_do", []))
    must_avoid = "; ".join(blueprint.get("must_avoid", []))

    return f"""Школа письма:
- формат: {format_type}
- задача текста: {blueprint.get('goal', '')}
- рекомендуемый режим открытия: {blueprint.get('opening_mode', '')}
- структура: {structure}
- обязательно делать: {must_do}
- обязательно избегать: {must_avoid}

Литературный профиль автора:
- author presence: {writing_profile.get('author_presence', '')}
- clarity priority: {writing_profile.get('clarity_priority', '')}
- abstraction tolerance: {writing_profile.get('abstraction_tolerance', '')}
- metaphor tolerance: {writing_profile.get('metaphor_tolerance', '')}
- paragraph shape: {writing_profile.get('paragraph_shape', '')}
- sentence rhythm: {writing_profile.get('sentence_rhythm', '')}
- reasoning signature: {reasoning_signature}
- preferred argument moves: {preferred_argument_moves}
- conclusion style: {conclusion_style}
- цели письма: {preferred_text_goals}
- запрещенные ходы: {forbidden_moves}
- авторские ходы: {preferred_authorial_moves}
- режимы открытия: {preferred_opening_modes}
- предпочитаемые формулировки: {prefer_phrases}
- избегать формулировок: {avoid_phrases}

Напоминание:
- писать не как summary-машина, а как автор
- собирать материал в удобный смысл
- не терять предметность
- не уходить в туманную аналитику без опоры на факт
"""


def _clean_text(value):
    return " ".join((value or "").strip().split())


def _split_paragraphs(text):
    return [part.strip() for part in (text or "").split("\n\n") if part.strip()]


def _dedupe_adjacent_sentences(paragraph):
    pieces = re.split(r"(?<=[.!?])\s+", paragraph.strip())
    result = []
    prev_norm = ""
    for piece in pieces:
        cleaned = piece.strip()
        if not cleaned:
            continue
        norm = _clean_text(cleaned).lower().rstrip(".!?")
        if norm and norm == prev_norm:
            continue
        result.append(cleaned)
        prev_norm = norm
    return " ".join(result).strip()


def _split_long_paragraph(paragraph, format_type=None, cadence=None):
    cleaned = paragraph.strip()
    if not cleaned:
        return [cleaned]

    max_len = 420
    min_sentences = 4

    if format_type == "macro_digest":
        if cadence == "explainer":
            max_len = 300
            min_sentences = 3
        elif cadence == "firm":
            max_len = 340
            min_sentences = 4
        else:
            max_len = 320
            min_sentences = 4
    elif format_type == "watchlist_note":
        max_len = 280
        min_sentences = 3
    elif format_type == "short_note":
        max_len = 260
        min_sentences = 3

    if len(cleaned) < max_len:
        return [cleaned]

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    if len(sentences) < min_sentences:
        return [cleaned]

    if format_type == "macro_digest" and len(sentences) >= 6:
        first_size = 2
        second_size = 2
        chunks = [
            " ".join(sentences[:first_size]).strip(),
            " ".join(sentences[first_size:first_size + second_size]).strip(),
            " ".join(sentences[first_size + second_size:]).strip(),
        ]
        return [chunk for chunk in chunks if chunk] or [cleaned]

    split_index = 2 if len(sentences) <= 5 else 3
    first_chunk = " ".join(sentences[:split_index]).strip()
    second_chunk = " ".join(sentences[split_index:]).strip()
    result = []
    if first_chunk:
        result.append(first_chunk)
    if second_chunk:
        result.append(second_chunk)
    return result or [cleaned]


def _split_semantic_turns(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return []

    markers = [
        "Проще говоря,",
        "Для читателя здесь",
        "Для читателя это",
        "Для рынка это проходит через:",
        "Для рынка здесь важно",
        "Сейчас смотреть стоит прежде всего на:",
        "Сейчас имеет смысл смотреть на:",
        "Что должно проясниться дальше:",
        "Вывод:",
        "Вывод здесь такой:",
        "Короткий вывод:",
    ]

    if format_type in {"macro_digest", "macro_note", "market_note"}:
        markers.extend(
            [
                "По базовому и риск-сценарию расклад такой:",
                "По базовому и риск-сценарию расклад сейчас такой:",
                "По сценариям расклад такой:",
                "Если перейти от общей картины к цифрам,",
                "Если переходить от фактов к сценарию,",
                "Если смотреть на это уже как на сценарий,",
                "Если собирать это в конкретные ориентиры,",
                "Если разбирать заявление не по заголовку,",
                "Если проверять этот сигнал по рынку,",
                "Если смотреть только на числа,",
                "Если собрать базовый и риск-сценарий вместе,",
                "Если смотреть глубже,",
                "Второй слой смысла здесь",
                "Кроме прямого сюжета,",
                "Кроме самой цены нефти,",
                "Держать в фокусе здесь стоит",
                "Если переводить это на более практический язык,",
                "Если собрать практический смысл,",
                "Смысл такого прогноза",
                "Смысл здесь не",
                "Быстрее всего рынок покажет это",
                "Быстрее всего эта логика проявится",
                "Главные рыночные точки здесь такие:",
                "По ключевым ориентирам картина такая.",
                "По ключевым цифрам расклад такой.",
                "Если смотреть, подтверждает ли рынок эту историю,",
            ]
        )

    result = cleaned
    for marker in markers:
        result = result.replace(f" {marker}", f"\n\n{marker}")

    parts = [part.strip() for part in result.split("\n\n") if part.strip()]
    return parts or [cleaned]


def _needs_transition(text):
    cleaned = text.strip().lower()
    if not cleaned:
        return False

    known_openings = [
        "если",
        "для читателя",
        "для рынка",
        "кроме прямого сюжета",
        "вывод",
        "короткий вывод",
        "для нас вывод",
        "пока вывод",
        "сейчас смотреть",
        "что должно",
        "по сути",
        "смысл",
        "нерв темы",
        "держать в фокусе",
        "если разбирать",
        "если собирать это",
        "если смотреть только",
        "если собрать базовый",
        "быстрее всего рынок",
        "главные рыночные точки",
    ]
    return not any(cleaned.startswith(item) for item in known_openings)


def _macro_transition(index, paragraph):
    cleaned = paragraph.strip()
    lowered = cleaned.lower()

    if index == 1 and _needs_transition(cleaned):
        return f"Но важнее другое: {cleaned[:1].lower() + cleaned[1:]}"

    if lowered.startswith("если смотреть на сам материал через цифры"):
        return cleaned.replace(
            "Если смотреть на сам материал через цифры,",
            "В цифрах история выглядит так:",
            1,
        )

    if lowered.startswith("в цифрах эта история выглядит так"):
        return cleaned.replace(
            "В цифрах эта история выглядит так:",
            "В цифрах история выглядит так:",
            1,
        )

    if lowered.startswith("если разделить базовый и риск-сценарий"):
        return cleaned.replace(
            "Если разделить базовый и риск-сценарий, получается следующее:",
            "По базовому и риск-сценарию расклад сейчас такой:",
            1,
        )

    if lowered.startswith("по сценарию картина такая"):
        return cleaned.replace(
            "По сценарию картина такая:",
            "Сценарно история выглядит так:",
            1,
        )

    if lowered.startswith("если смотреть глубже"):
        return cleaned.replace(
            "Если смотреть глубже,",
            "Есть и второй важный слой:",
            1,
        )

    if lowered.startswith("если идти на слой глубже"):
        return cleaned.replace(
            "Если идти на слой глубже,",
            "Есть и второй важный слой:",
            1,
        )

    if lowered.startswith("для читателя здесь важнее всего"):
        return cleaned.replace(
            "Для читателя здесь важнее всего то, что",
            "Для читателя это важно потому, что",
            1,
        )

    if lowered.startswith("сейчас смотреть стоит прежде всего на"):
        return cleaned.replace(
            "Сейчас смотреть стоит прежде всего на:",
            "На рынке это в первую очередь стоит сверять по таким точкам:",
            1,
        )

    if lowered.startswith("вывод здесь такой:"):
        return cleaned.replace(
            "Вывод здесь такой:",
            "Если собрать все в один вывод, то",
            1,
        )

    if lowered.startswith("для нас вывод здесь такой:"):
        return cleaned.replace(
            "Для нас вывод здесь такой:",
            "Если собрать все в один вывод, для нас он такой:",
            1,
        )

    return cleaned


def _macro_transition_with_cadence(index, paragraph, cadence):
    cleaned = _macro_transition(index, paragraph)
    if cadence == "firm":
        cleaned = cleaned.replace("Отсюда и следующая важная вещь:", "И здесь проявляется следующая ключевая вещь:", 1)
    elif cadence == "explainer":
        cleaned = cleaned.replace("Отсюда и следующая важная вещь:", "Если разложить это дальше, получается следующая важная вещь:", 1)
        if index == 2 and cleaned.startswith("Проще говоря,"):
            cleaned = cleaned.replace("Проще говоря,", "Если перевести это на человеческий язык,", 1)
    elif cadence == "balanced":
        if index == 2 and cleaned.startswith("Проще говоря,"):
            cleaned = cleaned.replace("Проще говоря,", "Если перевести это в более прикладной смысл,", 1)
    return cleaned


def _watchlist_transition(index, paragraph):
    cleaned = paragraph.strip()
    lowered = cleaned.lower()

    if index == 1 and _needs_transition(cleaned):
        return f"Пока картина читается так: {cleaned[:1].lower() + cleaned[1:]}"

    if lowered.startswith("что должно проясниться дальше"):
        return cleaned.replace(
            "Что должно проясниться дальше:",
            "Чтобы сделать вывод увереннее, нужно дождаться вот чего:",
            1,
        )

    if lowered.startswith("пока здесь важнее дисциплина наблюдения"):
        return cleaned.replace(
            "Пока здесь важнее дисциплина наблюдения, чем сильный тезис.",
            "Здесь пока важнее спокойно наблюдать, чем делать сильный тезис раньше времени.",
            1,
        )

    return cleaned


def _watchlist_transition_with_cadence(index, paragraph, cadence):
    cleaned = _watchlist_transition(index, paragraph)
    if cadence == "compact":
        cleaned = cleaned.replace("Пока картина читается так:", "Пока история читается так:", 1)
    elif cadence == "cautious":
        cleaned = cleaned.replace("Пока картина читается так:", "Пока предварительная картина читается так:", 1)
    return cleaned


def _short_transition(index, paragraph):
    cleaned = paragraph.strip()
    lowered = cleaned.lower()

    if index == 1 and _needs_transition(cleaned):
        return f"Для рынка это важно потому, что {cleaned[:1].lower() + cleaned[1:]}"

    if lowered.startswith("смотреть дальше на"):
        return cleaned.replace(
            "Смотреть дальше на:",
            "Дальше рынок будет сверять историю по таким точкам:",
            1,
        )

    if lowered.startswith("короткий вывод такой:"):
        return cleaned.replace(
            "Короткий вывод такой:",
            "Если совсем коротко, вывод такой:",
            1,
        )

    return cleaned


def _short_transition_with_cadence(index, paragraph, cadence):
    cleaned = _short_transition(index, paragraph)
    if cadence == "compact":
        cleaned = cleaned.replace("Для рынка это важно потому, что", "Для рынка это важно, потому что", 1)
    return cleaned


def _rebalance_paragraph_rhythm(paragraphs, format_type, cadence):
    if not paragraphs:
        return paragraphs

    rebalanced = []
    for index, paragraph in enumerate(paragraphs):
        current = paragraph.strip()
        if not current:
            continue

        if (
            format_type == "macro_digest"
            and len(current) > 520
            and not current.startswith(("Вывод", "Ключевой вывод", "Если собрать это"))
        ):
            sentences = re.split(r"(?<=[.!?])\s+", current)
            if len(sentences) >= 5:
                pivot = 2 if cadence == "explainer" else 3
                first = " ".join(sentences[:pivot]).strip()
                second = " ".join(sentences[pivot:]).strip()
                if first:
                    rebalanced.append(first)
                if second:
                    rebalanced.append(second)
                continue

        if (
            format_type == "watchlist_note"
            and index == 0
            and len(current) > 220
        ):
            parts = current.split(" Пока ", 1)
            if len(parts) == 2:
                rebalanced.append(parts[0].strip())
                rebalanced.append(("Пока " + parts[1]).strip())
                continue

        rebalanced.append(current)

    return rebalanced


def _apply_global_replacements(text):
    replacements = [
        ("Для читателя важнее всего вот что: Такой материал", "Для читателя это важно потому, что такой материал"),
        ("Для читателя здесь важнее всего то, что такой материал", "Для читателя это важно потому, что такой материал"),
        ("Если смотреть на сам материал через цифры, картина такая: Если", "Ключевые цифры здесь такие:"),
        ("Вывод: Это", "Вывод: это"),
        ("Вывод: Такой", "Вывод: такой"),
        ("Вывод: Ключевой", "Вывод: ключевой"),
        ("Вывод здесь такой: Это", "Вывод здесь такой: это"),
        ("Вывод здесь такой: Такой", "Вывод здесь такой: такой"),
        ("Вывод здесь такой: Ключевой", "Вывод здесь такой: ключевой"),
        ("Если собрать все вместе, вывод такой: Это", "Если собрать все вместе, вывод такой: это"),
        ("Если собрать все вместе, вывод такой: Такой", "Если собрать все вместе, вывод такой: такой"),
        ("Если собрать все вместе, вывод такой: Ключевой", "Если собрать все вместе, вывод такой: ключевой"),
        ("По сценарию картина такая: Базовый сценарий", "Сценарно история выглядит так: базовый сценарий"),
        ("Если разделить базовый и риск-сценарий, получается следующее: Базовый сценарий", "По базовому и риск-сценарию расклад сейчас такой: базовый сценарий"),
        ("Второй слой смысла здесь в том, что EIA", "Второй слой смысла здесь в том, что прогноз EIA"),
        ("Сейчас смотреть стоит прежде всего на:", "Сейчас смотреть стоит прежде всего на:"),
        ("мировые условия для кредита и риска и аппетит к риску", "мировые условия для кредита, доллара и аппетита к риску"),
        ("На этом месте сухой прогноз уже превращается в рыночный сигнал.", "Именно здесь сухой прогноз превращается в рыночный сигнал."),
        ("Вот в этом месте история и становится по-настоящему рыночной.", "Именно в этом месте история становится по-настоящему рыночной."),
        ("Если убрать весь шум и оставить суть, картина такая:", "Смысл этого сюжета сейчас в том, что"),
        ("Если убрать шум и оставить суть, картина такая:", "Смысл этого сюжета сейчас в том, что"),
        ("Если идти не от шума, а от сути, картина такая:", "Смысл этого сюжета сейчас в том, что"),
        ("Если разложить это дальше, получается следующая важная вещь:", "Дальше важно вот что:"),
        ("Если идти дальше по логике материала, получается важная вещь:", "Дальше важно вот что:"),
        ("Дальше важно не потерять сами опоры материала:", "Главные опоры здесь такие:"),
        ("И здесь проявляется следующая ключевая вещь:", "Но важнее другое:"),
        ("Цепочка здесь выглядит так:", "Для рынка сигнал идет по такой цепочке:"),
        ("Если перейти от общей картины к цифрам,", "В цифрах история выглядит так:"),
        ("Если смотреть на сам материал через цифры, картина такая:", "Ключевые цифры здесь такие:"),
        ("По сценарию картина такая:", "Сценарно история выглядит так:"),
        ("Если разделить базовый и риск-сценарий, получается следующее:", "По базовому и риск-сценарию расклад сейчас такой:"),
        ("Если идти на слой глубже,", "Есть и второй важный слой:"),
        ("Если смотреть глубже, здесь есть еще один важный пласт:", "Есть и второй важный слой:"),
        ("В цифрах история выглядит так: картина такая:", "В цифрах история выглядит так:"),
        ("Есть и второй важный слой: здесь есть еще один важный пласт:", "Есть и второй важный слой:"),
        ("Но важнее другое: кроме прямого сюжета, здесь важно и другое:", "Кроме прямого сюжета, важно и другое:"),
        ("По базовому и риск-сценарию расклад сейчас такой: базовый сценарий EIA сейчас такой:", "По базовому и риск-сценарию расклад сейчас такой:"),
        ("Сценарно история выглядит так: базовый сценарий EIA сейчас такой:", "Сценарно история выглядит так:"),
        ("Такой материал нужен читателю не ради одной цифры по Brent, а чтобы быстро собрать в голове базовый сценарий, риск-сценарий и понять, почему энергорынок потом приходит в цены, валюту и стоимость денег.", "Смысл такого прогноза не в одной цифре по Brent, а в том, чтобы быстро собрать базовый и риск-сценарий и понять, как энергорынок потом переходит в цены, валюту и стоимость денег."),
        ("Есть и второй важный слой: Смысл", "Есть и второй важный слой: смысл"),
        ("Если переводить это на более практический язык, получается так:", "Если переводить это на более практический язык, смысл такой:"),
        ("Если рынок всерьез начнет", "Если этот сдвиг закрепится,"),
    ]
    result = text or ""
    for old, new in replacements:
        result = result.replace(old, new)
    result = re.sub(r"(смысл такой:)\s*Смысл\b", r"\1 смысл", result)
    result = re.sub(r"\s+([,:;.])", r"\1", result)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip()


def _opening_family(paragraph):
    cleaned = _clean_text(paragraph).lower()
    if not cleaned:
        return ""
    families = [
        ("opening_tension", ["нерв темы", "главное в этой истории", "главный сдвиг", "смысл этого сюжета", "у этой сырьевой истории"]),
        ("opening_market", ["для рынка", "рынок быстрее", "рынок здесь", "рынок будет"]),
        ("reader", ["для читателя", "если переводить это", "в практическом смысле", "если говорить совсем"]),
        ("scenario", ["по базовому и риск", "по сценариям", "сценарно история"]),
        ("numbers", ["ключевые цифры", "в цифрах", "по цифрам"]),
        ("secondary", ["кроме", "есть и второй", "у этой истории есть", "за пределами"]),
        ("watch", ["на рынке это", "сейчас за этой историей", "если проверять этот", "рынок здесь лучше"]),
        ("conclusion", ["вывод", "короткий вывод", "если собрать все"]),
    ]
    for family, markers in families:
        if any(cleaned.startswith(marker) for marker in markers):
            return family
    return cleaned.split()[0]


def _rewrite_family_for_run(paragraph, family, nth):
    current = paragraph
    rewrite_map = {
        "opening_tension": [
            ("Главное в этой истории сейчас вот что:", "Если собрать историю без лишнего шума, главное вот что:"),
            ("Смысл этого сюжета сейчас в том, что", "Если идти от сути, а не от шума, то"),
            ("У этой сырьевой истории сейчас двойная логика:", "В этой сырьевой истории сейчас важно сразу держать в голове две вещи:"),
            ("Формально решение выглядит нейтрально, но рынок будет читать его через то, что", "Если смотреть не на заголовок, а на рыночный смысл, то"),
        ],
        "reader": [
            ("Для читателя это важно потому, что", "В практическом смысле это важно потому, что"),
            ("Смысл такого прогноза не в одной цифре по Brent, а в том, чтобы", "Практический смысл такого прогноза в том, чтобы"),
            ("Смысл здесь не в", "По сути для читателя важно не"),
        ],
        "watch": [
            ("На рынке это стоит сверять по таким точкам:", "По рынку эту историю лучше проверять по таким точкам:"),
            ("Быстрее всего рынок покажет это в таких точках:", "Главные рыночные точки здесь такие:"),
            ("Если проверять этот сигнал по рынку, смотреть стоит на следующее:", "Если смотреть, подтверждает ли рынок этот сигнал, точки такие:"),
        ],
        "secondary": [
            ("Кроме прямого сюжета, важно и другое:", "Но первым слоем эта история не заканчивается:"),
            ("У этой истории есть и второй, менее очевидный слой:", "Есть и еще один слой, без которого картина будет неполной:"),
            ("Держать в фокусе здесь стоит несколько вещей:", "У этой истории есть еще несколько опор, без которых картина распадается:"),
        ],
        "scenario": [
            ("По базовому и риск-сценарию расклад такой:", "Если собирать базовый и риск-сценарий вместе, картина такая:"),
            ("Если собрать базовый и риск-сценарий вместе, картина такая.", "По сценариям история сейчас раскладывается так:"),
        ],
        "conclusion": [
            ("Вывод:", "Итог здесь такой:"),
            ("Вывод здесь такой:", "Если собрать итог без лишнего шума, то"),
            ("Если собрать все вместе, вывод такой:", "Если стянуть все в один итог, получается следующее:"),
        ],
    }

    for old, new in rewrite_map.get(family, []):
        if current.startswith(old):
            return current.replace(old, new, 1)
    return current


def _apply_run_level_rhetorical_memory(paragraphs, format_type):
    if not paragraphs:
        return paragraphs

    bucket = _RUN_RHETORICAL_MEMORY.setdefault(format_type, {})
    adjusted = []
    for paragraph in paragraphs:
        family = _opening_family(paragraph)
        seen = bucket.get(family, 0)
        current = paragraph
        if seen >= 1:
            current = _rewrite_family_for_run(current, family, seen + 1)
        bucket[family] = seen + 1
        adjusted.append(current)
    return adjusted


def _soften_extra_colons(paragraph):
    if paragraph.count(":") <= 1:
        return paragraph
    allowed_starts = [
        "По базовому и риск-сценарию",
        "Сценарно история",
        "Кроме прямого сюжета",
        "Если переводить это",
        "В практическом смысле",
        "Есть и второй важный слой",
        "Если собрать практический смысл",
    ]
    if not any(paragraph.startswith(prefix) for prefix in allowed_starts):
        return paragraph
    head, tail = paragraph.split(":", 1)
    tail = tail.strip()
    tail = re.sub(r":\s*", ". ", tail, count=max(0, paragraph.count(":") - 1))
    return f"{head}: {tail}".strip()


def _compress_service_repetition(paragraph):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    replacements = [
        (r"смысл такой:\s*смысл", "смысл такой:"),
        (r"важно и другое:\s*важно", "важно и другое:"),
        (r"здесь важно и другое:\s*здесь", "здесь важно и другое:"),
        (r"сейчас такой:\s*сейчас", "сейчас такой:"),
        (r"Нефтяной сюжет здесь не живет сам по себе:\s*он", "Нефтяной сюжет не живет сам по себе: он"),
    ]
    result = cleaned
    for pattern, replacement in replacements:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)

    if re.match(
        r"^Если переводить это на более практический язык,\s*смысл такой:",
        result,
        flags=re.IGNORECASE,
    ):
        result = re.sub(
            r"^Если переводить это на более практический язык,\s*смысл такой:",
            "В практическом смысле это значит следующее:",
            result,
            flags=re.IGNORECASE,
        )

    if re.match(
        r"^Кроме прямого сюжета,\s*здесь важно и другое:",
        result,
        flags=re.IGNORECASE,
    ):
        result = re.sub(
            r"^Кроме прямого сюжета,\s*здесь важно и другое:",
            "Кроме прямого сюжета, важно и другое:",
            result,
            flags=re.IGNORECASE,
        )

    if re.match(
        r"^По базовому и риск-сценарию расклад такой:",
        result,
        flags=re.IGNORECASE,
    ) and result.count(":") > 1:
        result = _soften_extra_colons(result)

    return result


def _enforce_document_rhetorical_budget(text, format_type):
    paragraphs = [part.strip() for part in (text or "").split("\n\n") if part.strip()]
    if not paragraphs:
        return text

    normalized_openings = {}
    family_budget = {}
    service_budget = {
        "здесь": 0,
        "сейчас": 0,
        "смысл": 0,
        "важно": 0,
    }
    adjusted = []

    opening_rewrites = {
        "Нерв темы сейчас в том, что": "Главное в этой истории сейчас вот что:",
        "Смысл этого сюжета сейчас в том, что": "Если собрать суть без лишнего шума, получается следующее:",
        "Но важнее другое:": "Отдельно здесь важно и другое:",
        "Для рынка это проходит через:": "Каналы передачи здесь такие:",
        "На рынке это стоит сверять по таким точкам:": "Рынок здесь лучше всего читать по таким точкам:",
        "Если переводить это на более практический язык, смысл такой:": "В практическом смысле история такая:",
        "Для читателя это важно потому, что": "Для читателя практический смысл здесь в том, что",
    }

    for paragraph in paragraphs:
        current = paragraph
        first_words = " ".join(_clean_text(paragraph).split()[:5])
        normalized = first_words.lower()
        family = _opening_family(paragraph)

        if normalized in normalized_openings:
            for old, new in opening_rewrites.items():
                if current.startswith(old):
                    current = current.replace(old, new, 1)
                    break
        normalized_openings[normalized] = normalized_openings.get(normalized, 0) + 1
        family_budget[family] = family_budget.get(family, 0) + 1

        if family_budget[family] >= 2:
            family_rewrites = {
                "opening_tension": [
                    ("Главное в этой истории сейчас вот что:", "Если собрать историю без лишнего шума, главное вот что:"),
                    ("Смысл этого сюжета сейчас в том, что", "Если идти от сути, а не от шума, то"),
                    ("Но важнее другое:", "Отдельно стоит вынести и другую вещь:"),
                ],
                "reader": [
                    ("Для читателя это важно потому, что", "Для читателя практический смысл здесь в том, что"),
                    ("Если переводить это на более практический язык, смысл такой:", "Если собрать практический смысл, получается так:"),
                    ("В практическом смысле история такая:", "Если переводить это уже в прикладной план, история такая:"),
                ],
                "watch": [
                    ("На рынке это стоит сверять по таким точкам:", "По рынку эту историю лучше проверять по таким точкам:"),
                    ("Рынок здесь лучше всего читать по таким точкам:", "Главные рыночные точки здесь такие:"),
                ],
                "secondary": [
                    ("Кроме прямого сюжета, важно и другое:", "Но этим первый слой истории не заканчивается:"),
                    ("Есть и второй важный слой:", "Есть и еще один слой, без которого картина будет неполной:"),
                ],
            }
            for old, new in family_rewrites.get(family, []):
                if current.startswith(old):
                    current = current.replace(old, new, 1)
                    break

        lowered = current.lower()
        for token in service_budget:
            service_budget[token] += lowered.count(f" {token} ") + lowered.startswith(f"{token} ")

        if current.count(":") >= 2:
            current = _soften_extra_colons(current)

        current = _compress_service_repetition(current)

        adjusted.append(current)

    result = "\n\n".join(adjusted)

    if service_budget["здесь"] >= 4:
        result = result.replace(" здесь ", " ", 1)
        result = result.replace("Здесь ", "", 1)
    if service_budget["сейчас"] >= 4:
        result = result.replace(" сейчас ", " ", 1)
        result = result.replace("Сейчас ", "", 1)

    return result.strip()


def _sanitize_structural_collisions(paragraph):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    collision_patterns = [
        (
            r"(По базовому и риск-сценарию расклад сейчас такой:)\s*Базовый сценарий(?: [^:]{0,30})? сейчас такой:\s*",
            r"\1 ",
        ),
        (
            r"(По базовому и риск-сценарию расклад такой:)\s*Базовый сценарий(?: [^:]{0,30})? сейчас такой:\s*",
            r"\1 ",
        ),
        (
            r"(Сценарно история выглядит так:)\s*Базовый сценарий(?: [^:]{0,30})? сейчас такой:\s*",
            r"\1 ",
        ),
        (
            r"(Ключевые цифры здесь такие:)\s*В цифрах история выглядит так:\s*",
            r"\1 ",
        ),
        (
            r"(В цифрах история выглядит так:)\s*Ключевые цифры здесь такие:\s*",
            r"\1 ",
        ),
    ]

    for pattern, replacement in collision_patterns:
        cleaned = re.sub(pattern, replacement, cleaned)

    if cleaned.startswith("Если переводить это на более практический язык, получается так:"):
        cleaned = cleaned.replace(
            "Если переводить это на более практический язык, получается так:",
            "Если переводить это на более практический язык, смысл такой:",
            1,
        )

    if cleaned.startswith("Если перевести это в более прикладной смысл,"):
        cleaned = cleaned.replace(
            "Если перевести это в более прикладной смысл,",
            "Если перевести это в более прикладной смысл,",
            1,
        )
        if cleaned.count(":") >= 2:
            cleaned = cleaned.replace(
                "Если перевести это в более прикладной смысл,",
                "Если перевести это в более прикладной смысл,",
                1,
            )

    if cleaned.startswith("Кроме прямого сюжета, здесь важен и следующий слой:"):
        cleaned = cleaned.replace(
            "Кроме прямого сюжета, здесь важен и следующий слой:",
            "Кроме прямого сюжета, здесь важно и другое:",
            1,
        )

    if cleaned.startswith("Но важнее другое: кроме прямого сюжета, здесь важно и другое:"):
        cleaned = cleaned.replace(
            "Но важнее другое: кроме прямого сюжета, здесь важно и другое:",
            "Кроме прямого сюжета, важно и другое.",
            1,
        )

    if cleaned.startswith("Если переводить это на более практический язык, смысл такой: Смысл"):
        cleaned = cleaned.replace(
            "Если переводить это на более практический язык, смысл такой: Смысл",
            "Если переводить это на более практический язык, смысл такой: смысл",
            1,
        )

    cleaned = cleaned.replace(
        "Кроме прямого сюжета, здесь важно и другое: Нефтяной сюжет",
        "Кроме прямого сюжета, здесь важно и другое: нефтяной сюжет",
    )
    cleaned = cleaned.replace(
        "Если переводить это на более практический язык, смысл такой: Смысл",
        "Если переводить это на более практический язык, смысл такой: смысл",
    )

    if cleaned.startswith("Есть и второй важный слой:") and cleaned.count(":") >= 2:
        cleaned = cleaned.replace("Есть и второй важный слой:", "Есть и второй важный слой.", 1)

    cleaned = re.sub(r":\s*([А-ЯЁ][а-яё]+)\s+сейчас\s+такой:", r": \1:", cleaned)
    cleaned = re.sub(r"\.\s*([а-яё])", lambda m: ". " + m.group(1), cleaned)
    return cleaned.strip()


def _sanitize_service_scaffolding(paragraph):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    replacements = [
        (
            "По базовому и риск-сценарию расклад сейчас такой:",
            "По базовому и риск-сценарию расклад такой:",
        ),
        (
            "Если смотреть на сценарии, видно следующее:",
            "По сценариям расклад такой:",
        ),
        (
            "Кроме прямого сюжета, здесь важен и следующий слой:",
            "Кроме прямого сюжета, здесь важно и другое:",
        ),
        (
            "Если переводить это на более практический язык, смысл такой:",
            "Если переводить это на более практический язык, смысл такой:",
        ),
        (
            "Если перевести это в более прикладной смысл,",
            "Если перевести это в более прикладной смысл,",
        ),
        (
            "На рынке это в первую очередь стоит сверять по таким точкам:",
            "На рынке это стоит сверять по таким точкам:",
        ),
        (
            "энергетический шок проходит в более широкую макрокартину",
            "энергетический шок потом передается в более широкую макрокартину",
        ),
    ]
    for old, new in replacements:
        cleaned = cleaned.replace(old, new)

    if cleaned.count(":") >= 2:
        cleaned = _soften_extra_colons(cleaned)

    return cleaned.strip()


def _apply_signature_moves(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    profile = get_writing_profile()
    signature = profile.get("signature_moves", {})
    contrast_moves = signature.get("contrast_moves", [])
    recurring_constructs = signature.get("recurring_constructs", [])

    if format_type == "macro_digest":
        if cleaned.startswith("И это важно не само по себе, а потому что"):
            return cleaned

        if (
            cleaned.startswith("Если рынок всерьез начнет")
            and contrast_moves
        ):
            return f"На поверхности это может выглядеть как обычная рыночная реакция, но главный сигнал здесь глубже: {cleaned[:1].lower() + cleaned[1:]}"

        if (
            cleaned.startswith("Именно по этим точкам")
            and recurring_constructs
        ):
            return cleaned.replace(
                "Именно по этим точкам",
                "Рынок будет проверять эту историю именно по таким точкам",
                1,
            )

    if format_type == "short_note":
        if cleaned.startswith("Рынок здесь зацепится за это потому, что"):
            return cleaned.replace(
                "Рынок здесь зацепится за это потому, что",
                "Смысл тут не в заголовке, а в том, что",
                1,
            )

    if format_type == "watchlist_note":
        if cleaned.startswith("Если держать дисциплину и не забегать вперед"):
            return cleaned.replace(
                "Если держать дисциплину и не забегать вперед,",
                "Важный момент, который здесь легко упустить: если держать дисциплину и не забегать вперед,",
                1,
            )

    return cleaned


def _apply_narrative_tension(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    profile = get_writing_profile()
    tension = profile.get("narrative_tension", {})
    if not tension.get("enabled", False):
        return cleaned

    if format_type == "macro_digest":
        if cleaned.startswith("И вот здесь у темы начинается самое важное:"):
            return cleaned.replace(
                "И вот здесь у темы начинается самое важное:",
                "И вот здесь у темы начинается главное, что рынок легко может недооценить:",
                1,
            )
        if cleaned.startswith("Но важнее другое:"):
            return cleaned
        if cleaned.startswith("Отсюда и следующая важная вещь:"):
            return cleaned.replace(
                "Отсюда и следующая важная вещь:",
                "Отсюда и следующая важная вещь, которую обычно недооценивают:",
                1,
            )

    if format_type == "watchlist_note":
        if cleaned.startswith("Пока история читается так:"):
            return cleaned.replace(
                "Пока история читается так:",
                "Пока история читается так, и это как раз тот момент, где легко сделать вывод раньше времени:",
                1,
            )

    return cleaned


def _apply_delivery_mode(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    profile = get_writing_profile()
    delivery_modes = profile.get("delivery_modes", {})
    mode = delivery_modes.get(format_type, "")

    if format_type == "macro_digest" and mode == "slow_thinking":
        cleaned = cleaned.replace(
            "Если убрать весь шум и оставить суть, картина такая:",
            "Если идти не от шума, а от сути, картина такая:",
            1,
        )

    if format_type == "short_note" and mode == "market_alert":
        cleaned = cleaned.replace(
            "Если совсем коротко, произошло вот что:",
            "Быстрый сигнал здесь такой:",
            1,
        )

    if format_type == "watchlist_note" and mode == "disciplined_pause":
        cleaned = cleaned.replace(
            "Здесь пока важнее аккуратно зафиксировать сюжет, чем торопиться с сильным выводом:",
            "Здесь сейчас важнее выдержать паузу и аккуратно зафиксировать сюжет, чем торопиться с сильным выводом:",
            1,
        )

    if format_type == "market_note" and mode == "sharp_take":
        cleaned = cleaned.replace(
            "Если смотреть на это глазами рынка, важнее всего следующее:",
            "Если смотреть на это глазами рынка, главный тезис здесь такой:",
            1,
        )

    return cleaned


def _apply_hard_edit(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    replacements = [
        ("довольно сложную картину", "сложную картину"),
        ("все еще остается", "остается"),
        ("уже появился голос", "появился голос"),
        ("все еще предполагает", "предполагает"),
        ("все еще не описывает", "не описывает"),
        ("именно по таким точкам", "по таким точкам"),
    ]
    for old, new in replacements:
        cleaned = cleaned.replace(old, new)

    if format_type in {"macro_digest", "short_note", "watchlist_note"}:
        cleaned = cleaned.replace("в первую очередь ", "")
        cleaned = cleaned.replace("сейчас ", "сейчас ", 1)

    if format_type == "macro_digest":
        cleanup_pairs = [
            ("не просто новый прогноз, а целую карту", "карту"),
            ("не просто новый прогноз, а", ""),
            ("в этом материале ", ""),
            ("самого материала", "прогноза"),
            ("опоры материала", "опоры"),
            ("материал читается так", "история читается так"),
            ("это материал не только", "это не только"),
            ("такой материал", "такой прогноз"),
            ("если разложить это дальше,", "дальше"),
        ]
        for old, new in cleanup_pairs:
            cleaned = cleaned.replace(old, new)

    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip()


def _apply_literary_density(paragraph, format_type, cadence):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    writing_profile = get_writing_profile()
    preferred_authorial_moves = " ".join(
        writing_profile.get("preferred_authorial_moves", [])
    ).lower()

    if format_type == "macro_digest":
        cleaned = cleaned.replace(
            "Важный сигнал в том, что",
            "И это важно не само по себе, а потому что",
            1,
        )
        cleaned = cleaned.replace(
            "То есть рынок получает не только историю про страх, но и намек на будущий ответ со стороны предложения, в том числе через добычу в США.",
            "То есть рынок получает не просто историю про страх, а еще и намек на будущий ответ со стороны предложения, в том числе через добычу в США.",
            1,
        )
        cleaned = cleaned.replace(
            "Это потом проявляется и в курсе валют, и в стоимости кредита, и в том, как инвесторы оценивают акции и облигации.",
            "Дальше это уже проявляется и в курсе валют, и в стоимости кредита, и в том, как инвесторы заново оценивают акции и облигации.",
            1,
        )
        if cadence == "firm":
            cleaned = cleaned.replace(
                "И вот здесь начинается самое важное:",
                "И вот здесь у темы начинается самое важное:",
                1,
            )
        elif cadence == "explainer":
            cleaned = cleaned.replace(
                "Если перевести это в обычный человеческий язык,",
                "Если совсем убрать макроязык и сказать по-человечески,",
                1,
            )
        if "сначала назвать нерв темы" in preferred_authorial_moves:
            cleaned = cleaned.replace(
                "Если убрать шум и оставить суть, картина такая:",
                "Если убрать весь шум и оставить суть, картина такая:",
                1,
            )

    if format_type == "short_note":
        cleaned = cleaned.replace(
            "Нерв темы здесь в том,",
            "Главный нерв темы здесь в том,",
            1,
        )
        cleaned = cleaned.replace(
            "Следующий шаг здесь уже за новыми цифрами и реакцией рынка.",
            "Дальше уже важно не гадать, а смотреть на новые цифры и на реакцию рынка.",
            1,
        )

    if format_type == "watchlist_note":
        cleaned = cleaned.replace(
            "Пока история читается так:",
            "Пока эта история читается так:",
            1,
        )
        cleaned = cleaned.replace(
            "Пока здесь важнее всего спокойно понять следующее:",
            "Пока здесь важнее всего спокойно разобрать следующее:",
            1,
        )
        cleaned = cleaned.replace(
            "Решающий вывод здесь лучше оставлять уже на момент подтверждения, а не раньше.",
            "Решающий вывод здесь лучше оставлять на момент подтверждения, а не вытаскивать его раньше времени.",
            1,
        )

    return cleaned


def _apply_authorial_stance(paragraph, format_type, cadence):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    writing_profile = get_writing_profile()
    preferred_argument_moves = " ".join(
        writing_profile.get("preferred_argument_moves", [])
    ).lower()
    stance_modes = writing_profile.get("stance_modes", {})
    stance = stance_modes.get(format_type, "")

    if format_type == "macro_digest" and stance == "interpretive_author":
        if (
            cleaned.startswith("Если рынок всерьез начнет")
            and "мягко спорить с поверхностным рыночным чтением" in preferred_argument_moves
        ):
            cleaned = cleaned.replace(
                "Если рынок всерьез начнет",
                "И здесь важно не упростить картину: если рынок всерьез начнет",
                1,
            )
        if cleaned.startswith("Вывод:"):
            cleaned = cleaned.replace(
                "Вывод:",
                "Если собрать авторский вывод без лишнего шума, то",
                1,
            )
        if cleaned.startswith("Именно по этим точкам рынок сейчас и будет проверять эту историю:"):
            cleaned = cleaned.replace(
                "Именно по этим точкам рынок сейчас и будет проверять эту историю:",
                "Именно по этим точкам и станет видно, подтверждает ли рынок эту историю:",
                1,
            )

    if format_type == "short_note" and stance == "signal_first":
        if cleaned.startswith("Рынок здесь будет смотреть на это потому, что"):
            cleaned = cleaned.replace(
                "Рынок здесь будет смотреть на это потому, что",
                "Рынок здесь зацепится за это потому, что",
                1,
            )
        if cleaned.startswith("Если совсем коротко, вывод такой:"):
            cleaned = cleaned.replace(
                "Если совсем коротко, вывод такой:",
                "Если совсем коротко и без лишнего шума, вывод такой:",
                1,
            )

    if format_type == "watchlist_note" and stance == "disciplined_observer":
        if cleaned.startswith("Пока история читается так:"):
            cleaned = cleaned.replace(
                "Пока история читается так:",
                "Если держать дисциплину и не забегать вперед, история пока читается так:",
                1,
            )
        if cleaned.startswith("Чтобы сделать вывод увереннее, нужно дождаться вот чего:"):
            cleaned = cleaned.replace(
                "Чтобы сделать вывод увереннее, нужно дождаться вот чего:",
                "Чтобы не подменить наблюдение готовым тезисом, здесь нужно дождаться вот чего:",
                1,
            )

    if format_type == "market_note" and stance == "clear_market_reader":
        if cleaned.startswith("Для рынка сейчас важнее всего следующее:"):
            cleaned = cleaned.replace(
                "Для рынка сейчас важнее всего следующее:",
                "Если смотреть на это глазами рынка, важнее всего следующее:",
                1,
            )

    return cleaned


def _smooth_paragraph_opening(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    if format_type == "watchlist_note":
        cleaned = cleaned.replace(
            "Тема уже в поле зрения, но для уверенного вывода пока не хватает подтверждения.",
            "Тема уже в поле зрения, но сильный вывод здесь пока делать рано.",
        )
        cleaned = cleaned.replace(
            "Пока рынок будет смотреть на более конкретные детали:",
            "Пока важнее всего понять следующее:",
        )

    if cleaned.startswith("Для читателя здесь важнее всего то, что"):
        cleaned = cleaned.replace(
            "Для читателя здесь важнее всего то, что",
            "Для читателя здесь важнее всего то, что",
            1,
        )

    return cleaned


def _format_conclusion_voice(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    if cleaned.startswith("Вывод:"):
        if format_type == "macro_digest":
            cleaned = cleaned.replace("Вывод:", "Вывод здесь такой:", 1)
        elif format_type == "short_note":
            cleaned = cleaned.replace("Вывод:", "Короткий вывод такой:", 1)
        elif format_type == "watchlist_note":
            cleaned = cleaned.replace("Вывод:", "Пока вывод такой:", 1)

    return cleaned


def _format_conclusion_with_cadence(paragraph, format_type, cadence):
    cleaned = _format_conclusion_voice(paragraph, format_type)
    writing_profile = get_writing_profile()
    conclusion_style = writing_profile.get("conclusion_style", {})
    target_style = conclusion_style.get(format_type, "")
    if format_type == "macro_digest" and cadence == "firm":
        cleaned = cleaned.replace("Вывод здесь такой:", "Ключевой вывод здесь такой:", 1)
    if format_type == "short_note" and cadence == "compact":
        cleaned = cleaned.replace("Короткий вывод такой:", "Если совсем коротко, вывод такой:", 1)
    if format_type == "macro_digest" and target_style == "structural_takeaway":
        cleaned = cleaned.replace("Вывод здесь такой:", "Если собрать все вместе, вывод такой:", 1)
        cleaned = cleaned.replace("Ключевой вывод здесь такой:", "Если собрать все вместе, вывод такой:", 1)
    if format_type == "short_note" and target_style == "compact_takeaway":
        cleaned = cleaned.replace("Короткий вывод такой:", "Если совсем коротко, вывод такой:", 1)
    if format_type == "watchlist_note" and target_style == "cautious_takeaway":
        cleaned = cleaned.replace("Пока вывод такой:", "Пока осторожный вывод такой:", 1)
    return cleaned


def _apply_intonation_direction(paragraph, format_type, cadence):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    writing_profile = get_writing_profile()
    intonation_modes = writing_profile.get("intonation_modes", {})
    mode = intonation_modes.get(format_type, "")

    if format_type == "macro_digest" and mode == "structural_explainer":
        cleaned = cleaned.replace(
            "И здесь проявляется следующая ключевая вещь:",
            "И вот здесь начинается самое важное:",
            1,
        )
        cleaned = cleaned.replace(
            "Если разложить это дальше, получается следующая важная вещь:",
            "Если идти дальше по логике материала, получается важная вещь:",
            1,
        )
        cleaned = cleaned.replace(
            "На рынке это в первую очередь стоит сверять по таким точкам:",
            "Именно по этим точкам рынок сейчас и будет проверять эту историю:",
            1,
        )
        if cadence == "explainer":
            cleaned = cleaned.replace(
                "Проще говоря,",
                "Если перевести это в обычный человеческий язык,",
                1,
            )
        elif cadence == "balanced":
            cleaned = cleaned.replace(
                "Проще говоря,",
                "Если перевести это в более прикладной смысл,",
                1,
            )

    if format_type == "short_note" and mode == "compact_signal":
        cleaned = cleaned.replace(
            "Если коротко, изменилось вот что:",
            "Если совсем коротко, произошло вот что:",
            1,
        )
        cleaned = cleaned.replace(
            "Для рынка это важно, потому что",
            "Рынок здесь будет смотреть на это потому, что",
            1,
        )

    if format_type == "watchlist_note" and mode == "restrained_caution":
        cleaned = cleaned.replace(
            "Сейчас важнее зафиксировать сюжет, чем делать сильный вывод:",
            "Здесь пока важнее аккуратно зафиксировать сюжет, чем торопиться с сильным выводом:",
            1,
        )
        cleaned = cleaned.replace(
            "Пока важнее всего понять следующее:",
            "Пока здесь важнее всего спокойно понять следующее:",
            1,
        )
        cleaned = cleaned.replace(
            "Решающий вывод здесь лучше делать уже по подтверждению.",
            "Решающий вывод здесь лучше оставлять уже на момент подтверждения, а не раньше.",
            1,
        )

    if format_type == "market_note" and mode == "firm_but_clear":
        cleaned = cleaned.replace(
            "Для рынка здесь важно следующее:",
            "Для рынка сейчас важнее всего следующее:",
            1,
        )

    return cleaned


def _enforce_reader_language(paragraph):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    replacements = [
        ("мировые финансовые условия", "мировые условия для кредита и риска"),
        ("отношение к риску во всем мире", "отношение инвесторов к риску во всем мире"),
        ("локальных рынках", "местных рынках"),
        ("долговой рынок", "рынок облигаций"),
    ]
    for old, new in replacements:
        cleaned = cleaned.replace(old, new)
    return cleaned


def _add_author_presence(paragraph, format_type):
    writing_profile = get_writing_profile()
    author_presence = writing_profile.get("author_presence", "")
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    if author_presence != "clear_but_not_overbearing":
        return cleaned

    if format_type == "macro_digest" and cleaned.startswith("Вывод здесь такой:"):
        return cleaned.replace("Вывод здесь такой:", "Для нас вывод здесь такой:", 1)

    if format_type == "watchlist_note" and cleaned.startswith("Пока вывод такой:"):
        return cleaned.replace("Пока вывод такой:", "Для нас пока вывод такой:", 1)

    return cleaned


def _add_author_presence_with_cadence(paragraph, format_type, cadence):
    cleaned = _add_author_presence(paragraph, format_type)
    if not cleaned:
        return cleaned
    writing_profile = get_writing_profile()
    preferred_argument_moves = " ".join(
        writing_profile.get("preferred_argument_moves", [])
    ).lower()

    if format_type == "macro_digest" and cadence == "explainer":
        cleaned = cleaned.replace("Для нас вывод здесь такой:", "Если собрать это в авторский вывод, он такой:", 1)
    if format_type == "watchlist_note" and cadence == "cautious":
        cleaned = cleaned.replace("Пока здесь важнее дисциплина наблюдения, чем сильный тезис.", "Здесь пока важнее выдержать паузу и дождаться подтверждения, чем торопиться с сильным тезисом.", 1)
    if format_type == "macro_digest" and "мягко спорить" in preferred_argument_moves:
        cleaned = cleaned.replace(
            "Для читателя это важно потому, что",
            "Если читать это не поверхностно, а по сути, то для читателя это важно потому, что",
            1,
        )
    return cleaned


def _inject_argument_style(paragraph, format_type):
    cleaned = paragraph.strip()
    if not cleaned:
        return cleaned

    writing_profile = get_writing_profile()
    preferred_argument_moves = " ".join(
        writing_profile.get("preferred_argument_moves", [])
    ).lower()

    if (
        format_type == "macro_digest"
        and cleaned.startswith("Если смотреть глубже,")
        and "отдельно подсвечивать, что здесь структурно, а что шум" in preferred_argument_moves
    ):
        return cleaned.replace(
            "Если смотреть глубже,",
            "Если отделить здесь структурный слой от шума,",
            1,
        )

    if (
        format_type == "macro_digest"
        and cleaned.startswith("Вывод")
        and "объяснять через причинно-следственную цепочку" in preferred_argument_moves
    ):
        return cleaned.replace(
            "Вывод",
            "Если собрать причинно-следственную цепочку, вывод",
            1,
        )

    if (
        format_type == "watchlist_note"
        and cleaned.startswith("Пока предварительная картина читается так:")
        and "отдельно подсвечивать, что здесь структурно, а что шум" in preferred_argument_moves
    ):
        return cleaned.replace(
            "Пока предварительная картина читается так:",
            "Если не путать ранний сигнал с полноценным выводом, картина пока читается так:",
            1,
        )

    if (
        format_type == "short_note"
        and cleaned.startswith("Для рынка это важно")
        and "связывать рыночный сигнал с жизнью читателя" in preferred_argument_moves
    ):
        return cleaned.replace(
            "Для рынка это важно",
            "Для рынка и для читателя это важно",
            1,
        )

    return cleaned


def _shape_paragraph_flow(paragraphs, format_type, cadence):
    shaped = []
    for index, paragraph in enumerate(paragraphs):
        current = paragraph
        if format_type == "macro_digest":
            current = _macro_transition_with_cadence(index, current, cadence)
        elif format_type == "watchlist_note":
            current = _watchlist_transition_with_cadence(index, current, cadence)
        elif format_type == "short_note":
            current = _short_transition_with_cadence(index, current, cadence)
        shaped.append(current)
    return shaped


def apply_writing_reflex(text, format_type):
    paragraphs = _split_paragraphs(text)
    refined = []
    seed = sum(ord(ch) for ch in (text or "")) % 997
    cadence = _pick_cadence(format_type, seed)

    for paragraph in paragraphs:
        current = _dedupe_adjacent_sentences(paragraph)
        current = _smooth_paragraph_opening(current, format_type)
        current = _enforce_reader_language(current)
        current = _format_conclusion_with_cadence(current, format_type, cadence)
        current = _apply_intonation_direction(current, format_type, cadence)
        current = _add_author_presence_with_cadence(current, format_type, cadence)
        current = _inject_argument_style(current, format_type)
        current = _apply_authorial_stance(current, format_type, cadence)
        current = _apply_signature_moves(current, format_type)
        current = _apply_narrative_tension(current, format_type)
        current = _apply_delivery_mode(current, format_type)
        current = _apply_authorial_stance(current, format_type, cadence)
        current = _apply_literary_density(current, format_type, cadence)
        current = _apply_hard_edit(current, format_type)
        current = _sanitize_service_scaffolding(current)
        current = _sanitize_structural_collisions(current)
        for chunk in _split_long_paragraph(current, format_type=format_type, cadence=cadence):
            refined.extend(_split_semantic_turns(chunk, format_type))

    refined = _shape_paragraph_flow(refined, format_type, cadence)
    expanded = []
    for paragraph in refined:
        expanded.extend(_split_semantic_turns(paragraph, format_type))
    refined = expanded
    refined = _apply_run_level_rhetorical_memory(refined, format_type)
    refined = _rebalance_paragraph_rhythm(refined, format_type, cadence)
    result = "\n\n".join(refined).strip()
    result = _enforce_document_rhetorical_budget(result, format_type)
    return _apply_global_replacements(result)
