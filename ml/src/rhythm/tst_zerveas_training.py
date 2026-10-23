"""#137 trainer and strict checkpoints; no campaign or data access on import.

The runner owns recipe/gate/GO validation before supplying authorized arrays.
Short fabricated fixtures are explicit and CPU-only. No training is resumed.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import contextmanager
import io
import math
from pathlib import Path
import pickle
import re
import time

import numpy as np
import torch
from torch.nn import functional as F

from evaluation_guards import digest_json, sha256_file
from fcn_experiment import EarlyStopping, write_bytes, write_json
from fcn_model import class_weights, predict_from_logits
from operational_evaluation import evaluate_windows
from tst_zerveas_model import TSTZerveas, architecture_spec


FAMILY = "TST_Zerveas"
CHECKPOINT_SCHEMA = "rhythm_tst_checkpoint/1.0.0"
FIT_SCHEMA = "rhythm_tst_fit_telemetry/1.0.0"
RELOAD_ATOL, RELOAD_RTOL = 1e-6, 0.0
PREPARATION_SCHEMA = "rhythm_tst_preparation/1.0.0"
SHA = re.compile(r"[0-9a-f]{64}")


def _sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _identities(config, implementation):
    from tst_zerveas_preregistration import validate_config
    validate_config(config)
    if (config.get("family") != FAMILY or not _sha(config.get("config_hash"))
            or config.get("architecture") != architecture_spec()
            or not isinstance(implementation, dict)
            or set(implementation) != {"sha256", "files"}
            or not _sha(implementation["sha256"])
            or not isinstance(implementation["files"], dict)
            or not implementation["files"]
            or any(not isinstance(name, str) or not name.strip() or not _sha(value)
                   for name, value in implementation["files"].items())
            or digest_json(implementation["files"]) != implementation["sha256"]):
        raise ValueError("Exact TST architecture, recipe and implementation identities required.")


def _device(device, fixture):
    if type(fixture) is not bool:
        raise ValueError("Explicit fixture boolean required.")
    if fixture and str(device) != "cpu":
        raise PermissionError("Engineering fixtures are CPU only.")
    if not fixture and str(device) != "cuda:0":
        raise PermissionError("Scientific execution has no CPU fallback.")


def prepare_windows(values, *, fixture=False, window_samples=3600):
    """Identity conversion only; invalid rows remain unavailable, never imputed."""
    if type(fixture) is not bool or type(window_samples) is not int:
        raise ValueError("Explicit preparation dimensions required.")
    if ((fixture and not 2 <= window_samples <= 64)
            or (not fixture and window_samples != 3600)):
        raise ValueError("Short dimensions are exclusively CPU engineering fixtures.")
    raw = np.asarray(values)
    if (raw.ndim != 3 or raw.shape[0] < 1 or raw.shape[1:] != (window_samples, 1)
            or raw.dtype.kind not in "fiu" or (fixture and len(raw) > 32)):
        raise ValueError("Amplitude-only numeric (B,L,1) windows required.")
    with np.errstate(over="ignore", invalid="ignore"):
        result = np.ascontiguousarray(raw, dtype=np.float32)
    valid = np.isfinite(result).all(axis=(1, 2))
    reasons = [None if finite else "invalid_data" for finite in valid]
    return result, valid, reasons


def require_finite_tensors(values, message):
    """One reduction per actual device, not one host synchronization per tensor."""
    groups = defaultdict(list)
    for value in values:
        if not isinstance(value, torch.Tensor) or value.device.type not in ("cpu", "cuda"):
            raise TypeError("Finite checks require CPU/CUDA tensors.")
        groups[value.device].append(value.detach())
    for tensors in groups.values():
        if not torch.stack([torch.isfinite(value).all() for value in tensors]).all():
            raise FloatingPointError(message)


class PreparationError(RuntimeError):
    def __init__(self, message, manifest):
        super().__init__(message)
        self.manifest = manifest


def _rows(rows, size, split):
    if (not isinstance(rows, list) or not rows or len(rows) != size
            or any(not isinstance(row, dict) or not isinstance(row.get("window_id"), str)
                   or not row["window_id"].strip() or not isinstance(row.get("group_id"), str)
                   or not row["group_id"].strip() or type(row.get("target_class")) is not int
                   or row["target_class"] not in (0, 1)
                   or ("split" in row and row["split"] != split) for row in rows)
            or len({row["window_id"] for row in rows}) != size):
        raise ValueError("Unique, aligned development rows required.")


def validate_effective_support(rows, mask, split, *, fixture=False):
    if type(fixture) is not bool or split not in ("train", "validation"):
        raise ValueError("Explicit fixture/development split required.")
    mask = np.asarray(mask)
    if mask.dtype != np.bool_ or mask.ndim != 1:
        raise ValueError("Boolean availability mask required.")
    _rows(rows, len(mask), split)
    effective = [row for row, valid in zip(rows, mask) if valid]
    counts = Counter(row["target_class"] for row in effective)
    afib = Counter(row["group_id"] for row in effective if row["target_class"] == 1)
    minimum = 3 if split == "train" else 2
    if ((split == "train" and set(counts) != {0, 1})
            or (not fixture and (set(counts) != {0, 1} or len(afib) < minimum
                                 or any(number < 2 for number in afib.values())))):
        raise RuntimeError("BLOCKED_EFFECTIVE_SUPPORT_" + split.upper())
    return {"windows": len(effective), "by_class": {str(k): counts[k] for k in (0, 1)},
            "afib_windows_by_group": dict(sorted(afib.items())),
            "support_gate": "RELAXED_ARTIFICIAL_FIXTURE" if fixture else "PASS"}


def prepare_development(train_raw, train_rows, validation_raw, validation_rows, *, fixture=False,
                        window_samples=3600):
    prepared = {}
    manifest = {"schema": PREPARATION_SCHEMA, "family": FAMILY, "fixture": fixture,
        "method": "identity_float32_no_external_normalization",
        "training_policy": "record_exclusions_fit_valid_effective_train_only",
        "validation_policy": "all_original_ids_unavailable_with_reason", "partitions": {}}
    for split, raw, rows in (("train", train_raw, train_rows), ("validation", validation_raw, validation_rows)):
        values, mask, reasons = prepare_windows(raw, fixture=fixture, window_samples=window_samples)
        _rows(rows, len(mask), split)
        effective = [row for row, valid in zip(rows, mask) if valid]
        manifest["partitions"][split] = {"original_rows_sha256": digest_json(rows),
            "original_windows": len(rows), "original_window_ids": [row["window_id"] for row in rows],
            "effective_rows_sha256": digest_json(effective), "effective_windows": len(effective),
            "effective_by_class": {str(k): sum(row["target_class"] == k for row in effective) for k in (0, 1)},
            "valid_mask": mask.tolist(), "reasons": reasons,
            "effective_support": {"support_gate": "NOT_VERIFIED"},
            "excluded": [{"window_id": row["window_id"], "group_id": row["group_id"],
                          "target_class": row["target_class"], "reason": reason}
                         for row, valid, reason in zip(rows, mask, reasons) if not valid]}
        prepared[split] = {"values": values, "mask": mask, "reasons": reasons}
    if ({r["window_id"] for r in train_rows} & {r["window_id"] for r in validation_rows}
            or {r["group_id"] for r in train_rows} & {r["group_id"] for r in validation_rows}):
        raise ValueError("Development IDs/subjects overlap.")
    failures = []
    for split, rows in (("train", train_rows), ("validation", validation_rows)):
        try:
            support = validate_effective_support(rows, prepared[split]["mask"], split, fixture=fixture)
        except RuntimeError as error:
            failures.append(str(error))
            support = {"support_gate": "BLOCKED", "reason": str(error)}
        manifest["partitions"][split]["effective_support"] = support
    if failures:
        manifest["support_gate_failures"] = failures
        manifest["effective_train_class_weights"] = None
        raise PreparationError("; ".join(failures), manifest)
    labels = np.asarray([row["target_class"] for row in train_rows], dtype=np.int64)
    prepared["labels"] = labels[prepared["train"]["mask"]]
    prepared["class_weights"] = class_weights(prepared["labels"])
    manifest["effective_train_class_weights"] = prepared["class_weights"].tolist()
    prepared["manifest"] = manifest
    return prepared


def make_optimizer(model, config):
    """Construct the explicit candidate AdamW recipe; this is not an approval."""
    t = config["training"]
    if (t.get("optimizer") != "AdamW" or t.get("learning_rate") != .001
            or list(t.get("betas", ())) != [.9, .999] or t.get("epsilon") != 1e-8
            or t.get("weight_decay") != 0 or t.get("foreach") is not False
            or t.get("fused") is not False or t.get("zero_grad_set_to_none") is not True):
        raise ValueError("Optimizer differs from the explicit pending TST candidate.")
    return torch.optim.AdamW(model.parameters(), lr=t["learning_rate"], betas=tuple(t["betas"]),
        eps=t["epsilon"], weight_decay=t["weight_decay"], foreach=False, fused=False,
        amsgrad=False, maximize=False, capturable=False, differentiable=False)


def weighted_cross_entropy(logits, targets, weights):
    """Candidate sample mean of w_y*CE, preserving balancing with batch one.

    Unlike PyTorch's weighted-mean reduction (which divides by sum(w_y)),
    this proposed objective does not cancel the class weight in a singleton.
    The train-balanced weights have mean one over the effective training set.
    """
    if (not isinstance(logits, torch.Tensor) or logits.ndim != 2
            or logits.shape[0] < 1 or logits.shape[1] != 2
            or logits.dtype != torch.float32 or not torch.isfinite(logits).all()):
        raise ValueError("Finite binary float32 logits required.")
    if (not isinstance(targets, torch.Tensor) or targets.dtype != torch.int64
            or targets.shape != (logits.shape[0],) or targets.device != logits.device
            or not torch.all((targets == 0) | (targets == 1))):
        raise ValueError("Aligned int64 binary targets required.")
    weights = torch.as_tensor(weights, dtype=torch.float32, device=logits.device)
    if weights.shape != (2,) or not torch.isfinite(weights).all() or not torch.all(weights > 0):
        raise ValueError("Finite positive effective-train class weights required.")
    return (F.cross_entropy(logits, targets, reduction="none", label_smoothing=0.) * weights[targets]).mean()


def evaluate(rows, predictions, scores, identity, reasons=None):
    ids = [row["window_id"] for row in rows]
    return evaluate_windows(authorized_ids=ids, window_ids=ids, predicted_ids=ids,
        y_true=[row["target_class"] for row in rows], group_ids=[row["group_id"] for row in rows],
        y_pred=predictions, scores=scores, unavailable_reasons=reasons,
        score_metadata={"kind": "probability", "calibrated": False,
                        "source": "TST_Zerveas_softmax_AFIB"},
        identity=identity, expected_identity=identity)


def infer_batches(model, windows, batch, device, guard=None, *, fixture=False):
    _device(device, fixture)
    if type(batch) is not int or batch != 1:
        raise ValueError("The proposed TST candidate uses batch 1 without fallback.")
    if model.cpu_fixture != fixture:
        raise ValueError("Model profile differs from explicit fixture mode.")
    x, valid, reasons = prepare_windows(windows, fixture=fixture, window_samples=model.window_samples)
    predictions, scores = ["unavailable"] * len(x), [None] * len(x)
    model.eval()
    with torch.inference_mode():
        for index in np.flatnonzero(valid):
            if guard:
                guard.check()
            logits = model(torch.from_numpy(x[index:index + 1]).to(device))
            predicted, probabilities = predict_from_logits(logits)
            predictions[index] = int(predicted.cpu().item())
            scores[index] = float(probabilities[0, 1].cpu().item())
            if guard:
                guard.check()
    return predictions, scores, reasons


def checkpoint_bytes(model, config, implementation, weights, epoch,
                     train_rows_sha256, *, fixture=False,
                     effective_train_rows_sha256=None, preparation_sha256=None):
    _identities(config, implementation)
    if (type(fixture) is not bool or model.cpu_fixture != fixture
            or not _sha(train_rows_sha256) or type(epoch) is not int or not 1 <= epoch <= 60):
        raise ValueError("Checkpoint profile/epoch/train identity mismatch.")
    if not _sha(effective_train_rows_sha256) or not _sha(preparation_sha256):
        raise ValueError("Effective train and preparation identities required.")
    weights = np.asarray(weights, dtype=np.float32)
    if weights.shape != (2,) or not np.isfinite(weights).all() or np.any(weights <= 0):
        raise ValueError("Finite positive train-only class weights required.")
    require_finite_tensors(model.state_dict().values(), "Nonfinite checkpoint state.")
    payload = {"schema": CHECKPOINT_SCHEMA, "family": FAMILY,
        "config_hash": config["config_hash"], "implementation_hash": implementation["sha256"],
        "implementation_files": implementation["files"], "architecture": config["architecture"],
        "train_rows_sha256": train_rows_sha256, "window_samples": model.window_samples,
        "effective_train_rows_sha256": effective_train_rows_sha256, "preparation_sha256": preparation_sha256,
        "fixture": fixture, "class_weights": weights.tolist(), "epoch": epoch,
        "state_dict": {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}}
    result = io.BytesIO()
    torch.save(payload, result)
    return result.getvalue()


def load_checkpoint(path, config, implementation, *, fixture=False, window_samples=3600,
                    expected_epoch=None, expected_weights=None, train_rows_sha256=None,
                    effective_train_rows_sha256=None, preparation_sha256=None):
    """Strict CPU deserialization for an authorized future reload, never resume."""
    _identities(config, implementation)
    if type(fixture) is not bool or (fixture and not 2 <= window_samples <= 64):
        raise ValueError("Explicit checkpoint fixture profile required.")
    if not fixture and window_samples != 3600:
        raise ValueError("Scientific TST preserves all 3600 samples.")
    path = Path(path)
    if path.is_symlink():
        raise PermissionError("Checkpoint aliases forbidden.")
    try:
        payload = torch.load(path, map_location="cpu", weights_only=True)
    except (OSError, RuntimeError, ValueError, EOFError, TypeError, pickle.UnpicklingError) as error:
        raise ValueError("Unreadable checkpoint; training is never repeated.") from error
    expected = {"schema": CHECKPOINT_SCHEMA, "family": FAMILY,
        "config_hash": config["config_hash"], "implementation_hash": implementation["sha256"],
        "implementation_files": implementation["files"], "architecture": config["architecture"],
        "window_samples": window_samples, "fixture": fixture}
    keys = set(expected) | {"train_rows_sha256", "class_weights", "epoch", "state_dict",
                            "effective_train_rows_sha256", "preparation_sha256"}
    if (not isinstance(payload, dict) or set(payload) != keys
            or type(payload["fixture"]) is not bool
            or any(payload[key] != value for key, value in expected.items())):
        raise ValueError("Checkpoint identity or schema mismatch.")
    weights = np.asarray(payload["class_weights"])
    if (type(payload["epoch"]) is not int or not 1 <= payload["epoch"] <= 60
            or (expected_epoch is not None and payload["epoch"] != expected_epoch)
            or weights.shape != (2,) or weights.dtype.kind not in "fiu"
            or not np.isfinite(weights).all() or np.any(weights <= 0)
            or (expected_weights is not None and payload["class_weights"] != np.asarray(expected_weights, dtype=np.float32).tolist())
            or not _sha(payload["train_rows_sha256"])
            or (train_rows_sha256 is not None and payload["train_rows_sha256"] != train_rows_sha256)):
        raise ValueError("Checkpoint epoch, balance or train population mismatch.")
    for key, value in (("effective_train_rows_sha256", effective_train_rows_sha256),
                       ("preparation_sha256", preparation_sha256)):
        if not _sha(payload[key]) or (value is not None and payload[key] != value):
            raise ValueError("Checkpoint effective population/preparation mismatch.")
    model = TSTZerveas.for_cpu_fixture(length=window_samples) if fixture else TSTZerveas()
    state, expected_state = payload["state_dict"], model.state_dict()
    if (not isinstance(state, dict) or set(state) != set(expected_state)
            or any(not isinstance(state[key], torch.Tensor)
                   or state[key].shape != value.shape or state[key].dtype != value.dtype
                   for key, value in expected_state.items())):
        raise ValueError("Checkpoint tensor keys, shape or dtype mismatch.")
    require_finite_tensors(state.values(), "Nonfinite checkpoint tensors.")
    model.load_state_dict(state, strict=True)
    model.eval()
    return model, payload


def check_reload(saved, predictions, scores, reasons, *, atol=RELOAD_ATOL, rtol=RELOAD_RTOL):
    if (saved["predictions"] != predictions or saved.get("reasons", [None]*len(predictions)) != reasons
            or len(saved["scores"]) != len(scores)):
        raise ValueError("Reload classes/availability differ; no refit.")
    for before, after in zip(saved["scores"], scores):
        if before is None or after is None:
            if before is not None or after is not None:
                raise ValueError("Reload score availability differs.")
        elif not math.isfinite(after) or not math.isclose(before, after, abs_tol=atol, rel_tol=rtol):
            raise ValueError("Reload scores differ beyond declared tolerance.")


def compare_reload(predictions, scores, reasons, saved):
    check_reload(saved, predictions, scores, reasons)
    return max((abs(before-after) for before, after in zip(saved["scores"], scores)
                if before is not None), default=0.)


@contextmanager
def _phase(timings, key, device):
    if str(device).startswith("cuda"):
        torch.cuda.synchronize()
    begin = time.perf_counter()
    try:
        yield
        if str(device).startswith("cuda"):
            torch.cuda.synchronize()
    finally:
        # Even an interrupted phase conserves elapsed wall time already observed.
        timings[key] += time.perf_counter() - begin


def train_epochs(model, optimizer, x, y, validation_x, validation_rows,
                 config, implementation, identity, directory, *, device, guard,
                 train_rows, train_rows_sha256, fixture=False, maximum_epochs=None,
                 checkpoint_directory=None):
    """Fresh fit only; progressive evidence survives interruption/late failures."""
    _device(device, fixture)
    _identities(config, implementation)
    t = config["training"]
    if (t.get("seed") != 42 or t.get("batch_size") != 1 or t.get("max_epochs") != 60
            or t.get("patience") != 8 or t.get("shuffle") is not True
            or t.get("drop_last") is not False or t.get("scheduler") is not None
            or t.get("gradient_clipping") is not None
            or t.get("class_balance") != "effective_train_balanced_weights"
            or t.get("loss") != "CrossEntropyLoss"
            or t.get("loss_reduction") != "sample_mean_weighted"):
        raise ValueError("TST fit differs from the explicit candidate recipe.")
    epochs = 60 if maximum_epochs is None else maximum_epochs
    if type(epochs) is not int or not 1 <= epochs <= 60 or (not fixture and epochs != 60):
        raise ValueError("Reduced epoch budgets are engineering fixtures only.")
    if model.cpu_fixture != fixture or not _sha(train_rows_sha256):
        raise ValueError("Fit model profile/train identity mismatch.")
    labels = np.asarray(y)
    if (train_rows_sha256 != digest_json(train_rows) or labels.dtype.kind not in "iu"
            or labels.ndim != 1 or labels.tolist() != [row["target_class"] for row in train_rows]):
        raise ValueError("Training labels/order/hash differ from authorized population.")
    if ({r.get("target_class") for r in validation_rows} != {0, 1}
            or len({r.get("window_id") for r in validation_rows}) != len(validation_rows)):
        raise ValueError("Complete unique two-class validation rows required.")
    # Reject a different supplied optimizer before any training/evidence is emitted.
    candidate = make_optimizer(model, config)
    if type(optimizer) is not type(candidate) or optimizer.defaults != candidate.defaults or optimizer.state:
        raise ValueError("Fresh optimizer must exactly match the explicit recipe; no resume.")
    if (len(optimizer.param_groups) != len(candidate.param_groups)
            or any({k: v for k, v in supplied.items() if k != "params"}
                   != {k: v for k, v in expected.items() if k != "params"}
                   or [id(p) for p in supplied["params"]] != [id(p) for p in expected["params"]]
                   for supplied, expected in zip(optimizer.param_groups, candidate.param_groups))):
        raise ValueError("Optimizer parameter groups differ from the explicit recipe.")
    del candidate
    directory, checkpoint_directory = Path(directory), Path(checkpoint_directory or directory)
    for path in (directory / "curve.json", directory / "selected_predictions.json", directory / "preparation.json",
                 directory / "fit_telemetry.json", checkpoint_directory / "checkpoint.pt"):
        if path.exists() or path.is_symlink():
            raise RuntimeError("Existing fit evidence: never resume, overwrite or repeat a consumed attempt.")
    try:
        prepared = prepare_development(x, train_rows, validation_x, validation_rows,
                                       fixture=fixture, window_samples=model.window_samples)
    except PreparationError as error:
        write_json(directory / "preparation.json", error.manifest)
        write_json(directory / "preparation_failure.json", {"state": "BLOCKED_BEFORE_FIT",
            "reason": str(error), "fixture": fixture,
            "preparation_sha256": sha256_file(directory / "preparation.json")})
        raise
    write_json(directory / "preparation.json", prepared["manifest"])
    preparation_sha = sha256_file(directory / "preparation.json")
    effective_sha = prepared["manifest"]["partitions"]["train"]["effective_rows_sha256"]
    train = prepared["train"]["values"][prepared["train"]["mask"]]
    validation = prepared["validation"]["values"]
    labels, weights = prepared["labels"], prepared["class_weights"]
    selector = EarlyStopping(8)
    rng = np.random.default_rng(42)
    curve, timings = [], {"training_seconds": 0., "validation_seconds": 0., "selection_seconds": 0.}
    begun, state, reason = time.perf_counter(), "STARTED", None
    current_epoch, stage, last_telemetry = 0, "prepared", None

    def persist_telemetry():
        nonlocal last_telemetry
        last_telemetry = {"schema": FIT_SCHEMA,
            "family": FAMILY, "config_hash": config["config_hash"],
            "implementation_hash": implementation["sha256"], "train_rows_sha256": train_rows_sha256,
            "status": state, "reason": reason, "current_epoch": current_epoch, "stage": stage,
            "completed_epochs": len(curve), "best_epoch": selector.best_epoch,
            "effective_train_rows_sha256": effective_sha, "preparation_sha256": preparation_sha,
            "best_macro_f1": None if selector.best_epoch is None else selector.best,
            "phase_times": dict(timings), "fit_wall_seconds": time.perf_counter() - begun,
            "class_weights": weights.tolist(), "fixture": fixture,
            "cost_status": "NOT_MEASURED", "reload_status": "NOT_VERIFIED",
            "resume_permitted": False}
        write_json(directory / "fit_telemetry.json", last_telemetry, replace=True)

    persist_telemetry()
    try:
        stop = False
        for current_epoch in range(1, epochs + 1):
            stage = "training"
            model.train()
            numerator = denominator = 0.
            with _phase(timings, "training_seconds", device):
                for index in rng.permutation(len(labels)):
                    guard.check()
                    target = torch.as_tensor(labels[index:index+1], dtype=torch.int64, device=device)
                    optimizer.zero_grad(set_to_none=True)
                    loss = weighted_cross_entropy(model(torch.from_numpy(train[index:index+1]).to(device)), target, weights)
                    require_finite_tensors([loss], "Nonfinite TST loss.")
                    loss.backward()
                    require_finite_tensors((p.grad for p in model.parameters() if p.grad is not None), "Nonfinite TST gradients.")
                    optimizer.step()
                    require_finite_tensors(model.state_dict().values(), "Nonfinite TST state.")
                    require_finite_tensors((v for values in optimizer.state.values() for v in values.values() if isinstance(v, torch.Tensor)), "Nonfinite optimizer state.")
                    numerator += float(loss.detach().cpu())
                    denominator += 1
                    guard.check()
            stage = "validation"
            with _phase(timings, "validation_seconds", device):
                predictions, scores, reasons = infer_batches(model, validation, 1, device, guard, fixture=fixture)
                metrics = evaluate(validation_rows, predictions, scores, identity, reasons)
            stage = "selection"
            with _phase(timings, "selection_seconds", device):
                improved, stop = selector.update(current_epoch, metrics["macro_f1"])
                if improved:
                    write_bytes(checkpoint_directory / "checkpoint.pt", checkpoint_bytes(model, config,
                        implementation, weights, current_epoch, train_rows_sha256, fixture=fixture,
                        effective_train_rows_sha256=effective_sha, preparation_sha256=preparation_sha), replace=True)
                    write_json(directory / "selected_predictions.json", {
                        "ids": [r["window_id"] for r in validation_rows], "predictions": predictions,
                        "scores": scores, "reasons": reasons, "metrics": metrics}, replace=True)
                curve.append({"epoch": current_epoch, "train_weighted_loss": numerator/denominator,
                    "validation_macro_f1": metrics["macro_f1"], "validation_confusion": metrics["confusion_matrix"],
                    "improved": improved, "patience_counter": selector.bad})
                write_json(directory / "curve.json", curve, replace=True)
            stage = "epoch_persisted"
            persist_telemetry()
            guard.check()
            if stop:
                break
        state, reason, stage = "COMPLETED", "patience_8" if stop else "max_epochs", "fit_finished_before_reload_and_costs"
    except BaseException as error:
        state = "INTERRUPTED" if isinstance(error, KeyboardInterrupt) else "FAILED"
        reason = type(error).__name__ + ": " + str(error)
        raise
    finally:
        persist_telemetry()
    return {"best_epoch": selector.best_epoch, "best_macro_f1": selector.best, "epochs": len(curve),
        "stop_reason": reason, "phase_times": timings, "class_weights": weights.tolist(),
        "fit_wall_seconds": last_telemetry["fit_wall_seconds"],
        "effective_train_rows_sha256": effective_sha, "preparation_sha256": preparation_sha,
        "train_rows_sha256": train_rows_sha256, "original_train_windows": len(train_rows),
        "effective_train_windows": len(train)}
