"""Verificación histórica de #126, de solo lectura y sin CUDA ni forward.

El verificador de campaña sellado conserva su saldo exacto. Este módulo
adicional permite eventos posteriores legítimos sin alterar ese código ni
repetir el smoke. Los SHA anclan evidencias conocidas, no son firmas digitales.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from . import tst_zerveas_smoke as smoke
    from .attempt_ledger import AttemptLedger, SOURCE_PATHS as HISTORICAL_PATHS, load_historical_consumption
    from .evaluation_guards import CONTRACT_PATH, SOURCE_PATHS, checked_path
else:
    import tst_zerveas_smoke as smoke
    from attempt_ledger import AttemptLedger, SOURCE_PATHS as HISTORICAL_PATHS, load_historical_consumption
    from evaluation_guards import CONTRACT_PATH, SOURCE_PATHS, checked_path


ANCHORS = {
    "preregistration": "a9a8738050770b270f792d554e6148fa09d3fb859a58b3c4a0a35f4cff3c3614",
    "result": "9bbe4273d4bd78478f4b3044f3c196082d668f99056ee9a9eb9b10b246250f68",
    "checkpoint": "1424ef3e4c622625e06d2296f247f758e376f42af63f62081e1831a222587ce6",
    "ledger_before": "4758f21060713e6da749c9073194de49795719440d972646be8be5e0e668b420",
    "ledger_after": "b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5",
}
EVIDENCE_PATHS = {
    "preregistration": smoke.REPORTS + "/preregistration.json",
    "result": smoke.REPORTS + "/result.json",
    "checkpoint": smoke.REPORTS + "/checkpoint.pt",
    "ledger_before": smoke.REPORTS + "/ledger_before.json",
}
LIVE_LEDGER = "ml/reports/rhythm_v1/sprint09/attempts.json"
LOCKFILE = "ml/requirements-ritmos.lock.txt"
INFRASTRUCTURE_PATHS = frozenset({
    "ml/src/rhythm/evaluation_guards.py", "ml/src/rhythm/operational_evaluation.py",
    "ml/src/rhythm/attempt_ledger.py", "ml/src/rhythm/cost_protocol.py",
    "ml/tests/run_issue120_safe_tests.py",
})
AUTHORIZED_PATHS = frozenset({
    *EVIDENCE_PATHS.values(), LIVE_LEDGER, LOCKFILE, CONTRACT_PATH,
    *smoke.IMPLEMENTATION, *SOURCE_PATHS, *INFRASTRUCTURE_PATHS, *HISTORICAL_PATHS.values(),
})
HISTORICAL_BUDGET = {
    "scientific_fits": {"used": 4, "maximum": 36},
    "technical_smoke": {"used": 2, "maximum": 11},
    "global_retries": {"used": 0, "maximum": 2},
    "qrs_configurations": {"used": 1, "maximum": 2},
}


def require_path(root: Path, relative: str) -> Path:
    """Allowlist antes de E/S, seguida de las guardas de rutas de #120."""
    if relative not in AUTHORIZED_PATHS:
        raise PermissionError("Ruta fuera de la allowlist histórica de #126.")
    path = checked_path(root, relative)
    if not path.is_file():
        raise FileNotFoundError("Falta una evidencia o autoridad autorizada: " + relative)
    return path


def _object(value, name):
    if not isinstance(value, dict):
        raise ValueError(name + " debe ser un objeto JSON.")
    return value


def _snapshot_sha(data):
    """Bytes del escritor de AttemptLedger, reconstruidos solo en memoria."""
    encoded = (json.dumps(data, sort_keys=True, ensure_ascii=False,
                          indent=2, allow_nan=False) + "\n").encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _check_history_sources(contract):
    specifications = contract.get("historical_ledger_sources")
    if not isinstance(specifications, list) or len(specifications) != 2:
        raise ValueError("Se requieren las dos procedencias históricas autorizadas.")
    if any(not isinstance(specification, dict) for specification in specifications):
        raise ValueError("Procedencia histórica de tipo incorrecto.")
    if ({specification.get("kind") for specification in specifications} != set(HISTORICAL_PATHS)
            or any(specification.get("path") != HISTORICAL_PATHS.get(specification.get("kind"))
                   for specification in specifications)):
        raise PermissionError("Procedencia histórica fuera de la allowlist.")
    return specifications


def verify_history(root: Path) -> dict:
    """Comprueba una instantánea coherente del ledger vivo sin exigir saldo fijo.

    Las identidades esperadas son constantes versionadas. El API admite una
    raíz únicamente para fixtures internos. El CLI no admite raíz, hashes ni
    rutas alternativos. Un fallo se devuelve explícitamente sin reparar nada.
    """
    phase = "authorized_paths"
    try:
        root = Path(root)
        # Incluye rutas de las funciones delegadas antes de que lean autoridades.
        for relative in sorted(AUTHORIZED_PATHS):
            require_path(root, relative)
        paths = {name: require_path(root, relative) for name, relative in EVIDENCE_PATHS.items()}
        live_path = require_path(root, LIVE_LEDGER)
        phase = "historical_anchors"
        observed = {name: smoke.sha(path) for name, path in paths.items()}
        if any(observed[name] != ANCHORS[name] for name in EVIDENCE_PATHS):
            raise ValueError("Una evidencia histórica difiere de su SHA anclado.")
        live_sha = smoke.sha(live_path)
        sealed = _object(smoke.read_json(paths["preregistration"]), "Preregistro")
        result = _object(smoke.read_json(paths["result"]), "Resultado")
        phase = "sealed_implementation_and_contract"
        config, contract = smoke.validate_seal(root, sealed)
        contract = _object(contract, "Contrato #120")
        if contract.get("future_ledger_path") != LIVE_LEDGER:
            raise PermissionError("El contrato declara un ledger no autorizado.")
        sources = _check_history_sources(contract)
        for specification in sources:
            require_path(root, specification["path"])
        phase = "ledger_chain"
        history = load_historical_consumption(root, sources)
        before = AttemptLedger(paths["ledger_before"], history).read()
        ledger = AttemptLedger(live_path, history)
        current = ledger.read()
        before_events, events = before["events"], current["events"]
        prefix_length = len(before_events)
        if events[:prefix_length] != before_events:
            raise ValueError("El historial anterior dejó de ser prefijo idéntico.")
        if ({key: value for key, value in current.items() if key != "events"}
                != {key: value for key, value in before.items() if key != "events"}):
            raise ValueError("Cabecera o histórico importado del ledger alterados.")
        if sealed.get("ledger_before_sha256") != ANCHORS["ledger_before"]:
            raise ValueError("El preregistro no referencia el ledger anterior anclado.")
        phase = "historical_attempt"
        selected = [event for event in events if event["attempt_id"] == smoke.ATTEMPT]
        if [event["state"] for event in selected] != ["RESERVED", "STARTED", "COMPLETED"]:
            raise ValueError("#126 no conserva exactamente RESERVED → STARTED → COMPLETED.")
        block_end = prefix_length + 3
        if events[prefix_length:block_end] != selected:
            raise ValueError("Los tres eventos históricos #126 cambiaron de posición.")
        if selected[0].get("preregistration") != sealed.get("entry"):
            raise ValueError("La reserva difiere del preregistro sellado.")
        terminal_result = _object(selected[-1].get("result"), "Resultado terminal del ledger")
        if terminal_result.get("result_sha256") != ANCHORS["result"]:
            raise ValueError("El evento COMPLETED no ancla el resultado histórico.")
        historical_snapshot = {**current, "events": events[:block_end]}
        if _snapshot_sha(historical_snapshot) != ANCHORS["ledger_after"]:
            raise ValueError("El snapshot histórico posterior a #126 difiere de su SHA anclado.")
        phase = "technical_evidence_cpu"
        smoke.validate_pass_evidence(result, paths["result"].parent, smoke.ATTEMPT)
        # Solo información: no se compara este saldo con las cotas históricas.
        phase = "observed_budget"
        observed_budget = ledger.budget()
        observed_retries = sum(event["state"] == "RESERVED"
                               and event.get("preregistration", {}).get("smoke_kind") == "retry"
                               for event in events)
        phase = "stable_read_snapshot"
        if smoke.sha(live_path) != live_sha:
            raise ValueError("El ledger cambió durante la lectura. No se acredita una instantánea incoherente.")
        if any(smoke.sha(path) != observed[name] for name, path in paths.items()):
            raise ValueError("Las evidencias cambiaron durante la verificación.")
        return {
            "HISTORICAL_TST_SMOKE_VERIFIED": "PASS", "attempt_id": smoke.ATTEMPT,
            "ledger_state": "COMPLETED", "technical_smoke": "SMOKE_PASS",
            "historical_hashes": {**observed, "ledger_after": ANCHORS["ledger_after"]},
            "live_ledger_sha256_observed": live_sha,
            "historical_event_prefix_length_before": prefix_length,
            "historical_event_prefix_length_through_completion": block_end,
            "subsequent_event_count": len(events) - block_end,
            "global_budget_observed": observed_budget,
            "global_retries_observed": observed_retries,
            "historical_budget_reference": json.loads(json.dumps(HISTORICAL_BUDGET)),
            "configuration_sha256": config["config_hash"],
            "checkpoint_validation": "weights_only_CPU_without_forward",
            "smoke_reexecuted": False, "science_fit": "NOT_PERFORMED",
            "s10_fit": "NOT_EVALUATED_BY_THIS_VERIFICATION",
        }
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, AttributeError) as error:
        return {
            "HISTORICAL_TST_SMOKE_VERIFIED": "FAIL", "attempt_id": smoke.ATTEMPT,
            "failure_phase": phase, "reason": type(error).__name__ + ": " + str(error),
            "smoke_reexecuted": False, "science_fit": "NOT_PERFORMED",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    result = verify_history(Path(__file__).resolve().parents[3])
    print(json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2))
    return 0 if result["HISTORICAL_TST_SMOKE_VERIFIED"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
