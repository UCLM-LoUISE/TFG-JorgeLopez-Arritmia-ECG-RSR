"""Preregistros e intentos #120: solo contabilidad, nunca ejecuta modelos.

Los ledgers #103/#109 se leen mediante un adaptador y permanecen intactos.
Cada reserva consume definitivamente su categoría, incluso sin llegar a STARTED.
El historial encadenado detecta corrupción accidental; no es una firma digital ni
una protección frente a un operador que reescriba deliberadamente todo el archivo.
"""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


SCHEMA = "rhythm_attempt_ledger/1.1.0"
SPLIT_SHA256 = "28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c"
CAPS = {
    "duration_preparation_stride": 6, "screening": 9, "refinement": 6,
    "finalist_seed_repetitions": 4, "subject_controls": 10,
    "ideal_rr_control": 1, "technical_smoke": 11,
    "qrs_configuration": 2, "postfreeze_refit": 2,
}
SCIENTIFIC_CATEGORIES = tuple(list(CAPS)[:6])
FAMILIES = (
    "RF", "SVM_RBF", "LightGBM", "FCN_1D", "BiLSTM", "TCN",
    "TST_Zerveas", "Dummy", "Andreotti_ResNet",
)
CLASSICAL = {"RF", "SVM_RBF", "LightGBM"}
TERMINAL = {"COMPLETED", "FAILED", "INTERRUPTED", "CENSORED", "BLOCKED"}
FAILURES = TERMINAL - {"COMPLETED"}
REQUIRED = {
    "category", "family", "configuration_id", "representation", "seed",
    "protocol_ref", "split_sha256", "recipe_ref", "configuration_sha256",
    "population_sha256", "code_sha256", "environment", "resources",
}
HASH_FIELDS = {"split_sha256", "configuration_sha256", "population_sha256", "code_sha256"}
FINALIST_CATEGORIES = {"finalist_seed_repetitions", "subject_controls", "ideal_rr_control", "postfreeze_refit"}
FINALIST_CONFIGURATION_FIELDS = {
    "family", "configuration_id", "representation", "protocol_ref", "split_sha256",
    "recipe_ref", "parameters", "population_sha256", "rr_source",
}
# El hash configuration_sha256 identifica el run completo y NO es invariante:
# puede incluir seed, población y ejecución. El snapshot finalista se ancla aparte.
FINALIST_ALLOWED_VARIATIONS = {
    "finalist_seed_repetitions": ("seed",),
    "subject_controls": ("population_sha256", "subject_fold_id", "execution_budget"),
    "ideal_rr_control": ("population_sha256", "rr_source"),
    "postfreeze_refit": ("population_sha256", "freeze_ref", "execution_budget"),
}
ENVIRONMENT_FIELDS = {"python_version", "platform", "libraries", "dependencies_sha256"}
RESOURCE_FIELDS = {"compute_backend", "cpu_threads", "maximum_wall_seconds", "maximum_process_rss_bytes"}
SOURCE_PATHS = {
    "phase_b_duration": "ml/reports/rhythm_v1/issue103_duration_v1/fit_ledger.json",
    "initial_baselines": "ml/reports/rhythm_v1/issue109_initial_baselines_v1/fit_ledger.json",
}


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      allow_nan=False, separators=(",", ":"))


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _concrete(value):
    """Rechaza placeholders declarados; no certifica el entorno instalado."""
    if value is None:
        return False
    if isinstance(value, str):
        return _text(value) and value.strip().upper() not in {
            "NOT_MEASURED", "UNKNOWN", "PENDING", "TBD", "DRAFT", "BLOCKED"}
    if isinstance(value, dict):
        return bool(value) and all(_text(k) and _concrete(v) for k, v in value.items())
    if isinstance(value, list):
        return bool(value) and all(_concrete(v) for v in value)
    return isinstance(value, (int, float, bool))


def _fixed_parameters(value):
    """Null puede ser un valor de opción fijo; el schema del método es posterior."""
    if value is None:
        return True
    if isinstance(value, dict):
        return all(_text(key) and _fixed_parameters(item) for key, item in value.items())
    if isinstance(value, list):
        return all(_fixed_parameters(item) for item in value)
    return _concrete(value)


def _validate_environment_resources(environment, resources):
    if not isinstance(environment, dict) or not _concrete(environment):
        raise ValueError("Entorno incompleto: los placeholders solo son borradores.")
    libraries = environment.get("libraries")
    if (not _text(environment.get("python_version"))
            or re.fullmatch(r"\d+\.\d+\.\d+(?:[A-Za-z0-9.+_-]*)?", environment["python_version"]) is None
            or not _text(environment.get("platform"))
            or not isinstance(libraries, dict) or not libraries
            or any(not _text(name) or not isinstance(version, str) or not _concrete(version)
                   for name, version in libraries.items())
            or environment.get("dependencies_sha256") != _digest(libraries)):
        raise ValueError("Entorno exige Python, plataforma y versiones con hash canónico coherente.")
    if not isinstance(resources, dict) or not _concrete(resources):
        raise ValueError("Recursos incompletos: los placeholders solo son borradores.")
    if (resources.get("compute_backend") not in {"cpu", "cuda"}
            or type(resources.get("cpu_threads")) is not int or resources["cpu_threads"] <= 0
            or type(resources.get("maximum_wall_seconds")) not in (int, float)
            or resources["maximum_wall_seconds"] <= 0
            or type(resources.get("maximum_process_rss_bytes")) is not int
            or resources["maximum_process_rss_bytes"] <= 0):
        raise ValueError("Recursos exigen backend, hilos y cotas positivas de pared/RSS.")
    if resources["compute_backend"] == "cuda" and not _text(resources.get("gpu_device")):
        raise ValueError("Backend CUDA exige dispositivo identificado.")


def _validate_finalist_configuration(prereg):
    configuration = prereg.get("finalist_configuration")
    if (not isinstance(configuration, dict) or set(configuration) != FINALIST_CONFIGURATION_FIELDS
            or not isinstance(configuration.get("parameters"), dict) or not configuration["parameters"]
            or not _fixed_parameters(configuration["parameters"])
            or not _sha(configuration.get("population_sha256"))
            or prereg.get("finalist_configuration_sha256") != _digest(configuration)):
        raise ValueError("Falta snapshot completo y hash canónico de configuración finalista.")
    if configuration["rr_source"] not in {"not_applicable", "automatic_qrs"}:
        raise ValueError("La configuración seleccionada no usa RR ideal para ranking.")
    if any(_canonical(prereg.get(key)) != _canonical(configuration[key])
           for key in FINALIST_CONFIGURATION_FIELDS - {"population_sha256", "rr_source"}):
        raise ValueError("El run cambia representación, receta o parámetros del finalista.")
    category = prereg["category"]
    if (category == "finalist_seed_repetitions"
            and prereg["population_sha256"] != configuration["population_sha256"]):
        raise ValueError("Las seeds del finalista conservan la población seleccionada.")
    if category == "ideal_rr_control" and prereg.get("rr_source") != "reference_annotations":
        raise ValueError("El control RR ideal exige procedencia anotada explícita.")
    if category != "ideal_rr_control" and prereg.get("rr_source") != configuration["rr_source"]:
        raise ValueError("Solo el control RR ideal puede cambiar la procedencia de RR.")
    if "execution_budget" in prereg:
        budget = prereg["execution_budget"]
        if ("execution_budget" not in FINALIST_ALLOWED_VARIATIONS[category]
                or not isinstance(budget, dict) or not _concrete(budget)
                or budget.get("unit") not in ("epochs", "iterations")
                or type(budget.get("value")) is not int or budget["value"] <= 0
                or not _sha(budget.get("source_ref"))):
            raise ValueError("Presupuesto fijo de control/refit incompleto o no autorizado.")


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Clave JSON duplicada.")
        obj[key] = value
    return obj


def _decode(data):
    return json.loads(data, object_pairs_hook=_unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("JSON no finito.")))


def _checked_path(root, relative):
    if (not _text(relative) or Path(relative).is_absolute()
            or ".." in Path(relative).parts or "\\" in relative):
        raise ValueError("Referencia relativa no válida.")
    root = Path(root).resolve()
    path = root / relative
    if path != path.resolve() or not path.is_relative_to(root):
        raise ValueError("No se permiten enlaces o rutas externas.")
    return path


def load_historical_consumption(root: Path, source_specs: list[dict]) -> dict:
    """Lee SOLO dos JSON autorizados, verificando sus SHA antes de parsearlos.

    source_specs se obtiene de la configuración de infraestructura verificada;
    sus entradas son {path, sha256, kind}. No busca archivos ni abre modelos.
    """
    if not isinstance(source_specs, list) or len(source_specs) != 2:
        raise ValueError("Se requieren ambos ledgers históricos, sin omisiones.")
    if any(not isinstance(spec, dict) for spec in source_specs):
        raise ValueError("Especificación histórica inválida.")
    kinds = [s.get("kind") for s in source_specs]
    if set(kinds) != set(SOURCE_PATHS) or len(set(kinds)) != 2:
        raise ValueError("Procedencias históricas incompatibles.")
    # Toda la allowlist se valida antes de abrir siquiera la primera fuente.
    for spec in source_specs:
        if spec.get("path") != SOURCE_PATHS[spec["kind"]] or not _sha(spec.get("sha256")):
            raise ValueError("Ruta o hash histórico no autorizado.")
        _checked_path(root, spec["path"])
    sources, entries = [], []
    for spec in sorted(source_specs, key=lambda s: s["kind"]):
        kind = spec["kind"]
        if spec.get("path") != SOURCE_PATHS[kind] or not _sha(spec.get("sha256")):
            raise ValueError("Ruta o hash histórico no autorizado.")
        data_bytes = _checked_path(root, spec["path"]).read_bytes()
        if hashlib.sha256(data_bytes).hexdigest() != spec["sha256"]:
            raise ValueError("Ledger histórico alterado.")
        data = _decode(data_bytes)
        expected = ["rf_g2_5s", "rf_g2_10s"] if kind == "phase_b_duration" else ["dummy_most_frequent_10s"]
        n = len(expected)
        if (data.get("status") != "complete" or data.get("maximum_fits") != n
                or data.get("fit_attempts_started") != n or data.get("scientific_fits_completed") != n
                or [a.get("candidate_id") for a in data.get("attempts", [])] != expected
                or any(a.get("status") != "scientific_fit_completed" for a in data["attempts"])):
            raise ValueError("Consumo histórico no demostrado.")
        if kind == "phase_b_duration" and not _sha(data.get("freeze_identity_sha256")):
            raise ValueError("Falta identidad histórica de freeze #103.")
        if kind == "initial_baselines" and (data.get("scientific_budget_category") != "screening"
                or not _sha(data.get("preflight_sha256")) or not _text(data.get("execution_id"))):
            raise ValueError("Falta procedencia histórica #109.")
        source = {key: spec[key] for key in ("path", "sha256", "kind")}
        sources.append(source)
        for attempt in data["attempts"]:
            entries.append({"attempt_id": f"{kind}:{attempt['candidate_id']}",
                            "category": "duration_preparation_stride" if n == 2 else "screening",
                            "family": "RF" if n == 2 else "Dummy",
                            "candidate_id": attempt["candidate_id"], "status": "COMPLETED",
                            "evidence_source": source, "historical_attempt": deepcopy(attempt)})
    snapshot = {"sources": sources, "attempts": entries}
    _validate_history(snapshot)
    return snapshot


def _validate_history(history):
    if not isinstance(history, dict) or set(history) != {"sources", "attempts"}:
        raise ValueError("Snapshot histórico incompleto.")
    if len(history["sources"]) != 2 or {s.get("kind") for s in history["sources"]} != set(SOURCE_PATHS):
        raise ValueError("Falta una fuente histórica.")
    for source in history["sources"]:
        if source.get("path") != SOURCE_PATHS[source["kind"]] or not _sha(source.get("sha256")):
            raise ValueError("Fuente histórica incompatible.")
    expected = {"phase_b_duration:rf_g2_5s": ("duration_preparation_stride", "RF"),
                "phase_b_duration:rf_g2_10s": ("duration_preparation_stride", "RF"),
                "initial_baselines:dummy_most_frequent_10s": ("screening", "Dummy")}
    attempts = history["attempts"]
    if len(attempts) != 3 or {a.get("attempt_id") for a in attempts} != set(expected):
        raise ValueError("Se exige consumo histórico 2 duración + 1 Dummy.")
    for attempt in attempts:
        if ((attempt.get("category"), attempt.get("family")) != expected[attempt["attempt_id"]]
                or attempt.get("status") != "COMPLETED" or attempt.get("evidence_source") not in history["sources"]):
            raise ValueError("Categoría o procedencia histórica alterada.")
    _canonical(history)


def method_preregistration_template(method: str) -> dict:
    """Campos pendientes; esta plantilla no es una autorización ni un intento."""
    fields = {
        "XQRS_G1": ["parameters", "beat_mapping", "borders", "g1_formulas_units_ddof", "acceptance_criteria"],
        "RF_G1G2": ["qrs_gate_ref", "support_gate_ref", "effective_train_ids_sha256", "parameters"],
        "FCN_1D": ["architecture", "intrinsic_normalization", "loss", "optimizer", "batch", "patience", "class_balance"],
        "TST_Zerveas": ["topology", "normalization", "positions", "heads", "mask", "batch", "resource_plan"],
        "SVM_RBF": ["parameters", "train_only_scaler", "class_balance", "score_decision_policy"],
        "LightGBM": ["parameters", "class_balance", "early_stopping_policy", "score_decision_policy"],
    }
    if method not in fields:
        raise ValueError("Técnica sin plantilla #120.")
    return {"state": "PREREG_TEMPLATE_READY", "method": method,
            "preregistration": {key: None for key in sorted(REQUIRED)},
            "specific_fields": {key: None for key in fields[method]},
            "required_common_environment_fields": sorted(ENVIRONMENT_FIELDS),
            "required_common_resource_fields": sorted(RESOURCE_FIELDS),
            "future_finalist_registration": {
                "finalist_ref": None,
                "finalist_configuration": {key: None for key in sorted(FINALIST_CONFIGURATION_FIELDS)},
                "finalist_configuration_sha256": None,
                "allowed_run_variations": deepcopy(FINALIST_ALLOWED_VARIATIONS)},
            "scientific_attempt_reserved": False, "method_preregistered": False}


def _validate_preregistration(prereg):
    if not isinstance(prereg, dict) or not REQUIRED.issubset(prereg):
        raise ValueError("Preregistro incompleto.")
    _canonical(prereg)
    if prereg["category"] not in CAPS:
        raise ValueError("Categoría desconocida, no existe cupo fungible.")
    if prereg["family"] not in FAMILIES + ("XQRS",):
        raise ValueError("Familia desconocida o PatchTST inactivo.")
    if (prereg["category"] == "qrs_configuration") != (prereg["family"] == "XQRS"):
        raise ValueError("XQRS solo consume configuraciones QRS.")
    for key in REQUIRED - HASH_FIELDS - {"seed", "environment", "resources"}:
        if not _text(prereg[key]):
            raise ValueError(f"Campo sin fijar: {key}.")
    if any(not _sha(prereg[key]) for key in HASH_FIELDS):
        raise ValueError("Hash ausente o inválido.")
    if prereg["split_sha256"] != SPLIT_SHA256:
        raise ValueError("Split distinto del benchmark congelado; no hay revisión autorizada en #120.")
    _validate_environment_resources(prereg["environment"], prereg["resources"])
    category, seed = prereg["category"], prereg["seed"]
    if category == "qrs_configuration":
        if seed is not None:
            raise ValueError("QRS no tiene seed de clasificación.")
    elif type(seed) is not int or seed not in (42, 43, 44):
        raise ValueError("Seed no autorizada.")
    elif category == "finalist_seed_repetitions":
        if seed not in (43, 44):
            raise ValueError("Las repeticiones adicionales son 43/44; 42 se reutiliza.")
    elif seed != 42:
        raise ValueError("Esta categoría exige seed 42.")
    if category == "refinement":
        if prereg["family"] == "Andreotti_ResNet" or not _sha(prereg.get("promotion_ref")):
            raise ValueError("Refinamiento sin promoción o Andreotti sin cupo por defecto.")
    if category in FINALIST_CATEGORIES:
        if not _sha(prereg.get("finalist_ref")):
            raise ValueError("Falta decisión identificada de finalista.")
        _validate_finalist_configuration(prereg)
    if category == "ideal_rr_control" and prereg["family"] not in CLASSICAL:
        raise ValueError("RR ideal limitado a una familia clásica finalista.")
    if category == "postfreeze_refit" and not _sha(prereg.get("freeze_ref")):
        raise ValueError("Refit exige freeze revisado.")
    if category == "subject_controls" and prereg.get("subject_fold_id") not in ("201_202", "203", "210", "217", "222"):
        raise ValueError("Fold por sujeto no previsto.")
    if category == "duration_preparation_stride" and prereg.get("variant_kind") not in ("duration", "preparation", "stride"):
        raise ValueError("Falta subtipo duración/preparación/stride.")
    if category == "technical_smoke" and prereg.get("smoke_kind") not in ("initial", "retry"):
        raise ValueError("Smoke inicial y reintento deben distinguirse.")


def _reserved(attempts):
    return [a for a in attempts.values() if a["consumed"]]


def _check_capacity(prereg, attempts, history):
    category, family = prereg["category"], prereg["family"]
    reservations = _reserved(attempts)
    if (category != "postfreeze_refit"
            and any(a["preregistration"]["category"] == "postfreeze_refit" for a in reservations)):
        raise ValueError("Fase post-freeze irreversible: solo restan refits finales autorizados.")
    if category == "postfreeze_refit" and any(
            a["preregistration"]["category"] != "postfreeze_refit" and a["state"] not in TERMINAL
            for a in reservations):
        raise ValueError("Freeze bloqueado por intentos pre-freeze pendientes; registrar primero su cierre.")
    used = Counter(a["category"] for a in history["attempts"])
    used.update(a["preregistration"]["category"] for a in reservations)
    if used[category] >= CAPS[category]:
        raise ValueError(f"Cupo agotado: {category}.")
    previous = [a["preregistration"] for a in reservations]
    same = [p for p in previous if p["category"] == category and p["family"] == family]
    if category == "screening":
        historical = any(a["category"] == category and a["family"] == family for a in history["attempts"])
        if same or historical:
            raise ValueError("Un cribado por familia; los fallos no reinician cupo.")
    if category == "refinement":
        families = {p["family"] for p in previous if p["category"] == category}
        if len(same) >= 2 or len(families | {family}) > 3:
            raise ValueError("Refinamiento: máximo tres familias y dos intentos por familia.")
    if category in FINALIST_CATEGORIES:
        finalist_previous = [p for p in previous if p["category"] in FINALIST_CATEGORIES]
        finalists = {(p["family"], p["configuration_id"]) for p in finalist_previous}
        if len(finalists | {(family, prereg["configuration_id"])}) > 2:
            raise ValueError("Máximo dos configuraciones finalistas.")
        for prior in finalist_previous:
            if (prior["family"], prior["configuration_id"]) == (family, prereg["configuration_id"]):
                if any(prior[key] != prereg[key] for key in (
                        "finalist_ref", "finalist_configuration", "finalist_configuration_sha256")):
                    raise ValueError("Identidad invariante del finalista distinta de la selección anclada.")
    config_same = [p for p in same if p["configuration_id"] == prereg["configuration_id"]]
    if category == "finalist_seed_repetitions" and any(p["seed"] == prereg["seed"] for p in config_same):
        raise ValueError("Seed finalista ya intentada, sin reintento gratuito.")
    if category == "subject_controls" and any(p["subject_fold_id"] == prereg["subject_fold_id"] for p in config_same):
        raise ValueError("Control de sujeto ya intentado.")
    if category == "subject_controls" and any(p.get("execution_budget") != prereg.get("execution_budget") for p in config_same):
        raise ValueError("El presupuesto de épocas/iteraciones permanece fijo entre folds del finalista.")
    if category == "postfreeze_refit" and config_same:
        raise ValueError("Un único refit por finalista.")
    if category == "duration_preparation_stride":
        kind = prereg["variant_kind"]
        n = sum(p["variant_kind"] == kind for p in previous if p["category"] == category)
        n += 2 if kind == "duration" else 0
        if n >= {"duration": 2, "preparation": 3, "stride": 1}[kind]:
            raise ValueError("Subcupo duración/preparación/stride agotado.")
    if category == "technical_smoke":
        smokes = [p for p in previous if p["category"] == category]
        if prereg["smoke_kind"] == "initial":
            if any(p["smoke_kind"] == "initial" for p in same):
                raise ValueError("Smoke inicial de familia ya reservado.")
        else:
            if sum(p["smoke_kind"] == "retry" for p in smokes) >= 2:
                raise ValueError("Dos reintentos smoke globales agotados.")
            prior = attempts.get(prereg.get("retry_of"))
            if (not prior or not prior["consumed"] or prior["state"] not in FAILURES
                    or prior["preregistration"]["category"] != category):
                raise ValueError("Reintento exige intento técnico fallido identificado.")
            prior_prereg = prior["preregistration"]
            if any(prereg[k] != prior_prereg[k] for k in ("family", "representation", "protocol_ref", "split_sha256", "recipe_ref", "population_sha256")):
                raise ValueError("Reintento cambia familia/datos/receta.")


def _validate_event(event, attempts, history):
    aid, state = event.get("attempt_id"), event.get("state")
    if not _text(aid) or aid in {a["attempt_id"] for a in history["attempts"]}:
        raise ValueError("ID de intento inválido o histórico.")
    current = attempts.get(aid)
    if state in ("DRAFT", "RESERVED"):
        prereg = event.get("preregistration")
        if state == "DRAFT":
            if current is not None or not isinstance(prereg, dict):
                raise ValueError("El ID de borrador ya existe.")
            _canonical(prereg)
        else:
            _validate_preregistration(prereg)
            if current and (current["state"] != "DRAFT" or current["preregistration"] != prereg):
                raise ValueError("ID repetido o preregistro inmutable distinto.")
            _check_capacity(prereg, attempts, history)
        attempts[aid] = {"state": state, "consumed": state == "RESERVED", "preregistration": deepcopy(prereg)}
        return
    if current is None or state not in TERMINAL | {"STARTED"}:
        raise ValueError("Transición sin intento o estado desconocido.")
    allowed = {"DRAFT": {"BLOCKED"}, "RESERVED": {"STARTED"} | FAILURES,
               "STARTED": TERMINAL}.get(current["state"], set())
    if state not in allowed:
        raise ValueError("Transición inválida o intento terminal inmutable.")
    if (state == "STARTED" and current["preregistration"].get("category") != "postfreeze_refit"
            and any(a["preregistration"]["category"] == "postfreeze_refit" for a in _reserved(attempts))):
        raise ValueError("Fase post-freeze irreversible: no se inicia un intento pre-freeze.")
    if state in FAILURES and not _text(event.get("reason")):
        raise ValueError("Fallo/interrupción/censura/bloqueo exige motivo.")
    current["state"] = state


class AttemptLedger:
    """Historial inmutable con flock, reemplazo atómico y fsync de archivo/directorio.

    Construir/leer con ledger ausente no crea archivos ni reserva presupuesto.
    Los procesos cooperantes usan siempre el mismo lock; no se recupera ni borra
    una reserva automáticamente después de un corte eléctrico o interrupción.
    """
    def __init__(self, path: Path, historical_snapshot: dict):
        self.path = Path(path).absolute()
        self._check_path()
        _validate_history(historical_snapshot)
        self.history = deepcopy(historical_snapshot)
        self.read()

    def _check_path(self):
        if self.path != self.path.resolve():
            raise ValueError("Ledger con enlaces simbólicos no autorizado.")
        if self.path.name in ("fit_ledger.json", "frozen_preflight.json"):
            raise ValueError("Los archivos históricos no son destino del ledger #120.")

    def _initial(self):
        return {"schema": SCHEMA, "policy_sha256": _digest(CAPS),
                "historical_snapshot": deepcopy(self.history),
                "historical_sha256": _digest(self.history), "events": []}

    @contextmanager
    def _lock(self):
        self._check_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_name(self.path.name + ".lock")
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def _validate(self, data):
        expected = self._initial()
        if any(data.get(k) != expected[k] for k in expected if k != "events") or not isinstance(data.get("events"), list):
            raise ValueError("Ledger/protocolo/histórico incompatible; no se reinicia el contador.")
        previous = _digest({k: v for k, v in expected.items() if k != "events"})
        attempts = {}
        for number, event in enumerate(data["events"], 1):
            if not isinstance(event, dict):
                raise ValueError("Evento corrupto.")
            content = {k: v for k, v in event.items() if k != "sha256"}
            if (event.get("sequence") != number or event.get("previous_sha256") != previous
                    or event.get("sha256") != _digest(content)):
                raise ValueError("Cadena de historial rota.")
            _validate_event(event, attempts, self.history)
            previous = event["sha256"]
        return attempts, previous

    def _read(self):
        data = _decode(self.path.read_bytes()) if self.path.exists() else self._initial()
        self._validate(data)
        return data

    def read(self):
        self._check_path()
        # os.replace hace que cada lector vea un archivo completo anterior o nuevo.
        return deepcopy(self._read())

    def _write(self, data):
        descriptor, temporary = tempfile.mkstemp(prefix=self.path.name + ".", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def _append(self, attempt_id, state, **payload):
        with self._lock():
            data = self._read()
            attempts, previous = self._validate(data)
            event = {"sequence": len(data["events"]) + 1,
                     "previous_sha256": previous, "attempt_id": attempt_id, "state": state,
                     "timestamp_utc": datetime.now(timezone.utc).isoformat(), **deepcopy(payload)}
            _canonical(event)
            _validate_event(event, attempts, self.history)
            event["sha256"] = _digest(event)
            data["events"].append(event)
            self._validate(data)
            self._write(data)
            return deepcopy(event)

    def save_draft(self, attempt_id: str, preregistration: dict):
        return self._append(attempt_id, "DRAFT", preregistration=preregistration)

    def reserve(self, attempt_id: str, preregistration: dict):
        return self._append(attempt_id, "RESERVED", preregistration=preregistration)

    def transition(self, attempt_id: str, state: str, reason=None, result=None):
        if state in ("DRAFT", "RESERVED"):
            raise ValueError("Usa save_draft/reserve; no altera identidad por transición.")
        return self._append(attempt_id, state, reason=reason, result=result)

    def budget(self):
        data = self.read()
        attempts, _ = self._validate(data)
        used = Counter(a["category"] for a in self.history["attempts"])
        used.update(a["preregistration"]["category"] for a in _reserved(attempts))
        return {"categories": {k: {"maximum": n, "used": used[k], "remaining": n - used[k]} for k, n in CAPS.items()},
                "prefreeze_scientific": {"maximum": 36, "used": sum(used[k] for k in SCIENTIFIC_CATEGORIES),
                                          "remaining": 36 - sum(used[k] for k in SCIENTIFIC_CATEGORIES)},
                "non_fungible": True, "new_reserved_attempts": len(_reserved(attempts)),
                "drafts_not_consumed": sum(not a["consumed"] for a in attempts.values())}
