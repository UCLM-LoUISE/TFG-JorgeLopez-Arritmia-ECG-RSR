const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const CATALOG_PATH = 'backend/src/research/mitbihCatalog.json';
const CATALOG_SHA = 'c1c4c9b1f7861db00f93c048188d542a4aa65e21e4b9f1d48852a8dc45d41a52';
const GRANT_PATH = 'private/mitbih-library/authorization.json';
const RUNTIME_PATHS = ['backend/src/research/libraryAuthority.js', 'backend/src/research/mitbihLibrary.js',
  'ml/src/rhythm/mitbih_library.py', 'ml/src/rhythm/mitbih_replay.py', 'ml/src/data/audit_mitbih_original.py', 'backend/src/research/researchRouter.js'];
const digest = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const fail = code => { throw Object.assign(new Error(code), { code, statusCode: 403 }); };
const exact = (x, keys) => x && typeof x === 'object' && !Array.isArray(x) && Object.keys(x).sort().join('|') === [...keys].sort().join('|');

function strictJson(text) {
  const parsed = JSON.parse(text);
  const tokens = text.match(/"(?:\\.|[^"\\])*"|[{}\[\]:,]|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null/g) || [];
  let i = 0;
  function value() {
    const t = tokens[i++];
    if (t === '{') {
      const keys = new Set();
      if (tokens[i] === '}') { i++; return; }
      do {
        const k = JSON.parse(tokens[i++]);
        if (keys.has(k)) fail('INVALID_AUTHORITY'); keys.add(k);
        if (tokens[i++] !== ':') fail('INVALID_AUTHORITY');
        value();
        const end = tokens[i++]; if (end === '}') return;
        if (end !== ',') fail('INVALID_AUTHORITY');
      } while (i < tokens.length);
      fail('INVALID_AUTHORITY');
    }
    if (t === '[') {
      if (tokens[i] === ']') { i++; return; }
      do { value(); const end = tokens[i++]; if (end === ']') return; if (end !== ',') fail('INVALID_AUTHORITY'); } while (i < tokens.length);
      fail('INVALID_AUTHORITY');
    }
    if (t === undefined) fail('INVALID_AUTHORITY');
  }
  value(); if (i !== tokens.length) fail('INVALID_AUTHORITY');
  return parsed;
}

function safePath(root, relative, { privateFile = false } = {}) {
  if (typeof relative !== 'string' || path.isAbsolute(relative) || relative.includes('\\') || relative.split('/').some(p => !p || p === '..' || p === '.')) fail('PATH_REJECTED');
  root = path.resolve(root);
  const target = path.join(root, relative);
  let current = path.parse(target).root;
  for (const part of target.slice(current.length).split(path.sep)) {
    current = path.join(current, part);
    const stat = fs.lstatSync(current);
    if (stat.isSymbolicLink() || (current === target ? !stat.isFile() : !stat.isDirectory())) fail('PATH_REJECTED');
    if (privateFile && (current === path.join(root, 'private') || current.startsWith(path.join(root, 'private') + path.sep)) &&
        ((stat.mode & 0o7777) !== (current === target ? 0o600 : 0o700) || stat.uid !== process.getuid())) fail('PERMISSIONS_REJECTED');
  }
  return target;
}

function readChecked(root, relative, maxBytes, privateFile = false) {
  const filename = safePath(root, relative, { privateFile });
  const before = fs.lstatSync(filename);
  if (before.size > maxBytes) fail('FILE_LIMIT');
  const fd = fs.openSync(filename, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW);
  try {
    const opened = fs.fstatSync(fd);
    if (opened.ino !== before.ino || opened.dev !== before.dev) fail('INTEGRITY_CHANGED');
    const bytes = Buffer.alloc(maxBytes + 1);
    let n = 0, count;
    do { count = fs.readSync(fd, bytes, n, bytes.length - n, null); n += count; } while (count && n < bytes.length);
    const after = fs.fstatSync(fd), current = fs.lstatSync(safePath(root, relative, { privateFile }));
    if (n > maxBytes || n !== before.size || before.mtimeMs !== after.mtimeMs || before.ctimeMs !== after.ctimeMs || current.ino !== opened.ino || current.dev !== opened.dev) fail('INTEGRITY_CHANGED');
    return bytes.subarray(0, n);
  } finally { fs.closeSync(fd); }
}

function context(root) {
  const bytes = readChecked(root, CATALOG_PATH, 100000);
  if (digest(bytes) !== CATALOG_SHA) fail('CATALOG_CHANGED');
  const catalog = strictJson(bytes.toString('utf8'));
  if (digest(readChecked(root, 'ml/data/splits/mitbih_original/rhythm_protocol_v1.json', 500000)) !== catalog.split_sha256) fail('SPLIT_CHANGED');
  const runtime = digest(RUNTIME_PATHS.map(p => digest(readChecked(root, p, 250000))).join(':'));
  return { catalog, catalogHash: digest(bytes), runtime };
}

function validateGrant(g, ctx, now = Date.now()) {
  if (!exact(g, ['schema', 'authorization_id', 'author', 'purpose', 'approved', 'revoked', 'issued_at', 'expires_at', 'catalog_sha256', 'runtime_sha256', 'records']) ||
      g.schema !== 'mitbih_reference_library_view/1.0.0' || g.purpose !== 'development_visualization_only' || g.approved !== true || typeof g.revoked !== 'boolean' ||
      typeof g.author !== 'string' || !g.author.trim() || g.author.length > 200 || /[\x00-\x1f\x7f]/.test(g.author) ||
      typeof g.authorization_id !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(g.authorization_id) ||
      g.catalog_sha256 !== ctx.catalogHash || g.runtime_sha256 !== ctx.runtime) fail('INVALID_AUTHORITY');
  if (g.revoked) fail('REVOKED');
  const instant = x => {
    if (typeof x !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(x) || new Date(Date.parse(x)).toISOString().replace('.000Z', 'Z') !== x) fail('INVALID_AUTHORITY');
    return Date.parse(x);
  };
  const start = instant(g.issued_at), end = instant(g.expires_at);
  if (!Number.isFinite(now) || end <= start || end - start > 86400000) fail('INVALID_AUTHORITY');
  if (now < start) fail('NOT_YET_VALID'); if (now >= end) fail('EXPIRED');
  if (!Array.isArray(g.records) || !g.records.length || g.records.length > 36) fail('INVALID_AUTHORITY');
  const seen = new Set();
  for (const row of g.records) {
    const record = ctx.catalog.records.find(r => r.record_id === row?.record_id);
    if (!exact(row, ['record_id', 'split', 'channels', 'start_tick', 'end_tick', 'amplitudes', 'annotations']) || !record ||
        !['train', 'validation'].includes(record.split) || row.split !== record.split || seen.has(row.record_id) ||
        !Array.isArray(row.channels) || !row.channels.length || row.channels.length > 2 || new Set(row.channels).size !== row.channels.length ||
        row.channels.some(ch => !Number.isSafeInteger(ch) || !record.channels.some(c => c.index === ch)) ||
        !Number.isSafeInteger(row.start_tick) || !Number.isSafeInteger(row.end_tick) || row.start_tick < 0 || row.end_tick > record.samples_per_channel || row.end_tick <= row.start_tick ||
        typeof row.amplitudes !== 'boolean' || typeof row.annotations !== 'boolean' || (!row.amplitudes && !row.annotations)) fail('SCOPE_REJECTED');
    seen.add(row.record_id);
  }
  return g;
}

function readAuthority(root, { isolated = false, now = Date.now() } = {}) {
  if (isolated) return { authorized: false, code: 'ISOLATED_FIXTURE_ONLY' };
  try {
    const ctx = context(root);
    const bytes = readChecked(root, GRANT_PATH, 65536, true);
    const grant = validateGrant(strictJson(new TextDecoder('utf8', { fatal: true }).decode(bytes)), ctx, now);
    return { authorized: true, grant, hash: digest(bytes), ctx };
  } catch (e) { return { authorized: false, code: e.code === 'ENOENT' ? 'NOT_AUTHORIZED' : e.code || 'INVALID_AUTHORITY' }; }
}

// Ordinary local development visualization. Not an experimental inference GO.
const LOCAL_POLICY = 'mitbih_local_development_view/1.0.0';
function readLocalAuthority(root, { isolated = false } = {}) {
  if (isolated) return { authorized: false, code: 'ISOLATED_FIXTURE_ONLY' };
  try {
    const ctx = context(root);
    const grant = { schema: LOCAL_POLICY, catalog_sha256: ctx.catalogHash, expires_at: null,
      records: ctx.catalog.records.filter(r => ['train', 'validation'].includes(r.split)).map(r => ({
        record_id: r.record_id, split: r.split, channels: r.channels.map(c => c.index),
        start_tick: 0, end_tick: r.samples_per_channel, amplitudes: true, annotations: true })) };
    return { authorized: true, grant, ctx, hash: digest(JSON.stringify(grant) + ctx.runtime) };
  } catch (e) { return { authorized: false, code: e.code || 'INVALID_AUTHORITY' }; }
}

function validateRequest(input, grant, catalog) {
  if (!exact(input, ['record_id', 'channel', 'start_tick', 'count', 'annotations'])) fail('INVALID_REQUEST');
  const record = catalog.records.find(r => r.record_id === input.record_id);
  const row = grant.records.find(r => r.record_id === input.record_id);
  if (!record || !['train', 'validation'].includes(record.split) || !row || !row.amplitudes ||
      !Number.isSafeInteger(input.channel) || !row.channels.includes(input.channel) ||
      !Number.isSafeInteger(input.start_tick) || !Number.isSafeInteger(input.count) || input.count < 1 || input.count > 7200 ||
      input.start_tick < row.start_tick || input.start_tick + input.count > row.end_tick ||
      typeof input.annotations !== 'boolean' || input.annotations && !row.annotations) fail('SCOPE_REJECTED');
  return { record, row };
}
module.exports = { context, readAuthority, validateGrant, validateRequest, strictJson, readChecked, safePath,
  readLocalAuthority, LOCAL_POLICY, CATALOG_PATH, CATALOG_SHA, GRANT_PATH, RUNTIME_PATHS, digest };
