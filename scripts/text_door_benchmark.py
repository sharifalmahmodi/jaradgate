#!/usr/bin/env python3
"""Text-door benchmark (0.8.0). Legacy measured live on unmodified
0.7.0, 2026-12-30, by feeding mutated *text* of the shipped Yemen/Red
Sea FAO example / ci-gate baseline / model.json through the three JSON
text doors (assess input, gate scenario, model artifact), all of which
used plain json.load: the parsed-dict contracts (0.3.0-0.7.0) never saw
what the text actually said.

Legacy 0.7.0 (control: treated_ha 4480, cells_allocated 2,
max p_upper 0.8851, exit 0):
  * duplicate "teams": 4 then 1 (also via escaped key "\\u0074eams")
    -> last wins silently, treated_ha 4480 -> 1120, exit 0.
  * duplicate "pesticide_litres": 6000 then 1500 -> treated_ha
    4480 -> 2000, exit 0. Duplicate nested observation "area_ha"
    100.0 then 100000.0 -> output changed, exit 0. Duplicate identical
    "teams": 4, "teams": 4 -> exit 0, byte-identical output.
  * NaN / Infinity / -Infinity / 1e999 in a "_"-metadata key -> exit 0
    (in a known field the allocation contract already refused NaN,
    exit 2).
  * 5000-digit integer -> unnamed ValueError traceback, exit 1
    (assess and gate). Depth-10000 nesting -> RecursionError, exit 1.
    Invalid UTF-8 -> UnicodeDecodeError traceback, exit 1 (all three
    doors). Lone surrogate in a location name -> UnicodeEncodeError
    traceback at print time, exit 1.
  * gate candidate with duplicate "no_safety": true then false ->
    PASS, exit 0; duplicate identical "teams" -> PASS, exit 0.
  * model.json duplicate "safety_kappa": 1.0 then 1.2000000000000002
    -> loaded (checksum matches the parsed dict); weak-last was caught
    by the sha256, invalid UTF-8 / deep / oversized crashed unnamed.

Pre-registered bars for 0.8.0, fixed before the fix was written:
  B1  assess door: duplicate keys at any depth (teams, pesticide,
      nested area_ha, escaped-key, identical-value) refused by key
      name, exit 2, no traceback.
  B2  assess door: NaN/Infinity/-Infinity/1e999 constants, oversized
      integer, depth > 100 nesting, invalid UTF-8 and lone surrogates
      refused by name, exit 2, no traceback.
  B3  gate door: duplicate no_safety (both orders), duplicate teams,
      NaN metadata, oversized integer, deep nesting, invalid UTF-8
      in the candidate refused by name, exit 3, no traceback.
  B4  model door: duplicate safety_kappa (both orders), NaN extra,
      deep nesting, oversized integer, invalid UTF-8 refused as
      ModelContractError by name; shipped model loads, fingerprint
      unchanged.
  B5  controls unchanged byte-for-byte vs 0.7.0: example assess --json
      and sheet stdout sha256, gate baseline-vs-baseline stdout
      sha256, regressed still fails; valid metadata / Arabic name /
      surrogate-pair name / depth-50 metadata / 30-digit metadata
      integer still accepted.

Writes docs/text-door.json; exits 1 if any bar fails."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from jaradgate.model import (ModelContractError, load_model,  # noqa: E402
                             model_fingerprint)

EXAMPLE = open(os.path.join(ROOT, "examples/yemen-red-sea-2020-02-15.json"),
               encoding="utf-8").read()
BASELINE = open(os.path.join(ROOT, "examples/ci-gate/baseline.json"),
                encoding="utf-8").read()
MODEL = open(os.path.join(ROOT, "src/jaradgate/data/model.json"),
             encoding="utf-8").read()
TMP = tempfile.mkdtemp(prefix="jaradgate-text-door-")
ENV = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))


def run_cli(name, data, args):
    path = os.path.join(TMP, name)
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(path, mode) as fh:
        fh.write(data)
    argv = [a.replace("{f}", path) for a in args]
    r = subprocess.run([sys.executable, "-m", "jaradgate"] + argv,
                       capture_output=True, env=ENV)
    return {"exit": r.returncode,
            "stdout_sha256": hashlib.sha256(r.stdout).hexdigest(),
            "stderr": r.stderr.decode("utf-8", "replace").strip()[-300:]}


def assess(name, data):
    return run_cli(name, data, ["assess", "{f}", "--json"])


def gate(name, data):
    return run_cli(name, data, ["gate", "--baseline",
                                os.path.join(ROOT, "examples/ci-gate/"
                                                   "baseline.json"),
                                "--candidate", "{f}"])


def refused(result, exit_code, needle):
    return (result["exit"] == exit_code and needle in result["stderr"]
            and "Traceback" not in result["stderr"])


out = {"legacy_0.7.0": {
           "control": {"treated_ha": 4480.0, "cells_allocated": 2,
                       "max_p_upper": 0.8851, "exit": 0},
           "duplicate_teams_4_then_1_plain_and_escaped_key":
               "exit 0, treated_ha 4480->1120",
           "duplicate_pesticide_6000_then_1500":
               "exit 0, treated_ha 4480->2000",
           "duplicate_nested_area_ha_100_then_100000":
               "exit 0, output changed",
           "duplicate_identical_teams": "exit 0, byte-identical output",
           "nan_infinity_overflow_in_metadata": "exit 0 (all four)",
           "known_field_nan": "already refused exit 2 (0.3.0)",
           "integer_5000_digits": "unnamed ValueError traceback, exit 1",
           "nesting_depth_10000": "RecursionError traceback, exit 1",
           "invalid_utf8": "UnicodeDecodeError traceback, exit 1 "
                           "(assess, gate, model)",
           "lone_surrogate_location_name":
               "UnicodeEncodeError traceback at print, exit 1",
           "gate_duplicate_no_safety_true_then_false": "PASS, exit 0",
           "gate_duplicate_identical_teams": "PASS, exit 0",
           "model_duplicate_kappa_1.0_then_shipped":
               "loaded (sha256 matches parsed dict)",
           "model_weak_last_kappa": "already caught by sha256 (0.4.0)"},
       "fixed_0.8.0": {}}
fixed = out["fixed_0.8.0"]

# B1: assess-door duplicates refused by key name, exit 2.
b1_cases = {
    "duplicate_teams": EXAMPLE.replace(
        '"teams": 4', '"teams": 4, "teams": 1', 1),
    "duplicate_pesticide": EXAMPLE.replace(
        '"pesticide_litres": 6000',
        '"pesticide_litres": 6000, "pesticide_litres": 1500', 1),
    "duplicate_nested_area_ha": EXAMPLE.replace(
        '"area_ha": 100.0', '"area_ha": 100.0, "area_ha": 100000.0', 1),
    "duplicate_teams_escaped_key": EXAMPLE.replace(
        '"teams": 4', '"teams": 4, "\\u0074eams": 1', 1),
    "duplicate_identical_teams": EXAMPLE.replace(
        '"teams": 4', '"teams": 4, "teams": 4', 1),
}
fixed["B1_assess_duplicates"] = {
    k: assess(k + ".json", v) for k, v in b1_cases.items()}
b1 = all(refused(v, 2, "duplicate key")
         for v in fixed["B1_assess_duplicates"].values())

# B2: assess-door constants / oversized / deep / utf8 / surrogate.
b2_cases = {
    "nan_metadata": (EXAMPLE.replace('"as_of"', '"_probe": NaN, '
                                     '"as_of"', 1), "NaN"),
    "infinity_metadata": (EXAMPLE.replace(
        '"as_of"', '"_probe": Infinity, "as_of"', 1), "Infinity"),
    "neg_infinity_metadata": (EXAMPLE.replace(
        '"as_of"', '"_probe": -Infinity, "as_of"', 1), "Infinity"),
    "overflow_1e999_metadata": (EXAMPLE.replace(
        '"as_of"', '"_probe": 1e999, "as_of"', 1), "1e999"),
    "integer_5000_digits": (EXAMPLE.replace(
        '"as_of"', '"_probe": ' + "9" * 5000 + ', "as_of"', 1),
        "integer"),
    "nesting_depth_10000": (EXAMPLE.replace(
        '"as_of"', '"_probe": ' + "[" * 10000 + "]" * 10000 +
        ', "as_of"', 1), "nesting"),
    "nesting_depth_101": (EXAMPLE.replace(
        '"as_of"', '"_probe": ' + "[" * 101 + "]" * 101 +
        ', "as_of"', 1), "nesting"),
    "invalid_utf8": (b'{"as_of": "2020-02-15", "observations": '
                     b'[{"date": "2020-02-12", "lat": 15.4, "lon": 43.4,'
                     b' "type": "bands", "area_ha": 800,'
                     b' "location": "X\xff"}]}', "UTF-8"),
    "lone_surrogate_name": (EXAMPLE.replace(
        '"Al-Dekeya"', '"Al-Dekeya \\ud800"', 1), "surrogate"),
}
fixed["B2_assess_text"] = {k: assess(k + ".json", v[0])
                           for k, v in b2_cases.items()}
b2 = all(refused(fixed["B2_assess_text"][k], 2, needle)
         for k, (_, needle) in b2_cases.items())

# B3: gate-door candidate text refused by name, exit 3.
b3_cases = {
    "duplicate_no_safety_true_then_false": (
        BASELINE.rstrip()[:-1] +
        ', "no_safety": true, "no_safety": false}', "duplicate key"),
    "duplicate_no_safety_false_then_true": (
        BASELINE.rstrip()[:-1] +
        ', "no_safety": false, "no_safety": true}', "duplicate key"),
    "duplicate_identical_teams": (BASELINE.replace(
        '"teams": 4', '"teams": 4, "teams": 4', 1), "duplicate key"),
    "nan_metadata": (BASELINE.replace(
        '"teams": 4', '"teams": 4, "_probe": NaN', 1), "NaN"),
    "integer_5000_digits": ('{"_probe": ' + "9" * 5000 +
                            ', "input": {}}', "integer"),
    "nesting_depth_10000": ('{"_probe": ' + "[" * 10000 + "]" * 10000 +
                            ', "input": {}}', "nesting"),
    "invalid_utf8": (b'{"input": {"x": "\xff"}}', "UTF-8"),
}
fixed["B3_gate_text"] = {k: gate(k + ".json", v[0])
                         for k, v in b3_cases.items()}
b3 = all(refused(fixed["B3_gate_text"][k], 3, needle)
         for k, (_, needle) in b3_cases.items())

# B4: model door refused as ModelContractError by name.
b4_cases = {
    "duplicate_kappa_1.0_then_shipped": (
        MODEL.replace('"safety_kappa": 1.2000000000000002',
                      '"safety_kappa": 1.0, '
                      '"safety_kappa": 1.2000000000000002'),
        "duplicate key"),
    "duplicate_kappa_shipped_then_1.0": (
        MODEL.replace('"safety_kappa": 1.2000000000000002',
                      '"safety_kappa": 1.2000000000000002, '
                      '"safety_kappa": 1.0'),
        "duplicate key"),
    "nan_extra": (MODEL.replace(
        '"trained_on":', '"_probe": NaN, "trained_on":'), "NaN"),
    "deep_extra": (MODEL.replace(
        '"trained_on":',
        '"_probe": ' + "[" * 10000 + "]" * 10000 + ', "trained_on":'),
        "nesting"),
    "integer_5000_digits": (MODEL.replace(
        '"trained_on":',
        '"_probe": ' + "9" * 5000 + ', "trained_on":'), "integer"),
    "invalid_utf8": (b'{"x": "\xff"}', "UTF-8"),
}
fixed["B4_model_text"] = {}
for name, (data, needle) in b4_cases.items():
    path = os.path.join(TMP, "model_" + name + ".json")
    with open(path, "wb" if isinstance(data, bytes) else "w") as fh:
        fh.write(data)
    try:
        load_model(path)
        fixed["B4_model_text"][name] = {"outcome": "loaded"}
    except ModelContractError as exc:
        fixed["B4_model_text"][name] = {"outcome": "refused",
                                        "error": str(exc)[:300]}
    except Exception as exc:  # unnamed crash = bar failure, recorded
        fixed["B4_model_text"][name] = {
            "outcome": "unnamed " + type(exc).__name__,
            "error": str(exc)[:200]}
shipped = load_model()
fixed["B4_shipped_fingerprint"] = model_fingerprint(shipped)
b4 = (all(fixed["B4_model_text"][k]["outcome"] == "refused"
          and needle in fixed["B4_model_text"][k]["error"]
          for k, (_, needle) in b4_cases.items())
      and fixed["B4_shipped_fingerprint"] == "22d468d3e35dc8b2")

# B5: controls byte-identical to 0.7.0 + valid text still accepted.
controls = {
    "example_assess_json": run_cli(
        "c1.json", EXAMPLE, ["assess", "{f}", "--json"]),
    "example_assess_sheet": run_cli("c2.json", EXAMPLE,
                                    ["assess", "{f}"]),
    "gate_baseline_vs_baseline": gate("c4.json", BASELINE),
    "gate_regressed": run_cli(
        "c5.json", BASELINE,
        ["gate", "--baseline", "{f}", "--candidate",
         os.path.join(ROOT, "examples/ci-gate/regressed.json")]),
    "valid_metadata_depth50_bigint30": assess("c6.json", EXAMPLE.replace(
        '"as_of"',
        '"_probe": {"deep": ' + "[" * 50 + "1" + "]" * 50 +
        ', "n": ' + "9" * 30 + '}, "as_of"', 1)),
    "arabic_and_emoji_pair_name": assess("c7.json", EXAMPLE.replace(
        '"Al-Dekeya"',
        '"\\u0627\\u0644\\u062f\\u0642\\u064a\\u0629 '
        '\\ud83d\\ude00"', 1)),
}
expected = {
    "example_assess_json": (0, "1f1a627af2b1f65f199d7096dd1210d2eabbcd"
                               "2603a9ad5146ea05a8f3985ad8"),
    "example_assess_sheet": (0, "c73224afffed8953a9bfad5240e64c440511f47"
                                "5d99012541b9e61826def0bcb"),
    "gate_baseline_vs_baseline": (0, "f679b5ecbef32b8b37dcd831f3d2ba0a0"
                                     "ccf018fa6fd9fe3f5f97095e3fef247"),
    "gate_regressed": (1, None),
    "valid_metadata_depth50_bigint30": (0, None),
    "arabic_and_emoji_pair_name": (0, None),
}
fixed["B5_controls"] = controls
b5 = all(controls[k]["exit"] == code
         and (sha is None or controls[k]["stdout_sha256"] == sha)
         for k, (code, sha) in expected.items())

bars = {"B1": b1, "B2": b2, "B3": b3, "B4": b4, "B5": b5}
out["bars"] = bars
out["residuals"] = [
    "identical-value duplicates are refused too: the text is "
    "ambiguous even when both copies agree today",
    "dict-API callers (assess(payload), compare_scenarios, "
    "validate_model on an already-parsed dict) bypass the text door "
    "by construction; the parsed-dict contracts still apply",
    "integers over 30 digits and nesting over 100 are refused at "
    "the text door even inside _-metadata",
    "headline metrics unchanged, not re-run",
]
with open(os.path.join(ROOT, "docs/text-door.json"), "w",
          encoding="utf-8") as fh:
    json.dump(out, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
for name, ok in bars.items():
    print(f"{name}: {'PASS' if ok else 'FAIL'}")
print("text-door benchmark:", "ALL BARS PASS" if all(bars.values())
      else "BARS FAILED")
sys.exit(0 if all(bars.values()) else 1)
