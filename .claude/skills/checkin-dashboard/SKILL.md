---
name: checkin-dashboard
description: Build and publish the owner's check-in dashboard for the fin-tech-experiment project from registered grid results, always from the same template. Use after a check-in's grids have run and their results are recorded, or when the owner asks for the check-in dashboard.
---

# Check-in dashboard

The layout is fixed in `docs/checkins/template/dashboard.html`. Do not hand-edit a generated dashboard; change the template (and say so to the owner) or the data instead. The owner is a beginner and a visual learner: keep words out of the page.

## Steps

1. **Pick the runs.** These are the experiments in `docs/experiments/` that belong to this check-in, plus the baseline run that has SPY buy-and-hold and the monthly trend (e.g. 0006).
   - Every run needs a `results/grid-<EXP>.json` file and a filled-in Result section.
   - Leave out confounded runs that have a clean re-run, e.g. 0009 (re-run as 0010) and 0011 (re-run as 0013).
   - List what you left out, and why, in your message to the owner.
2. **Build.**
   ```bash
   python3 scripts/build_dashboard.py --checkin N --date YYYY-MM-DD EXP:docs/checkins/<spec>.yaml ...
   ```
   - It writes `docs/checkins/<date>-checkinN-dashboard.html` and `<date>-checkinN-curves.json`.
   - It re-runs every cost-1x combination to export weekly curves. This adds no attempts, because the settings are already registered. It stops with `REFUSED` if any re-run differs from the stored result. If that happens, do not publish: find out why (data or engine changed since the run).
   - The headline comes from fixed rules in `headline()`. Pass `--headline` only if the rules can't say it, and tell the owner you did.
3. **Check once.**
   - Serve the folder: `python3 -m http.server` from `docs/checkins`, in the background.
   - Open the page with Playwright at 1280 and 390 wide. Confirm there are no page or console errors and that `scrollWidth` equals the viewport width.
   - Look at one wide screenshot.
   - Stop the server.
4. **Publish.** Use the Artifact tool with:
   - `file_path`: the dashboard
   - `files`: `{"<date>-checkinN-curves.json": "docs/checkins/<date>-checkinN-curves.json"}`
   - `icon`: `chart` on the first publish
   - a one-sentence description

   Each check-in gets a new artifact. Republish the same path only to fix that check-in's page.
5. **Commit and push** the page, the curves file and anything changed. Then tell the owner:
   - the link
   - the headline
   - the runs included and left out
   - attempts used
   - knob flags
   - RAM

## Rules that apply

- Only shakedown or counts runs with results written before the run (CLAUDE.md). The footer shows each run's status as read from its experiment file.
- The page is reference for the owner, not a decision. A pass on the page is "tuning-window only, not a pass" (ADR-0019, ADR-0025).
- No credentials or account numbers on the page.
