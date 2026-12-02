# Lane 26 - Statistics of backtest overfitting (checked 2026-12-02)

## Findings
| claim | source URL | confidence |
|---|---|---|
| Trying N configurations of a skill-less strategy on T years of data yields an expected best in-sample annualised Sharpe of about z(N)/sqrt(T); z(10)=1.57 etc. Paper: N=10 trials gives IS Sharpe 1.57 "despite all strategies expected to be zero" (their Fig 1, unit-variance units). Upper bound 2 ln N | https://carmamaths.org/jon/backtest.pdf (Bailey, Borwein, Lopez de Prado, Zhu, Notices AMS 2014; opened, text read) | 90 |
| Minimum Backtest Length: MinBTL < 2 ln(N) / E[max]^2 years. "If only 5 years of data are available, no more than 45 independent configurations should be tried, or we are almost guaranteed to produce strategies with annualised IS Sharpe of 1 but expected OOS Sharpe of 0." 7 configs for 2 years. MinBTL is necessary, not sufficient | same URL | 92 |
| My calc from the paper's Eq 2.4 (E[max] = (1-g)Z^-1(1-1/N)+g Z^-1(1-1/(Ne)); noise Sharpe = that / sqrt(years)): N=5 ->1.19, 10 ->1.57, 20 ->1.90, 45 ->2.24, 100 ->2.53, 1000 ->3.26 (divide by sqrt(years)). 5y, 100 trials: ~1.13 Sharpe from pure noise; 5y, 1000 trials: ~1.46 | derived from above, computed locally | 85 |
| Probability of Backtest Overfitting (PBO) = chance the in-sample-best config ranks below the median out-of-sample; estimated model-free by CSCV (split into S even blocks, all C(S,S/2) train/test combos, logit of OOS rank). Customary rule: reject if PBO > 0.05 (Neyman-Pearson convention). Examples in paper: PBO 74% and 55% for overfit cases, 0.04% and 13% for real-effect cases | https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf (opened via saved PDF) | 88 |
| Deflated Sharpe Ratio (DSR) = probability the true SR > 0 after replacing the zero hurdle by the expected max SR over N independent trials, also correcting for sample length T, skewness and kurtosis. Inputs: SR_hat, T, skew, kurtosis, N, variance of trial SRs. Worked example: strategy passes 95% only if N <= ~46 trials with non-Normal returns (DSR 0.95), up to N=88 if returns were Normal | https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf (opened via saved PDF) | 88 |
| Correlated trials: count effective independent trials N (e.g. PCA / clustering) rather than raw M; using M overstates the hurdle | same DSR paper, Appendix 3 | 80 |
| Harvey, Liu, Zhu: after hundreds of tested factors a new factor should clear t-ratio > 3.0 (not 2.0); "most claimed research findings in financial economics are likely false"; published RFS 2016 | https://www.nber.org/papers/w20592 (opened) | 90 |
| Harvey & Liu "Backtesting" (JPM 2015): converts Sharpe to t-ratio, adjusts p-value for number of tests (Bonferroni, Holm, BHY), converts back = "haircut Sharpe". Haircut is nonlinear: marginal strategies heavily penalised, very high Sharpe only modestly; the common 50% rule of thumb is crude. Assumes >=316 factors tested | https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF (opened, partially read) | 85 |
| CPCV (purge training samples overlapping test labels, add embargo after test block, many train/test paths) is in Lopez de Prado, AFML ch.7. A 2024 study (Arian, Norouzi Mobarekeh, Seco, Knowledge-Based Systems) reports CPCV gives lower PBO and higher DSR stat than walk-forward in synthetic + S&P data | search snippets only, not opened: https://doi.org/10.1016/j.knosys.2024.112477 | 55 |

## Not found / uncertain
- Exact Harvey-Liu haircut table values (not extracted). Exact embargo size recommendation (AFML suggests ~1% of bars; from memory, unverified).
- Full text of Arian et al. 2024 not opened; Wikipedia "Purged cross-validation" URL returned 404.
- No source gave a hard universal DSR pass level beyond the 0.95 convention (PSR/DSR is a probability; 0.95 is analogous to 5% significance).

## Implications for this project
- Every prompt/setting tweak scored on the same history is a "trial". Log a trial counter from day one; the cockpit should show N next to every result.
- Only ~5-10 years of liquid data are practical: expect only a few dozen independent tweaks before a Sharpe near 1 is indistinguishable from luck. LLM-prompt tuning is cheap, so N climbs fast.
- LLM agents add a second leak: model memory of the past. Test periods should be after the model's training cutoff where possible, or with names/dates masked; otherwise the "exam" is contaminated regardless of statistics.
- News/event strategies have few independent events, so T (effective sample) is small; need event counts, not just years.
- Always report vs S&P 500 buy-and-hold net of costs; a Sharpe below benchmark after deflation means: do not deploy.

## Tooling verdicts
- Own Python implementation of DSR/MinBTL (paper gives code in DSR appendix): use, free.
- CSCV/PBO (Bailey's formulation; open-source ports exist, unverified): use, free.
- scikit-learn TimeSeriesSplit / custom walk-forward: use, free.
- Purged/CPCV libraries (e.g. fynance, skfolio, mlfinlab): maybe, check maintenance; mlfinlab is commercial (from memory, unverified).

## Plan pitch
Split data into three zones: tuning (oldest), validation (middle), and a sealed final exam (most recent 20-30%, opened once, ideally after the LLM's training cutoff). Run walk-forward with purge/embargo during tuning, increment a trial counter per change, and compute deflated Sharpe and PBO on the validation zone. Open the exam only once; if it fails, the idea is dead, not re-tuned.

Suggested beginner gates (thresholds: literature where cited, otherwise my judgement):
1. Trials N <= MinBTL bound for the data length (e.g. 5y -> <=45 independent). [literature]
2. DSR >= 0.95 using logged N. [convention from DSR paper]
3. PBO <= 0.05 strict (literature customary); treat >0.25 as clear fail, between as caution. [partly judgement]
4. If a single new signal is claimed: t-stat >= 3.0. [HLZ]
5. Net Sharpe after costs beats S&P 500 buy-and-hold on the sealed exam, with max drawdown no worse than ~1.5x benchmark. [judgement]
6. Result survives parameter nudges (+/-20%) with Sharpe within ~30%. [judgement]
7. Minimum ~100 independent trades/events. [judgement]
8. Then paper/live with tiny size for months before scaling.

## Claims that most need independent verification
1. That 0.05 PBO and 0.95 DSR are sensible gates for a small retail system (borrowed conventions, not calibrated for LLM-agent strategies).
2. The 2024 claim that CPCV beats walk-forward (abstract-level only).
3. Whether LLM memorisation leakage can be removed by masking; not covered by these papers.
