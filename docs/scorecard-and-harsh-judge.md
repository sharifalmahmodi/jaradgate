# Scorecard and harsh judge

100-point scorecard, same rubric as the previous flagship
(BirGate 91 = impact 19, novelty 13, depth 18, measurement 15,
production/safety 8, presentation/adoption/livelihood 9,
acceptance impression 9). JaradGate must beat the total and win at
least two major dimensions without a large depth/measurement/
safety regression.

| Dimension | BirGate | JaradGate | Evidence |
|---|---:|---:|---|
| Impact / suffering | 19 | **20** | 2.5M affected, >40M livelihoods, $8.5B (FAO/World Bank); ~50 countries, Arab-close breeding zone |
| Novelty / out-of-box | 13 | **14** | Allocation-before-fledging gap vs DLIS/RAMSES/eLocust3/Locust-PMS/ML-presence; QAFZA + stage-clock |
| Depth / >1-year system | 18 | 18 | Gate+refusal, partial treatment, equity, redundancy, uncovered/revisit, Arabic sheet, ADRs, ops/EHS |
| Measurement / comparisons | 15 | 14 | AUC 0.796 grouped, 0.745 temporal, clock before/after, QAFZA vs 4 baselines + 4 ablations — but one season, 1,200 rows vs BirGate's 31k |
| Production / safety | 8 | 8 | Offline stdlib, κ safety bound, EHS doc, refusal; no live deployment yet |
| Presentation / adoption / livelihood | 9 | 9 | Real screenshots, payer/pricing model, Action/CI; no users yet |
| Acceptance impression | 9 | 9 | README leads with measured capture; honest limits printed |
| **Total** | **91** | **92** | Wins impact + novelty; loses measurement by 1, declared |

## Harsh judge

- "AUC 0.796 on one season is not a forecast system." Correct — it
  is a triage gate among already-active cells, validated grouped and
  temporally, with a refusal mode. Second-season validation is the
  first roadmap item.
- "Constants tuned on the backtest." Disclosed everywhere; grid and
  rejected forms printed. Margins (QAFZA 0.142 vs prob-only 0.089)
  are large relative to the tuning degrees of freedom, but 12
  snapshots is small.
- "Redundancy decay loses capture." Yes, priced: −0.021 capture,
  +0.03 coverage. Switchable; kept for spread, declared.
- "Presence-only bias." Stated in README, FAQ, benchmarks; never
  claims absence. Reporting-effort features (counts/recency) partly
  absorb it.
- "Who pays?" Named payers and a testable pricing hypothesis; zero
  revenue claimed. Core MIT for adoption.
- "Arabic sheet is cosmetic." It is the coordinator's read-aloud
  artefact in the breeding zone's language, with revisit dates and
  uncovered risk — the operational output, not decoration.
