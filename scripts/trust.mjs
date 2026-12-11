#!/usr/bin/env node
// Who the loop trusts, from .github/trusted-authors.json (the owner and Claude's own accounts).
//
// The repository can be public, so anyone can open an issue or comment on one. An agent reads an
// issue's text only when its author is trusted, and of its comments only the trusted ones. This is
// the one place that filter lives: skills list issues through it, never with a bare `gh issue list`.
//
//   node scripts/trust.mjs issues [gh issue list flags]   # trusted issues as JSON (author added to --json)
//   node scripts/trust.mjs issues --count [flags]         # how many
//   node scripts/trust.mjs check <login>                  # exit 0 trusted, 1 not
//
// Flags after `issues` go to `gh issue list` as they are (--repo, --state, --search, --label,
// --limit, --json). `--jq` and `--template` are refused: filtering happens here. When --json names
// `comments`, each issue keeps only the comments by trusted authors. Exit 1 on any gh failure,
// with nothing on stdout, so a caller never reads a failure as "no issues".
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const TRUST_FILE = path.join(ROOT, '.github', 'trusted-authors.json');

/** `app/github-actions` (gh CLI) and `github-actions[bot]` (REST) are the same account. */
export function normaliseLogin(login) {
  const s = String(login ?? '').trim().toLowerCase();
  return s.startsWith('app/') ? `${s.slice(4)}[bot]` : s;
}

export function loadTrust(file = TRUST_FILE) {
  const j = JSON.parse(readFileSync(file, 'utf8'));
  if (!Array.isArray(j.logins) || j.logins.length === 0) throw new Error(`${file}: no logins`);
  return new Set(j.logins.map(normaliseLogin));
}

export function isTrusted(login, trusted) {
  const n = normaliseLogin(login);
  return n !== '' && trusted.has(n);
}

const loginOf = (a) => (a && typeof a === 'object' ? a.login : a);

/** Trusted issues only; their comments cut to trusted authors when present. */
export function filterIssues(issues, trusted) {
  if (!Array.isArray(issues)) throw new Error('gh issue list did not return a list');
  return issues
    .filter((i) => isTrusted(loginOf(i?.author), trusted))
    .map((i) => (Array.isArray(i.comments)
      ? { ...i, comments: i.comments.filter((c) => isTrusted(loginOf(c?.author), trusted)) }
      : i));
}

/** The gh arguments, with `author` added to --json (or --json author when none was asked). */
export function ghArgs(flags) {
  const out = ['issue', 'list'];
  let sawJson = false;
  for (let i = 0; i < flags.length; i++) {
    const f = flags[i];
    if (f === '--jq' || f === '-q' || f === '--template' || f === '-t' || f.startsWith('--jq=') || f.startsWith('--template=')) {
      throw new Error(`${f} is not allowed: trust.mjs filters the JSON itself`);
    }
    if (f === '--json' || f.startsWith('--json=')) {
      const val = f === '--json' ? flags[++i] : f.slice('--json='.length);
      if (val === undefined) throw new Error('--json needs a field list');
      const fields = new Set(val.split(',').map((s) => s.trim()).filter(Boolean));
      fields.add('author');
      out.push('--json', [...fields].join(','));
      sawJson = true;
      continue;
    }
    out.push(f);
  }
  if (!sawJson) out.push('--json', 'number,author');
  return out;
}

function main(argv) {
  const [cmd, ...rest] = argv;
  if (cmd === 'check') {
    if (!rest[0]) throw new Error('usage: trust.mjs check <login>');
    return isTrusted(rest[0], loadTrust()) ? 0 : 1;
  }
  if (cmd === 'issues') {
    const count = rest.includes('--count');
    const args = ghArgs(rest.filter((a) => a !== '--count'));
    const raw = execFileSync('gh', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
    const kept = filterIssues(JSON.parse(raw || '[]'), loadTrust());
    process.stdout.write(count ? `${kept.length}\n` : `${JSON.stringify(kept, null, 2)}\n`);
    return 0;
  }
  throw new Error('usage: trust.mjs issues [--count] [gh issue list flags] | check <login>');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    process.exitCode = main(process.argv.slice(2));
  } catch (e) {
    process.stderr.write(`trust: ${e.message}\n`);
    process.exitCode = 1;
  }
}
