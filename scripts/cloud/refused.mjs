#!/usr/bin/env node
// scripts/cloud/refused.mjs: a tick the model refused is a failure, not a quiet day (plan/17, chunk 17.2).
//
//   node scripts/cloud/refused.mjs check <execution file> [--quota-status <status>]
//       Reads the Claude Code stream-json file of the tick. When the run's result says the model was not logged
//       in, or the token or key was refused (an authentication error, an expired or revoked token), it prints one
//       `::error::` line, sets `refused` (true|false) and `why` on $GITHUB_OUTPUT and exits 1, which fails the build
//       job so that the release job's "Cloud build tick crashed" issue opens. Anything else exits 0: a tick with no
//       ready chunk never reaches the model, a tick that built nothing says so in its own words, and a weekly
//       quota lockout (`--quota-status rejected`, or its own wording) is the pause issue's business, not this one's.
//
// The agent's result text is data: this reads it and never acts on it. Zero dependencies beside quota.mjs and
// lost.mjs, which sit next to this file (the build job copies all three out before the agent runs).
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resultText } from './lost.mjs';
import { parseMessages } from './quota.mjs';

/** What a refused model call says, in the CLI's words: the first that matches names the refusal. */
const REFUSALS = [
  [/not logged in|please run \/login/i, 'the model was not logged in'],
  [/authentication_error|authentication_failed|authentication failed/i, 'the model call failed authentication'],
  [/invalid (api key|x-api-key|bearer token|authentication credentials)/i, 'the model token was refused'],
  [/oauth token (has )?(expired|been revoked|is invalid|revoked)/i, 'the model token expired or was revoked'],
  [/token (was |has been |is )?(revoked|refused|rejected|invalid|expired)/i, 'the model token was refused'],
  [/api error:?\s*401|\b401\b.*unauthori[sz]ed|unauthori[sz]ed.*\b401\b/i, 'the model call was refused (401)'],
];
const QUOTA = /usage limit|weekly limit|rate.?limit|quota/i;
const AUTH_ERRORS = new Set(['authentication_failed', 'invalid_api_key', 'oauth_org_not_allowed']);

/** The reason a tick's messages show a refused model call, or null. A quota lockout is never a refusal. */
export function refusedReason(messages, { quotaStatus = '' } = {}) {
  if (String(quotaStatus).trim() === 'rejected') return null;
  const list = Array.isArray(messages) ? messages.filter((m) => m && typeof m === 'object') : [];
  const result = [...list].reverse().find((m) => m.type === 'result');
  const text = resultText(list);
  // A short, whole-result message (or one the CLI flags as an error) is the CLI speaking; a long result that merely
  // mentions a token is the agent's own report on its work, and is not a refusal.
  const cli = result && (result.is_error === true || text.trim().length <= 200);
  if (cli && !QUOTA.test(text)) {
    for (const [re, why] of REFUSALS) if (re.test(text)) return why;
  }
  if (list.some((m) => m.type === 'assistant' && AUTH_ERRORS.has(String(m.error ?? '')))) {
    return 'the model call failed authentication';
  }
  return null;
}

function emit(env, outputs) {
  const lines = Object.entries(outputs).map(([k, v]) => `${k}=${String(v ?? '').replace(/[\r\n]+/g, ' ')}`);
  try {
    if (env.GITHUB_OUTPUT) fs.appendFileSync(env.GITHUB_OUTPUT, lines.join('\n') + '\n');
  } catch {}
}

export function main(argv, { env = process.env } = {}) {
  const [cmd, ...rest] = argv;
  if (cmd !== 'check') {
    console.error('usage: node scripts/cloud/refused.mjs check <execution file> [--quota-status <status>]');
    return 2;
  }
  let file = '';
  let quotaStatus = '';
  for (let i = 0; i < rest.length; i++) {
    if (rest[i] === '--quota-status') quotaStatus = rest[++i] ?? '';
    else if (!file) file = rest[i];
  }
  let text = '';
  try {
    text = fs.readFileSync(file, 'utf8');
  } catch {
    text = '';
  }
  const why = refusedReason(parseMessages(text), { quotaStatus });
  if (!why) {
    console.log('model check: not refused');
    emit(env, { refused: 'false', why: '' });
    return 0;
  }
  console.log(`::error title=The model refused the tick::${why}. Renew CLAUDE_CODE_OAUTH_TOKEN (.github/CLOUD_LOOP.md, step 1).`);
  emit(env, { refused: 'true', why });
  return 1;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  process.exitCode = main(process.argv.slice(2));
}
