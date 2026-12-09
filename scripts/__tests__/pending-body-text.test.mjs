// Guards footgun pending-body-text: skills/next/land.md must not tell a loop to put defaults as lines in a pending
// close's body, because parsePending refuses any text before the first "## " section. The two must agree.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it } from 'node:test';

import { parsePending } from '../plan/pending.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const FM = '---\ndate: 2026-12-09\nclose: 99.1\nsays: a guard now fails\n---\n';

describe('pending body text', () => {
  it('parsePending refuses text before the first section', () => {
    assert.throws(() => parsePending(`${FM}\nDefault taken: x\n`, 't.md'), /text before the first "## " section/);
  });

  it('parsePending takes the same default as a ## Decisions line', () => {
    const p = parsePending(`${FM}\n## Decisions\n- **D?loop-default** · a default taken under a loop\n`, 't.md');
    assert.equal(p.decisions.length, 1);
  });

  it('land.md says defaults go under ## Decisions, never in the close\'s body', () => {
    const land = fs.readFileSync(path.join(root, 'skills/next/land.md'), 'utf8');
    assert.ok(!/in the close'?s body/i.test(land), 'land.md still sends loop defaults to the close\'s body');
    assert.match(land, /Defaults taken under a loop[^\n]*## Decisions/);
  });
});
