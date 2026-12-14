// Writes cockpit/src/commit.js from the build's commit sha (spec 41, chunk 41.10, A20).
//
// Cloudflare's build variables are not visible to the Worker at run time, so the sha is written into a module the
// Worker imports. Run as the Workers Builds "Build command" with the root directory /cockpit:
//   node scripts/write-commit.mjs
// Reads WORKERS_CI_COMMIT_SHA (a build variable Workers Builds injects). With it unset, nothing is written and the
// committed "unknown" stays (a local run). A value that is not 7 to 64 hex characters stops the build (exit 1): it is
// never written into source. The file it writes is not committed; it exists only in the build container.
import { writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";

export const SHA_PATTERN = /^[0-9a-f]{7,64}$/i;

export function renderCommit(sha) {
  if (typeof sha !== "string" || !SHA_PATTERN.test(sha)) throw new Error("not a commit sha");
  return `// Written by scripts/write-commit.mjs at build time. Not committed.\nexport const COMMIT = ${JSON.stringify(sha.toLowerCase())};\n`;
}

export function main(env = process.env, out = fileURLToPath(new URL("../src/commit.js", import.meta.url)), log = console) {
  const sha = env.WORKERS_CI_COMMIT_SHA;
  if (sha === undefined || sha === "") {
    log.log("WORKERS_CI_COMMIT_SHA is not set: commit.js left as it is");
    return 0;
  }
  let text;
  try { text = renderCommit(sha); } catch {
    log.error("WORKERS_CI_COMMIT_SHA is not a hex commit sha: build stopped");
    return 1;
  }
  writeFileSync(out, text);
  log.log(`commit.js written for ${sha.slice(0, 7)}`);
  return 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exit(main());
