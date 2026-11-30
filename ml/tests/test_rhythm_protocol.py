"""Pruebas de #92: rejilla, sujetos, fuentes y reserva de la partición."""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src/data"))
import prepare_rhythm_protocol as protocol


def record(rid: str, episodes: list[tuple[int, int, str | None]], group: str | None = None) -> dict:
    """Construye metadata sintética, sin muestras ECG ni datos de pacientes."""
    return {
        "record_id": rid, "group_id": group or f"mitdb_subject_{rid}",
        "fs_hz": 360, "samples_per_channel": 650000,
        "channels": [{"index": i, "name": name, "units": "mV", "adc_gain": 200, "baseline": 1024}
                     for i, name in enumerate(("MLII", "V1"))],
        "episodes": [{"start_sample": a, "end_sample": b, "label": label} for a, b, label in episodes],
    }


def fixture() -> tuple[dict, dict]:
    """Crea los estratos 6/1/36 con 201/202 unidos, para probar cuotas sin RAW."""
    records = [record(str(300 + i), [(0, 650000, "(N")]) for i in range(36)]
    for rid in ("201", "202", "203", "210", "217", "219", "221"):
        records.append(record(rid, [(0, 108000, "(AFIB"), (108000, 650000, "(N")],
                              "mitdb_subject_201_202" if rid in ("201", "202") else None))
    records.append(record("222", [(0, 7200, "(AFIB"), (7200, 650000, "(N")]))
    manifest = {"dataset_id": "mitbih_original", "version": "1.0.0",
                "records": [r["record_id"] for r in records],
                "subjects": {"shared_records": [["201", "202"]]},
                "expected_header": {"fs_hz": 360, "samples_per_channel": 650000}}
    return {"dataset_id": "mitbih_original", "dataset_version": "1.0.0",
            "integrity": {"ok": True}, "records": records}, manifest


class RhythmProtocolTest(unittest.TestCase):
    """Comprueba invariantes científicos y rechazo explícito de entradas inválidas."""

    def test_grid_is_fixed_not_aligned_to_episode(self):
        """Un episodio desplazado puede perder ventanas respecto a su cota ideal."""
        self.assertEqual(protocol.grid_count(1, 3601, 1800, 1800), 1)
        self.assertEqual(protocol.grid_count(0, 3600, 1800, 1800), 2)
        self.assertEqual(protocol.grid_count(0, 1799, 1800, 1800), 0)
        self.assertEqual(protocol.grid_count(1800, 3600, 1800, 1800), 1)

    def test_grid_matches_independent_enumeration(self):
        """Contrasta rejillas y strides con enumeración pequeña, incluyendo límites."""
        for width in (2, 4, 6):
            for stride in (1, 2, 3, width):
                for start in range(12):
                    for end in range(start, 24):
                        expected = sum(all(start <= point < end for point in range(k, k + width))
                                       for k in range(0, end, stride))
                        self.assertEqual(protocol.grid_count(start, end, width, stride), expected)

    def test_invalid_grid_arguments_fail(self):
        """No admite intervalos invertidos, paso nulo ni índices fraccionarios."""
        for values in [(-1, 10, 2, 2), (10, 2, 2, 2), (0, 10, 0, 1), (0, 10, 2, 0), (0.5, 10, 2, 2)]:
            with self.assertRaises(ValueError):
                protocol.grid_count(*values)

    def test_transitions_unknown_and_other_rhythms_do_not_become_normal(self):
        """Cuenta solo ventanas contenidas en episodios de la clase correspondiente."""
        r = record("100", [(0, 1800, None), (1800, 3600, "(N"),
                           (3600, 4500, "(AFIB"), (4500, 650000, "(P")])
        stats = protocol.support([r])
        self.assertEqual(stats["(N"]["samples"], 1800)
        self.assertEqual(stats["(AFIB"]["samples"], 900)
        self.assertEqual(stats["(AFIB"]["grid_before_quality"]["w5_stride5"]["windows"], 0)

    def test_shared_patient_is_not_counted_twice(self):
        """201/202 aportan dos registros, pero un sujeto independiente."""
        report, _ = fixture()
        records = [r for r in report["records"] if r["record_id"] in ("201", "202")]
        stats = protocol.support(records)["(AFIB"]
        self.assertEqual(stats["records"], 2)
        self.assertEqual(stats["groups"], 1)

    def test_split_complete_disjoint_reproducible_and_independent_of_input_order(self):
        """Comprueba cuotas, unión de sujetos y estabilidad sin buscar otra semilla."""
        report, manifest = fixture()
        result = protocol.build_evidence(report, manifest)
        altered = copy.deepcopy(report)
        altered["records"].reverse()
        self.assertEqual(result, protocol.build_evidence(altered, manifest))
        partitions = result["partitions"]
        self.assertEqual([len(p["groups"]) for p in partitions.values()], [27, 8, 8])
        groups = [g for p in partitions.values() for g in p["groups"]]
        self.assertEqual(len(set(groups)), 43)
        containing = [p for p in partitions.values() if "201" in p["records"]]
        self.assertEqual(len(containing), 1)
        self.assertIn("202", containing[0]["records"])
        self.assertIn("222", partitions["train"]["records"])

    def test_missing_subject_support_fails_instead_of_rerolling(self):
        """Cambiar el soporte no permite regenerar silenciosamente otro test."""
        report, manifest = fixture()
        report["records"] = [r for r in report["records"] if r["record_id"] != "221"]
        manifest["records"].remove("221")
        with self.assertRaisesRegex(ValueError, "soporte"):
            protocol.build_evidence(report, manifest)

    def test_short_afib_subject_must_retain_two_primary_windows(self):
        """Detecta pérdida de soporte aunque las cuotas globales aún encajen."""
        report, manifest = fixture()
        target = next(r for r in report["records"] if r["record_id"] == "222")
        target["episodes"][0]["end_sample"] = 3600
        target["episodes"][1]["start_sample"] = 3600
        with self.assertRaisesRegex(ValueError, "Soporte AFIB insuficiente"):
            protocol.build_evidence(report, manifest)

    def test_invalid_groups_episodes_and_channels_fail(self):
        """Impide metadata incoherente antes de utilizarla para estratificar."""
        for kind in ("group", "interval", "units", "duplicate", "integrity"):
            report, manifest = fixture()
            if kind == "group": report["records"][0]["group_id"] = "otro_sujeto"
            if kind == "interval": report["records"][0]["episodes"][0]["start_sample"] = 1
            if kind == "units": report["records"][0]["channels"][0]["units"] = "ADC"
            if kind == "duplicate": report["records"].append(report["records"][0])
            if kind == "integrity": report["integrity"]["ok"] = False
            with self.assertRaises(ValueError, msg=kind):
                protocol.build_evidence(report, manifest)

    def test_mlii_by_name_not_first_channel_and_exclusions(self):
        """Respeta el canal invertido y deja fuera registros sin MLII o sin clase."""
        report, manifest = fixture()
        target = report["records"][0]
        target["channels"][0]["name"], target["channels"][1]["name"] = "V1", "MLII"
        no_lead = record("102", [(0, 650000, "(N")])
        no_lead["channels"][0]["name"] = "V5"
        no_class = record("107", [(0, 650000, "(P")])
        report["records"].extend([no_lead, no_class])
        manifest["records"].extend(["102", "107"])
        result = protocol.build_evidence(report, manifest)
        row = next(r for r in result["record_support"] if r["record_id"] == target["record_id"])
        self.assertEqual(row["channel"]["index"], 1)
        self.assertEqual(result["excluded_records"], [
            {"record_id": "102", "reason": "sin_MLII"},
            {"record_id": "107", "reason": "sin_N_ni_AFIB"}])

    def test_203_current_official_annotations_preserve_corrected_afib(self):
        """Protege la corrección de 1998 con metadata local oficial, sin leer señal."""
        manifest = json.loads(protocol.MANIFEST.read_text())
        base = ROOT / manifest["raw_path"] / "203"
        if not all(base.with_suffix(ext).is_file() for ext in (".hea", ".atr")):
            self.skipTest("Regresión 203: faltan .hea/.atr oficiales locales; no se descargan.")
        self.assertEqual(
            protocol.sha256_file(base.with_suffix(".atr")),
            "2573f948e54a538983a44bf946e3e61cdda60e898b4c65ca8559b57c4877c706",
        )
        header = protocol.wfdb.rdheader(str(base))
        annotations = protocol.wfdb.rdann(str(base), "atr")
        events = [(int(sample), note.removesuffix("\x00"))
                  for sample, symbol, note in zip(
                      annotations.sample, annotations.symbol, annotations.aux_note)
                  if symbol == "+"]
        self.assertEqual([label for sample, label in events if sample == 38291], ["(AFIB"])
        self.assertNotIn("(N", [label for _, label in events])
        self.assertEqual(sum(label == "(AFIB" for _, label in events), 21)
        episodes, _ = protocol.rhythm_episodes(
            annotations.sample, annotations.symbol, annotations.aux_note, header.sig_len)
        self.assertFalse(any(episode["label"] == "(N" for episode in episodes))
        afib = [episode for episode in episodes if episode["label"] == "(AFIB"]
        self.assertEqual(len(afib), 21)
        samples = sum(episode["end_sample"] - episode["start_sample"] for episode in afib)
        self.assertEqual(samples, 523793)
        self.assertEqual(header.fs, 360)
        self.assertAlmostEqual(samples / header.fs, 1454.980556, places=6)

    def test_no_signal_reader_is_used_to_build_evidence(self):
        """Una regresión que intente leer señal completa interrumpe la prueba."""
        report, manifest = fixture()
        with patch.object(protocol.wfdb, "rdrecord", side_effect=AssertionError("No leer señal")):
            result = protocol.build_evidence(report, manifest)
        self.assertEqual(result["selection"]["labels"], ["(N", "(AFIB"])

    def test_changed_source_identity_is_rejected_before_reading_annotations(self):
        """Un informe de otra identidad no permite reutilizar la partición."""
        report, manifest = fixture()
        report["manifest_sha256"] = "alterado"
        with patch.object(protocol, "sha256_file", return_value="esperado"), \
                patch.object(protocol.wfdb, "rdann", side_effect=AssertionError("No debe leer")):
            with self.assertRaisesRegex(ValueError, "manifiesto"):
                protocol.verify_source_metadata(report, manifest)

    def test_write_never_overwrites_different_assignment(self):
        """La opción de creación tampoco destruye una asignación existente distinta."""
        report, manifest = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rp, mp, ap = root / "report.json", root / "manifest.json", root / "split.json"
            rp.write_text(json.dumps(report))
            mp.write_text(json.dumps(manifest))
            ap.write_text('{"test": "reservado"}\n')
            before = ap.read_bytes()
            with patch.multiple(protocol, ROOT=root, REPORT=rp, MANIFEST=mp, ARTIFACT=ap), \
                    patch.object(protocol, "verify_source_metadata"), \
                    patch.object(sys, "argv", ["prepare_rhythm_protocol.py", "--write"]):
                with self.assertRaisesRegex(ValueError, "no sobrescribir"):
                    protocol.main()
            self.assertEqual(ap.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
