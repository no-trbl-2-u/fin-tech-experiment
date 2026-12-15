// Writes cockpit/src/commit.js from the build's commit sha (spec 41, chunk 41.10, A20).
//
// Cloudflare's build variables are not visible to the Worker at run time, so the sha is written into a module the
// Worker imports. Run as the Workers Builds "Build command" with the root directory /cockpit:
//   node scripts/write-commit.mjs
// Reads WORKERS_CI_COMMIT_SHA (a build variable Workers Builds injects). With it unset, nothing is written and the
// committed "unknown" stays (a local run). A value that is not 7 to 64 hex characters is never written into source:
// a manual deploy from the dashboard sets one (the first build, 2026-12-15, stopped on it), so the clone's own HEAD
// is asked of git instead, and when git gives no sha either the file is left as it is. The stamp never stops a
// build: every path exits 0. The file it writes is not committed; it exists only in the build container.
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";

export const SHA_PATTERN = /^[0-9a-f]{7,64}$/i;

export function renderCommit(sha) {
  if (typeof sha !== "string" || !SHA_PATTERN.test(sha)) throw new Error("not a commit sha");
  return `// Written by scripts/write-commit.mjs at build time. Not committed.\nexport const COMMIT = ${JSON.stringify(sha.toLowerCase())};\n`;
}

/** The clone's HEAD, as git says it. Throws when git or the clone is missing. */
export function gitHead(cwd = fileURLToPath(new URL("..", import.meta.url))) {
  return execFileSync("git", ["rev-parse", "HEAD"], { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], timeout: 10000 });
}

export function main(env = process.env, out = fileURLToPath(new URL("../src/commit.js", import.meta.url)), log = console, head = gitHead) {
  const given = env.WORKERS_CI_COMMIT_SHA;
  if (given === undefined || given === "") {
    log.log("WORKERS_CI_COMMIT_SHA is not set: commit.js left as it is");
    return 0;
  }
  let sha = given, from = "WORKERS_CI_COMMIT_SHA";
  if (!SHA_PATTERN.test(sha)) {
    log.log(`WORKERS_CI_COMMIT_SHA is not a hex commit sha (${given.length} characters): asking git for HEAD`);
    try { sha = String(head()).trim(); from = "git"; } catch { sha = ""; }
  }
  let text;
  try { text = renderCommit(sha); } catch {
    log.log("no commit sha from the build variable or from git: commit.js left as it is, /api/health will say unknown");
    return 0;
  }
  writeFileSync(out, text);
  log.log(`commit.js written for ${sha.slice(0, 7)} (from ${from})`);
  return 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exit(main());
