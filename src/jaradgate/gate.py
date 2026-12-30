"""CI locust-surge gate (0.6.0; assumption identity 0.7.0): baseline vs candidate scenario.

`assess` cannot see a *config* regression: dropping the calibrated
safety upper bound (--no-safety) on the real FAO example downgrades
cells (e.g. [17, 44] PREPARE -> SURVEY) and cuts p_upper while assess
still exits 0 (measured on 0.5.0, where `gate` was an invalid choice).
The gate assesses both scenarios on the identical observations and
decision date and fails by name when protection weakens, a cell gate
downgrades, p_upper drops, or treated hectares fall beyond thresholds.
Only no_safety / teams / pesticide_litres / horizon_days may differ.

0.7.0 enforces that promise for the whole input payload: until 0.6.0
only observations/as_of were checked identical, so the physical
assumptions rate_l_per_ha / ha_per_team_day (and unknown/typo'd keys,
which assess ignores in favour of defaults) could differ silently —
a teams 4->1, litres 6000->1500 cut PASSed by inflating throughput
80->800 ha/team-day and cutting the dose 0.75->0.075 L/ha (treated
4480 -> 11200 ha on paper; measured pre-registered in
scripts/assumption_identity_benchmark.py). Now any input difference
outside the capacity allowlist (plus the free-text _note) is refused
by field name before scoring; spelling out a default assumption
explicitly still passes, because effective values are compared.
"""
from __future__ import annotations

from .contracts import ObservationContractError, strict_json_loads

_KEYS = {"input", "no_safety"}
_RANK = {"WATCH": 0, "SURVEY": 1, "PREPARE": 2, "TREAT_NOW": 3}
_IDENTICAL = ("observations", "as_of")
# 0.7.0 assumption identity: capacity may differ (it is what the gate
# judges); _note is free text assess never reads. Everything else in
# the input payload must be effectively identical, and unknown keys
# are refused — assess would ignore a typo'd key and silently fall
# back to a default capacity/assumption.
_MAY_DIFFER = {"teams", "pesticide_litres", "horizon_days", "_note"}
_ASSUMPTION_DEFAULTS = {"rate_l_per_ha": 0.75, "ha_per_team_day": 80}
_KNOWN_INPUT_KEYS = (_MAY_DIFFER | set(_IDENTICAL)
                     | set(_ASSUMPTION_DEFAULTS))


def _check_assumption_identity(base, cand):
    for side, sc in (("baseline", base), ("candidate", cand)):
        unknown = sorted(set(sc["input"]) - _KNOWN_INPUT_KEYS)
        if unknown:
            raise ObservationContractError(
                f"{side} input has unknown key(s) {unknown}; assess "
                "would ignore them and silently use defaults — fix "
                "the key name (known: "
                f"{sorted(_KNOWN_INPUT_KEYS)})")
    for field, default in _ASSUMPTION_DEFAULTS.items():
        b = base["input"].get(field, default)
        c = cand["input"].get(field, default)
        if b != c:
            raise ObservationContractError(
                f"baseline and candidate {field} differ ({b!r} -> "
                f"{c!r}); physical assumptions are part of scenario "
                "identity — the gate compares safety/capacity "
                "configurations only, so a dose/throughput change "
                "must regenerate the baseline, never mask a cut")


def load_scenario(path):
    try:
        with open(path, "rb") as fh:
            # 0.8.0 text door: duplicate keys / NaN / overflow /
            # oversized / deep / invalid UTF-8 refused by name.
            data = strict_json_loads(fh.read(),
                                     source=f"scenario {path}")
    except FileNotFoundError:
        raise ObservationContractError(
            f"scenario file not found: {path}") from None
    except OSError as exc:
        raise ObservationContractError(
            f"scenario {path}: cannot read ({exc.strerror or exc})") from None
    if not isinstance(data, dict) or set(data) - _KEYS:
        raise ObservationContractError(
            f"scenario {path}: expected object with only {sorted(_KEYS)}")
    if "input" not in data or not isinstance(data["input"], dict):
        raise ObservationContractError(
            f"scenario {path}: 'input' assessment object is required")
    sc = {"no_safety": False, **data}
    if not isinstance(sc["no_safety"], bool):
        raise ObservationContractError(
            f"scenario {path}: no_safety must be true/false")
    return sc


def _run(sc):
    from .cli import assess  # lazy: cli imports this module for `gate`
    result = assess(sc["input"], use_safety=not sc.get("no_safety", False))
    cells = {}
    for c in result["cells"]:
        cells[str(c["cell"])] = {"gate": c["gate"],
                                 "p_upper": round(c.get("p_upper", 0.0), 4)}
    return {
        "no_safety": bool(sc.get("no_safety", False)),
        "teams": sc["input"].get("teams", 4),
        "pesticide_litres": sc["input"].get("pesticide_litres", 8000),
        "horizon_days": sc["input"].get("horizon_days", 14),
        "cells": cells,
        "treated_ha": result["summary"]["treated_ha"],
        "cells_allocated": result["summary"]["cells_allocated"],
    }


def compare_scenarios(base, cand, *, max_gate_drop=0,
                      max_p_upper_drop_pp=2.0,
                      max_treated_drop_pct=2.0,
                      allow_protective_change=False):
    for field in _IDENTICAL:
        if base["input"].get(field) != cand["input"].get(field):
            raise ObservationContractError(
                f"baseline and candidate {field} differ; the gate compares "
                "safety/capacity configurations on the identical "
                "observations and decision date only")
    _check_assumption_identity(base, cand)
    b, c = _run(base), _run(cand)
    violations = []
    if not allow_protective_change:
        if c["no_safety"] and not b["no_safety"]:
            violations.append(
                "protective change: safety upper bound removed "
                "(no_safety false->true; calibrated kappa inflation dropped)")
        for field, label in (("teams", "teams lowered"),
                             ("pesticide_litres", "pesticide litres lowered"),
                             ("horizon_days", "horizon shortened")):
            if c[field] < b[field]:
                violations.append(
                    f"protective change: {label} {b[field]}->{c[field]}")
    for name, bc in b["cells"].items():
        cc = c["cells"][name]
        if bc["gate"] in _RANK and cc["gate"] == "SURVEY_FIRST":
            violations.append(
                f"cell gate lost {name}: {bc['gate']}->SURVEY_FIRST "
                "on the identical observations")
        elif bc["gate"] in _RANK and cc["gate"] in _RANK:
            drop = _RANK[bc["gate"]] - _RANK[cc["gate"]]
            if drop > max_gate_drop:
                violations.append(
                    f"cell gate downgrade {name}: {bc['gate']}->{cc['gate']} "
                    f"on the identical observations (drop {drop} > "
                    f"{max_gate_drop})")
        pp = (bc["p_upper"] - cc["p_upper"]) * 100.0
        if pp > max_p_upper_drop_pp:
            violations.append(
                f"p_upper {name} {bc['p_upper']}->{cc['p_upper']} "
                f"(-{pp:.2f}pp > {max_p_upper_drop_pp}pp)")
    if b["treated_ha"]:
        pct = (b["treated_ha"] - c["treated_ha"]) / b["treated_ha"] * 100.0
        if pct > max_treated_drop_pct:
            violations.append(
                f"treated hectares {b['treated_ha']}->{c['treated_ha']} "
                f"(-{pct:.2f}% > {max_treated_drop_pct}%)")
    return {"passed": not violations, "violations": violations,
            "baseline": b, "candidate": c}
