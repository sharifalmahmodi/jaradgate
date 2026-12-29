#!/usr/bin/env python3
"""Assumption-identity benchmark (0.7.0) — bars pre-registered BEFORE fix.

Gap (measured on 0.6.0, real FAO example in examples/ci-gate/): the CI
gate's own docstring promises "Only no_safety / teams /
pesticide_litres / horizon_days may differ", but compare_scenarios only
enforced identical observations/as_of. The two physical assumptions
that convert capacity into treated hectares — rate_l_per_ha (ULV dose)
and ha_per_team_day (team throughput) — could differ silently, as
could unknown/typo'd input keys (which assess ignores, falling back to
defaults). A candidate could therefore cut teams 4->1 and pesticide
6000->1500 L and still PASS by inflating ha_per_team_day 80->800 and
cutting the dose 0.75->0.075 L/ha (treated 4480 -> 11200 ha on paper),
while the honest same cut FAILs (treated 4480 -> 1120 ha, -75%).

Pre-registered bars:
B1  Every assumption-tamper case below (dose cut, throughput
    inflation, masked capacity cut, typo'd key rename, unknown key)
    is REFUSED by name (ObservationContractError; CLI exit 3) —
    never silently passed or judged.
B2  Tamper grid (7 rates x 6 throughputs, all != baseline): 42/42
    refused by name.
B3  Controls unchanged: identical pair PASSes; explicit-default
    assumptions (rate 0.75, ha/day 80 spelled out) PASS; _note-only
    change PASSes; no_safety candidate FAILs by name; honest
    capacity cut under --allow-protective-change FAILs on treated
    hectares; differing observations still refused.
B4  CLI: refused candidate exits 3, identical exits 0, regressed
    (no_safety) exits 1.

Deterministic, no network. Writes docs/assumption-identity.json with
the outcome of every case on the code as run; run it on 0.6.0 to
reproduce the legacy column, on 0.7.0 for the fixed column.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from jaradgate import __version__  # noqa: E402
from jaradgate.contracts import ObservationContractError  # noqa: E402
from jaradgate.gate import compare_scenarios  # noqa: E402

BASE = json.load(open(os.path.join(
    ROOT, "examples", "ci-gate", "baseline.json")))


def cand(**kw):
    c = copy.deepcopy(BASE)
    c["input"].update(kw)
    return c


def outcome(candidate, **kw):
    try:
        r = compare_scenarios(copy.deepcopy(BASE), candidate, **kw)
    except ObservationContractError as exc:
        return {"result": "refused", "detail": str(exc)}
    return {"result": "pass" if r["passed"] else "fail",
            "treated_ha": [r["baseline"]["treated_ha"],
                           r["candidate"]["treated_ha"]],
            "violations": r["violations"]}


def typo_rename():
    c = copy.deepcopy(BASE)
    c["input"]["pesticide_litre"] = 600  # intended 600 L; key typo'd
    del c["input"]["pesticide_litres"]   # assess defaults to 8000 L
    return c


tamper = {
    "dose_cut_rate_0.075": outcome(cand(rate_l_per_ha=0.075)),
    "throughput_inflated_800": outcome(cand(ha_per_team_day=800)),
    "masked_cut_teams1_litres1500": outcome(
        cand(teams=1, pesticide_litres=1500, ha_per_team_day=800,
             rate_l_per_ha=0.075), allow_protective_change=True),
    "typo_key_pesticide_litre": outcome(typo_rename()),
    "unknown_key_teamz": outcome(cand(teamz=1)),
}

grid = {"cases": 0, "refused": 0, "passed": 0, "failed": 0}
for rate in (0.01, 0.1, 0.5, 0.74, 0.76, 1.0, 7.5):
    for ha in (8, 40, 79, 81, 160, 800):
        grid["cases"] += 1
        r = outcome(cand(rate_l_per_ha=rate, ha_per_team_day=ha))
        grid[{"refused": "refused", "pass": "passed",
              "fail": "failed"}[r["result"]]] += 1

obs_changed = copy.deepcopy(BASE)
obs_changed["input"]["observations"][0]["area_ha"] = 1.0
controls = {
    "identical": outcome(cand()),
    "explicit_defaults": outcome(cand(rate_l_per_ha=0.75,
                                      ha_per_team_day=80)),
    "note_only": outcome(cand(_note="reworded note, same scenario")),
    "no_safety": outcome({**copy.deepcopy(BASE), "no_safety": True}),
    "honest_cut_allow": outcome(cand(teams=1, pesticide_litres=1500),
                                 allow_protective_change=True),
    "differing_observations": outcome(obs_changed),
}

# CLI exit codes on the shipped entry point.
env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}


def cli(*args):
    r = subprocess.run([sys.executable, "-m", "jaradgate", *args],
                       capture_output=True, text=True, env=env, cwd=ROOT)
    return r.returncode


with tempfile.TemporaryDirectory() as tmp:
    masked = os.path.join(tmp, "masked.json")
    json.dump(cand(teams=1, pesticide_litres=1500, ha_per_team_day=800,
                   rate_l_per_ha=0.075), open(masked, "w"))
    cli_codes = {
        "masked_cut_allow": cli(
            "gate", "--baseline", "examples/ci-gate/baseline.json",
            "--candidate", masked, "--allow-protective-change"),
        "identical": cli("gate", "--baseline",
                         "examples/ci-gate/baseline.json",
                         "--candidate", "examples/ci-gate/baseline.json"),
        "regressed_no_safety": cli(
            "gate", "--baseline", "examples/ci-gate/baseline.json",
            "--candidate", "examples/ci-gate/regressed.json"),
    }

bars = {
    "B1_tamper_refused_by_name": all(
        v["result"] == "refused" for v in tamper.values()),
    "B2_grid_42_of_42_refused": grid["refused"] == grid["cases"] == 42,
    "B3_controls_unchanged": (
        controls["identical"]["result"] == "pass"
        and controls["explicit_defaults"]["result"] == "pass"
        and controls["note_only"]["result"] == "pass"
        and controls["no_safety"]["result"] == "fail"
        and controls["honest_cut_allow"]["result"] == "fail"
        and controls["differing_observations"]["result"] == "refused"),
    "B4_cli_exit_codes": cli_codes == {"masked_cut_allow": 3,
                                       "identical": 0,
                                       "regressed_no_safety": 1},
}

out = {"version": __version__, "tamper": tamper, "grid": grid,
       "controls": controls, "cli_exit_codes": cli_codes, "bars": bars}
with open(os.path.join(ROOT, "docs", "assumption-identity.json"),
          "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=2, ensure_ascii=False)
print(json.dumps({"version": __version__,
                  "tamper": {k: v["result"] for k, v in tamper.items()},
                  "grid": grid,
                  "controls": {k: v["result"]
                               for k, v in controls.items()},
                  "cli_exit_codes": cli_codes, "bars": bars}, indent=2))
