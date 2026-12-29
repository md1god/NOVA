"""Explorer structural permutation test conformance (S2-4).

This reproduces the algorithm from MDM1.org
`Explorer/research/text-observatory-structural-test.js` (and its
`text-observatory.js` dependency for normalization/tokenization/validation)
so NOVA can verify the same deterministic numbers.

No model is called. No external data is fetched at runtime.
"""
from __future__ import annotations

import json
import math
import unicodedata
from typing import Any

ALGORITHM = "text-observatory-structural-permutation-v1"
OBSERVATORY_ALGORITHM = "text-observatory-v3"
NORMALIZATION = "NFC; remove Arabic marks/tatweel; fold alef/hamza, alif-maqsura, waw/ya hamza, taa marbuta; lowercase; split on non-letter/digit"
CATEGORIES = ["opening", "middle", "closing"]


def _u32(n: int) -> int:
    return n & 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    # Match JS Math.imul (32-bit signed multiplication, return as signed in JS,
    # but we only use it through >>> 0 / u32 masks).
    return _u32((a & 0xFFFFFFFF) * (b & 0xFFFFFFFF))


def normalize(value: Any) -> str:
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFC", text)
    # remove Arabic marks/tatweel and BOM: U+0610-U+061A, U+064B-U+065F, U+0670, U+06D6-U+06ED, U+0640, U+FEFF
    out = []
    for ch in text:
        cp = ord(ch)
        if (0x0610 <= cp <= 0x061A or 0x064B <= cp <= 0x065F or cp == 0x0670 or
                0x06D6 <= cp <= 0x06ED or cp == 0x0640 or cp == 0xFEFF):
            continue
        out.append(ch)
    text = "".join(out)
    # fold alef/hamza variants to alef
    for ch in "آأإٱٲٳٵ":
        text = text.replace(ch, "ا")
    text = text.replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").replace("ة", "ه")
    text = text.lower()
    # collapse whitespace
    text = " ".join(text.split())
    return text.strip()


def tokenize(value: Any) -> list[str]:
    norm = normalize(value)
    # split on non-letter/digit (Unicode). JS uses /[^\p{L}\p{N}]+/u
    tokens: list[str] = []
    cur: list[str] = []
    for ch in norm:
        if ch.isalpha() or ch.isdigit():
            cur.append(ch)
        else:
            if cur:
                tokens.append("".join(cur))
                cur = []
    if cur:
        tokens.append("".join(cur))
    return tokens


def _rows(corpus: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    surahs = corpus.get("surahs") if isinstance(corpus, dict) else None
    if not isinstance(surahs, list):
        surahs = []
    for surah in surahs:
        if not isinstance(surah, dict):
            continue
        ayahs = surah.get("ayahs")
        if not isinstance(ayahs, list):
            continue
        for ayah in ayahs:
            if not isinstance(ayah, dict) or not isinstance(ayah.get("text"), str):
                continue
            words = tokenize(ayah["text"])
            out.append({
                "surah": int(surah.get("number")),
                "surahName": str(surah.get("name") or ""),
                "ayah": int(ayah.get("number")),
                "text": ayah["text"],
                "words": words,
            })
    return out


def validate(corpus: dict[str, Any]) -> dict[str, Any]:
    row_list = _rows(corpus)
    errors: list[str] = []
    if not isinstance(corpus, dict) or not isinstance(corpus.get("surahs"), list) or len(corpus.get("surahs", [])) == 0:
        errors.append("لا توجد سور في المصحف المستورد")
    ayah_count = corpus.get("ayah_count") if isinstance(corpus, dict) else None
    if isinstance(ayah_count, (int, float)) and math.isfinite(ayah_count) and ayah_count != len(row_list):
        errors.append("عدد الآيات لا يطابق السجلات القابلة للتحليل")
    if any((not isinstance(r["surah"], int)) or (not isinstance(r["ayah"], int)) or len(r["words"]) == 0 for r in row_list):
        # mirror JS: !Number.isInteger(r.surah) || !Number.isInteger(r.ayah) || !r.words.length
        bad = False
        for r in row_list:
            if not isinstance(r["surah"], int) or not isinstance(r["ayah"], int) or len(r["words"]) == 0:
                bad = True
                break
        if bad:
            errors.append("توجد سجلات بلا مرجع صالح أو بلا كلمات قابلة للتحليل")
    surah_count = len(corpus["surahs"]) if isinstance(corpus, dict) and isinstance(corpus.get("surahs"), list) else 0
    return {"ok": len(errors) == 0 and len(row_list) > 0, "errors": errors, "surahCount": surah_count, "ayahCount": len(row_list)}


def category_at(index: int, length: int, edge_ratio: float) -> int:
    relative = (index / (length - 1)) if length > 1 else 0.5
    if relative <= edge_ratio:
        return 0
    if relative >= 1 - edge_ratio:
        return 2
    return 1


def seed_hash(seed: Any) -> int:
    text = "" if seed is None else str(seed)
    h = 2166136261
    for ch in text:
        h ^= ord(ch)
        h = _imul(h, 16777619)
        h = _u32(h)
    h = _u32(h)
    return h if h != 0 else 0x9E3779B9


def make_random(seed: Any):
    state = seed_hash(seed)

    def rand() -> float:
        nonlocal state
        state ^= _u32(state << 13)
        state = _u32(state)
        state ^= (state >> 17)  # >>> 17
        state = _u32(state)
        state ^= _u32(state << 5)
        state = _u32(state)
        return _u32(state) / 4294967296
    return rand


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
    # Match JS: Number(value.toFixed(6)); -0 becomes 0
    if isinstance(value, float) and (math.isinf(value) or math.isnan(value)):
        return value
    rounded = round(float(value) + 0.0, 6)
    # round() in Python uses banker's rounding in some cases? No, Python 3 round is bankers.
    # JS toFixed uses round-half-up in modern engines; but for our fixture values we must match JS.
    # Use decimal-like manual rounding to match JS toFixed behavior.
    rounded = _js_round_6(float(value))
    if rounded == 0.0:
        rounded = 0.0
    return rounded


def _js_round_6(x: float) -> float:
    # JS Number(value.toFixed(6)) - round half up, return number.
    # Implement via formatting with Decimal-like behavior but without importing decimal for speed? decimal is fine.
    from decimal import Decimal, ROUND_HALF_UP
    d = Decimal(str(x))
    # but str() can give scientific notation; better use Decimal(x) carefully.
    # Actually JS toFixed takes the numeric value. For our numbers, Python float formatting is safe.
    # Use Decimal(repr(x)) is not right. Use format.
    q = Decimal(10) ** -6
    # Use Decimal(str(x)) would lose precision in some cases; but values come from float ops.
    # Better: Decimal(x) gives exact binary float then quantize.
    r = Decimal(x).quantize(q, rounding=ROUND_HALF_UP)
    f = float(r)
    if f == 0.0:
        return 0.0
    return f


def benjamini_hochberg(items: list[dict[str, Any]]) -> None:
    # JS sorts by pValue - pValue || phrase.localeCompare(phrase)
    # JS localeCompare is locale-sensitive; for ASCII fixture it's same as lexicographic.
    sorted_items = sorted(items, key=lambda a: (a["pValue"], a["phrase"]))
    running = 1.0
    count = len(sorted_items)
    for i in range(count - 1, -1, -1):
        running = min(running, sorted_items[i]["pValue"] * count / (i + 1))
        sorted_items[i]["qValue"] = min(1.0, running)
def run(corpus: dict[str, Any], options: dict[str, Any] | None = None) -> dict[str, Any]:
    options = options or {}
    validation = validate(corpus)
    if not validation["ok"]:
        return {"ok": False, "reason": "invalid_corpus", "validation": validation}

    def _num(name: str, default):
        v = options.get(name, default)
        if v is None:
            return default
        try:
            n = float(v)
        except Exception:
            return default
        if math.isnan(n):
            return default
        return n

    min_words = int(max(2, min(5, math.floor(_num("minWords", 2)))))
    max_words = int(max(min_words, min(5, math.floor(_num("maxWords", 3)))))
    min_ayahs = int(max(2, min(6236, math.floor(_num("minAyahs", 3)))))
    min_surahs = int(max(1, min(114, math.floor(_num("minSurahs", 2)))))
    edge_ratio_raw = _num("edgeRatio", 0.2)
    edge_ratio = float(max(0.05, min(0.4, edge_ratio_raw)))
    permutations = int(max(99, min(5000, math.floor(_num("permutations", 199)))))
    max_tests = int(max(1, min(2000, math.floor(_num("maxTests", 250)))))
    limit = int(max(1, min(100, math.floor(_num("limit", 50)))))
    seed = "20261220" if options.get("seed", None) is None else str(options.get("seed"))

    surah_meta: list[dict[str, Any]] = []
    phrase_map: dict[str, dict[str, Any]] = {}

    surahs = corpus.get("surahs") if isinstance(corpus, dict) else None
    if not isinstance(surahs, list):
        surahs = []

    for surah in surahs:
        if not isinstance(surah, dict):
            ayahs = []
            surah_num = 0
        else:
            ayahs = surah.get("ayahs")
            if not isinstance(ayahs, list):
                ayahs = []
            surah_num = int(surah.get("number")) if surah.get("number") is not None else 0
        meta = {"number": surah_num, "ayahCount": len(ayahs), "categoryCounts": [0, 0, 0], "index": len(surah_meta)}
        for ayah_index, ayah in enumerate(ayahs):
            category = category_at(ayah_index, len(ayahs), edge_ratio)
            meta["categoryCounts"][category] += 1
            text = ""
            ayah_num = ayah_index + 1
            if isinstance(ayah, dict):
                text = ayah.get("text") or ""
                raw_num = ayah.get("number")
                try:
                    nnum = float(raw_num)
                    # JS: Number(ayah.number) || ayahIndex + 1
                    if nnum != 0.0 and not math.isnan(nnum):
                        ayah_num = int(nnum) if nnum.is_integer() else nnum
                    else:
                        ayah_num = ayah_index + 1
                except Exception:
                    ayah_num = ayah_index + 1
            tokens = tokenize(text)
            local: dict[str, bool] = {}
            for size in range(min_words, max_words + 1):
                for word_index in range(0, len(tokens) - size + 1):
                    phrase = " ".join(tokens[word_index:word_index + size])
                    item = phrase_map.get(phrase)
                    if item is None:
                        item = {
                            "phrase": phrase, "occurrences": 0, "ayahCount": 0, "positionCounts": [0, 0, 0],
                            "presence": {}, "refs": []
                        }
                        phrase_map[phrase] = item
                    item["occurrences"] += 1
                    if not local.get(phrase):
                        local[phrase] = True
                        item["ayahCount"] += 1
                        positions = item["presence"].get(meta["index"])
                        if positions is None:
                            positions = []
                            item["presence"][meta["index"]] = positions
                        positions.append(ayah_index)
                        item["positionCounts"][category] += 1
                        if len(item["refs"]) < 40:
                            rel = (ayah_index / (len(ayahs) - 1)) if len(ayahs) > 1 else 0.5
                            item["refs"].append({
                                "ref": f"{meta['number']}:{ayah_num}",
                                "surah": meta["number"],
                                "ayah": ayah_num,
                                "position": CATEGORIES[category],
                                "relativePosition": _round(rel),
                            })
        surah_meta.append(meta)

    candidates = []
    for phrase in phrase_map.keys():  # insertion order
        item = phrase_map[phrase]
        surah_indexes = [int(k) for k in item["presence"].keys()]
        item["surahCount"] = len(surah_indexes)
        candidates.append(item)
    candidates = [item for item in candidates if item["ayahCount"] >= min_ayahs and item["surahCount"] >= min_surahs]
    candidates.sort(key=lambda a: (-a["ayahCount"], -a["surahCount"], a["phrase"]))

    candidate_phrase_count = len(candidates)
    tested = candidates[:max_tests]
    prepared = []
    for item in tested:
        expected = [0.0, 0.0, 0.0]
        presence = []
        for key in item["presence"].keys():  # insertion order
            surah_index = int(key)
            indexes = item["presence"][key]
            meta = surah_meta[surah_index]
            count = len(indexes)
            for c in range(3):
                expected[c] += count * meta["categoryCounts"][c] / max(1, meta["ayahCount"])
            presence.append({"surahIndex": surah_index, "indexes": indexes})
        observed = list(item["positionCounts"])
        prepared.append({
            "item": item,
            "presence": presence,
            "expected": expected,
            "observed": observed,
            "observedStatistic": statistic(observed, expected),
            "exceedances": 0,
            "nullSum": 0.0,
            "nullValues": [],
        })

    random = make_random(seed)
    for _iteration in range(permutations):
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
        strata = []
        for group in entry["presence"]:
            meta = surah_meta[group["surahIndex"]]
            strata.append({"surah": meta["number"], "surahAyahs": meta["ayahCount"], "phraseAyahs": len(group["indexes"])})
        strata.sort(key=lambda a: a["surah"])
        p_value = (entry["exceedances"] + 1) / (permutations + 1)
        results.append({
            "phrase": item["phrase"],
            "occurrences": item["occurrences"],
            "ayahCount": item["ayahCount"],
            "surahCount": item["surahCount"],
            "observedPositionCounts": {"opening": entry["observed"][0], "middle": entry["observed"][1], "closing": entry["observed"][2]},
            "expectedPositionCounts": {"opening": _round(entry["expected"][0]), "middle": _round(entry["expected"][1]), "closing": _round(entry["expected"][2])},
            "observedStatistic": _round(entry["observedStatistic"]),
            "nullMeanStatistic": _round(entry["nullSum"] / permutations),
            "null95Statistic": _round(sorted_null[max(0, math.ceil(permutations * 0.95) - 1)]),
            "observedEdgeShare": _round(observed_edge / total),
            "expectedEdgeShare": _round(expected_edge / total),
            "edgeShareDifference": _round((observed_edge - expected_edge) / total),
            "pValue": p_value,
            "qValue": 1,
            "sampleRefs": list(item["refs"]),
            "perSurahPresenceCounts": strata,
        })

    benjamini_hochberg(results)
    results.sort(key=lambda a: (a["qValue"], a["pValue"], -a["ayahCount"], a["phrase"]))

    return {
        "ok": True,
        "algorithm": ALGORITHM,
        "observatoryAlgorithm": OBSERVATORY_ALGORITHM,
        "nullModel": "within-surah-position-shuffle-preserve-phrase-presence-count-per-surah",
        "unit": "ayah-presence-by-position-within-surah",
        "hypothesis": "تتوزع مواضع العبارة بين افتتاح ووسط وختام السور وفق تبادل مواضع الآيات داخل كل سورة مع تثبيت عدد آيات ورود العبارة في كل سورة.",
        "alternative": "يختلف توزيع مواضع العبارة عن التوزيع المتوقع تحت نموذج التبديل الموضعي المحدد.",
        "parameters": {
            "minWords": min_words,
            "maxWords": max_words,
            "minAyahs": min_ayahs,
            "minSurahs": min_surahs,
            "edgeRatio": edge_ratio,
            "permutations": permutations,
            "seed": seed,
            "maxTests": max_tests,
            "limit": limit,
        },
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


def load_fixture(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def run_fixture(path: str) -> dict[str, Any]:
    fixture = load_fixture(path)
    inp = fixture["input"]
    return run(inp["corpus"], inp["options"])