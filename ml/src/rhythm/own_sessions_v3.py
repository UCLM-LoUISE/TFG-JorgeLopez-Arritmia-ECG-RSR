"""Durable local v3 sessions, independent of all historical campaign ledgers.

SQLite transactions reserve each member before it is called. Session identities
are exclusive, previous journals are never reset, and interrupted reservations
remain visible. No signal arrays, reference annotations or weights are stored.
"""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

DIRECTORY = "private/own-nafib-v3-local/sessions"
SEEDS = (42, 43, 44)
SCOPE_KEYS = {"source_type", "source_ref", "signal_epoch_id", "clock_id", "channel_ref", "execution_id",
              "start_tick", "end_tick", "ticks_per_second", "max_windows", "expires_at_unix_ms", "purpose"}
IDENTITY_KEYS = {"model_id", "model_version", "service_revision", "manifest_sha256", "ensemble_sha256", "decision_policy_sha256"}


class SessionError(PermissionError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code):
    if not condition:
        raise SessionError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def now_ms():
    return int(time.time() * 1000)


def safe_id(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value) is not None, "own_v3_session_identifier")
    return value


def validate_scope(scope):
    require(isinstance(scope, dict), "own_v3_session_scope")
    native = scope.get("source_type") == "annotated_reference"
    require(set(scope) == SCOPE_KEYS | ({"record_id"} if native else set()), "own_v3_session_scope")
    if native:
        from .own_worker import DEVELOPMENT
        require(scope["record_id"] in DEVELOPMENT
                and scope.get("source_ref") == "mitbih_original/1.0.0/" + scope["record_id"],
                "own_v3_session_reserved_record")
    for key in ("source_type", "source_ref", "signal_epoch_id", "clock_id", "channel_ref", "execution_id", "purpose"):
        require(isinstance(scope[key], str) and 0 < len(scope[key]) <= 512 and "\x00" not in scope[key], "own_v3_session_scope_identity")
    require(scope["source_type"] in ("annotated_reference", "capture_replay", "live")
            and scope["purpose"] in ("verification", "manual_demo"), "own_v3_session_source")
    for key in ("start_tick", "end_tick", "ticks_per_second", "max_windows", "expires_at_unix_ms"):
        require(type(scope[key]) is int and 0 <= scope[key] <= 2**53 - 1, "own_v3_session_scope_time")
    duration = scope["end_tick"] - scope["start_tick"]
    frequency = scope["ticks_per_second"]
    maximum_seconds = 1800 if scope["source_type"] == "live" else 86400
    require(frequency > 0 and 0 < duration <= maximum_seconds * frequency,
            "own_v3_session_duration")
    require(scope["max_windows"] == math.ceil(duration / (10 * frequency))
            and 1 <= scope["max_windows"] <= maximum_seconds // 10,
            "own_v3_session_window_limit")
    remaining = scope["expires_at_unix_ms"] - now_ms()
    require(0 < remaining <= maximum_seconds * 1000 + 1000, "own_v3_session_expiry")


def _directory(root, relative, create=False):
    cursor = Path(root).resolve()
    for part in Path(relative).parts:
        require(part not in ("..", "/"), "own_v3_session_path")
        cursor /= part
        require(not cursor.is_symlink(), "own_v3_session_symlink")
        if create:
            cursor.mkdir(mode=0o700, exist_ok=True)
        require(cursor.is_dir(), "own_v3_session_directory")
    return cursor


def _regular(path):
    metadata = path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1, "own_v3_session_file_identity")


def _sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class Sessions:
    def __init__(self, root, identity):
        require(isinstance(identity, dict) and set(identity) == IDENTITY_KEYS, "own_v3_session_runtime_identity")
        self.root, self.identity = Path(root).resolve(), dict(identity)
        self.directory = _directory(self.root, DIRECTORY, create=True)

    def _path(self, session_id):
        return _directory(self.root, DIRECTORY + "/" + safe_id(session_id))

    @contextmanager
    def _connection(self, session_id):
        path = self._path(session_id) / "journal.sqlite3"
        _regular(path)
        for suffix in ("-journal", "-wal", "-shm"):
            auxiliary = Path(str(path) + suffix)
            if auxiliary.exists() or auxiliary.is_symlink():
                _regular(auxiliary)
        database = sqlite3.connect(f"file:{path}?mode=rw", uri=True, timeout=0, isolation_level=None)
        database.row_factory = sqlite3.Row
        try:
            database.execute("PRAGMA synchronous=FULL")
            database.execute("PRAGMA foreign_keys=ON")
            database.execute("BEGIN IMMEDIATE")
            identity = database.execute("SELECT identity FROM session").fetchone()
            require(identity is not None and json.loads(identity[0]) == self.identity, "own_v3_session_identity_changed")
            yield database
            database.execute("COMMIT")
        except BaseException:
            if database.in_transaction:
                database.execute("ROLLBACK")
            raise
        finally:
            database.close()

    def create(self, session_id, scope):
        safe_id(session_id); validate_scope(scope)
        directory = self.directory / session_id
        try:
            directory.mkdir(mode=0o700, exist_ok=False)
        except FileExistsError:
            raise SessionError("own_v3_session_already_exists") from None
        filename = directory / "journal.sqlite3"
        descriptor = os.open(filename, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        os.close(descriptor)
        database = sqlite3.connect(str(filename), isolation_level=None)
        try:
            database.execute("PRAGMA journal_mode=DELETE")
            database.execute("PRAGMA synchronous=FULL")
            database.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE session (session_id TEXT PRIMARY KEY, identity TEXT NOT NULL, scope TEXT NOT NULL,
                    status TEXT NOT NULL, created_ms INTEGER NOT NULL, reason TEXT);
                CREATE TABLE operations (operation_id TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL,
                    window_key TEXT UNIQUE NOT NULL, binding TEXT NOT NULL, status TEXT NOT NULL,
                    started_ms INTEGER NOT NULL, finished_ms INTEGER, reason TEXT);
                CREATE TABLE members (operation_id TEXT NOT NULL REFERENCES operations(operation_id),
                    seed INTEGER NOT NULL, ordinal INTEGER NOT NULL, status TEXT NOT NULL, started_ms INTEGER NOT NULL,
                    finished_ms INTEGER, evidence TEXT NOT NULL, details TEXT,
                    PRIMARY KEY(operation_id, seed));
            """)
            database.execute("INSERT INTO session VALUES (?,?,?,?,?,NULL)",
                             (session_id, canonical(self.identity), canonical(scope), "ACTIVE", now_ms()))
            database.execute("COMMIT")
        finally:
            database.close()
        _sync_dir(directory); _sync_dir(self.directory)
        return self.state(session_id)

    def _active(self, database, session_id):
        row = database.execute("SELECT * FROM session").fetchone()
        require(row["status"] == "ACTIVE", "own_v3_session_not_active")
        stop = self._path(session_id) / "STOP"
        require(not stop.exists() and not stop.is_symlink(), "own_v3_session_stopped")
        scope = json.loads(row["scope"])
        require(now_ms() < scope["expires_at_unix_ms"], "own_v3_session_expired")
        return scope

    def check(self, session_id):
        with self._connection(session_id) as database:
            self._active(database, session_id)

    def state(self, session_id):
        with self._connection(session_id) as database:
            row = database.execute("SELECT * FROM session").fetchone()
            status, scope = row["status"], json.loads(row["scope"])
            stop = self._path(session_id) / "STOP"
            if status == "ACTIVE" and (stop.exists() or stop.is_symlink()):
                status = "STOPPED"
            elif status == "ACTIVE" and now_ms() >= scope["expires_at_unix_ms"]:
                status = "EXPIRED"
            members = database.execute("SELECT COUNT(*) FROM members").fetchone()[0]
            operations = database.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
            running = database.execute("SELECT COUNT(*) FROM operations WHERE status='RUNNING'").fetchone()[0]
            return {"session_id": session_id, "status": status, "scope": scope, "member_forwards": members,
                    "operations": operations, "running_operations": running,
                    "accounting": "Durable reservations immediately before member invocation; interrupted attempts retained"}

    @contextmanager
    def execution_lock(self):
        filename = self.directory / "worker.lock"
        descriptor = os.open(filename, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            require(os.fstat(descriptor).st_nlink == 1, "own_v3_worker_lock_identity")
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SessionError("own_v3_worker_busy") from None
            yield
        finally:
            os.close(descriptor)

    def begin(self, session_id, request_id, operation_id, window, binding):
        safe_id(request_id); safe_id(operation_id)
        with self._connection(session_id) as database:
            scope = self._active(database, session_id)
            ensure_keys = ("source_ref", "signal_epoch_id", "clock_id", "channel_ref", "execution_id")
            require(all(window.get(key) == scope[key] for key in ensure_keys)
                    and window.get("identity", {}).get("source_type") == scope["source_type"]
                    and window.get("timebase", {}).get("ticks_per_second") == scope["ticks_per_second"]
                    and scope["start_tick"] <= window["start_tick"] < window["end_tick"] <= scope["end_tick"],
                    "own_v3_window_outside_session")
            if scope["source_type"] == "annotated_reference":
                require(window["identity"].get("record_id") == scope["record_id"], "own_v3_session_record_changed")
            count = database.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
            require(count < scope["max_windows"], "own_v3_session_source_finished")
            require(database.execute("SELECT COUNT(*) FROM operations WHERE status='RUNNING'").fetchone()[0] == 0,
                    "own_v3_session_busy_or_interrupted")
            # A different display/request id must not allow the same support twice.
            support = {key: value for key, value in binding.items() if key != "window_id"}
            window_key = hashlib.sha256(canonical(support).encode()).hexdigest()
            try:
                database.execute("INSERT INTO operations VALUES (?,?,?,?,?,?,NULL,NULL)",
                    (operation_id, request_id, window_key, canonical(binding), "RUNNING", now_ms()))
            except sqlite3.IntegrityError:
                raise SessionError("own_v3_duplicate_request_or_window") from None

    def reserve_member(self, session_id, operation_id, seed, evidence):
        with self._connection(session_id) as database:
            self._active(database, session_id)
            operation = database.execute("SELECT status FROM operations WHERE operation_id=?", (operation_id,)).fetchone()
            require(operation is not None and operation[0] == "RUNNING", "own_v3_operation_not_running")
            rows = database.execute("SELECT seed,status FROM members WHERE operation_id=? ORDER BY ordinal", (operation_id,)).fetchall()
            require(len(rows) < 3 and seed == SEEDS[len(rows)]
                    and all(row["seed"] == SEEDS[i] and row["status"] == "COMPLETED" for i, row in enumerate(rows)),
                    "own_v3_member_order_or_previous_failure")
            database.execute("INSERT INTO members VALUES (?,?,?,?,?,NULL,?,NULL)",
                (operation_id, seed, len(rows), "RUNNING", now_ms(), canonical(evidence)))

    def finish_member(self, session_id, operation_id, seed, status, details):
        require(status in ("COMPLETED", "FAILED", "CANCELLED"), "own_v3_member_terminal_status")
        with self._connection(session_id) as database:
            row = database.execute("SELECT status FROM members WHERE operation_id=? AND seed=?", (operation_id, seed)).fetchone()
            require(row is not None and row[0] == "RUNNING", "own_v3_member_not_running")
            database.execute("UPDATE members SET status=?,finished_ms=?,details=? WHERE operation_id=? AND seed=?",
                             (status, now_ms(), canonical(details), operation_id, seed))

    def finish(self, session_id, operation_id, status, reason=None):
        require(status in ("COMPLETED", "FAILED", "CANCELLED"), "own_v3_operation_terminal_status")
        with self._connection(session_id) as database:
            if status == "COMPLETED":
                self._active(database, session_id)
                rows = database.execute("SELECT seed,status FROM members WHERE operation_id=? ORDER BY ordinal", (operation_id,)).fetchall()
                require([(row["seed"], row["status"]) for row in rows] == [(seed, "COMPLETED") for seed in SEEDS],
                        "own_v3_incomplete_ensemble")
            changed = database.execute("UPDATE operations SET status=?,finished_ms=?,reason=? WHERE operation_id=? AND status='RUNNING'",
                                       (status, now_ms(), reason, operation_id)).rowcount
            require(changed == 1, "own_v3_operation_already_terminal")

    def stop(self, session_id, reason="explicit_stop"):
        stop = self._path(session_id) / "STOP"
        try:
            descriptor = os.open(stop, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "w") as stream:
                stream.write(reason + "\n"); stream.flush(); os.fsync(stream.fileno())
            _sync_dir(stop.parent)
        except FileExistsError:
            _regular(stop)
        with self._connection(session_id) as database:
            database.execute("UPDATE session SET status='STOPPED',reason=? WHERE status='ACTIVE'", (reason,))
        return self.state(session_id)
