# Prior art and market

## Suffering, with named sources

- 2019–21 upsurge: **2.5 million people affected in 2020**; control
  protected **>40 million livelihoods** (FAO desert-locust response
  reporting).
- **Up to $8.5 billion** damages/losses in East Africa + Yemen in
  2020 (World Bank).
- A 1 km² swarm eats about **35,000 people's food per day** (FAO).
- ~50 locust-affected countries; Yemen/Red Sea is a recurrent
  breeding zone (winter/spring breeding on the Tihama and across the
  Red Sea), so Arabic field tooling is native, not translated-on.

## Prior art (searched sources, 2026-12-20)

| System | What it does | Gap JaradGate fills |
|---|---|---|
| FAO DLIS / SWARMS / RAMSES | Global monitoring, GIS, forecasts/bulletins | No team/litre allocation decision |
| eLocust3 | Field data capture/transmission | Capture only; JaradGate consumes its exports |
| Locust-PMS | Pesticide stock management | Stock, not where/when to spend it before fledging |
| ML presence models (SVM AUC 0.767; RNN-MaxEnt 0.862; Prithvi 87.7%) | Presence/suitability prediction | Presence ≠ surge triage + allocation under caps |
| Generic knapsack/greedy-by-risk | Resource ranking | No instar clock, redundancy, equity, uncovered-risk |

Gap statement, honestly bounded: in the searched sources, none
allocates scarce control teams + pesticide litres before fledging,
offline, from presence-only reports, with an Arabic field sheet and
explicit uncovered-risk reporting. That is a documented gap in
searched sources, not a world-first claim.

## Payer and livelihood model (honest, no fake revenue)

- **Payer:** national locust centres (ministries of agriculture),
  FAO regional commissions (CLCPRO, CRC), emergency funders
  (CERF, World Bank locust programmes) during upsurges.
- **Pain priced:** a single missed fledging window can turn a
  treatable band into a swarm threatening tens of thousands of
  hectares; centres already spend on aircraft, vehicles and
  pesticide stock — allocation quality decides its return.
- **Model:** MIT core (adoption first); paid regional calibration
  packs (centre's own eLocust3/RAMSES history, local thresholds),
  integration (RAMSES/eLocust3 adapters, Arabic reporting), and
  seasonal support contracts. Indicative pricing to test: a
  calibration pack at the cost of a few team-days of control
  operations; no revenue is claimed or implied yet.
- **Fallback:** NGO/food-security early-action programmes
  (anticipatory action triggers) as secondary buyers.
- **Adoption friction:** zero-dependency offline CLI, JSON in/out,
  Arabic sheet; no account, no cloud, no per-seat licence for core.
- **Objections handled:** "FAO already forecasts" (forecast ≠
  allocation), "our data are thin" (SURVEY_FIRST refusal + survey
  tasking), "pesticide decisions are regulated" (allocation only,
  licensed operators, see operations-and-safety.md).
