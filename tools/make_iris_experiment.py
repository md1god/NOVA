"""Generate examples/experiments/iris.nova: a pre-registered family of 4 tests on Fisher's Iris data.

Hypothesis family (fixed before running): for each of the 4 measured features, mean(setosa) != mean(versicolor).
Test: seeded two-sided permutation test on the mean difference (9999 permutations, seed 2026).
Correction: Benjamini-Hochberg over the family of 4. Effect size: Cohen's d. Interval: 95% bootstrap CI of the
setosa-minus-versicolor... (per-group mean CIs). Also: Pearson correlation of petal length vs petal width (all 150).
Needs scikit-learn only to *generate* the file; the generated .nova needs nothing.
"""
import sys
from pathlib import Path

from sklearn.datasets import load_iris

iris = load_iris()
X, y = iris.data, iris.target
names = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
lines = ["# Fisher's Iris (UCI / scikit-learn copy). Pre-registered family: setosa vs versicolor, 4 features.",
         "# Re-derives well-known facts; it demonstrates the pipeline, not a new discovery.",
         "module iris_experiment", "graph main {",
         "  perms: i32 = const 9999", "  seed: i32 = const 2026", "  boots: i32 = const 2000", "  alpha: f64 = const 0.05"]
for j, name in enumerate(names):
    for label, group in (("set", 0), ("ver", 1)):
        vals = ", ".join(repr(float(v)) for v in X[y == group, j])
        lines.append(f"  {name}_{label}: f64[] = const [{vals}]")
for name in names:
    lines.append(f"  p_{name}: f64 = core.stats.permutation_test.mean_diff(x: {name}_set, y: {name}_ver, permutations: perms, seed: seed)")
    lines.append(f"  d_{name}: f64 = core.stats.cohens_d(x: {name}_set, y: {name}_ver)")
    lines.append(f"  ci_{name}: f64[] = core.stats.bootstrap_ci.mean(x: {name}_ver, resamples: boots, seed: seed, alpha: alpha)")
lines.append("  empty: f64[] = const []")
prev = "empty"
for k, name in enumerate(names):
    lines.append(f"  acc{k}: f64[] = core.f64a.append(array: {prev}, value: p_{name})")
    prev = f"acc{k}"
lines.append(f"  p_bh: f64[] = core.stats.p_adjust.bh(p: {prev})")
lines.append(f"  p_bonf: f64[] = core.stats.p_adjust.bonferroni(p: {prev})")
pl, pw = ", ".join(repr(float(v)) for v in X[:, 2]), ", ".join(repr(float(v)) for v in X[:, 3])
lines += [f"  petal_len_all: f64[] = const [{pl}]", f"  petal_wid_all: f64[] = const [{pw}]",
          "  r_petal: f64 = core.f64a.corr.pearson(x: petal_len_all, y: petal_wid_all)",
          "  p_petal: f64 = core.stats.permutation_test.corr(x: petal_len_all, y: petal_wid_all, permutations: perms, seed: seed)"]
for name in names:
    lines += [f"  out d_{name} = d_{name}", f"  out ci_versicolor_{name} = ci_{name}"]
lines += ["  out p_raw_order = " + prev, "  out p_bh = p_bh", "  out p_bonferroni = p_bonf",
          "  out r_petal = r_petal", "  out p_petal = p_petal", "}"]
out = Path(sys.argv[1] if len(sys.argv) > 1 else "examples/experiments/iris.nova")
out.write_text("\n".join(lines) + "\n")
print("wrote", out)
