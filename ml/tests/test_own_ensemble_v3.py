"""Artificial tests only: no checkpoints, real predictions, signals or forwards."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rhythm import own_ensemble_v3 as ensemble


def members():
    return [{"configuration": "C1", "seed": seed, "epoch": epoch, "checkpoint_sha256": digest}
            for seed, epoch, digest in zip(ensemble.SEEDS, ensemble.EPOCHS, ensemble.CHECKPOINT_HASHES)]


def policy(tau=0.5):
    return ensemble.create_policy(tau, members(), {
        "windows": 1154, "N": 1019, "AFIB": 135, "partition": "validation",
        "independent_evaluation": False, "ordered_window_ids_sha256": "a" * 64}, "b" * 64)


def artificial_population(fp=10, fn203=10, fn217=1):
    targets, records, scores = [], [], []
    n_seen = 0
    for record, counts in ensemble.SUPPORTS.items():
        for label, count in enumerate(counts):
            for j in range(count):
                targets.append(label)
                records.append(record)
                if label == 0:
                    scores.append(0.8 if n_seen < fp else 0.2)
                    n_seen += 1
                else:
                    scores.append(0.2 if j < (fn203 if record == "203" else fn217) else 0.8)
    return scores, targets, records


def sealed_fixture():
    """Small metadata for the full support; every score is explicitly artificial."""
    prep = {"fixture": "artificial, no signal or learned parameters"}
    prep_hash = ensemble.content_sha256(prep)
    objects = {"config": {"campaign_id": ensemble.CAMPAIGN_ID, "model_id": ensemble.CAMPAIGN_ID,
                           "service_revision": ensemble.SERVICE_REVISION, "formula": ensemble.FORMULA,
                           "class_order": ["N", "AFIB"], "preparation": {"sha256": prep_hash}, "members": []},
               "v2_audit": {"status": "PASS_EXISTING_V2_ARITHMETIC_AND_IDENTITIES",
                            "new_forwards": 0, "v3_scores_calculated": False},
               "prepared_validation": {"valid": [True] * 1154, "windows": []},
               "v2_sweep": {"selected": {"delta": -2.372333511710167}}}
    v2policy = {"delta": -2.372333511710167, "checkpoint_sha256": ensemble.CHECKPOINT_HASHES[0],
                "service_revision": "own-nafib-service/2.0.0", "preparation_sha256": prep_hash}
    v2policy["sha256"] = ensemble.content_sha256(v2policy)
    objects["v2_policy"] = v2policy
    reference, gpu_rows, logits, scores, predictions = [], [], [], [], []
    for record, counts in ensemble.SUPPORTS.items():
        for label, count in enumerate(counts):
            for j in range(count):
                window = ensemble.content_sha256([record, label, j, "window"])
                tensor = ensemble.content_sha256([record, label, j, "tensor"])
                pair = [-1.0, 1.0] if label else [1.0, -1.0]
                probability = math.exp(pair[1]) / math.fsum(math.exp(x) for x in pair)
                score = [1 - probability, probability]
                row = {"window_id": window, "record_id": record, "group_id": f"mitdb_subject_{record}",
                       "start_tick": j * 3600, "end_tick": (j + 1) * 3600, "target_class": label,
                       "tensor_sha256": tensor, "availability": "available", "scores": score,
                       "logits": pair, "predicted_class": label}
                reference.append(row)
                gpu_rows.append({"window_id": window, "record_id": record, "group_id": row["group_id"],
                                 "target_class": label, "start_sample": row["start_tick"], "end_sample": row["end_tick"],
                                 "split": "validation", "fs_hz": 360, "channel_name": "MLII", "units": "mV",
                                 "complete": True, "eligible": True, "reference_purity": 1.0,
                                 "pure_label": "(N" if label == 0 else "(AFIB", "exclusion_flags": [],
                                 "clock_id": f"mitbih_original/1.0.0/{record}/epoch_0",
                                 "source_ref": {"dataset_id": "mitbih_original", "record_id": record, "version": "1.0.0"}})
                objects["prepared_validation"]["windows"].append({"window_id": window, "tensor_sha256": tensor,
                    "status": "ready", "preparation": {"preparation_sha256": prep_hash, "raw_preserved": True}})
                logits.append(pair)
                scores.append(score)
                predictions.append(label)
    pins = {}
    for seed, epoch, checkpoint_hash in zip(ensemble.SEEDS, ensemble.EPOCHS, ensemble.CHECKPOINT_HASHES):
        for kind in ("cpu", "result", "gpu_metadata"):
            pins[f"{kind}_{seed}"] = {"sha256": ensemble.content_sha256([kind, seed])}
        objects["config"]["members"].append({"configuration": "C1", "seed": seed, "epoch": epoch,
            "checkpoint_sha256": checkpoint_hash, "cpu_predictions_sha256": pins[f"cpu_{seed}"]["sha256"],
            "selection_metadata_sha256": pins[f"result_{seed}"]["sha256"],
            "checkpoint_path": f"ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed{seed}/checkpoint.pt",
            "cpu_predictions": ensemble.input_paths()[f"cpu_{seed}"],
            "selection_metadata": ensemble.input_paths()[f"result_{seed}"]})
        objects[f"result_{seed}"] = {"configuration": "C1", "seed": seed, "checkpoint_epoch": epoch,
            "checkpoint_sha256": checkpoint_hash, "status": "COMPLETED", "test_executed": False,
            "reload_equal": True, "preparation": prep}
        objects[f"gpu_metadata_{seed}"] = {"rows": copy.deepcopy(gpu_rows), "scores": copy.deepcopy(scores),
            "logits": copy.deepcopy(logits), "predictions": predictions[:]}
        objects[f"cpu_{seed}"] = {"seed": seed, "checkpoint_sha256": checkpoint_hash, "device": "cpu",
            "batch": 1, "threads": 4, "precision": "float32", "actual_forwards": 1154,
            "new_fits": 0, "test_executed": False, "all_tensors_equal_training": True,
            "allclose_failures": [], "class_disagreements": [],
            "gpu_predictions_sha256": pins[f"gpu_metadata_{seed}"]["sha256"], "rows": copy.deepcopy(reference)}
    return objects, pins, prep_hash


class CombinationTests(unittest.TestCase):
    def test_exact_fsum_not_naive_rounding(self):
        values = [1.0, 2 ** -53, 2 ** -53]
        self.assertEqual(ensemble.combine_scores(values), math.fsum(values) / 3.0)
        naive_left_to_right = ((values[0] + values[1]) + values[2]) / 3.0
        self.assertNotEqual(ensemble.combine_scores(values), naive_left_to_right)

    def test_missing_member_never_renormalizes(self):
        self.assertIsNone(ensemble.combine_scores([0.1, None, 0.9]))
        result = ensemble.decide([0.1, None, 0.9], policy())
        self.assertEqual(result["availability"], "unavailable")
        self.assertIsNone(result["predicted_class"])
        self.assertIsNone(result["ensemble_score"])

    def test_member_order_and_count(self):
        with self.assertRaises(ValueError):
            ensemble.combine_scores([0.1, 0.2, 0.3], [43, 42, 44])
        with self.assertRaises(ValueError):
            ensemble.combine_scores([0.1, 0.2])

    def test_invalid_available_score_cannot_hide_behind_missing(self):
        for value in [math.nan, math.inf, -math.inf, True, "0.1", -0.1, 1.1]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                ensemble.combine_scores([None, value, 0.1])

    def test_strict_tie_to_n_and_certificate(self):
        result = ensemble.decide([0.5, 0.5, 0.5], policy())
        self.assertEqual(result["predicted_class"], "N")
        self.assertEqual(result["decision_certificate"]["score"], 0.5)
        self.assertEqual(result["decision_certificate"]["member_seeds"], [42, 43, 44])
        self.assertNotIn("logits", result)
        self.assertEqual(ensemble.decide([0.6] * 3, policy())["predicted_class"], "AFIB")

    def test_policy_hash_identity_and_population(self):
        for mutate in [lambda p: p.update(tau=0.4), lambda p: p["members"].reverse(),
                       lambda p: p.update(service_revision="own-nafib-service/2.0.0"),
                       lambda p: p["population"].update(windows=1153)]:
            value = policy()
            mutate(value)
            value["sha256"] = ensemble.content_sha256({k: v for k, v in value.items() if k != "sha256"})
            with self.assertRaises(ValueError):
                ensemble.validate_policy(value)
        value = policy()
        value["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            ensemble.validate_policy(value)


class SelectionTests(unittest.TestCase):
    def test_adjacent_float_and_endpoints_cover_all_partitions(self):
        scores = [0.0, 0.5, math.nextafter(0.5, 1), 1.0, 0.5, None]
        cuts = ensemble.threshold_candidates(scores)
        self.assertEqual(len(cuts), len(set(cuts)))
        self.assertEqual({sum(x is not None and x > cut for x in scores) for cut in cuts}, {0, 1, 2, 4, 5})
        self.assertIn(math.nextafter(0.0, -math.inf), cuts)
        self.assertIn(0.5, cuts)
        self.assertIn(1.0, cuts)

    def test_no_available_scores_preserve_denominator(self):
        self.assertEqual(ensemble.threshold_candidates([None, None]), [0.5])
        result = ensemble.operational_metrics([0, 1], [None, None])
        self.assertEqual(result["matrix"], [[0, 0, 1], [0, 0, 1]])
        self.assertEqual(result["coverage"], 0)
        self.assertEqual(result["macro_f1"], 0)
        self.assertEqual(result["n_total"], 1)
        self.assertEqual(result["afib_total"], 1)

    def test_abstention_counts_as_own_class_miss(self):
        result = ensemble.operational_metrics([0, 0, 1, 1], [0, None, 1, None])
        self.assertEqual(result["exact"]["macro_f1"], [2, 3])
        self.assertEqual(result["exact"]["coverage"], [1, 2])

    def test_success_and_fixed_record_guard(self):
        scores, targets, records = artificial_population()
        result = ensemble.sweep(scores, targets, records)
        self.assertTrue(all(result["selected"]["criteria"].values()))
        self.assertEqual(result["selected"]["metrics"]["fp"], 10)
        scores, targets, records = artificial_population(fn203=1, fn217=2)
        self.assertIsNone(ensemble.sweep(scores, targets, records)["selected"])

    def test_admissible_compromise_is_not_success(self):
        scores, targets, records = artificial_population(fp=25)
        selected = ensemble.sweep(scores, targets, records)["selected"]
        self.assertIsNotNone(selected)
        self.assertFalse(selected["criteria"]["A"])
        self.assertTrue(all(selected["criteria"][k] for k in ["B", "C", "D"]))

    def test_missing_member_blocks_complete_coverage(self):
        scores, targets, records = artificial_population()
        scores[100] = None
        self.assertIsNone(ensemble.sweep(scores, targets, records)["selected"])

    def test_exact_ties_distance_then_higher_cut(self):
        metric = ensemble.operational_metrics([0, 1], [0, 1])
        cuts = [{"tau": cut, "metrics": metric, "criteria": dict.fromkeys("ABCD", True)} for cut in [0.25, 0.75]]
        self.assertEqual(ensemble.select_candidate(cuts)["tau"], 0.75)
        cuts.append({"tau": 0.5, "metrics": metric, "criteria": dict.fromkeys("ABCD", True)})
        self.assertEqual(ensemble.select_candidate(cuts)["tau"], 0.5)

    def test_paired_conservation(self):
        value = ensemble.paired_summary([0, 1, 0, 1], [1, 0, 0, 1], [0, 1, 1, None])
        self.assertEqual(value["corrected"], 2)
        self.assertEqual(value["worsened"], 2)
        self.assertEqual(sum(map(sum, value["transition_matrix"])), 4)


class ProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.objects, cls.pins, cls.prep_hash = sealed_fixture()

    def test_full_artificial_population_valid(self):
        with patch.object(ensemble, "PREPARATION_SHA256", self.prep_hash):
            result = ensemble.validate_population(self.objects, self.pins)
        self.assertEqual(len(result), 1154)

    def test_alignment_target_tensor_clock_and_member_guards(self):
        changes = [
            lambda x: x["cpu_43"]["rows"].reverse(),
            lambda x: x["cpu_44"]["rows"][0].update(target_class=1),
            lambda x: x["cpu_43"]["rows"][0].update(tensor_sha256="f" * 64),
            lambda x: x["gpu_metadata_42"]["rows"][0].update(clock_id="other"),
            lambda x: x["result_43"].update(seed=42),
            lambda x: x["cpu_44"].update(device="cuda"),
            lambda x: x["cpu_44"]["rows"][0].update(scores=[0.5, 0.5]),
            lambda x: x["prepared_validation"]["windows"][0]["preparation"].update(raw_preserved=False),
            lambda x: x["cpu_42"]["rows"][1].update(window_id=x["cpu_42"]["rows"][0]["window_id"]),
            lambda x: x["cpu_42"]["rows"][1].update(start_tick=x["cpu_42"]["rows"][0]["start_tick"],
                                                    end_tick=x["cpu_42"]["rows"][0]["end_tick"]),
            lambda x: x["cpu_43"]["rows"][0].update(availability="unavailable", scores=None, logits=None),
        ]
        for mutate in changes:
            value = copy.deepcopy(self.objects)
            mutate(value)
            with patch.object(ensemble, "PREPARATION_SHA256", self.prep_hash), self.assertRaises(ValueError):
                ensemble.validate_population(value, self.pins)

    def test_missing_member_is_explicit_without_row_deletion(self):
        value = copy.deepcopy(self.objects)
        value["cpu_43"]["rows"][0].update(availability="unavailable", scores=None, logits=None,
                                          predicted_class=None, reason="artificial member failure")
        with patch.object(ensemble, "PREPARATION_SHA256", self.prep_hash):
            summary, _, rows = ensemble.analyze(value, self.pins, "b" * 64)
        self.assertFalse(summary["goals_met"])
        self.assertIsNone(summary["selected_policy"])
        self.assertEqual(len(rows), 1154)
        self.assertIsNone(rows[0]["ensemble_score"])
        self.assertEqual(summary["comparison"]["candidate"]["global"]["unavailable_n"], 1)


class PreregistrationTests(unittest.TestCase):
    def fixture_root(self, root):
        paths = ensemble.input_paths()
        for relative in paths.values():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}", encoding="utf-8")
        implementation = {}
        for relative in ["ml/src/rhythm/own_ensemble_v3.py", "ml/tests/test_own_ensemble_v3.py"]:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# artificial fixture\n", encoding="utf-8")
            implementation[relative] = ensemble.file_sha256(path)
        prereg = {"schema": "own_nafib_mean3_preregistration/3.0.0", "campaign_id": ensemble.CAMPAIGN_ID,
                  "base_commit": ensemble.BASE_COMMIT, "procedure": ensemble.preregistration_spec(),
                  "scores_combined_before_registration": False, "implementation": implementation,
                  "inputs": {alias: {"path": relative, "sha256": ensemble.file_sha256(root / relative)}
                             for alias, relative in paths.items()}}
        path = root / "prereg.json"
        path.write_bytes(ensemble.canonical_bytes(prereg))
        return prereg, path

    def test_seal_validates_then_input_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            _, path = self.fixture_root(root)
            with patch.object(ensemble, "__file__", str(root / "ml/src/rhythm/own_ensemble_v3.py")):
                ensemble.verified_inputs(root, "prereg.json")
                (root / ensemble.input_paths()["cpu_43"]).write_text('{"changed":true}')
                with self.assertRaisesRegex(ValueError, "input hash mismatch"):
                    ensemble.verified_inputs(root, "prereg.json")

    def test_procedure_implementation_and_preregistration_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            prereg, path = self.fixture_root(root)
            with self.assertRaises(FileNotFoundError):
                ensemble.verified_inputs(root, "missing.json")
            prereg["procedure"]["comparison"] = ">="
            path.write_bytes(ensemble.canonical_bytes(prereg))
            with self.assertRaisesRegex(ValueError, "procedure mismatch"):
                ensemble.verified_inputs(root, "prereg.json")
            prereg["procedure"] = ensemble.preregistration_spec()
            path.write_bytes(ensemble.canonical_bytes(prereg))
            implementation = root / "ml/src/rhythm/own_ensemble_v3.py"
            implementation.write_text("# changed after seal")
            with patch.object(ensemble, "__file__", str(implementation)), self.assertRaisesRegex(ValueError, "implementation hash mismatch"):
                ensemble.verified_inputs(root, "prereg.json")

    def test_duplicate_json_keys_and_nonfinite_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.json"
            for text in ['{"x":1,"x":2}', '{"x":NaN}']:
                path.write_text(text)
                with self.assertRaises(ValueError):
                    ensemble._json(path)

    def test_exclusive_output_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            destination = root / "private/modelo-propio-fp-v3-20261030/ensemble-analysis"
            destination.mkdir(parents=True)
            marker = destination / "existing"
            marker.write_text("preserve")
            with patch.object(ensemble, "verified_inputs", return_value=({}, {}, "a" * 64)), self.assertRaisesRegex(ValueError, "already exists"):
                ensemble.run(root, "prereg.json", str(destination.relative_to(root)))
            self.assertEqual(marker.read_text(), "preserve")

    def test_started_persisted_before_analysis_and_failure_never_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            relative = "private/modelo-propio-fp-v3-20261030/ensemble-analysis"
            destination = root / relative
            def fail(*args):
                self.assertTrue((destination / "STARTED.json").is_file())
                raise ValueError("artificial failure")
            with patch.object(ensemble, "verified_inputs", return_value=({"inputs": {}}, {}, "a" * 64)), \
                    patch.object(ensemble, "analyze", side_effect=fail) as analyze:
                with self.assertRaisesRegex(ValueError, "artificial failure"):
                    ensemble.run(root, "prereg.json", relative)
                with self.assertRaisesRegex(ValueError, "already exists"):
                    ensemble.run(root, "prereg.json", relative)
                self.assertEqual(analyze.call_count, 1)
            self.assertTrue((destination / "FAILED.json").is_file())
            self.assertFalse((destination / "COMPLETED.json").exists())


if __name__ == "__main__":
    unittest.main()
