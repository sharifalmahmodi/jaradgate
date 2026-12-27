#!/usr/bin/env python3
"""CI locust-surge gate benchmark (0.6.0). Legacy measured live on 0.5.0
2026-12-27: `gate` invalid choice exit 2; real FAO example assess exit 0
calibrated and --no-safety (cell [17,44] PREPARE->SURVEY, p_upper
0.3907->0.3482). Fixed column verified here via shipped CLI, including
refusals by name. Writes docs/ci-gate.json."""
import copy, json, os, subprocess, sys, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}
def run(*args):
    r = subprocess.run([sys.executable, "-m", "jaradgate", *args],
                       capture_output=True, text=True, env=env, cwd=ROOT)
    return r.returncode, (r.stdout + r.stderr).strip()
base, reg = "examples/ci-gate/baseline.json", "examples/ci-gate/regressed.json"
out = {"legacy_0.5.0": {"gate_exit": 2, "assess_calibrated_exit": 0,
                        "assess_no_safety_exit": 0,
                        "cell_17_44_calibrated": "PREPARE p_upper 0.3907",
                        "cell_17_44_no_safety": "SURVEY p_upper 0.3482"},
       "fixed_0.6.0": {}}
cases = [("identical", ["gate", "--baseline", base, "--candidate", base]),
         ("regressed", ["gate", "--baseline", base, "--candidate", reg]),
         ("missing_file", ["gate", "--baseline", base,
                           "--candidate", "examples/ci-gate/nope.json"])]
payload = json.load(open(os.path.join(ROOT, base)))["input"]
with tempfile.TemporaryDirectory() as tmp:
    def scenario(name, mutate):
        sc = {"input": copy.deepcopy(payload)}; mutate(sc)
        path = os.path.join(tmp, name + ".json")
        json.dump(sc, open(path, "w")); return path
    refusals = {
        "different_observations": scenario("obs", lambda sc: sc["input"]["observations"][0].update(area_ha=1.0)),
        "different_as_of": scenario("asof", lambda sc: sc["input"].update(as_of="2020-02-16")),
        "unknown_key": scenario("unknown", lambda sc: sc.update(no_saftey=True)),
        "no_safety_not_bool": scenario("bool", lambda sc: sc.update(no_safety="yes")),
        "missing_input": scenario("noinput", lambda sc: sc.pop("input")),
    }
    for name, path in refusals.items():
        cases.append((name, ["gate", "--baseline", base, "--candidate", path]))
    for name, args in cases:
        code, text = run(*args)
        out["fixed_0.6.0"][name] = {"exit": code, "output": text}
json.dump(out, open(os.path.join(ROOT, "docs/ci-gate.json"), "w"), indent=2)
print(json.dumps({k: v["exit"] for k, v in out["fixed_0.6.0"].items()}, indent=2))
