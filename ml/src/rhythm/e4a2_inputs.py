"""Read-only E4-A evidence audit. No model, signal-reader or inference imports."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import stat


ARTIFACTS = (
    "freeze.json", "continuation-freeze.json", "run-completed.json",
    "closure-verification.json", "predictions.jsonl", "evaluation.json",
    "repeats.jsonl", "final-review.json", "ledger.sqlite3",
    "figures-presentation-manifest.json",
)
INHERITED = (
    "docs/ml/e4_cadencia_continuacion_tecnica.md", "docs/ml/e4_cadencia_protocolo.md",
    "docs/ml/e4_cadencia_resultados.md", "ml/src/rhythm/e4_evaluation.py",
    "ml/src/rhythm/e4_runtime.py", "ml/src/rhythm/e4_sources.py",
    "ml/tests/test_e4_evaluation.py", "ml/tests/test_e4_recovery.py",
    "ml/tests/test_e4_runtime.py", "ml/tests/test_e4_sources.py",
    "scripts/e4_cadencia.py", "scripts/e4_figuras.py", "scripts/e4_reanudar.py",
)
# Historical anchors already reported at E4-A closure. These are not model files.
ORIGINAL_HASHES = {
    "freeze.json": "b46926d0edbe7d1d2121b6f4c2878bb0d26cffcf4d868c6396dfd32b55f21550",
    "continuation-freeze.json": "cc468bcdba1e86284a187e239ff0542f193843395c21e1faec3ec30a314ca5d1",
    "predictions.jsonl": "3a91a3dacb22b6f52fd4eca7d2ba4452ff5283f3f4763bf2f605bb80ecc2a63f",
    "evaluation.json": "8c593e222e4a72627b9c93157896ad3079be28d65903a86285ad4329713029af",
    "repeats.jsonl": "e339b1c1a13ef672f36dfe4e76b9f1abc979b69e40f829ec603945ae93fd2ebe",
}
ROW_KEYS = ("record_id", "group_id", "split", "channel", "start_tick", "end_tick",
            "ticks_per_second", "source_ref", "signal_epoch_id", "clock_id")


class InputIntegrityError(ValueError):
    """Preserved evidence cannot support an interpretable postprocessing run."""


def require(condition, reason):
    if not condition:
        raise InputIntegrityError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _file(base, name):
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts, "input_path_outside_allowlist")
    current = Path(base)
    require(not current.is_symlink(), "input_symlink")
    for part in relative.parts:
        current /= part
        require(not current.is_symlink(), "input_symlink")
    info = current.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "input_not_single_regular_file")
    return current


def _signature(path):
    info = path.stat()
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def file_sha256(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def _json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(), object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(InputIntegrityError("nonfinite_json")))


def _validate_row(row, audit, *, repeated=False):
    selected = next((item for item in audit["selection"] if item["record_id"] == row.get("record_id")), None)
    require(selected is not None, "prediction_record_outside_scope")
    for key in ("group_id", "split", "channel", "ticks_per_second", "source_ref", "signal_epoch_id", "clock_id"):
        require(row.get(key) == selected[key], "prediction_source_identity_changed:" + key)
    start, end = row.get("start_tick"), row.get("end_tick")
    require(type(start) is int and type(end) is int and end - start == 3600 and start % 360 == 0,
            "prediction_not_native_10s_grid")
    require(selected["start_tick"] <= start < end <= selected["end_tick"], "prediction_outside_authorized_range")
    require(type(row.get("observed_frontier_tick")) is int
            and type(row.get("required_frontier_tick")) is int
            and row["observed_frontier_tick"] == row["required_frontier_tick"] == end,
            "prediction_frontier_missing_or_contradictory")
    model, policy = audit["model"], audit["decision_policy"]
    expected = {"freeze_sha256": audit["hashes"]["freeze.json"], "model_id": model["model_id"],
                "ensemble_sha256": model["ensemble_sha256"], "manifest_sha256": audit["model_manifest_sha256"],
                "preparation_sha256": model["preparation"]["sha256"], "decision_policy_sha256": policy["sha256"]}
    require(all(row.get(key) == value for key, value in expected.items()), "prediction_model_identity_changed")
    require(row.get("repeat") is repeated and row.get("production_session_response") is False,
            "prediction_repeat_or_production_identity")
    native = {key: row[key] for key in ROW_KEYS}
    require(row.get("support_key") == hashlib.sha256(canonical(native).encode()).hexdigest(), "prediction_support_key")
    fingerprint = row.get("fingerprint", {})
    require(fingerprint.get("row") == native and fingerprint.get("required_frontier_tick") == end,
            "prediction_fingerprint_identity")
    require(fingerprint.get("tensor_sha256") == row.get("tensor_sha256")
            and fingerprint.get("preparation_sha256") == expected["preparation_sha256"]
            and fingerprint.get("ensemble_sha256") == expected["ensemble_sha256"], "prediction_fingerprint_tensor")
    preparation = row.get("preparation", {})
    require(preparation.get("start_tick") == start and preparation.get("end_tick") == end
            and preparation.get("tensor_sha256") == row.get("tensor_sha256")
            and preparation.get("preparation_sha256") == expected["preparation_sha256"]
            and preparation.get("output_shape") == [3600, 1]
            and preparation.get("output_dtype") == "float32", "prediction_preparation_changed")
    if not repeated:
        provenance = row.get("source_provenance", {})
        require(provenance.get("source_sha256") == selected["source_sha256"]
                and provenance.get("raw_sha256") == selected["raw_sha256"], "prediction_source_hash_changed")
    members = row.get("members", [])
    require(isinstance(members, list) and len(members) <= 3, "prediction_member_count")
    for member, frozen in zip(members, model["members"]):
        require(all(member.get(key) == frozen[key] for key in ("seed", "configuration", "epoch", "checkpoint_sha256"))
                and member.get("tensor_sha256") == row.get("tensor_sha256"), "prediction_member_identity_changed")
        require(all(isinstance(member.get(key), list) and len(member[key]) == 2
                    and all(type(value) in (int, float) and math.isfinite(value) for value in member[key])
                    for key in ("scores", "logits")), "prediction_invalid_member_values")
    if row.get("status") == "COMPLETED":
        require(len(members) == 3 and row.get("member_forwards") == 3, "prediction_incomplete_completed_ensemble")
        score = math.fsum(float(member["scores"][1]) for member in members) / 3.0
        label = "AFIB" if score > policy["tau"] else "N"
        require(row.get("score") == row.get("ensemble_score") == score
                and row.get("predicted_class") == label, "prediction_decision_changed")
    else:
        require(row.get("status") == "UNAVAILABLE" and row.get("score") is None
                and row.get("predicted_class") is None and row.get("member_forwards") == len(members),
                "prediction_unavailable_fabricated_or_unknown")
    timing = row.get("timing", {})
    total = timing.get("total_seconds")
    require(timing.get("measurement") == "offline_local_measured" and type(total) in (int, float)
            and math.isfinite(total) and total >= 0, "prediction_invalid_measured_cost")
    return row["record_id"], start, end


def _scan_predictions(source_dir, audit, *, collect):
    path = _file(source_dir, "predictions.jsonl")
    before = _signature(path)
    require(file_sha256(path) == audit["hashes"]["predictions.jsonl"], "predictions_hash_changed")
    seen, operations, counts, total_members, rows = set(), set(), Counter(), 0, []
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            key = _validate_row(row, audit)
            require(key not in seen, "duplicate_prediction_support")
            require(row.get("operation_id") not in operations, "duplicate_prediction_operation")
            seen.add(key)
            operations.add(row.get("operation_id"))
            counts[row["status"]] += 1
            total_members += row["member_forwards"]
            if collect:
                rows.append(row)
    expected = {(item["record_id"], start, start + 3600) for item in audit["selection"]
                for start in range(((item["start_tick"] + 359) // 360) * 360, item["end_tick"] - 3600 + 1, 360)}
    require(seen == expected, "historical_dense_support_missing_or_extra")
    require(_signature(path) == before and file_sha256(path) == audit["hashes"]["predictions.jsonl"],
            "predictions_changed_during_read")
    return rows, {"unique_windows": len(seen), "output_status": dict(counts), "unique_member_forwards": total_members,
                  "dense_missing": 0, "dense_extra": 0, "frontier_equality": "PASS_ALL"}


def _ledger(source_dir):
    path = _file(source_dir, "ledger.sqlite3")
    require(not any(Path(str(path) + suffix).exists() or Path(str(path) + suffix).is_symlink()
                    for suffix in ("-journal", "-wal", "-shm")), "ledger_sidecar_present")
    # Caller must first verify no host writer. Immutable RO never creates a journal.
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        operations, repeated, unique = connection.execute("SELECT COUNT(*),SUM(repeat),SUM(1-repeat) FROM operations").fetchone()
        members = connection.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        statuses = dict(connection.execute("SELECT status,COUNT(*) FROM operations GROUP BY status"))
        member_statuses = dict(connection.execute("SELECT status,COUNT(*) FROM members GROUP BY status"))
        last = connection.execute("SELECT ordinal,monotonic_ns,kind FROM events ORDER BY ordinal DESC LIMIT 1").fetchone()
        campaign = connection.execute("SELECT freeze_sha256,limits FROM campaign").fetchall()
        require(statuses.get("RUNNING", 0) == 0 and member_statuses.get("RESERVED", 0) == 0
                and last is not None and last[2] == "runtime_closed", "ledger_not_closed")
        return {"operations": operations, "repeats": repeated, "unique_operations": unique,
                "member_forwards": members, "operation_status": statuses, "member_status": member_statuses,
                "last_event": list(last), "campaign": [list(row) for row in campaign]}
    finally:
        connection.close()


def _repetitions(source_dir, audit):
    """Reconcile technical operations separately; never return them as samples."""
    counts, members, operations = Counter(), 0, set()
    with _file(source_dir, "repeats.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            _validate_row(row, audit, repeated=True)
            require(row.get("operation_id") not in operations, "duplicate_technical_operation")
            operations.add(row.get("operation_id"))
            counts[row["status"]] += 1
            members += row["member_forwards"]
    return {"operations": len(operations), "output_status": dict(counts), "member_forwards": members}


def audit_inputs(source_dir, repo_root, expected_inherited=None):
    """Audit only preserved files, after the caller verifies the host writer absent.

    No RAW/checkpoint is opened, including those enumerated in the old freeze.
    Existing failures remain unavailable. A broken historical archive is an
    integrity error; hypothetical MISSING results belong to evaluator fixtures.
    """
    source_dir, repo_root = Path(source_dir), Path(repo_root)
    require(source_dir.resolve() == (repo_root / "private/e4-cadencia-afib").resolve(), "unexpected_source_directory")
    paths = {name: _file(source_dir, name) for name in ARTIFACTS}
    signatures = {name: _signature(path) for name, path in paths.items()}
    hashes = {name: file_sha256(path) for name, path in paths.items()}
    require(all(hashes.get(name) == expected for name, expected in ORIGINAL_HASHES.items()), "historical_anchor_mismatch")
    frozen, amendment, completed, closure, review = [_json(paths[name]) for name in (
        "freeze.json", "continuation-freeze.json", "run-completed.json", "closure-verification.json", "final-review.json")]
    require(amendment["original_freeze_sha256"] == completed["freeze_sha256"] == closure["freeze_sha256"] == hashes["freeze.json"],
            "freeze_chain_mismatch")
    require(completed["continuation_sha256"] == hashes["continuation-freeze.json"]
            and completed["predictions_sha256"] == hashes["predictions.jsonl"]
            and completed["repeats_sha256"] == hashes["repeats.jsonl"], "completion_hash_chain_mismatch")
    require(closure.get("status") == "PASS_WITH_RETAINED_FAILURES" and closure.get("interrupted_campaign_reconciled") is True,
            "closure_not_verified")
    inherited = review["new_public_files"]
    require(set(inherited) == set(INHERITED), "inherited_file_inventory_changed")
    if expected_inherited is not None:
        require(dict(expected_inherited) == inherited, "inherited_baseline_changed")
    inherited_paths = {name: _file(repo_root, name) for name in inherited}
    require(all(file_sha256(inherited_paths[name]) == value for name, value in inherited.items()), "inherited_file_changed")
    require(all(name in inherited and inherited[name] == value for name, value in amendment["files"].items()),
            "amendment_code_chain_mismatch")
    audit = {"hashes": hashes, "input_stats": signatures, "selection": frozen["selection"],
             "annotations": frozen["sources"]["annotations"], "model": frozen["model"],
             "decision_policy": frozen["decision_policy"], "model_manifest_sha256": frozen["model_manifest_sha256"],
             "authority_sha256": frozen["authority_sha256"], "inherited_files": dict(inherited),
             "source_dir": str(source_dir.resolve())}
    require(frozen["selection"] == frozen["sources"]["selection"], "selection_chain_mismatch")
    require(set(audit["annotations"]) == {item["record_id"] for item in audit["selection"]}, "annotation_record_scope")
    _, accounting = _scan_predictions(source_dir, audit, collect=False)
    repetitions = _repetitions(source_dir, audit)
    ledger = _ledger(source_dir)
    require(accounting["unique_windows"] == frozen["planned_unique"] == closure["unique_windows"] == ledger["unique_operations"]
            and accounting["output_status"] == completed["counts"], "unique_accounting_mismatch")
    require(ledger["operations"] == closure["operations"] == completed["ledger"]["operations_reserved"]
            and ledger["member_forwards"] == closure["member_forwards"] == completed["ledger"]["member_invocations_reserved"]
            and ledger["repeats"] == frozen["planned_repeats"] == closure["repeats"], "ledger_accounting_mismatch")
    require(repetitions["operations"] == ledger["repeats"]
            and accounting["unique_member_forwards"] + repetitions["member_forwards"] == ledger["member_forwards"],
            "technical_repetition_accounting_mismatch")
    require(len(ledger["campaign"]) == 1 and ledger["campaign"][0][0] == hashes["freeze.json"], "ledger_freeze_mismatch")
    require(ledger["operation_status"] == completed["ledger"]["operations_by_status"], "ledger_terminal_status_mismatch")
    accounting["ledger"] = ledger
    accounting["technical_repetitions_excluded"] = repetitions
    audit["accounting"] = accounting
    for name, path in paths.items():
        require(_signature(path) == signatures[name] and file_sha256(path) == hashes[name], "input_changed_during_audit:" + name)
    require(all(file_sha256(inherited_paths[name]) == value for name, value in inherited.items()), "inherited_file_changed_during_audit")
    return audit


def load_predictions_checked(source_dir, audit):
    """Return original unique responses only; repeats never enter evaluation."""
    require(str(Path(source_dir).resolve()) == audit["source_dir"], "prediction_source_directory_changed")
    rows, accounting = _scan_predictions(source_dir, audit, collect=True)
    for key, value in accounting.items():
        require(audit["accounting"][key] == value, "prediction_accounting_changed")
    return rows
