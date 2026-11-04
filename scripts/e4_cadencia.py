#!/usr/bin/env python3
"""Bounded E4-A study; explicit freeze/run/report, never an application hook."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml/src"))
DIRECTORY = ROOT / "private/e4-cadencia-afib"
FREEZE = DIRECTORY / "freeze.json"
BASE = "826bb7e2c7c71dad4bdacc7b03d9fa6517b8004b"
PROMPT_SHA = "1b09e8763a419cc89a63edef797e5b9881ec342c3d74e3c12259f6fd273f2da2"


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def freeze():
    if FREEZE.exists():
        raise RuntimeError("Freeze already exists; never overwrite experimental provenance")
    if git("branch", "--show-current") != "feat/estudio-cadencia-afib-e4":
        raise RuntimeError("Wrong study branch")
    if git("rev-parse", "HEAD") != BASE:
        raise RuntimeError("Unexpected base")
    subprocess.run(["git", "merge-base", "--is-ancestor", "1836cc8f62e5095dd430a2a14f2a175b0d3a19c7", BASE], check=True)
    from rhythm.e4_sources import audit_sources, DEVICE_CSV, DEVICE_METADATA
    from rhythm.own_worker_v3 import SELECTED, validate_manifest
    sources = audit_sources(ROOT)
    if sources["unique_windows"] != 14567 or sources["cache_reuses"] != 8748:
        raise RuntimeError("Source counts differ from the prospective protocol")
    selected_sha = sha(ROOT / SELECTED)
    manifest, policy, _ = validate_manifest(ROOT, SELECTED, selected_sha, weights=True)
    authorization = {
        "schema": "e4_cadence_authorization/1.0.0", "authorized": True,
        "purpose": "e4_cadence_study", "source": "user_request_2026-11-04",
        "prompt_sha256": PROMPT_SHA, "test_access": False, "training": False,
        "limits": {"operations": 18000, "member_forwards": 54000, "repeats": 300},
        "model_id": manifest["model_id"], "selection": sources["selection"],
        "production_policy_changes": False,
    }
    authorization_path = DIRECTORY / "authorization.json"
    files = dict(sources["files"])
    protected = git("ls-files", "frontend/src", "backend/src", "ml/src/rhythm", "ml/configs", "ml/data/splits", "docs/ml/demo_n_afib_e2_protocolo.md", "docs/ml/demo_n_afib_e2_guia.md").splitlines()
    relevant = ["docs/ml/e4_cadencia_protocolo.md", "scripts/e4_cadencia.py", "scripts/e4_figuras.py",
                "ml/src/rhythm/e4_runtime.py", "ml/src/rhythm/e4_sources.py", "ml/src/rhythm/e4_evaluation.py",
                "ml/tests/test_e4_runtime.py", "ml/tests/test_e4_sources.py", "ml/tests/test_e4_evaluation.py",
                DEVICE_CSV, DEVICE_METADATA,
                SELECTED, "ml/models/rhythm_v1/own_nafib_20261030_v3_local/decision-policy.json",
                *[m["checkpoint_path"] for m in manifest["members"]]]
    for name in [*protected, *relevant]:
        files[name] = sha(ROOT / name)
    from importlib.metadata import version
    environment = {name: version(name) for name in ("numpy", "scipy", "torch", "wfdb", "matplotlib", "psutil")}
    write_new(authorization_path, authorization)
    value = {
        "schema": "e4_cadence_freeze/1.0.0", "created_at": datetime.now(timezone.utc).isoformat(),
        "prompt_sha256": PROMPT_SHA,
        "base": BASE, "e3_commit": "1836cc8f62e5095dd430a2a14f2a175b0d3a19c7",
        "branch": git("branch", "--show-current"), "selection": sources["selection"],
        "sources": sources, "files": files, "protected_files": protected,
        "model_manifest_sha256": selected_sha, "model": manifest, "decision_policy": policy,
        "authority_sha256": sources["authority_sha256"],
        "experiment_authorization_path": str(authorization_path.relative_to(ROOT)),
        "experiment_authorization_sha256": sha(authorization_path),
        "max_operations": 18000, "max_member_forwards": 54000, "max_repeats": 300,
        "planned_unique": 14567, "planned_repeats": 48, "planned_member_forwards": 43845,
        "score_atol": 1e-7, "score_rtol": 1e-6, "tensor_parity": "exact_sha256",
        "temporal_scoring": {"grid_seconds": 1, "expiry": "availability+stride+8s; earlier replacement/end",
                            "queue_waiting": 8, "client_timeout_seconds": 8, "rpc_timeout_seconds": 30},
        "technical_repeat_order": [10, 2, 1, 1, 2, 10], "repeat_support_seconds": [10, 20],
        "device": {"scope": "technical_preparation_only", "forwards": 0},
        "environment": environment,
        "observations_before_freeze": {"ensemble_operations": 0, "member_forwards": 0},
    }
    write_new(FREEZE, value)
    print(json.dumps({"freeze_sha256": sha(FREEZE), "counts": sources["counts"], "planned_forwards": 43845}, indent=2))


def run():
    if not FREEZE.is_file():
        raise RuntimeError("Freeze the protocol first")
    if (DIRECTORY / "run-start.json").exists():
        raise RuntimeError("Campaign already started. Inspect its ledger; automatic retries are forbidden")
    frozen = read(FREEZE)
    for relative, expected in frozen["files"].items():
        if sha(ROOT / relative) != expected:
            raise RuntimeError(f"Frozen input changed: {relative}")
    from rhythm.e4_sources import iter_windows, device_audit
    from rhythm.e4_runtime import E4Runtime, ROW_KEYS
    write_new(DIRECTORY / "run-start.json", {"freeze_sha256": sha(FREEZE), "started_at": datetime.now(timezone.utc).isoformat(), "pid": os.getpid()})
    wall, cpu = time.perf_counter(), time.process_time()
    runtime = None
    counts = Counter()
    current = None
    try:
        runtime = E4Runtime(ROOT, FREEZE)
        with (DIRECTORY / "predictions.jsonl").open("x") as out, (DIRECTORY / "repeats.jsonl").open("x") as technical:
            for row, values, indices, frontier in iter_windows(ROOT, frozen):
                if row["record_id"] != current:
                    current = row["record_id"]
                    print(json.dumps({"record": current, "complete": sum(counts.values()), "elapsed_seconds": time.perf_counter()-wall}), flush=True)
                native_row = {key: row[key] for key in ROW_KEYS}
                result = runtime.infer(native_row, values, indices, frontier, production_preparation=row["start_tick"] % 3600 == 0)
                result["source_provenance"] = {key: row[key] for key in ("raw_sha256", "source_sha256", "raw_values_sha256") if key in row}
                out.write(json.dumps(result, allow_nan=False) + "\n"); out.flush()
                counts[result["status"]] += 1
                reason = result.get("reason", "")
                if result["status"] != "COMPLETED" and any(word in reason for word in
                        ("stop", "closed", "authority", "authorized", "frozen", "budget", "model_", "checkpoint", "parity", "journal", "interrupted", "busy")):
                    os.fsync(out.fileno())
                    raise RuntimeError(f"Campaign stopped without retry after preserved result: {reason}")
                if row["split"] == "validation" and row["start_tick"] == 3600:
                    for stride in frozen["technical_repeat_order"]:
                        repeated = runtime.infer(native_row, values, indices, frontier, repeat=True, production_preparation=True)
                        repeated["technical_schedule_label"] = stride
                        technical.write(json.dumps(repeated, allow_nan=False) + "\n"); technical.flush()
                        if repeated["status"] != "COMPLETED":
                            os.fsync(technical.fileno())
                            raise RuntimeError(f"Technical repetition failed; no automatic retry: {repeated.get('reason')}")
                if sum(counts.values()) % 100 == 0:
                    os.fsync(out.fileno())
            os.fsync(out.fileno()); os.fsync(technical.fileno())
        write_new(DIRECTORY / "device-preparation.json", device_audit(ROOT))
        stats = runtime.stats()
        if sum(counts.values()) != frozen["planned_unique"]:
            raise RuntimeError("Incomplete iterator coverage; do not mark the campaign complete")
        write_new(DIRECTORY / "run-completed.json", {
            "freeze_sha256": sha(FREEZE), "counts": counts, "ledger": stats,
            "wall_seconds": time.perf_counter()-wall, "process_cpu_seconds": time.process_time()-cpu,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "peak_rss_method": "Linux getrusage RUSAGE_SELF high water mark; includes imports and loading",
            "cold_load_seconds": runtime.cold_load_seconds,
            "predictions_sha256": sha(DIRECTORY / "predictions.jsonl"),
            "repeats_sha256": sha(DIRECTORY / "repeats.jsonl"),
            "finished_at": datetime.now(timezone.utc).isoformat(),
        })
        print(json.dumps({"completed": counts, "ledger": stats}, indent=2), flush=True)
    except BaseException as error:
        write_new(DIRECTORY / "run-failed.json", {"error": str(error), "type": type(error).__name__, "counts": counts,
            "ledger": runtime.stats() if runtime else None, "wall_seconds": time.perf_counter()-wall})
        raise
    finally:
        if runtime:
            runtime.close()


def report():
    from rhythm.e4_evaluation import evaluate
    frozen = read(FREEZE)
    rows = [json.loads(line) for line in (DIRECTORY / "predictions.jsonl").read_text().splitlines()]
    if not (DIRECTORY / "run-completed.json").exists():
        raise RuntimeError("Incomplete campaign: report failure before final evaluation")
    result = evaluate(frozen["selection"], frozen["sources"]["annotations"], rows)
    result["freeze_sha256"] = sha(FREEZE)
    result["run"] = read(DIRECTORY / "run-completed.json")
    write_new(DIRECTORY / "evaluation.json", result)
    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/e4_figuras.py")], check=True, cwd=ROOT)
    print("Evaluation and figures written; inspect all errors and limitations before recommendation.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("freeze", "run", "report"))
    args = parser.parse_args()
    {"freeze": freeze, "run": run, "report": report}[args.command]()


if __name__ == "__main__":
    main()
