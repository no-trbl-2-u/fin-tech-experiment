#!/usr/bin/env node
// scripts/deploy-check-cloudflare.mjs: `pnpm deploy:check` for the cockpit (spec 41, chunk 41.10, A20).
//
// Reads the GitHub check runs of a commit (GET /repos/{owner}/{repo}/commits/{sha}/check-runs, a public repository,
// so no token is needed; GITHUB_TOKEN or GH_TOKEN is used if set and never printed) and finds Cloudflare's Workers
// Builds check. Cloudflare creates one check run per build it starts; a push that changes nothing under cockpit/ is
// skipped by the build watch paths and makes no check (docs/specs/cockpit.md, runbook step 1).
//
// The kit's scripts/deploy-check.mjs (netlify, vercel, ...) is left as it was; this file is separate on purpose.
//
// Exit codes (the kit's contract, plus 4):
//   0  Cloudflare's check succeeded, or no check exists and nothing under cockpit/ changed (nothing to build)
//   1  Cloudflare's check failed (failure, timed out, cancelled, action required, stale)
//   2  the check was still running when --timeout ran out
//   3  GitHub could not be read (network, rate limit, bad answer) before the deadline, or bad flags
//   4  no Cloudflare check found within --absent-wait and cockpit/ changed: "no check found yet"
//
// Flags: --sha <sha> (default HEAD)  --repo owner/name  --since <rev> (changed files of <rev>..sha, for a push of
// several commits; default: the commit alone, first parent)  --timeout <s> (default 600)  --absent-wait <s>
// (default 180)  --interval <s> (default 10)  --any-branch (also check when HEAD is not on main)
import { execFileSync } from 'node:child_process'
import { pathToFileURL } from 'node:url'

// The one place the check is recognised. The check's exact name is not confirmed in Cloudflare's docs, so match
// loosely: the app's slug, or a name that holds one of these (compared in lower case).
export const MATCH = Object.freeze({
  appSlugs: ['cloudflare-workers-and-pages'],
  nameParts: ['fin-tech-cockpit', 'workers builds', 'cloudflare workers'],
})
export const WATCHED_PREFIX = 'cockpit/'
export const DEFAULT_REPO = 'no-trbl-2-u/fin-tech-experiment'

export function isCloudflareCheck(run, match = MATCH) {
  const slug = String(run?.app?.slug ?? '').toLowerCase()
  const name = String(run?.name ?? '').toLowerCase()
  return match.appSlugs.includes(slug) || match.nameParts.some((p) => name.includes(p))
}

const FAILED = new Set(['failure', 'timed_out', 'cancelled', 'action_required', 'stale', 'startup_failure'])
const OK = new Set(['success', 'neutral', 'skipped'])

export function touchesCockpit(files) {
  return (files ?? []).some((f) => String(f).replace(/\\/g, '/').startsWith(WATCHED_PREFIX))
}

// The decision, pure. checkRuns is the check_runs array of the API answer (or null when the API call failed).
// Returns { state, exit, message, matched }. state is one of:
//   success | failed | running | absent-ok | absent-wait | api-error
// running, absent-wait and api-error mean "poll again"; the caller turns them into exit 2, 4 or 3 at the deadline.
export function decide({ checkRuns, changedCockpit, match = MATCH }) {
  if (!Array.isArray(checkRuns)) {
    return { state: 'api-error', exit: 3, message: 'GitHub check runs could not be read', matched: [] }
  }
  const matched = checkRuns.filter((r) => isCloudflareCheck(r, match))
  const label = (r) => `${r.name ?? '(no name)'} [${r.app?.slug ?? 'no app'}]`
  if (matched.length === 0) {
    if (!changedCockpit) {
      return { state: 'absent-ok', exit: 0, message: 'no Cloudflare check, and nothing under cockpit/ changed: the build was skipped by the watch paths', matched }
    }
    return { state: 'absent-wait', exit: 4, message: 'no Cloudflare check found yet, and cockpit/ changed', matched }
  }
  const failed = matched.filter((r) => r.status === 'completed' && FAILED.has(r.conclusion))
  if (failed.length) {
    return { state: 'failed', exit: 1, message: `Cloudflare build failed: ${failed.map((r) => `${label(r)} ${r.conclusion}`).join('; ')}`, matched }
  }
  const open = matched.filter((r) => r.status !== 'completed')
  if (open.length) {
    return { state: 'running', exit: 2, message: `Cloudflare build is ${open.map((r) => `${label(r)} ${r.status}`).join('; ')}`, matched }
  }
  if (matched.every((r) => OK.has(r.conclusion))) {
    return { state: 'success', exit: 0, message: `Cloudflare build succeeded: ${matched.map(label).join('; ')}`, matched }
  }
  return { state: 'failed', exit: 1, message: `Cloudflare check ended with an unknown conclusion: ${matched.map((r) => `${label(r)} ${r.conclusion}`).join('; ')}`, matched }
}

// The poll loop, with the fetch, the clock and the sleep injected so a test runs without a network.
// getRuns() resolves to the check_runs array or null. Returns the final decision (with its exit code).
export async function run({ getRuns, changedCockpit, timeoutS = 600, absentWaitS = 180, intervalS = 10, now = Date.now, sleep, log = () => {}, match = MATCH }) {
  const t0 = now()
  const elapsed = () => (now() - t0) / 1000
  let last = ''
  for (;;) {
    const d = decide({ checkRuns: await getRuns(), changedCockpit, match })
    if (d.message !== last) { log(d.message); last = d.message }
    if (d.state === 'success' || d.state === 'failed' || d.state === 'absent-ok') return d
    const limit = d.state === 'absent-wait' ? Math.min(absentWaitS, timeoutS) : timeoutS
    if (elapsed() + intervalS > limit) return d // d.exit is already 2, 3 or 4
    await sleep(intervalS * 1000)
  }
}

function parseArgs(argv) {
  const o = { timeoutS: 600, absentWaitS: 180, intervalS: 10, anyBranch: false }
  const num = (v, k) => { const n = Number(v); if (!Number.isFinite(n) || n < 0) throw new Error(`${k} needs a number`); return n }
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i]
    const next = () => { if (i + 1 >= argv.length) throw new Error(`${a} needs a value`); return argv[++i] }
    if (a === '--sha') o.sha = next()
    else if (a === '--repo') o.repo = next()
    else if (a === '--since') o.since = next()
    else if (a === '--timeout') o.timeoutS = num(next(), a)
    else if (a === '--absent-wait') o.absentWaitS = num(next(), a)
    else if (a === '--interval') o.intervalS = Math.max(1, num(next(), a))
    else if (a === '--any-branch') o.anyBranch = true
    else throw new Error(`unknown flag ${a}`)
  }
  return o
}

const git = (...args) => execFileSync('git', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim()

function changedFiles(sha, since) {
  const out = since
    ? git('diff', '--name-only', `${since}..${sha}`)
    : git('diff-tree', '--no-commit-id', '--name-only', '-r', '--root', '-m', '--first-parent', sha)
  return out.split('\n').filter(Boolean)
}

async function main() {
  let o
  try { o = parseArgs(process.argv.slice(2)) } catch (e) { console.error(e.message); return 3 }
  const repo = o.repo ?? DEFAULT_REPO
  if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) { console.error('--repo must be owner/name'); return 3 }
  let sha
  try { sha = git('rev-parse', o.sha ?? 'HEAD') } catch { console.error('cannot resolve the commit'); return 3 }
  if (!/^[0-9a-f]{40}$/.test(sha)) { console.error('cannot resolve the commit'); return 3 }

  if (!o.anyBranch) {
    let branch = ''
    try { branch = git('branch', '--show-current') } catch { /* detached */ }
    if (branch && branch !== 'main') {
      console.log(`On branch ${branch}, not main: Cloudflare builds main only (non-production builds are off), so there is nothing to check. Use --any-branch to check anyway.`)
      return 0
    }
  }

  let files = []
  try { files = changedFiles(sha, o.since) } catch { console.error('cannot read the commit\'s changed files; treating cockpit/ as changed'); files = [WATCHED_PREFIX] }
  const changedCockpit = touchesCockpit(files)
  console.log(`Checking Cloudflare's build for ${sha.slice(0, 7)} in ${repo} (cockpit/ ${changedCockpit ? 'changed' : 'not changed'}).`)

  const token = process.env.GITHUB_TOKEN || process.env.GH_TOKEN
  const headers = { Accept: 'application/vnd.github+json', 'User-Agent': 'deploy-check-cloudflare', 'X-GitHub-Api-Version': '2022-11-28' }
  if (token) headers.Authorization = `Bearer ${token}`
  const getRuns = async () => {
    try {
      const res = await fetch(`https://api.github.com/repos/${repo}/commits/${sha}/check-runs?filter=latest&per_page=100`, { headers })
      if (!res.ok) { console.error(`GitHub answered ${res.status}`); return null }
      const body = await res.json()
      return Array.isArray(body?.check_runs) ? body.check_runs : null
    } catch { console.error('GitHub could not be reached'); return null }
  }

  const d = await run({
    getRuns, changedCockpit, timeoutS: o.timeoutS, absentWaitS: o.absentWaitS, intervalS: o.intervalS,
    sleep: (ms) => new Promise((r) => setTimeout(r, ms)), log: (m) => console.log(m),
  })
  for (const r of d.matched) console.log(`  matched: ${r.name} (app ${r.app?.slug ?? 'none'}), status ${r.status}, conclusion ${r.conclusion ?? 'none'}${r.html_url ? `, ${r.html_url}` : ''}`)
  if (d.exit === 1) console.error('Read the build log in Cloudflare (Workers & Pages > fin-tech-cockpit > Deployments), patch the cause, push again.')
  if (d.exit === 4) console.error('No Cloudflare check yet. Is the repository connected (runbook step 1) and the commit on main?')
  return d.exit
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exit(await main())
