"""#139 FCN repetitions and fixed-budget controls; no execution on import.

The authorized runner alone checks scope, GO, reservation and input provenance.
This module never reads datasets, reserves attempts or resumes a fit. Torch and
the unchanged #123 implementation are imported only inside explicit operations.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import io
import json
import math
from pathlib import Path
import re
import time

from evaluation_guards import digest_json


FIT_SCHEMA = "issue139_fcn_fit_telemetry/1.0.0"
CHECKPOINT_SCHEMA = "issue139_fcn_checkpoint/1.0.0"
PREPARATION_SCHEMA = "issue139_fcn_preparation/1.0.0"
SHA = re.compile(r"[0-9a-f]{64}")


def _backend():
    import numpy as np
    import torch
    import fcn_model as fcn
    import fcn_experiment as original
    return np, torch, fcn, original


def _identity(kind, seed, config_hash, implementation_hash, *, fixture):
    if (kind not in ("seed", "subject") or type(seed) is not int
            or not 0 <= seed < 2**32 or type(fixture) is not bool
            or any(not isinstance(v, str) or not SHA.fullmatch(v)
                   for v in (config_hash, implementation_hash))):
        raise ValueError("Invalid bound FCN execution identity.")
    if not fixture and ((kind == "seed" and seed not in (43, 44))
                        or (kind == "subject" and seed != 42)):
        raise ValueError("Only the approved repetition/control seeds are supported.")
    return {"kind": kind, "seed": seed, "config_hash": config_hash,
            "implementation_hash": implementation_hash, "fixture": fixture}


def _rows(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Explicit nonempty authorized metadata is required.")
    for row in rows:
        if (not isinstance(row, dict)
                or any(not isinstance(row.get(k), str) or not row[k]
                       for k in ("window_id", "group_id"))
                or type(row.get("target_class")) is not int
                or row["target_class"] not in (0, 1)):
            raise ValueError("Invalid train/evaluation metadata.")
    if len({r["window_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate window IDs are forbidden.")
    return rows


def _paths(output):
    if not isinstance(output, dict) or not {"reports", "models"} <= set(output):
        raise ValueError("Separate report/model destinations are required.")
    paths = {key: Path(output[key]) for key in ("reports", "models")}
    if paths["reports"].resolve() == paths["models"].resolve():
        raise ValueError("Report and model destinations must be separate.")
    for path in paths.values():
        if path.absolute() != path.resolve():
            raise ValueError("Aliased scientific destinations are forbidden.")
    return paths


def _limits(batch, max_epochs, patience, device, fixture):
    if (type(batch) is not int or batch < 1 or type(max_epochs) is not int
            or not 1 <= max_epochs <= 60 or type(patience) is not int
            or not 1 <= patience <= 8):
        raise ValueError("Invalid bounded FCN training controls.")
    if not fixture and (batch != 16 or max_epochs != 60 or patience != 8
                        or str(device) != "cuda:0"):
        raise ValueError("The production FCN keeps batch16/max60/patience8/CUDA0.")
    if fixture and str(device) != "cpu":
        raise ValueError("Artificial FCN fixtures are CPU-only.")


def _finite_state(torch, state):
    if any(not torch.isfinite(value).all() for value in state.values()):
        raise FloatingPointError("Nonfinite FCN parameters or buffers.")


def _log_epoch(row, *, fixture):
    """Use the production JSON logging path without invoking a model."""
    if not fixture:
        print(json.dumps(row, sort_keys=True, allow_nan=False), flush=True)


def _checkpoint(torch, model, normalizer, weights, epoch, bound):
    state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    _finite_state(torch, state)
    buffer = io.BytesIO()
    torch.save({"schema": CHECKPOINT_SCHEMA, "state_dict": state,
                "normalizer": normalizer, "class_weights": weights.tolist(),
                "epoch": epoch, "identity": bound}, buffer)
    return buffer.getvalue()


def _run(train_x, train_rows, identity, output, *, kind, seed, config_hash,
         implementation_hash, guard, device, fixture, batch=16,
         max_epochs=60, patience=8, epochs=None,
         validation_x=None, validation_rows=None):
    bound = _identity(kind, seed, config_hash, implementation_hash, fixture=fixture)
    _limits(batch, max_epochs, patience, device, fixture)
    train_rows = _rows(train_rows)
    if kind == "seed":
        validation_rows = _rows(validation_rows)
        if ({r["window_id"] for r in train_rows} & {r["window_id"] for r in validation_rows}
                or {r["group_id"] for r in train_rows} & {r["group_id"] for r in validation_rows}):
            raise ValueError("Train and validation subjects/windows must be disjoint.")
    elif (validation_x is not None or validation_rows is not None
          or type(epochs) is not int or not 1 <= epochs <= 60):
        raise ValueError("Subject controls require a fixed budget and no held-out input.")
    output = _paths(output)
    fresh = [output["reports"] / name for name in
             ("preparation.json", "curve.json", "fit_telemetry.json", "selected_predictions.json")]
    fresh += [output["models"] / name for name in ("checkpoint.pt", "transform.json")]
    if any(path.exists() or path.is_symlink() for path in fresh):
        raise FileExistsError("Existing fit evidence: no overwrite, restart or resume.")
    np, torch, fcn, original = _backend()
    values = fcn._windows(train_x, fixture=fixture)
    if len(values) != len(train_rows):
        raise ValueError("Training amplitudes and metadata are not aligned.")
    if kind == "seed":
        validation_x = fcn._windows(validation_x, fixture=fixture)
        if len(validation_x) != len(validation_rows) or validation_x.shape[1:] != values.shape[1:]:
            raise ValueError("Validation amplitudes and metadata are not aligned.")
    fcn.configure_determinism(seed=seed, threads=4, cuda=str(device).startswith("cuda"))
    start = time.perf_counter()
    guard.check()
    normalizer = fcn.fit_normalizer(values, fixture=fixture)
    labels = np.asarray([r["target_class"] for r in train_rows], dtype=np.int64)
    weights = fcn.class_weights(labels)
    preparation = {"schema": PREPARATION_SCHEMA, **bound,
        "train_rows_sha256": digest_json(train_rows),
        "train_ids_sha256": digest_json([r["window_id"] for r in train_rows]),
        "train_windows": len(train_rows), "train_groups": len({r["group_id"] for r in train_rows}),
        "train_class_counts": {str(c): int((labels == c).sum()) for c in (0, 1)},
        "class_weights": weights.tolist(), "normalizer_sha256": digest_json(normalizer),
        "external_preparation": "identity", "learned_transform": "train_global_zscore_v1",
        "data_policy": "finite_original_FCN_STOP_no_silent_exclusion"}
    bound = {**bound, "train_rows_sha256": preparation["train_rows_sha256"],
             "normalizer_sha256": preparation["normalizer_sha256"]}
    original.write_json(output["reports"] / "preparation.json", preparation)
    original.write_json(output["models"] / "transform.json", normalizer)
    model = fcn.FCN(window_samples=values.shape[1], fixture=fixture).to(device)
    optimizer = fcn.make_optimizer(model)
    rng = np.random.default_rng(seed)
    selector = original.EarlyStopping(patience)
    curve, phase = [], {"training_seconds": 0.0, "validation_seconds": 0.0,
                        "selection_seconds": 0.0}
    sync = torch.cuda.synchronize if str(device).startswith("cuda") else lambda: None

    def telemetry(status, reason):
        return {"schema": FIT_SCHEMA, **bound, "status": status,
            "stage": "fit_finished_before_reload_and_costs" if status == "COMPLETED" else "fit_failed",
            "epochs": len(curve), "best_epoch": selector.best_epoch if kind == "seed" else len(curve),
            "best_macro_f1": selector.best if kind == "seed" else None,
            "fixed_epochs": epochs if kind == "subject" else None,
            "stop_reason": reason, "fit_wall_seconds": time.perf_counter() - start,
            "fit_time_boundary": "train_normalizer_model_optimizer_and_fit_excluding_input_IO",
            "phase_times": deepcopy(phase), "class_weights": weights.tolist(),
            "effective_train_windows": len(train_rows),
            "preparation_sha256": hashlib.sha256((output["reports"] / "preparation.json").read_bytes()).hexdigest(),
            "checkpoint_sha256": hashlib.sha256((output["models"] / "checkpoint.pt").read_bytes()).hexdigest()
                if (output["models"] / "checkpoint.pt").is_file() else None,
            "cost_status": "NOT_MEASURED", "reload_status": "NOT_VERIFIED",
            "resume_permitted": False}

    try:
        for epoch in range(1, (epochs if kind == "subject" else max_epochs) + 1):
            model.train()
            order = rng.permutation(len(labels))
            numerator, denominator = 0.0, 0.0
            sync()
            phase_start = time.perf_counter()
            for offset in range(0, len(labels), batch):
                guard.check()
                indices = order[offset:offset + batch]
                x = fcn.normalize_windows(values[indices], normalizer, fixture=fixture)
                y = torch.as_tensor(labels[indices], dtype=torch.int64, device=device)
                optimizer.zero_grad(set_to_none=True)
                logits = model(torch.from_numpy(x).to(device))
                loss = fcn.weighted_cross_entropy(logits, y, weights)
                if not torch.isfinite(loss):
                    raise FloatingPointError("Nonfinite FCN loss.")
                loss.backward()
                if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                    raise FloatingPointError("Nonfinite FCN gradients.")
                optimizer.step()
                if any(not torch.isfinite(p).all() for p in model.parameters()):
                    raise FloatingPointError("Nonfinite FCN weights.")
                count_weight = float(np.asarray(weights)[labels[indices]].sum())
                numerator += float(loss.detach().cpu()) * count_weight
                denominator += count_weight
                guard.check()
            sync()
            train_seconds = time.perf_counter() - phase_start
            phase["training_seconds"] += train_seconds
            row = {"epoch": epoch, "train_weighted_loss": numerator / denominator,
                   "training_seconds": train_seconds}
            stop = False
            if kind == "seed":
                phase_start = time.perf_counter()
                predictions, scores = original.infer_batches(model, validation_x, normalizer,
                    batch, device, guard, fixture=fixture)
                metrics = original.evaluate(validation_rows, predictions, scores, identity)
                sync()
                val_seconds = time.perf_counter() - phase_start
                phase["validation_seconds"] += val_seconds
                phase_start = time.perf_counter()
                improved, stop = selector.update(epoch, metrics["macro_f1"])
                if improved:
                    original.write_bytes(output["models"] / "checkpoint.pt",
                        _checkpoint(torch, model, normalizer, weights, epoch, bound), replace=True)
                    original.write_json(output["reports"] / "selected_predictions.json", {
                        "ids": [r["window_id"] for r in validation_rows], "predictions": predictions,
                        "scores": scores, "reasons": [None] * len(scores), "metrics": metrics}, replace=True)
                selection_seconds = time.perf_counter() - phase_start
                phase["selection_seconds"] += selection_seconds
                row.update(validation_macro_f1=metrics["macro_f1"],
                    validation_confusion=metrics["confusion_matrix"], improved=improved,
                    patience_counter=selector.bad, validation_seconds=val_seconds,
                    selection_seconds=selection_seconds)
            else:
                row.update(checkpoint_policy="final_fixed_epoch_no_heldout_selection")
            curve.append(row)
            original.write_json(output["reports"] / "curve.json", curve, replace=True)
            _log_epoch(row, fixture=fixture)
            guard.check()
            if stop:
                break
        if kind == "subject":
            original.write_bytes(output["models"] / "checkpoint.pt",
                _checkpoint(torch, model, normalizer, weights, epochs, bound))
        sync()
        result = telemetry("COMPLETED", "fixed_epochs" if kind == "subject" else
                           "patience_8" if stop else "max_epochs")
        # This durable snapshot precedes all scientific reload and cost work.
        original.write_json(output["reports"] / "fit_telemetry.json", result)
        return result
    except BaseException as error:
        result = telemetry("INTERRUPTED" if isinstance(error, KeyboardInterrupt) else "FAILED",
                           type(error).__name__ + ": " + str(error))
        original.write_json(output["reports"] / "fit_telemetry.json", result)
        raise


def train_seed(train_x, train_rows, validation_x, validation_rows, identity, output,
               *, seed, config_hash, implementation_hash, guard, device="cuda:0",
               fixture=False, batch=16, max_epochs=60, patience=8):
    return _run(train_x, train_rows, identity, output, kind="seed", seed=seed,
        config_hash=config_hash, implementation_hash=implementation_hash, guard=guard,
        device=device, fixture=fixture, batch=batch, max_epochs=max_epochs, patience=patience,
        validation_x=validation_x, validation_rows=validation_rows)


def train_control(train_x, train_rows, identity, output, *, epochs, seed=42,
                  config_hash, implementation_hash, guard, device="cuda:0",
                  fixture=False, batch=16):
    """No held-out data/labels parameter exists: selection during fitting is impossible."""
    return _run(train_x, train_rows, identity, output, kind="subject", seed=seed,
        config_hash=config_hash, implementation_hash=implementation_hash, guard=guard,
        device=device, fixture=fixture, batch=batch, epochs=epochs)


def finalize(evaluation_x, evaluation_rows, identity, output, *, seed, kind,
             config_hash, implementation_hash, guard, device="cuda:0", fixture=False):
    """Reload only this attempt's new checkpoint; never fit or resume training.

    Controls first evaluate the held-out group after their fixed-budget fit.
    A second fresh reload checks their same checkpoint, without any selection.
    """
    bound = _identity(kind, seed, config_hash, implementation_hash, fixture=fixture)
    output = _paths(output)
    rows = _rows(evaluation_rows)
    np, torch, fcn, original = _backend()
    early = original.read_json(output["reports"] / "fit_telemetry.json")
    preparation = original.read_json(output["reports"] / "preparation.json")
    if (early.get("schema") != FIT_SCHEMA or preparation.get("schema") != PREPARATION_SCHEMA
            or any(early.get(k) != v or preparation.get(k) != v for k, v in bound.items())
            or early.get("status") != "COMPLETED"
            or early.get("stage") != "fit_finished_before_reload_and_costs"
            or hashlib.sha256((output["reports"] / "preparation.json").read_bytes()).hexdigest()
               != early.get("preparation_sha256")):
        raise ValueError("Reload requires the completed, identically bound fit.")
    raw = (output["models"] / "checkpoint.pt").read_bytes()
    checkpoint_sha = hashlib.sha256(raw).hexdigest()
    if checkpoint_sha != early.get("checkpoint_sha256"):
        raise ValueError("Checkpoint bytes differ from the durable fit snapshot.")
    checkpoint = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
    exact = {"schema", "state_dict", "normalizer", "class_weights", "epoch", "identity"}
    expected_identity = {**bound, "train_rows_sha256": early["train_rows_sha256"],
                         "normalizer_sha256": early["normalizer_sha256"]}
    if (not isinstance(checkpoint, dict) or set(checkpoint) != exact
            or checkpoint["schema"] != CHECKPOINT_SCHEMA
            or checkpoint["identity"] != expected_identity
            or type(checkpoint["epoch"]) is not int
            or checkpoint["epoch"] != early["best_epoch"]
            or checkpoint["class_weights"] != early["class_weights"]):
        raise ValueError("Checkpoint identity/epoch/balance differs from this fit.")
    normalizer = checkpoint["normalizer"]
    fcn.validate_normalizer(normalizer, fixture=fixture)
    if (digest_json(normalizer) != early["normalizer_sha256"]
            or original.read_json(output["models"] / "transform.json") != normalizer):
        raise ValueError("Checkpoint normalizer differs from train-only transform.")
    values = fcn._windows(evaluation_x, fixture=fixture)
    if len(values) != len(rows) or values.shape[1] != normalizer["window_samples"]:
        raise ValueError("Evaluation metadata/amplitudes are not aligned.")
    if any((output["reports"] / name).exists() for name in ("reload_predictions.json",)):
        raise FileExistsError("No repeated finalization or overwrite.")

    def reload_model():
        model = fcn.FCN(window_samples=values.shape[1], fixture=fixture)
        expected = model.state_dict()
        state = checkpoint["state_dict"]
        if not isinstance(state, dict) or set(state) != set(expected):
            raise ValueError("Checkpoint keys do not match original FCN.")
        for key, value in state.items():
            if (not isinstance(value, torch.Tensor) or value.dtype != expected[key].dtype
                    or value.shape != expected[key].shape):
                raise ValueError("Checkpoint dtype/shape mismatch.")
        _finite_state(torch, state)
        model.load_state_dict(state, strict=True)
        if any(not torch.equal(model.state_dict()[k], value) for k, value in state.items()):
            raise ValueError("Strict reload altered FCN state.")
        return model.to(device).eval()

    guard.check()
    model = reload_model()
    predictions, scores = original.infer_batches(model, values, normalizer, 16, device,
                                                guard, fixture=fixture)
    metrics = original.evaluate(rows, predictions, scores, identity)
    selected_path = output["reports"] / "selected_predictions.json"
    if kind == "subject":
        original.write_json(selected_path, {"ids": [r["window_id"] for r in rows],
            "predictions": predictions, "scores": scores, "reasons": [None] * len(scores),
            "metrics": metrics})
        # A fresh instance verifies the final checkpoint after the first held-out
        # evaluation, without checkpoint choice or fitting on that group.
        model = reload_model()
        predictions, scores = original.infer_batches(model, values, normalizer, 16, device,
                                                    guard, fixture=fixture)
    selected = original.read_json(selected_path)
    if (selected["ids"] != [r["window_id"] for r in rows]
            or selected["predictions"] != predictions
            or selected.get("reasons") != [None] * len(scores)
            or not np.allclose(selected["scores"], scores, atol=fcn.RELOAD_ATOL, rtol=fcn.RELOAD_RTOL)):
        raise ValueError("Reload differs from the selected checkpoint predictions.")
    if selected["metrics"] != original.evaluate(rows, selected["predictions"], selected["scores"], identity):
        raise ValueError("Selected checkpoint metrics were altered.")
    if any(not torch.equal(value.detach().cpu(), checkpoint["state_dict"][key])
           for key, value in model.state_dict().items()):
        raise ValueError("Evaluation changed FCN or BatchNorm state.")
    maximum = float(np.max(np.abs(np.asarray(scores) - np.asarray(selected["scores"]))))
    original.write_json(output["reports"] / "reload_predictions.json", {
        "ids": selected["ids"], "predictions": predictions, "scores": scores,
        "reasons": [None] * len(scores), "classes_exact": True,
        "maximum_score_absolute_difference": maximum,
        "tolerance": {"atol": fcn.RELOAD_ATOL, "rtol": fcn.RELOAD_RTOL}})
    guard.check()
    return model, normalizer, {"metrics": selected["metrics"], "reload_status": "VERIFIED",
        "classes_exact": True, "maximum_score_absolute_difference": maximum,
        "normalizer": normalizer, "checkpoint_sha256": checkpoint_sha,
        "epoch": checkpoint["epoch"]}
