"""Pooled test for the muqatta'at: do the 29 suras use THEIR OWN opening letters more than chance?

Plan fixed before looking at results.
  * For each measure (letter frequency, share of verses containing the letter, frequency with order also controlled)
    each letter's per-sura values are residualized (size, verse length, Meccan/Medinan [, order]) and z-scored over
    all 114 suras. Verse 1 (1-2 for sura 42) is excluded.
  * Score of a sura for a letter set S = mean z over the letters of S.
  * Observed group x: each opening sura scored with ITS OWN set (29 values).
  * Null group y: each of the other 85 suras scored with a set drawn at random (seeded) from the 29 real sets, so x and y
    are exchangeable under "opening letters do not matter". This is repeated for DECOYS independent decoy draws.
  * NOVA runs a seeded mean-difference permutation test for every (measure, decoy) pair and Cohen's d.
  * Decision rule: a measure shows an effect if the MEDIAN p over decoys is <= 0.05; BH over the 3 measures.
Usage: python tools/explore_muqattaat_pooled.py quran.json outdir
"""
import json
import random
import statistics
import sys
from pathlib import Path

import numpy as np

from explore_quran import LETTERS, normalize
from explore_muqattaat import OPEN, vec
from nova.receipt import make_receipt
from nova.text import parse_text

PERMS, SEED, DECOYS, SPLIT = 4999, 17, 10, 20261222


def main(path, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    suras = json.load(open(path, encoding="utf-8"))
    alphabet = LETTERS + "ء"
    freq, pres, size, wpv, med, order = [], [], [], [], [], []
    for s in suras:
        skip = 2 if s["id"] == 42 else 1
        verses = [normalize(v["text"]) for v in s["verses"][skip:]] or [normalize(s["verses"][0]["text"])]
        letters = [c for v in verses for c in v if c in alphabet]
        freq.append({c: letters.count(c) / len(letters) for c in alphabet})
        pres.append({c: sum(c in v for v in verses) / len(verses) for c in alphabet})
        size.append(np.log(len(s["verses"]))); wpv.append(sum(len(v.split()) for v in verses) / len(verses))
        med.append(float(s["type"] == "medinan")); order.append(float(s["id"]))
    size, wpv, med, order = map(np.array, (size, wpv, med, order))
    sets = {sid: sorted(set(l)) for sid, l in OPEN.items()}
    used = sorted({c for l in sets.values() for c in l})

    def z_table(table, ctrl):
        z = {}
        for c in used:
            v = np.array([row[c] for row in table]); A = np.column_stack([np.ones(114)] + ctrl)
            r = v - A @ np.linalg.lstsq(A, v, rcond=None)[0]
            z[c] = (r - r.mean()) / r.std(ddof=1)
        return z

    measures = {"frequency": (freq, [size, wpv, med]), "presence": (pres, [size, wpv, med]),
                "frequency_strict": (freq, [size, wpv, med, order])}
    others = [i for i in range(1, 115) if i not in sets]
    real_sets = list(sets.values())
    L = ["module muqattaat_pooled", "graph main {", f"  perms: i32 = const {PERMS}", f"  seed: i32 = const {SEED}"]
    names = []
    for m, (table, ctrl) in measures.items():
        z = z_table(table, ctrl)
        score = lambda sid, S: float(np.mean([z[c][sid - 1] for c in S]))
        x = [score(sid, S) for sid, S in sets.items()]
        L.append(f"  {m}_x: f64[] = const {vec(x)}")
        for k in range(DECOYS):
            rng = random.Random(SPLIT * 100 + k)
            y = [score(sid, rng.choice(real_sets)) for sid in others]
            L += [f"  {m}_y{k}: f64[] = const {vec(y)}",
                  f"  {m}_p{k}: f64 = core.stats.permutation_test.mean_diff(x: {m}_x, y: {m}_y{k}, permutations: perms, seed: seed)",
                  f"  {m}_d{k}: f64 = core.stats.cohens_d(x: {m}_x, y: {m}_y{k})"]
            names.append((m, k))
    for m in measures:
        L.append(f"  {m}_pa0: f64[] = const []"); L.append(f"  {m}_da0: f64[] = const []")
        for k in range(DECOYS):
            L += [f"  {m}_pa{k+1}: f64[] = core.f64a.append(array: {m}_pa{k}, value: {m}_p{k})",
                  f"  {m}_da{k+1}: f64[] = core.f64a.append(array: {m}_da{k}, value: {m}_d{k})"]
        L += [f"  out {m}_p = {m}_pa{DECOYS}", f"  out {m}_d = {m}_da{DECOYS}"]
    L.append("}")
    src = "\n".join(L) + "\n"
    (out / "pooled.nova").write_text(src)
    receipt = make_receipt(parse_text(src))
    (out / "pooled.receipt.json").write_text(json.dumps(receipt, indent=1, sort_keys=True) + "\n")
    res = receipt["result"]; rows = {}
    for m in measures:
        rows[m] = {"median_p": statistics.median(res[f"{m}_p"]), "median_d": statistics.median(res[f"{m}_d"]),
                   "p_range": [min(res[f"{m}_p"]), max(res[f"{m}_p"])]}
    # BH over the 3 measures on median p
    order_m = sorted(rows, key=lambda m: rows[m]["median_p"]); n = len(order_m); run = 1.0; adj = {}
    for rank in range(n, 0, -1):
        m = order_m[rank - 1]; run = min(run, rows[m]["median_p"] * n / rank); adj[m] = run
    for m in rows:
        rows[m]["bh"] = adj[m]; rows[m]["effect"] = adj[m] <= 0.05
    report = {"opening_suras": len(sets), "decoy_suras": len(others), "decoys": DECOYS, "permutations": PERMS, "measures": rows}
    (out / "pooled_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
