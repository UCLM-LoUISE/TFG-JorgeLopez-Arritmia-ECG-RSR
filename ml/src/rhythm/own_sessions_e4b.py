"""Prospective temporal bindings for V3 sessions; old journals stay unchanged."""
import math
import os
import sqlite3

from . import own_sessions_v3 as historical
from .own_temporal_v3 import eligible_windows, resolve_policy

TEMPORAL_KEYS = {"temporal_policy_ref", "grid_origin_tick"}


def validate_scope(scope):
    historical.require(isinstance(scope, dict), "own_v3_session_scope")
    present = TEMPORAL_KEYS.intersection(scope)
    if not present:
        historical.validate_scope(scope)
        return
    historical.require(present == TEMPORAL_KEYS, "own_v3_session_temporal_binding")
    policy = resolve_policy(scope["temporal_policy_ref"])
    base = {key: value for key, value in scope.items() if key not in TEMPORAL_KEYS}
    frequency, start, end = (scope.get(key) for key in ("ticks_per_second", "start_tick", "end_tick"))
    origin = scope.get("grid_origin_tick")
    historical.require(all(type(value) is int and 0 <= value <= 2**53 - 1 for value in (frequency, start, end, origin))
                       and frequency > 0, "own_v3_session_scope_time")
    # Preserve historical source, identity, duration and expiry validation.
    # Only the prospective operation cap has a different, exact grid rule.
    base["max_windows"] = math.ceil((end - start) / (10 * frequency))
    historical.validate_scope(base)
    native = scope["source_type"] == "annotated_reference"
    historical.require((frequency == 360 and origin == 0) if native else frequency == 1000,
                       "own_v3_session_temporal_profile")
    count = eligible_windows(start, end, frequency, origin, policy["ref"])
    historical.require(type(scope["max_windows"]) is int and scope["max_windows"] == count and count > 0,
                       "own_v3_session_window_limit")


class Sessions(historical.Sessions):
    def create(self, session_id, scope):
        historical.require(isinstance(scope, dict), "own_v3_session_scope")
        if not TEMPORAL_KEYS.intersection(scope):
            return super().create(session_id, scope)
        historical.safe_id(session_id)
        validate_scope(scope)
        directory = self.directory / session_id
        try:
            directory.mkdir(mode=0o700, exist_ok=False)
        except FileExistsError:
            raise historical.SessionError("own_v3_session_already_exists") from None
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
                (session_id, historical.canonical(self.identity), historical.canonical(scope), "ACTIVE", historical.now_ms()))
            database.execute("COMMIT")
        finally:
            database.close()
        historical._sync_dir(directory)
        historical._sync_dir(self.directory)
        return self.state(session_id)

    def validate_window_scope(self, session_id, window):
        with self._connection(session_id) as database:
            scope = self._active(database, session_id)
            if TEMPORAL_KEYS.intersection(scope):
                historical.require(window.get("temporal_policy_ref") == scope["temporal_policy_ref"]
                    and window.get("timebase", {}).get("grid_origin_tick") == scope["grid_origin_tick"],
                    "own_v3_session_temporal_mismatch")
            else:
                from .own_preparation_v2 import TEMPORAL_POLICY_REF
                historical.require(window.get("temporal_policy_ref") == TEMPORAL_POLICY_REF,
                                   "own_v3_session_temporal_mismatch")

    def begin(self, session_id, request_id, operation_id, window, binding):
        self.validate_window_scope(session_id, window)
        return super().begin(session_id, request_id, operation_id, window, binding)
