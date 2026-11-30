const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { readReplayAuthority, validateReplayGrant, BUILD_SHA, AUTHORIZATION_RELATIVE_PATH,
  MAX_AUTHORIZATION_BYTES } = require('../src/research/replayAuthorization');
const { canonical, sha256 } = require('../src/research/artifactRegistry');

const NOW = Date.parse('2026-10-26T12:00:00.000Z');
const grant = () => ({ approved: true, operation: 'replay_development', build_sha256: BUILD_SHA,
  author: 'ARTIFICIAL_TEST_OPERATOR', authorization_id: 'issue142-fixture-read-01', revoked: false,
  issued_at: '2026-10-26T12:00:00.000Z', expires_at: '2026-10-27T12:00:00.000Z',
  records: [{ record_id: '100', split: 'train', start_tick: 0, end_tick: 7201,
    visible_end_tick: 7200, auxiliary_purpose: 'causal_boundary' },
  { record_id: '203', split: 'validation', start_tick: 0, end_tick: 7201,
    visible_end_tick: 7200, auxiliary_purpose: 'causal_boundary' }] });

function fixture(run) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-authorization-artificial-'));
  const file = path.join(root, AUTHORIZATION_RELATIVE_PATH);
  const previous = process.env.ECG_REPLAY_AUTHORIZATION;
  try {
    delete process.env.ECG_REPLAY_AUTHORIZATION;
    fs.mkdirSync(path.join(root, 'private'), { mode: 0o700 });
    fs.mkdirSync(path.dirname(file), { mode: 0o700 });
    const write = value => fs.writeFileSync(file, typeof value === 'string' ? value : JSON.stringify(value), { mode: 0o600 });
    write(grant());
    return run({ root, file, write, read: () => readReplayAuthority({ repoRoot: root, now: () => NOW }) });
  } finally {
    if (previous === undefined) delete process.env.ECG_REPLAY_AUTHORIZATION;
    else process.env.ECG_REPLAY_AUTHORIZATION = previous;
    fs.rmSync(root, { recursive: true, force: true });
  }
}

test('exact artificial scope preserves 20 s visibility and one causal sample, without inference authority', () => {
  const original = grant(), result = validateReplayGrant(original, { now: NOW });
  assert.deepEqual(result, original);
  assert.notEqual(result, original);
  assert.equal(result.records[1].end_tick - result.records[1].visible_end_tick, 1);
  result.records[0].end_tick = 999;
  assert.equal(original.records[0].end_tick, 7201);
});

test('default private grant resolves locally and identifies canonical bytes', () => fixture(({ read }) => {
  const result = read();
  assert.equal(result.authorized, true);
  assert.equal(result.authorization_hash, sha256(canonical(grant())));
  assert.deepEqual(result.blockers, []);
}));

test('valid local override, object key order and whitespace do not change grant identity', () => fixture(({ root, file, write, read }) => {
  process.env.ECG_REPLAY_AUTHORIZATION = path.relative(root, file);
  const first = read();
  write(JSON.stringify(Object.fromEntries(Object.entries(grant()).reverse()), null, 4));
  process.env.ECG_REPLAY_AUTHORIZATION = file;
  assert.equal(read().authorization_hash, first.authorization_hash);
}));

test('isolation denies before touching even an invalid filesystem path', () => {
  assert.deepEqual(readReplayAuthority({ repoRoot: '/not/an/existing/repository', isolated: true }),
    { authorized: false, blockers: ['ISOLATED_FIXTURE_ONLY'] });
});

test('expiry is exclusive, issuance is inclusive, and lifetime cannot be enlarged or renewed by reads', () => fixture(({ root, read }) => {
  assert.equal(read().authorized, true);
  assert.equal(readReplayAuthority({ repoRoot: root, now: NOW - 1 }).blockers[0], 'DEVELOPMENT_REPLAY_AUTHORIZATION_NOT_YET_VALID');
  assert.equal(readReplayAuthority({ repoRoot: root, now: NOW + 86400000 - 1 }).authorized, true);
  assert.equal(readReplayAuthority({ repoRoot: root, now: NOW + 86400000 }).blockers[0], 'DEVELOPMENT_REPLAY_AUTHORIZATION_EXPIRED');
  for (const expires_at of ['2026-10-28T12:00:00Z', '2026-10-27T11:00:00Z', '2026-02-30T12:00:00Z']) {
    assert.throws(() => validateReplayGrant({ ...grant(), expires_at }, { now: NOW }));
  }
  assert.equal(read().grant.expires_at, grant().expires_at);
}));

test('revocation and permission edits invalidate a warm authority on the next read', () => fixture(({ write, read }) => {
  const first = read();
  write({ ...grant(), revoked: true });
  assert.equal(read().blockers[0], 'DEVELOPMENT_REPLAY_AUTHORIZATION_REVOKED');
  write({ ...grant(), author: 'ANOTHER_ARTIFICIAL_OPERATOR' });
  assert.notEqual(read().authorization_hash, first.authorization_hash);
  write({ ...grant(), approved: false });
  assert.equal(read().authorized, false);
}));

test('test, additional records, duplicates, mismatched split and broader visible/context supports are rejected', () => {
  const edits = [g => { g.records[0].split = 'test'; }, g => { g.records[0].record_id = '201'; },
    g => { g.records[1] = g.records[0]; }, g => { g.records.push(g.records[0]); },
    g => { g.records[0].end_tick = 7202; }, g => { g.records[0].visible_end_tick = 7201; },
    g => { g.records[0].start_tick = 1; }, g => { g.records[0].auxiliary_purpose = 'inference'; },
    g => { g.records[0].record_id = 100; }, g => { g.records[0].end_tick = '7201'; }];
  for (const edit of edits) { const value = grant(); edit(value); assert.throws(() => validateReplayGrant(value, { now: NOW })); }
});

test('missing, extra, prototype and dangerous grant fields fail closed', () => {
  for (const key of Object.keys(grant())) {
    const value = grant(); delete value[key];
    assert.throws(() => validateReplayGrant(value, { now: NOW }));
  }
  for (const change of [{ operation: 'inference' }, { build_sha256: '0'.repeat(64) },
    { forward_limit: 8 }, { author: '' }, { authorization_id: '../other' }, { issued_at: '2026-10-26' }]) {
    assert.throws(() => validateReplayGrant({ ...grant(), ...change }, { now: NOW }));
  }
  const prototype = JSON.parse(JSON.stringify(grant()).replace('"approved":true', '"__proto__":{},"approved":true'));
  assert.throws(() => validateReplayGrant(prototype, { now: NOW }));
});

test('duplicate JSON keys, malformed data, invalid UTF-8 and oversize grants are rejected', () => fixture(({ file, write, read }) => {
  for (const text of [JSON.stringify(grant()).replace('"revoked":false', '"revoked":true,"revoked":false'),
    JSON.stringify(grant()).replace('"approved":true', '"approved":false,"\\u0061pproved":true'),
    'not json', '{}', ' '.repeat(MAX_AUTHORIZATION_BYTES + 1)]) {
    write(text); assert.equal(read().authorized, false);
  }
  fs.writeFileSync(file, Buffer.from([0xff, 0xfe, 0x7b]));
  assert.equal(read().authorized, false);
}));

test('permissions are private for the file and both authorization directories', () => fixture(({ root, file, read }) => {
  for (const [target, invalid, valid] of [[file, 0o644, 0o600],
    [path.dirname(file), 0o755, 0o700], [path.join(root, 'private'), 0o755, 0o700]]) {
    fs.chmodSync(target, invalid);
    assert.equal(read().blockers[0], 'DEVELOPMENT_REPLAY_AUTHORIZATION_PERMISSIONS_REJECTED');
    fs.chmodSync(target, valid);
  }
  assert.equal(read().authorized, true);
}));

test('outside paths and symlinks at the file or directory are denied before content reading', () => fixture(({ root, file, read }) => {
  const outside = path.join(root, 'outside.json');
  fs.writeFileSync(outside, JSON.stringify(grant()), { mode: 0o600 });
  process.env.ECG_REPLAY_AUTHORIZATION = outside;
  assert.equal(read().blockers[0], 'DEVELOPMENT_REPLAY_AUTHORIZATION_PATH_REJECTED');
  delete process.env.ECG_REPLAY_AUTHORIZATION;
  fs.unlinkSync(file); fs.symlinkSync(outside, file);
  assert.equal(read().blockers[0], 'DEVELOPMENT_REPLAY_AUTHORIZATION_PATH_REJECTED');
  fs.unlinkSync(file);
  const privateDir = path.dirname(file), moved = path.join(root, 'moved');
  fs.renameSync(privateDir, moved); fs.symlinkSync(moved, privateDir);
  assert.equal(read().blockers[0], 'DEVELOPMENT_REPLAY_AUTHORIZATION_PATH_REJECTED');
}));

test('missing authorization and nonregular target return denials without exposing local paths', () => fixture(({ file, read }) => {
  fs.unlinkSync(file);
  assert.deepEqual(read(), { authorized: false, blockers: ['DEVELOPMENT_REPLAY_AUTHORIZATION_MISSING'] });
  fs.mkdirSync(file, { mode: 0o700 });
  assert.deepEqual(read(), { authorized: false, blockers: ['DEVELOPMENT_REPLAY_AUTHORIZATION_PATH_REJECTED'] });
}));
