import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from jaradgate.allocate import (AllocationInputError, gate_for,  # noqa: E402
                                qafza_allocate, urgency)
from jaradgate.cli import assess, main  # noqa: E402
from jaradgate.features import (FEATURES, cell_key, days_to_fledging,  # noqa: E402
                                derive, kde_score)
from jaradgate.model import (ModelContractError, load_model,  # noqa: E402
                             model_fingerprint, predict_proba,
                             safety_upper, validate_model)
from jaradgate.contracts import ObservationContractError  # noqa: E402
from jaradgate.report import render  # noqa: E402


def obs(date, typ="bands", area=300.0, instar=4, lat=15.4, lon=43.4):
    return {"date": date, "lat": lat, "lon": lon, "type": typ,
            "area_ha": area, "instar": instar, "country": "YE",
            "location": "Wadi Test", "breeding": True}


def cell(cid, region="YE", p=0.8, treatable=1000.0, dtf=7.0, weight=1.0):
    return {"cell": cid, "region": region, "p_surge": p, "p_gate": p,
            "treatable_ha": treatable, "days_to_fledging": dtf,
            "weight": weight}


class TestFeatures(unittest.TestCase):
    def test_cell_key(self):
        self.assertEqual(cell_key(15.9, 43.1), (15, 43))
        self.assertEqual(cell_key(-0.5, -0.5), (-1, -1))

    def test_days_to_fledging_clock(self):
        self.assertEqual(days_to_fledging(5), 6.0)
        self.assertEqual(days_to_fledging(1), 30.0)
        self.assertEqual(days_to_fledging(7), 0.0)
        self.assertIsNone(days_to_fledging(None))

    def test_derive_features_complete(self):
        import datetime
        o = [obs("2020-02-10"), obs("2020-02-12", "hoppers", 200, 3),
             obs("2020-02-14", "adults", 100, None)]
        feats, extras = derive(o, [], datetime.date(2020, 2, 15), 15.5, 43.5)
        self.assertEqual(set(feats), set(FEATURES))
        self.assertEqual(extras["greg_area_42"], 500.0)
        self.assertEqual(extras["days_to_fledging"], 7.0)  # instar4 clock 12 - age 5

    def test_fledging_deadline_ages_with_observation(self):
        import datetime
        # Instar-5 band seen 14 days ago: clock 6 - age 14 -> fledged.
        o = [obs("2020-02-01", "bands", 300, 5), obs("2020-02-13"),
             obs("2020-02-14", "adults", 100, None)]
        _, extras = derive(o, [], datetime.date(2020, 2, 15), 15.5, 43.5)
        self.assertEqual(extras["days_to_fledging"], 0.0)
        # Same band seen yesterday keeps 5 days on the clock.
        o[0] = obs("2020-02-14", "bands", 300, 5)
        _, extras = derive(o, [], datetime.date(2020, 2, 15), 15.5, 43.5)
        self.assertEqual(extras["days_to_fledging"], 5.0)

    def test_refusal_too_few_obs(self):
        import datetime
        with self.assertRaises(ValueError):
            derive([obs("2020-02-14")], [], datetime.date(2020, 2, 15),
                   15.5, 43.5)

    def test_refusal_stale_obs(self):
        import datetime
        o = [obs("2020-01-05"), obs("2020-01-06"), obs("2020-01-07")]
        with self.assertRaises(ValueError):
            derive(o, [], datetime.date(2020, 2, 15), 15.5, 43.5)

    def test_clock_weights_late_instar_higher(self):
        import datetime
        as_of = datetime.date(2020, 2, 15)
        late = kde_score([obs("2020-02-14", instar=5)], as_of, clock=True)
        early = kde_score([obs("2020-02-14", instar=1)], as_of, clock=True)
        static = kde_score([obs("2020-02-14", instar=5)], as_of, clock=False)
        self.assertGreater(late, early)
        self.assertNotAlmostEqual(late, static)


class TestModel(unittest.TestCase):
    def test_model_loads_and_predicts_in_range(self):
        model = load_model()
        self.assertIn("stumps", model)
        feats = {name: 0.0 for name in FEATURES}
        p = predict_proba(feats, model)
        self.assertTrue(0.0 < p < 1.0)

    def test_safety_upper_inflates(self):
        self.assertGreater(safety_upper(0.3), 0.3)
        self.assertLess(safety_upper(0.99), 1.0)


class TestQafza(unittest.TestCase):
    def test_gate_thresholds(self):
        self.assertEqual(gate_for(0.9), "TREAT_NOW")
        self.assertEqual(gate_for(0.4), "PREPARE")
        self.assertEqual(gate_for(0.2), "SURVEY")
        self.assertEqual(gate_for(0.05), "WATCH")

    def test_urgency_window_peaks_before_fledging(self):
        self.assertGreater(urgency(7), urgency(0))
        self.assertGreater(urgency(7), urgency(30))

    def test_caps_respected(self):
        cells = [cell((15, 43 + i), p=0.9 - i * 0.05, treatable=5000)
                 for i in range(6)]
        _, _, s = qafza_allocate(cells, teams=2, pesticide_litres=3000,
                                 horizon_days=14)
        self.assertLessEqual(s["litres_used"], 3000 + 1e-6)
        self.assertLessEqual(s["team_days_used"], 28 + 1e-6)

    def test_litre_cap_binds(self):
        cells = [cell((15, 43), treatable=100000)]
        _, jobs, s = qafza_allocate(cells, teams=100,
                                    pesticide_litres=750, horizon_days=14)
        self.assertAlmostEqual(s["litres_used"], 750.0, places=1)
        self.assertAlmostEqual(jobs[0]["treated_ha"], 1000.0, places=1)

    def test_partial_treatment_of_huge_cell(self):
        cells = [cell((15, 43), treatable=50000)]
        schedule, _, _ = qafza_allocate(cells, teams=1,
                                        pesticide_litres=100000,
                                        horizon_days=14)
        self.assertEqual(len(schedule), 1)
        self.assertLess(schedule[0]["treated_ha"], 50000)

    def test_equity_floor_covers_regions(self):
        cells = [cell((15, 43), region="YE", p=0.95),
                 cell((16, 44), region="YE", p=0.94),
                 cell((17, 45), region="ER", p=0.60)]
        schedule, _, _ = qafza_allocate(cells, teams=10,
                                        pesticide_litres=100000,
                                        horizon_days=14)
        self.assertEqual(schedule[0]["phase"], "equity")
        regions = {a["region"] for a in schedule if a["phase"] == "equity"}
        self.assertEqual(regions, {"YE", "ER"})

    def test_redundancy_decay_spreads_allocation(self):
        # Two identical neighbours + one identical far cell, caps for ~2:
        # with decay the far cell should beat the second neighbour.
        cells = [cell((15, 43), p=0.9), cell((15, 44), p=0.9),
                 cell((20, 50), p=0.9)]
        schedule, _, _ = qafza_allocate(
            cells, teams=2, pesticide_litres=100000, horizon_days=14,
            ha_per_team_day=80, equity=False)
        chosen = [tuple(a["cell"]) for a in schedule]
        self.assertIn((20, 50), chosen)

    def test_uncovered_risk_and_revisit_reported(self):
        cells = [cell((15, 43), p=0.9, treatable=100000, dtf=6),
                 cell((18, 48), p=0.8, treatable=100000, dtf=12)]
        _, _, s = qafza_allocate(cells, teams=1, pesticide_litres=750,
                                 horizon_days=7, as_of="2020-02-15")
        self.assertGreater(s["uncovered_risk_ha"], 0)
        self.assertTrue(s["revisit"])
        self.assertIn("revisit_by", s["revisit"][0])

    def test_watch_cells_not_allocated(self):
        cells = [cell((15, 43), p=0.05)]
        schedule, _, _ = qafza_allocate(cells, teams=4,
                                        pesticide_litres=8000,
                                        horizon_days=14)
        self.assertEqual(schedule, [])


class TestInputContract(unittest.TestCase):
    """0.3.0: impossible allocation inputs are refused by name,
    never silently clamped into a plausible-looking wrong plan."""

    def test_negative_resources_refused(self):
        cells = [cell((15, 43))]
        for kw in ({"teams": -4}, {"pesticide_litres": -8000},
                   {"horizon_days": -14}, {"rate_l_per_ha": -0.75},
                   {"rate_l_per_ha": 0}, {"ha_per_team_day": 0},
                   {"teams": float("nan")},
                   {"pesticide_litres": float("inf")}):
            with self.assertRaises(AllocationInputError, msg=str(kw)):
                qafza_allocate(cells, **kw)

    def test_impossible_cell_values_refused(self):
        for bad in (cell((15, 43), p=1.5), cell((15, 43), p=-0.2),
                    cell((15, 43), p=float("nan")),
                    cell((15, 43), treatable=-1000.0),
                    cell((15, 43), treatable=float("nan")),
                    cell((15, 43), weight=-1.0),
                    cell((15, 43), dtf=float("nan")),
                    cell((float("nan"), 43))):
            with self.assertRaises(AllocationInputError, msg=str(bad)):
                qafza_allocate([bad])

    def test_duplicate_cell_ids_refused(self):
        # 0.2.0 collapsed the two rows: schedule reported 750 L
        # while the summary said 1500 L used.
        with self.assertRaises(AllocationInputError):
            qafza_allocate([cell((15, 43)), cell((15.0, 43.0))],
                           teams=10, pesticide_litres=100000)

    def test_zero_resources_stay_legal(self):
        cells = [cell((15, 43)), cell((16, 45), region="ER", p=0.7,
                                      treatable=800.0)]
        for kw in ({"teams": 0}, {"pesticide_litres": 0},
                   {"horizon_days": 0}):
            schedule, _, s = qafza_allocate(cells, **kw)
            self.assertEqual(schedule, [])
            self.assertAlmostEqual(s["uncovered_risk_ha"], 1360.0)

    def test_refusal_is_value_error_with_field_name(self):
        with self.assertRaisesRegex(ValueError, "teams"):
            qafza_allocate([cell((15, 43))], teams=-1)

    def test_cli_invalid_payload_exits_2(self):
        import contextlib
        import io
        import tempfile
        payload = dict(TestCli.PAYLOAD, teams=-2)
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as fh:
            json.dump(payload, fh)
            path = fh.name
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(["assess", path])
        self.assertEqual(code, 2)
        self.assertIn("invalid allocation input", err.getvalue())
        self.assertIn("teams", err.getvalue())


class TestCli(unittest.TestCase):
    PAYLOAD = {"as_of": "2020-02-15", "teams": 2,
               "pesticide_litres": 4000, "horizon_days": 14,
               "observations": [
                   obs("2020-02-10"), obs("2020-02-12", "hoppers", 500, 5),
                   obs("2020-02-14", "bands", 800, 5),
                   obs("2020-01-01", "adults", 50, None, 20.4, 50.4)]}

    def test_assess_json_structure(self):
        result = assess(self.PAYLOAD)
        gates = {c["gate"] for c in result["cells"]}
        self.assertIn("SURVEY_FIRST", gates)  # lone stale cell refused
        json.dumps(result)  # serialisable
        self.assertIn("uncovered_risk_ha", result["summary"])

    def test_arabic_sheet_rendered(self):
        text = render(assess(self.PAYLOAD))
        self.assertIn("ورقة المكافحة", text)
        self.assertIn("غياب المشاهدات لا يعني غياب الجراد", text)


class TestArtifactContract(unittest.TestCase):
    def test_missing_kappa_refused_by_name(self):
        import copy
        m = copy.deepcopy(load_model()); m.pop("safety_kappa")
        with self.assertRaises(ModelContractError) as ctx:
            validate_model(m)
        self.assertIn("safety_kappa", str(ctx.exception))

    def test_swapped_stumps_caught_by_checksum(self):
        import copy
        m = copy.deepcopy(load_model())
        for st in m["stumps"]:
            st["left"], st["right"] = st["right"], st["left"]
        validate_model(m, check_checksum=False)  # schema-valid...
        with self.assertRaises(ModelContractError) as ctx:
            validate_model(m)  # ...but not the shipped model
        self.assertIn("sha256", str(ctx.exception))

    def test_clean_artifact_valid_and_sheet_fingerprinted(self):
        m = load_model()
        self.assertIs(validate_model(m), m)
        result = assess(TestCli.PAYLOAD)
        self.assertEqual(result["model_fingerprint"], model_fingerprint(m))
        sheet = render(result)
        self.assertIn(model_fingerprint(m), sheet)
        self.assertIn("2020-02-15", sheet)


class TestObservationContract(unittest.TestCase):
    def _payload(self, **obs_kw):
        import copy
        p = copy.deepcopy(TestCli.PAYLOAD)
        for o in p["observations"]:
            o.update(obs_kw)
        return p

    def test_type_typo_refused_by_name(self):
        with self.assertRaises(ObservationContractError) as ctx:
            assess(self._payload(type="band"))
        self.assertIn("observations[0].type", str(ctx.exception))

    def test_impossible_fields_refused_by_name(self):
        for kw, field in (({"lat": 999}, ".lat"), ({"instar": 99}, ".instar"),
                          ({"area_ha": -5}, ".area_ha"),
                          ({"date": "2020-03-16"}, ".date"),
                          ({"breeding": "false"}, ".breeding")):
            with self.assertRaises(ObservationContractError) as ctx:
                assess(self._payload(**kw))
            self.assertIn(field, str(ctx.exception))

    def test_fractional_teams_refused_and_weight_zero_honoured(self):
        import copy
        p = copy.deepcopy(TestCli.PAYLOAD); p["teams"] = 2.9
        with self.assertRaises(AllocationInputError):
            assess(p)
        result = assess(self._payload(weight=0))
        self.assertTrue(all(c.get("weight", 1.0) == 0.0
                            for c in result["cells"]))

    def test_cli_bad_input_exit_2_no_sheet(self):
        import tempfile
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as fh:
            fh.write("{not json"); bad = fh.name
        self.assertEqual(main(["assess", bad]), 2)
        self.assertEqual(main(["assess", "/nonexistent/x.json"]), 2)


class TestCiGate(unittest.TestCase):
    def _scenario(self, **kw):
        import copy, json, os
        path = os.path.join(os.path.dirname(__file__), "..", "examples",
                            "ci-gate", "baseline.json")
        sc = json.load(open(path)); sc.update(kw); return sc

    def test_identical_passes_no_safety_fails_by_name(self):
        from jaradgate.gate import compare_scenarios
        base = self._scenario()
        self.assertTrue(compare_scenarios(base, self._scenario())["passed"])
        bad = compare_scenarios(base, self._scenario(no_safety=True))
        self.assertFalse(bad["passed"])
        self.assertTrue(any("safety upper bound removed" in v
                            for v in bad["violations"]))
        self.assertTrue(any("gate downgrade" in v for v in bad["violations"]))

    def test_differing_observations_refused_by_name(self):
        from jaradgate.gate import compare_scenarios
        cand = self._scenario()
        cand["input"]["observations"][0]["area_ha"] = 1.0
        with self.assertRaises(ObservationContractError):
            compare_scenarios(self._scenario(), cand)

    def test_assumption_change_refused_by_name(self):
        # 0.7.0: dose/throughput are scenario identity, not capacity.
        from jaradgate.gate import compare_scenarios
        for field, value in (("rate_l_per_ha", 0.075),
                             ("ha_per_team_day", 800)):
            cand = self._scenario()
            cand["input"][field] = value
            with self.assertRaises(ObservationContractError) as ctx:
                compare_scenarios(self._scenario(), cand)
            self.assertIn(field, str(ctx.exception))

    def test_masked_capacity_cut_refused_not_passed(self):
        # 0.7.0: teams 4->1 + litres 6000->1500 masked by inflated
        # assumptions passed on 0.6.0 (treated 4480 -> 11200 ha).
        from jaradgate.gate import compare_scenarios
        cand = self._scenario()
        cand["input"].update(teams=1, pesticide_litres=1500,
                             ha_per_team_day=800, rate_l_per_ha=0.075)
        with self.assertRaises(ObservationContractError):
            compare_scenarios(self._scenario(), cand,
                              allow_protective_change=True)
        # The honest same cut is still judged (and fails), not refused.
        honest = self._scenario()
        honest["input"].update(teams=1, pesticide_litres=1500)
        result = compare_scenarios(self._scenario(), honest,
                                   allow_protective_change=True)
        self.assertFalse(result["passed"])

    def test_unknown_input_key_refused_by_name(self):
        # 0.7.0: a typo'd key must not silently fall back to defaults.
        from jaradgate.gate import compare_scenarios
        cand = self._scenario()
        cand["input"]["pesticide_litre"] = cand["input"].pop(
            "pesticide_litres")
        with self.assertRaises(ObservationContractError) as ctx:
            compare_scenarios(self._scenario(), cand)
        self.assertIn("pesticide_litre", str(ctx.exception))

    def test_explicit_defaults_and_note_still_pass(self):
        # 0.7.0 control: effective values compared, _note may differ.
        from jaradgate.gate import compare_scenarios
        cand = self._scenario()
        cand["input"].update(rate_l_per_ha=0.75, ha_per_team_day=80,
                             _note="reworded")
        self.assertTrue(compare_scenarios(self._scenario(),
                                          cand)["passed"])


class TestTextDoor(unittest.TestCase):
    # 0.8.0: the three JSON text doors decode strictly; on 0.7.0 a
    # duplicate "teams" 4-then-1 silently cut treated_ha 4480 -> 1120
    # on the real example with exit 0 (docs/text-door.json).
    def _tmp(self, data):
        import tempfile
        with tempfile.NamedTemporaryFile(
                "wb", suffix=".json", delete=False) as fh:
            fh.write(data if isinstance(data, bytes)
                     else data.encode())
            return fh.name

    def _example(self):
        path = os.path.join(os.path.dirname(__file__), "..", "examples",
                            "yemen-red-sea-2020-02-15.json")
        return open(path, encoding="utf-8").read()

    def test_duplicate_teams_refused_exit_2(self):
        text = self._example().replace(
            '"teams": 4', '"teams": 4, "teams": 1', 1)
        self.assertEqual(main(["assess", self._tmp(text), "--json"]), 2)
        escaped = self._example().replace(
            '"teams": 4', '"teams": 4, "\\u0074eams": 1', 1)
        self.assertEqual(main(["assess", self._tmp(escaped)]), 2)
        identical = self._example().replace(
            '"teams": 4', '"teams": 4, "teams": 4', 1)
        self.assertEqual(main(["assess", self._tmp(identical)]), 2)

    def test_constants_oversized_deep_utf8_surrogate_exit_2(self):
        ex = self._example()
        cases = [
            ex.replace('"as_of"', '"_probe": NaN, "as_of"', 1),
            ex.replace('"as_of"', '"_probe": 1e999, "as_of"', 1),
            ex.replace('"as_of"', '"_probe": ' + "9" * 5000 +
                       ', "as_of"', 1),
            ex.replace('"as_of"', '"_probe": ' + "[" * 101 + "]" * 101 +
                       ', "as_of"', 1),
            ex.replace('"Al-Dekeya"', '"Al-Dekeya \\ud800"', 1),
            b'{"observations": [{"location": "X\xff"}]}',
        ]
        for data in cases:
            self.assertEqual(main(["assess", self._tmp(data)]), 2)

    def test_gate_duplicate_no_safety_refused_exit_3(self):
        base = os.path.join(os.path.dirname(__file__), "..", "examples",
                            "ci-gate", "baseline.json")
        cand = open(base, encoding="utf-8").read().rstrip()[:-1] + \
            ', "no_safety": true, "no_safety": false}'
        self.assertEqual(main(["gate", "--baseline", base,
                               "--candidate", self._tmp(cand)]), 3)

    def test_model_duplicate_kappa_refused_by_name(self):
        path = os.path.join(os.path.dirname(__file__), "..", "src",
                            "jaradgate", "data", "model.json")
        text = open(path, encoding="utf-8").read().replace(
            '"safety_kappa": 1.2000000000000002',
            '"safety_kappa": 1.0, "safety_kappa": 1.2000000000000002')
        with self.assertRaises(ModelContractError) as ctx:
            load_model(self._tmp(text))
        self.assertIn("duplicate key", str(ctx.exception))
        with self.assertRaises(ModelContractError):
            load_model(self._tmp(b'{"x": "\xff"}'))

    def test_valid_text_still_accepted(self):
        ex = self._example().replace(
            '"as_of"',
            '"_probe": {"deep": ' + "[" * 50 + "1" + "]" * 50 +
            ', "n": ' + "9" * 30 + '}, "as_of"', 1)
        self.assertEqual(main(["assess", self._tmp(ex), "--json"]), 0)


if __name__ == "__main__":
    unittest.main()
