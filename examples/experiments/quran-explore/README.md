# Exploratory discovery on the 114 suras (NOVA, replayable)

Text: `quran-json` 1.x (Tanzil-derived Uthmani text, npm). Features per sura (computed by `tools/explore_quran.py`):
log verse count, words per verse, mean word length, relative frequency of each of 29 letters, sura order.
Candidate relations: Meccan-vs-Medinan difference for every feature, and correlation of every feature with
{order, log verse count, words per verse} (130 tests after removing duplicates).

**Procedure (fixed before looking at any p-value, but no hypothesis was chosen):** random 57/57 split of suras
(seed 20261222) -> stage 1 on the discovery half (1999-permutation tests, BH over all 130, FDR 5%) -> stage 2 on the
untouched holdout half, only for stage-1 survivors, BH over survivors, and the effect must keep its sign.
Both stages are NOVA graphs with receipts (`nova receipt verify` reproduces them on both backends).

## Result
130 tests, 16 candidates in discovery, **4 confirmed** on the holdout:

| Relation | Effect (discovery -> holdout) | q (holdout) |
|---|---|---|
| Medinan suras have longer verses (words/verse) | Cohen d +1.57 -> +1.89 | 0.003 |
| Longer suras come earlier (log verses ~ order) | r -0.87 -> -0.82 | 0.003 |
| Verses are shorter in later suras (words/verse ~ order) | r -0.68 -> -0.65 | 0.003 |
| Letter م frequency falls with sura order | r -0.40 -> -0.33 | 0.046 (marginal) |

12 other candidates did **not** replicate (e.g. ظ, ه, ش, ر, و frequencies); they are exactly the false positives
that a single-sample analysis would have reported.

## How to read it honestly
- The first three are well-known structural facts (the mushaf is ordered roughly by length; Medinan verses are longer).
  Their value here is that the pipeline rediscovers them independently and rejects the rest.
- The م result is the only non-obvious survivor. It is **marginal** (q = 0.046), may be explained by verse length or
  rhyme patterns (fawasil), and the 57 holdout suras give little power. Treat it as a lead to test on new data or with
  a confound-controlled model, not as a finding.
- Statistics here are correlations across suras; they say nothing about meaning, and test dependence (letters sum
  to 1) is not modelled beyond BH.
- Re-run: `PYTHONPATH=src python tools/explore_quran.py quran.json examples/experiments/quran-explore`.

## Follow-up: is the م result real? (all 114 suras, post-hoc)
Partial correlation of م frequency with sura order, residualizing both on the stated controls (residuals computed
with least squares in Python; correlation and 9999-permutation p-value computed by NOVA; r matches SciPy to 6 digits).
Numbers in `mim_followup.json`.

| Controls | r | p |
|---|---|---|
| none | -0.358 | 0.0001 |
| verse length | -0.287 | 0.002 |
| verse length + sura size | -0.161 | 0.094 |
| + Meccan/Medinan | -0.152 | 0.110 |

**Conclusion: not a robust finding.** The effect mostly disappears once sura size and verse length are controlled, so
the earlier survivor was largely a reflection of structure that is already known. This is a post-hoc look at all 114
suras (the holdout is no longer untouched) and the follow-up runs were not saved as receipts.
