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
