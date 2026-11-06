"""Post-campaign, read-only recovery of already durable E4-C1 operations.

This revision is NOT the frozen pilot runner. It cannot prepare inputs, load a
model, reserve an attempt, retry a failed operation or continue computation.
SQLite is the result authority, anchored by its independently recorded SHA-256.
Outputs go into a new directory; historical artifacts are never overwritten.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sqlite3
import time

from .e4c1_pilot import canonical, file_sha256, object_sha256, predictor_input, require


REVISION = "e4c1_readonly_recovery/1.0.0"
TAU = 0.21533401574318606
SEEDS = (42, 43, 44)
OUTER_TIMES = ("read_seconds", "preparation_seconds", "total_seconds")
PUBLICATION_EXTRAS = {*OUTER_TIMES, "measured_rss_peak_bytes", "decision_certificate",
                      "preparation_identity", "trained_context_seconds",
                      "transfer_outside_training_length"}


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "e4c1_recovery_duplicate_json_key")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("e4c1_recovery_nonfinite_json")
    return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)


def _number(value, *, nonnegative=False):
    return (type(value) in (int, float) and math.isfinite(value)
            and (not nonnegative or value >= 0))


def _same(left, right):
    # Python equality aliases False/0 and True/1. Preserve JSON types as well.
    return canonical(left) == canonical(right)


def _expected_runtime(protocol, job):
    policy = protocol["decision_policy"]
    preparation = (policy["preparation_sha256"] if job["route"] == "original"
                   else protocol["preparation_sha256"][str(job["length_seconds"])])
    return {"code_sha256": object_sha256(protocol["code_sha256"]),
            "checkpoints": protocol["members"], "decision_policy_sha256": policy["sha256"],
            "tau_hex": policy["tau_hex"], "preparation_sha256": preparation,
            "hardware": protocol["conditions"], "dtype": "float32", "threads": 4}


def _certificate(result, policy):
    return {"rule": "math_fsum_cpu_afib_scores_mean3_strict_gt",
            "member_seeds": list(SEEDS), "score": result["ensemble_score"],
            "tau": policy["tau"], "tie": "N", "predicted_class": result["predicted_class"]}


def _validate_completed(operation, members, job, protocol, digest):
    operation_id, identity_key, identity_text, status, result_text = operation
    require(status == "COMPLETED", "e4c1_recovery_noncompleted_operation:" + status)
    identity, result = strict_json(identity_text), strict_json(result_text)
    require(identity_key == object_sha256(identity), "e4c1_recovery_identity_digest")
    require(identity.get("protocol_sha256") == digest
            and identity.get("support") == predictor_input(job)
            and identity.get("runtime") == _expected_runtime(protocol, job),
            "e4c1_recovery_identity_changed")
    require(all(key in result and _same(result[key], value) for key, value in job.items()),
            "e4c1_recovery_job_changed")
    require(result.get("operation_id") == operation_id and result.get("status") == status
            and result.get("protocol_sha256") == digest and result.get("reused") is False
            and result.get("identity_sha256") == identity_key,
            "e4c1_recovery_durable_identity_changed")
    require(identity.get("tensor_sha256") == result.get("tensor_sha256")
            and identity.get("preparation_metadata") == result.get("preparation"),
            "e4c1_recovery_preparation_changed")
    preparation = result["preparation"]
    expected_preparation = _expected_runtime(protocol, job)["preparation_sha256"]
    require(preparation.get("preparation_sha256") == expected_preparation
            and preparation.get("start_tick") == job["start_tick"]
            and preparation.get("end_tick") == job["end_tick"]
            and preparation.get("output_shape") == [360 * job["length_seconds"], 1]
            and preparation.get("tensor_sha256") == result["tensor_sha256"],
            "e4c1_recovery_support_or_preparation_changed")
    require(len(members) == 3 and [row[1] for row in members] == [0, 1, 2]
            and all(row[2] == "COMPLETED" for row in members),
            "e4c1_recovery_member_states")
    durable_members = [strict_json(row[3]) for row in members]
    require(_same(result.get("members"), durable_members), "e4c1_recovery_members_changed")
    for index, (member, frozen) in enumerate(zip(durable_members, protocol["members"])):
        require(all(key in member and _same(member[key], value) for key, value in frozen.items())
                and member.get("seed") == SEEDS[index]
                and member.get("member_index") == index
                and member.get("tensor_sha256") == result["tensor_sha256"],
                "e4c1_recovery_member_identity")
        scores, logits = member.get("scores"), member.get("logits")
        require(isinstance(scores, list) and len(scores) == 2
                and all(_number(value) and 0 <= value <= 1 for value in scores)
                and abs(math.fsum(scores) - 1) <= 2e-6
                and isinstance(logits, list) and len(logits) == 2
                and all(_number(value) for value in logits), "e4c1_recovery_member_values")
        # CPU float32 softmax can differ slightly from Python's double exp.
        shift = max(logits)
        exponentials = [math.exp(value - shift) for value in logits]
        denominator = math.fsum(exponentials)
        require(all(abs(score - value / denominator) <= 2e-6
                    for score, value in zip(scores, exponentials)),
                "e4c1_recovery_softmax_incoherent")
        require(_number(member.get("callback_wall_seconds"), nonnegative=True)
                and ("forward_seconds" not in member
                     or _number(member["forward_seconds"], nonnegative=True)),
                "e4c1_recovery_member_timing")
    scores = [float(member["scores"][1]) for member in durable_members]
    mean = math.fsum(scores) / 3.0
    require(result.get("member_scores") == scores and result.get("ensemble_score") == mean
            and result.get("predicted_class") == ("AFIB" if mean > TAU else "N"),
            "e4c1_recovery_decision_changed")
    expected_time = (math.fsum(member["forward_seconds"] for member in durable_members)
                     if all("forward_seconds" in member for member in durable_members) else None)
    require(result.get("inference_seconds") == expected_time
            and _number(result.get("operation_wall_seconds"), nonnegative=True),
            "e4c1_recovery_durable_timing")
    return result


def _validate_publication(row, durable, protocol, job):
    """Only the historical provenance bit may be normalized, never science."""
    require(isinstance(row, dict), "e4c1_recovery_publication_object")
    known_reuse = row.get("reused") is True
    normalized = {**row, "reused": durable["reused"]} if known_reuse else row
    require(all(key in normalized and _same(normalized[key], value) for key, value in durable.items()),
            "e4c1_recovery_cached_result_changed")
    require(set(row) - set(durable) <= PUBLICATION_EXTRAS,
            "e4c1_recovery_unrecognized_publication_field")
    for key in OUTER_TIMES:
        require(key not in row or row[key] is None or _number(row[key], nonnegative=True),
                "e4c1_recovery_publication_timing")
    require("measured_rss_peak_bytes" not in row or row["measured_rss_peak_bytes"] is None
            or type(row["measured_rss_peak_bytes"]) is int and row["measured_rss_peak_bytes"] >= 0,
            "e4c1_recovery_publication_rss")
    expected = {"preparation_identity": _expected_runtime(protocol, job)["preparation_sha256"],
                "trained_context_seconds": 10,
                "transfer_outside_training_length": job["length_seconds"] != 10,
                "decision_certificate": _certificate(durable, protocol["decision_policy"])}
    require(all(key not in row or row[key] == value for key, value in expected.items()),
            "e4c1_recovery_publication_identity")
    return known_reuse


def recover_existing(*, protocol_path, freeze_receipt_path, ledger_path, results_path,
                     output_directory, expected_protocol_sha256, expected_ledger_sha256):
    """Export existing COMPLETED operations; never run/reserve missing work.

    Callers supply independent protocol/closed-ledger digests from the preserved
    inventory. Missing JSONL publication is repaired from durable bytes. FAILED
    or RESERVED operations stop this helper, retaining their source states.
    Public run timings not in SQLite are preserved only if already published;
    otherwise they are explicitly null and identified in the sidecar receipt.
    """
    began = time.perf_counter()
    paths = {"protocol": Path(protocol_path), "freeze_receipt": Path(freeze_receipt_path),
             "ledger": Path(ledger_path)}
    results_path = None if results_path is None else Path(results_path)
    if results_path is not None:
        paths["results"] = results_path
    output_directory = Path(output_directory)
    require(not output_directory.exists() and not output_directory.is_symlink(),
            "e4c1_recovery_new_output_required")
    hashes_before = {key: file_sha256(path) for key, path in paths.items()}
    require(hashes_before["protocol"] == expected_protocol_sha256,
            "e4c1_recovery_protocol_hash_changed")
    require(hashes_before["ledger"] == expected_ledger_sha256,
            "e4c1_recovery_ledger_hash_changed")
    protocol, freeze = (strict_json(paths[key].read_text()) for key in ("protocol", "freeze_receipt"))
    require(freeze.get("protocol_sha256") == expected_protocol_sha256,
            "e4c1_recovery_protocol_receipt_changed")
    policy = protocol["decision_policy"]
    require(policy.get("tau") == TAU and policy.get("tau_hex") == TAU.hex()
            and policy.get("comparison") == ">" and policy.get("tie") == "N"
            and policy.get("member_seeds") == list(SEEDS)
            and [member["seed"] for member in protocol["members"]] == list(SEEDS),
            "e4c1_recovery_policy_changed")
    jobs = protocol["jobs"]
    require(len(jobs) == len({job["job_id"] for job in jobs}),
            "e4c1_recovery_duplicate_frozen_job")
    allowed = {job["job_id"]: job for job in jobs}
    budget = protocol["budget"]
    require(type(budget["ensemble_limit"]) is int and 1 <= budget["ensemble_limit"] <= 300
            and type(budget["member_limit"]) is int and 1 <= budget["member_limit"] <= 900,
            "e4c1_recovery_budget_invalid")
    # A live WAL/journal is not a closed, independently hashed input.
    ledger_path = paths["ledger"]
    require(not any(Path(str(ledger_path) + suffix).exists() for suffix in ("-wal", "-journal")),
            "e4c1_recovery_ledger_not_closed")
    connection = sqlite3.connect(ledger_path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only=ON")
        connection.execute("BEGIN")
        require(connection.execute("PRAGMA quick_check").fetchall() == [("ok",)],
                "e4c1_recovery_sqlite_integrity")
        campaign = connection.execute("SELECT protocol_sha256,ensemble_limit,member_limit FROM campaign").fetchall()
        require(campaign == [(expected_protocol_sha256, budget["ensemble_limit"], budget["member_limit"])],
                "e4c1_recovery_campaign_changed")
        operations = connection.execute("SELECT id,identity_key,identity_json,status,result_json FROM operations ORDER BY id").fetchall()
        all_members = connection.execute("SELECT id,operation_id,member_index,status,result_json FROM members ORDER BY id").fetchall()
        require(len(operations) <= budget["ensemble_limit"]
                and len(all_members) <= budget["member_limit"], "e4c1_recovery_budget_exceeded")
        require(len({row[1] for row in operations}) == len(operations),
                "e4c1_recovery_duplicate_operation_identity")
        durable_by_job, operation_ids = {}, {row[0] for row in operations}
        require(all(row[1] in operation_ids for row in all_members),
                "e4c1_recovery_orphan_member")
        for operation in operations:
            require(operation[3] == "COMPLETED", "e4c1_recovery_noncompleted_operation:" + operation[3])
            durable = strict_json(operation[4])
            job_id = durable.get("job_id")
            require(job_id in allowed, "e4c1_recovery_operation_outside_manifest")
            require(job_id not in durable_by_job, "e4c1_recovery_duplicate_operation_job")
            members = [(row[0], row[2], row[3], row[4]) for row in all_members if row[1] == operation[0]]
            members.sort(key=lambda row: row[1])
            durable_by_job[job_id] = _validate_completed(operation, members, allowed[job_id], protocol,
                                                        expected_protocol_sha256)
        events = connection.execute("SELECT kind,details FROM events ORDER BY id").fetchall()
        counts = {kind: sum(row[0] == kind for row in events) for kind in
                  ("ensemble_reserved", "ensemble_finished", "member_reserved", "result_reused")}
        require(counts["ensemble_reserved"] == len(operations)
                and counts["ensemble_finished"] == len(operations)
                and counts["member_reserved"] == len(all_members), "e4c1_recovery_event_counts")
    finally:
        connection.close()
    published, normalized_legacy = {}, []
    if results_path is not None:
        for line in results_path.read_text().splitlines():
            row = strict_json(line)
            job_id = row.get("job_id")
            require(job_id not in published, "e4c1_recovery_duplicate_result")
            require(job_id in durable_by_job, "e4c1_recovery_result_not_durable")
            if _validate_publication(row, durable_by_job[job_id], protocol, allowed[job_id]):
                normalized_legacy.append(job_id)
            published[job_id] = row
    exported, provenance = [], []
    for job in jobs:
        job_id = job["job_id"]
        if job_id not in durable_by_job:
            continue  # Report absent work; do NOT run or reserve it.
        durable = durable_by_job[job_id]
        row = {**durable, **{key: value for key, value in published.get(job_id, {}).items()
                           if key not in durable}}
        missing = [key for key in OUTER_TIMES if key not in row or row[key] is None]
        for key in OUTER_TIMES:
            row.setdefault(key, None)
        row.setdefault("measured_rss_peak_bytes", None)
        exported.append(row)
        provenance.append({"job_id": job_id, "operation_id": durable["operation_id"],
            "scientific_result_source": "unchanged_sqlite_completed_result",
            "publication_source": "existing_jsonl" if job_id in published else "recovered_from_sqlite",
            "legacy_reused_provenance_normalized": job_id in normalized_legacy,
            "missing_non_durable_timings": missing,
            "durable_result_sha256": object_sha256(durable)})
    hashes_after = {key: file_sha256(path) for key, path in paths.items()}
    require(hashes_after == hashes_before, "e4c1_recovery_source_changed_during_read")
    output_directory.mkdir(parents=True, exist_ok=False)
    output_path = output_directory / "results.jsonl"
    with output_path.open("x", encoding="utf-8") as stream:
        for row in exported:
            stream.write(canonical(row) + "\n")
    receipt = {"schema": REVISION, "utc": datetime.now(timezone.utc).isoformat(),
        "protocol_sha256": expected_protocol_sha256, "source_sha256": hashes_before,
        "output_sha256": file_sha256(output_path), "completed_exported": len(exported),
        "missing_unattempted_job_ids": [job["job_id"] for job in jobs if job["job_id"] not in durable_by_job],
        "recovered_unpublished_job_ids": [row["job_id"] for row in provenance
                                          if row["publication_source"] == "recovered_from_sqlite"],
        "normalized_legacy_provenance_job_ids": normalized_legacy,
        "source_ledger_counts": {"ensembles": len(operations), "members": len(all_members), **counts},
        "new_ensemble_reservations": 0, "new_member_reservations": 0, "member_callbacks": 0,
        "trained_forwards": 0, "source_files_unchanged": True,
        "recovery_wall_seconds": time.perf_counter() - began,
        "recovery_timing_is_inference_timing": False, "rows": provenance}
    with (output_directory / "recovery-receipt.json").open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protocol", "freeze-receipt", "ledger", "output-directory",
                 "expected-protocol-sha256", "expected-ledger-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--results", help="Existing JSONL; omit only when it never survived publication")
    args = parser.parse_args()
    receipt = recover_existing(protocol_path=args.protocol, freeze_receipt_path=args.freeze_receipt,
        ledger_path=args.ledger, results_path=args.results, output_directory=args.output_directory,
        expected_protocol_sha256=args.expected_protocol_sha256,
        expected_ledger_sha256=args.expected_ledger_sha256)
    print(json.dumps({key: receipt[key] for key in ("schema", "completed_exported",
        "new_ensemble_reservations", "new_member_reservations", "trained_forwards")}))


if __name__ == "__main__":
    main()
