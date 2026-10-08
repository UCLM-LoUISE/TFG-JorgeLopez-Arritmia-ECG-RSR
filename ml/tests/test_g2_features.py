"""G2 congelado: ventanas sintéticas y fórmulas calculadas a mano, sin fits."""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))
from rhythm.g2_features import extract_g2, load_schema, schema_hash, schema_ref


def independent_hash(schema):
    content = {key: value for key, value in schema.items() if key != "config_hash"}
    encoded = json.dumps(content, sort_keys=True, ensure_ascii=False,
                         allow_nan=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def reverse_json_keys(value):
    if isinstance(value, dict):
        return {key: reverse_json_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [reverse_json_keys(item) for item in value]
    return value


class G2FeaturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_schema()

    def test_schema_identity_has_canonical_and_implementation_hashes(self):
        self.assertEqual(self.schema["schema_id"], "g2_simple_ecg_v1")
        self.assertEqual(self.schema["version"], "1.0.0")
        digest = independent_hash(self.schema)
        self.assertEqual(self.schema["config_hash"], digest)
        self.assertEqual(schema_hash(self.schema), digest)
        implementation = self.schema["implementation"]
        self.assertEqual(implementation["path"], "ml/src/rhythm/g2_features.py")
        self.assertEqual(implementation["sha256"],
                         hashlib.sha256((ROOT / implementation["path"]).read_bytes()).hexdigest())
        self.assertEqual(schema_ref(self.schema), f"g2_simple_ecg_v1/1.0.0/sha256:{digest}")

    def test_canonical_identity_ignores_json_key_order_and_whitespace(self):
        reordered = reverse_json_keys(self.schema)
        self.assertEqual(schema_ref(reordered), schema_ref(self.schema))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "schema.json"
            path.write_text(json.dumps(reordered, indent=4), encoding="utf-8")
            self.assertEqual(schema_ref(load_schema(path)), schema_ref(self.schema))

    def test_fixed_feature_order_dtype_and_mv_units(self):
        expected_order = ["std", "median", "iqr", "rms", "robust_range", "mean_abs_diff"]
        self.assertEqual(self.schema["feature_order"], expected_order)
        self.assertEqual(self.schema["calculation_dtype"], "float64")
        self.assertEqual(self.schema["output_dtype"], "float64")
        self.assertEqual(self.schema["unit"], "mV")
        self.assertEqual(self.schema["feature_units"], {name: "mV" for name in expected_order})
        result = extract_g2([0, 1, 4, 9], self.schema)
        self.assertEqual(result.shape, (6,))
        self.assertEqual(result.dtype, np.dtype("float64"))

    def test_six_formulas_in_exact_order_with_hand_computed_values(self):
        # mean=3.5, squared deviations sum=49, q25=.75, q75=5.25,
        # mean squares=24.5, q05=.15, q95=8.25, differences=(1,3,5).
        expected = [3.5, 2.5, 4.5, math.sqrt(24.5), 8.1, 3.0]
        np.testing.assert_allclose(extract_g2([0, 1, 4, 9], self.schema), expected,
                                   rtol=0, atol=2e-14)

    def test_signed_input_uses_amplitude_and_absolute_first_difference(self):
        expected = [math.sqrt(11.5), 0.5, 4.5, math.sqrt(12.5), 8.1, 3.0]
        np.testing.assert_allclose(extract_g2([-3, -1, 2, 6], self.schema), expected,
                                   rtol=0, atol=2e-14)

    def test_std_is_population_ddof_zero_and_diff_keeps_two_samples(self):
        features = extract_g2([0, 2], self.schema)
        self.assertEqual(features[0], 1.0)
        self.assertNotEqual(features[0], math.sqrt(2))
        self.assertEqual(features[5], 2.0)

    def test_linear_quantiles_and_q05_q95_are_not_endpoint_range(self):
        # Two samples: q25=.5, q75=1.5, q05=.1, q95=1.9.
        features = extract_g2([0, 2], self.schema)
        self.assertEqual(features[2], 1.0)
        self.assertAlmostEqual(features[4], 1.8, places=14)
        self.assertNotEqual(features[4], 2.0)
        # q75=2.5 and q95=8.5 differ from nearest/higher/lower quantiles.
        features = extract_g2([0, 0, 0, 10], self.schema)
        self.assertEqual(features[2], 2.5)
        self.assertAlmostEqual(features[4], 8.5, places=14)

    def test_mean_absolute_difference_preserves_sample_order(self):
        first = extract_g2([0, 1, 4, 9], self.schema)
        reordered = extract_g2([0, 9, 1, 4], self.schema)
        np.testing.assert_array_equal(first[:5], reordered[:5])
        self.assertEqual(first[5], 3.0)
        self.assertAlmostEqual(reordered[5], 20 / 3, places=14)

    def test_float64_calculation_accepts_float32_and_integer_values(self):
        expected = [math.sqrt(1.25), 2.5, 1.5, math.sqrt(7.5), 2.7, 1.0]
        for dtype in (np.float32, np.int16):
            with self.subTest(dtype=dtype):
                result = extract_g2(np.array([1, 2, 3, 4], dtype=dtype), self.schema)
                self.assertEqual(result.dtype, np.dtype("float64"))
                np.testing.assert_allclose(result, expected, rtol=0, atol=2e-14)

    def test_constant_and_scaled_windows_are_not_normalized(self):
        np.testing.assert_array_equal(extract_g2([-2, -2, -2], self.schema),
                                      [0, -2, 0, 2, 0, 0])
        values = np.array([-3.0, -1.0, 2.0, 6.0])
        np.testing.assert_allclose(extract_g2(values * 3, self.schema),
                                   extract_g2(values, self.schema) * 3, rtol=0, atol=2e-14)
        np.testing.assert_array_equal(extract_g2([8, 8, 8], self.schema),
                                      [0, 8, 0, 8, 0, 0])

    def test_extraction_is_deterministic_stateless_and_preserves_input(self):
        values = np.array([-3.0, -1.0, 2.0, 6.0])
        original = values.copy()
        first = extract_g2(values, self.schema)
        extract_g2([100, -50, 30], self.schema)
        np.testing.assert_array_equal(extract_g2(values, self.schema), first)
        np.testing.assert_array_equal(extract_g2(values), first)
        np.testing.assert_array_equal(values, original)

    def test_non_finite_samples_are_rejected_without_imputation(self):
        for invalid in (np.nan, np.inf, -np.inf):
            values = np.array([1.0, invalid, 2.0])
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                extract_g2(values, self.schema)
            self.assertEqual(len(values), 3)
            self.assertFalse(np.isfinite(values[1]))

    def test_short_non_vector_and_non_real_inputs_are_rejected(self):
        invalid_inputs = ([], [1], np.array(3.0), [[1, 2]], [[1], [2]],
                          [1 + 2j, 3], ["1", "2"], [None, 1],
                          np.ma.array([1, 2], mask=[False, True]))
        for values in invalid_inputs:
            with self.subTest(values=repr(values)), self.assertRaises(ValueError):
                extract_g2(values, self.schema)

    def test_finite_samples_that_overflow_are_rejected_without_rescaling(self):
        with self.assertRaises(ValueError):
            extract_g2([1e308, 1e308], self.schema)

    def test_schema_tampering_is_rejected_by_reference_and_extraction(self):
        changed = copy.deepcopy(self.schema)
        changed["config_hash"] = "0" * 64
        for action in (lambda: schema_ref(changed), lambda: extract_g2([0, 1], changed)):
            with self.assertRaises(ValueError):
                action()
        changed = copy.deepcopy(self.schema)
        changed["definitions"]["std"]["ddof"] = 1
        with self.assertRaises(ValueError):
            schema_ref(changed)

    def test_rehashed_order_formula_and_semantics_changes_are_still_rejected(self):
        mutations = (
            lambda value: value["feature_order"].reverse(),
            lambda value: value["feature_order"].append("rr_mean"),
            lambda value: value["definitions"]["std"].update(ddof=1),
            lambda value: value["definitions"]["iqr"].update(quantile_method="nearest"),
            lambda value: value["definitions"]["robust_range"].update(q05=0.0),
            lambda value: value["semantics"].update(qrs_detection=True),
            lambda value: value["semantics"].update(uses_labels=True),
            lambda value: value["semantics"].update(window_normalization="zscore"),
        )
        for mutation in mutations:
            changed = copy.deepcopy(self.schema)
            mutation(changed)
            changed["config_hash"] = independent_hash(changed)
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                extract_g2([0, 1], changed)

    def test_load_schema_rejects_rehashed_implementation_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "schema.json"
            for field, value in (("sha256", "0" * 64), ("path", "unexpected.py")):
                changed = copy.deepcopy(self.schema)
                changed["implementation"][field] = value
                changed["config_hash"] = independent_hash(changed)
                path.write_text(json.dumps(changed), encoding="utf-8")
                with self.subTest(field=field), self.assertRaises(ValueError):
                    load_schema(path)

    def test_schema_explicitly_excludes_rr_qrs_labels_and_context(self):
        semantics = self.schema["semantics"]
        for name in ("rr_features", "qrs_detection", "uses_labels", "stateful"):
            self.assertIs(semantics[name], False)
        self.assertEqual(semantics["outside_window_samples"], 0)
        self.assertIsNone(semantics["fit_artifact_ref"])
        self.assertEqual(set(self.schema["definitions"]), set(self.schema["feature_order"]))


if __name__ == "__main__":
    unittest.main()
