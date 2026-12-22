"""Exploratory lead search: do suras that open with disjoint letters (muqatta'at) use those letters unusually?

Family: for each opening letter L (that opens >= 2 suras), compare the residualized use of L in suras that open
with L against all other suras. Fixed before looking at p-values (no hypothesis about direction):
  * verse 1 of every sura (verses 1-2 for sura 42) is excluded: it holds the opening letters themselves;
  * two independent measures of "use of L": relative letter frequency, and share of verses containing L;
  * both measures residualized (least squares, in Python) on log verse count, words per verse and Meccan/Medinan;
  * strict variant also controls for sura order (the mim lead died when size was controlled);
  * NOVA runs seeded 9999-permutation mean-difference tests, Cohen's d, and BH over the family of letters.
A LEAD must pass BH <= 0.05 in all three variants. Usage: python tools/explore_muqattaat.py quran.json outdir
"""
import json
import sys
from pathlib import Path

import numpy as np

from explore_quran import LETTERS, normalize
from nova.receipt import make_receipt
from nova.text import parse_text

OPEN = {2: "الم", 3: "الم", 7: "المص", 10: "الر", 11: "الر", 12: "الر", 13: "المر", 14: "الر", 15: "الر",
        19: "كهيعص", 20: "طه", 26: "طسم", 27: "طس", 28: "طسم", 29: "الم", 30: "الم", 31: "الم", 32: "الم",
        36: "يس", 38: "ص", 40: "حم", 41: "حم", 42: "حمعسق", 43: "حم", 44: "حم", 45: "حم", 46: "حم", 50: "ق", 68: "ن"}
PERMS, SEED, FDR = 9999, 13, 0.05


def vec(a):
    return "[" + ", ".join(repr(float(v)) for v in a) + "]"


def main(path, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    suras = json.load(open(path, encoding="utf-8"))
    for sid, letters in OPEN.items():  # sanity: the opening verse really is these letters
        head = "".join(normalize(v["text"]) for v in suras[sid - 1]["verses"][:2]).replace(" ", "")
        assert head.startswith(letters), (sid, head[:12])  # sura 42 spreads its letters over verses 1-2
    alphabet = LETTERS + "ء"
    freq, pres, size, wpv, med, order = [], [], [], [], [], []
    for s in suras:
        skip = 2 if s["id"] == 42 else 1
        verses = [normalize(v["text"]) for v in s["verses"][skip:]] or [normalize(s["verses"][0]["text"])]
        letters = [c for v in verses for c in v if c in alphabet]
        freq.append({c: letters.count(c) / len(letters) for c in alphabet})
        pres.append({c: sum(c in v for v in verses) / len(verses) for c in alphabet})
        words = sum(len(v.split()) for v in verses)
        size.append(np.log(len(s["verses"]))); wpv.append(words / len(verses))
        med.append(float(s["type"] == "medinan")); order.append(float(s["id"]))
    size, wpv, med, order = map(np.array, (size, wpv, med, order))

    def resid(v, ctrl):
        A = np.column_stack([np.ones(len(v))] + ctrl)
        return v - A @ np.linalg.lstsq(A, v, rcond=None)[0]

    opens = {c: [sid for sid, l in OPEN.items() if c in l] for c in alphabet}
    letters = [c for c in alphabet if len(opens[c]) >= 2]
    variants = {"frequency": (freq, [size, wpv, med]), "presence": (pres, [size, wpv, med]),
                "frequency_strict": (freq, [size, wpv, med, order])}
    L = ["module muqattaat_explore", "graph main {", f"  perms: i32 = const {PERMS}", f"  seed: i32 = const {SEED}"]
    for vname, (table, ctrl) in variants.items():
        L += [f"  {vname}_p0: f64[] = const []", f"  {vname}_d0: f64[] = const []"]
        for k, c in enumerate(letters):
            r = resid(np.array([row[c] for row in table]), ctrl)
            inn = [r[s - 1] for s in opens[c]]; rest = [r[i] for i in range(114) if (i + 1) not in opens[c]]
            L += [f"  {vname}_x{k}: f64[] = const {vec(inn)}", f"  {vname}_y{k}: f64[] = const {vec(rest)}",
                  f"  {vname}_pv{k}: f64 = core.stats.permutation_test.mean_diff(x: {vname}_x{k}, y: {vname}_y{k}, permutations: perms, seed: seed)",
                  f"  {vname}_dv{k}: f64 = core.stats.cohens_d(x: {vname}_x{k}, y: {vname}_y{k})",
                  f"  {vname}_p{k+1}: f64[] = core.f64a.append(array: {vname}_p{k}, value: {vname}_pv{k})",
                  f"  {vname}_d{k+1}: f64[] = core.f64a.append(array: {vname}_d{k}, value: {vname}_dv{k})"]
        n = len(letters)
        L += [f"  {vname}_bh: f64[] = core.stats.p_adjust.bh(p: {vname}_p{n})", f"  out {vname}_p = {vname}_p{n}",
              f"  out {vname}_d = {vname}_d{n}", f"  out {vname}_bh = {vname}_bh"]
    L.append("}")
    src = "\n".join(L) + "\n"
    (out / "muqattaat.nova").write_text(src)
    receipt = make_receipt(parse_text(src))
    (out / "muqattaat.receipt.json").write_text(json.dumps(receipt, indent=1, sort_keys=True) + "\n")
    res = receipt["result"]; rows = []
    for k, c in enumerate(letters):
        row = {"letter": c, "suras_opening_with_letter": len(opens[c])}
        for v in variants:
            row[v] = {"d": res[f"{v}_d"][k], "p": res[f"{v}_p"][k], "bh": res[f"{v}_bh"][k]}
        row["lead"] = all(row[v]["bh"] <= FDR for v in variants)
        rows.append(row)
    untestable = [c for c in alphabet if len(opens[c]) == 1]
    report = {"letters_tested": len(letters), "untestable_single_sura": untestable, "permutations": PERMS, "fdr": FDR,
              "leads": [r["letter"] for r in rows if r["lead"]], "rows": rows}
    (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    print("leads:", report["leads"], "untestable:", untestable)
    for r in sorted(rows, key=lambda r: r["frequency"]["bh"]):
        print(r["letter"], r["suras_opening_with_letter"], *[f"{v[:4]} d={r[v]['d']:+.2f} q={r[v]['bh']:.3f}" for v in variants])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
