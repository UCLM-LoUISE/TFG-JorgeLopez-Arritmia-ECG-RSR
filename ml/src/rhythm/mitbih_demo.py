"""Local demonstration, separate authority and irreversible consumption from C142.

Importing never imports torch, reads amplitudes or opens a checkpoint. The only
production predictor is created after a valid GO and an exclusive process lock.
Tests inject a marked artificial predictor into Session; CLI cannot do that.
"""
from __future__ import annotations
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time
from datetime import datetime, timezone
from rhythm import mitbih_library as library

ROOT = Path(__file__).resolve().parents[3]
POLICY_PATH = 'backend/src/research/mitbihDemoPolicy.json'
GRANT_PATH = 'private/mitbih-demo/authorization.json'
STATE_DIR = 'private/mitbih-demo/campaign-v1'
sha = library.digest
parse = library.strict_json


def require(value, code):
    if not value:
        raise PermissionError(code)


def identity(root):
    raw = library.read_checked(root, POLICY_PATH, 20000)
    policy = parse(raw)
    runtime = sha(':'.join(sha(library.read_checked(root, p, 300000)) for p in policy['runtime_files']).encode())
    return policy, sha(raw), runtime


def validate_grant(g, policy_hash, runtime, now=None, *, policy, catalog):
    require(library.exact(g, 'schema campaign_id purpose approved revoked author issued_at expires_at policy_sha256 runtime_sha256 max_forwards windows'), 'INVALID_GO')
    require(g['schema'] == 'mitbih_fcn_demo_go/1.1.0' and g['campaign_id'] == 'mitbih-demo-fcn42-epoch14-v1'
            and g['purpose'] == 'local_software_demonstration_only' and g['approved'] is True and g['revoked'] is False
            and isinstance(g['author'], str) and 0 < len(g['author'].strip()) <= 200
            and g['policy_sha256'] == policy_hash and g['runtime_sha256'] == runtime, 'INVALID_GO')
    def instant(s):
        require(isinstance(s, str) and len(s) == 20 and s.endswith('Z'), 'INVALID_GO')
        return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()
    start, end = instant(g['issued_at']), instant(g['expires_at'])
    require(0 < end - start <= 86400 and start <= (time.time() if now is None else now) < end, 'GO_EXPIRED_OR_NOT_YET_VALID')
    require(type(g['max_forwards']) is int and 1 <= g['max_forwards'] <= min(60, policy['max_forwards'])
            and isinstance(g['windows'], list) and len(g['windows']) == g['max_forwards'], 'INVALID_GO_SCOPE')
    seen = set()
    for w in g['windows']:
        require(library.exact(w, 'record_id channel start_tick end_tick'), 'INVALID_GO_SCOPE')
        validate_support(w, policy, catalog)
        key = (w['record_id'], w['channel'], w['start_tick'])
        require(key not in seen, 'INVALID_GO_SCOPE'); seen.add(key)
    return g


def authority(root):
    require(os.environ.get('ECG_ISOLATED_TEST') != 'true', 'ISOLATED_FIXTURE_ONLY')
    p, ph, rh = identity(root)
    raw = library.read_checked(root, GRANT_PATH, 12000, True)
    return p, validate_grant(parse(raw), ph, rh, policy=p, catalog=library.context(root)['catalog']), sha(raw)


def validate_support(q, policy, catalog):
    record = next((r for r in catalog['records'] if r['record_id'] == q['record_id']), None)
    require(record and record['split'] in ('train', 'validation') and record['record_id'] in policy['records'], 'SCOPE_REJECTED')
    require(type(q['channel']) is int and any(c['index'] == q['channel'] and c['name'] == 'MLII' for c in record['channels']), 'INCOMPATIBLE_CHANNEL')
    require(type(q['start_tick']) is int and type(q['end_tick']) is int and q['start_tick'] % 3600 == 0
            and policy['start_tick'] <= q['start_tick'] < q['end_tick'] <= policy['end_tick']
            and q['end_tick'] - q['start_tick'] == 3600, 'INVALID_SUPPORT')
    return record


def validate_window(q, policy, catalog):
    require(library.exact(q, 'record_id channel start_tick end_tick generation execution_id X'), 'INVALID_WINDOW')
    record = validate_support(q, policy, catalog)
    require(type(q['generation']) is int and q['generation'] >= 0 and isinstance(q['execution_id'], str)
            and 0 < len(q['execution_id']) <= 80, 'INVALID_BINDING')
    require(isinstance(q['X'], list) and len(q['X']) == 3600 and all(type(v) in (int, float) and math.isfinite(v) for v in q['X'])
            and min(q['X']) != max(q['X']), 'INVALID_X')
    return record


class Journal:
    """One fixed campaign, append+fsync, hash chain and independent head anchor.

    Missing/truncated log, orphan reservation or anchor mismatch block reuse.
    Local owner can of course delete all files: OS account integrity is assumed.
    """
    def __init__(self, directory, authority_hash):
        self.poisoned = False
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, exist_ok=True)
        require(not self.directory.is_symlink() and self.directory.stat().st_mode & 0o777 == 0o700 and self.directory.stat().st_uid == os.getuid(), 'STATE_PERMISSIONS')
        self.lock = os.open(self.directory / 'worker.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(self.lock)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_mode & 0o777 == 0o600, 'STATE_PERMISSIONS')
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.log = self.directory / 'events.jsonl'; self.anchor = self.directory / 'anchor.json'
            # The persistent lock inode also witnesses initialization. Losing
            # both ledger files must not silently create a fresh budget.
            initialized = os.pread(self.lock, 64, 0)
            require(initialized in (b'', b'mitbih-demo-initialized-v1\n'), 'STATE_INCOMPLETE')
            if initialized:
                require(self.log.exists() and self.anchor.exists(), 'STATE_INCOMPLETE')
            require(self.log.exists() == self.anchor.exists(), 'STATE_INCOMPLETE')
            require(not (self.directory / 'anchor.new').exists(), 'STATE_INCOMPLETE')
            self.events = []; self.head = '0' * 64; self.auth = authority_hash
            if self.log.exists():
                require(bool(initialized), 'STATE_INCOMPLETE')
                for p in (self.log, self.anchor):
                    require(not p.is_symlink() and p.is_file() and p.stat().st_uid == os.getuid() and p.stat().st_mode & 0o777 == 0o600 and p.stat().st_size <= 500000, 'STATE_PERMISSIONS')
                for line in self.log.read_text().splitlines():
                    row = parse(line); digest = row.pop('sha256')
                    require(row['previous'] == self.head and row['sequence'] == len(self.events) and row['authority'] == authority_hash
                            and sha(json.dumps(row, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()) == digest, 'JOURNAL_INTEGRITY')
                    self.check_transition(row['status'], row['key'])
                    self.head = digest; self.events.append(row)
                require(parse(self.anchor.read_text()) == {'head': self.head, 'count': len(self.events), 'authority': authority_hash}, 'ANCHOR_MISMATCH')
                require(self.events and self.events[-1]['status'] not in ('RESERVED', 'STOP'), 'CAMPAIGN_STOPPED')
            else:
                # Persist the witness before initializing the journal; an
                # interrupted initialization is blocked, never retried empty.
                os.write(self.lock, b'mitbih-demo-initialized-v1\n'); os.fsync(self.lock)
                self.sync_directory()
                self.append('CREATED', '')
        except BaseException:
            self.close(); raise

    def check_transition(self, status, key):
        require(isinstance(key, str), 'JOURNAL_TRANSITION')
        last = self.events[-1] if self.events else None
        if last is None:
            require(status == 'CREATED' and key == '', 'JOURNAL_TRANSITION')
        elif status == 'RESERVED':
            require(last['status'] in ('CREATED', 'COMPLETED'), 'CAMPAIGN_STOPPED')
            used = [e for e in self.events if e['status'] == 'RESERVED']
            require(key and not any(e['key'] == key for e in used), 'WINDOW_ALREADY_CONSUMED')
            require(len(used) < 60, 'BUDGET_EXHAUSTED')
        else:
            require(status in ('COMPLETED', 'STOP') and last['status'] == 'RESERVED' and last['key'] == key, 'JOURNAL_TRANSITION')

    def sync_directory(self):
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)

    def append(self, status, key, result=None):
        require(self.lock is not None and not self.poisoned, 'JOURNAL_UNAVAILABLE')
        self.check_transition(status, key)
        row = {'sequence': len(self.events), 'previous': self.head, 'authority': self.auth, 'status': status,
               'key': key, 'at': datetime.now(timezone.utc).isoformat(), 'result': result}
        digest = sha(json.dumps(row, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())
        try:
            fd = os.open(self.log, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'w') as f:
                f.write(json.dumps({**row, 'sha256': digest}, separators=(',', ':'), allow_nan=False) + '\n'); f.flush(); os.fsync(f.fileno())
            tmp = self.directory / 'anchor.new'
            fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'w') as f:
                json.dump({'head': digest, 'count': len(self.events) + 1, 'authority': self.auth}, f); f.flush(); os.fsync(f.fileno())
            os.replace(tmp, self.anchor)
            self.sync_directory()
        except BaseException:
            self.poisoned = True  # do not append a misleading second outcome
            raise
        self.events.append(row); self.head = digest

    def reserve(self, key, limit):
        require(self.lock is not None and not self.poisoned, 'JOURNAL_UNAVAILABLE')
        require(type(limit) is int and 1 <= limit <= 60, 'INVALID_BUDGET')
        require(not self.events or self.events[-1]['status'] not in ('RESERVED', 'STOP'), 'CAMPAIGN_STOPPED')
        used = [e for e in self.events if e['status'] == 'RESERVED']
        require(not any(e['key'] == key for e in used), 'WINDOW_ALREADY_CONSUMED')
        require(len(used) < limit, 'BUDGET_EXHAUSTED')
        self.append('RESERVED', key)
        return len(used) + 1

    def close(self):
        if getattr(self, 'lock', None) is not None:
            os.close(self.lock); self.lock = None


class FcnPredictor:
    def __init__(self, root, policy):
        current, _, _ = authority(root)
        require(current == policy, 'AUTHORITY_CHANGED')
        blobs = {}
        for key, item in policy['artifacts'].items():
            data = library.read_checked(root, item['path'], 16000000)
            require(sha(data) == item['sha256'], 'ARTIFACT_CHANGED'); blobs[key] = data
        require(parse(blobs['executed_config'])['design'] == parse(blobs['recipe']), 'RECIPE_CHANGED')
        import numpy as np
        import torch
        from rhythm.fcn_model import FCN, normalize_windows, predict_from_logits, validate_normalizer
        self.np, self.torch, self.normalize, self.decide = np, torch, normalize_windows, predict_from_logits
        torch.set_num_threads(4); torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True); torch.set_float32_matmul_precision('highest')
        self.normalizer = parse(blobs['transform']); validate_normalizer(self.normalizer)
        cp = torch.load(io.BytesIO(blobs['checkpoint']), map_location='cpu', weights_only=True)
        require(set(cp) == {'state_dict', 'normalizer', 'class_weights', 'epoch'} and cp['epoch'] == 14 and cp['normalizer'] == self.normalizer, 'CHECKPOINT_METADATA')
        require(all(not t.is_floating_point() or t.dtype == torch.float32 for t in cp['state_dict'].values()), 'CHECKPOINT_DTYPE')
        self.model = FCN(); self.model.load_state_dict(cp['state_dict'], strict=True)
        self.model.to(device='cpu', dtype=torch.float32).eval().requires_grad_(False)
        require(all(torch.isfinite(t).all().item() for t in self.model.state_dict().values()), 'CHECKPOINT_NONFINITE')
        self.state = {k: v.clone() for k, v in self.model.state_dict().items()}

    def __call__(self, values):
        raw = self.np.asarray(values, dtype='<f8').reshape(1, 3600, 1)
        tensor = self.normalize(raw, self.normalizer)
        started = time.perf_counter()
        with self.torch.inference_mode():
            logits = self.model(self.torch.from_numpy(tensor))
            classes, scores = self.decide(logits)
        require(all(self.torch.equal(self.state[k], v) for k, v in self.model.state_dict().items()), 'MODEL_CHANGED')
        return {'predicted_class': ['N', 'AFIB'][int(classes[0])], 'scores': scores.tolist()[0],
                'tensor_sha256': sha(tensor.astype('<f4').tobytes()), 'x_sha256': sha(raw.tobytes()),
                'model_seconds': time.perf_counter() - started, 'artificial': False}


class Session:
    def __init__(self, root, policy, auth_hash, journal, predictor, *, read_authority=authority, read_page=library.read_page, artificial=False):
        self.root, self.policy, self.auth, self.journal, self.predictor = root, policy, auth_hash, journal, predictor
        self.read_authority, self.read_page, self.artificial = read_authority, read_page, artificial

    def predict(self, q):
        p, go, ah = self.read_authority(self.root)
        require(p == self.policy and ah == self.auth, 'AUTHORITY_CHANGED')
        ctx, grant, _ = library.read_authority(self.root)
        validate_window(q, p, ctx['catalog'])
        support = {k: q[k] for k in ('record_id', 'channel', 'start_tick', 'end_tick')}
        require(support in go['windows'], 'WINDOW_OUTSIDE_GO')
        key = f"{q['record_id']}:{q['channel']}:{q['start_tick']}"
        page = self.read_page(self.root, {'record_id': q['record_id'], 'channel': q['channel'], 'start_tick': q['start_tick'], 'count': 3600, 'annotations': False}, ctx['catalog'], grant)
        require(page['signal']['samples']['values'] == q['X'] and page['signal']['continuity']['status'] == 'continuous', 'ORIGINAL_X_MISMATCH')
        _, _, after = self.read_authority(self.root); require(after == self.auth, 'AUTHORITY_CHANGED')
        used = self.journal.reserve(key, min(go['max_forwards'], p['max_forwards']))
        started = time.perf_counter(); cpu = time.process_time()
        try:
            result = self.predictor(q['X'])  # NO labels, record ID or sidecars.
            require(result.get('artificial') is self.artificial and result['predicted_class'] in ('N', 'AFIB') and len(result['scores']) == 2
                    and all(type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 1 for v in result['scores'])
                    and abs(sum(result['scores']) - 1) < 1e-5, 'INVALID_OUTPUT')
            _, _, after = self.read_authority(self.root); require(after == self.auth, 'AUTHORITY_CHANGED')
            result.update({'binding': {k: v for k, v in q.items() if k != 'X'}, 'campaign_id': p['campaign_id'],
                           'checkpoint_sha256': p['artifacts']['checkpoint']['sha256'], 'normalizer_sha256': p['artifacts']['transform']['sha256'],
                           'model_id': 'fcn-wang-seed42', 'model_version': 'issue123_fcn_screening_01',
                           'runtime_sha256': go.get('runtime_sha256', 'ARTIFICIAL_FIXTURE'),
                           'device': 'cpu', 'precision': 'float32', 'threads': 4, 'batch': 1,
                           'status': 'COMPLETED', 'consumed': used, 'max_forwards': go['max_forwards'], 'global_max_forwards': p['max_forwards'],
                           'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.perf_counter() - started,
                           'rss_peak_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024})
            require(result['rss_peak_bytes'] <= p['max_rss_bytes'], 'RSS_LIMIT')
        except BaseException:
            self.journal.append('STOP', key); raise
        # A failed commit leaves the reservation consumed. Never repair the
        # journal by writing a second terminal event after a partial write.
        self.journal.append('COMPLETED', key, result); return result


def main():
    journal = None; session = None
    try:
        for line in sys.stdin:
            try:
                require(len(line) <= 256000, 'REQUEST_LIMIT'); msg = parse(line)
                if msg.get('op') == 'load' and session is None:
                    policy, _, ah = authority(ROOT)  # before mkdir/locks/torch/weights
                    private = library.safe_path(ROOT, GRANT_PATH, True).parent
                    journal = Journal(private / 'campaign-v1', ah)
                    predictor = FcnPredictor(ROOT, policy)
                    session = Session(ROOT, policy, ah, journal, predictor)
                    result = {'loaded': True, 'forwards': 0}
                elif msg.get('op') == 'predict' and session:
                    result = session.predict(msg['window'])
                elif msg.get('op') == 'close':
                    break
                else:
                    raise PermissionError('INVALID_OPERATION')
                print(json.dumps({'ok': True, 'result': result}, allow_nan=False), flush=True)
            except Exception as e:
                code = str(e) if str(e).replace('_', '').isalnum() else 'DEMO_REJECTED'
                print(json.dumps({'ok': False, 'code': code}), flush=True)
                break
    finally:
        if journal: journal.close()


if __name__ == '__main__':
    main()
