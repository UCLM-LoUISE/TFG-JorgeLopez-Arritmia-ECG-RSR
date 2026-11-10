"""Durable opt-in E5-C verification budget, counted per trained checkpoint.

Reservations are never refunded. A failed or interrupted call consumes its
reservation; a repeated operation ID cannot execute again. Loading weights is
not a forward. Attribution forwards, including baselines, must use this guard.
Normal serving does not read a verification campaign unless explicitly enabled.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

MAX_MEMBERS = 300


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class VerificationBudget:
    def __init__(self, path, protocol_path):
        self.path = Path(path).absolute()
        self.protocol_path = Path(protocol_path).resolve(strict=True)
        protocol_bytes = self.protocol_path.read_bytes()
        self.protocol_sha256 = hashlib.sha256(protocol_bytes).hexdigest()
        self.protocol = json.loads(protocol_bytes)
        require(self.protocol.get('schema') == 'e5c-technical-protocol/1'
                and self.protocol.get('max_checkpoint_calls') == MAX_MEMBERS,
                'e5c_budget_protocol')
        require(self.protocol.get('frozen') is True, 'e5c_budget_unfrozen')
        self.supports = {(str(s['record_id']), s['start_tick'], s['end_tick'])
                         for s in self.protocol['supports']}
        self.checkpoints = set(self.protocol['checkpoint_sha256s'])
        require(self.supports and self.checkpoints
                and all(re.fullmatch('[0-9a-f]{64}', x) for x in self.checkpoints),
                'e5c_budget_allowlist')
        require(not self.path.is_symlink()
                and all(not p.is_symlink() for p in self.path.parents)
                and self.path.parent.is_dir(), 'e5c_budget_path')
        descriptor = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(descriptor)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'e5c_budget_file')
            self.file_identity = (info.st_dev, info.st_ino)
        finally:
            os.close(descriptor)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS protocol (sha256 TEXT PRIMARY KEY, cap INTEGER)')
            rows = db.execute('SELECT * FROM protocol').fetchall()
            if not rows:
                db.execute('INSERT INTO protocol VALUES (?,?)', (self.protocol_sha256, MAX_MEMBERS))
            else:
                require(rows == [(self.protocol_sha256, MAX_MEMBERS)], 'e5c_budget_protocol_changed')
            db.execute('CREATE TABLE IF NOT EXISTS operations (id TEXT PRIMARY KEY, metadata TEXT NOT NULL, status TEXT NOT NULL, created_ns INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS calls (operation_id TEXT NOT NULL, ordinal INTEGER NOT NULL, checkpoint_sha256 TEXT NOT NULL, invoked_ns INTEGER, PRIMARY KEY(operation_id, ordinal))')

    @contextmanager
    def connect(self):
        # Keep the authenticated inode open throughout the transaction. Opening
        # a replaced database would otherwise silently restart the budget.
        descriptor = os.open(self.path, os.O_RDWR | os.O_NOFOLLOW)
        db = None
        try:
            self.check_file(descriptor)
            db = sqlite3.connect(str(self.path), timeout=5)
            self.check_file(descriptor)
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            yield db
            self.check_file(descriptor)
            db.commit()
            self.check_file(descriptor)
        except BaseException:
            if db is not None:
                db.rollback()
            raise
        finally:
            if db is not None:
                db.close()
            os.close(descriptor)

    def check_file(self, descriptor):
        opened, current = os.fstat(descriptor), self.path.lstat()
        require(stat.S_ISREG(current.st_mode) and current.st_nlink == opened.st_nlink == 1
                and (opened.st_dev, opened.st_ino) == self.file_identity
                and (current.st_dev, current.st_ino) == self.file_identity
                and all(not p.is_symlink() for p in self.path.parents), 'e5c_budget_file_replaced')

    def reserve(self, operation_id, metadata, checkpoint_sha256s):
        require(digest_file(self.protocol_path) == self.protocol_sha256, 'e5c_budget_protocol_changed')
        require(isinstance(operation_id, str) and 0 < len(operation_id) <= 512,
                'e5c_budget_operation')
        require(isinstance(metadata, dict), 'e5c_budget_metadata')
        identity = (str(metadata.get('record_id')), metadata.get('start_tick'), metadata.get('end_tick'))
        require(type(identity[1]) is int and type(identity[2]) is int
                and identity in self.supports, 'e5c_budget_support_not_frozen')
        require(isinstance(checkpoint_sha256s, (list, tuple)) and checkpoint_sha256s
                and all(c in self.checkpoints for c in checkpoint_sha256s), 'e5c_budget_checkpoint')
        encoded = json.dumps(metadata, sort_keys=True, allow_nan=False)
        with self.connect() as db:
            require(db.execute('SELECT * FROM protocol').fetchall()
                    == [(self.protocol_sha256, MAX_MEMBERS)], 'e5c_budget_protocol_changed')
            total = db.execute('SELECT COUNT(*) FROM calls').fetchone()[0]
            require(total + len(checkpoint_sha256s) <= MAX_MEMBERS, 'e5c_budget_exhausted')
            try:
                db.execute('INSERT INTO operations VALUES (?,?,?,?)',
                           (operation_id, encoded, 'RESERVED', time.time_ns()))
            except sqlite3.IntegrityError:
                raise ValueError('e5c_budget_duplicate_operation') from None
            db.executemany('INSERT INTO calls VALUES (?,?,?,NULL)',
                           [(operation_id, i, sha) for i, sha in enumerate(checkpoint_sha256s)])

    def invoking_member(self, operation_id, checkpoint_sha256):
        with self.connect() as db:
            row = db.execute('SELECT ordinal, checkpoint_sha256 FROM calls WHERE operation_id=? AND invoked_ns IS NULL ORDER BY ordinal LIMIT 1', (operation_id,)).fetchone()
            state = db.execute('SELECT status FROM operations WHERE id=?', (operation_id,)).fetchone()
            require(state == ('RESERVED',) and row is not None
                    and row[1] == checkpoint_sha256, 'e5c_budget_invocation_not_reserved')
            db.execute('UPDATE calls SET invoked_ns=? WHERE operation_id=? AND ordinal=?',
                       (time.time_ns(), operation_id, row[0]))

    def finish(self, operation_id, status):
        require(status in ('COMPLETED', 'FAILED', 'CANCELLED'), 'e5c_budget_terminal')
        with self.connect() as db:
            if status == 'COMPLETED':
                require(db.execute('SELECT COUNT(*) FROM calls WHERE operation_id=? AND invoked_ns IS NULL',
                                   (operation_id,)).fetchone()[0] == 0, 'e5c_budget_incomplete_calls')
            require(db.execute("UPDATE operations SET status=? WHERE id=? AND status='RESERVED'",
                               (status, operation_id)).rowcount == 1, 'e5c_budget_already_terminal')

    def snapshot(self):
        with self.connect() as db:
            reserved, invoked = db.execute('SELECT COUNT(*), COUNT(invoked_ns) FROM calls').fetchone()
            operations = [{'id': row[0], 'metadata': json.loads(row[1]), 'status': row[2], 'created_ns': row[3]}
                          for row in db.execute('SELECT * FROM operations ORDER BY created_ns')]
            return {'protocol_sha256': self.protocol_sha256, 'cap': MAX_MEMBERS,
                    'reserved_calls': reserved, 'invoked_calls': invoked,
                    'remaining_reservations': MAX_MEMBERS - reserved, 'operations': operations}


def from_environment():
    path = os.environ.get('E5C_VERIFICATION_LEDGER')
    protocol = os.environ.get('E5C_VERIFICATION_PROTOCOL')
    if path is None and protocol is None:
        return None
    require(path is not None and protocol is not None, 'e5c_budget_environment_incomplete')
    return VerificationBudget(path, protocol)
