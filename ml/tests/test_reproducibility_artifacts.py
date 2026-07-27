"""Regression checks for the canonical ECG dataset and split artifacts."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import numpy as np


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPOSITORY_ROOT / "ml/data/manifests/mitbih_kaggle.json"
INDICES_PATH = (
    REPOSITORY_ROOT
    / "ml/data/splits/mitbih_kaggle/ecg_v2_split_indices.npz"
)
METADATA_PATH = (
    REPOSITORY_ROOT
    / "ml/data/splits/mitbih_kaggle/ecg_v2_split_metadata.json"
)

MANIFEST_REPOSITORY_PATH = "ml/data/manifests/mitbih_kaggle.json"
INDICES_REPOSITORY_PATH = (
    "ml/data/splits/mitbih_kaggle/ecg_v2_split_indices.npz"
)
METADATA_REPOSITORY_PATH = (
    "ml/data/splits/mitbih_kaggle/ecg_v2_split_metadata.json"
)
DEVELOPMENT_REPOSITORY_PATH = "ml/data/raw/mitbih_train.csv"

N_TOTAL = 87_554
EXPECTED_ARRAY_SIZES = {
    "train_indices": 70_043,
    "validation_indices": 17_511,
    "excluded_indices": 0,
}
METADATA_COUNT_KEYS = {
    "train_indices": "n_train_samples",
    "validation_indices": "n_validation_samples",
    "excluded_indices": "n_excluded_samples",
}
EXPECTED_ARRAY_SHA256 = {
    "train_indices": (
        "ff4d4839504c441e550ed2313a3a42725232ddafc045235b2640446f7e32fc12"
    ),
    "validation_indices": (
        "f2b91ea64577da894f98579354778b4bfd2fd1b18a56c8fb9aaa263d02f22ea7"
    ),
    "excluded_indices": (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    ),
}
PERSONAL_PATH_MARKERS = ("/home/", "/Users/", "\\Users\\")


def sha256_file(path: Path, block_size: int = 1024 * 1024) -> str:
    """Return the SHA-256 digest of a file without loading it all in memory."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(block_size), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_int64_vector(values: np.ndarray) -> str:
    """Hash the contiguous bytes of an already validated int64 vector."""
    contiguous = np.ascontiguousarray(values)
    return hashlib.sha256(contiguous.tobytes(order="C")).hexdigest()


def reject_non_finite_json(value: str) -> None:
    """Reject the non-standard JSON constants accepted by Python by default."""
    raise ValueError(f"Constante JSON no válida: {value}")


def load_strict_json(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    document = json.loads(text, parse_constant=reject_non_finite_json)
    if not isinstance(document, dict):
        raise AssertionError(f"{path} no contiene un objeto JSON en la raíz.")
    return document, text


def iter_json_strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for nested in value.values():
            yield from iter_json_strings(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from iter_json_strings(nested)


class ReproducibilityArtifactsTest(unittest.TestCase):
    """Validate artifacts that must reproduce the official ECG partition."""

    def assert_repository_relative_path(self, value: Any) -> None:
        self.assertIsInstance(value, str)
        self.assertTrue(value, "La ruta relativa no puede estar vacía.")
        posix_path = PurePosixPath(value)
        windows_path = PureWindowsPath(value)
        self.assertFalse(posix_path.is_absolute(), f"Ruta absoluta: {value}")
        self.assertFalse(windows_path.is_absolute(), f"Ruta absoluta: {value}")
        self.assertNotIn("..", posix_path.parts, f"Ruta fuera del repositorio: {value}")

    def load_split_artifacts(
        self,
    ) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
        self.assertTrue(INDICES_PATH.is_file(), f"Falta {INDICES_REPOSITORY_PATH}")
        self.assertTrue(METADATA_PATH.is_file(), f"Falta {METADATA_REPOSITORY_PATH}")

        metadata, _ = load_strict_json(METADATA_PATH)
        with np.load(INDICES_PATH, allow_pickle=False) as archive:
            self.assertEqual(set(archive.files), set(EXPECTED_ARRAY_SIZES))
            arrays = {name: archive[name] for name in archive.files}
        return metadata, arrays

    def test_manifest_has_canonical_identity_and_schema(self) -> None:
        self.assertTrue(
            MANIFEST_PATH.is_file(),
            f"Falta {MANIFEST_REPOSITORY_PATH}",
        )
        manifest, manifest_text = load_strict_json(MANIFEST_PATH)

        self.assertTrue(manifest_text.endswith("\n"))
        self.assertEqual(
            manifest_text,
            json.dumps(
                manifest,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )
            + "\n",
        )

        required_top_level = {
            "schema_version",
            "dataset_id",
            "dataset_name",
            "source",
            "schema",
            "class_mapping",
            "files",
            "limitations",
        }
        self.assertTrue(required_top_level.issubset(manifest))
        self.assertEqual(manifest["dataset_id"], "mitbih_kaggle")
        self.assertIsInstance(manifest["source"], dict)
        self.assertIsInstance(manifest["limitations"], list)
        self.assertTrue(manifest["limitations"])

        schema = manifest["schema"]
        self.assertEqual(schema["columns"], 188)
        self.assertEqual(schema["n_features"], 187)
        self.assertEqual(schema["feature_range"], [0.0, 1.0])
        self.assertEqual(schema["label_column_index"], 187)
        self.assertEqual(schema["allowed_labels"], [0, 1, 2, 3, 4])
        self.assertEqual(
            manifest["class_mapping"],
            {"0": "N", "1": "S", "2": "V", "3": "F", "4": "Q"},
        )

        files = manifest["files"]
        self.assertEqual(set(files), {"development", "final_evaluation"})
        required_file_fields = {
            "path",
            "role",
            "rows",
            "columns",
            "n_features",
            "size_bytes",
            "sha256",
        }
        for role in ("development", "final_evaluation"):
            with self.subTest(role=role):
                self.assertTrue(required_file_fields.issubset(files[role]))
                self.assert_repository_relative_path(files[role]["path"])

        development = files["development"]
        self.assertEqual(development["path"], DEVELOPMENT_REPOSITORY_PATH)
        self.assertEqual(development["role"], "development")
        self.assertEqual(development["rows"], 87_554)
        self.assertEqual(development["columns"], 188)
        self.assertEqual(development["n_features"], 187)
        self.assertEqual(development["size_bytes"], 411_503_800)
        self.assertEqual(
            development["sha256"],
            "ae4c80504ad1d0be5c3f1b3c6ef02851e4d1b05d05805fce2a73374f083a700e",
        )

        final_evaluation = files["final_evaluation"]
        self.assertEqual(
            final_evaluation["path"],
            "ml/data/raw/mitbih_test.csv",
        )
        self.assertEqual(final_evaluation["role"], "final_evaluation")
        self.assertEqual(final_evaluation["rows"], 21_892)
        self.assertEqual(final_evaluation["columns"], 188)
        self.assertEqual(final_evaluation["n_features"], 187)
        self.assertEqual(final_evaluation["size_bytes"], 102_892_400)
        self.assertEqual(
            final_evaluation["sha256"],
            "f3fdb3fd318275e653fac082b617d8c1ef09fca619a0606dc22c863451c77333",
        )
        for flag in (
            "reserved_for_final_evaluation",
            "historically_inspected_in_sprint_01",
            "not_completely_blind_at_project_level",
        ):
            self.assertIs(final_evaluation[flag], True)

    def test_split_vectors_are_exact_and_linked_to_metadata(self) -> None:
        metadata, arrays = self.load_split_artifacts()

        required_metadata_fields = {
            "metadata_schema_version",
            "dataset_manifest_path",
            "dataset_manifest_sha256",
            "indices_file_size_bytes",
            "indices_file_sha256",
            "index_array_sha256",
            "n_total_rows",
            "n_train_samples",
            "n_validation_samples",
            "n_excluded_samples",
            "artifact_paths",
        }
        self.assertTrue(required_metadata_fields.issubset(metadata))
        self.assertEqual(metadata["n_total_rows"], N_TOTAL)

        for name, expected_size in EXPECTED_ARRAY_SIZES.items():
            with self.subTest(vector=name):
                vector = arrays[name]
                self.assertEqual(vector.ndim, 1)
                self.assertEqual(vector.dtype, np.dtype(np.int64))
                self.assertEqual(vector.size, expected_size)
                self.assertEqual(
                    metadata[METADATA_COUNT_KEYS[name]],
                    expected_size,
                )
                self.assertTrue(
                    np.all(vector[1:] > vector[:-1]),
                    f"{name} no está estrictamente ordenado o contiene duplicados.",
                )

        vector_names = tuple(EXPECTED_ARRAY_SIZES)
        for left_index, left_name in enumerate(vector_names):
            for right_name in vector_names[left_index + 1 :]:
                with self.subTest(left=left_name, right=right_name):
                    self.assertEqual(
                        np.intersect1d(
                            arrays[left_name],
                            arrays[right_name],
                            assume_unique=True,
                        ).size,
                        0,
                    )

        combined = np.concatenate([arrays[name] for name in vector_names])
        expected_coverage = np.arange(N_TOTAL, dtype=np.int64)
        self.assertEqual(combined.size, N_TOTAL)
        self.assertTrue(np.array_equal(np.sort(combined), expected_coverage))

        recorded_hashes = metadata["index_array_sha256"]
        self.assertEqual(set(recorded_hashes), set(EXPECTED_ARRAY_SHA256))
        for name, expected_hash in EXPECTED_ARRAY_SHA256.items():
            with self.subTest(hash=name):
                actual_hash = sha256_int64_vector(arrays[name])
                self.assertEqual(actual_hash, expected_hash)
                self.assertEqual(recorded_hashes[name], actual_hash)

        self.assertEqual(
            metadata["indices_file_size_bytes"],
            INDICES_PATH.stat().st_size,
        )
        self.assertEqual(
            metadata["indices_file_sha256"],
            sha256_file(INDICES_PATH),
        )
        self.assertEqual(
            metadata["dataset_manifest_sha256"],
            sha256_file(MANIFEST_PATH),
        )

    def test_serialized_paths_are_relative_and_non_personal(self) -> None:
        self.assertTrue(MANIFEST_PATH.is_file(), f"Falta {MANIFEST_REPOSITORY_PATH}")
        manifest, _ = load_strict_json(MANIFEST_PATH)
        metadata, _ = self.load_split_artifacts()

        self.assertEqual(
            metadata["dataset_manifest_path"],
            MANIFEST_REPOSITORY_PATH,
        )
        self.assertEqual(
            metadata["source_file"],
            DEVELOPMENT_REPOSITORY_PATH,
        )
        self.assertEqual(
            metadata["artifact_paths"]["indices"],
            INDICES_REPOSITORY_PATH,
        )
        self.assertEqual(
            metadata["artifact_paths"]["metadata"],
            METADATA_REPOSITORY_PATH,
        )

        serialized_paths = [
            manifest["files"]["development"]["path"],
            manifest["files"]["final_evaluation"]["path"],
            metadata["dataset_manifest_path"],
            metadata["source_file"],
            metadata["artifact_paths"]["indices"],
            metadata["artifact_paths"]["metadata"],
        ]
        for value in serialized_paths:
            with self.subTest(path=value):
                self.assert_repository_relative_path(value)

        for document_name, document in (
            ("manifest", manifest),
            ("metadata", metadata),
        ):
            for value in iter_json_strings(document):
                with self.subTest(document=document_name, value=value):
                    for marker in PERSONAL_PATH_MARKERS:
                        self.assertNotIn(marker, value)

    def test_development_csv_integrity_when_locally_available(self) -> None:
        manifest, _ = load_strict_json(MANIFEST_PATH)
        development = manifest["files"]["development"]
        development_path = REPOSITORY_ROOT / development["path"]
        if not development_path.is_file():
            self.skipTest(
                "mitbih_train.csv no está disponible; los artefactos "
                "versionados se validan de forma independiente."
            )

        self.assertEqual(development_path.stat().st_size, development["size_bytes"])
        self.assertEqual(sha256_file(development_path), development["sha256"])


if __name__ == "__main__":
    unittest.main()
