from author_profile import get_voice_style_preset, get_writing_profile
from codex_brain import build_draft_with_llm, run_codex_editor
from make_post_thesis import is_weak_post_thesis
from writing_school import apply_writing_reflex, get_writing_blueprint
from pathlib import Path
import json
import re


MACRO_DIGEST_ARCHETYPE_STEMS = {
    "policy": {
        "opening_stems": [
            "Главный сдвиг здесь в том, что",
            "Для рынка здесь важнее всего то, что",
            "В этой истории рынок зацепится прежде всего за то, что",
            "Ключевой разворот в этом сюжете в том, что",
            "Формально решение выглядит нейтрально, но рынок будет читать его через то, что",
            "Само решение оставляет ставку без движения, но главный акцент теперь в том, что",
        ],
        "bridge_stems": [
            "Внутри заявления важны несколько вещей:",
            "Сам релиз важен потому, что",
            "Если читать сам текст заявления внимательно, видны несколько важных опор:",
            "Внутри этого решения есть несколько важных акцентов:",
            "Если разбирать заявление не по заголовку, а по сути, важны такие вещи:",
        ],
        "numbers_stems": [
            "В цифрах и формулировках здесь важно следующее:",
            "Ключевые опоры здесь такие:",
            "Если собирать это в конкретные ориентиры, получается следующее:",
            "По ключевым ориентирам картина такая.",
        ],
        "scenario_stems": [
            "Если смотреть на следующий шаг ФРС, расклад такой:",
            "По дальнейшей траектории картина сейчас такая:",
            "Если переводить это в ожидания по следующему шагу, расклад такой:",
            "Дальше рынок будет раскладывать эту историю так:",
        ],
        "secondary_stems": [
            "Отдельно рынок будет читать и следующий слой:",
            "Кроме формального решения, здесь важен и второй слой:",
            "Кроме самой ставки, рынок будет цепляться и за следующий слой:",
            "Есть и дополнительный акцент, который рынок тоже не пропустит:",
        ],
        "reader_stems": [
            "Для читателя это сводится к простому:",
            "Если переводить это в бытовой смысл, получается так:",
            "В более прикладном смысле история такая:",
            "Если убрать язык центробанков и сказать проще, смысл такой:",
        ],
        "market_watch_stems": [
            "Рынок быстрее всего покажет это в таких точках:",
            "Сейчас это лучше всего читать через такие рыночные точки:",
            "Если проверять этот сигнал по рынку, смотреть стоит на следующее:",
            "Быстрее всего эта логика проявится в таких рыночных точках:",
        ],
    },
    "commodity": {
        "opening_stems": [
            "Сейчас в этой истории главное вот что:",
            "У этого сырьевого сюжета сейчас такой нерв:",
            "Главный сдвиг в сырьевой истории сейчас такой:",
            "Если убрать рыночный шум, здесь главное вот что:",
            "У этой сырьевой истории сейчас двойная логика:",
            "В этом прогнозе важна не только цена нефти, а прежде всего то, что",
        ],
        "bridge_stems": [
            "В самом прогнозе важны несколько опор:",
            "Если собрать ключевые факты вместе, получается следующее:",
            "У прогноза сейчас есть несколько ключевых опор:",
            "Держать в фокусе здесь стоит несколько вещей:",
            "Если собрать прогноз в короткую карту, главные опоры такие:",
        ],
        "numbers_stems": [
            "Ключевые цифры по рынку сейчас такие:",
            "В цифрах эта сырьевая история выглядит так:",
            "Если смотреть только на числа, картина сейчас такая:",
            "По ключевым цифрам расклад такой.",
        ],
        "scenario_stems": [
            "По базовому и риск-сценарию расклад такой:",
            "Если смотреть на сценарии, расклад сейчас такой:",
            "Если разложить эту историю на базовый и риск-сценарий, картина такая:",
            "Если собрать базовый и риск-сценарий вместе, картина такая.",
        ],
        "secondary_stems": [
            "Кроме самой цены нефти, важно и другое:",
            "У этой истории есть и второй, менее очевидный слой:",
            "Эта история не ограничивается самой нефтью:",
            "Кроме прямого нефтяного сюжета, здесь есть еще один слой:",
            "За пределами самой нефти здесь есть еще один важный пласт:",
        ],
        "reader_stems": [
            "Для читателя практический смысл здесь такой:",
            "Если переводить это на более прикладной язык, смысл такой:",
            "Если говорить совсем по-простому, смысл здесь такой:",
            "Если собирать это не как прогноз, а как полезную карту для читателя, смысл такой:",
        ],
        "market_watch_stems": [
            "На рынке это лучше всего проверять по таким точкам:",
            "Сейчас за этой историей стоит следить по таким точкам:",
            "Быстрее всего рынок покажет это в таких точках:",
            "Если проверять этот сюжет по рынку, главные точки такие:",
        ],
    },
    "fx": {
        "opening_stems": [
            "В валютной истории сейчас главное вот что:",
            "Здесь нерв темы в том, что",
        ],
        "bridge_stems": [
            "Главные опоры здесь такие:",
            "Если собрать картину вместе, получается следующее:",
        ],
        "numbers_stems": [
            "Ключевые цифры и уровни здесь такие:",
            "По цифрам картина сейчас такая:",
        ],
        "scenario_stems": [
            "По базовому и риск-сценарию расклад такой:",
            "Если смотреть на сценарии, видно следующее:",
        ],
        "secondary_stems": [
            "Кроме движения курса, важно и другое:",
            "Отдельно здесь есть еще один слой:",
        ],
        "reader_stems": [
            "Для читателя это важно потому, что",
            "Если переводить это в практический смысл, получается так:",
        ],
        "market_watch_stems": [
            "На рынке это сейчас лучше всего видно по таким точкам:",
            "Сейчас валютный сюжет стоит сверять по таким точкам:",
        ],
    },
    "general": {
        "opening_stems": [
            "Главное в этой истории сейчас вот что:",
            "Смысл этого сюжета сейчас в том, что",
            "Если собрать историю без лишнего шума, главное вот что:",
            "У этого сюжета главный нерв сейчас такой:",
        ],
        "bridge_stems": [
            "Главные опоры здесь такие:",
            "Если собрать ключевые факты вместе, получается следующее:",
            "Если коротко разложить материал, опоры такие:",
        ],
        "numbers_stems": [
            "Ключевые цифры здесь такие:",
            "В цифрах история выглядит так:",
            "По цифрам расклад такой.",
        ],
        "scenario_stems": [
            "Сценарно история выглядит так:",
            "По базовому и риск-сценарию расклад такой:",
            "Если смотреть на базовый и риск-сценарий, картина такая.",
        ],
        "secondary_stems": [
            "Есть и второй важный слой:",
            "Кроме прямого сюжета, здесь важно и другое:",
            "Но одним первым слоем история не исчерпывается:",
        ],
        "reader_stems": [
            "Для читателя это важно потому, что",
            "Если переводить это на более практический язык, смысл такой:",
            "Если собрать практический смысл для читателя, получается так:",
        ],
        "market_watch_stems": [
            "На рынке это стоит сверять по таким точкам:",
            "Сейчас это лучше всего проверять по таким точкам:",
            "Если смотреть, подтверждает ли рынок эту историю, точки такие:",
        ],
    },
}

_WRITING_STEM_SESSION_MEMORY = {}
_RECENT_OPENING_CACHE = {}
_RECENT_OPENING_FAMILY_CACHE = {}
_WRITING_OUTPUT_SESSION_MEMORY = {}


def _clean_text(value):
    return " ".join(value.strip().split())


def _has_cyrillic(text):
    return any("а" <= char.lower() <= "я" or char.lower() == "ё" for char in text or "")


def _ensure_sentence(value, lower_first=False):
    text = _clean_text(value).rstrip(".")
    if not text:
        return text
    if lower_first:
        return text[:1].lower() + text[1:]
    return text[:1].upper() + text[1:]


def _lower_first_if_safe(text):
    cleaned = _clean_text(text)
    if not cleaned:
        return cleaned
    if len(cleaned) >= 2 and cleaned[:2].isupper():
        return cleaned
    return cleaned[:1].lower() + cleaned[1:]


def _dedupe_punctuation(text):
    cleaned = _clean_text(text)
    while ".." in cleaned:
        cleaned = cleaned.replace("..", ".")
    return cleaned


def _remove_duplicate_lines(lines):
    result = []
    seen = set()
    for line in lines:
        normalized = _clean_text(line).lower()
        if not normalized:
            result.append(line)
            continue
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append(line)
    return result


def _dedupe_items(values):
    result = []
    seen = set()
    for value in values:
        cleaned = _clean_text(value)
        if not cleaned:
            continue
        signature = cleaned.lower()
        if signature in seen:
            continue
        seen.add(signature)
        result.append(cleaned)
    return result


def _get_style_lines():
    preset = get_voice_style_preset()

    presets = {
        "measured": {
            "macro_connector": "Для рынка это в первую очередь история про то, что",
            "market_connector": "Для рынка здесь важнее всего то, что",
            "watchlist_intro": "Тема уже в поле зрения, но для уверенного вывода пока не хватает подтверждения.",
            "macro_closer": "Если эти точки начнут заметно сдвигаться, рынок быстро пересоберет ожидания.",
            "market_closer": "Если реакция действительно пойдет по этим точкам, история быстро перейдет из локальной в более широкий рыночный сюжет.",
        },
        "sharp": {
            "macro_connector": "Для рынка это прежде всего сигнал о том, что",
            "market_connector": "Здесь для рынка важнее всего то, что",
            "watchlist_intro": "Тема уже зацепила рынок, но для сильного вывода пока мало подтверждения.",
            "macro_closer": "Если эти точки резко сдвинутся, рынок быстро перепишет ожидания.",
            "market_closer": "Если реакция подтвердится, локальная история быстро станет полноценным рыночным сюжетом.",
        },
        "cautious": {
            "macro_connector": "Для рынка это прежде всего повод внимательно смотреть, как",
            "market_connector": "Здесь для рынка важнее всего понять, как",
            "watchlist_intro": "Тема уже заслуживает внимания, но уверенности пока недостаточно.",
            "macro_closer": "Именно по этим точкам станет ясно, получает ли история продолжение.",
            "market_closer": "Именно по этим точкам станет ясно, получит ли история рыночное продолжение.",
        },
    }

    return presets.get(preset, presets["measured"])


def _get_writing_replacements():
    profile = get_writing_profile()
    abstraction_tolerance = profile.get("abstraction_tolerance", "medium")

    base_replacements = [
        ("короткие американские деньги", "краткосрочные облигации США"),
        ("общие финансовые условия", "общие условия для кредита и риска"),
        ("оценки активов", "оценки акций и облигаций"),
        ("локальных ставок", "ставок по кредитам и доходностей на местном рынке"),
        ("каналы влияния:", "главные каналы влияния:"),
    ]

    if abstraction_tolerance == "low":
        base_replacements.extend(
            [
                (
                    "стоимость денег в мировой системе",
                    "стоимость заимствований в мире",
                ),
                (
                    "отношении к риску",
                    "отношении инвесторов к риску",
                ),
            ]
        )

    return base_replacements


def _pick_blueprint_stem(format_type, key, index=0):
    blueprint = get_writing_blueprint(format_type)
    values = blueprint.get(key, [])
    if not values:
        return ""
    if index >= len(values):
        index = len(values) - 1
    return values[index]


def _draft_variant_seed(*parts):
    text = "|".join(_clean_text(part) for part in parts if part)
    if not text:
        return 0
    return sum(ord(char) for char in text) % 997


def _pick_stem_by_seed(format_type, key, seed, offset=0):
    blueprint = get_writing_blueprint(format_type)
    values = blueprint.get(key, [])
    if not values:
        return ""
    index = (seed + offset) % len(values)
    return values[index]


def _pick_format_stem(format_type, key, seed, offset=0):
    blueprint = get_writing_blueprint(format_type)
    values = blueprint.get(key, [])
    return _pick_diverse_stem(values, format_type, key, seed, offset)


def _normalize_stem_signature(text):
    cleaned = re.sub(r"[^a-zA-Zа-яА-ЯёЁ0-9 ]+", "", _clean_text(text).lower())
    return " ".join(cleaned.split())


def _stem_family(key, text):
    cleaned = _normalize_stem_signature(text)
    if not cleaned:
        return ""

    families = {
        "opening_stems": [
            ("opening_market_angle", ["для рынка", "рынок зацепится", "рынок будет читать"]),
            ("opening_noise_cut", ["если убрать", "без лишнего шума"]),
            ("opening_essence", ["смысл", "суть"]),
            ("opening_tension", ["нерв", "главный сдвиг", "ключевой разворот", "главное вот что", "двойная логика"]),
            ("opening_formal_vs_real", ["формально", "само решение"]),
        ],
        "bridge_stems": [
            ("bridge_supports", ["опоры", "акценты"]),
            ("bridge_synthesis", ["если собрать", "если коротко разложить"]),
            ("bridge_document", ["сам релиз", "если читать", "разбирать заявление"]),
            ("bridge_focus", ["держать в фокусе"]),
        ],
        "numbers_stems": [
            ("numbers_plain", ["в цифрах", "по цифрам"]),
            ("numbers_supports", ["ключевые цифры", "ключевые опоры", "ориентиры"]),
        ],
        "scenario_stems": [
            ("scenario_layout", ["расклад", "картина"]),
            ("scenario_forward", ["следующий шаг", "дальше рынок"]),
        ],
        "secondary_stems": [
            ("secondary_other", ["важно и другое", "второй слой", "еще один слой", "важный пласт"]),
            ("secondary_scope", ["не ограничивается", "за пределами"]),
        ],
        "reader_stems": [
            ("reader_practical", ["практический смысл", "прикладной"]),
            ("reader_plain", ["сказать проще", "по простому", "бытовой смысл"]),
            ("reader_reduce", ["сводится к простому"]),
        ],
        "market_watch_stems": [
            ("watch_points", ["точкам", "рыночных точках"]),
            ("watch_manifest", ["проявится", "проверять"]),
        ],
        "closing_stems": [
            ("closing_signal", ["рыночный сигнал"]),
            ("closing_nerve", ["главный нерв"]),
            ("closing_market", ["по настоящему рыночной", "по-настоящему рыночной"]),
        ],
    }

    for family, markers in families.get(key, []):
        if any(marker in cleaned for marker in markers):
            return family
    return f"{key}:{cleaned.split()[0]}"


def _stem_family_from_opening_text(text):
    cleaned = _normalize_stem_signature(text)
    if not cleaned:
        return ""
    return _stem_family("opening_stems", cleaned)


def _load_recent_opening_signatures(format_type, limit=12):
    cache_key = format_type
    if cache_key in _RECENT_OPENING_CACHE:
        return _RECENT_OPENING_CACHE[cache_key]

    signatures = []
    runs = sorted(Path("data/runs").glob("run_*.json"), reverse=True)[:8]
    for path in runs:
        try:
            payload = json.loads(path.read_text())
        except Exception:
            continue
        for item in payload.get("results", []):
            if item.get("publish_format") != format_type:
                continue
            draft = _clean_text(item.get("draft", ""))
            if not draft:
                continue
            first_paragraph = draft.split("\n\n", 1)[0].strip()
            if first_paragraph:
                signatures.append(_normalize_stem_signature(first_paragraph))
            if len(signatures) >= limit:
                _RECENT_OPENING_CACHE[cache_key] = signatures
                return signatures

    _RECENT_OPENING_CACHE[cache_key] = signatures
    return signatures


def _load_recent_opening_families(format_type, limit=12):
    cache_key = format_type
    if cache_key in _RECENT_OPENING_FAMILY_CACHE:
        return _RECENT_OPENING_FAMILY_CACHE[cache_key]

    families = []
    runs = sorted(Path("data/runs").glob("run_*.json"), reverse=True)[:8]
    for path in runs:
        try:
            payload = json.loads(path.read_text())
        except Exception:
            continue
        for item in payload.get("results", []):
            if item.get("publish_format") != format_type:
                continue
            draft = _clean_text(item.get("draft", ""))
            if not draft:
                continue
            first_paragraph = draft.split("\n\n", 1)[0].strip()
            family = _stem_family_from_opening_text(first_paragraph)
            if family:
                families.append(family)
            if len(families) >= limit:
                _RECENT_OPENING_FAMILY_CACHE[cache_key] = families
                return families

    _RECENT_OPENING_FAMILY_CACHE[cache_key] = families
    return families


def _pick_diverse_stem(values, format_type, key, seed, offset=0):
    if not values:
        return ""

    exact_bucket = _WRITING_STEM_SESSION_MEMORY.setdefault(format_type, {}).setdefault(
        key, set()
    )
    family_bucket = _WRITING_STEM_SESSION_MEMORY.setdefault(format_type, {}).setdefault(
        f"{key}:families", set()
    )
    recent_openings = set(_load_recent_opening_signatures(format_type)) if key == "opening_stems" else set()
    recent_opening_families = (
        set(_load_recent_opening_families(format_type)) if key == "opening_stems" else set()
    )

    ranked = []
    for step in range(len(values)):
        index = (seed + offset + step) % len(values)
        candidate = values[index]
        ranked.append(candidate)

    def _is_recent(candidate):
        sig = _normalize_stem_signature(candidate)
        return any(opening.startswith(sig) for opening in recent_openings)

    def _family(candidate):
        return _stem_family(key, candidate)

    for candidate in ranked:
        sig = _normalize_stem_signature(candidate)
        family = _family(candidate)
        if (
            sig not in exact_bucket
            and family not in family_bucket
            and not _is_recent(candidate)
            and family not in recent_opening_families
        ):
            exact_bucket.add(sig)
            if family:
                family_bucket.add(family)
            return candidate

    for candidate in ranked:
        sig = _normalize_stem_signature(candidate)
        family = _family(candidate)
        if sig not in exact_bucket and family not in family_bucket:
            exact_bucket.add(sig)
            if family:
                family_bucket.add(family)
            return candidate

    for candidate in ranked:
        sig = _normalize_stem_signature(candidate)
        if sig not in exact_bucket:
            exact_bucket.add(sig)
            family = _family(candidate)
            if family:
                family_bucket.add(family)
            return candidate

    candidate = ranked[0]
    exact_bucket.add(_normalize_stem_signature(candidate))
    family = _family(candidate)
    if family:
        family_bucket.add(family)
    return candidate


def _infer_macro_digest_archetype(factual_brief=None, economic_reasoning_brief=None):
    factual_brief = factual_brief or {}
    economic_reasoning_brief = economic_reasoning_brief or {}
    source_id = _clean_text(factual_brief.get("source_id", "")).lower()
    title = _clean_text(factual_brief.get("title", "")).lower()
    combined = " ".join(
        [
            source_id,
            title,
            _clean_text(economic_reasoning_brief.get("fact_core", "")).lower(),
            _clean_text(economic_reasoning_brief.get("economic_signal", "")).lower(),
            _clean_text(factual_brief.get("factual_takeaway", "")).lower(),
        ]
    )

    if source_id in {"eia", "opec"}:
        return "commodity"
    if source_id in {"federal_reserve", "ecb", "boe"}:
        return "policy"
    if any(marker in combined for marker in ["eia", "opec", "brent", "wti", "нефт", "gas", "газ", "сырьев", "ормуз", "energy", "энерг"]):
        return "commodity"
    if any(marker in combined for marker in ["federal_reserve", "fed", "fomc", "ecb", "ецб", "ставк"]):
        return "policy"
    if any(marker in combined for marker in ["рубл", "доллар", "евро", "юан", "usd", "eur", "cny", "курс", "fx"]):
        return "fx"
    return "general"


def _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, key, seed, offset=0):
    archetype = _infer_macro_digest_archetype(factual_brief, economic_reasoning_brief)
    values = MACRO_DIGEST_ARCHETYPE_STEMS.get(archetype, {}).get(key, [])
    if not values:
        blueprint = get_writing_blueprint("macro_digest")
        values = blueprint.get(key, [])
    return _pick_diverse_stem(values, "macro_digest", key, seed, offset)


def _strip_redundant_block_frame(text, block_type):
    cleaned = _clean_text(text)
    if not cleaned:
        return cleaned

    if block_type == "secondary":
        cleaned = cleaned.replace(
            "Нефтяной сюжет здесь не живет сам по себе:",
            "Нефтяной сюжет не живет сам по себе:",
        )

    patterns = {
        "scenario": [
            r"^Базовый сценарий(?: [^:]{0,40})? сейчас такой:\s*",
            r"^Риск-сценарий(?: [^:]{0,40})? сейчас такой:\s*",
            r"^Риск-сценарий здесь завязан на том,\s*что\s*",
        ],
        "reader": [
            r"^Для читателя здесь важнее всего то,\s*что\s*",
            r"^Для читателя это важно потому,\s*что\s*",
        ],
        "secondary": [
            r"^Это материал не только\s*",
        ],
        "market_watch": [
            r"^Смотреть прежде всего на\s*",
            r"^Смотреть в первую очередь на\s*",
            r"^Следить за\s*",
            r"^Следить в первую очередь за\s*",
        ],
    }

    for pattern in patterns.get(block_type, []):
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)

    return cleaned


def _compose_role_block(stem, content, role):
    cleaned_stem = _clean_text(stem)
    cleaned_content = _clean_text(content)
    if not cleaned_content:
        return ""
    lowered = cleaned_content.lower()

    role_native_openings = {
        "reader": [
            "смысл ",
            "для читателя ",
            "если переводить это ",
            "в практическом смысле ",
            "если собрать практический смысл",
        ],
        "scenario": [
            "по базовому и риск-сценарию",
            "сценарно ",
            "если смотреть на сценарии",
        ],
        "market_watch": [
            "на рынке это ",
            "сейчас за этой историей ",
            "если проверять этот ",
            "рынок здесь лучше ",
            "главные рыночные точки ",
        ],
    }

    if any(lowered.startswith(prefix) for prefix in role_native_openings.get(role, [])):
        return cleaned_content

    if not cleaned_stem:
        return cleaned_content
    return f"{cleaned_stem} {cleaned_content}"


def _should_append_closing_stem(format_type, closing_stem, bottom_line, seed, has_conflict=False):
    if not closing_stem:
        return False

    bucket = _WRITING_OUTPUT_SESSION_MEMORY.setdefault(format_type, {})
    used_families = bucket.setdefault("closing_families", set())
    closing_family = _stem_family("closing_stems", closing_stem)

    if format_type == "macro_digest":
        if has_conflict:
            return False
        if bottom_line:
            lowered = bottom_line.lower()
            if len(bottom_line) >= 95:
                return False
            if any(
                marker in lowered
                for marker in [
                    "ключевой сигнал",
                    "рынок уже получил",
                    "это еще не",
                    "главный вывод",
                ]
            ):
                return False
            if seed % 3 != 0:
                return False
        if closing_family in used_families:
            return False
        used_families.add(closing_family)
        return True

    if closing_family in used_families and format_type in {"short_note", "watchlist_note"}:
        return False
    used_families.add(closing_family)
    return True


def _looks_like_ready_russian_fact(text):
    cleaned = _clean_text(text)
    if not cleaned:
        return False

    if not _has_cyrillic(cleaned):
        return False

    lowered = cleaned.lower()
    bad_markers = [
        "for immediate release",
        "for release at",
        "share the",
        "board of governors",
        "energy information administration washington",
    ]

    if any(marker in lowered for marker in bad_markers):
        return False

    return len(cleaned) <= 180


def _build_title_based_factual_sentence(factual_brief):
    title = _clean_text(factual_brief.get("title", ""))
    title_lower = title.lower()
    source_id = factual_brief.get("source_id", "")
    numeric_signals = factual_brief.get("numeric_signals") or []

    if not title:
        return ""

    if source_id == "federal_reserve":
        has_rate_hold = any("target range" in value.lower() for value in numeric_signals)
        has_dissent = any("1/4 percentage point" in value.lower() for value in numeric_signals)
        if "fomc statement" in title_lower or "issues fomc statement" in title_lower:
            if has_rate_hold and has_dissent:
                return "ФРС сохранила ставку и при этом впервые показала голос внутри комитета за снижение на 25 б.п., что делает сигнал заметно содержательнее самого заголовка."
            if has_rate_hold:
                return "ФРС сохранила ставку и оставила дальнейшие шаги привязанными к данным, так что рынок снова будет читать каждую формулировку через ожидания по следующему решению."
            return "ФРС выпустила новое заявление FOMC, которое рынок будет разбирать по формулировкам и сигналам на следующий шаг."
        if "minutes" in title_lower:
            return "ФРС опубликовала протокол, который уточняет внутреннюю логику последних решений и баланс мнений внутри комитета."
        if "economic projections" in title_lower or "projections" in title_lower:
            return "ФРС опубликовала обновленные экономические прогнозы, которые рынок будет использовать как новый ориентир по ставке и траектории экономики."

    if source_id == "ecb":
        if "governing council" in title_lower or "decisions taken" in title_lower:
            return "ЕЦБ зафиксировал новый набор решений совета управляющих, и рынок будет читать их через ставочные ожидания, евро и доходности бондов."
        if "digital euro" in title_lower:
            return "ЕЦБ уточнил следующий шаг по теме цифрового евро, и это уже история не только про технологию, но и про будущую платежную инфраструктуру."

    if source_id == "eia":
        brent_signal = next((value for value in numeric_signals if "brent" in value.lower()), "")
        source_excerpt = _clean_text(factual_brief.get("source_excerpt", ""))
        excerpt_lower = source_excerpt.lower()
        if "short-term energy outlook" in title_lower:
            if brent_signal or "strait of hormuz" in excerpt_lower or "middle east" in excerpt_lower:
                return "EIA выпустило новый Short-Term Energy Outlook, и в самом прогнозе нефть уже описывается как рынок с резким скачком цен на фоне ближневосточного риска."
            return "EIA выпустило новый Short-Term Energy Outlook с обновленными ориентирами по нефти, газу и энергетическому балансу."
        if "forecast" in title_lower:
            return "EIA обновило прогнозы, которые рынок будет использовать как новый ориентир по сырью и энергетическим ожиданиям."
        if "survey" in title_lower or "pilot" in title_lower:
            return "EIA описало новый исследовательский шаг по теме энергопотребления, который пока важнее как ранний сигнал, чем как прямой драйвер рынка."

    if source_id == "finam_conews":
        if any(marker in title_lower for marker in ["вырос до", "выросла до", "выросли до"]):
            return f"По материалу главное: {title.rstrip('.') }."
        if any(marker in title_lower for marker in ["снизился до", "снизилась до", "снизились до"]):
            return f"По материалу главное: {title.rstrip('.') }."
        if any(marker in title_lower for marker in ["составил", "составила", "составили"]):
            return f"По материалу главное: {title.rstrip('.') }."

    if any(marker in title_lower for marker in ["outlook", "forecast", "прогноз"]):
        return "В самом материале уже есть новые оценки и ориентиры по теме."

    if any(marker in title_lower for marker in ["statement", "decision", "minutes", "решени", "заявлен"]):
        return "В самом материале уже зафиксированы новые формулировки и сигналы, на которые рынок будет ориентироваться дальше."

    if any(marker in title_lower for marker in ["survey", "pilot", "опрос", "пилот"]):
        return "В материале уже есть конкретные детали того, как тема может перейти в более содержательный сигнал позже."

    if _has_cyrillic(title):
        if len(title) <= 160:
            return f"По материалу главное: {title.rstrip('.')}."
        return "В самом материале уже есть конкретные детали, которые переводят сюжет из заголовка в более предметный сигнал."

    return "В самом материале уже есть конкретные детали, которые переводят сюжет из заголовка в более предметный сигнал."


def _build_factual_lead(factual_brief):
    if not factual_brief:
        return ""

    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    factual_takeaway = _clean_text(factual_brief.get("factual_takeaway", ""))
    factual_anchor = _clean_text(factual_brief.get("factual_anchor", ""))
    key_facts = factual_brief.get("key_facts") or []
    numeric_signals = factual_brief.get("numeric_signals") or []
    digest_summary = _clean_text(core.get("summary") or material_digest.get("summary", ""))
    digest_main_points = core.get("main_points") or material_digest.get("main_points") or []
    digest_key_numbers = core.get("key_numbers") or material_digest.get("key_numbers") or []
    reading_status = _clean_text(factual_brief.get("reading_status", ""))
    fact_intro = (
        "По данным в RSS-описании главное"
        if reading_status in {"rss_only", "anti_bot_blocked"}
        else "По материалу главное"
    )

    lead_fact = (
        digest_summary
        or factual_takeaway
        or factual_anchor
        or (_clean_text(digest_main_points[0]) if digest_main_points else "")
        or (_clean_text(key_facts[0]) if key_facts else "")
    )
    lead_fact = _clean_text(lead_fact)
    title = _clean_text(factual_brief.get("title", ""))
    title_lower = title.lower()
    cyrillic_fact = _has_cyrillic(lead_fact)
    cyrillic_numbers = [value for value in numeric_signals if _has_cyrillic(value)]
    if not cyrillic_numbers and digest_key_numbers:
        cyrillic_numbers = [value for value in digest_key_numbers if _has_cyrillic(value)]

    if not lead_fact and not numeric_signals:
        return ""

    title_based_sentence = _build_title_based_factual_sentence(factual_brief)

    if cyrillic_numbers:
        numbers_line = "; ".join(_clean_text(value) for value in cyrillic_numbers[:2] if _clean_text(value))
        if _looks_like_ready_russian_fact(lead_fact) and numbers_line:
            return _dedupe_punctuation(
                f"{fact_intro}: {lead_fact}. Ключевые цифры: {numbers_line}."
            )
        if title_based_sentence and numbers_line:
            return _dedupe_punctuation(
                f"{title_based_sentence} Ключевые цифры: {numbers_line}."
            )
        if numbers_line:
            return _dedupe_punctuation(f"Ключевые цифры: {numbers_line}.")

    if _looks_like_ready_russian_fact(lead_fact):
        return _dedupe_punctuation(f"{fact_intro}: {lead_fact}.")

    if title_based_sentence:
        return _dedupe_punctuation(title_based_sentence)

    if lead_fact:
        return "В самом материале уже есть конкретные детали, которые переводят сюжет из заголовка в более предметный сигнал."

    return ""


def _strip_material_clause(context, factual_lead):
    markers = [
        " По самому материалу в фокусе:",
        " По материалу главное:",
    ]
    for marker in markers:
        if marker in context and (factual_lead or marker == " По самому материалу в фокусе:"):
            context = context.split(marker, 1)[0].rstrip(". ")

    return context


def _strip_material_markers(text):
    cleaned = _clean_text(text)
    markers = [
        "По самому материалу в фокусе:",
        "По материалу главное:",
        "По данным в RSS-описании главное:",
    ]
    for marker in markers:
        if marker in cleaned:
            before, _after = cleaned.split(marker, 1)
            cleaned = _clean_text(before).rstrip(" .")
    return cleaned


def _build_reasoning_driven_macro_draft(economic_reasoning_brief):
    if not economic_reasoning_brief:
        return ""

    fact_core = _clean_text(economic_reasoning_brief.get("fact_core", ""))
    economic_signal = _clean_text(economic_reasoning_brief.get("economic_signal", ""))
    market_conflict = _clean_text(
        economic_reasoning_brief.get("market_conflict", "")
    )
    coverage_checklist = economic_reasoning_brief.get("coverage_checklist") or []
    market_chain_steps = economic_reasoning_brief.get("market_chain_steps") or []
    transmission_chain = _clean_text(
        economic_reasoning_brief.get("transmission_chain", "")
    )
    reader_translation = _clean_text(
        economic_reasoning_brief.get("reader_translation", "")
    )
    external_risk_note = _clean_text(
        economic_reasoning_brief.get("external_risk_note", "")
    )
    wallet_relevance = _clean_text(
        economic_reasoning_brief.get("wallet_relevance", "")
    )
    market_relevance = _clean_text(
        economic_reasoning_brief.get("market_relevance", "")
    )
    bottom_line = _clean_text(economic_reasoning_brief.get("bottom_line", ""))

    if not fact_core:
        return ""

    seed = _draft_variant_seed(fact_core, economic_signal, bottom_line)
    opening_stem = _pick_macro_digest_stem({}, economic_reasoning_brief, "opening_stems", seed, 0)
    bridge_stem = _pick_macro_digest_stem({}, economic_reasoning_brief, "bridge_stems", seed, 1)
    market_watch_stem = _pick_macro_digest_stem({}, economic_reasoning_brief, "market_watch_stems", seed, 2)
    closing_stem = _pick_format_stem("macro_digest", "closing_stems", seed, 2)
    parts = [fact_core]
    if economic_signal:
        parts.append(economic_signal)
    elif coverage_checklist:
        parts.append(f"{bridge_stem} " + ", ".join(coverage_checklist) + ".")
    if market_conflict:
        parts.append(market_conflict)
    if market_chain_steps:
        parts.append(
            "Для рынка сигнал идет по такой цепочке: "
            + " -> ".join(market_chain_steps)
            + "."
        )
    if transmission_chain:
        parts.append(transmission_chain)
    if external_risk_note:
        parts.append(external_risk_note)
    if reader_translation:
        parts.append(reader_translation)
    elif wallet_relevance:
        parts.append(wallet_relevance)
    if market_relevance:
        cleaned_market_relevance = market_relevance
        lowered_market_relevance = cleaned_market_relevance.lower()
        for prefix in [
            "смотреть в первую очередь на ",
            "смотреть прежде всего на ",
            "следить в первую очередь за ",
            "следить за ",
            "смотреть на ",
        ]:
            if lowered_market_relevance.startswith(prefix):
                cleaned_market_relevance = cleaned_market_relevance[len(prefix) :]
                break
        parts.append(
            f"{market_watch_stem} {_strip_redundant_block_frame(cleaned_market_relevance, 'market_watch')}"
        )
    if bottom_line:
        parts.append(f"Вывод: {bottom_line}")
        if _should_append_closing_stem(
            "macro_digest",
            closing_stem,
            bottom_line,
            seed,
            has_conflict=bool(market_conflict),
        ):
            parts.append(closing_stem)

    if opening_stem and parts:
        first = parts[0]
        if not first.lower().startswith(opening_stem.lower()):
            parts[0] = f"{opening_stem} {_lower_first_if_safe(first)}"

    return "\n\n".join(parts)


def _build_semantic_map_macro_draft(factual_brief, economic_reasoning_brief=None):
    blueprint = get_writing_blueprint("macro_digest")
    if not factual_brief:
        return ""

    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    optional_blocks = material_digest.get("optional_blocks") or {}

    source_density = _clean_text(material_digest.get("source_density", ""))
    summary = _clean_text(core.get("summary") or material_digest.get("summary", ""))
    main_points = core.get("main_points") or material_digest.get("main_points") or []
    key_numbers = core.get("key_numbers") or material_digest.get("key_numbers") or []
    evidence_points = material_digest.get("evidence_points") or []
    reader_value = _clean_text(
        optional_blocks.get("reader_value") or material_digest.get("reader_value", "")
    )
    base_scenario = _clean_text(
        optional_blocks.get("base_scenario") or material_digest.get("base_scenario", "")
    )
    risk_scenario = _clean_text(
        optional_blocks.get("risk_scenario") or material_digest.get("risk_scenario", "")
    )
    secondary_points = optional_blocks.get("secondary_points") or material_digest.get("secondary_points") or []
    market_channels = (
        optional_blocks.get("market_channels")
        or core.get("market_channels")
        or material_digest.get("market_channels")
        or []
    )
    market_relevance = _clean_text(
        (economic_reasoning_brief or {}).get("market_relevance", "")
    )
    bottom_line = _clean_text((economic_reasoning_brief or {}).get("bottom_line", ""))

    if source_density != "rich":
        return ""
    if len(main_points) < 3:
        return ""
    if not summary:
        return ""
    if not reader_value and len(key_numbers) < 3:
        return ""

    cyrillic_core_points = [
        point for point in main_points[:4] if _has_cyrillic(_clean_text(point))
    ]
    cyrillic_key_numbers = [
        value for value in key_numbers[:4] if _has_cyrillic(_clean_text(value))
    ]
    localized_digest_ready = (
        _has_cyrillic(summary)
        and (
            len(cyrillic_core_points) >= 2
            or len(cyrillic_key_numbers) >= 2
        )
    )
    if not localized_digest_ready:
        return ""

    seed = _draft_variant_seed(
        summary,
        " ".join(main_points[:3]),
        " ".join(key_numbers[:3]),
    )
    opening_stem = _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, "opening_stems", seed, 0)
    bridge_stem = _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, "bridge_stems", seed, 1)
    numbers_stem = _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, "numbers_stems", seed, 2)
    scenario_stem = _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, "scenario_stems", seed, 3)
    secondary_stem = _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, "secondary_stems", seed, 4)
    reader_stem = _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, "reader_stems", seed, 5)
    market_watch_stem = _pick_macro_digest_stem(factual_brief, economic_reasoning_brief, "market_watch_stems", seed, 6)
    closing_stem = _pick_format_stem("macro_digest", "closing_stems", seed, 6)
    parts = [summary]

    lead_points = []
    for point in main_points[:3]:
        cleaned = _clean_text(point)
        if cleaned:
            lead_points.append(cleaned)
    if lead_points:
        parts.append(f"{bridge_stem} " + " ".join(lead_points))

    if key_numbers:
        picked_numbers = []
        for value in key_numbers[:3]:
            cleaned = _clean_text(value)
            if cleaned:
                picked_numbers.append(cleaned)
        if picked_numbers:
            parts.append(f"{numbers_stem} " + " ".join(picked_numbers))

    scenario_parts = []
    if base_scenario:
        scenario_parts.append(base_scenario)
    if risk_scenario:
        scenario_parts.append(risk_scenario)
    if scenario_parts:
        normalized_scenarios = []
        for part in scenario_parts:
            normalized = _strip_redundant_block_frame(part, "scenario")
            if normalized:
                normalized_scenarios.append(normalized)
        if normalized_scenarios:
            parts.append(_compose_role_block(scenario_stem, " ".join(normalized_scenarios), "scenario"))

    if secondary_points:
        extra_points = []
        for point in secondary_points[:2]:
            cleaned = _clean_text(point)
            if cleaned:
                extra_points.append(cleaned)
        if extra_points:
            normalized_points = []
            for point in extra_points:
                normalized = _strip_redundant_block_frame(point, "secondary")
                if normalized:
                    normalized_points.append(normalized)
            if normalized_points:
                parts.append(_compose_role_block(secondary_stem, " ".join(normalized_points), "secondary"))

    if reader_value:
        normalized_reader_value = _strip_redundant_block_frame(reader_value, "reader")
        parts.append(_compose_role_block(reader_stem, normalized_reader_value, "reader"))

    if market_channels:
        channels_line = ", ".join(_clean_text(value) for value in market_channels if _clean_text(value))
        if channels_line:
            parts.append("Для рынка это проходит через: " + channels_line + ".")

    if market_relevance:
        cleaned_market_relevance = market_relevance
        lowered_market_relevance = cleaned_market_relevance.lower()
        for prefix in [
            "смотреть в первую очередь на ",
            "смотреть прежде всего на ",
            "следить в первую очередь за ",
            "следить за ",
            "смотреть на ",
        ]:
            if lowered_market_relevance.startswith(prefix):
                cleaned_market_relevance = cleaned_market_relevance[len(prefix):]
                break
        parts.append(
            _compose_role_block(
                market_watch_stem,
                _strip_redundant_block_frame(cleaned_market_relevance, "market_watch"),
                "market_watch",
            )
        )

    if bottom_line:
        parts.append("Вывод: " + bottom_line)
        if _should_append_closing_stem(
            "macro_digest",
            closing_stem,
            bottom_line,
            seed,
        ):
            parts.append(closing_stem)
    elif evidence_points:
        parts.append("Вывод: " + _clean_text(evidence_points[0]))
        if _should_append_closing_stem(
            "macro_digest",
            closing_stem,
            "",
            seed,
        ):
            parts.append(closing_stem)

    if blueprint.get("opening_mode") == "tension_hook" and parts:
        parts[0] = parts[0].replace("В этом материале ", "")
        parts[0] = parts[0].replace("в этом материале ", "")
        if not parts[0].lower().startswith(opening_stem.lower()):
            parts[0] = f"{opening_stem} {_lower_first_if_safe(parts[0])}"

    return "\n\n".join(parts)


def _build_short_note(analytical_brief, factual_brief=None, economic_reasoning_brief=None):
    blueprint = get_writing_blueprint("short_note")
    factual_lead = _build_factual_lead(factual_brief)
    factual_sentence = _clean_text(factual_lead or "")
    if factual_sentence.endswith("."):
        factual_sentence = factual_sentence[:-1]

    bottom_line = _clean_text((economic_reasoning_brief or {}).get("bottom_line", ""))
    market_relevance = _clean_text((economic_reasoning_brief or {}).get("market_relevance", ""))
    if market_relevance:
        lowered_market_relevance = market_relevance.lower()
        for prefix in [
            "смотреть в первую очередь на ",
            "следить в первую очередь за ",
            "следить за ",
            "смотреть на ",
        ]:
            if lowered_market_relevance.startswith(prefix):
                market_relevance = market_relevance[len(prefix):]
                break
    seed = _draft_variant_seed(
        factual_sentence,
        bottom_line,
        analytical_brief.get("event", ""),
    )

    parts = []
    if factual_sentence:
        parts.append(factual_sentence + ".")
    else:
        event = _clean_text(analytical_brief.get("event", ""))
        if event:
            parts.append(event + ".")

    if bottom_line:
        parts.append(bottom_line)
    else:
        context = _clean_text(analytical_brief.get("context", ""))
        if context:
            parts.append(context)

    if market_relevance:
        parts.append(f"Смотреть дальше на: {market_relevance}.")

    if blueprint.get("opening_mode") == "what_changed_hook" and parts:
        parts[0] = parts[0].replace("По материалу главное: ", "")
        parts[0] = parts[0].replace("По данным в RSS-описании главное: ", "")
        opening_stem = _pick_format_stem("short_note", "opening_stems", seed, 0)
        if parts[0] and not parts[0].lower().startswith(opening_stem.lower()):
            parts[0] = f"{opening_stem} {_lower_first_if_safe(parts[0])}"
        closing_stem = _pick_format_stem("short_note", "closing_stems", seed, 1)
        if _should_append_closing_stem("short_note", closing_stem, bottom_line, seed):
            parts.append(closing_stem)

    return "\n\n".join(parts).strip()


def _build_hyper_note(analytical_brief, factual_brief=None, economic_reasoning_brief=None):
    blueprint = get_writing_blueprint("hyper_note")
    factual_lead = _clean_text(_build_factual_lead(factual_brief))
    bottom_line = _clean_text((economic_reasoning_brief or {}).get("bottom_line", ""))
    seed = _draft_variant_seed(factual_lead, bottom_line, analytical_brief.get("event", ""))

    if factual_lead and bottom_line:
        closing_stem = _pick_format_stem("hyper_note", "closing_stems", seed, 0)
        if _should_append_closing_stem("hyper_note", closing_stem, bottom_line, seed):
            return f"{factual_lead}\n\n{bottom_line}\n\n{closing_stem}"
        return f"{factual_lead}\n\n{bottom_line}"
    if factual_lead:
        return factual_lead
    if blueprint.get("opening_mode") == "factual_hook":
        opening_stem = _pick_format_stem("hyper_note", "opening_stems", seed, 0)
        event = _clean_text(analytical_brief.get("event", ""))
        if event:
            return f"{opening_stem} {_lower_first_if_safe(event)}"
    return _clean_text(analytical_brief.get("event", ""))


def _build_watchlist_note(analytical_brief, factual_brief=None, economic_reasoning_brief=None):
    blueprint = get_writing_blueprint("watchlist_note")
    event = _clean_text(analytical_brief.get("event", ""))
    context = _strip_material_markers(_clean_text(analytical_brief.get("context", "")))
    mechanics = _strip_material_markers(_clean_text(analytical_brief.get("mechanics", "")))
    watchpoints = _clean_text(analytical_brief.get("watchpoints", ""))
    factual_lead = _clean_text(_build_factual_lead(factual_brief))
    factual_lead = factual_lead.replace("По материалу главное: ", "")
    factual_lead = factual_lead.replace("По данным в RSS-описании главное: ", "")
    factual_lead = factual_lead.rstrip(".")

    seed = _draft_variant_seed(event, factual_lead, context, watchpoints)
    opening_stem = _pick_format_stem("watchlist_note", "opening_stems", seed, 0)
    closing_stem = _pick_format_stem("watchlist_note", "closing_stems", seed, 1)

    lead = factual_lead or event
    if lead and not lead.lower().startswith(opening_stem.lower()):
        lead = f"{opening_stem} {lead}"
    if lead and not lead.endswith("."):
        lead = lead + "."

    lead_norm = _clean_text((factual_lead or event)).lower().rstrip(".")
    mechanics_norm = mechanics.lower().rstrip(".")
    if lead_norm and lead_norm in mechanics_norm:
        mechanics = ""

    body = "Тема уже в поле зрения, но сильный вывод здесь пока делать рано."
    if context and mechanics:
        mechanics_sentence = mechanics[:1].upper() + mechanics[1:]
        if not mechanics_sentence.endswith("."):
            mechanics_sentence += "."
        body = (
            f"Пока важнее всего понять следующее: {context[:1].lower() + context[1:]}. "
            f"{mechanics_sentence}"
        )
    elif context:
        body = f"Пока важнее всего понять следующее: {context[:1].lower() + context[1:]}."
    elif mechanics:
        mechanics_sentence = mechanics[:1].lower() + mechanics[1:]
        if not mechanics_sentence.endswith("."):
            mechanics_sentence += "."
        body = f"Пока важнее всего понять следующее: {mechanics_sentence}"

    tail = f"Что должно проясниться дальше: {watchpoints}." if watchpoints else ""

    if not _should_append_closing_stem("watchlist_note", closing_stem, tail or body, seed):
        closing_stem = ""

    parts = [part for part in [lead, body, tail, closing_stem] if part]
    return "\n\n".join(parts)


def _is_low_value_fact_line(line):
    text = _clean_text(line)
    lowered = text.lower()
    if not text:
        return False

    if lowered.startswith("по материалу главное:") and not _has_cyrillic(text):
        return True

    noisy_markers = [
        "board of governors of the federal reserve system",
        "for immediate release",
        "available indicators suggest",
        "the full march 2026 short-term energy outlook is available",
        "energy information administration washington",
    ]
    if not lowered.startswith("по материалу главное:"):
        return False

    return any(marker in lowered for marker in noisy_markers)


def _clean_watchpoints_line(line):
    text = _clean_text(line)
    if "; ключевые цифры:" not in text:
        return text

    head, tail = text.split("; ключевые цифры:", 1)
    tail = _clean_text(tail)
    if not _has_cyrillic(tail):
        return head.rstrip(" ,;.")

    if len(tail) > 140:
        return head.rstrip(" ,;.")

    return text


def _normalize_watchpoints_block(text):
    cleaned = text.strip()
    replacements = [
        (
            "Сейчас имеет смысл смотреть на:\nСмотреть дальше на ",
            "Сейчас имеет смысл смотреть на: ",
        ),
        (
            "Сейчас стоит следить за:\nСмотреть дальше на ",
            "Сейчас стоит следить за: ",
        ),
        (
            "Сейчас стоит следить за:\n",
            "Сейчас стоит следить за: ",
        ),
        (
            "Сейчас имеет смысл смотреть на:\n",
            "Сейчас имеет смысл смотреть на: ",
        ),
    ]

    for old, new in replacements:
        cleaned = cleaned.replace(old, new)

    return cleaned


def _strip_inline_low_value_fact(text):
    marker = "По материалу главное:"
    if marker not in text:
        return text

    before, after = text.split(marker, 1)
    sentence_end = after.find(".")
    if sentence_end == -1:
        return text

    fact_chunk = after[:sentence_end]
    remainder = after[sentence_end + 1 :].lstrip()
    candidate_line = f"{marker} {fact_chunk}".strip()

    if _is_low_value_fact_line(candidate_line):
        rebuilt = before.rstrip(" .")
        if remainder:
            rebuilt = f"{rebuilt}. {remainder}"
        return rebuilt.strip()

    return text


def _polish_codex_draft(draft, factual_lead):
    if not draft:
        return draft

    parts = draft.split("\n\n")
    cleaned_parts = []

    for part in parts:
        lines = [line for line in part.splitlines() if line.strip()]
        lines = _remove_duplicate_lines(lines)
        polished_lines = []

        for line in lines:
            candidate = _clean_watchpoints_line(line)
            if _is_low_value_fact_line(candidate):
                continue
            polished_lines.append(candidate)

        if not polished_lines:
            continue

        block = "\n".join(polished_lines)
        block = _strip_inline_low_value_fact(block)
        block = _normalize_watchpoints_block(block)
        block = _dedupe_punctuation(block)

        cleaned_parts.append(block)

    polished = "\n\n".join(cleaned_parts)
    polished = re.sub(r"\.\s+\.", ".", polished)
    polished = polished.replace("..", ".")
    return polished.strip()


def _apply_writing_profile(text):
    if not text:
        return text

    cleaned = text.strip()
    for old, new in _get_writing_replacements():
        cleaned = cleaned.replace(old, new)

    cleaned = cleaned.replace("Если собрать материал в короткую карту, то главное здесь такое: Если", "Если раскладывать это по слоям, получается следующая картина: ")
    cleaned = cleaned.replace("  ", " ")
    cleaned = cleaned.replace(" .", ".")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _finalize_output(text):
    cleaned = _apply_writing_profile(_dedupe_punctuation(text or ""))
    return cleaned


def _finalize_thesis_output(text):
    paragraphs = [part.strip() for part in (text or "").split("\n\n") if part.strip()]
    cleaned_parts = []
    for paragraph in paragraphs:
        cleaned = _apply_writing_profile(_dedupe_punctuation(paragraph))
        if cleaned:
            cleaned_parts.append(cleaned)
    return "\n\n".join(cleaned_parts).strip()


def _clean_post_thesis_macro_output(text, post_thesis=None):
    cleaned = (text or "").replace(" .", ".").strip()
    if not cleaned:
        return cleaned

    cleaned = cleaned.replace("Опорные факты здесь такие:", "")
    cleaned = cleaned.replace("Но важнее другое:", "")
    cleaned = cleaned.replace("Итог здесь такой:", "")
    cleaned = cleaned.replace("б.\n\nп.", "б.п.")
    cleaned = cleaned.replace("б. \n\nп.", "б.п.")
    cleaned = cleaned.replace("б.\nп.", "б.п.")

    core_thesis = _clean_text((post_thesis or {}).get("core_thesis", ""))
    if core_thesis:
        normalized_core = _normalize_stem_signature(core_thesis)
        paragraphs = [part.strip() for part in cleaned.split("\n\n") if part.strip()]
        deduped = []
        seen_core = 0
        for paragraph in paragraphs:
            normalized = _normalize_stem_signature(paragraph)
            if normalized == normalized_core:
                seen_core += 1
                if seen_core > 1:
                    continue
            deduped.append(paragraph)
        cleaned = "\n\n".join(deduped)

    paragraphs = [part.strip() for part in cleaned.split("\n\n") if part.strip()]
    deduped_paragraphs = []
    seen = set()
    for paragraph in paragraphs:
        signature = _normalize_stem_signature(paragraph)
        if signature in seen:
            continue
        seen.add(signature)
        deduped_paragraphs.append(paragraph)
    cleaned = "\n\n".join(deduped_paragraphs)

    cleaned = cleaned.replace("б. п.", "б.п.")
    cleaned = cleaned.replace("б. п", "б.п")
    cleaned = cleaned.replace("б.  п.", "б.п.")
    cleaned = cleaned.replace("..", ".")
    return cleaned.strip()


def _thesis_opening_line(post_thesis):
    core_thesis = _clean_text((post_thesis or {}).get("core_thesis", ""))
    opening_move = _clean_text((post_thesis or {}).get("opening_move", ""))
    if not core_thesis:
        return ""

    if opening_move == "contrast":
        return core_thesis
    if opening_move == "signal_first":
        return f"Для рынка здесь главное вот что: {_lower_first_if_safe(core_thesis)}"
    if opening_move == "fact_then_turn":
        return f"Если собрать факт и его смысл вместе, получается следующее: {_lower_first_if_safe(core_thesis)}"
    return core_thesis


def _with_period(text):
    cleaned = _clean_text(text)
    if not cleaned:
        return ""
    if cleaned.endswith((".", "!", "?")):
        return cleaned
    return cleaned + "."


def _split_sentences(text):
    cleaned = _clean_text(text)
    if not cleaned:
        return []
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", cleaned) if part.strip()]


def _strip_reader_prefix(sentence):
    cleaned = _clean_text(sentence)
    prefixes = [
        "Для читателя это важно через ",
        "Для читателя это важно потому, что ",
        "Для читателя это важно ",
        "Если переводить это на более практический язык, ",
        "Если переводить это в более прикладной смысл, ",
    ]
    lowered = cleaned.lower()
    for prefix in prefixes:
        if lowered.startswith(prefix.lower()):
            return cleaned[len(prefix):].lstrip()
    return cleaned


def _compose_thesis_third_paragraph(author_angle, why_now):
    angle = _clean_text(author_angle)
    why = _clean_text(why_now)

    if not angle and not why:
        return ""
    if angle and not why:
        return _with_period(_ensure_sentence(angle))
    if why and not angle:
        base = _strip_reader_prefix(why)
        return _with_period(base)

    parts = [_with_period(_ensure_sentence(angle))]
    why_sentences = _split_sentences(why)
    if why_sentences:
        seed = _draft_variant_seed(angle, why)
        first = _strip_reader_prefix(why_sentences[0]).rstrip(".")
        if first:
            bridge_variants = [
                f"Быстрее всего это видно в таких вещах, как {first}.",
                f"Практически это сначала проявляется в таких вещах, как {first}.",
                f"Для читателя это обычно ощущается через такие вещи, как {first}.",
                f"Первым делом это заметно в таких вещах, как {first}.",
            ]
            parts.append(bridge_variants[seed % len(bridge_variants)])

        should_add_follow_up = len(why_sentences) > 1
        for sentence in why_sentences[1:]:
            cleaned = _clean_text(sentence).rstrip(".")
            if not cleaned:
                continue
            if not should_add_follow_up:
                continue
            follow_up_variants = [
                ("Дальше это обычно приходит в ", "Потом это уже приходит в "),
                ("Дальше это приходит в ", "Потом это приходит в "),
                ("Дальше это ", "На следующем слое это "),
            ]
            for old, new in follow_up_variants:
                if cleaned.startswith(old):
                    cleaned = new + cleaned[len(old):]
                    break
            else:
                if len(cleaned) < 45:
                    should_add_follow_up = False
                    continue
            parts.append(_with_period(cleaned))
            should_add_follow_up = False

    deduped = []
    seen = set()
    for part in parts:
        signature = _normalize_stem_signature(part)
        if not signature or signature in seen:
            continue
        seen.add(signature)
        deduped.append(part)
    return " ".join(deduped)


def _compose_thesis_soft_close(market_relevance):
    cleaned = _clean_text(market_relevance)
    if not cleaned:
        return ""

    lowered = cleaned.lower()
    for prefix in [
        "смотреть в первую очередь на ",
        "смотреть прежде всего на ",
        "следить в первую очередь за ",
        "следить за ",
        "смотреть на ",
    ]:
        if lowered.startswith(prefix):
            cleaned = cleaned[len(prefix):]
            break

    cleaned = cleaned.rstrip(".")
    if not cleaned:
        return ""

    return f"Быстрее всего это станет видно по {cleaned}."


def _strip_llm_code_fences(text):
    cleaned = (text or "").strip()
    if not cleaned.startswith("```"):
        return cleaned

    lines = cleaned.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _looks_like_source_header(line):
    cleaned = _clean_text(line)
    if not cleaned:
        return False
    lowered = cleaned.lower()
    if lowered.startswith("[test]"):
        return True
    if "|" in cleaned and ("/" in cleaned or re.search(r"[A-Za-z]{4,}", cleaned)):
        return True
    if re.fullmatch(r"[A-Za-z0-9 ./|_-]{6,}", cleaned):
        return True
    return False


def _clean_llm_draft_output(text):
    cleaned = _strip_llm_code_fences(text)
    if not cleaned:
        return ""

    lines = cleaned.splitlines()
    while lines and _looks_like_source_header(lines[0]):
        lines = lines[1:]
    cleaned = "\n".join(lines).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    cleaned = cleaned.replace(" .", ".")
    return cleaned.strip()


def _is_valid_llm_draft(text):
    cleaned = _clean_text(text)
    if not cleaned or len(cleaned) < 40:
        return False
    if not _has_cyrillic(cleaned):
        return False

    latin_count = len(re.findall(r"[A-Za-z]", cleaned))
    cyrillic_count = len(re.findall(r"[А-Яа-яЁё]", cleaned))
    if cyrillic_count == 0:
        return False
    if latin_count > max(36, int(cyrillic_count * 0.45)):
        return False

    return True


def _build_post_thesis_macro_digest(
    post_thesis,
    factual_brief=None,
    economic_reasoning_brief=None,
):
    if not post_thesis or is_weak_post_thesis(post_thesis):
        return ""

    factual_brief = factual_brief or {}
    economic_reasoning_brief = economic_reasoning_brief or {}
    core_thesis = _clean_text(post_thesis.get("core_thesis", ""))
    author_angle = _clean_text(post_thesis.get("author_angle", ""))
    why_now = _clean_text(post_thesis.get("why_now", ""))
    must_include = post_thesis.get("must_include") or []
    what_to_leave_out = " ".join(post_thesis.get("what_to_leave_out") or []).lower()
    market_relevance = _clean_text(economic_reasoning_brief.get("market_relevance", ""))
    bottom_line = _clean_text(economic_reasoning_brief.get("bottom_line", ""))

    parts = []
    opening_line = _thesis_opening_line(post_thesis)
    if opening_line:
        parts.append(_with_period(opening_line))

    support_points = [_clean_text(value) for value in must_include if _clean_text(value)]
    support_points = _dedupe_items(support_points)[:3]
    if support_points:
        if len(support_points) == 1:
            parts.append(_with_period(_ensure_sentence(support_points[0])))
        else:
            first_fact = _with_period(_ensure_sentence(support_points[0]))
            second_fact = _with_period(_ensure_sentence(support_points[1], lower_first=True))
            parts.append(f"{first_fact} Кроме того, {second_fact}")

    implication_paragraph = _compose_thesis_third_paragraph(author_angle, why_now)
    if implication_paragraph:
        parts.append(implication_paragraph)

    if market_relevance and "длинный список активов" not in what_to_leave_out:
        soft_close = _compose_thesis_soft_close(market_relevance)
        if soft_close:
            parts.append(soft_close)

    closing = ""
    if bottom_line and _normalize_stem_signature(bottom_line) != _normalize_stem_signature(core_thesis):
        closing = bottom_line
    elif bottom_line and _normalize_stem_signature(bottom_line) not in {
        _normalize_stem_signature(author_angle),
        _normalize_stem_signature(why_now),
    }:
        closing = bottom_line

    if closing:
        parts.append(_with_period(_ensure_sentence(closing)))

    return "\n\n".join(part for part in parts if _clean_text(part))


def _make_draft_legacy(
    analytical_brief,
    format_type="market_note",
    factual_brief=None,
    economic_reasoning_brief=None,
    post_thesis=None,
    allow_codex_editor=False,
):
    style_lines = _get_style_lines()
    event = _clean_text(analytical_brief["event"])
    context = _ensure_sentence(analytical_brief["context"])
    mechanics = _ensure_sentence(analytical_brief["mechanics"], lower_first=True)
    mechanics_sentence = _ensure_sentence(analytical_brief["mechanics"])
    watchpoints = _clean_text(analytical_brief["watchpoints"])
    factual_lead = _build_factual_lead(factual_brief)
    context = _strip_material_clause(context, factual_lead)

    if format_type == "hyper_note":
        return apply_writing_reflex(_finalize_output(_build_hyper_note(
            analytical_brief,
            factual_brief=factual_brief,
            economic_reasoning_brief=economic_reasoning_brief,
        )), "hyper_note")

    if format_type == "short_note":
        return apply_writing_reflex(_finalize_output(_build_short_note(
            analytical_brief,
            factual_brief=factual_brief,
            economic_reasoning_brief=economic_reasoning_brief,
        )), "short_note")

    if format_type == "watchlist_note":
        return apply_writing_reflex(
            _finalize_output(
                _build_watchlist_note(
                    analytical_brief,
                    factual_brief=factual_brief,
                    economic_reasoning_brief=economic_reasoning_brief,
                )
            ),
            "watchlist_note",
        )

    if format_type in {"market_note", "macro_note", "macro_digest"}:
        if format_type == "macro_digest" and post_thesis and not is_weak_post_thesis(post_thesis):
            thesis_draft = _build_post_thesis_macro_digest(
                post_thesis,
                factual_brief=factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
            )
            if thesis_draft:
                polished = _finalize_thesis_output(thesis_draft)
                return _clean_post_thesis_macro_output(polished, post_thesis=post_thesis)

        if format_type == "macro_note" and factual_brief:
            semantic_map_draft = _build_semantic_map_macro_draft(
                factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
            )
            if semantic_map_draft:
                return apply_writing_reflex(
                    _finalize_output(semantic_map_draft),
                    format_type,
                )

        if format_type == "macro_digest" and factual_brief:
            semantic_map_draft = _build_semantic_map_macro_draft(
                factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
            )
            if semantic_map_draft:
                return apply_writing_reflex(
                    _finalize_output(semantic_map_draft),
                    format_type,
                )

        if (
            format_type in {"macro_note", "macro_digest"}
            and economic_reasoning_brief
            and economic_reasoning_brief.get("mode") == "macro_overview"
        ):
            reasoning_draft = _build_reasoning_driven_macro_draft(
                economic_reasoning_brief
            )
            if reasoning_draft:
                return apply_writing_reflex(
                    _finalize_output(reasoning_draft),
                    format_type,
                )

        codex_input = dict(analytical_brief)
        codex_input["recommended_format"] = format_type
        if allow_codex_editor:
            codex_result = run_codex_editor(codex_input, factual_brief=factual_brief)
            if codex_result and codex_result["decision"] == "publish" and codex_result["draft"]:
                return apply_writing_reflex(
                    _finalize_output(_polish_codex_draft(codex_result["draft"], factual_lead)),
                    format_type,
                )

        if format_type == "macro_note":
            factual_block = f"{factual_lead}\n\n" if factual_lead else ""
            return apply_writing_reflex(_finalize_output(
                f"{event}\n\n"
                f"{factual_block}"
                f"{context}. {style_lines['macro_connector']} {mechanics}.\n\n"
                f"Сейчас стоит следить за:\n{watchpoints}\n\n"
                f"{style_lines['macro_closer']}"
            ), format_type)

        factual_block = f"{factual_lead}\n\n" if factual_lead else ""
        return apply_writing_reflex(_finalize_output(
            f"{event}\n\n"
            f"{factual_block}"
            f"{context}. {style_lines['market_connector']} {mechanics}.\n\n"
            f"Сейчас имеет смысл смотреть на:\n{watchpoints}\n\n"
            f"{style_lines['market_closer']}"
        ), format_type)

    return apply_writing_reflex(
        _finalize_output(
            _build_watchlist_note(
                analytical_brief,
                factual_brief=factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
            )
        ),
        "watchlist_note",
    )


def make_draft(
    analytical_brief,
    format_type="market_note",
    factual_brief=None,
    economic_reasoning_brief=None,
    post_thesis=None,
    author_control_panel=None,
    allow_codex_editor=False,
    allow_deterministic_fallback=False,
    llm_author_path_allowed=True,
):
    if not llm_author_path_allowed:
        if allow_deterministic_fallback:
            return _make_draft_legacy(
                analytical_brief,
                format_type=format_type,
                factual_brief=factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
                post_thesis=post_thesis,
                allow_codex_editor=allow_codex_editor,
            )
        return ""

    valid_post_thesis = post_thesis and not is_weak_post_thesis(post_thesis)
    if not valid_post_thesis:
        if allow_deterministic_fallback:
            return _make_draft_legacy(
                analytical_brief,
                format_type=format_type,
                factual_brief=factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
                post_thesis=post_thesis,
                allow_codex_editor=allow_codex_editor,
            )
        return ""

    llm_result = build_draft_with_llm(
        format_type=format_type,
        post_thesis=post_thesis,
        factual_brief=factual_brief,
        analytical_brief=analytical_brief,
        economic_reasoning_brief=economic_reasoning_brief,
        author_control_panel=author_control_panel,
    )

    draft = _clean_llm_draft_output((llm_result or {}).get("draft", ""))
    if _is_valid_llm_draft(draft):
        return draft

    if allow_deterministic_fallback:
        return _make_draft_legacy(
            analytical_brief,
            format_type=format_type,
            factual_brief=factual_brief,
            economic_reasoning_brief=economic_reasoning_brief,
            post_thesis=post_thesis,
            allow_codex_editor=allow_codex_editor,
        )

    return ""


def make_evergreen_draft(topic):
    style_lines = _get_style_lines()
    title = _clean_text(topic.get("title", ""))
    category = _clean_text(topic.get("category", ""))
    reader_value = _ensure_sentence(topic.get("reader_value", ""))
    reader_value_sentence = f"{reader_value}." if reader_value else ""
    rationale = _ensure_sentence(topic.get("selection_rationale", ""), lower_first=True)
    format_hint = topic.get("format_hint", "educational_post")

    if format_hint == "framework_post":
        return (
            f"{title}\n\n"
            f"Это не просто тема для фона, а рабочая рамка мышления. {reader_value_sentence}\n\n"
            f"Здесь задача не пересказать набор фактов, а дать читателю понятный каркас: на какие вопросы смотреть в первую очередь, где обычно ломается логика интерпретации и как отличать важный рыночный сигнал от красивой, но пустой истории.\n\n"
            f"После такого разбора тему уже проще использовать как фильтр: для новостей, для решений по деньгам и для собственного понимания рынка.\n\n"
            f"Почему именно сейчас: {rationale}."
        )

    if format_hint == "explain_note":
        return (
            f"{title}\n\n"
            f"Это один из тех сюжетов, без которых рынок постоянно кажется сложнее, чем он есть на самом деле. {reader_value_sentence}\n\n"
            f"Здесь мы спокойно разложим базу: что это вообще такое, почему на это смотрит рынок и в какой момент тема начинает реально влиять на ставки, валюту, бумаги или решения обычных людей.\n\n"
            f"Такой формат нужен не для спора с лентой, а для того, чтобы читатель перестал чувствовать себя заложником терминов и начал видеть логику процесса.\n\n"
            f"Почему берем это сейчас: {rationale}."
        )

    return (
        f"{title}\n\n"
        f"{reader_value_sentence} {style_lines['market_connector']} эта тема помогает связать экономику с реальными решениями людей, компаний и рынка.\n\n"
        f"Такой пост нужен не только ради знаний, но и ради близости к жизни: чтобы было понятнее, почему большая экономика в итоге приходит в курс валюты, ставку по кредиту, цену товара или выбор между риском и осторожностью.\n\n"
        f"Мы разберем тему не как лекцию, а как полезное объяснение: что здесь главное, где обычно возникает путаница и почему этот сюжет стоит понимать заранее, а не только в момент очередной новости.\n\n"
        f"Почему тема уместна сейчас: {rationale}."
    )
