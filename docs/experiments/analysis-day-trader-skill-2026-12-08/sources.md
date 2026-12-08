## Summary
Items 1-3 verified against primary or near-primary sources. Item 4 is half verified: free-plan minute data is confirmed, but Alpaca's current docs do not say how paper accounts are treated now that PDT is gone. Item 5: no hands-on independent evaluation of the repo exists that I could find; the README makes no profit or return claim.

Research date 2026-12-08. I could not load SSRN (HTTP 403), Bloomberg (403), or the FGV repository (bot wall).

---

## 1. Chague, De-Losso, Giovannetti, "Day Trading for a Living?" (Brazil)

- Persistence threshold: at least 300 days of day trading. The abstract's wording is "more than 300 days"; Quantpedia's summary says "at least 300 days".
- Share who lost money: 97%. Quote (abstract, RePEc): "97% of them lost money".
- Share earning more than the minimum wage: 1.1%. Quote (paper body as reproduced by Quantpedia): "Only 17 individuals (1.1% of 1,551) earned more than the Brazilian minimum wage".
- Share earning more than a bank teller: 0.4% or 0.5%, depending on version.
  - 2019/2020-02 working-paper abstract: "only 0.4% earned more than a bank teller (US$54 per day)".
  - Paper body per Quantpedia: 0.5% (8 of 1,551).
  - A search snippet of the current SSRN abstract reads "Only 1.1% earned more than the Brazilian minimum wage and only 0.5% earned more than the initial salary of a bank teller — all with great risk". I could not open SSRN to confirm that wording.
- Sample: individuals who began day trading 2013-2015 in Brazilian equity index futures; 19,646 starters (from a search snippet), 1,551 persisted 300+ days.
- Version trap: the minimum-wage figure is not in the older RePEc abstracts, only in the paper body and the later SSRN abstract.
- I found only working-paper versions, no journal publication (not searched exhaustively).

Confidence: 97% figure 95; 1.1% figure 85 (secondary quote of the paper plus a search snippet, SSRN not opened); bank teller figure 80.

Sources:
- https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3423101 (canonical; 403 to me)
- https://ideas.repec.org/p/spa/wpaper/2019wpecon47.html (USP working paper abstract)
- https://econpapers.repec.org/RePEc:fgv:eesptd:525 (FGV working paper, 2020-02)
- https://quantpedia.com/retail-day-trading-is-an-uphill-battle/ (quotes the paper body)

## 2. Barber, Lee, Liu, Odean, "The Cross-Section of Speculator Skill: Evidence from Day Trading"

- Figure: less than 1%. Quote (published abstract): "Less than 1% of the day trader population is able to predictably and reliably earn positive abnormal returns net of fees."
- Citation: Journal of Financial Markets 18 (2014), pp. 1-24, DOI 10.1016/j.finmar.2013.05.006. Data: Taiwan, 1992-2006.
- Published abstract also says: "the 500 top-ranked day traders go on to earn daily before-fee (after-fee) returns of 61.3 (37.9) bps per day"; bottom-ranked earn "−11.5 (−28.9) bps per day".
- Version trap: the May 2011 working paper on Odean's Haas page has different numbers (49.5 / 28.1 bps top; -17.5 / -34.2 bps bottom) and its abstract has no "<1%" sentence. Cite the journal version.
- A search summary put the predictably profitable group at "roughly 4,000 traders"; I did not confirm that count in the paper text.

Confidence: 95 for the "<1%" quote and citation; 50 for the 4,000 count.

Sources:
- https://ideas.repec.org/a/eee/finmar/v18y2014icp1-24.html
- https://econpapers.repec.org/RePEc:eee:finmar:v:18:y:2014:i:c:p:1-24
- https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf (May 2011 working paper)

## 3. FINRA Rule 4210 pattern day trader rule: status December 2026

Status: replaced. The $25,000 PDT minimum equity requirement is no longer in Rule 4210.

- Filing: FINRA filed SR-FINRA-2025-017 on 2025-12-29; published for comment 2026-01-14.
- SEC approval: 2026-04-14, Release No. 34-105226, "Order Granting Accelerated Approval of a Proposed Rule Change, as Modified by Amendment No. 1, to Amend FINRA Rule 4210 (Margin Requirements) to Replace the Day Trading Margin Provisions with Intraday Margin Standards". Order text: "the proposed rule change (SR-FINRA-2025-017), as modified by Amendment No. 1, be, and hereby is, approved on an accelerated basis." Federal Register publication 2026-04-17, FR Doc. 2026-07485.
- What was eliminated (SEC order): "eliminate provisions relating to 'pattern day traders,' the computation and use of 'day-trading buying power,' and the minimum equity requirement of $25,000 for pattern day traders, and would implement instead new intraday margin standards."
- Effective date: 2026-06-04 (FINRA Regulatory Notice 26-10, published 2026-04-20, 45 days after publication).
- Phase-in: firms that need more time may phase in until 2027-10-20, so a given broker may still apply the old PDT rules. FINRA investor page: "Your firm might continue operating under the old day trading margin requirements during the transition".
- Now: FINRA investor page: "There's no $25,000 minimum equity requirement for day trading." Also: "Your firm has the authority to impose higher requirements if they choose."
- Replacement mechanics (from a search summary of the notice and Alpaca's docs, not read in the rule text): an intraday margin deficit must be met promptly; repeated failure brings a 90-day restriction; small deficits (lesser of 5% of equity or $1,000) are exempt.
- The general $2,000 margin minimum remaining is stated by Alpaca's docs, not confirmed on a FINRA page.
- Unresolved: a search snippet of FINRA's September 2026 Firm Element Focus PDF mentioned "effective August 1, 2026". I did not open it; it conflicts with the notice, so I treat June 4, 2026 as correct.

Confidence: 97 for replaced / SEC approval date / effective date / phase-in date; 75 for the replacement mechanics.

Sources:
- https://www.finra.org/rules-guidance/notices/26-10
- https://www.finra.org/sites/default/files/2026-04/Regulatory-Notice-26-10.pdf (not opened)
- https://public-inspection.federalregister.gov/2026-07485.pdf (SEC order; pages 1-4 and 28-33 read)
- https://www.federalregister.gov/d/2026-07485 (permalink printed on the order; not opened)
- https://www.finra.org/investors/insights/intraday-margin-requirements (dated 2026-04-20)

## 4. Alpaca paper accounts: PDT checks and free-plan minute data

PDT checks on paper accounts:
- Before June 2026: yes. Older doc versions still live say: "The same protection triggers in your paper trading account." Orders that would flag the account as PDT were rejected with a 403.
- Since 2026-06-04: Alpaca removed PDT. Blog (2026-04-27) lists as removed "The Pattern Day Trader designation and all PDT-based account restrictions", "The $25,000 minimum equity requirement for pattern day traders" and "Day trade counting and buying power logic". Current docs: clients "will no longer encounter trade rejections stemming from PDT protection and restrictions."
- Replacement: "Pre-Trade Checks will reject orders that would put your account into a margin deficit."
- API: `daytrade_count`, `daytrading_buying_power` and `dtbp_check` are deprecated, with removal set for 2026-07-06 (changelog). Alpaca staff on the forum said `pattern_day_trader` was deprecated on 2026-06-04.
- Could not verify: no current Alpaca page says whether the removal and the new intraday margin checks apply to paper accounts. The current User Protection page (updated 2026-11-24) no longer mentions PDT and says only that wash trade protection applies to paper. Likely paper mirrors live, but that is inference; test it on a paper account.
- Stale-doc traps: the versioned pages /us/v1.1/ and /us/v1.4.2/ still describe PDT protection, and one Alpaca doc still mentions a "12-month interim transition period" (FINRA's final is 18 months).

Intraday (minute) data on the free plan: yes.
- Basic plan: "Pricing | Free"; "Real-time market coverage | IEX"; "Websocket subscriptions | 30 symbols"; "Historical data timeframe | Since 2016"; "Historical data limitation | latest 15 minutes"; "Historical API calls | 200 / min".
- "The Basic plan serves as the default option for both Paper and Live trading accounts."
- Bars endpoint timeframe: "[1-59]Min or [1-59]T, e.g. 5Min or 5T creates 5-minute aggregations". Websocket: "Minute bars are emitted right after each minute mark."
- IEX: "This is the only feed that can be used without a subscription", about 2.5% of market volume.
- Paper-only restriction: "As an Alpaca Paper Only Account holder, you are only entitled to receive and make use of IEX market data."
- Tension to resolve: the Basic table implies SIP history older than 15 minutes is queryable, while the paper-only sentence limits entitlement to IEX. The bars endpoint defaults to `feed=sip`, so a paper-only setup should pass `feed=iex` explicitly.

Confidence: free minute data 90; historical PDT on paper 95; PDT removed at Alpaca 95; current paper-account behaviour 55 (could not verify).

Sources:
- https://docs.alpaca.markets/docs/paper-trading
- https://docs.alpaca.markets/docs/about-market-data-api
- https://docs.alpaca.markets/reference/stockbars
- https://docs.alpaca.markets/docs/real-time-stock-pricing-data
- https://docs.alpaca.markets/docs/historical-stock-data-1
- https://docs.alpaca.markets/docs/user-protection (current)
- https://docs.alpaca.markets/us/v1.4.2/docs/user-protection and https://docs.alpaca.markets/us/v1.1/docs/user-protection (stale)
- https://docs.alpaca.markets/us/docs/understanding-the-new-intraday-margin-rule
- https://docs.alpaca.markets/us/docs/the-intraday-margin-rule
- https://docs.alpaca.markets/us/changelog/2026-06-03-pdt-651df23
- https://alpaca.markets/blog/finra-retires-the-pdt-rule-introducing-alpacas-new-intraday-margin-framework/
- https://forum.alpaca.markets/t/pdt-change-approved-when-will-changes-take-effect/18701
- https://forum.alpaca.markets/t/paper-trading-pattern-day-trading-restriction/13795 (2024, pre-change)

## 5. GitHub: Jakeschincariol/day-trader-skill

Repo facts (github.com, read 2026-12-08):
- 11.4k stars, 2.8k forks, 164 watchers, MIT licence, 54 open issues, 31 open PRs.
- One commit: 3d0f4ef, 2026-10-20, "The Trader skill v2: 11 day-trading skills", authored by Jakeschincariol with claude as co-author.
- Most visible issue titles are one-word noise ("Hi", "trade", "Tred", "yes"). A few are real bug reports: #95 early-close alert fires 3 hours early; #104 nested zip rejected in Claude Desktop. No maintainer responses were visible on the list page.

README claims on performance:
- No profit, return or win-rate claim.
- The only numbers are one simulated TSLA example (2026-10-19): "target first 29.4 %, stop first 25.5 %, still open at the close 45.1 %"; the same rule historically "fired 33 times, 13 hit the target, 15 the stop, 5 neither"; "Its verdict: close to a coin flip."
- Disclaimers: "Not financial advice."; "Most people who day trade lose money. You can lose money."; "The Time Machine is a simulation, not a prediction."; "Treat its odds as a reality check, never as a promise."; "A stop is a plan, not a guarantee."
- "Paper trading is the default."
- Data is unofficial Yahoo Finance: "it can lag, change or rate-limit you."
- PDT note matches item 3: "FINRA removed the $25,000 pattern-day-trader minimum on June 4, 2026 (Regulatory Notice 26-10)".

Independent evaluation: none with hands-on testing. No Reddit or Hacker News discussion, no third-party backtest or paper-trading results, no code audit. What exists is desk reviews and aggregator listings that read the README and SKILL.md files:
- MoneyFlock (2026-10-31, updated 2026-11-29; affiliate-funded site, sells its own backtesting service): "I have not run the scripts myself." Verdict: "worth trying as a paper-trading checklist, and not worth trusting as a finished product." It flags the single commit, unaudited third-party code, altered forks and unofficial data.
- ReviewRamble (unsigned, updated 2026-11-14): 3.4/5, based on "public documentation, pricing pages and user reports, not hands-on lab testing." Key critique: "Two of the three order gates are model instructions, not enforced code". With live Alpaca keys, Claude can place real orders. Shipped defaults it reports: $5,000 budget, $4,000 per order, $50 loss per trade, $150 per day, 3 trades per day.
- HotRepo: passing the offline tests "prove[s] the code runs, not that the edge exists"; "no Hacker News discussion". Its own figures are internally inconsistent.
- AgentCraft (checked 2026-12-01): lists it as a paper-trading pick; "we did not run them."
- Agent Skills Hub and SkillsLLM: automated static scans graded it "SAFE" or passed. The Agent Skills Hub claim arrives as issue #103 (2026-12-04), which is templated backlink outreach with no method disclosed. Not a real audit.
- A security intake note at github.com/Anto-30/aurelia-trading/issues/314 appeared in search (reportedly "reference only", noting broker tools can take real Alpaca/IBKR actions). The page returned 404, so could not verify.

How it got its stars: no source investigates or establishes this.
- Third-party snapshots: 3.7k (2026-10-31), 7,747 (2026-11-14), 10.1k (2026-11-29), 10,436 (2026-12-01), 11.4k (2026-12-08).
- That is about 11k stars in 7 weeks on a one-commit repo with a low-quality issue stream. It is consistent with either a promotion push or inflation; nobody has shown which.
- Skill Leaderboard's "GitHub stars can be faked" line is site boilerplate, not a finding about this repo.
- I did not inspect stargazer accounts.

Confidence: repo facts and README content 90; "no hands-on independent evaluation exists" 75 (absence of evidence across four searches); star authenticity: could not verify either way.

Sources:
- https://github.com/Jakeschincariol/day-trader-skill
- https://raw.githubusercontent.com/Jakeschincariol/day-trader-skill/main/README.md
- https://github.com/Jakeschincariol/day-trader-skill/commits/main
- https://github.com/Jakeschincariol/day-trader-skill/issues
- https://github.com/Jakeschincariol/day-trader-skill/issues/103
- https://www.moneyflock.com/contents/articles/claude-day-trader-skill
- https://www.reviewramble.com/github-repos/day-trader-skill
- https://hotrepo.ai/Jakeschincariol/day-trader-skill
- https://agentcraft.dev/en/skills/trading/
- https://www.skillleaderboard.com/skill/Jakeschincariol-day-trader-skill
- https://trendar.org/repo/Jakeschincariol/day-trader-skill

## Open questions
- Item 1: exact wording of the current SSRN abstract (403). A human should open it to confirm 1.1% and 0.5% before citing them as abstract text.
- Item 3: the "August 1, 2026" snippet in https://www.finra.org/sites/default/files/2026-09/Q3-2026-FEF.pdf was not opened.
- Item 4: whether Alpaca paper accounts run the new intraday margin pre-trade checks is undocumented; needs an empirical test or a question to Alpaca support.
- Item 5: star authenticity is unassessed by anyone; checking it would need stargazer account sampling on GitHub.