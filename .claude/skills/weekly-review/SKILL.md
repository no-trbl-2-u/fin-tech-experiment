---
name: weekly-review
description: Run the weekly review for fin-tech-experiment (plan spec 38, ADR-0059) - add up the week's paper results of the four tracks (buy and hold, the stock day trader, the crypto trader, the options trader) and the costs, build the weekly page, write the retro and at most 5 suggestions, open one pull request. Use when a scheduled task or the owner asks for the weekly review.
---

# Weekly review (plan spec 38, ADR-0059)

One session a week. It reads records, adds them up, shows them and suggests. It changes nothing. The options trader's results are paper too, read only: this session never writes to that pot's ledger, branch or results. Read `CLAUDE.md` first.

## Hard limits (never change)

- Paper records only. This session sends no order, cancels none and moves no money.
- It changes no rule, limit, config, skill or scheduled task. A suggestion is text.
- It opens no plot and edits nothing under `plan/`. The owner turns a suggestion into work, or says no.
- It never reads or scores the sealed holdout, 2024-12-03 to 2026-12-02. The script refuses a week inside it: stop there.
- It writes only `results/weekly/YYYY-Www.json`, `docs/weekly/YYYY-Www.md` and the page. Never a ledger, never a record branch.
- It pushes only its own branch `weekly/YYYY-Www` and opens one pull request. Never `main`. It never merges.
- No keys or account numbers in a file, a log or the chat.
- A week of paper results is not evidence of an edge (ADR-0037). Never write that one is.

## Commands

These are the only commands the session runs, besides `git` on its own branch and `gh api` to open the pull request. `<tmp>` is a new, empty temp folder.

```
python3 scripts/weekly_review.py --week YYYY-Www --fetch --out-dir results/weekly
python3 scripts/build_weekly_dashboard.py --weekly results/weekly/YYYY-Www.json --retro <tmp>/retro.json --out-dir <tmp>/page
```

## Steps

1. **The week.** The week runs Saturday 00:00 UTC to the next Saturday 00:00 UTC and is named for the ISO week of its Monday. Run on a Saturday, the week is the one that just ended: `date -u -d 'last monday' +%G-W%V`. The owner may name another week.
2. **Start clean.** `git fetch origin main`, then `git checkout -B weekly/YYYY-Www origin/main`. If `docs/adr/0059-weekly-review.md` is not there, stop and report: the review is not authorised.
3. **Add up.** Run the first command. Exit 2 means the week is refused: stop and report the script's line. Read the file it wrote. The file holds four tracks: `buy_hold`, `stock_daytrader`, `crypto_trader` and `options_trader`. A track with `status: no_record` stays so: say its reason, never fill it in. The combined line counts the tracks that have a pot figure and names each one it left out (`combined.tracks_absent`): say which of the four are absent. A figure that is `null` has a `why`: quote the `why`, never guess the figure.
4. **Last week's suggestions.** Read last week's note in `docs/weekly/`, if there is one. For each suggestion find what became of it: a merged pull request, a plan chunk, an ADR, the owner's no, or nothing yet. Only what the repository shows; when it shows nothing, write "nothing yet".
5. **The retro.** Write `<tmp>/retro.json`: `week`, `went_well` (list of text), `did_not` (list of text), `suggestions`. Every number in the text must be a number the weekly file holds; the builder refuses any other. Few words.
6. **Suggestions: at most 5.** Each has `kind` (one of `profit`, `organisation`, `speed`, `cost`), `what` (what to do), `source` (the figure's path in the weekly file, or a file in the repository), `confidence` (0 to 100) and `needs` (an owner's decision, an ADR, or a `/plot`). Fewer is fine; none is fine. A suggestion about money, limits, scope or real money always `needs` an owner's decision.
7. **The page.** Run the second command. Exit 2 means the retro is refused: fix the retro's text, never the weekly file. Publish `<tmp>/page/weekly-YYYY-Www.html` as a Claude artifact titled `Weekly review YYYY-Www`. It starts private to the owner. If publishing fails, say so in the note and carry on.
8. **The note.** Write `docs/weekly/YYYY-Www.md`: the page's link; one line for each of the four tracks (its week, or `no_record` and why); the combined line with "a week of paper results is not evidence of an edge (ADR-0037)" under it; the costs; went well; did not; a table of the suggestions with the columns kind, what, source, confidence, needs; and a table of last week's suggestions with what became of each.
9. **Land it.** Commit `results/weekly/YYYY-Www.json` and `docs/weekly/YYYY-Www.md` on `weekly/YYYY-Www`, push that branch, open one pull request titled `weekly: YYYY-Www`. Do not merge it.
10. **Report.** Three lines to the owner: the combined start, end and difference; the page's link; the pull request's number.

## When something is missing

- A record branch cannot be fetched: the script writes the track as `no_record`. Carry on with the rest.
- The Actions answer fails: the costs say why. Carry on.
- The script itself fails (any exit but 0 or 2): stop, write nothing, report its last lines.
