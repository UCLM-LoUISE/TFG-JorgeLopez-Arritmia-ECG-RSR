"""Durable E4-C2 profile bindings; immutable old journals remain readable."""
import math
import os
import sqlite3

from . import own_sessions_v3 as historical
from . import own_sessions_e4b as cadence
from .own_temporal_e4c2 import PROFILE_KEYS, eligible_windows, resolve_policy, validate_profile_binding


def require_historical(scope):
    if "temporal_policy_ref" in scope:
        historical.require(resolve_policy(scope["temporal_policy_ref"])["context_seconds"] == 10,
            "own_e4c2_profile_binding")


def validate_scope(scope):
    historical.require(isinstance(scope, dict), "own_v3_session_scope")
    if not PROFILE_KEYS.intersection(scope):
        require_historical(scope)
        return cadence.validate_scope(scope)
    validate_profile_binding(scope, mandatory=True)
    historical.require(cadence.TEMPORAL_KEYS <= set(scope), "own_v3_session_temporal_binding")
    frequency, start, end, origin = (scope.get(key) for key in
        ("ticks_per_second", "start_tick", "end_tick", "grid_origin_tick"))
    historical.require(all(type(value) is int and 0 <= value <= 2**53 - 1
        for value in (frequency, start, end, origin)) and frequency > 0, "own_v3_session_scope_time")
    # Reuse source permissions, finite duration, expiry and historical source cap.
    base = {key: value for key, value in scope.items() if key not in PROFILE_KEYS | cadence.TEMPORAL_KEYS}
    base["max_windows"] = math.ceil((end - start) / (10 * frequency))
    historical.validate_scope(base)
    native = scope["source_type"] == "annotated_reference"
    historical.require((frequency == 360 and origin == 0) if native else frequency == 1000,
        "own_v3_session_temporal_profile")
    count = eligible_windows(start, end, frequency, origin, scope["temporal_policy_ref"])
    maximum_seconds = 1800 if scope["source_type"] == "live" else 86400
    # Explicit finite five-second ceiling; no increase in duration or expiry.
    historical.require(type(scope["max_windows"]) is int and scope["max_windows"] == count
        and 0 < count <= maximum_seconds // scope["stride_seconds"], "own_v3_session_window_limit")


class Sessions(cadence.Sessions):
    def create(self, session_id, scope):
        historical.require(isinstance(scope, dict), "own_v3_session_scope")
        if not PROFILE_KEYS.intersection(scope):
            require_historical(scope)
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
            if PROFILE_KEYS.intersection(scope):
                validate_profile_binding(window, mandatory=True)
                historical.require(all(window.get(key) == scope[key] for key in PROFILE_KEYS)
                    and window.get("temporal_policy_ref") == scope["temporal_policy_ref"]
                    and window.get("timebase", {}).get("grid_origin_tick") == scope["grid_origin_tick"],
                    "own_e4c2_session_profile_mismatch")
            else:
                require_historical(window)
                reference = scope.get("temporal_policy_ref")
                if reference is None:
                    from .own_preparation_v2 import TEMPORAL_POLICY_REF
                    reference = TEMPORAL_POLICY_REF
                historical.require(window.get("temporal_policy_ref") == reference,
                    "own_v3_session_temporal_mismatch")
                if "grid_origin_tick" in scope:
                    historical.require(window.get("timebase", {}).get("grid_origin_tick") == scope["grid_origin_tick"],
                        "own_v3_session_temporal_mismatch")

    def begin(self, session_id, request_id, operation_id, window, binding):
        self.validate_window_scope(session_id, window)
        # Durable operation keys include profile/preparation/support, in addition
        # to original source, epoch, clock, channel, execution and policy binding.
        return historical.Sessions.begin(self, session_id, request_id, operation_id, window,
            {**binding, **{key: window[key] for key in PROFILE_KEYS if key in window}})
