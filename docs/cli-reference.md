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

## Text door (0.8.0)

Every JSON file the tool reads (assess input, gate scenarios, model
artifact) is decoded strictly — duplicate keys at any depth
(identical values too), `NaN`/`Infinity` constants, float overflow
(`1e999`), integers over 30 digits, nesting over 100, invalid UTF-8
and lone surrogates are refused by name before scoring (assess exit
2; gate/model exit 3). Measured: `docs/text-door.json`.

## CI gate

```
jaradgate gate --baseline B.json --candidate C.json
  [--max-gate-drop N] [--max-p-upper-drop-pp X]
  [--max-treated-drop-pct Y] [--allow-protective-change]
  [--format text|json]
```

Scenario files wrap an assessment input: `{"input": {...},
"no_safety": false}`. Exit 0 = PASS, 1 = FAIL (named violations),
3 = scenario refused. Only `no_safety` / `teams` /
`pesticide_litres` / `horizon_days` may differ between baseline and
candidate (plus the free-text `_note`): observations, `as_of`, and —
since 0.7.0 — the physical assumptions `rate_l_per_ha` /
`ha_per_team_day` are scenario identity, compared by effective value
(spelling out a default passes), and unknown input keys are refused
by name instead of silently falling back to defaults. Changing a
dose/throughput assumption means regenerating the baseline.
