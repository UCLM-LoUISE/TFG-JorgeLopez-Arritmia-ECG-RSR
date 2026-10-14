"""Integración de la corrección compacta con historia totalmente inventada."""
from collections import Counter
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch

from evaluation_guards import digest_json
from qrs_rr import history, references, reporting, workflow
from qrs_rr.evaluation import evaluate_qrs, evaluate_rr
from fixtures import (
    ORIGINAL_DIRECTORY, annotation_bytes, in_memory_fixture, make_fixture,
    reference_loader, automatic, PEAKS, PLAN_HASH,
)


IMPLEMENTATION = "c" * 64
ROOT = Path(__file__).resolve().parents[3]
CLI = ROOT / "ml/src/rhythm/qrs_rr_cli.py"


def fingerprints(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(root).rglob("*")) if path.is_file()}


def run_pure(args, loader=reference_loader, affected=None):
    proposal, populations, outputs, entries = args
    ids = [identifier for identifier, entry in entries.items()
           if entry["evaluation"]["qrs"] is None] if affected is None else affected
    return workflow.run_reference_reevaluation(
        proposal, populations, outputs, entries, affected_ids=ids,
        reference_loader=loader)


class PureCorrectionTests(unittest.TestCase):
    def test_only_three_historical_na_are_read_and_two_evaluations_reused_verbatim(self):
        args = in_memory_fixture()
        before = deepcopy(args)
        loaded = []
        def loader(row):
            loaded.append(row["record_id"])
            return reference_loader(row)
        with patch("qrs_rr.detector.detect_window", side_effect=AssertionError("No detector")), \
                patch("attempt_ledger.AttemptLedger.reserve", side_effect=AssertionError("No reserve")):
            result = run_pure(args, loader)
        self.assertEqual(loaded, ["208", "210", "203"])
        self.assertEqual(result["counts"], {"population": 5, "reused": 2,
            "reevaluated": 3, "reference_evaluated": 5, "reference_not_evaluable": 0})
        self.assertEqual(args, before)
        for identifier, entry in args[3].items():
            if entry["evaluation"]["qrs"] is not None:
                self.assertEqual(result["evaluations_by_id"][identifier], entry)
        self.assertFalse(result["g1_enabled"])
        # El fixture carece deliberadamente del soporte AFIB real requerido.
        self.assertEqual(result["report"]["gate"]["support_state"], "NOT_EVALUABLE")
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")

    def test_partition_changes_are_rejected_before_any_reference_read(self):
        args = in_memory_fixture()
        affected = [k for k, entry in args[3].items() if entry["evaluation"]["qrs"] is None]
        for changed in (affected[:-1], list(reversed(affected)), affected + affected[:1]):
            with self.subTest(changed=changed), \
                    patch("fixtures.reference_loader", side_effect=AssertionError("Forbidden read")):
                with self.assertRaises(ValueError):
                    run_pure(args, lambda row: self.fail("read before validation"), changed)

    def test_typed_difficult_reference_stays_na_without_mask_or_cost_selection(self):
        args = in_memory_fixture()
        original = reporting.build_campaign_report(args[0], args[1], args[2],
            {k: entry["evaluation"] for k, entry in args[3].items()})
        def loader(row):
            if row["record_id"] == "210":
                raise references.ReferenceNotEvaluable("unknown_reference_symbol", detail="fixture")
            return reference_loader(row)
        result = run_pure(args, loader)
        self.assertEqual(result["counts"]["reference_not_evaluable"], 1)
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")
        self.assertEqual(result["report"]["masks"], original["masks"])
        self.assertEqual(result["report"]["automatic_outputs_sha256"], original["automatic_outputs_sha256"])

    def test_io_identity_and_evaluation_errors_are_technical_not_na(self):
        for error in (OSError("fixture I/O"), PermissionError("fixture authorization"),
                      ValueError("fixture clock"), RuntimeError("fixture evaluation")):
            def loader(row, error=error):
                raise error
            with self.subTest(error=type(error).__name__), self.assertRaises(type(error)):
                run_pure(in_memory_fixture(), loader)

    def test_interruption_propagates_and_does_not_mutate_original_inputs(self):
        args = in_memory_fixture()
        before = deepcopy(args)
        def interrupted(row):
            raise KeyboardInterrupt("fixture interruption")
        with self.assertRaises(KeyboardInterrupt):
            run_pure(args, interrupted)
        self.assertEqual(args, before)

    def test_mutated_inputs_are_rejected_even_when_loader_returns_valid_reference(self):
        args = in_memory_fixture()
        def loader(row):
            args[0]["unexpected_mutation"] = True
            return reference_loader(row)
        with self.assertRaises(ValueError):
            run_pure(args, loader)

    def test_corrupt_reused_evaluation_fails_before_reference_or_new_detector(self):
        args = in_memory_fixture()
        args[3][next(iter(args[3]))]["evaluation"]["qrs"]["TP"] += 1
        with self.assertRaises(ValueError):
            run_pure(args, lambda row: self.fail("reference on corrupt history"))

    def test_num_sub_candidate_and_cropped_reference_are_integrated(self):
        decoded = references.decode_reference_bytes(annotation_bytes(), "208")
        self.assertEqual(decoded["samples"], [0, 360, 720, 1080, 1440])
        args = in_memory_fixture()
        def loader(row):
            return dict(decoded, record_id=row["record_id"])
        self.assertEqual(run_pure(args, loader)["counts"]["reference_evaluated"], 5)


class PersistedHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="issue121_compact_fixture_")
        self.root = Path(self.temporary.name)
        self.config, self.proposal, self.populations, self.inventory = make_fixture(self.root)

    def tearDown(self):
        self.temporary.cleanup()

    def test_historical_qrs_cost_schema_is_preserved_without_generic_conversion_or_measurement(self):
        policy = {"policy_sha256": "e" * 64,
                  "selected_window_ids": ["invented-cost-1", "invented-cost-2"]}
        proposal = {"environment": {"python_version": "invented"},
                    "resources": {"compute_backend": "cpu", "cpu_threads": 1}}
        record = {"schema_version": "rhythm_qrs_rr_cost/1.0.0",
            "policy_ref": policy["policy_sha256"],
            "window_ids": policy["selected_window_ids"][:],
            "status": "MEASURED", "session_status": "FINISHED", "batch_size": 1,
            "warmups_completed": 10,
            "warmup_observations": [{"fixture_warmup": i} for i in range(10)],
            "observations": [{"window_id": value} for value in policy["selected_window_ids"]],
            "environment": deepcopy(proposal["environment"]),
            "resources_limits": deepcopy(proposal["resources"]),
            "median_seconds": 123.456, "p95_seconds": 234.567}
        before = deepcopy(record)
        with patch("cost_protocol.elapsed_seconds", side_effect=AssertionError("No new timings")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("No real cost data")):
            self.assertIs(history.validate_historical_cost_record(record, policy, proposal), record)
            self.assertEqual(record, before)
            for changed in (
                    {"schema_version": "rhythm_cost_record/1.1.0"},
                    {"policy_ref": "f" * 64}, {"window_ids": list(reversed(record["window_ids"]))},
                    {"warmups_completed": 9}, {"warmup_observations": []},
                    {"status": "NOT_MEASURED"}, {"session_status": "ACTIVE"},
                    {"observations": list(reversed(record["observations"]))}):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    history.validate_historical_cost_record(dict(record, **changed), policy, proposal)
        self.assertEqual(record, before)

    def test_read_only_loading_opens_no_annotations_or_gate_and_preserves_bytes(self):
        before = fingerprints(self.root)
        original_open = Path.open
        def guarded(path, *args, **kwargs):
            if path.suffix in (".atr", ".dat", ".npy"):
                self.fail("Annotation/signal opened during read-only history validation")
            return original_open(path, *args, **kwargs)
        with patch.object(Path, "open", guarded), \
                patch.object(reporting, "build_campaign_report", side_effect=AssertionError("No new gate")):
            bundle = history.load_history(self.root, self.config)
        self.assertEqual(fingerprints(self.root), before)
        self.assertEqual(len(bundle["affected_ids"]), 3)
        self.assertEqual(sum(map(len, bundle["automatic_outputs_by_split"].values())), 5)
        self.assertEqual(bundle["original_report"]["gate"]["state"], "NOT_EVALUABLE")

    def test_tampered_automatic_bytes_are_rejected(self):
        identifier = self.populations["train"][0]["window_id"]
        path = self.root / ORIGINAL_DIRECTORY / "automatic" / (digest_json(identifier) + ".json")
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises((ValueError, PermissionError)):
            history.load_history(self.root, self.config)

    def test_authority_path_outside_package_is_rejected_before_open(self):
        self.config["approved_design_ref"]["path"] = "../outside_design.json"
        with self.assertRaises((ValueError, PermissionError)):
            history.load_history(self.root, self.config)

    def test_reference_allowlist_rejects_test_signals_traversal_and_symlinks(self):
        reader = history.QRSDevelopmentReader(self.root, self.config["allowed_annotations"])
        for relative, split, kind in (
                ("ml/data/raw/mitbih_original/1.0.0/101.atr", "test", "beat_reference"),
                ("ml/data/raw/mitbih_original/1.0.0/208.dat", "train", "signal"),
                ("../outside.atr", "train", "beat_reference"),
                ("ml/data/raw/mitbih_original/1.0.0/208.atr", "validation", "beat_reference")):
            with self.subTest(relative=relative, split=split), \
                    patch.object(Path, "read_bytes", side_effect=AssertionError("Rejected before read")):
                with self.assertRaises((PermissionError, ValueError)):
                    reader.read_bytes(relative, split=split, kind=kind)
        relative = "ml/data/raw/mitbih_original/1.0.0/208.atr"
        path = self.root / relative
        payload = path.read_bytes()
        target = self.root / "invented_annotation_target"
        target.write_bytes(payload)
        path.unlink()
        path.symlink_to(target)
        with self.assertRaises((PermissionError, ValueError)):
            reader.read_bytes(relative, split="train", kind="beat_reference")

    def test_persistence_is_separate_authorized_once_and_preserves_historical_costs(self):
        bundle = history.load_history(self.root, self.config)
        before = fingerprints(self.root)
        destination = self.root / self.config["destination"]
        loader = references.CandidateDevelopmentReferenceLoader(
            history.QRSDevelopmentReader(self.root, self.config["allowed_annotations"]))
        with patch("qrs_rr.detector.detect_window", side_effect=AssertionError("No detector")), \
                patch("attempt_ledger.AttemptLedger.reserve", side_effect=AssertionError("No reserve")), \
                patch("cost_protocol.elapsed_seconds", side_effect=AssertionError("No new cost")):
            result = workflow.persist_correction(bundle, self.config, destination,
                loader, IMPLEMENTATION, IMPLEMENTATION)
        self.assertTrue(destination.is_dir())
        self.assertFalse(result["g1_enabled"])
        after = fingerprints(self.root)
        for path, sha in before.items():
            self.assertEqual(after[path], sha, path)
        self.assertTrue(any(path.startswith(self.config["destination"] + "/") for path in after))
        with self.assertRaises((FileExistsError, ValueError, PermissionError)):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("Repeated operation"), IMPLEMENTATION, IMPLEMENTATION)
        self.assertEqual(fingerprints(self.root), after)

    def test_wrong_authorization_is_rejected_before_destination_or_annotation(self):
        bundle = history.load_history(self.root, self.config)
        destination = self.root / self.config["destination"]
        before = fingerprints(self.root)
        with self.assertRaises((ValueError, PermissionError)):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("Unauthorized reference"), IMPLEMENTATION, "d" * 64)
        self.assertFalse(destination.exists())
        self.assertEqual(fingerprints(self.root), before)

    def test_failure_before_completed_publication_keeps_result_and_failure_evidence(self):
        bundle = history.load_history(self.root, self.config)
        before = fingerprints(self.root)
        destination = self.root / self.config["destination"]
        original_link = os.link
        def fail_closure(source, target, *args, **kwargs):
            if Path(target).name == "COMPLETED.json":
                raise OSError("fixture before completion publication")
            return original_link(source, target, *args, **kwargs)
        with patch.object(workflow.os, "link", side_effect=fail_closure):
            with self.assertRaisesRegex(OSError, "before completion publication"):
                workflow.persist_correction(bundle, self.config, destination,
                    reference_loader, IMPLEMENTATION, IMPLEMENTATION)
        self.assertTrue((destination / "result.json").is_file())
        self.assertFalse((destination / "COMPLETED.json").exists())
        self.assertFalse((destination / "INTERRUPTED.json").exists())
        failure = json.loads((destination / "FAILED.json").read_text(encoding="utf-8"))
        self.assertEqual(failure["state"], "FAILED")
        self.assertEqual(failure["error_type"], "OSError")
        self.assertFalse(failure["automatic_retry"])
        after = fingerprints(self.root)
        for path, sha in before.items():
            self.assertEqual(after[path], sha, path)
        with self.assertRaises(FileExistsError):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("No retry after failed publication"),
                IMPLEMENTATION, IMPLEMENTATION)
        self.assertEqual(fingerprints(self.root), after)

    def test_interruption_after_completed_publication_does_not_create_conflicting_terminal_state(self):
        bundle = history.load_history(self.root, self.config)
        before = fingerprints(self.root)
        destination = self.root / self.config["destination"]
        write_original = workflow._write_new_json
        def interrupted_after_publication(path, value):
            write_original(path, value)
            if path.name == "COMPLETED.json":
                raise KeyboardInterrupt("fixture after completion publication")
        with patch.object(workflow, "_write_new_json", side_effect=interrupted_after_publication):
            with self.assertRaises(KeyboardInterrupt):
                workflow.persist_correction(bundle, self.config, destination,
                    reference_loader, IMPLEMENTATION, IMPLEMENTATION)
        completed = json.loads((destination / "COMPLETED.json").read_text(encoding="utf-8"))
        result_path = destination / "result.json"
        result = history.unseal(json.loads(result_path.read_text(encoding="utf-8")))
        self.assertEqual(completed["state"], "COMPLETED")
        self.assertEqual(completed["result_sha256"], result["sha256"])
        self.assertEqual(completed["result_file_sha256"], hashlib.sha256(result_path.read_bytes()).hexdigest())
        self.assertFalse((destination / "FAILED.json").exists())
        self.assertFalse((destination / "INTERRUPTED.json").exists())
        after = fingerprints(self.root)
        for path, sha in before.items():
            self.assertEqual(after[path], sha, path)
        with self.assertRaises(FileExistsError):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("No retry after published completion"),
                IMPLEMENTATION, IMPLEMENTATION)
        self.assertEqual(fingerprints(self.root), after)

    def test_exclusive_json_publication_never_overwrites_existing_target_bytes(self):
        path = self.root / "existing_fixture.json"
        original = b'{"historical_fixture": true}\n'
        path.write_bytes(original)
        with self.assertRaises(FileExistsError):
            workflow._write_new_json(path, {"replacement": "forbidden"})
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(path.stat().st_nlink, 1)

    def test_failure_and_interruption_leave_evidence_without_automatic_retry(self):
        bundle = history.load_history(self.root, self.config)
        for index, error in enumerate((OSError("fixture failure"), KeyboardInterrupt("fixture stop"))):
            destination = self.root / f"derived_failure_{index}"
            calls = []
            def loader(row):
                calls.append(row["window_id"])
                raise error
            with self.subTest(error=type(error).__name__), self.assertRaises(type(error)):
                workflow.persist_correction(bundle, self.config, destination,
                    loader, IMPLEMENTATION, IMPLEMENTATION)
            self.assertEqual(len(calls), 1)
            self.assertTrue(destination.is_dir())
            evidence = list(destination.rglob("*.json"))
            self.assertTrue(evidence)
            combined = "\n".join(path.read_text(encoding="utf-8") for path in evidence)
            self.assertIn(type(error).__name__, combined)
            self.assertNotIn('"state": "COMPLETED"', combined)
            before = fingerprints(self.root)
            with self.assertRaises((FileExistsError, ValueError, PermissionError)):
                workflow.persist_correction(bundle, self.config, destination,
                    lambda row: self.fail("No automatic retry"), IMPLEMENTATION, IMPLEMENTATION)
            self.assertEqual(fingerprints(self.root), before)


class CleanProcessTests(unittest.TestCase):
    def run_python(self, arguments):
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        environment["PYTHONPATH"] = os.pathsep.join((str(ROOT / "ml/src/rhythm"), str(Path(__file__).parent)))
        return subprocess.run([sys.executable, "-B", *arguments], cwd=ROOT,
            env=environment, text=True, capture_output=True, check=False, timeout=90)

    def test_real_entry_help_and_identity_import_from_clean_process(self):
        for arguments in ((str(CLI), "--help"), (str(CLI), "--identity")):
            with self.subTest(arguments=arguments):
                process = self.run_python(arguments)
                self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
                self.assertNotIn("ForbiddenScientificOperation", process.stderr)

    def test_complete_fixture_pipeline_in_clean_process_without_global_profiler(self):
        code = """
from pathlib import Path
import tempfile
from fixtures import make_fixture, reference_loader
from qrs_rr.history import load_history, QRSDevelopmentReader
from qrs_rr.references import CandidateDevelopmentReferenceLoader
from qrs_rr.workflow import persist_correction
with tempfile.TemporaryDirectory(prefix='issue121_clean_process_') as directory:
 root = Path(directory)
 config, _, _, _ = make_fixture(root)
 bundle = load_history(root, config)
 loader = CandidateDevelopmentReferenceLoader(QRSDevelopmentReader(root, config['allowed_annotations']))
 result = persist_correction(bundle, config, root/config['destination'], loader, 'c'*64, 'c'*64)
 assert result['g1_enabled'] is False
 print('FIXTURE_END_TO_END_PASS')
"""
        process = self.run_python(("-c", code))
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("FIXTURE_END_TO_END_PASS", process.stdout)

    def test_real_cli_validation_and_correction_with_only_fixture_configuration_injected(self):
        code = """
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json, runpy, sys, tempfile
from unittest.mock import patch
from fixtures import make_fixture
from qrs_rr import history, workflow
action, entry = sys.argv[1:]
with tempfile.TemporaryDirectory(prefix='issue121_real_cli_fixture_') as directory:
 root = Path(directory)
 config, _, _, _ = make_fixture(root)
 code_policy = history.active_config()
 config['implementation_files'] = code_policy['implementation_files']
 config['infrastructure120_refs'] = code_policy['infrastructure120_refs']
 identity = history.implementation_identity(config=config)['implementation_sha256']
 sys.argv = [entry, action, '--historical-root', str(root), '--expected-implementation', identity]
 if action == '--correct-references':
  sys.argv += ['--references-root', str(root), '--destination', str(root/config['destination']), '--authorize-reference-correction', identity]
 output = StringIO()
 with patch.object(workflow, 'active_config', return_value=config), redirect_stdout(output):
  try:
   runpy.run_path(entry, run_name='__main__')
  except SystemExit as stopped:
   assert stopped.code == 0, stopped.code
 result = json.loads(output.getvalue())
 assert result['g1_enabled'] is False
 if action == '--validate-history':
  assert result['validation'] == 'PASS' and result['new_gate_calculated'] is False
  assert not (root/config['destination']).exists()
 else:
  assert result['state'] == 'COMPLETED'
  assert result['counts']['reused'] == 2 and result['counts']['reevaluated'] == 3
 print('REAL_CLI_FIXTURE_PASS')
"""
        for action in ("--validate-history", "--correct-references"):
            with self.subTest(action=action):
                process = self.run_python(("-c", code, action, str(CLI)))
                self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
                self.assertIn("REAL_CLI_FIXTURE_PASS", process.stdout)


# Regresiones del motor histórico: mismas conductas, imports compactos.
def window_evaluation(row):
    identity = {key: row[key] for key in (
        "window_id", "record_id", "start_sample", "end_sample")}
    identity["configuration_sha256"] = PLAN_HASH
    qrs = evaluate_qrs(PEAKS, PEAKS, window_identity=identity)
    rr = evaluate_rr(PEAKS, PEAKS, qrs["matches"], window_identity=identity)
    return {"evaluation": {"qrs": qrs, "rr": rr, "reason": None}, "reference_issue": None,
            "window_id": row["window_id"], "identity_sha256": "f" * 64}


def seal_full_population(proposal, populations):
    proposal["population"], proposal["original_support_by_group_class"] = {}, {}
    for split, rows in populations.items():
        proposal["population"][split] = {
            "windows": len(rows), "window_ids_sha256": digest_json([r["window_id"] for r in rows]),
            "by_class": dict(Counter(str(r["target_class"]) for r in rows)),
            "groups": len({r["group_id"] for r in rows})}
        counts = Counter((r["group_id"], r["target_class"]) for r in rows)
        proposal["original_support_by_group_class"][split] = [
            {"group_id": group, "class": label, "windows": count}
            for (group, label), count in sorted(counts.items())]


def full_support_fixture():
    proposal = {"config_hash": "b" * 64, "scientific_plan_sha256": PLAN_HASH,
                "gate": {"quality_strata": reporting.gate_implementation_contract()["quality_strata"]}}
    populations, outputs, originals, affected = {}, {}, {}, []
    for split, pairs in (("train", (("208", 0), ("201", 1), ("210", 1), ("222", 1))),
                         ("validation", (("108", 0), ("203", 1), ("217", 1)))):
        populations[split], outputs[split] = [], []
        for record, label in pairs:
            for index in range(2):
                identifier = f"invented_{split}_{record}_{index}"
                group = "201_202" if record == "201" else record
                row = {"window_id": identifier, "record_id": record, "split": split,
                       "group_id": "mitdb_subject_" + group, "target_class": label,
                       "start_sample": index * 3600, "end_sample": (index + 1) * 3600,
                       "fs_hz": 360, "clock_id": f"mitbih_original/1.0.0/{record}/epoch_0"}
                populations[split].append(row)
                outputs[split].append(automatic(identifier))
                if record in ("208", "210", "203"):
                    affected.append(identifier)
                    originals[identifier] = {
                        "evaluation": {"qrs": None, "rr": None, "reason": "decoder_reference_format"},
                        "reference_issue": {"reason": "decoder_reference_format", "detail": "invented historical",
                                            "unknown_annotations": []},
                        "window_id": identifier, "identity_sha256": "f" * 64}
                else:
                    originals[identifier] = window_evaluation(row)
    seal_full_population(proposal, populations)
    return proposal, populations, outputs, originals, affected


def full_reference(row):
    return {"samples": [row["start_sample"] + p for p in PEAKS],
            "symbols": ["N"] * len(PEAKS), "record_id": row["record_id"], "sample_origin": 0}



class PreservedEngineRegressions(unittest.TestCase):
    def setUp(self):
        guard = ExitStack()
        self.addCleanup(guard.close)
        for name in ("builtins.open", "io.open", "os.open", "numpy.load", "wfdb.rdann",
                     "wfdb.rdrecord", "wfdb.rdsamp", "wfdb.rdheader", "qrs_rr.detector.detect_window",
                     "attempt_ledger.AttemptLedger.reserve"):
            guard.enter_context(patch(name, side_effect=AssertionError("Solo memoria inventada")))
        self.args = full_support_fixture()
        self.before = deepcopy(self.args)
        self.loader = Mock(side_effect=full_reference)

    def run_core(self, **kwargs):
        proposal, populations, outputs, originals, affected = self.args
        return workflow.run_reference_reevaluation(
            proposal, populations, outputs, originals, affected_ids=affected,
            reference_loader=self.loader, **kwargs)

    def assert_no_input_change(self):
        self.assertEqual(self.args, self.before)

    def test_only_exact_affected_subset_is_loaded_and_all_denominators_survive(self):
        result = self.run_core()
        self.assertEqual([call.args[0]["window_id"] for call in self.loader.call_args_list], self.args[4])
        self.assertEqual(result["counts"], {"population": 14, "reused": 8, "reevaluated": 6,
                         "reference_evaluated": 14, "reference_not_evaluable": 0})
        self.assertEqual([row["window_id"] for row in result["provenance"]], list(self.args[3]))
        self.assertEqual(len(result["report"]["windows"]), 14)
        self.assertEqual(result["report"]["gate"]["state"], "PASS")
        self.assertFalse(result["report"]["gate"]["g1_global_enabled"])
        self.assertFalse(result["g1_enabled"])
        self.assert_no_input_change()

    def test_reused_entries_are_deep_copies_including_their_original_identity(self):
        result = self.run_core()
        for identifier, entry in self.args[3].items():
            if identifier not in self.args[4]:
                self.assertEqual(result["evaluations_by_id"][identifier], entry)
                self.assertIsNot(result["evaluations_by_id"][identifier], entry)
                self.assertIsNot(result["evaluations_by_id"][identifier]["evaluation"], entry["evaluation"])
        for identifier in self.args[4]:
            self.assertNotIn("identity_sha256", result["evaluations_by_id"][identifier])
        self.assert_no_input_change()

    def test_evaluated_reference_never_calls_loader_or_evaluators_again(self):
        for rows in self.args[1].values():
            for row in rows:
                self.args[3][row["window_id"]] = window_evaluation(row)
        self.args[4].clear()
        with patch.object(workflow, "evaluate_qrs", side_effect=AssertionError("No replacement")), \
                patch.object(workflow, "evaluate_rr", side_effect=AssertionError("No replacement")):
            result = self.run_core()
        self.loader.assert_not_called()
        self.assertEqual(result["counts"]["reused"], 14)

    def test_reused_evaluation_is_validated_against_frozen_detected_peaks(self):
        identifier = next(k for k in self.args[3] if k not in self.args[4])
        self.args[3][identifier]["evaluation"]["qrs"]["TP"] = 0
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_affected_order_duplicates_extra_or_omitted_are_rejected_before_loader(self):
        original = self.args[4][:]
        for changed in (list(reversed(original)), original + original[:1], original[:-1],
                        original + ["invented_extra"]):
            with self.subTest(changed=changed):
                self.args[4][:] = changed
                with self.assertRaises(ValueError):
                    self.run_core()
                self.loader.assert_not_called()
        self.args[4][:] = original

    def test_affected_selection_cannot_include_a_previously_evaluated_window(self):
        self.args[4].append(next(k for k in self.args[3] if k not in self.args[4]))
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_other_historical_na_reason_cannot_be_selected(self):
        entry = self.args[3][self.args[4][0]]
        entry["evaluation"]["reason"] = "unknown_reference_symbol"
        entry["reference_issue"]["reason"] = "unknown_reference_symbol"
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_legitimate_new_na_keeps_full_population_original_masks_and_fallback(self):
        self.loader.side_effect = references.ReferenceNotEvaluable("duplicate_reference_beats", detail="invented")
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_not_evaluable"], 6)
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")
        for row in result["report"]["windows"]:
            self.assertTrue(row["available"])
            self.assertTrue(row["fallback_used"])
            if row["window_id"] in self.args[4]:
                self.assertIsNone(row["qrs"])
                self.assertEqual(row["reference_reason"], "duplicate_reference_beats")
        self.assert_no_input_change()

    def test_unknown_reference_symbols_are_typed_na_without_turning_into_zeros(self):
        def unknown(row):
            value = full_reference(row)
            value["symbols"][1] = "invented_unknown"
            return value
        self.loader.side_effect = unknown
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_not_evaluable"], 6)
        entry = result["evaluations_by_id"][self.args[4][0]]
        self.assertEqual(entry["evaluation"], {"qrs": None, "rr": None, "reason": "unknown_reference_symbol"})
        self.assertEqual(len(entry["reference_issue"]["unknown_annotations"]), 1)

    def test_loader_io_permission_integrity_and_unexpected_errors_propagate(self):
        for error in (PermissionError("denied"), OSError("broken"), ValueError("sha mismatch"),
                      RuntimeError("decoder defect")):
            with self.subTest(error=error):
                self.loader.reset_mock(side_effect=True)
                self.loader.side_effect = error
                with self.assertRaises(type(error)) as raised:
                    self.run_core()
                self.assertIs(raised.exception, error)
                self.loader.assert_called_once()
        self.assert_no_input_change()

    def test_matcher_and_evaluators_defects_are_technical_not_reference_na(self):
        for module, name in ((workflow, "evaluate_qrs"), (workflow, "evaluate_rr")):
            error = ValueError("fixture evaluator defect")
            with self.subTest(name=name), patch.object(module, name, side_effect=error):
                with self.assertRaises(ValueError) as raised:
                    self.run_core()
                self.assertIs(raised.exception, error)
        error = RuntimeError("fixture matcher defect")
        with patch("qrs_rr.evaluation.match_events", side_effect=error):
            with self.assertRaises(RuntimeError) as raised:
                self.run_core()
            self.assertIs(raised.exception, error)
        self.assert_no_input_change()

    def test_unexpected_typed_na_reason_is_technical(self):
        self.loader.side_effect = references.ReferenceNotEvaluable("sha_mismatch")
        with self.assertRaisesRegex(ValueError, "fuera de los casos previstos") as raised:
            self.run_core()
        self.assertNotIsInstance(raised.exception, references.ReferenceNotEvaluable)
        self.assert_no_input_change()

    def test_interrupt_is_not_swallowed_or_returned_as_completed(self):
        self.loader.side_effect = KeyboardInterrupt("invented interruption")
        with self.assertRaises(KeyboardInterrupt):
            self.run_core()
        self.assert_no_input_change()

    def test_semiclosed_reference_boundaries_do_not_mix_windows(self):
        def boundaries(row):
            value = full_reference(row)
            value["samples"] += [row["end_sample"]]
            value["symbols"] += ["N"]
            return value
        self.loader.side_effect = boundaries
        result = self.run_core()
        first = result["evaluations_by_id"][self.args[4][0]]["evaluation"]["qrs"]
        self.assertEqual(first["reference_peaks"], PEAKS)
        self.assertEqual(first["TP"], 5)
        second = result["evaluations_by_id"][self.args[4][1]]["evaluation"]["qrs"]
        self.assertEqual(second["reference_peaks"], PEAKS)

    def test_foreign_record_clock_or_sampling_rate_is_technical(self):
        for change in ({"record_id": "210"}, {"clock_id": "foreign"}, {"fs_hz": 250}):
            self.loader.side_effect = lambda row, change=change: dict(full_reference(row), **change)
            with self.subTest(change=change), self.assertRaises(ValueError) as raised:
                self.run_core()
            self.assertNotIsInstance(raised.exception, references.ReferenceNotEvaluable)

    def test_wrong_population_or_original_entry_order_fails_before_load(self):
        proposal, populations, outputs, originals, affected = self.args
        with self.subTest(source="originals"):
            with self.assertRaises(ValueError):
                workflow.run_reference_reevaluation(proposal, populations, outputs,
                    dict(reversed(list(originals.items()))), affected_ids=affected,
                    reference_loader=self.loader)
            self.loader.assert_not_called()
        populations["train"].reverse()
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_changed_or_reordered_automatic_outputs_are_rejected_before_load(self):
        self.args[2]["train"].reverse()
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()
        self.args[2]["train"].reverse()
        self.args[2]["train"][0]["features"][0] = 12345
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_mismatched_original_window_identity_is_rejected(self):
        self.args[3][self.args[4][0]]["window_id"] = "invented_other"
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_test_partition_and_foreign_metadata_are_denied_before_loader(self):
        self.args[1]["train"][0]["record_id"] = "102"
        self.args[1]["train"][0]["clock_id"] = "mitbih_original/1.0.0/102/epoch_0"
        with self.assertRaises(PermissionError):
            self.run_core()
        self.loader.assert_not_called()

    def test_invalid_mode_or_loader_rejected_without_any_reference_access(self):
        with self.assertRaises(ValueError):
            self.run_core(mode="free_test")
        with self.assertRaises(TypeError):
            workflow.run_reference_reevaluation(*self.args[:4], affected_ids=self.args[4], reference_loader=None)
        self.loader.assert_not_called()

    def test_result_hash_and_provenance_are_deterministic_and_binding(self):
        result = self.run_core()
        self.assertEqual(result, self.run_core())
        self.assertEqual(result["reevaluation_sha256"],
                         digest_json({k: v for k, v in result.items() if k != "reevaluation_sha256"}))
        for row in result["provenance"]:
            self.assertEqual(row["original_entry_sha256"], digest_json(self.args[3][row["window_id"]]))
            self.assertEqual(row["derived_entry_sha256"],
                             digest_json(result["evaluations_by_id"][row["window_id"]]))
        self.assertEqual(result["automatic_outputs_sha256"], digest_json(self.args[2]))

    def test_negative_num_sub_artificial_bytes_reach_new_reference_evaluation(self):
        def signed_payload(row):
            word = lambda code, data=0: struct.pack("<H", (code << 10) | data)
            payload = word(1) + word(60, 1023) + word(61, 1022)
            payload += b"".join(word(1, 360) for _ in range(4)) + b"\0\0"
            value = references.decode_reference_bytes(payload, row["record_id"])
            value["sample_origin"] = row["start_sample"]
            return value
        self.loader.side_effect = signed_payload
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_evaluated"], 14)
        self.assertEqual(result["report"]["gate"]["quality_state"], "PASS")

    def test_invalid_artificial_framing_remains_typed_na(self):
        def malformed(row):
            try:
                return references.decode_reference_bytes(b"\x00", row["record_id"])
            except ValueError as error:
                raise references.ReferenceNotEvaluable("decoder_reference_format", detail=str(error)) from error
        self.loader.side_effect = malformed
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_not_evaluable"], 6)
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")
        self.assert_no_input_change()

    def test_input_mutation_during_callback_is_detected(self):
        def mutation(row):
            self.args[2]["train"][0]["warnings"].append({"category": "invented", "message": "mutation"})
            return full_reference(row)
        self.loader.side_effect = mutation
        with self.assertRaisesRegex(ValueError, "entradas originales cambiaron"):
            self.run_core()



if __name__ == "__main__":
    unittest.main()
