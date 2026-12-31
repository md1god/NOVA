"""Reference reproduction of Explorer structural permutation test (S2-4).

Algorithm source: MDM1.org Explorer/research/text-observatory-structural-test.js
- FNV-1a seed hash (offset 2166136261, prime 16777619, zero -> 0x9e3779b9)
- xorshift32 shifts 13, 17, 5
- Fisher-Yates shuffle from the end
- Pearson discrepancy statistic over opening/middle/closing counts
- Monte Carlo upper-tail p-value with plus-one correction
- Benjamini-Hochberg across tested phrases

This is a deterministic Python reference port for conformance fixtures. It is not
an OBS claim and not a Core graph op.
"""
from __future__ import annotations

from typing import Any
import math
import re

ALGORITHM = "text-observatory-structural-permutation-v1"
OBS_ALGORITHM = "text-observatory-v3"
CATEGORIES = ("opening", "middle", "closing")


def tokenize(text: str) -> list[str]:
    # Mirrors text-observatory.js normalize/tokenize used by the structural test:
    # lowercase-ish Arabic/latin cleanup is handled by the source; for the ASCII
    # fixture we just split on whitespace and keep non-empty tokens.
    return [t for t in re.split(r"\s+", str(text).strip()) if t]


def fnv1a_seed(text: str) -> int:
    h = 0x811C9DC5
    for ch in str(text):
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h or 0x9E3779B9


def xorshift32(state: int) -> int:
    x = state & 0xFFFFFFFF
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= (x >> 17) & 0xFFFFFFFF
    x ^= (x << 5) & 0xFFFFFFFF
    return x & 0xFFFFFFFF


def make_prng(seed: str):
    state = fnv1a_seed(seed)
    def rand():
        nonlocal state
        state = xorshift32(state)
        return state / 0x100000000
    return rand


def category_at(ayah_index: int, ayah_count: int, edge_ratio: float) -> int:
    if ayah_count <= 0:
        return 1
    pos = 0.5 if ayah_count <= 1 else ayah_index / (ayah_count - 1)
    if pos < edge_ratio:
        return 0
    if pos > 1 - edge_ratio:
        return 2
    return 1


def shuffle_map(length: int, rand) -> list[int]:
    order = list(range(length))
    for i in range(length - 1, 0, -1):
        j = int(math.floor(rand() * (i + 1)))
        if j < 0: j = 0
        if j > i: j = i
        order[i], order[j] = order[j], order[i]
    m = [0] * length
    for new_index, old_index in enumerate(order):
        m[old_index] = new_index
    return m


def statistic(observed: list[float], expected: list[float]) -> float:
    total = 0.0
    for i in range(3):
        if expected[i] > 0:
            total += ((observed[i] - expected[i]) ** 2) / expected[i]
        elif observed[i] > 0:
            return float('inf')
    return total


def _round(value: float) -> float:
    rounded = round(float(value), 6)
    if rounded == 0.0:
        rounded = 0.0
    return rounded


def benjamini_hochberg(items: list[dict[str, Any]]) -> None:
    sorted_items = sorted(items, key=lambda x: (x['pValue'], x['phrase']))
    running = 1.0
    count = len(sorted_items)
    for i in range(count - 1, -1, -1):
        running = min(running, sorted_items[i]['pValue'] * count / (i + 1))
        sorted_items[i]['qValue'] = min(1.0, running)
    # items are same dict objects; values already set


def run(corpus: dict[str, Any], options: dict[str, Any] | None = None) -> dict[str, Any]:
    options = options or {}
    surahs = corpus.get('surahs') or []
    if not isinstance(surahs, list) or not surahs:
        return {'ok': False, 'reason': 'invalid_corpus'}
    for surah in surahs:
        ayahs = surah.get('ayahs') or []
        if not ayahs:
            return {'ok': False, 'reason': 'invalid_corpus'}
        for ayah in ayahs:
            if not isinstance(ayah.get('text'), str) or not tokenize(ayah['text']):
                return {'ok': False, 'reason': 'invalid_corpus'}

    min_words = max(2, min(5, int(options.get('minWords', 2) or 2)))
    max_words = max(min_words, min(5, int(options.get('maxWords', 3) or 3)))
    min_ayahs = max(2, min(6236, int(options.get('minAyahs', 3) or 3)))
    min_surahs = max(1, min(114, int(options.get('minSurahs', 2) or 2)))
    edge_ratio = max(0.05, min(0.4, float(options.get('edgeRatio', 0.2) or 0.2)))
    permutations = max(99, min(5000, int(options.get('permutations', 199) or 199)))
    max_tests = max(1, min(2000, int(options.get('maxTests', 250) or 250)))
    limit = max(1, min(100, int(options.get('limit', 50) or 50)))
    seed = str(options.get('seed', '20261220'))

    surah_meta = []
    phrase_map: dict[str, dict[str, Any]] = {}

    for surah in surahs:
        ayahs = surah.get('ayahs') or []
        meta = {'number': int(surah['number']), 'ayahCount': len(ayahs), 'categoryCounts': [0, 0, 0], 'index': len(surah_meta)}
        for ayah_index, ayah in enumerate(ayahs):
            category = category_at(ayah_index, len(ayahs), edge_ratio)
            meta['categoryCounts'][category] += 1
            tokens = tokenize(ayah.get('text', ''))
            local: dict[str, bool] = {}
            for size in range(min_words, max_words + 1):
                for word_index in range(0, len(tokens) - size + 1):
                    phrase = ' '.join(tokens[word_index:word_index + size])
                    item = phrase_map.get(phrase)
                    if item is None:
                        item = {'phrase': phrase, 'occurrences': 0, 'ayahCount': 0, 'positionCounts': [0, 0, 0], 'presence': {}, 'refs': []}
                        phrase_map[phrase] = item
                    item['occurrences'] += 1
                    if not local.get(phrase):
                        local[phrase] = True
                        item['ayahCount'] += 1
                        positions = item['presence'].setdefault(meta['index'], [])
                        positions.append(ayah_index)
                        item['positionCounts'][category] += 1
                        if len(item['refs']) < 40:
                            item['refs'].append({
                                'ref': f"{meta['number']}:{int(ayah.get('number', ayah_index + 1))}",
                                'surah': meta['number'],
                                'ayah': int(ayah.get('number', ayah_index + 1)),
                                'position': CATEGORIES[category],
                                'relativePosition': _round(ayah_index / (len(ayahs) - 1) if len(ayahs) > 1 else 0.5),
                            })
        surah_meta.append(meta)

    candidates = []
    for item in phrase_map.values():
        surah_indexes = list(item['presence'].keys())
        item['surahCount'] = len(surah_indexes)
        if item['ayahCount'] >= min_ayahs and item['surahCount'] >= min_surahs:
            candidates.append(item)
    candidates.sort(key=lambda a: (-a['ayahCount'], -a['surahCount'], a['phrase']))
    candidate_phrase_count = len(candidates)
    tested = candidates[:max_tests]

    prepared = []
    for item in tested:
        expected = [0.0, 0.0, 0.0]
        presence = []
        for key in item['presence'].keys():
            surah_index = int(key)
            indexes = item['presence'][key]
            meta = surah_meta[surah_index]
            count = len(indexes)
            for c in range(3):
                expected[c] += count * meta['categoryCounts'][c] / max(1, meta['ayahCount'])
            presence.append({'surahIndex': surah_index, 'indexes': indexes})
        observed = list(item['positionCounts'])
        prepared.append({
            'item': item, 'presence': presence, 'expected': expected, 'observed': observed,
            'observedStatistic': statistic(observed, expected), 'exceedances': 0,
            'nullSum': 0.0, 'nullValues': []
        })

    rand = make_prng(seed)
    for _ in range(permutations):
        maps = [shuffle_map(meta['ayahCount'], rand) for meta in surah_meta]
        for entry in prepared:
            counts = [0.0, 0.0, 0.0]
            for group in entry['presence']:
                meta = surah_meta[group['surahIndex']]
                mapping = maps[group['surahIndex']]
                for old_index in group['indexes']:
                    counts[category_at(mapping[old_index], meta['ayahCount'], edge_ratio)] += 1
            value = statistic(counts, entry['expected'])
            entry['nullSum'] += value
            entry['nullValues'].append(value)
            if value >= entry['observedStatistic'] - 1e-12:
                entry['exceedances'] += 1

    results = []
    for entry in prepared:
        item = entry['item']
        total = item['ayahCount']
        sorted_null = sorted(entry['nullValues'])
        observed_edge = entry['observed'][0] + entry['observed'][2]
        expected_edge = entry['expected'][0] + entry['expected'][2]
        strata = [
            {'surah': surah_meta[group['surahIndex']]['number'], 'surahAyahs': surah_meta[group['surahIndex']]['ayahCount'], 'phraseAyahs': len(group['indexes'])}
            for group in entry['presence']
        ]
        strata.sort(key=lambda x: x['surah'])
        results.append({
            'phrase': item['phrase'],
            'occurrences': item['occurrences'],
            'ayahCount': item['ayahCount'],
            'surahCount': item['surahCount'],
            'observedPositionCounts': {'opening': entry['observed'][0], 'middle': entry['observed'][1], 'closing': entry['observed'][2]},
            'expectedPositionCounts': {'opening': _round(entry['expected'][0]), 'middle': _round(entry['expected'][1]), 'closing': _round(entry['expected'][2])},
            'observedStatistic': _round(entry['observedStatistic']),
            'nullMeanStatistic': _round(entry['nullSum'] / permutations),
            'null95Statistic': _round(sorted_null[max(0, int(math.ceil(permutations * 0.95)) - 1)]),
            'observedEdgeShare': _round(observed_edge / total),
            'expectedEdgeShare': _round(expected_edge / total),
            'edgeShareDifference': _round((observed_edge - expected_edge) / total),
            'pValue': (entry['exceedances'] + 1) / (permutations + 1),
            'qValue': 1,
            'sampleRefs': list(item['refs']),
            'perSurahPresenceCounts': strata,
        })
    benjamini_hochberg(results)
    results.sort(key=lambda a: (a['qValue'], a['pValue'], -a['ayahCount'], a['phrase']))
    return {
        'ok': True,
        'algorithm': ALGORITHM,
        'observatoryAlgorithm': OBS_ALGORITHM,
        'nullModel': 'within-surah-position-shuffle-preserve-phrase-presence-count-per-surah',
        'unit': 'ayah-presence-by-position-within-surah',
        'hypothesis': 'تتوزع مواضع العبارة بين افتتاح ووسط وختام السور وفق تبادل مواضع الآيات داخل كل سورة مع تثبيت عدد آيات ورود العبارة في كل سورة.',
        'alternative': 'يختلف توزيع مواضع العبارة عن التوزيع المتوقع تحت نموذج التبديل الموضعي المحدد.',
        'parameters': {
            'minWords': min_words, 'maxWords': max_words, 'minAyahs': min_ayahs, 'minSurahs': min_surahs,
            'edgeRatio': edge_ratio, 'permutations': permutations, 'seed': seed, 'maxTests': max_tests, 'limit': limit,
        },
        'candidatePhraseCount': candidate_phrase_count,
        'testedPhraseCount': len(prepared),
        'familySelection': 'أعلى العبارات بحسب عدد آيات الورود ثم عدد السور ثم ترتيب العبارة؛ الاختيار لا يستخدم المواضع أو عدد التكرارات داخل الآية.',
        'truncated': candidate_phrase_count > len(prepared),
        'results': results[:limit],
        'preserved': {'surahLengths': True, 'phrasePresenceAyahsPerSurah': True, 'crossPhraseCoOccurrence': True},
        'statistics': 'Pearson discrepancy across opening/middle/closing counts; Monte Carlo upper-tail p-values with plus-one correction; Benjamini-Hochberg across all tested phrases.',
        'note': 'النموذج يخلط مواضع آيات العبارة داخل كل سورة مع تثبيت عدد آيات ورود كل عبارة في كل سورة، ويحافظ على أطوال السور وعلى ترابط حضور العبارات لأن خريطة التبديل نفسها تطبق على كل العبارات. اختيار عائلة الاختبار يعتمد على تكرار العبارة وعدد السور لا على مواضعها. النتيجة اختبار موضعي استكشافي؛ لا يثبت بنية حلقية أو تناظراً أو وحدة موضوعية أو دلالة.',
        'seed': seed,
        'repetitions': permutations,
    }
