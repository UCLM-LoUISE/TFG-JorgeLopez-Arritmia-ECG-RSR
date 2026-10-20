"""#136: bucle y checkpoints de secuencias; ninguna E/S o campaña al importar.

La ruta científica recibe exclusivamente desarrollo ya autorizado por el runner.
Los fixtures cortos requieren una opción explícita y permanecen en CPU.
"""
from __future__ import annotations

import io
import math
from pathlib import Path
import pickle
import re
import time

import numpy as np
import torch

from operational_evaluation import evaluate_windows
from fcn_experiment import EarlyStopping, write_bytes, write_json
from fcn_model import class_weights, predict_from_logits, weighted_cross_entropy
from sequence_models import build_model
from sequence_preregistration import identity_windows


CHECKPOINT_SCHEMA = "rhythm_sequence_checkpoint/1.0.0"


def evaluate(rows, predictions, scores, identity, family):
    ids = [row["window_id"] for row in rows]
    return evaluate_windows(
        authorized_ids=ids, window_ids=ids, predicted_ids=ids,
        y_true=[row["target_class"] for row in rows],
        group_ids=[row["group_id"] for row in rows], y_pred=predictions,
        scores=scores, score_metadata={"kind": "probability", "calibrated": False,
                                       "source": family + "_softmax_AFIB"},
        identity=identity, expected_identity=identity,
    )


def require_finite_tensors(values, message):
    """Reduce en el dispositivo y materializa un único booleano por grupo.

    No desplaza tensores ni omite elementos de un generador. Un grupo vacío
    conserva la semántica del control anterior; los grupos se comprueban por
    separado antes y después del paso del optimizador.
    """
    tensors = tuple(values)
    if not tensors:
        return
    if any(not isinstance(value, torch.Tensor) for value in tensors):
        raise TypeError("La comprobación de finitud solo admite tensores.")
    device = tensors[0].device
    if device.type not in ("cpu", "cuda") or any(value.device != device for value in tensors):
        raise ValueError("Los tensores de finitud deben compartir dispositivo CPU o CUDA.")
    finite = torch.stack([torch.isfinite(value.detach()).all() for value in tensors]).all()
    if not finite:
        raise FloatingPointError(message)


def _finite_state(model):
    require_finite_tensors(model.state_dict().values(),
                           "Parámetros o buffers del modelo no finitos.")


def infer_batches(model, windows, batch, device, guard=None, *, fixture=False):
    if type(batch) is not int or batch < 1:
        raise ValueError("Batch debe ser un entero positivo.")
    if fixture and str(device) != "cpu":
        raise PermissionError("Los fixtures de ingeniería solo admiten CPU.")
    x = identity_windows(windows, fixture=fixture,
                         window_samples=model.window_samples)
    model.eval()
    predictions, scores = [], []
    with torch.inference_mode():
        for start in range(0, len(x), batch):
            if guard:
                guard.check()
            logits = model(torch.from_numpy(x[start:start + batch]).to(device))
            predicted, probabilities = predict_from_logits(logits)
            predictions.extend(predicted.cpu().tolist())
            scores.extend(probabilities[:, 1].cpu().tolist())
            if guard:
                guard.check()
    return predictions, scores


def checkpoint_bytes(model, config, implementation, weights, epoch,
                     train_rows_sha256, *, fixture=False):
    for value in (config.get("config_hash"), implementation.get("sha256"),
                  train_rows_sha256):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("Checkpoint requiere identidades SHA-256 explícitas.")
    if type(epoch) is not int or not 1 <= epoch <= config["training"]["max_epochs"]:
        raise ValueError("Época de checkpoint fuera de la receta.")
    weights = np.asarray(weights, dtype=np.float32)
    if weights.shape != (2,) or not np.isfinite(weights).all() or np.any(weights <= 0):
        raise ValueError("Pesos de entrenamiento inválidos.")
    _finite_state(model)
    payload = {
        "schema": CHECKPOINT_SCHEMA, "family": config["family"],
        "config_hash": config["config_hash"],
        "implementation_hash": implementation["sha256"],
        "implementation_files": dict(implementation["files"]),
        "train_rows_sha256": train_rows_sha256,
        "architecture": dict(config["architecture"]),
        "window_samples": model.window_samples, "fixture": fixture,
        "class_weights": np.asarray(weights, dtype=np.float32).tolist(),
        "epoch": epoch,
        "state_dict": {key: value.detach().cpu().clone()
                       for key, value in model.state_dict().items()},
    }
    buffer = io.BytesIO()
    torch.save(payload, buffer)
    return buffer.getvalue()


def load_checkpoint(path, config, implementation, *, fixture=False,
                    window_samples=3600, expected_epoch=None,
                    expected_weights=None, train_rows_sha256=None):
    """Recarga estricta CPU: no entrena, no repara ni busca otro checkpoint."""
    path = Path(path)
    if path.is_symlink():
        raise PermissionError("Checkpoint con alias no autorizado.")
    try:
        payload = torch.load(path, map_location="cpu", weights_only=True)
    except (OSError, RuntimeError, ValueError, EOFError, TypeError, pickle.UnpicklingError) as error:
        raise ValueError("Checkpoint ilegible; no se repite el entrenamiento.") from error
    keys = {"schema", "family", "config_hash", "implementation_hash",
            "implementation_files", "train_rows_sha256", "architecture",
            "window_samples", "fixture", "class_weights", "epoch", "state_dict"}
    if not isinstance(payload, dict) or set(payload) != keys:
        raise ValueError("Schema de checkpoint incompatible.")
    expected = {"schema": CHECKPOINT_SCHEMA, "family": config["family"],
                "config_hash": config["config_hash"],
                "implementation_hash": implementation["sha256"],
                "implementation_files": implementation["files"],
                "architecture": config["architecture"], "fixture": fixture,
                "window_samples": window_samples}
    if (type(payload["fixture"]) is not bool
            or any(payload[key] != value for key, value in expected.items())):
        raise ValueError("Checkpoint de otra familia, configuración o implementación.")
    epoch = payload["epoch"]
    weights = payload["class_weights"]
    if (type(epoch) is not int or not 1 <= epoch <= config["training"]["max_epochs"]
            or (expected_epoch is not None and epoch != expected_epoch)
            or not isinstance(weights, list) or len(weights) != 2
            or any(type(value) not in (int, float) or not math.isfinite(value)
                   or value <= 0 for value in weights)
            or (expected_weights is not None
                and weights != np.asarray(expected_weights, dtype=np.float32).tolist())
            or not isinstance(payload["train_rows_sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", payload["train_rows_sha256"])
            or (train_rows_sha256 is not None
                and payload["train_rows_sha256"] != train_rows_sha256)):
        raise ValueError("Época, pesos o población de entrenamiento incompatibles.")
    if not isinstance(payload["state_dict"], dict) or any(
            not isinstance(value, torch.Tensor) or not torch.isfinite(value).all()
            for value in payload["state_dict"].values()):
        raise ValueError("State dict inválido/no finito.")
    model = build_model(config, fixture=fixture, window_samples=window_samples)
    expected_state = model.state_dict()
    if (set(payload["state_dict"]) != set(expected_state)
            or any(payload["state_dict"][key].shape != value.shape
                   or payload["state_dict"][key].dtype != value.dtype
                   for key, value in expected_state.items())):
        raise ValueError("Keys, dimensiones o dtype del checkpoint incompatibles.")
    try:
        model.load_state_dict(payload["state_dict"], strict=True)
    except (RuntimeError, TypeError) as error:
        raise ValueError("State dict no corresponde a la arquitectura.") from error
    _finite_state(model)
    model.eval()
    return model, payload


def train_epochs(model, optimizer, x, y, validation_x, validation_rows,
                 config, implementation, identity, directory, *, device, guard,
                 train_rows_sha256, fixture=False, maximum_epochs=None,
                 checkpoint_directory=None):
    """Mismo bucle en fixtures CPU y futuros workers autorizados; sin ledger."""
    training = config["training"]
    epochs = training["max_epochs"] if maximum_epochs is None else maximum_epochs
    if (type(epochs) is not int or not 1 <= epochs <= training["max_epochs"]
            or (not fixture and epochs != training["max_epochs"])):
        raise ValueError("Presupuesto de épocas ajeno a la receta.")
    if fixture and str(device) != "cpu":
        raise PermissionError("Fixtures de entrenamiento exclusivamente CPU.")
    x = identity_windows(x, fixture=fixture, window_samples=model.window_samples)
    validation_x = identity_windows(validation_x, fixture=fixture,
                                    window_samples=model.window_samples)
    labels = np.asarray(y)
    weights = class_weights(labels)
    if len(labels) != len(x) or len(validation_rows) != len(validation_x):
        raise ValueError("Amplitudes, etiquetas e IDs desalineados.")
    selector = EarlyStopping(training["patience"])
    checkpoint_directory = Path(checkpoint_directory or directory)
    rng = np.random.default_rng(training["seed"])
    curve, phase = [], {"training_seconds": 0.0, "validation_seconds": 0.0,
                        "selection_seconds": 0.0}
    sync = torch.cuda.synchronize if str(device).startswith("cuda") else lambda: None
    stop = False
    for epoch in range(1, epochs + 1):
        model.train()
        numerator = denominator = 0.0
        order = rng.permutation(len(labels))
        sync()
        begin = time.perf_counter()
        for start in range(0, len(labels), training["batch_size"]):
            guard.check()
            indices = order[start:start + training["batch_size"]]
            targets = torch.as_tensor(labels[indices], dtype=torch.int64, device=device)
            optimizer.zero_grad(set_to_none=True)
            loss = weighted_cross_entropy(
                model(torch.from_numpy(x[indices]).to(device)), targets, weights)
            if not torch.isfinite(loss):
                raise FloatingPointError("Pérdida no finita.")
            loss.backward()
            require_finite_tensors((parameter.grad for parameter in model.parameters()
                                    if parameter.grad is not None),
                                   "Gradientes no finitos.")
            optimizer.step()
            _finite_state(model)
            total_weight = float(weights[labels[indices]].sum())
            numerator += float(loss.detach().cpu()) * total_weight
            denominator += total_weight
            guard.check()
        sync()
        elapsed = time.perf_counter() - begin
        phase["training_seconds"] += elapsed
        begin = time.perf_counter()
        predictions, scores = infer_batches(model, validation_x,
                                            training["batch_size"], device,
                                            guard, fixture=fixture)
        metrics = evaluate(validation_rows, predictions, scores, identity, config["family"])
        sync()
        validation_seconds = time.perf_counter() - begin
        phase["validation_seconds"] += validation_seconds
        begin = time.perf_counter()
        improved, stop = selector.update(epoch, metrics["macro_f1"])
        if improved:
            write_bytes(checkpoint_directory / "checkpoint.pt",
                        checkpoint_bytes(model, config, implementation, weights,
                                         epoch, train_rows_sha256, fixture=fixture),
                        replace=True)
            write_json(Path(directory) / "selected_predictions.json",
                       {"ids": [row["window_id"] for row in validation_rows],
                        "predictions": predictions, "scores": scores,
                        "metrics": metrics}, replace=True)
        phase["selection_seconds"] += time.perf_counter() - begin
        curve.append({"epoch": epoch, "train_weighted_loss": numerator / denominator,
                      "validation_macro_f1": metrics["macro_f1"],
                      "validation_confusion": metrics["confusion_matrix"],
                      "improved": improved, "patience_counter": selector.bad})
        write_json(Path(directory) / "curve.json", curve, replace=True)
        guard.check()
        if stop:
            break
    return {"best_epoch": selector.best_epoch, "best_macro_f1": selector.best,
            "epochs": len(curve), "stop_reason": "patience_8" if stop else "max_epochs",
            "phase_times": phase, "class_weights": weights.tolist()}
