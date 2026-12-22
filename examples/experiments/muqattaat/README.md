# Muqatta'at lead search (exploratory) · البحث عن خيط في الحروف المقطعة

Question: do suras that open with disjoint letters use *those* letters unusually, once sura size, verse length and
Meccan/Medinan type are controlled? Method and fixed analysis plan: header of `tools/explore_muqattaat.py`.
Two independent measures (letter frequency, share of verses containing the letter) plus a strict variant that also
controls for sura order; BH over the family of 12 testable letters in each variant; a letter is a *lead* only if it
passes all three. Verse 1 (verses 1-2 for sura 42) is excluded because it contains the letters themselves.
Receipt: `muqattaat.receipt.json` (replays on both backends).

## Result: no lead
No letter passes in any variant (smallest BH q = 0.93). Effect sizes are small and change sign between measures
(e.g. ق d = +0.55 on 2 suras in frequency, but BH q = 0.93). ك and ن open a single sura each and cannot be tested.

**Caveats.** Groups are tiny for several letters (2-4 suras), so power is low: this rules out *large* letter-specific
effects, not small ones. The residual controls are linear. "No lead" here says nothing about other kinds of
structure in the opening letters (their combinations, positions, or relations to verse endings), which this run did not test.

## Pooled test (all 29 opening suras at once)
Plan fixed in the header of `tools/explore_muqattaat_pooled.py`: each opening sura is scored with *its own* letter set
(z-scored, residualized use of those letters) and compared with the other 85 suras scored with a randomly drawn real
letter set (10 independent decoy draws, so both groups are exchangeable under "the letters do not matter"). NOVA runs
4999-permutation mean-difference tests; decision rule: median p over decoys <= 0.05, BH over 3 measures.
Receipt: `pooled.receipt.json`; numbers: `pooled_report.json`.

| Measure | median Cohen d | median p (range over decoys) | BH q |
|---|---|---|---|
| letter frequency | +0.32 | 0.136 (0.033-0.521) | 0.18 |
| share of verses containing the letter | +0.43 | 0.052 (0.005-0.125) | 0.16 |
| frequency, order also controlled | +0.29 | 0.181 (0.035-0.633) | 0.18 |

**Conclusion: no confirmed effect.** All three measures point the same way (opening suras use their own letters slightly
more, d ~ +0.3 to +0.4), and the presence measure sits right at the threshold, but under the pre-fixed rule none passes.
This is a faint, consistent direction, **not a finding**: the decoy draw alone moves p between 0.005 and 0.125, and
adding more decoys or changing the rule after seeing this would be p-hacking. It would need independent data (another
text or edition family) to test properly; with one text it cannot be confirmed or refuted further.
