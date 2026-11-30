// Presentation-only summary of geometry already accepted and projected onto the
// signal. This module neither classifies samples nor interprets model scores.
const finite = value => typeof value === 'number' && Number.isFinite(value);
const validKey = value => typeof value === 'string' && value.trim().length > 0;
const validBounds = (start, end) => finite(start) && finite(end) && end > start && finite(end - start);

function mergeFragments(fragments) {
  const ordered = fragments.toSorted((a, b) => a.startMs - b.startMs || a.endMs - b.endMs);
  const merged = [];
  for (const fragment of ordered) {
    const previous = merged.at(-1);
    // Exact adjacency is enough. A tolerance here would silently fill small gaps.
    if (previous && fragment.startMs <= previous.endMs) {
      previous.endMs = Math.max(previous.endMs, fragment.endMs);
    } else merged.push({ ...fragment });
  }
  return merged;
}

/** Summarize only positive temporal support actually present in the projection.
 * startMs/endMs retain the original interval, while fragments are its visible
 * support in the original clock. Different keys are never merged together.
 */
export function summarizeArrhythmiaVisibility(projected, { contextKey, windowSeconds } = {}) {
  const snapshot = {
    contextKey: validKey(contextKey) ? contextKey : null,
    windowSeconds: finite(windowSeconds) && windowSeconds > 0 ? windowSeconds : null,
    keys: [], partialKeys: [], coverage: [],
  };
  if (!snapshot.contextKey || snapshot.windowSeconds === null || !Array.isArray(projected)) return snapshot;

  const groups = new Map();
  for (const part of projected) {
    if (!validKey(part?.key)) continue;
    const { key, startMs, endMs, visibleStartMs, visibleEndMs } = part;
    let group = groups.get(key);
    if (!group) {
      group = { key, startMs, endMs, invalid: false, fragments: [] };
      groups.set(key, group);
    }
    // Conflicting original bounds invalidate the whole identity, even when the
    // conflicting row has no visible area. Choosing either support would guess.
    if (!validBounds(startMs, endMs) || group.startMs !== startMs || group.endMs !== endMs) {
      group.invalid = true;
      continue;
    }
    if (group.invalid || !validBounds(visibleStartMs, visibleEndMs)) continue;
    const clippedStart = Math.max(startMs, visibleStartMs);
    const clippedEnd = Math.min(endMs, visibleEndMs);
    if (clippedEnd > clippedStart) group.fragments.push({ startMs: clippedStart, endMs: clippedEnd });
  }

  for (const group of groups.values()) {
    if (group.invalid || group.fragments.length === 0) continue;
    const fragments = mergeFragments(group.fragments);
    const visibleDurationMs = fragments.reduce((total, part) => total + (part.endMs - part.startMs), 0);
    if (!finite(visibleDurationMs) || visibleDurationMs <= 0) continue;
    snapshot.coverage.push({ key: group.key, startMs: group.startMs, endMs: group.endMs,
      visibleDurationMs, fragments });
  }
  snapshot.coverage.sort((a, b) => a.startMs - b.startMs || a.endMs - b.endMs ||
    (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));
  snapshot.keys = snapshot.coverage.map(item => item.key);
  snapshot.partialKeys = snapshot.coverage.filter(item => item.fragments.length !== 1 ||
    item.fragments[0].startMs !== item.startMs || item.fragments[0].endMs !== item.endMs).map(item => item.key);
  return snapshot;
}

/** Quantization is only a publication signature; never use it as geometry.
 * Keys, original bounds, context, scale and topology remain exact. Every
 * fragment is retained even if both ends round to the same 100 ms bucket.
 * Edge-contact flags also publish first/last contact without waiting a bucket.
 * This limits ordinary scrolling updates, but is not a wall-clock throttle.
 */
export function visibilitySignature(snapshot) {
  const quantize = value => Math.round(value / 100) * 100;
  return JSON.stringify({
    contextKey: snapshot?.contextKey ?? null,
    windowSeconds: snapshot?.windowSeconds ?? null,
    keys: snapshot?.keys ?? [],
    partialKeys: snapshot?.partialKeys ?? [],
    coverage: (snapshot?.coverage ?? []).map(item => [item.key, item.startMs, item.endMs,
      item.fragments.map(fragment => [quantize(fragment.startMs), quantize(fragment.endMs),
        fragment.startMs === item.startMs, fragment.endMs === item.endMs])]),
  });
}
