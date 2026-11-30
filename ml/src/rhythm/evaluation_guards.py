"""Contratos de identidad y acceso a desarrollo para #120, sin ejecutar modelos.

Una identidad esperada y una allowlist deben proceder de configuración revisada,
no del mismo fichero no confiable que se desea validar. No es un sandbox de SO.
"""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import math
from numbers import Real
from pathlib import Path


TASK_ID = "rhythm_N_AFIB_v1"
SPLIT_SHA = "28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c"
PREPARATION_REF = "mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e"
# Solo pertenencia de desarrollo de la asignación persistida. Ninguna etiqueta
# ni estadística del test se necesita para construir esta allowlist.
DEVELOPMENT_RECORDS = {
    "train": frozenset("100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234".split()),
    "validation": frozenset("108 116 118 203 209 212 217 233".split()),
}
CONTRACT_PATH = "ml/configs/rhythm_v1/evaluacion_preregistro_v1.json"
SOURCE_PATHS = frozenset([
    *[f"docs/ml/{name}.md" for name in (
        "issue_92_protocolo_ritmos_ecg", "issue_95_candidatos_entorno_ritmos",
        "issue_103_dataset_desarrollo_ritmos", "issue_104_preparacion_perfiles_ecg",
        "issue_105_metodos_publicados_comparacion_propia", "issue_109_referencias_iniciales_cierre")],
    "docs/sprint/cierreSprint08.md",
    *[f"ml/configs/rhythm_v1/{name}.json" for name in (
        "criterios_predeclarados_v1", "comparacion_publicada_v1", "comparacion_duracion_v1",
        "referencias_iniciales_v1", "g2_features_v1", "preparacion_perfiles_v1")],
    "ml/data/splits/mitbih_original/rhythm_protocol_v1.json",
    *[f"ml/data/manifests/{name}.json" for name in (
        "rhythm_development_build_v1", "rhythm_duration_comparison_v1", "rhythm_initial_baselines_v1")],
    *[f"ml/src/rhythm/{name}.py" for name in (
        "initial_baselines", "compare_duration", "g2_features", "signal_preparation")],
])


def canonical_json(value) -> str:
    """Misma serialización canónica ya usada por #103/#109."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":"))


def digest_json(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def checked_path(root, relative):
    """Validación sintáctica, no autorización científica por sí misma."""
    if (not isinstance(relative, str) or not relative or Path(relative).is_absolute()
            or ".." in Path(relative).parts or "\\" in relative):
        raise PermissionError("Ruta relativa sin traversal requerida.")
    root = Path(root).absolute()
    path = root / relative
    if root != root.resolve() or path != path.resolve() or not path.is_relative_to(root):
        raise PermissionError("Ruta externa o symlink no autorizado.")
    return path


def load_evaluation_contract(root, relative=CONTRACT_PATH):
    """Comprueba contrato y fuentes exactas, sin datos ECG ni modelos.

    La referencia de configuración está fijada antes de E/S. La firma canónica
    detecta corrupción accidental, no sustituye la revisión/versionado del plan.
    """
    if relative != CONTRACT_PATH:
        raise PermissionError("Configuración desconocida: rechazo previo a lectura.")
    config = json.loads(checked_path(root, relative).read_text(encoding="utf-8"))
    if (config.get("contract_id") != "rhythm_evaluation_preregistration_v1"
            or config.get("schema_version") != "1.0.0" or config.get("issue") != 120
            or config.get("config_hash") != digest_json({k: v for k, v in config.items() if k != "config_hash"})):
        raise ValueError("Contrato de infraestructura incompatible o alterado.")
    validate_scientific_identity(config["evaluation_identity"], config["evaluation_identity"])
    sources = config.get("source_refs", {})
    if set(sources) != SOURCE_PATHS or sources.get("ml/data/splits/mitbih_original/rhythm_protocol_v1.json") != SPLIT_SHA:
        raise PermissionError("Fuente no autorizada, rechazo anterior a abrir referencias.")
    for name, expected in sources.items():
        if sha256_file(checked_path(root, name)) != expected:
            raise ValueError(f"Fuente congelada modificada: {name}")
    assignment = json.loads(checked_path(root, "ml/data/splits/mitbih_original/rhythm_protocol_v1.json").read_text(encoding="utf-8"))
    for split in ("train", "validation"):
        part = config["development_partitions"][split]
        membership = {k: assignment["partitions"][split][k] for k in ("records", "groups")}
        if (part != membership
                or set(part["records"]) != DEVELOPMENT_RECORDS[split]):
            raise ValueError("Población de desarrollo incompatible con split persistido.")
    implementations = {f"ml/src/rhythm/{name}.py" for name in (
        "evaluation_guards", "operational_evaluation", "attempt_ledger", "cost_protocol")}
    if set(config.get("implementation_refs", {})) != implementations:
        raise ValueError("Faltan identidades de la infraestructura, sin cambiar los históricos.")
    for name, expected in config["implementation_refs"].items():
        if sha256_file(checked_path(root, name)) != expected:
            raise ValueError(f"Infraestructura modificada después de registrar el contrato: {name}")
    harness = config.get("verification_harness_ref", {})
    if harness.get("path") != "ml/tests/run_issue120_safe_tests.py":
        raise PermissionError("Arnés de verificación desconocido, rechazo previo a lectura.")
    if sha256_file(checked_path(root, harness["path"])) != harness.get("sha256"):
        raise ValueError("Arnés protector distinto de la identidad registrada.")
    return config


def load_development_indices(root, contract):
    """Solo metadata de índices A autorizados, nunca arrays/señales/test.

    Las dos rutas están fijadas y sus hashes se contrastan contra manifiesto A
    antes de parsear. La firma de los IDs verifica también el orden congelado.
    """
    validate_identity(contract, load_evaluation_contract(root))
    manifest_path = "ml/data/manifests/rhythm_development_build_v1.json"
    manifest = json.loads(checked_path(root, manifest_path).read_text(encoding="utf-8"))
    refs = contract["development_index_refs"]
    base = "ml/data/processed/rhythm_v1/development_build_v1/"
    if set(refs) != {"main_index.jsonl", "common_validation.jsonl"}:
        raise PermissionError("Índices de desarrollo desconocidos, rechazo previo a lectura.")
    for name, ref in refs.items():
        if ref != {"path": base + name, "sha256": manifest["artifacts"][name]}:
            raise PermissionError("Ruta/firma de índice no autorizada, rechazo previo a lectura.")
    indices = {}
    for name, ref in refs.items():
        payload = checked_path(root, ref["path"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != ref["sha256"]:
            raise ValueError("Índice de desarrollo alterado.")
        indices[name] = [json.loads(line) for line in payload.decode("utf-8").splitlines()]
        if any(r.get("split") not in ("train", "validation") for r in indices[name]):
            raise PermissionError("Índice contiene una partición ajena al desarrollo.")
    result = {s: [r for r in indices["main_index.jsonl"] if r["split"] == s and r["duration_s"] == 10]
              for s in ("train", "validation")}
    for split, rows in result.items():
        validate_development_windows(rows, split=split, partitions=contract["development_partitions"])
        ids = [r["window_id"] for r in rows]
        if digest_json(ids) != contract["population"][split]["window_ids_sha256"]:
            raise ValueError("IDs/orden de población incompatibles con contrato.")
    common = indices["common_validation.jsonl"]
    assert_alignment([r["window_id"] for r in result["validation"]],
                     common_ids=[r["window_id_10s"] for r in common])
    for row, reference in zip(common, result["validation"]):
        if any(row[k] != reference[k] for k in ("split", "record_id", "group_id", "target_class", "end_sample")):
            raise ValueError("Referencia común no coincide con índice 10 s autorizado.")
    return result, common


def assert_ids(ids, name="window_ids") -> list[str]:
    if isinstance(ids, (str, bytes, Mapping)):
        raise ValueError(f"{name}: se requiere una secuencia de IDs.")
    try:
        values = list(ids)
    except TypeError as error:
        raise ValueError(f"{name}: se requiere una secuencia de IDs.") from error
    if any(not isinstance(x, str) or not x.strip() or x != x.strip() for x in values):
        raise ValueError(f"{name}: IDs de texto no vacíos obligatorios.")
    if len(set(values)) != len(values):
        raise ValueError(f"{name}: IDs duplicados.")
    return values


def assert_alignment(authorized_ids, **named_ids) -> None:
    expected = assert_ids(authorized_ids, "authorized_ids")
    for name, ids in named_ids.items():
        if assert_ids(ids, name) != expected:
            raise ValueError(f"{name}: IDs ausentes, ajenos o en distinto orden.")


def validate_identity(actual: dict, expected: dict) -> None:
    if not isinstance(actual, Mapping) or not isinstance(expected, Mapping) or not expected:
        raise ValueError("Identidades no vacías obligatorias.")
    if canonical_json(dict(actual)) != canonical_json(dict(expected)):
        raise ValueError("Identidad incompatible con la referencia autorizada.")


def validate_scientific_identity(actual: dict, expected: dict) -> None:
    validate_identity(actual, expected)
    required = {"task_id": TASK_ID, "split_sha256": SPLIT_SHA,
                "preparation_ref": PREPARATION_REF, "label_mapping": {"N": 0, "AFIB": 1},
                "positive_class": 1, "channel": "MLII", "units": "mV", "fs_hz": 360,
                "duration_s": 10, "samples": 3600, "stride_samples": 3600,
                "grid_origin_sample": 0, "purity": 1.0}
    if any(canonical_json(actual.get(k)) != canonical_json(v) for k, v in required.items()):
        raise ValueError("Problema, split o receta distintos del benchmark de ritmos congelado.")
    if actual.get("split") not in ("train", "validation"):
        raise PermissionError("Solo se autoriza desarrollo, nunca test.")
    for field in ("population_ids_sha256", "reference_sha256", "reference_rows_sha256"):
        value = actual.get(field)
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError(f"Falta firma válida de {field}.")


def validate_feature_input(X, *, feature_names, allowed_feature_names,
                           window_ids, authorized_ids, task_id=TASK_ID) -> None:
    """Solo matriz numérica y columnas declaradas, metadata/etiquetas fuera de X.

    No puede detectar una etiqueta codificada en una columna numérica que el
    llamador haya declarado falsamente como legítima. Hace falta auditar también
    el extractor y su procedencia, sin usar las anotaciones como entrada.
    """
    if task_id != TASK_ID:
        raise ValueError("La clase N de latidos no es la tarea N/AFIB de ritmos.")
    names = assert_ids(feature_names, "feature_names")
    approved = assert_ids(allowed_feature_names, "allowed_feature_names")
    forbidden = {"label", "labels", "y", "y_true", "target", "target_class", "rhythm",
                 "pure_label", "annotation", "annotations", "group", "group_id",
                 "subject", "subject_id", "record_id", "reference_purity", "split"}
    if not names or names != approved or any(n.lower() in forbidden for n in names):
        raise ValueError("Columnas X no autorizadas o información privilegiada.")
    ids = assert_ids(window_ids)
    assert_alignment(authorized_ids, X_ids=ids)
    if isinstance(X, (Mapping, str, bytes)):
        raise ValueError("X debe contener exclusivamente filas numéricas.")
    rows = list(X)
    if len(rows) != len(ids):
        raise ValueError("Longitud X/IDs incompatible.")
    for row in rows:
        if isinstance(row, (Mapping, str, bytes)):
            raise ValueError("Metadata o campos anidados no pertenecen a X.")
        values = list(row)
        if len(values) != len(names) or any(isinstance(v, bool) or not isinstance(v, Real)
                                           or not math.isfinite(v) for v in values):
            raise ValueError("X tiene forma, tipo o valores no finitos incompatibles.")


def validate_development_windows(rows, *, split, partitions, expected_ids=None) -> None:
    """Valida índices de desarrollo, sin abrir señales ni anotaciones."""
    if split not in ("train", "validation"):
        raise PermissionError("Partición reservada no autorizada.")
    train, validation = partitions["train"], partitions["validation"]
    for name, part in (("train", train), ("validation", validation)):
        if not set(part["records"]) <= DEVELOPMENT_RECORDS[name]:
            raise PermissionError("Registro ajeno al desarrollo de la asignación congelada.")
    for key in ("records", "groups"):
        left, right = assert_ids(train[key], key), assert_ids(validation[key], key)
        if set(left) & set(right):
            raise ValueError("Train y validation comparten registros o grupos.")
    owner = [s for s in ("train", "validation")
             if {"201", "202"} <= set(partitions[s]["records"])]
    if len(owner) != 1 or "mitdb_subject_201_202" not in partitions[owner[0]]["groups"]:
        raise ValueError("201/202 deben conservar el mismo grupo y split.")
    rows = list(rows)
    ids = assert_ids([r["window_id"] for r in rows])
    if expected_ids is not None:
        assert_alignment(expected_ids, index_ids=ids)
    for row in rows:
        rid = row["record_id"]
        group = "mitdb_subject_201_202" if rid in ("201", "202") else f"mitdb_subject_{rid}"
        if (row.get("split") != split or rid not in partitions[split]["records"]
                or row.get("group_id") != group or group not in partitions[split]["groups"]
                or row.get("clock_id") != f"mitbih_original/1.0.0/{rid}/epoch_0"):
            raise ValueError("Pertenencia, grupo o reloj incompatible. No concatenar registros.")
        start, end = row.get("start_sample"), row.get("end_sample")
        if (type(start) is not int or type(end) is not int or start < 0
                or end - start != 3600 or start % 3600
                or row.get("target_class") not in (0, 1)
                or type(row.get("target_class")) is not int):
            raise ValueError("Ventana/rejilla/clase distinta del contrato congelado.")
        checks = {"duration_s": 10, "fs_hz": 360, "channel_name": "MLII", "units": "mV",
                  "complete": True, "eligible": True, "reference_purity": 1.0}
        if any(canonical_json(row.get(k)) != canonical_json(v) for k, v in checks.items()):
            raise ValueError("Receta o calidad incompatible con el índice de desarrollo.")
        if row.get("pure_label") != ("(N" if row["target_class"] == 0 else "(AFIB"):
            raise ValueError("Mapping de ritmo distinto de N/AFIB.")


class DevelopmentReader:
    """Allowlist exacta firmada: rechaza antes de resolver/abrir cualquier ruta.

    Los descriptores son construidos desde manifests de desarrollo previamente
    verificados. Ninguna ruta se autoriza por contener simplemente 'train'.
    ``reader`` inyectable permite probar que un rechazo no llama al lector.
    """

    def __init__(self, root, *, artifacts, allowed_records, identity, expected_identity):
        validate_scientific_identity(identity, expected_identity)
        self.root = Path(root)
        self.artifacts = json.loads(canonical_json(artifacts))
        self.allowed_records = frozenset(assert_ids(allowed_records, "allowed_records"))
        self.identity = json.loads(canonical_json(identity))
        if not self.allowed_records or not self.allowed_records <= DEVELOPMENT_RECORDS[self.identity["split"]]:
            raise PermissionError("Allowlist ajena al split de desarrollo congelado.")
        for name, spec in self.artifacts.items():
            self._check_descriptor(name, spec)

    def _check_descriptor(self, name, spec):
        if (not isinstance(name, str) or not name or "\\" in name
                or Path(name).is_absolute() or ".." in Path(name).parts
                or any(p.lower() in {"test", "testing", "real", "raw"} for p in Path(name).parts)
                or name != Path(name).as_posix()):
            raise PermissionError("Ruta ajena a desarrollo autorizado.")
        if not isinstance(spec, dict):
            raise PermissionError("Descriptor ajeno a desarrollo.")
        records = assert_ids(spec.get("record_ids"), "record_ids")
        if (spec.get("split") != self.identity["split"]
                or spec.get("split") not in ("train", "validation")
                or not set(records) <= self.allowed_records or not records):
            raise PermissionError("Descriptor ajeno a la partición/población autorizada.")
        sha = spec.get("sha256")
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("Artefacto sin hash de bytes válido.")

    def read_bytes(self, relative, *, split, reader=None) -> bytes:
        # Esta comprobación precede incluso a Path.resolve y a cualquier hash.
        if split not in ("train", "validation") or split != self.identity["split"]:
            raise PermissionError("Test/partición incompatible rechazado antes de lectura.")
        if not isinstance(relative, str) or relative not in self.artifacts:
            raise PermissionError("Ruta no incluida exactamente en allowlist.")
        spec = self.artifacts[relative]
        self._check_descriptor(relative, spec)
        root = self.root.absolute()
        path = root / relative
        if root != root.resolve() or path != path.resolve() or not path.is_relative_to(root):
            raise PermissionError("No se permiten symlinks o rutas externas.")
        payload = path.read_bytes() if reader is None else reader(path)
        if not isinstance(payload, bytes) or hashlib.sha256(payload).hexdigest() != spec["sha256"]:
            raise ValueError("Artefacto alterado: firma de bytes incompatible.")
        return payload

    def read_json(self, relative, *, split, reader=None):
        def reject_nonfinite(value):
            raise ValueError(f"JSON no finito: {value}")
        def unique_keys(pairs):
            value = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError("Clave JSON duplicada.")
                value[key] = item
            return value
        return json.loads(self.read_bytes(relative, split=split, reader=reader).decode("utf-8"),
                          parse_constant=reject_nonfinite, object_pairs_hook=unique_keys)
