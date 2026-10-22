"""#138 training and strict checkpoints, separate from historical producers.

No data access, ledger mutation or model execution occurs on import. Production
callers must authorize development access before supplying arrays. Explicit CPU
fixtures exercise a single epoch with at most two fabricated windows per split.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import io
import math
from pathlib import Path
import pickle
import re
import time

import numpy as np
import torch

from andreotti_model import WINDOW_SAMPLES, build_model, prepare_windows
from evaluation_guards import digest_json, sha256_file
from fcn_experiment import EarlyStopping, peak_rss, write_bytes, write_json
from fcn_model import (OPTIMIZER_PARAMETERS, RELOAD_ATOL, RELOAD_RTOL,
                       class_weights, predict_from_logits, weighted_cross_entropy)
from operational_evaluation import evaluate_windows
from sequence_training import require_finite_tensors


FAMILY = "Andreotti_ResNet"
CHECKPOINT_SCHEMA = "rhythm_andreotti_checkpoint/1.0.0"
PREPARATION_SCHEMA = "rhythm_andreotti_preparation/1.0.0"
FIT_SCHEMA = "rhythm_andreotti_fit_telemetry/1.0.0"
SHA = re.compile(r"[0-9a-f]{64}")


class PreparationError(RuntimeError):
    """A support gate failed; its complete preparation evidence is retained."""

    def __init__(self, message, manifest):
        super().__init__(message)
        self.manifest = deepcopy(manifest)


def _hash(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _identities(config, implementation):
    from andreotti_preregistration import validate_config
    validate_config(config)
    if (not isinstance(implementation, dict) or set(implementation) != {"sha256", "files"}
            or not _hash(implementation["sha256"])
            or not isinstance(implementation["files"], dict) or not implementation["files"]
            or any(not isinstance(name, str) or not name.strip() or not _hash(value)
                   for name, value in implementation["files"].items())
            or digest_json(implementation["files"]) != implementation["sha256"]):
        raise ValueError("Exact implementation manifest required.")


def _device(device, fixture):
    if type(fixture) is not bool:
        raise ValueError("Fixture flag must be an explicit boolean.")
    if fixture and str(device) != "cpu":
        raise PermissionError("Fabricated engineering fixtures are CPU only.")
    if not fixture and str(device) != "cuda:0":
        raise PermissionError("Formal execution has no CPU fallback.")


def _rows(rows, size, split):
    if (not isinstance(rows, list) or len(rows) != size or not rows
            or any(not isinstance(row, dict)
                   or not isinstance(row.get("window_id"), str) or not row["window_id"].strip()
                   or not isinstance(row.get("group_id"), str) or not row["group_id"].strip()
                   or type(row.get("target_class")) is not int or row["target_class"] not in (0, 1)
                   or ("split" in row and row["split"] != split) for row in rows)):
        raise ValueError("Rows must identify the complete, aligned development population.")
    if len({row["window_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate window IDs.")


def validate_effective_support(rows, mask, split, *, fixture=False):
    """Check the prespecified AFIB support gate; never replace lost subjects."""
    if type(fixture) is not bool or split not in ("train", "validation"):
        raise ValueError("Explicit development split and fixture flag required.")
    mask = np.asarray(mask)
    if mask.dtype != np.bool_ or mask.ndim != 1:
        raise ValueError("Availability mask must be one-dimensional boolean.")
    _rows(rows, len(mask), split)
    selected = [row for row, valid in zip(rows, mask) if valid]
    by_class = Counter(row["target_class"] for row in selected)
    afib = Counter(row["group_id"] for row in selected if row["target_class"] == 1)
    if not fixture:
        minimum = 3 if split == "train" else 2
        if set(by_class) != {0, 1} or len(afib) < minimum or any(n < 2 for n in afib.values()):
            raise RuntimeError("BLOCKED_EFFECTIVE_SUPPORT_" + split.upper())
    if split == "train" and set(by_class) != {0, 1}:
        raise RuntimeError("BLOCKED_EFFECTIVE_TRAIN_CLASS_MISSING")
    return {"windows": len(selected),
            "by_class": {str(label): by_class[label] for label in (0, 1)},
            "afib_windows_by_group": dict(sorted(afib.items())),
            "support_gate": "RELAXED_ARTIFICIAL_FIXTURE" if fixture else "PASS"}


def prepare_development(train_raw, train_rows, validation_raw, validation_rows, *, fixture=False):
    """Prepare method-specific masks before fit, retaining every original ID."""
    if type(fixture) is not bool:
        raise ValueError("Explicit fixture flag required.")
    prepared = {}
    manifest = {"schema": PREPARATION_SCHEMA, "family": FAMILY, "fixture": fixture,
                "method": "window_zscore_float64_ddof0_to_float32",
                "training_policy": "record_exclusions_fit_valid_effective_train_only",
                "validation_policy": "all_original_ids_unavailable_with_reason",
                "partitions": {}}
    for split, raw, rows in (("train", train_raw, train_rows),
                             ("validation", validation_raw, validation_rows)):
        values, mask, reasons = prepare_windows(raw)
        _rows(rows, len(mask), split)
        effective = [row for row, valid in zip(rows, mask) if valid]
        manifest["partitions"][split] = {
            "original_rows_sha256": digest_json(rows), "original_windows": len(rows),
            "original_window_ids": [row["window_id"] for row in rows],
            "effective_rows_sha256": digest_json(effective),
            "effective_windows": len(effective),
            "effective_by_class": {str(label): sum(row["target_class"] == label for row in effective)
                                   for label in (0, 1)},
            "effective_support": {"support_gate": "NOT_VERIFIED"},
            "valid_mask": mask.tolist(), "reasons": reasons,
            "excluded": [{"window_id": row["window_id"], "group_id": row["group_id"],
                          "target_class": row["target_class"], "reason": reason}
                         for row, valid, reason in zip(rows, mask, reasons) if not valid],
        }
        prepared[split] = {"values": values, "mask": mask, "reasons": reasons}
    if ({row["window_id"] for row in train_rows} & {row["window_id"] for row in validation_rows}
            or {row["group_id"] for row in train_rows} & {row["group_id"] for row in validation_rows}):
        raise ValueError("Training and validation IDs/subjects overlap.")
    failures = []
    for split, rows in (("train", train_rows), ("validation", validation_rows)):
        try:
            support = validate_effective_support(rows, prepared[split]["mask"], split, fixture=fixture)
        except RuntimeError as error:
            failures.append(str(error))
            support = {"support_gate": "BLOCKED", "reason": str(error)}
        manifest["partitions"][split]["effective_support"] = support
    if failures:
        manifest["effective_train_class_weights"] = None
        manifest["support_gate_failures"] = failures
        raise PreparationError("; ".join(failures), manifest)
    labels = np.asarray([row["target_class"] for row in train_rows], dtype=np.int64)
    prepared["labels"] = labels[prepared["train"]["mask"]]
    prepared["class_weights"] = class_weights(prepared["labels"])
    manifest["effective_train_class_weights"] = prepared["class_weights"].tolist()
    prepared["manifest"] = manifest
    return prepared


def evaluate(rows, predictions, scores, identity, family=FAMILY, *, reasons=None):
    ids = [row["window_id"] for row in rows]
    return evaluate_windows(
        authorized_ids=ids, window_ids=ids, predicted_ids=ids,
        y_true=[row["target_class"] for row in rows],
        group_ids=[row["group_id"] for row in rows], y_pred=predictions,
        scores=scores, unavailable_reasons=reasons,
        score_metadata={"kind": "probability", "calibrated": False,
                        "source": family + "_softmax_AFIB"},
        identity=identity, expected_identity=identity,
    )


def infer_batches(model, raw_windows, batch, device, guard=None, *, fixture=False):
    """Apply window-local preparation and restore all unavailable positions."""
    _device(device, fixture)
    if type(batch) is not int or batch < 1:
        raise ValueError("Positive integer batch required.")
    prepared, mask, reasons = prepare_windows(raw_windows)
    if fixture and (len(mask) > 2 or batch > 2):
        raise ValueError("Full-topology fixtures are limited to two windows.")
    predictions = ["unavailable"] * len(mask)
    scores = [None] * len(mask)
    positions = np.flatnonzero(mask)
    model.eval()
    with torch.inference_mode():
        for start in range(0, len(prepared), batch):
            if guard:
                guard.check()
            logits = model(torch.from_numpy(prepared[start:start + batch]).to(device))
            predicted, probability = predict_from_logits(logits)
            for position, value, score in zip(positions[start:start + batch],
                                               predicted.cpu().tolist(), probability[:, 1].cpu().tolist()):
                predictions[int(position)] = value
                scores[int(position)] = score
            if guard:
                guard.check()
    return predictions, scores, reasons


def compare_reload(predictions, scores, reasons, saved):
    """Compare masks and classes exactly, then numeric scores at fixed tolerances."""
    if predictions != saved["predictions"] or reasons != saved["reasons"]:
        raise ValueError("Reload changed classes or unavailable reasons.")
    before = saved["scores"]
    if len(scores) != len(predictions) or len(before) != len(predictions):
        raise ValueError("Reload scores are not aligned.")
    available, original = [], []
    for predicted, score, prior in zip(predictions, scores, before):
        if predicted == "unavailable":
            if score is not None or prior is not None:
                raise ValueError("Unavailable predictions cannot carry a score.")
        else:
            if (type(score) not in (int, float) or type(prior) not in (int, float)
                    or not math.isfinite(score) or not math.isfinite(prior)
                    or not 0 <= score <= 1 or not 0 <= prior <= 1):
                raise ValueError("Invalid AFIB score in reload.")
            available.append(score)
            original.append(prior)
    if not np.allclose(available, original, atol=RELOAD_ATOL, rtol=RELOAD_RTOL):
        raise ValueError("Reload changed available AFIB scores.")
    return max((abs(a - b) for a, b in zip(available, original)), default=0.0)


def checkpoint_bytes(model, config, implementation, weights, epoch, train_rows_sha256, *,
                     effective_train_rows_sha256, preparation_sha256, fixture=False):
    _identities(config, implementation)
    if (type(fixture) is not bool or type(epoch) is not int
            or not 1 <= epoch <= config["training"]["max_epochs"]
            or any(not _hash(value) for value in (train_rows_sha256,
                                                  effective_train_rows_sha256, preparation_sha256))):
        raise ValueError("Checkpoint epoch and population/preparation identities required.")
    weights = np.asarray(weights)
    if (weights.dtype.kind not in "fi" or weights.shape != (2,)
            or not np.isfinite(weights).all() or np.any(weights <= 0)):
        raise ValueError("Finite positive training class weights required.")
    require_finite_tensors(model.state_dict().values(), "Nonfinite model state.")
    payload = {"schema": CHECKPOINT_SCHEMA, "family": FAMILY,
               "config_hash": config["config_hash"], "implementation_hash": implementation["sha256"],
               "implementation_files": dict(implementation["files"]),
               "architecture": deepcopy(config["architecture"]), "window_samples": WINDOW_SAMPLES,
               "fixture": fixture, "epoch": epoch, "class_weights": weights.astype(np.float32).tolist(),
               "train_rows_sha256": train_rows_sha256,
               "effective_train_rows_sha256": effective_train_rows_sha256,
               "preparation_sha256": preparation_sha256,
               "state_dict": {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}}
    buffer = io.BytesIO()
    torch.save(payload, buffer)
    return buffer.getvalue()


def load_checkpoint(path, config, implementation, *, fixture=False, expected_epoch=None,
                    expected_weights=None, train_rows_sha256=None,
                    effective_train_rows_sha256=None, preparation_sha256=None):
    """CPU, weights-only loading; no fitting, identity repair or fallback state."""
    _identities(config, implementation)
    if type(fixture) is not bool:
        raise ValueError("Explicit fixture flag required.")
    path = Path(path)
    if path.absolute() != path.resolve():
        raise PermissionError("Checkpoint aliases are not allowed.")
    try:
        payload = torch.load(path, map_location="cpu", weights_only=True)
    except (OSError, RuntimeError, ValueError, EOFError, TypeError, pickle.UnpicklingError) as error:
        raise ValueError("Unreadable checkpoint; no automatic retraining.") from error
    exact = {"schema": CHECKPOINT_SCHEMA, "family": FAMILY,
             "config_hash": config["config_hash"], "implementation_hash": implementation["sha256"],
             "implementation_files": implementation["files"], "architecture": config["architecture"],
             "window_samples": WINDOW_SAMPLES, "fixture": fixture}
    keys = set(exact) | {"epoch", "class_weights", "state_dict", "train_rows_sha256",
                         "effective_train_rows_sha256", "preparation_sha256"}
    if (not isinstance(payload, dict) or set(payload) != keys
            or type(payload["fixture"]) is not bool
            or any(payload[key] != value for key, value in exact.items())):
        raise ValueError("Checkpoint schema, recipe, producer or fixture marker mismatch.")
    if (type(payload["epoch"]) is not int or not 1 <= payload["epoch"] <= config["training"]["max_epochs"]
            or (expected_epoch is not None and payload["epoch"] != expected_epoch)):
        raise ValueError("Checkpoint epoch mismatch.")
    for key, expected in (("train_rows_sha256", train_rows_sha256),
                          ("effective_train_rows_sha256", effective_train_rows_sha256),
                          ("preparation_sha256", preparation_sha256)):
        if not _hash(payload[key]) or (expected is not None and payload[key] != expected):
            raise ValueError("Checkpoint population or preparation mismatch.")
    weights = payload["class_weights"]
    if (not isinstance(weights, list) or len(weights) != 2
            or any(type(value) not in (int, float) or not math.isfinite(value) or value <= 0 for value in weights)
            or (expected_weights is not None
                and weights != np.asarray(expected_weights, dtype=np.float32).tolist())):
        raise ValueError("Checkpoint class weights mismatch.")
    state = payload["state_dict"]
    if not isinstance(state, dict) or not state or any(not isinstance(value, torch.Tensor) for value in state.values()):
        raise ValueError("Invalid checkpoint state dictionary.")
    require_finite_tensors(state.values(), "Nonfinite checkpoint state.")
    model = build_model(config)
    expected = model.state_dict()
    if (set(state) != set(expected)
            or any(state[key].shape != value.shape or state[key].dtype != value.dtype
                   for key, value in expected.items())):
        raise ValueError("Checkpoint tensor keys, shapes or dtypes mismatch.")
    try:
        model.load_state_dict(state, strict=True)
    except (RuntimeError, TypeError) as error:
        raise ValueError("Checkpoint does not match the architecture.") from error
    model.eval()
    return model, payload


def train_epochs(model, optimizer, x, y, validation_x, validation_rows, config,
                 implementation, identity, directory, *, device, guard, train_rows,
                 train_rows_sha256, fixture=False, maximum_epochs=None, checkpoint_directory=None):
    """One authorized fit, or one small artificial epoch; no ledger interaction.

    Fit telemetry is durably written before returning to reload or benchmarks.
    Its wall boundary is the epoch loop, including validation/selection; loading,
    initial preparation, model construction and the later benchmark are separate.
    """
    _device(device, fixture)
    _identities(config, implementation)
    training = config["training"]
    epochs = training["max_epochs"] if maximum_epochs is None else maximum_epochs
    if (type(epochs) is not int or not 1 <= epochs <= training["max_epochs"]
            or (fixture and (epochs != 1 or len(x) > 2 or len(validation_x) > 2))
            or (not fixture and epochs != training["max_epochs"])):
        raise ValueError("Epoch/window budget differs from recipe or CPU fixture cap.")
    if optimizer.defaults != OPTIMIZER_PARAMETERS:
        raise ValueError("Optimizer differs from the frozen Adam recipe.")
    if train_rows_sha256 != digest_json(train_rows):
        raise ValueError("Training population hash mismatch.")
    labels = np.asarray(y)
    if (labels.dtype.kind not in "iu" or labels.ndim != 1
            or labels.tolist() != [row["target_class"] for row in train_rows]):
        raise ValueError("Training labels differ from the authorized row order.")
    directory = Path(directory)
    checkpoint_directory = Path(checkpoint_directory or directory)
    before_preparation = time.perf_counter()
    try:
        prepared = prepare_development(x, train_rows, validation_x, validation_rows, fixture=fixture)
    except PreparationError as error:
        write_json(directory / "preparation.json", error.manifest)
        write_json(directory / "preparation_failure.json", {
            "state": "BLOCKED_BEFORE_FIT", "reason": str(error), "fixture": fixture,
            "config_hash": config["config_hash"], "implementation_hash": implementation["sha256"],
            "preparation_sha256": sha256_file(directory / "preparation.json")})
        raise
    preparation_seconds = time.perf_counter() - before_preparation
    write_json(directory / "preparation.json", prepared["manifest"])
    preparation_sha = sha256_file(directory / "preparation.json")
    effective_sha = prepared["manifest"]["partitions"]["train"]["effective_rows_sha256"]
    values, labels, weights = prepared["train"]["values"], prepared["labels"], prepared["class_weights"]
    batch = min(2, training["batch_size"]) if fixture else training["batch_size"]
    selector = EarlyStopping(training["patience"])
    rng = np.random.default_rng(training["seed"])
    curve, phase = [], {"training_seconds": 0.0, "validation_seconds": 0.0, "selection_seconds": 0.0}
    sync = torch.cuda.synchronize if str(device).startswith("cuda") else lambda: None
    sync()
    fit_start = time.perf_counter()
    stop = False
    for epoch in range(1, epochs + 1):
        model.train()
        order = rng.permutation(len(labels))
        numerator = denominator = 0.0
        sync()
        start = time.perf_counter()
        for position in range(0, len(labels), batch):
            guard.check()
            indices = order[position:position + batch]
            targets = torch.as_tensor(labels[indices], dtype=torch.int64, device=device)
            optimizer.zero_grad(set_to_none=True)
            loss = weighted_cross_entropy(model(torch.from_numpy(values[indices]).to(device)), targets, weights)
            if not torch.isfinite(loss):
                raise FloatingPointError("Nonfinite loss.")
            loss.backward()
            require_finite_tensors((parameter.grad for parameter in model.parameters() if parameter.grad is not None),
                                   "Nonfinite training gradients.")
            optimizer.step()
            require_finite_tensors(model.state_dict().values(), "Nonfinite updated model state.")
            total_weight = float(weights[labels[indices]].sum())
            numerator += float(loss.detach().cpu()) * total_weight
            denominator += total_weight
            guard.check()
        sync()
        phase["training_seconds"] += time.perf_counter() - start
        start = time.perf_counter()
        predictions, scores, reasons = infer_batches(model, validation_x, batch, device, guard, fixture=fixture)
        metrics = evaluate(validation_rows, predictions, scores, identity, reasons=reasons)
        sync()
        phase["validation_seconds"] += time.perf_counter() - start
        start = time.perf_counter()
        improved, stop = selector.update(epoch, metrics["macro_f1"])
        if improved:
            write_bytes(checkpoint_directory / "checkpoint.pt", checkpoint_bytes(
                model, config, implementation, weights, epoch, train_rows_sha256,
                effective_train_rows_sha256=effective_sha, preparation_sha256=preparation_sha,
                fixture=fixture), replace=True)
            write_json(directory / "selected_predictions.json", {
                "ids": [row["window_id"] for row in validation_rows], "predictions": predictions,
                "scores": scores, "reasons": reasons, "metrics": metrics,
                "preparation_sha256": preparation_sha}, replace=True)
        phase["selection_seconds"] += time.perf_counter() - start
        curve.append({"epoch": epoch, "train_weighted_loss": numerator / denominator,
                      "validation_macro_f1": metrics["macro_f1"],
                      "validation_confusion": metrics["confusion_matrix"],
                      "improved": improved, "patience_counter": selector.bad})
        write_json(directory / "curve.json", curve, replace=True)
        guard.check()
        if stop:
            break
    sync()
    fit_seconds = time.perf_counter() - fit_start
    summary = {"best_epoch": selector.best_epoch, "best_macro_f1": selector.best, "epochs": len(curve),
               "stop_reason": "patience_8" if stop else "max_epochs", "phase_times": phase,
               "class_weights": weights.tolist(), "fit_wall_seconds": fit_seconds,
               "preparation_seconds_before_fit": preparation_seconds,
               "train_rows_sha256": train_rows_sha256, "effective_train_rows_sha256": effective_sha,
               "preparation_sha256": preparation_sha,
               "effective_train_windows": len(labels), "original_train_windows": len(train_rows)}
    telemetry = {"schema": FIT_SCHEMA, "state": "FIT_FINISHED_NOT_CAMPAIGN_COMPLETED", "fixture": fixture,
                 "family": FAMILY, "config_hash": config["config_hash"],
                 "implementation_hash": implementation["sha256"], **summary,
                 "boundary": "epoch_loop_including_training_validation_selection_before_reload_and_costs",
                 "peak_rss_bytes": peak_rss(),
                 "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated() if not fixture else None,
                 "peak_cuda_reserved_bytes": torch.cuda.max_memory_reserved() if not fixture else None,
                 "cost_status": "NOT_MEASURED",
                 "checkpoint_sha256": sha256_file(checkpoint_directory / "checkpoint.pt"),
                 "selected_predictions_sha256": sha256_file(directory / "selected_predictions.json"),
                 "curve_sha256": sha256_file(directory / "curve.json")}
    write_json(directory / "fit_telemetry.json", telemetry)
    return summary
