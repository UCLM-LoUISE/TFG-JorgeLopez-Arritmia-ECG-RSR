const fs = require('node:fs');
const path = require('node:path');
const { canonical, sha256 } = require('./artifactRegistry');

const BUILD_SHA = '22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607';
const AUTHORIZATION_RELATIVE_PATH = 'private/issue142/replay_development_authorization.json';
const MAX_AUTHORIZATION_BYTES = 65536;
const AUTHORIZATION_LIFETIME_MS = 24 * 60 * 60 * 1000;
const GRANT_KEYS = ['approved', 'operation', 'build_sha256', 'author', 'authorization_id',
  'issued_at', 'expires_at', 'revoked', 'records'];
const RECORD_KEYS = ['record_id', 'split', 'start_tick', 'end_tick', 'visible_end_tick', 'auxiliary_purpose'];
const RECORD_SPLITS = Object.freeze({ 100: 'train', 203: 'validation' });

function rejected(code = 'DEVELOPMENT_REPLAY_AUTHORIZATION_INVALID') {
  return Object.assign(new Error(code), { code });
}

function exactKeys(value, keys) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).sort().join('|') === [...keys].sort().join('|');
}

function instant(value) {
  if (typeof value !== 'string'
      || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(value)) throw rejected();
  const result = Date.parse(value);
  const normalized = value.includes('.') ? value : value.replace('Z', '.000Z');
  if (!Number.isFinite(result) || new Date(result).toISOString() !== normalized) throw rejected();
  return result;
}

// This validates a single, immutable reading scope. It never grants model
// loading, forwards, or a renewed lifetime merely because the server restarts.
function validateReplayGrant(grant, { now = Date.now } = {}) {
  if (!exactKeys(grant, GRANT_KEYS) || grant.approved !== true
      || grant.operation !== 'replay_development' || grant.build_sha256 !== BUILD_SHA
      || typeof grant.author !== 'string' || !grant.author.trim() || grant.author.length > 200
      || /[\x00-\x1f\x7f]/.test(grant.author)
      || typeof grant.authorization_id !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(grant.authorization_id)
      || typeof grant.revoked !== 'boolean') throw rejected();
  if (grant.revoked) throw rejected('DEVELOPMENT_REPLAY_AUTHORIZATION_REVOKED');
  const issued = instant(grant.issued_at), expires = instant(grant.expires_at);
  const observed = typeof now === 'function' ? now() : now;
  if (!Number.isFinite(observed) || expires - issued !== AUTHORIZATION_LIFETIME_MS) throw rejected();
  if (issued > observed) throw rejected('DEVELOPMENT_REPLAY_AUTHORIZATION_NOT_YET_VALID');
  if (expires <= observed) throw rejected('DEVELOPMENT_REPLAY_AUTHORIZATION_EXPIRED');
  if (!Array.isArray(grant.records) || grant.records.length !== 2) throw rejected();
  const seen = new Set();
  for (const record of grant.records) {
    if (!exactKeys(record, RECORD_KEYS) || typeof record.record_id !== 'string'
        || !Object.hasOwn(RECORD_SPLITS, record.record_id) || seen.has(record.record_id)
        || record.split !== RECORD_SPLITS[record.record_id]
        || record.start_tick !== 0 || record.end_tick !== 7201 || record.visible_end_tick !== 7200
        || record.auxiliary_purpose !== 'causal_boundary') throw rejected();
    seen.add(record.record_id);
  }
  return structuredClone(grant);
}

// JSON.parse alone silently accepts repeated fields (e.g. revoked=true then
// revoked=false). Reject repetitions, including escaped spellings of a key.
function parseGrant(text) {
  const parsed = JSON.parse(text);
  const tokens = text.match(/"(?:\\.|[^"\\])*"|[{}\[\]:,]|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null/g) || [];
  let index = 0;
  function value() {
    const token = tokens[index++];
    if (token === '{') {
      const keys = new Set();
      if (tokens[index] === '}') { index += 1; return; }
      while (index < tokens.length) {
        const key = JSON.parse(tokens[index++]);
        if (keys.has(key)) throw rejected();
        keys.add(key);
        if (tokens[index++] !== ':') throw rejected();
        value();
        const next = tokens[index++];
        if (next === '}') return;
        if (next !== ',') throw rejected();
      }
      throw rejected();
    }
    if (token === '[') {
      if (tokens[index] === ']') { index += 1; return; }
      while (index < tokens.length) {
        value();
        const next = tokens[index++];
        if (next === ']') return;
        if (next !== ',') throw rejected();
      }
      throw rejected();
    }
    if (token === undefined) throw rejected();
  }
  value();
  if (index !== tokens.length) throw rejected();
  return parsed;
}

function checkPath(repoRoot, filename) {
  const root = path.resolve(repoRoot);
  const privateRoot = path.join(root, 'private');
  const allowedRoot = path.join(privateRoot, 'issue142');
  const target = path.resolve(root, filename);
  if (target === allowedRoot || !target.startsWith(`${allowedRoot}${path.sep}`)) {
    throw rejected('DEVELOPMENT_REPLAY_AUTHORIZATION_PATH_REJECTED');
  }
  let current = path.parse(target).root;
  for (const part of target.slice(current.length).split(path.sep)) {
    current = path.join(current, part);
    const stat = fs.lstatSync(current);
    if (stat.isSymbolicLink() || (current !== target && !stat.isDirectory())
        || (current === target && !stat.isFile())) {
      throw rejected('DEVELOPMENT_REPLAY_AUTHORIZATION_PATH_REJECTED');
    }
    if (current === privateRoot || current === allowedRoot || current.startsWith(`${allowedRoot}${path.sep}`)) {
      const mode = current === target ? 0o600 : 0o700;
      if ((stat.mode & 0o7777) !== mode
          || (typeof process.getuid === 'function' && stat.uid !== process.getuid())) {
        throw rejected('DEVELOPMENT_REPLAY_AUTHORIZATION_PERMISSIONS_REJECTED');
      }
    }
  }
  if (fs.realpathSync(target) !== target) throw rejected('DEVELOPMENT_REPLAY_AUTHORIZATION_PATH_REJECTED');
  return target;
}

function readReplayAuthority({ repoRoot, isolated = false, now = Date.now } = {}) {
  if (isolated) return { authorized: false, blockers: ['ISOLATED_FIXTURE_ONLY'] };
  let fd;
  try {
    if (typeof repoRoot !== 'string' || !repoRoot) throw rejected();
    const configured = process.env.ECG_REPLAY_AUTHORIZATION || AUTHORIZATION_RELATIVE_PATH;
    const target = checkPath(repoRoot, configured);
    const before = fs.lstatSync(target);
    if (before.size > MAX_AUTHORIZATION_BYTES) throw rejected();
    fd = fs.openSync(target, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW);
    const opened = fs.fstatSync(fd);
    if (!opened.isFile() || opened.dev !== before.dev || opened.ino !== before.ino
        || (opened.mode & 0o7777) !== 0o600) throw rejected();
    const bytes = Buffer.alloc(MAX_AUTHORIZATION_BYTES + 1);
    let count = 0, read;
    do {
      read = fs.readSync(fd, bytes, count, bytes.length - count, null);
      count += read;
    } while (read > 0 && count < bytes.length);
    const after = fs.fstatSync(fd);
    if (count > MAX_AUTHORIZATION_BYTES || count !== after.size || before.size !== after.size
        || before.mtimeMs !== after.mtimeMs || before.ctimeMs !== after.ctimeMs
        || checkPath(repoRoot, configured) !== target) throw rejected();
    const current = fs.lstatSync(target);
    if (current.dev !== after.dev || current.ino !== after.ino) throw rejected();
    const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes.subarray(0, count));
    const grant = validateReplayGrant(parseGrant(text), { now });
    return { authorized: true, grant, authorization_hash: sha256(canonical(grant)), blockers: [] };
  } catch (error) {
    const code = error.code === 'ENOENT' ? 'DEVELOPMENT_REPLAY_AUTHORIZATION_MISSING'
      : typeof error.code === 'string' && error.code.startsWith('DEVELOPMENT_REPLAY_AUTHORIZATION_')
        ? error.code : 'DEVELOPMENT_REPLAY_AUTHORIZATION_INVALID';
    return { authorized: false, blockers: [code] };
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
}

module.exports = { readReplayAuthority, validateReplayGrant, BUILD_SHA, AUTHORIZATION_RELATIVE_PATH,
  MAX_AUTHORIZATION_BYTES, AUTHORIZATION_LIFETIME_MS };
