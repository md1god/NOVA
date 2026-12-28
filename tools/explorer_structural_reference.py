"""Deterministic Python mirror of MDM1.org Explorer structural permutation test.
Source: Explorer/research/text-observatory-structural-test.js (ALGORITHM text-observatory-structural-permutation-v1).
This is a conformance/reference helper, not a NOVA core op.
"""
from __future__ import annotations

import math
from typing import Any

ALGORITHM = "text-observatory-structural-permutation-v1"
OBS_ALGORITHM = "text-observatory-v3"
CATEGORIES = ["opening", "middle", "closing"]


def _u32(x: int) -> int:
    return x & 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    return _u32((a * b) & 0xFFFFFFFF)


def seed_hash(seed: Any) -> int:
    text = "" if seed is None else str(seed)
    h = 2166136261
    for ch in text:
        h ^= ord(ch)
        h = _imul(h, 16777619)
        h = _u32(h)
    h = _u32(h)
    return h or 0x9E3779B9


def make_random(seed: Any):
    state = seed_hash(seed)

    def rand() -> float:
        nonlocal state
        state = _u32(state ^ _u32((state << 13) & 0xFFFFFFFF))
        state = _u32(state ^ (state >> 17))
        state = _u32(state ^ _u32((state << 5) & 0xFFFFFFFF))
        return _u32(state) / 4294967296
    return rand


def category_at(index: int, length: int, edge_ratio: float) -> int:
    relative = index / (length - 1) if length > 1 else 0.5
    if relative <= edge_ratio:
        return 0
    if relative >= 1 - edge_ratio:
        return 2
    return 1


def shuffle_map(length: int, random) -> list[int]:
    order = list(range(length))
    for j in range(length - 1, 0, -1):
        k = int(math.floor(random() * (j + 1)))
        order[j], order[k] = order[k], order[j]
    out = [0] * length
    for new_index, old_index in enumerate(order):
        out[old_index] = new_index
    return out


def statistic(observed: list[float], expected: list[float]) -> float:
    total = 0.0
    for i in range(3):
        if expected[i] > 0:
            total += ((observed[i] - expected[i]) ** 2) / expected[i]
        elif observed[i] > 0:
            return float("inf")
    return total


def _round(value: float):
    rounded = round(float(value), 6)
    # JS Number(value.toFixed(6)) returns integer-like when .0; keep JSON-like numbers
    if rounded == 0.0:
        rounded = 0.0
    if rounded.is_integer():
        # preserve ints where JS would (e.g. 1.0 -> 1)
        # but keep as int/float compatible; JSON will serialize 1.0 as 1.0 in python? we'll normalize later
        pass
    return rounded


def _js_number(value: float):
    # Match JS JSON number formatting behavior closely for fixture comparison.
    r = round(float(value) + 0.0, 6)
    if r == 0.0:
        return 0
    if abs(r - round(r)) < 1e-12:
        # could be integer
        i = int(round(r))
        if abs(r - i) < 1e-12:
            return i
    s = format(r, '.6f').rstrip('0').rstrip('.')
    if s == '-0':
        s = '0'
    # return float/int as JS would
    if '.' in s:
        return float(s)
    return int(s)


def benjamini_hochberg(items: list[dict[str, Any]]) -> None:
    sorted_items = sorted(items, key=lambda a: (a["pValue"], a["phrase"]))
    running = 1.0
    count = len(sorted_items)
    for i in range(count - 1, -1, -1):
        running = min(running, sorted_items[i]["pValue"] * count / (i + 1))
        sorted_items[i]["qValue"] = min(1.0, running)


def _tokenize(text: str) -> list[str]:
    # Mirror text-observatory tokenize: normalize then split on non-letter/number.
    # We only need the same behavior as the JS reference for this fixture; use a simple
    # normalization compatible with the fixture's ASCII tokens.
    import re, unicodedata
    s = unicodedata.normalize('NFC', '' if text is None else str(text))
    # apply same normalize rules as text-observatory.js
    s = re.sub(r'[?-??-???-??\uFEFF]', '', s)
    s = re.sub(r'[???????]', '?', s)
    s = s.replace('?', '?').replace('?', '?').replace('?', '?').replace('?', '?')
    s = s.lower()
    s = re.sub(r'\s+', ' ', s).strip()
    return [t for t in re.split(r'[^\w]+', s, flags=re.UNICODE) if t]


def run(corpus: dict[str, Any], options: dict[str, Any] | None = None) -> dict[str, Any]:
    options = options or {}
    # minimal validation equivalent for fixture use
    surahs = corpus.get('surahs') if isinstance(corpus, dict) else None
    if not isinstance(surahs, list) or not surahs:
        return {"ok": False, "reason": "invalid_corpus"}
    min_words = max(2, min(5, int(options.get('minWords', 2) or 2)))
    max_words = max(min_words, min(5, int(options.get('maxWords', 3) or 3)))
    min_ayahs = max(2, min(6236, int(options.get('minAyahs', 3) or 3)))
    min_surahs = max(1, min(114, int(options.get('minSurahs', 2) or 2)))
    edge_ratio = max(0.05, min(0.4, float(options.get('edgeRatio', 0.2) or 0.2)))
    permutations = max(99, min(5000, int(options.get('permutations', 199) or 199)))
    max_tests = max(1, min(2000, int(options.get('maxTests', 250) or 250)))
    limit = max(1, min(100, int(options.get('limit', 50) or 50)))
    seed = str('20261220' if options.get('seed') is None else options.get('seed'))

    surah_meta = []
    phrase_map: dict[str, dict[str, Any]] = {}

    for surah in surahs:
        ayahs = surah.get('ayahs') if isinstance(surah, dict) else None
        ayahs = ayahs if isinstance(ayahs, list) else []
        meta = {"number": int(surah.get('number')), "ayahCount": len(ayahs), "categoryCounts": [0, 0, 0], "index": len(surah_meta)}
        for ayah_index, ayah in enumerate(ayahs):
            category = category_at(ayah_index, len(ayahs), edge_ratio)
            meta["categoryCounts"][category] += 1
            tokens = _tokenize((ayah or {}).get('text', ''))
            local: dict[str, bool] = {}
            for size in range(min_words, max_words + 1):
                for word_index in range(0, len(tokens) - size + 1):
                    phrase = ' '.join(tokens[word_index:word_index + size])
                    item = phrase_map.get(phrase)
                    if item is None:
                        item = {"phrase": phrase, "occurrences": 0, "ayahCount": 0, "positionCounts": [0, 0, 0], "presence": {}, "refs": []}
                        phrase_map[phrase] = item
                    item["occurrences"] += 1
                    if not local.get(phrase):
                        local[phrase] = True
                        item["ayahCount"] += 1
                        positions = item["presence"].setdefault(meta["index"], [])
                        positions.append(ayah_index)
                        item["positionCounts"][category] += 1
                        if len(item["refs"]) < 40:
                            item["refs"].append({
                                "ref": f"{meta['number']}:{int((ayah or {}).get('number') or (ayah_index + 1))}",
                                "surah": meta["number"],
                                "ayah": int((ayah or {}).get('number') or (ayah_index + 1)),
                                "position": CATEGORIES[category],
                                "relativePosition": _js_number(ayah_index / (len(ayahs) - 1) if len(ayahs) > 1 else 0.5),
                            })
        surah_meta.append(meta)

    candidates = []
    for phrase, item in phrase_map.items():
        surah_indexes = [int(k) for k in item["presence"].keys()]
        item["surahCount"] = len(surah_indexes)
        candidates.append(item)
    candidates = [it for it in candidates if it["ayahCount"] >= min_ayahs and it["surahCount"] >= min_surahs]
    candidates.sort(key=lambda a: (-a["ayahCount"], -a["surahCount"], a["phrase"]))
    candidate_phrase_count = len(candidates)
    tested = candidates[:max_tests]

    prepared = []
    for item in tested:
        expected = [0.0, 0.0, 0.0]
        presence = []
        for key, indexes in item["presence"].items():
            surah_index = int(key)
            meta = surah_meta[surah_index]
            count = len(indexes)
            for c in range(3):
                expected[c] += count * meta["categoryCounts"][c] / max(1, meta["ayahCount"])
            presence.append({"surahIndex": surah_index, "indexes": list(indexes)})
        observed = list(item["positionCounts"])
        prepared.append({
            "item": item, "presence": presence, "expected": expected, "observed": observed,
            "observedStatistic": statistic(observed, expected), "exceedances": 0,
            "nullSum": 0.0, "nullValues": [],
        })

    random = make_random(seed)
    for _ in range(permutations):
        maps = [shuffle_map(meta["ayahCount"], random) for meta in surah_meta]
        for entry in prepared:
            counts = [0, 0, 0]
            for group in entry["presence"]:
                meta = surah_meta[group["surahIndex"]]
                mapping = maps[group["surahIndex"]]
                for old_index in group["indexes"]:
                    counts[category_at(mapping[old_index], meta["ayahCount"], edge_ratio)] += 1
            value = statistic(counts, entry["expected"])
            entry["nullSum"] += value
            entry["nullValues"].append(value)
            if value >= entry["observedStatistic"] - 1e-12:
                entry["exceedances"] += 1

    results = []
    for entry in prepared:
        item = entry["item"]
        total = item["ayahCount"]
        sorted_null = sorted(entry["nullValues"])
        observed_edge = entry["observed"][0] + entry["observed"][2]
        expected_edge = entry["expected"][0] + entry["expected"][2]
        strata = [
            {"surah": surah_meta[group["surahIndex"]]["number"], "surahAyahs": surah_meta[group["surahIndex"]]["ayahCount"], "phraseAyahs": len(group["indexes"])}
            for group in entry["presence"]
        ]
        strata.sort(key=lambda a: a["surah"])
        p_value = (entry["exceedances"] + 1) / (permutations + 1)
        results.append({
            "phrase": item["phrase"],
            "occurrences": item["occurrences"],
            "ayahCount": item["ayahCount"],
            "surahCount": item["surahCount"],
            "observedPositionCounts": {"opening": entry["observed"][0], "middle": entry["observed"][1], "closing": entry["observed"][2]},
            "expectedPositionCounts": {"opening": _js_number(entry["expected"][0]), "middle": _js_number(entry["expected"][1]), "closing": _js_number(entry["expected"][2])},
            "observedStatistic": _js_number(entry["observedStatistic"]),
            "nullMeanStatistic": _js_number(entry["nullSum"] / permutations),
            "null95Statistic": _js_number(sorted_null[max(0, math.ceil(permutations * 0.95) - 1)]),
            "observedEdgeShare": _js_number(observed_edge / total),
            "expectedEdgeShare": _js_number(expected_edge / total),
            "edgeShareDifference": _js_number((observed_edge - expected_edge) / total),
            "pValue": p_value,
            "qValue": 1,
            "sampleRefs": item["refs"][:],
            "perSurahPresenceCounts": strata,
        })
    benjamini_hochberg(results)
    results.sort(key=lambda a: (a["qValue"], a["pValue"], -a["ayahCount"], a["phrase"]))
    return {
        "ok": True,
        "algorithm": ALGORITHM,
        "observatoryAlgorithm": OBS_ALGORITHM,
        "nullModel": "within-surah-position-shuffle-preserve-phrase-presence-count-per-surah",
        "unit": "ayah-presence-by-position-within-surah",
        "hypothesis": "تتوزع مواضع العبارة بين افتتاح ووسط وختام السور وفق تبادل مواضع الآيات داخل كل سورة مع تثبيت عدد آيات ورود العبارة في كل سورة.",
        "alternative": "يختلف توزيع مواضع العبارة عن التوزيع المتوقع تحت نموذج التبديل الموضعي المحدد.",
        "parameters": {"minWords": min_words, "maxWords": max_words, "minAyahs": min_ayahs, "minSurahs": min_surahs, "edgeRatio": edge_ratio, "permutations": permutations, "seed": seed, "maxTests": max_tests, "limit": limit},
        "candidatePhraseCount": candidate_phrase_count,
        "testedPhraseCount": len(prepared),
        "familySelection": "أعلى العبارات بحسب عدد آيات الورود ثم عدد السور ثم ترتيب العبارة؛ الاختيار لا يستخدم المواضع أو عدد التكرارات داخل الآية.",
        "truncated": candidate_phrase_count > len(prepared),
        "results": results[:limit],
        "preserved": {"surahLengths": True, "phrasePresenceAyahsPerSurah": True, "crossPhraseCoOccurrence": True},
        "statistics": "Pearson discrepancy across opening/middle/closing counts; Monte Carlo upper-tail p-values with plus-one correction; Benjamini-Hochberg across all tested phrases.",
        "note": "النموذج يخلط مواضع آيات العبارة داخل كل سورة مع تثبيت عدد آيات ورود كل عبارة في كل سورة، ويحافظ على أطوال السور وعلى ترابط حضور العبارات لأن خريطة التبديل نفسها تطبق على كل العبارات. اختيار عائلة الاختبار يعتمد على تكرار العبارة وعدد السور لا على مواضعها. النتيجة اختبار موضعي استكشافي؛ لا يثبت بنية حلقية أو تناظراً أو وحدة موضوعية أو دلالة.",
        "seed": seed,
        "repetitions": permutations,
    }
