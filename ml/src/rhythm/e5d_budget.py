"""Independent fail-closed E5-D pilot budget: at most 24 checkpoint forwards.

All six calls are reserved before execution; failures never refund capacity.
Each original sample support, physical profile and policy must be frozen first.
No E5-C counter or historical receipt is read or modified.
"""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import time

from .e5c_budget import VerificationBudget
from .e5c_committee import digest, require
from .e5d_device import HEX

CAP = 24
SUPPORT_KEYS = ('source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick',
                'raw_sha256', 'profile_sha256', 'policy_sha256')


class DeviceBudget(VerificationBudget):
    def __init__(self, root, path, protocol_path, protocol_sha256):
        from .e5c_worker import read_pinned, strict_json
        root = Path(root).absolute()
        require(all(isinstance(v, str) and v.startswith('private/e5d-') for v in (path, protocol_path))
                and HEX.fullmatch(protocol_sha256 or ''), 'e5d_budget_configuration')
        protocol_raw = read_pinned(root, protocol_path, protocol_sha256, 1024 * 1024)
        self.protocol = strict_json(protocol_raw)
        require(self.protocol.get('schema') == 'e5d-technical-protocol/1'
                and self.protocol.get('max_checkpoint_calls') == CAP and self.protocol.get('frozen') is True
                and self.protocol.get('physical_admission_verified') is True, 'e5d_budget_protocol')
        supports = self.protocol.get('supports')
        require(isinstance(supports, list) and 1 <= len(supports) <= 4, 'e5d_budget_supports')
        self.supports = set()
        for support in supports:
            require(isinstance(support, dict) and all(k in support for k in SUPPORT_KEYS)
                    and all(HEX.fullmatch(support[k]) for k in ('raw_sha256', 'profile_sha256', 'policy_sha256'))
                    and type(support['start_tick']) is int and type(support['end_tick']) is int
                    and support['end_tick'] - support['start_tick'] == 10000
                    and support.get('data_partition') == 'private_development'
                    and support.get('origin_evidence_sha256') and HEX.fullmatch(support['origin_evidence_sha256']),
                    'e5d_budget_support_identity')
            self.supports.add(digest({k: support[k] for k in SUPPORT_KEYS}))
        require(len(self.supports) == len(supports), 'e5d_budget_duplicate_support')
        checkpoints = self.protocol.get('checkpoint_sha256s')
        require(isinstance(checkpoints, list) and len(checkpoints) == len(set(checkpoints)) == 6
                and all(isinstance(v, str) and HEX.fullmatch(v) for v in checkpoints), 'e5d_budget_checkpoints')
        self.checkpoints = checkpoints
        self.root, self.relative_protocol = root, protocol_path
        self.protocol_path, self.protocol_sha256 = root / protocol_path, protocol_sha256
        self.path = root / path
        require('..' not in self.path.parts and self.path.parent.is_dir()
                and not self.path.is_symlink() and all(not p.is_symlink() for p in self.path.parents), 'e5d_budget_path')
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'e5d_budget_file')
            self.file_identity = (info.st_dev, info.st_ino)
        finally:
            os.close(fd)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS protocol (sha256 TEXT PRIMARY KEY, cap INTEGER)')
            records = db.execute('SELECT * FROM protocol').fetchall()
            if not records:
                db.execute('INSERT INTO protocol VALUES (?,?)', (protocol_sha256, CAP))
            else:
                require(records == [(protocol_sha256, CAP)], 'e5d_budget_protocol_changed')
            db.execute('CREATE TABLE IF NOT EXISTS operations (id TEXT PRIMARY KEY, metadata TEXT NOT NULL, status TEXT NOT NULL, created_ns INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS calls (operation_id TEXT NOT NULL, ordinal INTEGER NOT NULL, checkpoint_sha256 TEXT NOT NULL, invoked_ns INTEGER, PRIMARY KEY(operation_id, ordinal))')

    def check_protocol(self):
        from .e5c_worker import read_pinned
        read_pinned(self.root, self.relative_protocol, self.protocol_sha256, 1024 * 1024)

    def reserve(self, operation_id, metadata, checkpoint_sha256s):
        self.check_protocol()
        require(digest({k: metadata.get(k) for k in SUPPORT_KEYS}) in self.supports, 'e5d_budget_support_not_frozen')
        require(list(checkpoint_sha256s) == self.checkpoints, 'e5d_budget_checkpoints_changed')
        require(isinstance(operation_id, str) and 0 < len(operation_id) <= 512, 'e5d_budget_operation')
        with self.connect() as db:
            require(db.execute('SELECT * FROM protocol').fetchall() == [(self.protocol_sha256, CAP)], 'e5d_budget_protocol_changed')
            require(db.execute('SELECT COUNT(*) FROM calls').fetchone()[0] + 6 <= CAP, 'e5d_budget_exhausted')
            try:
                db.execute('INSERT INTO operations VALUES (?,?,?,?)', (operation_id, json.dumps(metadata, sort_keys=True, allow_nan=False), 'RESERVED', time.time_ns()))
            except sqlite3.IntegrityError:
                raise ValueError('e5d_budget_duplicate_operation') from None
            db.executemany('INSERT INTO calls VALUES (?,?,?,NULL)', [(operation_id, i, value) for i, value in enumerate(checkpoint_sha256s)])

    def invoking_member(self, operation_id, checkpoint_sha256):
        self.check_protocol()
        super().invoking_member(operation_id, checkpoint_sha256)

    def snapshot(self):
        value = super().snapshot()
        value.update(cap=CAP, remaining_reservations=CAP - value['reserved_calls'])
        return value


def from_environment(root):
    keys = ('E5D_VERIFICATION_LEDGER', 'E5D_VERIFICATION_PROTOCOL', 'E5D_VERIFICATION_PROTOCOL_SHA256')
    values = [os.environ.get(k) for k in keys]
    require(all(values), 'e5d_budget_not_configured')
    return DeviceBudget(root, *values)
