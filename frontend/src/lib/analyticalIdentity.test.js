import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";
import { canonicalJson, sha256Hex } from "./analyticalIdentity.js";

test("metadata SHA-256 matches independent Node crypto for empty, Unicode, boundary and multi-block inputs", () => {
  const inputs = ["", "abc", "á/é/😀/数据", "\ud800", "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"];
  for (const length of [1, 55, 56, 63, 64, 65, 119, 120, 127, 128, 129, 4096]) {
    inputs.push("x".repeat(length));
  }
  for (const input of inputs) assert.equal(sha256Hex(input), createHash("sha256").update(input).digest("hex"));
  assert.equal(sha256Hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
});

test("canonical metadata reproduces the documentary temporal identity without asserting approval", () => {
  const policy = { temporal_policy_id: "rhythm_nonoverlap_10s", revision: "1.0.0",
    duration_seconds: 10, stride_seconds: 10, first_decision_offset_seconds: 10 };
  const original = JSON.stringify(policy);
  assert.equal(sha256Hex(canonicalJson(policy)), "00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731");
  assert.equal(canonicalJson(policy), canonicalJson(Object.fromEntries(Object.entries(policy).reverse())));
  assert.equal(JSON.stringify(policy), original);
});

test("canonical identity rejects missing/nonfinite/unsupported/cyclic metadata instead of ambiguous coercion", () => {
  const cycle = {}; cycle.self = cycle;
  for (const value of [undefined, NaN, Infinity, { x: undefined }, { x: NaN }, 1n, new Date(), cycle, Array(2)]) {
    assert.throws(() => canonicalJson(value), TypeError);
  }
  assert.throws(() => sha256Hex(null), TypeError);
  const shared = { x: 1 };
  assert.equal(canonicalJson([shared, shared, null]), '[{"x":1},{"x":1},null]');
});
