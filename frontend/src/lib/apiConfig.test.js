import assert from "node:assert/strict";
import test from "node:test";
import { getApiUrl, requestResearchJson, resolveLocalApiUrl } from "./apiConfig.js";

test("local API follows the browser alias in both directions, preserving port and path", () => {
  for (const [api, browser] of [["127.0.0.1", "localhost"], ["localhost", "127.0.0.1"]]) {
    assert.equal(resolveLocalApiUrl(`http://${api}:44007/service`, `http://${browser}:5173/replay`),
      `http://${browser}:44007/service`);
    assert.equal(resolveLocalApiUrl(`http://${api}:4000`, `http://${browser}:5173/`),
      `http://${browser}:4000`);
    assert.equal(resolveLocalApiUrl(`http://${api}:4000/base?q=1#part`, `http://${browser}:5173/`),
      `http://${browser}:4000/base?q=1#part`);
  }
});

test("matching aliases and the non-browser default are unchanged", () => {
  for (const host of ["localhost", "127.0.0.1"]) {
    const base = `http://${host}:44007/service`;
    assert.equal(resolveLocalApiUrl(base, `http://${host}:5173/`), base);
    assert.equal(resolveLocalApiUrl(base, undefined), base);
  }
});

test("remote, wildcard, IPv6 and non-HTTP destinations are never redirected", () => {
  for (const api of ["http://192.168.1.31:4000", "http://0.0.0.0:4000", "http://[::1]:4000",
    "https://localhost:4000", "ws://localhost:4000", "http://api.example:4000", "http://localhost.example:4000"]) {
    assert.equal(resolveLocalApiUrl(api, "http://127.0.0.1:5173/"), api);
  }
  const api = "http://127.0.0.1:4000";
  for (const page of ["https://localhost:5173/", "http://192.168.1.31:5173/", "http://0.0.0.0:5173/",
    "http://localhost.example:5173/", "http://[::1]:5173/", "file:///index.html"]) {
    assert.equal(resolveLocalApiUrl(api, page), api);
  }
});

test("credentials, relative URLs and malformed configuration have no fallback", () => {
  for (const api of ["http://user:pass@localhost:4000", "http://localhost:bad", "not a URL", "/api", ""]) {
    assert.equal(resolveLocalApiUrl(api, "http://127.0.0.1:5173/"), api);
  }
  const api = "http://127.0.0.1:4000";
  for (const page of ["http://user:pass@localhost:5173/", "not a URL", undefined]) {
    assert.equal(resolveLocalApiUrl(api, page), api);
  }
});

test("the shared HTTP client uses the local browser hostname without changing its request", async () => {
  const originalLocation = Object.getOwnPropertyDescriptor(globalThis, "location");
  Object.defineProperty(globalThis, "location", { configurable: true, value: { href: "http://127.0.0.1:5173/" } });
  try {
    assert.equal(getApiUrl(), "http://127.0.0.1:4000");
    const body = JSON.stringify({ fixture: true });
    let requested;
    const result = await requestResearchJson("/api/probe", {
      method: "POST", body,
      fetchImpl: async (url, options) => {
        requested = { url, options };
        return { ok: true, status: 200, json: async () => ({ fixture: true }) };
      }
    });
    assert.deepEqual(result, { fixture: true });
    assert.equal(requested.url, "http://127.0.0.1:4000/api/probe");
    assert.equal(requested.options.method, "POST");
    assert.equal(requested.options.body, body);
    assert.equal(requested.options.headers["Content-Type"], "application/json");
  } finally {
    if (originalLocation) Object.defineProperty(globalThis, "location", originalLocation);
    else delete globalThis.location;
  }
});
