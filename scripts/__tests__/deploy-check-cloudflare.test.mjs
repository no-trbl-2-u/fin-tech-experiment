// Unit tests for scripts/deploy-check-cloudflare.mjs (spec 41, chunk 41.10, A20): canned GitHub answers, no network.
//   node --test scripts/__tests__/deploy-check-cloudflare.test.mjs
import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { decide, run, isCloudflareCheck, touchesCockpit, MATCH } from '../deploy-check-cloudflare.mjs'

const cf = (over = {}) => ({ name: 'Workers Builds: fin-tech-cockpit', app: { slug: 'cloudflare-workers-and-pages' }, status: 'completed', conclusion: 'success', ...over })
const other = { name: 'tests', app: { slug: 'github-actions' }, status: 'completed', conclusion: 'success' }

describe('matching', () => {
  it('matches by app slug or by a name part, and nothing else', () => {
    assert.ok(isCloudflareCheck(cf()))
    assert.ok(isCloudflareCheck({ name: 'x', app: { slug: 'cloudflare-workers-and-pages' } }))
    assert.ok(isCloudflareCheck({ name: 'Build of FIN-TECH-COCKPIT', app: { slug: 'whatever' } }))
    assert.ok(!isCloudflareCheck(other))
    assert.ok(!isCloudflareCheck({}))
    assert.ok(MATCH.appSlugs.length && MATCH.nameParts.length)
  })
  it('touchesCockpit looks at the path prefix only', () => {
    assert.ok(touchesCockpit(['README.md', 'cockpit/src/worker.js']))
    assert.ok(!touchesCockpit(['docs/cockpit/x.md', 'mycockpit/a', 'scripts/cockpit_limits.py']))
    assert.ok(!touchesCockpit([]))
  })
})

describe('decide', () => {
  it('success: exit 0', () => {
    const d = decide({ checkRuns: [other, cf()], changedCockpit: true })
    assert.deepEqual([d.state, d.exit], ['success', 0])
    assert.match(d.message, /succeeded/)
  })
  it('failure, timed out and cancelled: exit 1', () => {
    for (const conclusion of ['failure', 'timed_out', 'cancelled']) {
      const d = decide({ checkRuns: [cf({ conclusion })], changedCockpit: true })
      assert.deepEqual([d.state, d.exit], ['failed', 1], conclusion)
    }
  })
  it('a failed check wins over a succeeded one for the same commit', () => {
    const d = decide({ checkRuns: [cf(), cf({ conclusion: 'failure', name: 'Workers Builds: other' })], changedCockpit: true })
    assert.equal(d.exit, 1)
  })
  it('in progress or queued: running (exit 2 at the deadline)', () => {
    for (const status of ['in_progress', 'queued']) {
      const d = decide({ checkRuns: [cf({ status, conclusion: null })], changedCockpit: true })
      assert.deepEqual([d.state, d.exit], ['running', 2])
    }
  })
  it('absent and nothing under cockpit/ changed: exit 0', () => {
    const d = decide({ checkRuns: [other], changedCockpit: false })
    assert.deepEqual([d.state, d.exit], ['absent-ok', 0])
    assert.match(d.message, /skipped by the watch paths/)
  })
  it('absent and cockpit/ changed: no check found yet, exit 4 at the deadline', () => {
    const d = decide({ checkRuns: [other], changedCockpit: true })
    assert.deepEqual([d.state, d.exit], ['absent-wait', 4])
  })
  it('an answer that is not a list is an API error, exit 3', () => {
    for (const checkRuns of [null, undefined, {}, 'x']) assert.equal(decide({ checkRuns, changedCockpit: true }).exit, 3)
  })
  it('an unknown conclusion is a failure, never a pass', () => {
    assert.equal(decide({ checkRuns: [cf({ conclusion: 'weird' })], changedCockpit: true }).exit, 1)
  })
})

// A fake clock: sleep advances it.
function clock() { let t = 0; return { now: () => t, sleep: async (ms) => { t += ms } } }
const seq = (...answers) => { let i = 0; return async () => answers[Math.min(i++, answers.length - 1)] }

describe('run (the poll loop)', () => {
  it('waits for a running check, then returns its result', async () => {
    const c = clock(); const logs = []
    const d = await run({ getRuns: seq([cf({ status: 'in_progress', conclusion: null })], [cf({ status: 'in_progress', conclusion: null })], [cf()]), changedCockpit: true, intervalS: 10, timeoutS: 600, now: c.now, sleep: c.sleep, log: (m) => logs.push(m) })
    assert.equal(d.exit, 0)
    assert.equal(c.now(), 20_000)
    assert.equal(logs.length, 2) // a line per change of state, not per poll
  })
  it('a check that appears late is found within the absent wait', async () => {
    const c = clock()
    const d = await run({ getRuns: seq([other], [other], [cf({ conclusion: 'failure' })]), changedCockpit: true, intervalS: 10, absentWaitS: 60, now: c.now, sleep: c.sleep })
    assert.equal(d.exit, 1)
  })
  it('a check that never appears ends with exit 4 after the absent wait, not the full timeout', async () => {
    const c = clock()
    const d = await run({ getRuns: seq([other]), changedCockpit: true, intervalS: 10, absentWaitS: 60, timeoutS: 600, now: c.now, sleep: c.sleep })
    assert.equal(d.exit, 4)
    assert.ok(c.now() <= 60_000)
  })
  it('absent with no cockpit change returns at once with exit 0', async () => {
    const c = clock()
    const d = await run({ getRuns: seq([other]), changedCockpit: false, now: c.now, sleep: c.sleep })
    assert.equal(d.exit, 0)
    assert.equal(c.now(), 0)
  })
  it('a check that never finishes ends with exit 2 at the timeout', async () => {
    const c = clock()
    const d = await run({ getRuns: seq([cf({ status: 'in_progress', conclusion: null })]), changedCockpit: true, intervalS: 10, timeoutS: 50, now: c.now, sleep: c.sleep })
    assert.equal(d.exit, 2)
    assert.ok(c.now() <= 50_000)
  })
  it('API errors are retried, and end with exit 3 if they last', async () => {
    const c = clock()
    let d = await run({ getRuns: seq(null, null, [cf()]), changedCockpit: true, intervalS: 10, now: c.now, sleep: c.sleep })
    assert.equal(d.exit, 0)
    const c2 = clock()
    d = await run({ getRuns: seq(null), changedCockpit: true, intervalS: 10, timeoutS: 30, now: c2.now, sleep: c2.sleep })
    assert.equal(d.exit, 3)
  })
})
