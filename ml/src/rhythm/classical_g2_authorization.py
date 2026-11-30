"""#127 B0: contrato puro de una autorización B inmutable por familia.

No crea permisos, archivos, sellos o reservas. El llamador obtiene la decisión
expresa del operador y recalcula las autoridades de implementación/config/
método antes de llamar. Esta validación no autentica a una persona ni firma
su registro; su SHA de bytes y los sellos se comprueban fuera de este módulo.
"""
from __future__ import annotations

from copy import deepcopy


FAMILIES = ("svm", "lightgbm")
KINDS = ("smoke", "fit")
AUTHORIZATION_KEYS = frozenset((
    "issue", "phase", "approved", "approved_by", "implementation_manifest_hash",
    "config_hashes", "attempt_ids", "integral_cost_measurement_approved",
    "integral_cost_method_hashes"))
ATTEMPT_FAMILIES = {f"issue127_{family}_{kind}_01": family
                    for family in FAMILIES for kind in KINDS}


def _deny(reason):
    raise PermissionError(f"PHASE_B_NOT_AUTHORIZED: {reason}")


def _sha256(value):
    return (isinstance(value, str) and len(value) == 64
            and all(character in "0123456789abcdef" for character in value))


def validate_phase_b_authorization(auth, family, kind, config, impl, *, expected_methods):
    """Valida un registro estable para todos sus intentos, sin mutarlo.

    ``expected_methods`` procede de configuraciones y métodos recalculados:
    ``{family: {'config_hash': ..., 'method_hash': ...}}``. Se contrastan todas
    las familias aprobadas, no solo la invocación actual. Puede contener ambas
    autoridades aunque el operador solo apruebe una familia. El permiso nunca
    se amplía a familias o IDs no enumerados por el operador.

    Un permiso fit-only no concede smoke y viceversa: las dependencias de un
    fit, la capacidad y el ciclo del ledger siguen siendo gates del runner.
    Devuelve una copia JSON independiente; no normaliza ni añade campos.
    """
    if not isinstance(family, str) or family not in FAMILIES or kind not in KINDS:
        _deny("familia o fase fuera del alcance #127")
    if not isinstance(auth, dict) or set(auth) != AUTHORIZATION_KEYS:
        _deny("schema incompleto/extra; se requiere mapa de métodos por familia, no escalar")
    if (type(auth["issue"]) is not int or auth["issue"] != 127
            or auth["phase"] != "B" or auth["approved"] is not True
            or auth["integral_cost_measurement_approved"] is not True):
        _deny("falta aprobación expresa de B y de la medición integral")
    operator = auth["approved_by"]
    if (not isinstance(operator, str) or not operator or operator != operator.strip()
            or any(ord(character) < 32 for character in operator)):
        _deny("approved_by requiere identidad declarada no vacía del operador")
    if (not isinstance(impl, dict) or not _sha256(impl.get("manifest_hash"))
            or not _sha256(auth["implementation_manifest_hash"])
            or auth["implementation_manifest_hash"] != impl["manifest_hash"]):
        _deny("manifiesto de implementación distinto o mal identificado")
    if not isinstance(expected_methods, dict) or not expected_methods or not set(expected_methods) <= set(FAMILIES):
        _deny("registro externo de métodos ausente o fuera del alcance")
    for definition in expected_methods.values():
        if (not isinstance(definition, dict) or set(definition) != {"config_hash", "method_hash"}
                or not all(_sha256(value) for value in definition.values())):
            _deny("identidad externa de configuración/método inválida")
    config_hashes, method_hashes = auth["config_hashes"], auth["integral_cost_method_hashes"]
    if (not isinstance(config_hashes, dict) or not config_hashes
            or not isinstance(method_hashes, dict)
            or set(config_hashes) != set(method_hashes)
            or not set(config_hashes) <= set(expected_methods)):
        _deny("configuraciones y métodos no delimitan las mismas familias aprobadas")
    for selected in config_hashes:
        if (not _sha256(config_hashes[selected]) or not _sha256(method_hashes[selected])
                or config_hashes[selected] != expected_methods[selected]["config_hash"]
                or method_hashes[selected] != expected_methods[selected]["method_hash"]):
            _deny("hash de método/configuración no corresponde a su familia")
    if (family not in config_hashes or not isinstance(config, dict)
            or config.get("cli_family") != family or not _sha256(config.get("config_hash"))
            or config["config_hash"] != config_hashes[family]):
        _deny("familia/configuración solicitada no aprobada")
    attempts = auth["attempt_ids"]
    if (not isinstance(attempts, list) or not attempts
            or any(not isinstance(identifier, str) or identifier not in ATTEMPT_FAMILIES
                   for identifier in attempts)
            or len(set(attempts)) != len(attempts)
            or {ATTEMPT_FAMILIES[identifier] for identifier in attempts} != set(config_hashes)
            or f"issue127_{family}_{kind}_01" not in attempts):
        _deny("allowlist de intentos ausente, duplicada o ampliada fuera de lo aprobado")
    return deepcopy(auth)
