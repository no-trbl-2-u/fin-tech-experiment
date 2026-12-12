# Roadmap: from research to an aligned, simulator-tested plan

Status on 2026-12-06: Phases 0–2 done (interview rounds 0–4). Charter signed. The analysis audit is done (`docs/experiments/analysis-audit-2026-12-05.md`). ADRs 0027, 0028, 0029, 0030, 0031 and 0033 accepted on 2026-12-06; ADRs 0035–0039 record the owner's 2026-12-06 decisions (CVaR gate limb, daily-loop evidence bar, paper stage as a plumbing check, runtime limits, sealed holdout). Next: plan spec 18, 'The loop proves an edge before it changes a rule'.

Each phase does two things: it settles something with the owner, and it leaves the repo with more of the project in it. A phase is done when its "repo gains" exist and the owner has signed off. Rules for what is binding are in `CLAUDE.md`.

## The three foundations

These matter more than any tool choice, and every phase feeds them.

1. **One order of authority.** Charter, then ADRs, then specs. Research is evidence only (ADR-0001).
2. **Results are written down.** Every test has its hypothesis and pass/fail numbers recorded and every attempt is counted. Pre-registration is no longer required and there is no attempt cap (ADR-0030). Without this a simulator produces good-looking noise.
3. **Limits live in one file that the code reads.** The charter's numbers go into `config/limits.yaml`, and the risk governor reads that file. Nobody retypes a limit.

## Phase 0: Foundation

- **Align:** research is reference material, not decisions.
- **Repo gains:** `CLAUDE.md`, `docs/adr/` with the template and ADR-0001, `.gitignore`, and the research merged from PR #1.

## Phase 1: Primer

- **Align:** the owner reads the briefing's bottom line, comparison table and glossary, and notes what is unclear.
- **Repo gains:**
  - `docs/GLOSSARY.md`: each term in plain words, added the first time it comes up. It grows for the life of the project.
  - `docs/QUESTIONS.md`: open questions, each with who asked and what it blocks.

## Phase 2: Interview

Four rounds, run with the `fin-tech-interview` skill under the rules in `docs/interview/RULES.md`: situation; goal and money; focus and autonomy; limits, pre-mortem and plan choice. The ten open questions from the research are the starting list.

- **Align:** the owner's answers.
- **Repo gains:**
  - `docs/interview/round-N.md`: the questions and the owner's answers as given.
  - One ADR per settled answer, for example asset scope, approval mode, the role of the news idea, where the system runs, the plan.
  - Anything not settled goes to `docs/QUESTIONS.md`.

### Focus: what the research says (reference, not decided)

- Stocks and ETFs cost $0 commission on Robinhood; the cost is the bid-ask spread.
- Crypto costs about 1.5 to 2% per round trip on the default route.
- Options: the research advises leaving them out of version 1.
- Shorting needs margin, and agentic accounts get no intraday margin, so it is probably unavailable. To confirm in Phase 3.
- Currency exchange was not covered by the research.

## Phase 3: Account and contract checks

- **Align:** what the account can and cannot do, so no plan rests on a guess.
- **Checks:** read the Agents Agreement and Agentic Account agreement; trade-approval default and exceptions; day-trading and good-faith-violation rules; crypto fee route; a read-only pass over the account; shorting and currency exchange if still in scope.
- **Repo gains:**
  - `docs/ACCOUNT-FACTS.md`: each fact with its source and the date checked.
  - An ADR wherever a fact forces a decision, for example "shorting is out of scope".

## Phase 4: Charter

- **Align:** the owner signs one page. This is the definition of aligned.
- **Repo gains:**
  - `CHARTER.md`: goal and benchmark, scope, money, hard limits, stage gates with pass/fail numbers, kill criteria, roles.
  - `config/limits.yaml`: the charter's limits in a form the code reads.
  - `docs/experiments/README.md` and `0000-template.md`: the experiment register. An entry has a hypothesis, the metric, the pass/fail numbers and the count of tuning attempts, all written with the run (ADR-0030).

## Phase 5: Project plan

- **Align:** what gets built, in what order, with what tools.
- **Repo gains:**
  - `PLAN.md`: the build order below, with milestones. Since 2026-12-04 this is `plan/CURRENT-STATE.md` (what was built) and the specs in `plan/` (what is left); see ADR-0031.
  - `docs/specs/`: one spec per component, each with the tests that prove it works.
  - ADRs for tooling: language, backtesting framework, data vendors, cockpit stack.
  - The code skeleton and a test runner, with the risk governor's tests written from `config/limits.yaml` before the governor itself.

Build order, safety first and live trading last:

1. Append-only log of every decision, order and fill.
2. Risk governor in plain code, outside the AI, able to refuse any order.
3. Simulated broker with spread, slippage and tax.
4. Data layer with a clock gate, so a strategy at simulated 10:00 sees only data stamped before 10:00.
5. Two control strategies: buy and hold, and a simple trend rule.
6. The chosen strategy.
7. Cockpit: results against the index fund, limits, STOP.
8. Live adapter for the real-money broker, chosen by a later ADR (ADR-0004; charter section 2).

News archiving no longer applies: the news idea is dropped (ADR-0012, accepted).

## Phase 6: Simulator test plan

- **Align:** how the system earns the right to move from one stage to the next.
- **Repo gains:**
  - `TEST-PLAN.md`: the four stages and their gates, taken from the charter.
  - One experiment entry per run in `docs/experiments/`, with the result added after.
  - An ADR each time a gate is passed and the owner advances a stage.

Stages:

1. **Historical backtest, rules only.** No AI in the loop. Costs included. Compared with buy and hold. The most recent data is held back and used once. Every attempt is counted; the 50-per-check-in cap is lifted (ADR-0030, supersedes ADR-0024's cap). Newest 2 years held out in a sealed file (ADR-0025, ADR-0039). The gate adds CVaR95 at most 0.75x SPY's (ADR-0035).
2. **AI component, post-cutoff data only.** A model already knows what happened before its training cutoff, and date fences in the prompt do not reliably stop that. AI decisions are scored only on data after the cutoff and on live data.
3. **Paper trading.** The full system on live prices with simulated money for at least 1 month (ADR-0006). A plumbing and gross-failure check: at least 30 paper fills, drawdown at most 0.75x SPY, return shortfall inside the tracking-error CI (ADR-0037). The daily loop changes rules only past the ADR-0036 evidence bar.
4. **Live stake.** $2,000 a track, each track after its own gate (ADR-0064), unattended once the owner arms it (ADR-0013). The broker statement is reconciled with the log.

A failed gate sends the work back a stage or triggers the kill criteria. It is not tuned around.
