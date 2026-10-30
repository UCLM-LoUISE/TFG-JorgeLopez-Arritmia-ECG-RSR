"""Durable, local v2 operation budget; standard library only.

Reservation is the consumption boundary and must precede model execution.
A process crash leaves RUNNING consumed and blocks further reservations. An
operator may close that same attempt as FAILED/STOPPED, never reserve it again.
This ledger is independent of frozen v1 and C142 budgets.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import uuid


SCHEMA = "own_nafib_durable_budget/2.0.0"
TERMINAL = frozenset({"COMPLETED", "FAILED", "STOPPED", "CANCELLED"})


class BudgetError(RuntimeError):
    """An operation cannot be performed against this durable budget."""


class BudgetStopped(BudgetError):
    """The local STOP marker prevents starting another operation."""


def _now():
    return datetime.now(timezone.utc).isoformat()


def _copy(value):
    # Reject NaN/infinity and non-JSON metadata before consuming an operation.
    return json.loads(json.dumps(value, allow_nan=False, sort_keys=True))


def _positive_int(value):
    return type(value) is int and value > 0


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


class DurableBudget:
    def __init__(self, directory, identity, stage_caps, max_total, allowed_ids=None):
        if not isinstance(identity, dict) or identity.get("campaign_id") != "own-nafib-20261030-v2":
            raise ValueError("v2 campaign identity required; v1/C142 cannot be reused")
        if identity.get("purpose") not in {"evaluation", "fits"}:
            raise ValueError("purpose must be evaluation or fits")
        if not isinstance(identity.get("preregistration_sha256"), str) or not re.fullmatch(
            r"[0-9a-f]{64}", identity["preregistration_sha256"]
        ):
            raise ValueError("preregistration_sha256 must identify the frozen preregistration")
        if not _positive_int(max_total) or not isinstance(stage_caps, dict) or not stage_caps:
            raise ValueError("positive max_total and nonempty stage_caps required")
        if any(not isinstance(k, str) or not k or not _positive_int(v) for k, v in stage_caps.items()):
            raise ValueError("stage names and positive integer capacities required")
        if sum(stage_caps.values()) > max_total:
            raise ValueError("stage capacities exceed max_total")
        if allowed_ids is not None:
            if not isinstance(allowed_ids, (list, tuple)) or any(
                not isinstance(key, str) or not key for key in allowed_ids
            ):
                raise ValueError("allowed_ids must be a list of nonempty operation IDs")
            if len(set(allowed_ids)) != len(allowed_ids) or len(allowed_ids) > max_total:
                raise ValueError("duplicate operation IDs or allowed_ids exceeds max_total")
        if identity["purpose"] == "fits" and (max_total > 6 or not allowed_ids):
            raise ValueError("fits require an exact allowlist and at most six attempts")
        raw_path = Path(directory).expanduser()
        if ".." in raw_path.parts:
            raise ValueError("parent traversal is not an admissible budget directory")
        self.directory = Path(os.path.abspath(raw_path))
        self.identity = _copy(identity)
        self.stage_caps = _copy(stage_caps)
        self.max_total = max_total
        self.allowed_ids = sorted(allowed_ids) if allowed_ids is not None else None

    def _directory(self, create=False):
        current = Path(self.directory.anchor)
        for part in self.directory.parts[1:]:
            current /= part
            if create:
                try:
                    current.mkdir(mode=0o700)
                except FileExistsError:
                    pass
            info = current.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                raise BudgetError("budget directory must contain only real directories")
        return os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)

    @staticmethod
    def _regular(fd, name, missing=False):
        try:
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            if missing:
                return False
            raise
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise BudgetError(f"{name} must be a regular file with one hard link")
        return True

    @contextmanager
    def _locked(self, create=False):
        directory_fd = self._directory(create=create)
        lock_fd = None
        try:
            self._regular(directory_fd, "budget.lock", missing=True)
            lock_fd = os.open("budget.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
                              0o600, dir_fd=directory_fd)
            if not stat.S_ISREG(os.fstat(lock_fd).st_mode) or os.fstat(lock_fd).st_nlink != 1:
                raise BudgetError("invalid budget lock")
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            # Detect replacement while waiting for another process's lock.
            locked = os.fstat(lock_fd)
            current = os.stat("budget.lock", dir_fd=directory_fd, follow_symlinks=False)
            if (locked.st_dev, locked.st_ino) != (current.st_dev, current.st_ino):
                raise BudgetError("budget lock replaced")
            yield directory_fd
        finally:
            if lock_fd is not None:
                os.close(lock_fd)
            os.close(directory_fd)

    def _stop(self, fd):
        return self._regular(fd, "STOP", missing=True)

    def _validate(self, state):
        if not isinstance(state, dict) or any(state.get(k) != v for k, v in {
            "schema": SCHEMA, "identity": self.identity, "stage_caps": self.stage_caps,
            "max_total": self.max_total, "allowed_ids": self.allowed_ids,
        }.items()):
            raise BudgetError("budget identity/configuration mismatch; reset is forbidden")
        reservations = state.get("reservations")
        if not isinstance(reservations, dict):
            raise BudgetError("invalid reservations")
        counts = dict.fromkeys(self.stage_caps, 0)
        running = 0
        for key, item in reservations.items():
            if (not isinstance(key, str) or not key or not isinstance(item, dict)
                    or item.get("key") != key or item.get("stage") not in self.stage_caps
                    or item.get("status") not in TERMINAL | {"RUNNING"}
                    or self.allowed_ids is not None and key not in self.allowed_ids):
                raise BudgetError("invalid or unauthorized persisted reservation")
            counts[item["stage"]] += 1
            running += item["status"] == "RUNNING"
        if (len(reservations) > self.max_total or running > 1
                or any(counts[k] > cap for k, cap in self.stage_caps.items())
                or type(state.get("consumed_total")) is not int
                or state["consumed_total"] != len(reservations)
                or state.get("consumed_by_stage") != counts
                or any(type(value) is not int for value in state.get("consumed_by_stage", {}).values())):
            raise BudgetError("persisted budget counters or concurrency are inconsistent")

    def _read(self, fd):
        self._regular(fd, "INITIALIZED")
        self._regular(fd, "state.json")
        state_fd = os.open("state.json", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        with os.fdopen(state_fd, "r", encoding="utf-8") as handle:
            if os.fstat(handle.fileno()).st_size > 128 * 1024 * 1024:
                raise BudgetError("budget state exceeds bounded size")
            try:
                state = json.load(handle, object_pairs_hook=_pairs,
                                  parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
            except (ValueError, TypeError) as exc:
                raise BudgetError("invalid persisted budget JSON") from exc
        self._validate(state)
        return state

    def _write(self, fd, state, exclusive=False):
        self._validate(state)
        payload = (json.dumps(state, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
        if len(payload) > 128 * 1024 * 1024:
            raise BudgetError("budget state exceeds bounded size")
        temp_name = f".budget-{uuid.uuid4().hex}.tmp"
        temp_fd = os.open(temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                          0o600, dir_fd=fd)
        try:
            with os.fdopen(temp_fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            if exclusive:
                os.link(temp_name, "state.json", src_dir_fd=fd, dst_dir_fd=fd,
                        follow_symlinks=False)
                os.unlink(temp_name, dir_fd=fd)
            else:
                self._regular(fd, "state.json")
                os.replace(temp_name, "state.json", src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
        finally:
            try:
                os.unlink(temp_name, dir_fd=fd)
            except FileNotFoundError:
                pass

    def initialize(self):
        """Create the ledger once; never replace an existing state, even empty."""
        with self._locked(create=True) as fd:
            if self._stop(fd):
                raise BudgetStopped("STOP prevents budget initialization")
            if self._regular(fd, "state.json", missing=True):
                raise FileExistsError("budget already initialized; reset is forbidden")
            # Fail closed if a previous initialization crashed or its state was
            # removed. This marker is never removed or replaced by this API.
            marker_fd = os.open("INITIALIZED", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                0o600, dir_fd=fd)
            with os.fdopen(marker_fd, "wb") as handle:
                handle.write((json.dumps(self.identity, sort_keys=True) + "\n").encode())
                handle.flush()
                os.fsync(handle.fileno())
            os.fsync(fd)
            state = {"schema": SCHEMA, "identity": self.identity, "stage_caps": self.stage_caps,
                     "max_total": self.max_total, "allowed_ids": self.allowed_ids,
                     "created_at": _now(), "consumed_total": 0,
                     "consumed_by_stage": dict.fromkeys(self.stage_caps, 0), "reservations": {}}
            self._write(fd, state, exclusive=True)
            return _copy(state)

    def reserve(self, stage, key, metadata=None):
        """Consume once, durably, before executing; only one RUNNING globally."""
        if stage not in self.stage_caps or not isinstance(key, str) or not key:
            raise BudgetError("unknown stage or invalid operation ID")
        if self.allowed_ids is not None and key not in self.allowed_ids:
            raise BudgetError("operation ID is not authorized")
        metadata = _copy({} if metadata is None else metadata)
        if not isinstance(metadata, dict):
            raise ValueError("metadata must be an object")
        with self._locked() as fd:
            state = self._read(fd)
            if self._stop(fd):
                raise BudgetStopped("STOP prevents reservation")
            if key in state["reservations"]:
                raise BudgetError("operation already consumed; retries are forbidden")
            if any(item["status"] == "RUNNING" for item in state["reservations"].values()):
                raise BudgetError("another operation is RUNNING; crash recovery cannot reset its consumption")
            if state["consumed_total"] >= self.max_total or state["consumed_by_stage"][stage] >= self.stage_caps[stage]:
                raise BudgetError("budget exhausted")
            state["reservations"][key] = {"key": key, "stage": stage, "status": "RUNNING",
                                           "reserved_at": _now(), "metadata": metadata}
            state["consumed_total"] += 1
            state["consumed_by_stage"][stage] += 1
            self._write(fd, state)
            if self._stop(fd):
                state["reservations"][key].update(status="STOPPED", finished_at=_now(),
                                                   details={"reason": "STOP immediately after reservation"})
                self._write(fd, state)
                raise BudgetStopped("STOP after durable reservation; attempt remains consumed")
            return key

    def finish(self, key, status, details=None):
        """Close one reserved attempt; failures and STOP never refund budget."""
        if status not in TERMINAL:
            raise ValueError("terminal status required")
        details = _copy({} if details is None else details)
        if not isinstance(details, dict):
            raise ValueError("details must be an object")
        with self._locked() as fd:
            state = self._read(fd)
            item = state["reservations"].get(key)
            if item is None or item["status"] != "RUNNING":
                raise BudgetError("only a RUNNING reservation can finish; terminal history is immutable")
            if self._stop(fd) and status == "COMPLETED":
                details = {**details, "requested_status": status, "reason": "STOP before durable completion"}
                status = "STOPPED"
            item.update(status=status, finished_at=_now(), details=details)
            self._write(fd, state)
            return _copy(item)

    def state(self):
        """Read and validate durable state, including after STOP or restart."""
        with self._locked() as fd:
            return _copy(self._read(fd))
