"""Pruebas específicas de #102 con metadata y anotaciones sintéticas."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src/data"))
import audit_rhythm_development as development


def assignment_fixture() -> tuple[dict, dict]:
    """Define una cohorte pequeña: los IDs no implican datos ECG reales."""
    partitions = {
        "train": ["100", "101", "201", "202"],
        "validation": ["203", "204"],
        "test": ["205", "206"],
    }
    excluded = [
        {"record_id": "102", "reason": "sin_MLII"},
        {"record_id": "104", "reason": "sin_MLII"},
        {"record_id": "107", "reason": "sin_N_ni_AFIB"},
        {"record_id": "232", "reason": "sin_N_ni_AFIB"},
    ]
    records = sorted([rid for ids in partitions.values() for rid in ids]
                     + [row["record_id"] for row in excluded])
    manifest = {
        "dataset_id": "mitbih_original", "version": "1.0.0",
        "records": records, "subjects": {"shared_records": [["201", "202"]]},
        "expected_header": {
            "fs_hz": 360, "n_channels": 2,
            "samples_per_channel": 3600, "signal_format": "212",
        },
    }
    group = lambda rid: "mitdb_subject_201_202" if rid in ("201", "202") else f"mitdb_subject_{rid}"
    artifact = {
        "identity": {"dataset_id": "mitbih_original", "version": "1.0.0"},
        "protocol_id": "mitbih_rhythm_v1", "revision": "1.0.0",
        "assignment": {"seed": "42"},
        "selection": {"channel": "MLII", "fs_hz": 360,
                      "labels": ["(N", "(AFIB"], "units": "mV"},
        "partitions": {
            name: {"records": ids, "groups": sorted({group(rid) for rid in ids})}
            for name, ids in partitions.items()
        },
        "excluded_records": excluded,
    }
    return manifest, artifact


def record_fixture(rid: str, split: str, intervals: list[tuple[str | None, int]]) -> dict:
    """Convierte duraciones exactas en intervalos, sin producir señal o ventanas."""
    episodes, start = [], 0
    for label, seconds in intervals:
        end = start + seconds * 360
        episodes.append({"start_sample": start, "end_sample": end, "label": label})
        start = end
    return {
        "record_id": rid, "split": split, "fs_hz": 360,
        "group_id": "mitdb_subject_201_202" if rid in ("201", "202") else f"mitdb_subject_{rid}",
        "episodes": episodes,
    }


def development_records() -> list[dict]:
    """Cinco registros, cuatro grupos, con concentración distinta por split."""
    return [
        record_fixture("201", "train", [("(B", 10), ("(N", 10)]),
        record_fixture("202", "train", [("(B", 20), ("(N", 10)]),
        record_fixture("100", "train", [(None, 2), ("(B", 25), ("(N", 10)]),
        record_fixture("203", "validation", [("(B", 5), ("(N", 10)]),
        record_fixture("204", "validation", [("(B", 35), ("(N", 10)]),
    ]


class RhythmDevelopmentAuditTest(unittest.TestCase):
    """Protege autorización, unidades de soporte y el gate pendiente de #103."""

    @classmethod
    def setUpClass(cls):
        cls.criteria = json.loads((ROOT / "ml/configs/rhythm_v1/criterios_predeclarados_v1.json").read_text())

    def setUp(self):
        self.manifest, self.artifact = assignment_fixture()
        self.assignment = development.validate_assignment(self.manifest, self.artifact)

    def rows(self, records=None):
        result = development.summarize(development_records() if records is None else records, self.criteria)
        return {row["label"]: row for row in result["rhythms"]}, result

    def test_assignment_checks_membership_without_consuming_support_or_mutating(self):
        class ForbiddenSupport:
            def __deepcopy__(self, memo):
                return self

            def __iter__(self):
                raise AssertionError("No consumir soporte histórico")

            def __getitem__(self, key):
                raise AssertionError("No consumir soporte histórico")

        for key in ("support_all_corpus", "support_mlii_corpus", "record_support"):
            self.artifact[key] = ForbiddenSupport()
        for partition in self.artifact["partitions"].values():
            partition["support"] = ForbiddenSupport()
        before = copy.deepcopy(self.artifact)
        assignment = development.validate_assignment(self.manifest, self.artifact)
        self.assertEqual(self.artifact, before)
        self.assertEqual(assignment["group_by_record"]["201"], assignment["group_by_record"]["202"])
        self.assertEqual(len(assignment["records"]["train"]), 4)
        self.assertEqual(len(assignment["groups"]["train"]), 3)
        self.assertEqual(assignment["records"]["test"], ["205", "206"])

    def test_assignment_rejects_overlap_split_shared_subject_and_wrong_group(self):
        for problem in ("record_overlap", "shared_subject", "wrong_group", "duplicate", "excluded"):
            artifact = copy.deepcopy(self.artifact)
            train, validation = artifact["partitions"]["train"], artifact["partitions"]["validation"]
            if problem == "record_overlap":
                validation["records"].append("100")
                validation["groups"].append("mitdb_subject_100")
            elif problem == "shared_subject":
                train["records"].remove("202")
                validation["records"].append("202")
                validation["groups"].append("mitdb_subject_201_202")
            elif problem == "wrong_group":
                train["groups"][0] = "unrelated_group"
            elif problem == "duplicate":
                train["records"].append("201")
            else:
                train["records"].append("107")
                train["groups"].append("mitdb_subject_107")
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                development.validate_assignment(self.manifest, artifact)

    def test_201_and_202_cannot_become_distinct_groups_within_the_same_split(self):
        manifest, artifact = copy.deepcopy(self.manifest), copy.deepcopy(self.artifact)
        manifest["subjects"]["shared_records"] = []
        groups = artifact["partitions"]["train"]["groups"]
        groups.remove("mitdb_subject_201_202")
        groups.extend(["mitdb_subject_201", "mitdb_subject_202"])
        with self.assertRaisesRegex(ValueError, "201/202"):
            development.validate_assignment(manifest, artifact)

    def test_changed_predeclared_criteria_fail_before_consuming_sources(self):
        altered = copy.deepcopy(self.criteria)
        altered["criteria"]["C2_independence"]["minimum_groups"]["train"] = 1
        with tempfile.TemporaryDirectory() as directory:
            criteria_path = Path(directory) / "criteria.json"
            criteria_path.write_text(json.dumps(altered), encoding="utf-8")
            with patch.object(development, "CRITERIA", criteria_path), \
                    patch.object(development, "sha256_file", wraps=development.sha256_file) as hashing, \
                    patch.object(Path, "read_text", side_effect=AssertionError("No consumir fuentes JSON")) as read_text, \
                    patch.object(development, "validate_assignment", side_effect=AssertionError("No consumir asignación")) as assignment, \
                    patch.object(development.wfdb, "rdheader", side_effect=AssertionError("No leer cabecera")) as header, \
                    patch.object(development.wfdb, "rdann", side_effect=AssertionError("No leer anotaciones")) as annotations:
                with self.assertRaisesRegex(ValueError, "Criterios v1"):
                    development.audit_development()
                hashing.assert_called_once_with(criteria_path)
                for consumer in (read_text, assignment, header, annotations):
                    consumer.assert_not_called()

    def test_population_rejects_test_excluded_unknown_and_duplicate_ids(self):
        development.validate_population(["201", "202", "203"], self.assignment)
        for ids in (["205"], ["201", "205"], ["107"], ["999"], ["201", "201"]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                development.validate_population(ids, self.assignment)

    def test_forbidden_record_fails_before_hashing_or_wfdb_readers(self):
        for rid in ("205", "107", "999"):
            with self.subTest(record=rid), \
                    patch.object(development, "sha256_file", side_effect=AssertionError("No abrir archivos")) as hashing, \
                    patch.object(development.wfdb, "rdheader", side_effect=AssertionError("No leer cabecera")) as header, \
                    patch.object(development.wfdb, "rdann", side_effect=AssertionError("No leer anotaciones")) as annotations, \
                    patch.object(development.wfdb, "rdrecord", side_effect=AssertionError("No leer señal")) as signal:
                with self.assertRaises(ValueError):
                    development.read_development_record(rid, self.assignment, Path("unused"), self.manifest, {})
                for reader in (hashing, header, annotations, signal):
                    reader.assert_not_called()

    def test_authorized_reader_uses_only_synthetic_header_and_annotations(self):
        with tempfile.TemporaryDirectory() as directory:
            raw, rid = Path(directory), "201"
            checksums = {}
            for suffix in ("hea", "atr"):
                contents = f"synthetic {suffix}".encode()
                filename = f"{rid}.{suffix}"
                (raw / filename).write_bytes(contents)
                checksums[filename] = hashlib.sha256(contents).hexdigest()
            header = SimpleNamespace(
                record_name=rid, fs=360, sig_len=3600, n_sig=2,
                fmt=["212", "212"], file_name=[f"{rid}.dat"] * 2,
                samps_per_frame=[1, 1], sig_name=["V1", "MLII"],
                units=["mV", "mV"], adc_gain=[200.0, 210.0], baseline=[1024, 1000],
            )
            annotations = SimpleNamespace(sample=[0], symbol=["+"], aux_note=["(N"])
            with patch.object(development.wfdb, "rdheader", return_value=header) as read_header, \
                    patch.object(development.wfdb, "rdann", return_value=annotations) as read_annotations, \
                    patch.object(development.wfdb, "rdrecord", side_effect=AssertionError("No leer señal")) as signal:
                result = development.read_development_record(rid, self.assignment, raw, self.manifest, checksums)
            read_header.assert_called_once_with(str(raw / rid))
            read_annotations.assert_called_once_with(str(raw / rid), "atr")
            signal.assert_not_called()
            self.assertFalse((raw / f"{rid}.dat").exists())
            self.assertEqual(result["group_id"], "mitdb_subject_201_202")
            self.assertEqual(result["split"], "train")
            self.assertEqual(result["channel"], {
                "index": 1, "name": "MLII", "units": "mV", "adc_gain": 210.0, "baseline": 1000,
            })
            self.assertEqual(result["episodes"], [{"start_sample": 0, "end_sample": 3600, "label": "(N"}])

    def test_summary_preserves_unknown_and_counts_shared_group_without_concatenation(self):
        rows, result = self.rows()
        self.assertEqual(rows["(N"]["development"]["duration_s"], 50)
        self.assertEqual(result["unannotated"]["development"]["duration_s"], 2)
        self.assertNotIn(None, rows)
        train = rows["(B"]["train"]
        self.assertEqual((train["records_count"], train["groups_count"], train["episodes_count"]), (3, 2, 3))
        shared = next(group for group in train["by_group"] if group["group_id"] == "mitdb_subject_201_202")
        self.assertEqual(shared, {
            "group_id": "mitdb_subject_201_202", "records": ["201", "202"],
            "episodes_count": 2, "duration_s": 30.0,
        })
        self.assertEqual(train["episode_duration_s"], {"min": 10.0, "mean": 55 / 3, "median": 20.0, "max": 25.0})
        total = sum(row["development"]["duration_s"] for row in rows.values())
        self.assertEqual(total + result["unannotated"]["development"]["duration_s"], 147)

    def test_concentration_uses_each_split_and_combined_development_denominators(self):
        rows, _ = self.rows()
        b = rows["(B"]
        self.assertAlmostEqual(b["train"]["record_concentration"]["top_share_pct"], 100 * 25 / 55)
        self.assertAlmostEqual(b["train"]["group_concentration"]["top_share_pct"], 100 * 30 / 55)
        self.assertAlmostEqual(b["validation"]["group_concentration"]["top_share_pct"], 100 * 35 / 40)
        concentration = b["development"]["group_concentration"]
        self.assertEqual(concentration["top_id"], "mitdb_subject_204")
        self.assertAlmostEqual(concentration["top_share_pct"], 100 * 35 / 95)
        self.assertAlmostEqual(concentration["top_3_share_pct"], 100 * 90 / 95)
        self.assertAlmostEqual(concentration["effective_count_by_duration"], 95 ** 2 / (30 ** 2 + 25 ** 2 + 5 ** 2 + 35 ** 2))
        self.assertEqual(concentration["duration_without_top_s"], 60)

    def test_absent_support_has_zero_counts_and_undefined_descriptors(self):
        rows, _ = self.rows([record_fixture("100", "train", [("(B", 7)])])
        empty = rows["(B"]["validation"]
        self.assertEqual([empty[key] for key in ("records_count", "groups_count", "episodes_count", "duration_s")], [0, 0, 0, 0])
        self.assertEqual(empty["episode_duration_s"], dict.fromkeys(("min", "mean", "median", "max")))
        self.assertEqual(empty["by_record"], [])
        self.assertEqual(empty["by_group"], [])
        self.assertIsNone(empty["record_concentration"])
        self.assertIsNone(empty["group_concentration"])
        self.assertEqual(rows["(B"]["provisional"]["status"], "descartado antes de #103")
        self.assertEqual(rows["(AFIB"]["provisional"]["status"], "pendiente")

    def test_provisional_gate_uses_groups_and_never_accepts_unknown_labels(self):
        rows, _ = self.rows()
        self.assertEqual(rows["(B"]["provisional"]["status"], "candidato a validación con #103")
        concentrated = [
            record_fixture("201", "train", [("(T", 100)]),
            record_fixture("202", "train", [("(T", 100)]),
            record_fixture("203", "validation", [("(T", 5)]),
            record_fixture("204", "validation", [("(T", 5)]),
        ]
        rows, _ = self.rows(concentrated)
        self.assertEqual(rows["(T"]["provisional"]["status"], "descartado antes de #103")
        uncertain = copy.deepcopy(development_records())
        for record in uncertain:
            for episode in record["episodes"]:
                if episode["label"] == "(B":
                    episode["label"] = "(NEW"
        rows, _ = self.rows(uncertain)
        self.assertEqual(rows["(NEW"]["provisional"]["status"], "pendiente")

    def test_record_order_does_not_change_statistics_or_decisions(self):
        records = development_records()
        before = copy.deepcopy(records)
        expected = development.summarize(records, self.criteria)
        self.assertEqual(expected, development.summarize(list(reversed(records)), self.criteria))
        self.assertEqual(records, before)

    def test_principal_temporal_impossibility_is_distinct_from_independence(self):
        """Muchos episodios/grupos no rescatan una duración inferior a 5 s."""
        for label in ("(T", "(VT", "(B"):
            records = [
                record_fixture("100", "train", [(label, 10)]),
                record_fixture("201", "train", [(label, 10)]),
                record_fixture("203", "validation", [(label, 3), ("(N", 1), (label, 3)]),
                record_fixture("204", "validation", [(label, 4)]),
            ]
            with self.subTest(label=label):
                rows, result = self.rows(records)
                row = rows[label]
                self.assertEqual(row["independence_screen"]["status"], "candidato a validación con #103")
                self.assertEqual(row["provisional"]["status"], "descartado antes de #103")
                self.assertIn("protocolo principal", row["provisional"]["reason"])
                self.assertIn("validation", row["provisional"]["reason"])
                self.assertIsNone(result["effective_coverage"])

    def test_temporal_condition_uses_strict_episode_length_not_total_support(self):
        """1799 muestras no bastan, 1800 solo evita el descarte necesario."""
        records = [
            record_fixture("100", "train", [("(T", 10)]),
            record_fixture("201", "train", [("(T", 10)]),
            record_fixture("203", "validation", [("(T", 5)]),
            record_fixture("204", "validation", [("(T", 5)]),
        ]
        for record in records[2:]:
            record["episodes"][0]["start_sample"] = 1
        rows, _ = self.rows(records)
        self.assertEqual(rows["(T"]["provisional"]["status"], "descartado antes de #103")
        records[2]["episodes"][0]["start_sample"] = 0
        rows, result = self.rows(records)
        self.assertEqual(rows["(T"]["provisional"]["status"], "candidato a validación con #103")
        self.assertIsNone(result["effective_coverage"])
        self.assertIsNone(result["final_additional_classes"])

    def test_b_retains_only_potential_five_second_coverage(self):
        """Un episodio de duración suficiente no certifica rejilla ni calidad."""
        records = development_records()
        for record in records:
            if record["split"] == "validation":
                record["episodes"] = [{"label": "(B", "start_sample": 1, "end_sample": 2146}]
        rows, result = self.rows(records)
        b = rows["(B"]
        self.assertEqual(b["provisional"]["status"], "candidato a validación con #103")
        self.assertEqual(b["independence_screen"]["status"], "candidato a validación con #103")
        self.assertAlmostEqual(b["validation"]["episode_duration_s"]["max"], 2145 / 360)
        self.assertIsNone(result["quality_loss"])
        self.assertIsNone(result["effective_coverage"])

    def test_report_keeps_coverage_quality_and_final_classes_pending_for_103(self):
        rows, result = self.rows()
        self.assertEqual(result["pending_issue"], 103)
        for key in ("quality_loss", "effective_coverage", "final_additional_classes"):
            self.assertIsNone(result[key])
        for row in rows.values():
            self.assertIn(row["provisional"]["status"], {
                "descartado antes de #103", "candidato a validación con #103", "pendiente",
            })
            for split in ("train", "validation", "development"):
                self.assertTrue({"windows", "valid_windows", "grid_before_quality", "candidate_windows_s"}.isdisjoint(row[split]))

    def test_summary_rejects_test_population_and_duplicate_records(self):
        forbidden = record_fixture("205", "test", [("(B", 10)])
        duplicated = development_records()
        duplicated.append(copy.deepcopy(duplicated[0]))
        for records in ([forbidden], duplicated):
            with self.subTest(records=records), self.assertRaises(ValueError):
                development.summarize(records, self.criteria)


if __name__ == "__main__":
    unittest.main()
