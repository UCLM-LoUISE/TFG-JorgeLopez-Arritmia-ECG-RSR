const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const a = require('../src/research/libraryAuthority');
const { createMitbihLibrary } = require('../src/research/mitbihLibrary');
const root = path.resolve(__dirname, '../..');
const ctx = a.context(root);
const observed = Date.parse('2026-10-28T12:00:00Z');
function grant() { return { schema: 'mitbih_reference_library_view/1.0.0', authorization_id: 'ARTIFICIAL-GRANT', author: 'CPU fixture', purpose: 'development_visualization_only', approved: true, revoked: false,
  issued_at: '2026-10-28T11:00:00Z', expires_at: '2026-10-28T13:00:00Z', catalog_sha256: ctx.catalogHash, runtime_sha256: ctx.runtime,
  records: [{ record_id: '100', split: 'train', channels: [0, 1], start_tick: 0, end_tick: 650000, amplitudes: true, annotations: false }] }; }
const query = () => ({ record_id: '100', channel: 0, start_tick: 0, count: 3600, annotations: false });
function tempRoot() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'library-unit-'));
  for (const file of [...a.RUNTIME_PATHS, a.CATALOG_PATH, 'ml/data/splits/mitbih_original/rhythm_protocol_v1.json']) {
    fs.mkdirSync(path.dirname(path.join(dir, file)), { recursive: true }); fs.copyFileSync(path.join(root, file), path.join(dir, file));
  }
  fs.mkdirSync(path.join(dir, 'private'), { mode: 0o700 }); fs.mkdirSync(path.join(dir, 'private/mitbih-library'), { mode: 0o700 });
  return dir;
}
test('canonical catalog has 48 IDs, actual split 28/8/8 +4, and channel reversal', () => {
  const rows = ctx.catalog.records;
  assert.equal(rows.length, 48); assert.equal(new Set(rows.map(r => r.record_id)).size, 48);
  assert.deepEqual(['train','validation','test','excluded'].map(s => rows.filter(r => r.split === s).length), [28,8,8,4]);
  assert.equal(rows.find(r => r.record_id === '114').channels[1].name, 'MLII');
  for (const id of ['102','104']) assert.ok(rows.find(r => r.record_id === id).channels.every(c => c.name !== 'MLII'));
  assert.equal(rows.find(r => r.record_id === '201').group_id, rows.find(r => r.record_id === '202').group_id);
});
test('isolated and missing authority list metadata without starting workers', async () => {
  let calls = 0; const isolated = createMitbihLibrary({ repoRoot: root, isolated: true, worker: () => calls++ });
  assert.equal(isolated.catalog().records.length, 48); assert.ok(isolated.catalog().records.every(r => !r.authorized && !r.inference_authorized));
  await assert.rejects(isolated.page(query()), /Modo de pruebas/); assert.equal(calls, 0);
  assert.equal(a.readAuthority(root).authorized, false);
});
const mutations = [g => { g.revoked = true; }, g => { g.approved = false; }, g => { g.runtime_sha256 = '0'.repeat(64); },
  g => { g.catalog_sha256 = '0'.repeat(64); }, g => { g.expires_at = '2026-10-28T12:00:00Z'; }, g => { g.issued_at = '2026-10-28T12:30:00Z'; },
  g => { g.purpose = 'scientific_freeze'; }, g => { g.freeze_decision = 'APPROVED'; }, g => { g.records[0].record_id = '114'; g.records[0].split = 'test'; },
  g => { g.records[0].record_id = '102'; g.records[0].split = 'excluded'; }, g => { g.records[0].split = 'validation'; },
  g => { g.records[0].channels = [true]; }, g => { g.records[0].channels = [0,0]; }, g => { g.records[0].end_tick = 650001; },
  g => { g.records.push({ ...g.records[0] }); }, g => { g.records[0].amplitudes = 'true'; }, g => { g.expires_at = '2026-11-01T13:00:00Z'; }];
test('Node/Python parity: valid reading grant and adversarial authorities; no model scope', () => {
  const cases = [grant(), ...mutations.map(change => { const g = grant(); change(g); return g; })];
  const js = cases.map(g => { try { a.validateGrant(g, ctx, observed); return true; } catch { return false; } });
  assert.deepEqual(js, [true, ...mutations.map(() => false)]);
  const source = 'import json,sys\nfrom datetime import datetime,timezone\nfrom rhythm.mitbih_library import validate_grant\nd=json.load(sys.stdin)\nr=[]\nfor g in d["cases"]:\n try: validate_grant(g,d["ctx"],datetime(2026,10,28,12,tzinfo=timezone.utc));r.append(True)\n except Exception:r.append(False)\nprint(json.dumps(r))';
  const result = spawnSync(path.join(root,'.venv-ritmos/bin/python'), ['-B','-c',source], { cwd: root, env: { ...process.env, PYTHONPATH: 'ml/src' }, input: JSON.stringify({ cases,ctx }), encoding:'utf8', timeout:10000 });
  assert.equal(result.status, 0, result.stderr); assert.deepEqual(JSON.parse(result.stdout), js);
});
test('ranges/channels/annotation permission reject before any reader', () => {
  for (const change of [q=>q.count=7201,q=>q.start_tick=-1,q=>q.start_tick=648000,q=>q.channel=2,q=>q.channel=true,q=>q.record_id='../100',q=>q.record_id='101',q=>q.annotations=true,q=>q.extra='model']) {
    const q=query();change(q);assert.throws(()=>a.validateRequest(q,grant(),ctx.catalog));
  }
  for (const [start,count] of [[0,3600],[360,7200],[324000,3600],[648000,2000]]) a.validateRequest({...query(),start_tick:start,count},grant(),ctx.catalog);
});
test('ambiguous JSON, traversal, symlinks and lax grant permissions fail closed', () => {
  const dir=tempRoot();try {
    assert.throws(()=>a.strictJson('{"revoked":true,"revoked":false}'));
    assert.throws(()=>a.strictJson('{"a":1,"\\u0061":2}'));
    assert.throws(()=>a.safePath(dir,'../outside'));
    const target=path.join(dir,a.GRANT_PATH);fs.writeFileSync(target,JSON.stringify(grant()),{mode:0o644});
    assert.equal(a.readAuthority(dir,{now:observed}).code,'PERMISSIONS_REJECTED');fs.chmodSync(target,0o600);
    assert.equal(a.readAuthority(dir,{now:observed}).authorized,true);
    fs.renameSync(target,target+'.real');fs.symlinkSync(target+'.real',target);
    assert.equal(a.readAuthority(dir,{now:observed}).code,'PATH_REJECTED');
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
test('global library reader excludes concurrency and rejects revoked/late response', async () => {
  const dir=tempRoot();let resolve;let calls=0;
  try {
    fs.writeFileSync(path.join(dir,a.GRANT_PATH),JSON.stringify(grant()),{mode:0o600});
    const library=createMitbihLibrary({repoRoot:dir,accessReader:a.readAuthority,now:()=>observed,worker:()=>{calls++;return new Promise(r=>resolve=r);}});
    const first=library.page(query()); await assert.rejects(library.page(query()), e=>e.code==='LIBRARY_BUSY');
    const revoked=grant();revoked.revoked=true;fs.writeFileSync(path.join(dir,a.GRANT_PATH),JSON.stringify(revoked));resolve({});
    await assert.rejects(first,e=>e.code==='AUTHORITY_CHANGED');assert.equal(calls,1);
    assert.ok(library.catalog().records.every(r=>!r.authorized));
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
