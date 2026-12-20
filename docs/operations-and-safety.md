# Operations and safety

JaradGate is decision support for a national locust centre or
regional commission. It allocates teams and litres to cells; it
never prescribes a pesticide, dose, or spray operation.

- **Licensed operators only.** ULV pesticide is applied only by
  trained, licensed control teams under national regulation, with
  full PPE, buffer zones from water/settlements/apiaries, and
  re-entry intervals per product label. The `rate_l_per_ha` input is
  a planning figure (typically 0.5–1.0 L/ha ULV), not a prescription.
- **EHS.** Follow FAO pesticide-management guidance: empty-container
  disposal, no spraying near water bodies or flowering crops with
  pollinators active, weather limits (wind/temperature inversion),
  and medical surveillance of operators. Stockpile locations and
  team movements are sensitive — keep inputs local; the tool is
  offline by design.
- **Survey before spray.** SURVEY_FIRST and SURVEY gates exist so
  scarce pesticide is not spent on stale or thin reporting. A cell
  with no reports is unobserved, not empty.
- **Uncovered risk is a planning output**, not a failure to hide:
  use revisit-by dates to schedule survey teams and to request
  regional support (CLCPRO/CRC) or emergency stock before fledging.
- **Runbook.** Weekly during breeding season: export observations →
  run assess → coordinator confirms gates against ground truth →
  allocate → record treated hectares/litres → feed outcomes back for
  local recalibration. Rollback is trivial: the tool writes nothing;
  previous JSON inputs reproduce previous sheets exactly.
- **Limits.** One-season validation; presence-only bias (roads and
  accessible wadis are over-reported); 1-degree cells blur exact band
  locations — teams still navigate by the underlying reports.
