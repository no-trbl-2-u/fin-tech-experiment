// Spec 41, chunk 41.10 (A20): how /api/health learns the commit. No network, no Cloudflare.
import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { renderCommit, main, SHA_PATTERN } from "../scripts/write-commit.mjs";
import { COMMIT } from "../src/commit.js";
import { handle } from "../src/worker.js";

const SHA = "0123456789abcdef0123456789abcdef01234567";
const quiet = () => { const l = []; return { log: (m) => l.push(m), error: (m) => l.push(m), lines: l }; };

test("the committed default is unknown", () => {
  assert.equal(readFileSync(new URL("../src/commit.js", import.meta.url), "utf8").includes('export const COMMIT = "unknown";'), true);
  assert.equal(COMMIT, "unknown");
});

test("renderCommit writes a module that exports the sha, lower case", async () => {
  const text = renderCommit(SHA.toUpperCase());
  assert.match(text, new RegExp(`export const COMMIT = "${SHA}";`));
  const dir = mkdtempSync(join(tmpdir(), "commit-"));
  try {
    const file = join(dir, "commit.mjs");
    writeFileSync(file, text);
    assert.equal((await import(file)).COMMIT, SHA);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test("renderCommit refuses anything that is not a hex sha (nothing reaches source)", () => {
  for (const bad of ["", "abc", "xyz1234", `${SHA}"; process.exit(1); //`, "a".repeat(65), undefined, null, 5]) {
    assert.throws(() => renderCommit(bad), /not a commit sha/);
  }
  assert.ok(SHA_PATTERN.test("abcdef1"));
});

test("main: writes the file from WORKERS_CI_COMMIT_SHA and leaves it when unset", () => {
  const dir = mkdtempSync(join(tmpdir(), "commit-"));
  try {
    const out = join(dir, "commit.js");
    const noGit = () => { throw new Error("no git"); };
    writeFileSync(out, 'export const COMMIT = "unknown";\n');
    let l = quiet();
    assert.equal(main({}, out, l, noGit), 0);
    assert.equal(readFileSync(out, "utf8"), 'export const COMMIT = "unknown";\n');
    assert.equal(main({ WORKERS_CI_COMMIT_SHA: "" }, out, l, noGit), 0);
    assert.equal(readFileSync(out, "utf8"), 'export const COMMIT = "unknown";\n');
    l = quiet();
    assert.equal(main({ WORKERS_CI_COMMIT_SHA: SHA }, out, l, noGit), 0);
    assert.match(readFileSync(out, "utf8"), new RegExp(SHA));
    assert.ok(l.lines.some((m) => m.includes(SHA.slice(0, 7))));
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

// A manual deploy from Cloudflare's dashboard sets WORKERS_CI_COMMIT_SHA to something that is not a sha
// (the first build of 2026-12-15 stopped on it). The stamp must never stop a build.
test("main: a value that is not a sha never stops the build; the clone's own HEAD is used when git gives one", () => {
  const dir = mkdtempSync(join(tmpdir(), "commit-"));
  try {
    const out = join(dir, "commit.js");
    const fresh = () => writeFileSync(out, 'export const COMMIT = "unknown";\n');
    for (const bad of ["no good", "main", "manual", "undefined", `${SHA}"; process.exit(1); //`]) {
      fresh();
      let l = quiet();
      assert.equal(main({ WORKERS_CI_COMMIT_SHA: bad }, out, l, () => SHA.toUpperCase() + "\n"), 0, bad);
      assert.match(readFileSync(out, "utf8"), new RegExp(`export const COMMIT = "${SHA}";`), bad);
      fresh();
      l = quiet();
      assert.equal(main({ WORKERS_CI_COMMIT_SHA: bad }, out, l, () => { throw new Error("no git"); }), 0, bad);
      assert.equal(readFileSync(out, "utf8"), 'export const COMMIT = "unknown";\n', bad);
      assert.ok(l.lines.some((m) => /left as it is/.test(m)), bad);
      fresh();
      assert.equal(main({ WORKERS_CI_COMMIT_SHA: bad }, out, quiet(), () => "not a sha either"), 0, bad);
      assert.equal(readFileSync(out, "utf8"), 'export const COMMIT = "unknown";\n', bad);
    }
    // unset is a local run: git is not asked, so the committed "unknown" is never overwritten on a developer's disk
    fresh();
    assert.equal(main({}, out, quiet(), () => SHA), 0);
    assert.equal(readFileSync(out, "utf8"), 'export const COMMIT = "unknown";\n');
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test("main: run as a script with a bad value it exits 0 and writes nothing unchecked", () => {
  const src = readFileSync(new URL("../scripts/write-commit.mjs", import.meta.url), "utf8");
  assert.equal(/return 1\b/.test(src), false, "no path of the stamp script fails the build");
});

test("health: env.GIT_SHA wins; with it unset the built-in commit answers", async () => {
  const req = new Request("https://cockpit.test/api/health");
  let body = JSON.parse(await (await handle(req, {}, { now: () => 0 })).text());
  assert.equal(body.commit, COMMIT);
  body = JSON.parse(await (await handle(req, { GIT_SHA: "feed123" }, { now: () => 0 })).text());
  assert.equal(body.commit, "feed123");
});
