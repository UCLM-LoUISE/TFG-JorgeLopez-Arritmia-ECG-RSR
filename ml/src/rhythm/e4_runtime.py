"""Bounded E4-A executor; the production temporal policy remains unchanged.

This is a new, explicitly authorized experimental temporal adapter, not a
production-session response. It reuses the immutable preparation arithmetic,
checkpoint validation, architecture and V3 decision. No dataset is read here.
Every attempted member is durably reserved before invocation; cache reads are
not offered by this executor and cannot be mistaken for measured inference.
"""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
import uuid

from .mitbih_library import read_authority
from .own_sessions_v3 import canonical
from .own_worker import DEVELOPMENT, VALIDATION, strict_json
from .own_worker_v3 import (MODEL_ID, SELECTED, SEEDS, check_stop,
                            decide_members, validate_manifest)

DIRECTORY = "private/e4-cadencia-afib"
ADAPTER_VERSION = "e4_native_10s_original_grid1s/1.0.0"
ROW_KEYS = frozenset(("record_id", "group_id", "split", "channel", "start_tick", "end_tick",
                      "ticks_per_second", "source_ref", "signal_epoch_id", "clock_id"))
MAXIMA = {"operations": 18000, "member_forwards": 54000, "repeats": 300}


class E4Error(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code):
    if not condition:
        raise E4Error(code)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def _integer(value):
    return type(value) is int and 0 <= value <= 2**53 - 1


def _hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _safe_path(root, relative, *, exists=True):
    require(isinstance(relative, str) and relative and not relative.startswith("/")
            and "\\" not in relative and all(part not in ("", ".", "..") for part in relative.split("/")),
            "e4_path_rejected")
    cursor = root
    for part in relative.split("/"):
        cursor /= part
        require(not cursor.is_symlink(), "e4_symlink_rejected")
    if exists:
        info = cursor.stat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "e4_file_identity")
    return cursor


def _signature(path):
    info = path.stat()
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _file_hash(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def validate_selection(selection):
    require(isinstance(selection, list) and bool(selection), "e4_selection_missing")
    seen = set()
    for item in selection:
        require(isinstance(item, dict), "e4_selection_schema")
        record = item.get("record_id")
        require(record in DEVELOPMENT, "e4_reserved_or_excluded_record")
        require(item.get("split") == ("validation" if record in VALIDATION else "train"),
                "e4_split_changed")
        group = "mitdb_subject_201_202" if record in ("201", "202") else "mitdb_subject_" + record
        require(item.get("group_id") == group, "e4_group_changed")
        require(type(item.get("channel")) is int and item["channel"] == 0
                and type(item.get("ticks_per_second")) is int and item["ticks_per_second"] == 360,
                "e4_reference_profile")
        require(_integer(item.get("start_tick")) and _integer(item.get("end_tick"))
                and item["end_tick"] - item["start_tick"] >= 3600, "e4_selection_range")
        require(record not in seen, "e4_duplicate_record_selection")
        seen.add(record)


def validate_native_row(row, indices, frontier_tick, selection):
    """Validate true original time and full support before touching amplitudes."""
    import numpy as np
    require(isinstance(row, dict) and set(row) == ROW_KEYS, "e4_row_schema")
    record = row["record_id"]
    require(record in DEVELOPMENT, "e4_reserved_or_excluded_record")
    selected = next((item for item in selection if item["record_id"] == record), None)
    require(selected is not None, "e4_source_not_selected")
    require(all(row[key] == selected[key] for key in ("group_id", "split", "channel", "ticks_per_second")),
            "e4_source_identity_changed")
    source = "mitbih_original/1.0.0/" + record
    require(row["source_ref"] == source and row["signal_epoch_id"] == source + "/epoch/0"
            and row["clock_id"] == source + "/clock/source-index", "e4_source_clock_epoch_changed")
    require(type(row["channel"]) is int and row["channel"] == 0
            and type(row["ticks_per_second"]) is int and row["ticks_per_second"] == 360,
            "e4_reference_profile")
    start, end = row["start_tick"], row["end_tick"]
    require(_integer(start) and _integer(end) and end - start == 3600 and end % 360 == 0,
            "e4_original_grid_or_duration")
    require(selected["start_tick"] <= start < end <= selected["end_tick"], "e4_window_outside_scope")
    require(_integer(frontier_tick) and end <= frontier_tick <= selected["end_tick"], "e4_window_not_closed")
    original_indices = np.asarray(indices)
    require(original_indices.ndim == 1 and original_indices.dtype.kind in "iu"
            and np.array_equal(original_indices, np.arange(start, end, dtype=np.int64)),
            "e4_incomplete_or_discontinuous_support")
    return selected


def prepare_native(row, values, indices, frontier_tick, selection, *, production_preparation=False):
    """New temporal guard, original timestamps, unchanged scientific arithmetic.

    Exact-size input makes future amplitudes inaccessible to preparation. For
    every aligned 10 s window, verify byte-identical parity with the complete
    production preparation entry point, without executing another network.
    """
    import numpy as np
    from .own_preparation import _array, _finish, prepare_mitbih
    validate_native_row(row, indices, frontier_tick, selection)
    raw = _array(values, "e4_native_values")
    require(raw.shape == (3600,), "e4_incomplete_native_support")
    metadata = {"source_id": row["source_ref"], "signal_epoch_id": row["signal_epoch_id"],
        "clock_id": row["clock_id"], "adapter": ADAPTER_VERSION, "raw_unit": "mV",
        "raw_channel": "MLII", "raw_sample_count": 3600, "start_tick": row["start_tick"],
        "end_tick": row["end_tick"], "ticks_per_second": 360, "grid_origin_tick": 0,
        "right_hold_points": 0, "right_hold_max_age_ms": 0.0, "left_context_used": False,
        "data_frontier_tick": frontier_tick, "required_frontier_tick": row["end_tick"],
        "production_session_response": False}
    result = _finish(raw, metadata)
    if row["start_tick"] % 3600 == 0:
        reference = prepare_mitbih(raw, window_start_tick=row["start_tick"], grid_origin_tick=0,
            source_id=row["source_ref"], signal_epoch_id=row["signal_epoch_id"], clock_id=row["clock_id"],
            data_complete_until_tick=frontier_tick)
        require(np.array_equal(result.tensor, reference.tensor)
                and result.tensor_sha256 == reference.tensor_sha256, "e4_preparation_parity_failed")
        result.metadata["production_tensor_parity"] = "EXACT"
        if production_preparation:
            reference.metadata.update(experimental_adapter=ADAPTER_VERSION,
                production_session_response=False, production_tensor_parity="EXACT",
                data_frontier_tick=frontier_tick, required_frontier_tick=row["end_tick"])
            return reference
    else:
        require(not production_preparation, "e4_production_temporal_guard_blocks_shift")
        result.metadata["production_tensor_parity"] = "NOT_COMMON_WINDOW"
    return result


class Ledger:
    """One durable campaign bound to one freeze; reopening never resets counts."""

    def __init__(self, root, freeze_sha256, limits):
        self.root, self.freeze_sha256, self.limits = Path(root).resolve(), freeze_sha256, dict(limits)
        require(_hash(freeze_sha256), "e4_freeze_hash")
        require(set(limits) == set(MAXIMA) and all(type(limits[k]) is int and 0 <= limits[k] <= MAXIMA[k]
                for k in MAXIMA) and limits["operations"] > 0 and limits["member_forwards"] > 0,
                "e4_budget_invalid")
        self.directory = self.root
        for part in DIRECTORY.split("/"):
            self.directory /= part
            require(not self.directory.is_symlink(), "e4_symlink_rejected")
            self.directory.mkdir(mode=0o700, exist_ok=True)
        self.filename = self.directory / "ledger.sqlite3"
        require(not self.filename.is_symlink(), "e4_symlink_rejected")
        descriptor = os.open(self.filename, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600) if not self.filename.exists() else None
        if descriptor is not None:
            os.close(descriptor)
        with self._connection(initial=True) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS campaign (freeze_sha256 TEXT PRIMARY KEY, limits TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS operations (operation_id TEXT PRIMARY KEY,
                    support_key TEXT NOT NULL, fingerprint TEXT NOT NULL, repeat INTEGER NOT NULL,
                    status TEXT NOT NULL, started_ns INTEGER NOT NULL, finished_ns INTEGER,
                    reason TEXT, result TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS primary_support ON operations(support_key) WHERE repeat=0;
                CREATE TABLE IF NOT EXISTS members (operation_id TEXT NOT NULL, seed INTEGER NOT NULL,
                    ordinal INTEGER NOT NULL, status TEXT NOT NULL, started_ns INTEGER NOT NULL,
                    finished_ns INTEGER, details TEXT, PRIMARY KEY(operation_id,seed),
                    FOREIGN KEY(operation_id) REFERENCES operations(operation_id));
                CREATE TABLE IF NOT EXISTS events (ordinal INTEGER PRIMARY KEY AUTOINCREMENT,
                    monotonic_ns INTEGER NOT NULL, kind TEXT NOT NULL, details TEXT NOT NULL);
            """)
            db.execute("BEGIN IMMEDIATE")
            stored = db.execute("SELECT * FROM campaign").fetchall()
            if not stored:
                db.execute("INSERT INTO campaign VALUES (?,?)", (freeze_sha256, canonical(limits)))
            else:
                require(len(stored) == 1 and tuple(stored[0]) == (freeze_sha256, canonical(limits)), "e4_ledger_freeze_changed")
            db.execute("COMMIT")

    @contextmanager
    def _connection(self, *, initial=False):
        _safe_path(self.root, DIRECTORY + "/ledger.sqlite3")
        for suffix in ("-journal", "-wal", "-shm"):
            path = Path(str(self.filename) + suffix)
            if path.exists() or path.is_symlink():
                _safe_path(self.root, str(path.relative_to(self.root)))
        db = sqlite3.connect(f"file:{self.filename}?mode=rw", uri=True, timeout=0, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA foreign_keys=ON")
            if not initial:
                db.execute("BEGIN IMMEDIATE")
                stored = db.execute("SELECT * FROM campaign").fetchall()
                require(len(stored) == 1 and tuple(stored[0]) == (self.freeze_sha256, canonical(self.limits)), "e4_ledger_freeze_changed")
            yield db
            if db.in_transaction:
                db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def check_stop(self):
        for name in ("STOP", "CLOSED"):
            target = self.directory / name
            require(not target.exists() and not target.is_symlink(), "e4_stopped")

    @contextmanager
    def execution_lock(self):
        paths = [(self.directory / "worker.lock", True),
                 (self.root / "private/own-nafib-v3-local/sessions/worker.lock", False)]
        descriptors = []
        try:
            for path, create in paths:
                if not create and not path.exists() and not path.is_symlink():
                    continue
                _safe_path(self.root, str(path.relative_to(self.root)), exists=not create)
                flags = os.O_NOFOLLOW | (os.O_RDWR | os.O_CREAT if create else os.O_RDONLY)
                descriptor = os.open(path, flags, 0o600)
                descriptors.append(descriptor)
                require(os.fstat(descriptor).st_nlink == 1, "e4_lock_identity")
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise E4Error("e4_worker_busy") from None
            self.check_stop()
            yield
        finally:
            for descriptor in reversed(descriptors):
                os.close(descriptor)

    def event(self, kind, details):
        with self._connection() as db:
            db.execute("INSERT INTO events(monotonic_ns,kind,details) VALUES (?,?,?)",
                       (time.monotonic_ns(), kind, canonical(details)))

    def begin(self, support_key, fingerprint, repeat):
        require(type(repeat) is bool, "e4_repeat_flag")
        self.check_stop()
        operation_id = uuid.uuid4().hex
        with self._connection() as db:
            require(db.execute("SELECT COUNT(*) FROM operations WHERE status='RUNNING'").fetchone()[0] == 0,
                    "e4_interrupted_or_running_operation")
            operations, repetitions = db.execute("SELECT COUNT(*),COALESCE(SUM(repeat),0) FROM operations").fetchone()
            members = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
            require(operations < self.limits["operations"] and members + 3 <= self.limits["member_forwards"], "e4_budget_exhausted")
            baseline = db.execute("SELECT fingerprint,status,result FROM operations WHERE support_key=? AND repeat=0", (support_key,)).fetchone()
            if repeat:
                require(repetitions < self.limits["repeats"], "e4_repeat_budget_exhausted")
                require(baseline is not None and baseline["status"] == "COMPLETED"
                        and baseline["fingerprint"] == canonical(fingerprint), "e4_repeat_not_identical_completed_support")
            else:
                require(baseline is None, "e4_duplicate_support_requires_cache")
            db.execute("INSERT INTO operations VALUES (?,?,?,?,?,?,NULL,NULL,NULL)",
                       (operation_id, support_key, canonical(fingerprint), int(repeat), "RUNNING", time.monotonic_ns()))
        return operation_id, json.loads(baseline["result"]) if repeat else None

    def reserve_member(self, operation_id, seed):
        self.check_stop()
        with self._connection() as db:
            operation = db.execute("SELECT status FROM operations WHERE operation_id=?", (operation_id,)).fetchone()
            require(operation is not None and operation[0] == "RUNNING", "e4_operation_not_running")
            members = db.execute("SELECT seed,status FROM members WHERE operation_id=? ORDER BY ordinal", (operation_id,)).fetchall()
            require(len(members) < 3 and seed == SEEDS[len(members)] and all(tuple(member) == (SEEDS[i], "COMPLETED")
                    for i, member in enumerate(members)), "e4_member_order_or_previous_failure")
            require(db.execute("SELECT COUNT(*) FROM members").fetchone()[0] < self.limits["member_forwards"], "e4_member_budget_exhausted")
            db.execute("INSERT INTO members VALUES (?,?,?,?,?,NULL,NULL)",
                       (operation_id, seed, len(members), "RESERVED", time.monotonic_ns()))

    def finish_member(self, operation_id, seed, status, details):
        require(status in ("COMPLETED", "FAILED", "CANCELLED"), "e4_member_terminal_status")
        with self._connection() as db:
            changed = db.execute("UPDATE members SET status=?,finished_ns=?,details=? WHERE operation_id=? AND seed=? AND status='RESERVED'",
                (status, time.monotonic_ns(), canonical(details), operation_id, seed)).rowcount
            require(changed == 1, "e4_member_not_reserved")

    def finish(self, operation_id, status, reason=None, result=None):
        require(status in ("COMPLETED", "FAILED", "CANCELLED"), "e4_terminal_status")
        with self._connection() as db:
            if status == "COMPLETED":
                self.check_stop()
                members = db.execute("SELECT seed,status FROM members WHERE operation_id=? ORDER BY ordinal", (operation_id,)).fetchall()
                require([tuple(member) for member in members] == [(seed, "COMPLETED") for seed in SEEDS], "e4_incomplete_ensemble")
            changed = db.execute("UPDATE operations SET status=?,finished_ns=?,reason=?,result=? WHERE operation_id=? AND status='RUNNING'",
                (status, time.monotonic_ns(), reason, canonical(result) if result is not None else None, operation_id)).rowcount
            require(changed == 1, "e4_operation_already_terminal")

    def stats(self):
        with self._connection() as db:
            operations = db.execute("SELECT COUNT(*),COALESCE(SUM(repeat),0) FROM operations").fetchone()
            statuses = {row[0]: row[1] for row in db.execute("SELECT status,COUNT(*) FROM operations GROUP BY status")}
            seeds = {str(seed): {row[0]: row[1] for row in db.execute("SELECT status,COUNT(*) FROM members WHERE seed=? GROUP BY status", (seed,))}
                     for seed in SEEDS}
            return {"freeze_sha256": self.freeze_sha256, "operations_reserved": operations[0],
                "repeated_operations_reserved": operations[1], "unique_operations_reserved": operations[0] - operations[1],
                "member_invocations_reserved": sum(sum(states.values()) for states in seeds.values()),
                "operations_by_status": statuses, "members_by_seed_and_status": seeds,
                "events": db.execute("SELECT COUNT(*) FROM events").fetchone()[0],
                "limits": self.limits,
                "accounting": "Durable reservation immediately before each invocation; interruption is not assumed completed."}


def _load_models(manifest, blobs):
    """The same checkpoint, CPU, precision and state checks as production V3."""
    import torch
    from .own_model import OwnRhythmNet
    torch.set_num_threads(4)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    models, originals = [], []
    origin = manifest["checkpoint_origin"]
    for member, blob in zip(manifest["members"], blobs):
        checkpoint = torch.load(io.BytesIO(blob), map_location="cpu", weights_only=True)
        require(checkpoint.get("schema") == "own_nafib_checkpoint/1.0.0"
                and all(checkpoint.get(key) == origin[key] for key in ("campaign_id", "config_sha256", "implementation"))
                and all(checkpoint.get(key) == member[key] for key in ("configuration", "seed", "epoch"))
                and checkpoint.get("preparation_sha256") == manifest["preparation"]["sha256"], "e4_checkpoint_metadata")
        state = checkpoint.get("state_dict")
        require(isinstance(state, dict) and all(isinstance(value, torch.Tensor)
                and (not value.is_floating_point() or value.dtype == torch.float32)
                and torch.isfinite(value).all() for value in state.values()), "e4_checkpoint_dtype_or_finiteness")
        model = OwnRhythmNet("C1").to(device="cpu", dtype=torch.float32)
        model.load_state_dict(state, strict=True)
        model.eval().requires_grad_(False)
        models.append(model)
        originals.append({key: value.clone() for key, value in model.state_dict().items()})
    require(len(models) == 3, "e4_three_members_required")
    return torch, models, originals


class E4Runtime:
    def __init__(self, root, freeze_path):
        self.root = Path(root).resolve()
        filename = Path(freeze_path)
        if filename.is_absolute():
            require(filename.is_relative_to(self.root), "e4_freeze_path")
            freeze_path = str(filename.relative_to(self.root))
        self.freeze_path = str(freeze_path)
        path = _safe_path(self.root, self.freeze_path)
        raw = path.read_bytes()
        self.freeze_sha256, self.freeze = digest(raw), strict_json(raw)
        self.closed = False
        freeze = self.freeze
        require(freeze.get("schema") == "e4_cadence_freeze/1.0.0", "e4_freeze_schema")
        validate_selection(freeze.get("selection"))
        self.limits = {"operations": freeze.get("max_operations"), "member_forwards": freeze.get("max_member_forwards"), "repeats": freeze.get("max_repeats")}
        require(all(type(self.limits[k]) is int and 0 <= self.limits[k] <= MAXIMA[k] for k in MAXIMA)
                and self.limits["operations"] > 0 and self.limits["member_forwards"] > 0, "e4_budget_invalid")
        require(_hash(freeze.get("model_manifest_sha256")) and _hash(freeze.get("authority_sha256")), "e4_frozen_authority_identity")
        self.atol, self.rtol = freeze.get("score_atol", 1e-7), freeze.get("score_rtol", 1e-6)
        require(type(self.atol) in (int, float) and type(self.rtol) in (int, float)
                and 0 <= self.atol <= 1e-7 and 0 <= self.rtol <= 1e-6, "e4_parity_tolerance")
        files = freeze.get("files")
        require(isinstance(files, dict) and "ml/src/rhythm/e4_runtime.py" in files, "e4_frozen_implementation_missing")
        self.file_signatures = {}
        for relative, expected in {**files, self.freeze_path: self.freeze_sha256}.items():
            require(_hash(expected), "e4_frozen_file_hash")
            target = _safe_path(self.root, relative)
            before = _signature(target)
            require(_file_hash(target) == expected and _signature(target) == before, "e4_frozen_file_changed")
            self.file_signatures[relative] = before
        authorization_path = freeze.get("experiment_authorization_path", DIRECTORY + "/authorization.json")
        authorization_raw = _safe_path(self.root, authorization_path).read_bytes()
        require(digest(authorization_raw) == freeze.get("experiment_authorization_sha256"), "e4_experiment_authorization_changed")
        self.authorization_path = authorization_path
        self.authorization_hash = digest(authorization_raw)
        authorization = strict_json(authorization_raw)
        require(authorization.get("schema") == "e4_cadence_authorization/1.0.0"
                and authorization.get("authorized") is True and authorization.get("purpose") == "e4_cadence_study"
                and authorization.get("source") == "user_request_2026-11-04"
                and authorization.get("model_id") == MODEL_ID
                and authorization.get("selection") == freeze["selection"]
                and authorization.get("production_policy_changes") is False
                and authorization.get("test_access") is False and authorization.get("training") is False
                and authorization.get("limits") == self.limits and _hash(authorization.get("prompt_sha256"))
                and authorization["prompt_sha256"] == freeze.get("prompt_sha256"),
                "e4_experiment_not_authorized")
        self.ledger = Ledger(self.root, self.freeze_sha256, self.limits)
        self.ledger.check_stop()
        self.model_load_started_monotonic_ns = time.monotonic_ns()
        started_cpu = time.process_time()
        self._check_files_and_sources()
        self.manifest, self.policy, blobs = validate_manifest(self.root, SELECTED, freeze["model_manifest_sha256"])
        from .own_preparation import PREPARATION_VERSION, preparation_hash
        require(self.manifest["preparation"] == {"version": PREPARATION_VERSION, "sha256": preparation_hash()}, "e4_preparation_runtime_changed")
        self.torch, self.models, self.original = _load_models(self.manifest, blobs)
        self.model_load_finished_monotonic_ns = time.monotonic_ns()
        self.cold_load_seconds = (self.model_load_finished_monotonic_ns - self.model_load_started_monotonic_ns) / 1e9
        self.cold_load_cpu_seconds = time.process_time() - started_cpu
        self.check_authority()
        self.ledger.event("runtime_loaded_without_forwards", {"cold_load_seconds": self.cold_load_seconds,
            "cold_load_cpu_seconds": self.cold_load_cpu_seconds, "members_loaded": 3})

    def _check_files_and_sources(self):
        require(not self.closed, "e4_runtime_closed")
        for relative, before in self.file_signatures.items():
            require(_signature(_safe_path(self.root, relative)) == before, "e4_frozen_file_changed")
        require(digest(_safe_path(self.root, self.authorization_path).read_bytes()) == self.authorization_hash,
                "e4_experiment_authorization_changed")
        _, grant, authority_hash = read_authority(self.root)
        require(authority_hash == self.freeze["authority_sha256"], "e4_source_authority_changed")
        for selected in self.freeze["selection"]:
            granted = next((item for item in grant["records"] if item["record_id"] == selected["record_id"]), None)
            require(granted is not None and granted["amplitudes"] is True and selected["channel"] in granted["channels"]
                    and selected["split"] == granted["split"] and granted["start_tick"] <= selected["start_tick"]
                    and selected["end_tick"] <= granted["end_tick"], "e4_source_not_authorized")
        self.ledger.check_stop()
        check_stop(self.root)

    def check_authority(self):
        self._check_files_and_sources()
        manifest, policy, _ = validate_manifest(self.root, SELECTED, self.freeze["model_manifest_sha256"])
        require(manifest == self.manifest and policy == self.policy, "e4_model_authority_changed")

    def _model_unchanged(self, index):
        model = self.models[index]
        require(not model.training and all(not parameter.requires_grad for parameter in model.parameters()), "e4_model_mode_changed")
        state = model.state_dict()
        require(set(state) == set(self.original[index]) and all(value.device.type == "cpu"
                and (not value.is_floating_point() or value.dtype == self.torch.float32)
                and self.torch.equal(self.original[index][key], value) for key, value in state.items()), "e4_model_state_changed")

    def _repeat_parity(self, baseline, result):
        require(baseline["tensor_sha256"] == result["tensor_sha256"]
                and baseline["predicted_class"] == result["predicted_class"], "e4_repeat_parity_failed")
        for left, right in zip(baseline["members"], result["members"]):
            require(left["seed"] == right["seed"] and left["checkpoint_sha256"] == right["checkpoint_sha256"], "e4_repeat_parity_failed")
            for field in ("logits", "scores"):
                require(len(left[field]) == len(right[field]) == 2 and all(math.isclose(a, b, rel_tol=self.rtol, abs_tol=self.atol)
                        for a, b in zip(left[field], right[field])), "e4_repeat_parity_failed")
        require(math.isclose(baseline["ensemble_score"], result["ensemble_score"], rel_tol=self.rtol, abs_tol=self.atol), "e4_repeat_parity_failed")

    def infer(self, row, values, indices, frontier_tick, repeat=False, production_preparation=False):
        """Return a measured experimental result; never a production response."""
        import numpy as np
        started, cpu_started = time.monotonic_ns(), time.process_time()
        trace = {"request_started_ns": started}
        preparation_seconds = combination_seconds = 0.0
        durations, members = [], []
        operation_id = active_seed = None
        attempted, terminal = 0, False
        result = {**row, "status": "UNAVAILABLE", "experiment": "E4-A", "experimental_adapter": ADAPTER_VERSION,
            "freeze_sha256": self.freeze_sha256, "model_id": MODEL_ID,
            "ensemble_sha256": self.manifest["ensemble_sha256"], "manifest_sha256": self.freeze["model_manifest_sha256"],
            "decision_policy_sha256": self.policy["sha256"], "preparation_sha256": self.manifest["preparation"]["sha256"],
            "repeat": repeat, "production_preparation": production_preparation, "production_session_response": False,
            "required_frontier_tick": row.get("end_tick"), "observed_frontier_tick": frontier_tick,
            "availability_clock": "monotonic_process; signal availability must be simulated separately"}
        try:
            with self.ledger.execution_lock():
                trace["lock_acquired_ns"] = time.monotonic_ns()
                self.check_authority()
                trace["preparation_started_ns"] = time.monotonic_ns()
                prepared = prepare_native(row, values, indices, frontier_tick, self.freeze["selection"],
                                          production_preparation=production_preparation)
                trace["preparation_finished_ns"] = time.monotonic_ns()
                preparation_seconds = (trace["preparation_finished_ns"] - trace["preparation_started_ns"]) / 1e9
                raw = np.asarray(values, dtype="<f8")
                fingerprint = {"row": row, "raw_sha256": digest(raw.tobytes(order="C")),
                    "indices_sha256": digest(np.asarray(indices, dtype="<i8").tobytes(order="C")),
                    "tensor_sha256": prepared.tensor_sha256, "preparation_sha256": self.manifest["preparation"]["sha256"],
                    "ensemble_sha256": self.manifest["ensemble_sha256"], "required_frontier_tick": row["end_tick"]}
                support_key = digest(canonical(row).encode())
                operation_id, baseline = self.ledger.begin(support_key, fingerprint, repeat)
                result.update(operation_id=operation_id, support_key=support_key, fingerprint=fingerprint,
                    tensor_sha256=prepared.tensor_sha256, preparation=prepared.metadata)
                tensor = self.torch.from_numpy(np.array(prepared.tensor, dtype=np.float32, copy=True)[None])
                original_tensor = tensor.clone()
                for index, (model, member) in enumerate(zip(self.models, self.manifest["members"])):
                    self.check_authority()
                    self._model_unchanged(index)
                    self.ledger.reserve_member(operation_id, member["seed"])
                    active_seed = member["seed"]
                    attempted += 1
                    member_started = time.monotonic_ns()
                    trace[f"member_{active_seed}_started_ns"] = member_started
                    try:
                        with self.torch.inference_mode():
                            logits = model(tensor)
                            scores = self.torch.softmax(logits, dim=1)
                    finally:
                        # Failed invocations consume time and quota too.
                        member_finished = time.monotonic_ns()
                        trace[f"member_{active_seed}_finished_ns"] = member_finished
                        durations.append((member_finished - member_started) / 1e9)
                    require(tuple(logits.shape) == (1, 2) and tuple(scores.shape) == (1, 2)
                            and self.torch.isfinite(logits).all() and self.torch.isfinite(scores).all(), "e4_member_output_invalid")
                    require(self.torch.equal(tensor, original_tensor), "e4_input_tensor_changed")
                    self._model_unchanged(index)
                    output = {key: member[key] for key in ("configuration", "seed", "epoch", "checkpoint_sha256")}
                    output.update(tensor_sha256=prepared.tensor_sha256, logits=logits[0].tolist(), scores=scores[0].tolist())
                    self.ledger.finish_member(operation_id, active_seed, "COMPLETED", output)
                    active_seed = None
                    self.check_authority()
                    members.append(output)
                combination_started = time.monotonic_ns()
                decision = decide_members(members, self.policy)
                combination_seconds = (time.monotonic_ns() - combination_started) / 1e9
                trace["ensemble_finished_ns"] = time.monotonic_ns()
                completed = {**result, **decision, "score": decision["ensemble_score"], "members": members,
                    "status": "COMPLETED", "member_forwards": attempted, "device": "cpu", "precision": "float32",
                    "threads": 4, "batch": 1, "model_state_unchanged": True, "clinical_confidence": False}
                if repeat:
                    self._repeat_parity(baseline, completed)
                    completed["repeat_parity"] = "PASS"
                self.check_authority()
                self.ledger.finish(operation_id, "COMPLETED", result=completed)
                terminal = True
                self.check_authority()  # A STOP after the final member still suppresses publication.
                trace["accepted_ns"] = time.monotonic_ns()
                result = completed
        except Exception as error:
            reason = getattr(error, "code", None) or str(error)
            if not isinstance(reason, str) or re.fullmatch(r"[A-Za-z0-9_]{1,160}", reason) is None:
                reason = "e4_operation_failed"
            cancelled = "stopped" in reason or "closed" in reason
            if operation_id is not None and not terminal:
                try:
                    if active_seed is not None:
                        self.ledger.finish_member(operation_id, active_seed, "CANCELLED" if cancelled else "FAILED", {"reason": reason})
                    self.ledger.finish(operation_id, "CANCELLED" if cancelled else "FAILED", reason=reason)
                except Exception:
                    reason += "_journal_terminal_unavailable"
            result.update(reason=reason, member_forwards=attempted, members=members)
            try:
                self.ledger.event("unavailable", {"operation_id": operation_id, "reason": reason,
                    "member_forwards_reserved": attempted, "post_completion_suppressed": terminal})
            except Exception:
                result["event_recording_failed"] = True
        trace["returned_ns"] = time.monotonic_ns()
        result["timing"] = {"clock": "time.monotonic_ns", "measurement": "offline_local_measured",
            "preparation_seconds": preparation_seconds, "member_inference_seconds": durations,
            "resident_inference_seconds": math.fsum(durations), "combination_seconds": combination_seconds,
            "total_seconds": (trace["returned_ns"] - started) / 1e9,
            "cpu_seconds": time.process_time() - cpu_started, "trace": trace,
            "total_scope": "authority checks, preparation, durable journal, members, combination; excludes RAW read, queue, transport and browser"}
        return result

    def stats(self):
        return {**self.ledger.stats(), "cold_load_seconds": self.cold_load_seconds,
            "cold_load_cpu_seconds": self.cold_load_cpu_seconds, "model_load_started_monotonic_ns": self.model_load_started_monotonic_ns,
            "model_load_finished_monotonic_ns": self.model_load_finished_monotonic_ns, "closed": self.closed}

    def close(self):
        if not self.closed:
            self.ledger.event("runtime_closed", {"monotonic_ns": time.monotonic_ns()})
            self.models = []
            self.original = []
            self.closed = True


# Short alias for the experiment runner; neither name exposes a production endpoint.
Runtime = E4Runtime
