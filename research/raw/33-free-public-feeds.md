# Lane 33 - Free primary public feeds (checked 2026-12-02)

## Findings
| claim | source URL | confidence |
|---|---|---|
| EDGAR REST APIs on data.sec.gov (submissions, companyconcept, companyfacts, frames); no auth or API key; no CORS | https://www.sec.gov/search-filings/edgar-application-programming-interfaces | 95 |
| EDGAR latency: submissions typically <1 s after dissemination, XBRL <1 min (slower at peak) | same | 90 |
| Nightly bulk ZIPs (companyfacts.zip, submissions.zip) ~3:00 a.m. ET; XBRL data from 2009; submissions JSON holds >=1 year or 1,000 filings, older in extra files | same | 90 |
| Fair access: max 10 requests/sec (SEC may lower); must send a User-Agent with company name and contact email | https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data | 95 |
| Filings accepted business days 6:00-22:00 ET; filings after 17:30 ET (22:00 for Forms 3/4/5) are disseminated next business day | same | 90 |
| Daily index updated nightly from ~22:00 ET; quarterly/full indexes rebuilt weekly Saturday (post-acceptance corrections happen); indexes go back to 1994Q3; archival XBRL RSS monthly from April 2005 | same | 90 |
| EDGAR full-text search covers filings since 2001; web UI only, no API or latency stated on the FAQ | https://www.sec.gov/edgar/search/efts-faq.html | 85 |
| FRED/ALFRED real-time periods: each observation has a realtime_start/end; default is today; past periods return "what was known then"; allowed range 1776-07-04 to 9999-12-31 | https://fred.stlouisfed.org/docs/api/fred/realtime_period.html | 92 |
| series_observations supports vintage_dates and output_type 1-4 (4 = initial release only); limit up to 100000; vintage-date caps per query (e.g. 2000 for json on ordinary series) | https://fred.stlouisfed.org/docs/api/fred/series_observations.html | 92 |
| ALFRED advertises "economic data time travel since 2006"; earliest vintage per series not stated | https://alfred.stlouisfed.org/ | 60 |
| FRED API rate limit not stated on pages I opened; registered API key required (demo key only in examples) | realtime_period page above | 55 |
| GDELT 2.0: Events, Mentions, GKG refreshed every 15 minutes; BigQuery tables too; "last 15 minutes" file lists; translation from 65 languages; 2.0 begins 2015-02-19 (GDELT 1.0 for earlier, to 1979) | https://blog.gdeltproject.org/gdelt-2-0-our-global-world-in-realtime/ | 88 |
| GDELT DOC 2.0 API: rolling 3-month window by default and for start/end datetimes; ArtList 75 results default, max 250; JSON/CSV/RSS; rate limits and update frequency not stated | https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ | 80 |
| BLS release calendar is Eastern Time (8:30 or 10:00), ICS feed at bls.gov/schedule/news_release/bls.ics, months scheduled through Dec 2027; items added "typically at least a week before" | https://www.bls.gov/schedule/news_release/ | 92 |
| BEA schedule: releases 8:30 ET, ICS plus machine-readable JSON of release dates (apps.bea.gov/API/signup/release_dates.json) | https://www.bea.gov/news/schedule | 88 |
| FOMC 2026 meetings: Jan 27-28, Mar 17-18, Apr 28-29, Jun 16-17, Jul 28-29, Sep 15-16, Oct 27-28, Dec 8-9; 2027 listed; dates tentative until prior meeting; statement time not on page; historical calendars 2021-2025 | https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm | 90 |

## Not found / uncertain
- FRED API request rate limit (commonly cited as 120/min, from memory, unverified).
- GDELT per-item timestamp semantics (event date vs. date-added vs. article publish time) and whether historic GDELT is re-processed or revised after the fact; GDELT DOC API rate limits. Need to check codebook before trusting for leak-free replay.
- Earliest ALFRED vintage per series; coverage gaps before 2006.
- EDGAR acceptance-timestamp field definition (accepted datetime appears in submissions JSON and index files; not confirmed on pages opened).
- Official EDGAR RSS/Atom "latest filings" feed details and any extra limits.
- FOMC statement release time (conventionally 2:00 p.m. ET, from memory, unverified).

## Implications for this project
- All of these are free and need no broker, so they suit both the live agent and the simulator at zero data cost. Only constraints: 10 req/s SEC cap, and a polite User-Agent.
- Leak-free replay is strongest for SEC filings (accepted timestamp, per-filing) and FRED/ALFRED (vintage = exactly what was known on a date). Replay by feeding the agent only items with timestamp <= simulated clock; for macro use output_type 4/vintage_dates, never plain FRED values (they are revised).
- GDELT is the weak link for replay: DOC API only covers 3 months, so history must come from bulk files or BigQuery; it is a machine-coded firehose (noisy), and its history starts 2015 at 15-minute resolution. Treat as a feature source to test, not a proven edge.
- Release calendars (BLS ICS, BEA JSON, FOMC page) give scheduled-event timestamps so the agent can be told "event at 08:30 ET" and the simulator can freeze or flatten risk around them.
- After-hours SEC filings (disseminated next business day) and Form 4/8-K timing mean the simulator must use dissemination time, not period date, or it leaks.
- Latency is seconds-to-minutes at best for EDGAR and 15 minutes for GDELT, so these feed slow signals (filings, macro regime), not race-the-market trading.

## Tooling verdicts
- SEC EDGAR APIs and bulk files: use. Free, authoritative, sub-minute.
- FRED/ALFRED API: use. Free with key; the only clean point-in-time macro source here.
- GDELT (BigQuery/file lists): maybe. Free (BigQuery query costs apply beyond free tier, unverified); noisy, long-history replay is heavy.
- GDELT DOC API: maybe for live only; 3-month window.
- EDGAR full-text search: maybe. Web UI only, manual use.
- BLS/BEA/FOMC calendars: use. Free.

## Plan pitch
Build a "known-at" event store: every item (filing, GDELT record, macro release vintage, scheduled event) is saved with the earliest time it was publicly available, and the simulator's clock only reveals rows up to that time. Start with EDGAR + ALFRED + calendars (cleanest timestamps), add GDELT as an experimental feature that must beat a no-news baseline on held-out periods before it goes live.

## Claims that most need independent verification
1. GDELT timestamps and revisions: that dates in the Events/GKG tables reflect when data was first available (no backfilled reprocessing), which decides leak-freedom.
2. EDGAR acceptance/dissemination timestamps in the submissions API being reliable per-filing to the second.
3. FRED API rate limit and ALFRED vintage completeness for the specific series used (e.g. 2006 onward).
