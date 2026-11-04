#!/usr/bin/env python3
"""Read-only E4-A postprocessing. Never opens signals/checkpoints or runs V3."""
from __future__ import annotations

import argparse
import datetime
import gc
import hashlib
import importlib.abc
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml/src"))
BLOCKED = ("torch", "tensorflow", "wfdb", "rhythm.own_model",
           "rhythm.own_preparation", "rhythm.own_worker", "rhythm.e4_runtime",
           "rhythm.e4_sources", "rhythm.mitbih")


def blocked_import(fullname):
    return any(fullname == name or fullname.startswith(name + ".") or
               (name.startswith("rhythm.") and fullname.startswith(name)) for name in BLOCKED)


class NoInferenceImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if blocked_import(fullname):
            raise ImportError("E4-A2 forbids model/signal access: " + fullname)
        return None


def install_import_guard():
    if any(blocked_import(name) for name in sys.modules):
        raise RuntimeError("Start a clean interpreter without model/signal modules")
    if not any(isinstance(finder, NoInferenceImports) for finder in sys.meta_path):
        sys.meta_path.insert(0, NoInferenceImports())


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    with Path(path).open() as stream:
        return json.load(stream)


def write_new(path, value, *, compact=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False,
                  indent=None if compact else 2, separators=(",", ":") if compact else None)
        stream.write("\n")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def validate_paths(source, output):
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("E4-A input and E4-A2 output must be separate, non-nested directories")
    if not source.is_dir():
        raise ValueError("E4-A source evidence directory missing")


def validate_presentation_paths(source, output, figures, report):
    for protected in (source, ROOT / "artifacts/tfg/latencia_afib_e4"):
        for destination in (figures, report):
            if destination == protected or protected in destination.parents:
                raise ValueError("Presentation cannot write inside inherited E4-A evidence")
    if figures == output or output in figures.parents or figures in output.parents:
        raise ValueError("Visual and technical output directories must be separate")
    if output in report.parents or figures in report.parents:
        raise ValueError("Versionable report must be separate from generated outputs")


def inherited_state(output):
    path = output / "inherited-inventory.json"
    if not path.is_file():
        raise ValueError("Preserve and inventory inherited E4-A state before freezing")
    inventory = read(path)
    for field in ("inherited_public_files", "inherited_private_and_figures"):
        for name, expected in inventory[field].items():
            if sha(ROOT / name) != expected:
                raise ValueError("Inherited E4-A file changed: " + name)
    return inventory


def code_files():
    paths = [ROOT / "docs/ml/e4a2_cadencias_protocolo.md"]
    for pattern in ("ml/src/rhythm/e4a2_*.py", "ml/tests/test_e4a2_*.py", "scripts/e4a2_*.py"):
        paths.extend(sorted(ROOT.glob(pattern)))
    return {str(path.relative_to(ROOT)): sha(path) for path in paths}


def inventory(source, output):
    """Preserve the inherited working tree, without Git mutations or RAW reads."""
    from rhythm.e4a2_inputs import audit_inputs
    if output.exists():
        raise FileExistsError("Inventory destination already exists; inspect rather than replace it")
    audit = audit_inputs(source, ROOT)
    output.mkdir(parents=True)
    for name in audit["inherited_files"]:
        destination = output / "inherited-e4a" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
    paths = [source / name for name in audit["hashes"]]
    figures = ROOT / "artifacts/tfg/latencia_afib_e4"
    if figures.is_dir():
        paths.extend(path for path in figures.rglob("*") if path.is_file())
    names = {str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path): sha(path)
             for path in paths}
    write_new(output / "inherited-inventory.json", {
        "created_at": now(), "previous_branch": git("branch", "--show-current"),
        "head": git("rev-parse", "HEAD"), "inherited_public_files": audit["inherited_files"],
        "inherited_private_and_figures": names, "git_status_at_inventory": git("status", "--porcelain=v1"),
        "note": "Preserved evidence only; no commit, branch mutation, source signal or checkpoint access.",
    })
    print(json.dumps({"status": "INVENTORIED", "inherited_public_files": len(audit["inherited_files"])}))


def freeze(source, output):
    from rhythm.e4a2_inputs import audit_inputs
    from rhythm.e4a2_evaluation import planned_windows
    from rhythm.e4a2_tradeoffs import DIRECTIONS, STRIDES
    if (output / "plan.json").exists():
        raise FileExistsError("A2 plan already exists; do not overwrite or restart")
    inventory = inherited_state(output)
    audit = audit_inputs(source, ROOT, inventory["inherited_public_files"])
    planned = {}
    for stride in STRIDES:
        by_split = {}
        for selected in audit["selection"]:
            by_split[selected["split"]] = by_split.get(selected["split"], 0) + len(planned_windows(selected, stride))
        planned[str(stride)] = {**by_split, "total": sum(by_split.values())}
    expected = {"10": 1463, "8": 1825, "7": 2085, "5": 2923, "2": 7285, "1": 14567}
    if {s: row["total"] for s, row in planned.items()} != expected:
        raise ValueError("Planned counts differ from the declared protocol")
    prompt = Path("/home/jorgegmen/Escritorio/PROMPT_E4A2_CADENCIAS_5_7_8S_SIN_NUEVAS_INFERENCIAS_2026-11-04.txt")
    plan = {
        "schema": "e4a2-plan/1.0", "created_at": now(),
        "declaration": "Análisis exploratorio posterior a E4-A; usa predicciones y validation ya conocidas",
        "branch": git("branch", "--show-current"), "head": git("rev-parse", "HEAD"),
        "source_dir": str(source), "output_dir": str(output),
        "sources": audit, "selection": audit["selection"], "annotations": audit["annotations"],
        "code_sha256": code_files(), "inherited_inventory_sha256": sha(output / "inherited-inventory.json"),
        "user_prompt_sha256": sha(prompt) if prompt.is_file() else None,
        "context_seconds": 10, "strides_seconds": list(STRIDES), "phase": 0,
        "grid": "start=k*stride*ticks_per_second; end=start+10*ticks_per_second; complete original-clock supports only",
        "phase_sensitivity": "Not performed; phase 0 fixed before intermediate results",
        "planned_opportunities": planned, "new_model_operation_budget": 0,
        "new_checkpoint_load_budget": 0, "parity_atol": 1e-9, "parity_rtol": 1e-12,
        "queue_capacity": 8, "client_timeout_seconds": 8, "rpc_timeout_seconds": 30,
        "pareto_directions": DIRECTIONS,
        "pareto_delay_cohort": "Observed onset and no prior positive in any of six policies; same cohort for every option. Missing response ranks after finite delay, never assigned a numeric delay.",
        "historical_policy_unchanged": "10/10",
        "reproduction": "Preserved E4-A files and the new versionable scripts suffice; no training or private helper scripts.",
    }
    write_new(output / "plan.json", plan)
    write_new(output / "plan-receipt.json", {"created_at": now(),
              "plan_sha256": sha(output / "plan.json"), "new_model_forwards": 0})
    print(json.dumps({"status": "FROZEN", "plan_sha256": sha(output / "plan.json"),
                      "opportunities": planned, "new_forwards": 0}, ensure_ascii=False))


def read_verified_plan(source, output):
    receipt = read(output / "plan-receipt.json")
    if sha(output / "plan.json") != receipt["plan_sha256"]:
        raise ValueError("Frozen plan changed after its receipt")
    plan = read(output / "plan.json")
    contract = {"context_seconds": 10, "strides_seconds": [10, 8, 7, 5, 2, 1],
                "phase": 0, "new_model_operation_budget": 0, "new_checkpoint_load_budget": 0,
                "queue_capacity": 8, "client_timeout_seconds": 8, "rpc_timeout_seconds": 30,
                "parity_atol": 1e-9, "parity_rtol": 1e-12,
                "source_dir": str(source), "output_dir": str(output)}
    for name, expected in contract.items():
        if type(plan[name]) is not type(expected) or plan[name] != expected:
            raise ValueError("Invalid frozen A2 contract: " + name)
    for name in ("selection", "annotations"):
        if plan[name] != plan["sources"][name]:
            raise ValueError("Frozen inputs disagree with audited sources: " + name)
    return plan, receipt["plan_sha256"]


def check_plan(source, output):
    from rhythm.e4a2_inputs import audit_inputs
    plan, _ = read_verified_plan(source, output)
    if sha(output / "inherited-inventory.json") != plan["inherited_inventory_sha256"]:
        raise ValueError("Inherited inventory changed")
    inherited_state(output)
    for name, expected in plan["code_sha256"].items():
        if sha(ROOT / name) != expected:
            raise ValueError("Frozen A2 implementation changed: " + name)
    audit = audit_inputs(source, ROOT, plan["sources"]["inherited_files"])
    for field in ("hashes", "selection", "annotations", "model", "decision_policy", "accounting"):
        if audit[field] != plan["sources"][field]:
            raise ValueError("E4-A input changed: " + field)
    return plan, audit


def checked_completion(source, output):
    _, plan_hash = read_verified_plan(source, output)
    completed = read(output / "analysis-completed.json")
    if completed["plan_sha256"] != plan_hash:
        raise ValueError("Completed analysis belongs to another plan")
    if sha(output / "evaluation.json") != completed["evaluation_sha256"]:
        raise ValueError("A2 evaluation changed")
    return completed


def evaluate_saved(source, output):
    from rhythm.e4a2_inputs import load_predictions_checked
    from rhythm.e4a2_evaluation import evaluate, assert_historical_parity
    from rhythm.e4a2_tradeoffs import build_tradeoffs
    if any((output / name).exists() for name in ("analysis-start.json", "evaluation.json", "analysis-completed.json")):
        raise FileExistsError("Analysis already attempted; preserve its evidence, do not restart automatically")
    plan, audit = check_plan(source, output)
    _, plan_hash = read_verified_plan(source, output)
    started = time.perf_counter()
    write_new(output / "analysis-start.json", {"at": now(), "plan_sha256": plan_hash, "new_forwards": 0})
    try:
        saved = load_predictions_checked(source, audit)
        historical = read(source / "evaluation.json")
        reference = evaluate(plan["selection"], plan["annotations"], saved, strides=(10, 2, 1))
        parity = assert_historical_parity(reference, historical, atol=plan["parity_atol"], rtol=plan["parity_rtol"])
        write_new(output / "historical-parity.json", parity)
        del reference, historical
        gc.collect()
        result = evaluate(plan["selection"], plan["annotations"], saved)
        result["historical_parity"] = parity
        result["tradeoffs"] = build_tradeoffs(result["by_split"]["validation"])
        result["plan_sha256"] = plan_hash
        result["source_hashes"] = audit["hashes"]
        result["new_model_operations"] = 0
        result["historical_accounting_unchanged"] = audit["accounting"]
        write_new(output / "evaluation.json", result, compact=True)
        check_plan(source, output)
        if read_verified_plan(source, output)[1] != plan_hash:
            raise ValueError("Plan changed during analysis")
        completion = {"at": now(), "status": "COMPLETED", "plan_sha256": plan_hash,
                      "evaluation_sha256": sha(output / "evaluation.json"),
                      "historical_parity": parity,
                      "postprocessing_wall_seconds": time.perf_counter() - started,
                      "timing_note": "A2 analysis runtime, not new model latency or CPU/inference measurement",
                      "new_model_forwards": 0, "checkpoint_loads": 0,
                      "original_inputs_and_accounting_unchanged": True}
        write_new(output / "analysis-completed.json", completion)
        print(json.dumps(completion, ensure_ascii=False))
    except Exception as error:
        write_new(output / "analysis-failed.json", {"at": now(), "type": type(error).__name__,
                  "reason": str(error), "new_model_forwards": 0})
        raise


def render(source, output, figures, report):
    validate_presentation_paths(source, output, figures, report)
    plan, audit = check_plan(source, output)
    completed = checked_completion(source, output)
    if figures.exists() or report.exists():
        raise FileExistsError("Presentation destination already exists")
    from e4a2_presentacion import generate
    result = read(output / "evaluation.json")
    receipt = generate(result, plan, figures, report)
    receipt.update(plan_sha256=sha(output / "plan.json"), evaluation_sha256=completed["evaluation_sha256"],
                   files_sha256={str(path): sha(path) for path in figures.iterdir() if path.is_file()},
                   report_sha256=sha(report), new_forwards=0)
    check_plan(source, output)
    if read_verified_plan(source, output)[1] != completed["plan_sha256"]:
        raise ValueError("Plan changed during rendering")
    write_new(output / "presentation.json", receipt)
    print(json.dumps(receipt, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inventory", "freeze", "evaluate", "render", "verify"))
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--figures", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    install_import_guard()
    source, output = args.source.resolve(), args.output.resolve()
    validate_paths(source, output)
    if args.command == "inventory":
        inventory(source, output)
    elif args.command == "freeze":
        freeze(source, output)
    elif args.command == "evaluate":
        evaluate_saved(source, output)
    elif args.command == "render":
        if not args.figures or not args.report:
            parser.error("render requires --figures and --report")
        render(source, output, args.figures.resolve(), args.report.resolve())
    else:
        plan, audit = check_plan(source, output)
        completed = checked_completion(source, output)
        print(json.dumps({"status": "PASS", "new_model_forwards": 0,
                          "original_ledger": audit["accounting"]["ledger"],
                          "inherited_files_unchanged": len(audit["inherited_files"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
