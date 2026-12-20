# CLI reference

```
jaradgate assess input.json [--json] [--no-safety]
```

`--json` prints the full machine result (cells with features,
schedule, summary with uncovered risk and revisit list).
`--no-safety` gates on raw probability instead of the safety upper
bound (κ-inflated). Default prints the English summary + Arabic
control sheet (ورقة المكافحة).

## Input JSON

```json
{
  "as_of": "2020-02-15",
  "teams": 4,
  "pesticide_litres": 6000,
  "horizon_days": 14,
  "rate_l_per_ha": 0.75,
  "ha_per_team_day": 80,
  "observations": [
    {"date": "2020-02-12", "lat": 15.4, "lon": 43.4, "type": "bands",
     "area_ha": 800, "instar": 5, "location": "Wadi …",
     "country": "YE", "breeding": true, "weight": 1.0}
  ]
}
```

- `type`: `bands` | `hoppers` | `adults` | `swarms`.
- `instar`: 1–6, or 7 for fledged; omit if unknown.
- `weight`: optional crop/people exposure multiplier for the cell.
- `rate_l_per_ha`: ULV application rate, typically 0.5–1.0.
- `ha_per_team_day`: ground-team treatment rate.
- `as_of` defaults to the newest observation date.

Cells need ≥3 observations in the prior 42 days with the newest
≤21 days old, else `SURVEY_FIRST`. Gates on safety-upper p:
TREAT_NOW ≥0.55, PREPARE ≥0.35, SURVEY ≥0.18, else WATCH.
Only TREAT_NOW/PREPARE cells with ≥50 treatable ha are allocated.
