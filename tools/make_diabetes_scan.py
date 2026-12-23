"""Generate examples/experiments/diabetes-scan/diabetes.nova.

Public data: scikit-learn's copy of the diabetes progression data (442 patients, 10 baseline features).
Protocol fixed before running: 10 candidate correlations (feature vs progression), 50/50 seeded
discovery/holdout split INSIDE the program, 999-permutation tests, BH on discovery, confirmation on holdout
(Bonferroni over the selection + same sign), `adjusted_only` declared so no raw p-value can be an output.
This re-finds associations the literature already knows; it exercises the pipeline, it is not a new result.
"""
from pathlib import Path

from sklearn.datasets import load_diabetes

data = load_diabetes()
X, y = data.data, data.target
names = list(data.feature_names)
L = ["# Diabetes progression (scikit-learn copy). 10 candidate features, split/scan/confirm in one program.",
     "# Demonstrates the pipeline on public data; the associations are already known, no new discovery is claimed.",
     "module diabetes_scan", "graph main {", "  adjusted_only",
     "  pct: i32 = const 50", "  split_seed: i32 = const 20261223", "  perms: i32 = const 999", "  alpha: f64 = const 0.05",
     "  y: f64[] = const [" + ", ".join(repr(float(v)) for v in y) + "]",
     "  yd: f64[] = core.stats.split.discovery(x: y, holdout_percent: pct, seed: split_seed)",
     "  yh: f64[] = core.stats.split.holdout(x: y, holdout_percent: pct, seed: split_seed)",
     "  empty: f64[] = const []"]
acc = {k: "empty" for k in ("pd", "rd", "ph", "rh")}
for j, n in enumerate(names):
    L += [f"  x_{n}: f64[] = const [" + ", ".join(repr(float(v)) for v in X[:, j]) + "]",
          f"  xd_{n}: f64[] = core.stats.split.discovery(x: x_{n}, holdout_percent: pct, seed: split_seed)",
          f"  xh_{n}: f64[] = core.stats.split.holdout(x: x_{n}, holdout_percent: pct, seed: split_seed)",
          f"  s{j}: i32 = const {100 + j}"]
    vals = {"pd": f"core.stats.permutation_test.corr(x: xd_{n}, y: yd, permutations: perms, seed: s{j})",
            "ph": f"core.stats.permutation_test.corr(x: xh_{n}, y: yh, permutations: perms, seed: s{j})",
            "rd": f"core.f64a.corr.pearson(x: xd_{n}, y: yd)", "rh": f"core.f64a.corr.pearson(x: xh_{n}, y: yh)"}
    for k, expr in vals.items():
        L.append(f"  {k}_{j}: f64 = {expr}")
        L.append(f"  a{k}_{j}: f64[] = core.f64a.append(array: {acc[k]}, value: {k}_{j})")
        acc[k] = f"a{k}_{j}"
L += [f"  flags: f64[] = core.stats.confirm.bh(p_discovery: {acc['pd']}, effect_discovery: {acc['rd']}, "
      f"p_holdout: {acc['ph']}, effect_holdout: {acc['rh']}, alpha: alpha)",
      f"  q_discovery: f64[] = core.stats.p_adjust.bh(p: {acc['pd']})",
      "  n_confirmed: f64 = core.f64a.sum(array: flags)",
      f"  out r_discovery = {acc['rd']}", f"  out r_holdout = {acc['rh']}", "  out q_discovery = q_discovery",
      "  out flags = flags", "  out n_confirmed = n_confirmed", "}"]
out = Path(__file__).resolve().parent.parent / "examples/experiments/diabetes-scan"
out.mkdir(parents=True, exist_ok=True)
(out / "diabetes.nova").write_text("\n".join(L) + "\n")
(out / "features.json").write_text('["' + '", "'.join(names) + '"]\n')
