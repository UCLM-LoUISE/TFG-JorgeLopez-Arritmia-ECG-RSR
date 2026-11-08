"""Optional durable technical verification cap, independent of the pilot ledger.

No database is read at import or normal serving. Explicit environment opt-in
reserves a whole three-member ensemble, without refunds after any interruption.
The same helper must guard direct parity calls during the authorized checks.
"""
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
from contextlib import contextmanager

MAX_ENSEMBLES = 200
MAX_MEMBER_RESERVATIONS = 600


def require(condition, message):
    if not condition:
        raise ValueError(message)


class VerificationBudget:
    def __init__(self, path, protocol_sha256):
        require(isinstance(protocol_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", protocol_sha256),
            "own_e4c2_verification_protocol_identity")
        self.path = Path(path).absolute()
        self.protocol = protocol_sha256
        require(self.path.is_absolute() and not self.path.is_symlink()
            and all(not parent.is_symlink() for parent in self.path.parents), "own_e4c2_verification_path")
        require(self.path.parent.is_dir(), "own_e4c2_verification_directory")
        descriptor = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(descriptor)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "own_e4c2_verification_file")
        finally:
            os.close(descriptor)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS protocol (sha256 TEXT PRIMARY KEY, ensemble_cap INTEGER, member_cap INTEGER)")
            rows = db.execute("SELECT * FROM protocol").fetchall()
            if not rows:
                db.execute("INSERT INTO protocol VALUES (?,?,?)", (self.protocol, MAX_ENSEMBLES, MAX_MEMBER_RESERVATIONS))
            else:
                require(rows == [(self.protocol, MAX_ENSEMBLES, MAX_MEMBER_RESERVATIONS)],
                    "own_e4c2_verification_protocol_changed")
            db.execute("CREATE TABLE IF NOT EXISTS attempts (operation_id TEXT PRIMARY KEY, metadata TEXT NOT NULL, reserved_members INTEGER NOT NULL, invoked_members INTEGER NOT NULL, status TEXT NOT NULL, created_ns INTEGER NOT NULL)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(str(self.path), timeout=5)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def reserve(self, operation_id, metadata):
        with self.connect() as db:
            require(db.execute("SELECT * FROM protocol").fetchall()
                == [(self.protocol, MAX_ENSEMBLES, MAX_MEMBER_RESERVATIONS)], "own_e4c2_verification_protocol_changed")
            count, members = db.execute("SELECT COUNT(*),COALESCE(SUM(reserved_members),0) FROM attempts").fetchone()
            require(count < MAX_ENSEMBLES and members + 3 <= MAX_MEMBER_RESERVATIONS,
                "own_e4c2_verification_budget_exhausted")
            try:
                db.execute("INSERT INTO attempts VALUES (?,?,3,0,'RESERVED',?)", (operation_id,
                    json.dumps(metadata, sort_keys=True, allow_nan=False), time.time_ns()))
            except sqlite3.IntegrityError:
                raise ValueError("own_e4c2_verification_duplicate") from None

    def invoking_member(self, operation_id):
        with self.connect() as db:
            changed = db.execute("UPDATE attempts SET invoked_members=invoked_members+1 WHERE operation_id=? AND status='RESERVED' AND invoked_members<reserved_members", (operation_id,)).rowcount
            require(changed == 1, "own_e4c2_verification_member_limit")

    def finish(self, operation_id, status):
        require(status in ("COMPLETED", "FAILED", "CANCELLED"), "own_e4c2_verification_terminal")
        with self.connect() as db:
            changed = db.execute("UPDATE attempts SET status=? WHERE operation_id=? AND status='RESERVED'", (status, operation_id)).rowcount
            require(changed == 1, "own_e4c2_verification_already_terminal")


def from_environment():
    path, digest = (os.environ.get(key) for key in ("E4C2_VERIFICATION_LEDGER", "E4C2_VERIFICATION_PROTOCOL_SHA256"))
    if path is None and digest is None:
        return None
    require(path is not None and digest is not None, "own_e4c2_verification_environment_incomplete")
    return VerificationBudget(path, digest)
