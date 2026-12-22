"""Exploratory discovery on the Quran's 114 suras, with discovery/holdout split, run entirely by NOVA.

No hypothesis is pre-registered. Instead the *procedure* is fixed before looking at p-values:
  1. Suras are split at random (fixed seed) into a discovery half and a holdout half.
  2. Stage 1 (discovery half): ~135 candidate relations tested with seeded permutation tests; Benjamini-Hochberg
     over ALL of them; survivors at FDR 5% are the candidate discoveries.
  3. Stage 2 (holdout half, never touched in stage 1): only the survivors are re-tested, BH over survivors; a
     candidate is CONFIRMED only if it passes at FDR 5% on the holdout AND has the same effect sign.
Each stage is a NOVA graph with a replayable receipt. Python only prepares features and selects survivors.
Usage: python tools/explore_quran.py path/to/quran.json outdir
"""
import json
import random
import sys
import unicodedata
from pathlib import Path

from nova.core import execute_module
from nova.receipt import make_receipt
from nova.text import parse_text

SPLIT_SEED, B, SEED, FDR = 20261222, 1999, 7, 0.05
LETTERS = "ابتثجحخدذرزسشصضطظعغفقكلمنهوية"
FOLD = {"ٱ": "ا", "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي", "ء": "ء"}


def normalize(text):
    out = []
    for ch in unicodedata.normalize("NFKD", text):
        if unicodedata.category(ch) in ("Mn", "Cf") or ch == "ـ":
            continue
        out.append(FOLD.get(ch, ch))
    return "".join(out)


def features(sura):
    words = [w for v in sura["verses"] for w in normalize(v["text"]).split() if w]
    letters = [c for w in words for c in w if c in LETTERS + "ء"]
    f = {"order": float(sura["id"]), "log_verses": __import__("math").log(len(sura["verses"])),
         "words_per_verse": len(words) / len(sura["verses"]), "mean_word_len": len(letters) / len(words)}
    for c in LETTERS + "ء":
        f["freq_" + c] = letters.count(c) / len(letters)
    return f


def vec(values):
    return "[" + ", ".join(repr(float(v)) for v in values) + "]"


def build(tests, rows, names):
    """rows: list of (feature dict, is_medinan). tests: list of dicts. Returns NOVA Text."""
    L = ["module quran_explore", "graph main", ]
    L[1] = "graph main {"
    L += [f"  perms: i32 = const {B}", f"  seed: i32 = const {SEED}", "  acc_p0: f64[] = const []", "  acc_e0: f64[] = const []"]
    declared = set()

    def const(node, values):
        if node not in declared:
            declared.add(node)
            L.append(f"  {node}: f64[] = const {vec(values)}")

    for k, t in enumerate(tests):
        fi = names.index(t["feature"])
        if t["kind"] == "diff":
            x = [r[0][t["feature"]] for r in rows if not r[1]]
            y = [r[0][t["feature"]] for r in rows if r[1]]
            const(f"d{fi}_x", x); const(f"d{fi}_y", y)
            L.append(f"  p{k}: f64 = core.stats.permutation_test.mean_diff(x: d{fi}_x, y: d{fi}_y, permutations: perms, seed: seed)")
            L.append(f"  e{k}: f64 = core.stats.cohens_d(x: d{fi}_y, y: d{fi}_x)")  # medinan minus meccan
        else:
            gi = names.index(t["driver"])
            const(f"a{fi}", [r[0][t["feature"]] for r in rows]); const(f"a{gi}", [r[0][t["driver"]] for r in rows])
            L.append(f"  p{k}: f64 = core.stats.permutation_test.corr(x: a{fi}, y: a{gi}, permutations: perms, seed: seed)")
            L.append(f"  e{k}: f64 = core.f64a.corr.pearson(x: a{fi}, y: a{gi})")
        L.append(f"  acc_p{k+1}: f64[] = core.f64a.append(array: acc_p{k}, value: p{k})")
        L.append(f"  acc_e{k+1}: f64[] = core.f64a.append(array: acc_e{k}, value: e{k})")
    n = len(tests)
    L += [f"  bh: f64[] = core.stats.p_adjust.bh(p: acc_p{n})", f"  out p = acc_p{n}", f"  out effect = acc_e{n}", "  out bh = bh", "}"]
    return "\n".join(L) + "\n"


def run(src, outdir, name):
    (outdir / f"{name}.nova").write_text(src)
    module = parse_text(src)
    receipt = make_receipt(module)  # runs on both backends and records digests
    (outdir / f"{name}.receipt.json").write_text(json.dumps(receipt, indent=1, sort_keys=True) + "\n")
    return receipt["result"]


def main(path, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    suras = json.load(open(path, encoding="utf-8"))
    data = [(features(s), s["type"] == "medinan") for s in suras]
    names = list(data[0][0])
    ids = list(range(len(data))); random.Random(SPLIT_SEED).shuffle(ids)
    disc = [data[i] for i in sorted(ids[:57])]; hold = [data[i] for i in sorted(ids[57:])]
    drivers = ["order", "log_verses", "words_per_verse"]
    tests = [{"kind": "diff", "feature": f} for f in names]
    seen = set()
    for d in drivers:
        for f in names:
            pair = frozenset((f, d))
            if f != d and pair not in seen:  # a pair among the drivers is tested once, not twice
                seen.add(pair)
                tests.append({"kind": "corr", "feature": f, "driver": d})
    for t in tests:
        t["label"] = (f"medinan-vs-meccan:{t['feature']}" if t["kind"] == "diff" else f"corr:{t['feature']}~{t['driver']}")
    r1 = run(build(tests, disc, names), out, "stage1_discovery")
    surv = [i for i, q in enumerate(r1["bh"]) if q <= FDR]
    s2 = [tests[i] for i in surv]
    r2 = run(build(s2, hold, names), out, "stage2_holdout") if s2 else {"p": [], "effect": [], "bh": []}
    rows = []
    for j, i in enumerate(surv):
        confirmed = r2["bh"][j] <= FDR and (r2["effect"][j] > 0) == (r1["effect"][i] > 0)
        rows.append({"test": tests[i]["label"], "effect_discovery": r1["effect"][i], "bh_discovery": r1["bh"][i],
                     "effect_holdout": r2["effect"][j], "bh_holdout": r2["bh"][j], "confirmed": confirmed})
    report = {"tests_run": len(tests), "discovery_candidates": len(surv), "confirmed": sum(r["confirmed"] for r in rows),
              "permutations": B, "fdr": FDR, "split_seed": SPLIT_SEED, "rows": rows}
    (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}))
    for r in sorted(rows, key=lambda r: r["bh_holdout"]):
        print(("CONFIRMED " if r["confirmed"] else "failed    "), r["test"], f"eff {r['effect_discovery']:+.3f}->{r['effect_holdout']:+.3f}", f"q {r['bh_discovery']:.4f}->{r['bh_holdout']:.4f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
