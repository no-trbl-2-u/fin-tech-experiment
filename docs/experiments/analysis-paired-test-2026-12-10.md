# A paired test of challenger against incumbent, measured on data with no edge and with a known edge (2026-12-10)

Reference material, not a decision (ADR-0001). Plan 21, chunk 21.4 (with the corrections of plan 30, chunks 30.1 to 30.4). **ADR-0036 stands. Limb 4 is not replaced or loosened. Replacing it is the owner's call, by a new ADR, and this file does not recommend it.** `scripts/loop_decision.py` and `engine/overfit.py` are unchanged from `origin/main` (A5; checked by `git diff origin/main --stat` at the close, empty), and `tests/test_loop_decision.py` and `tests/test_overfit.py` were not edited.

Synthetic paths only, built from the tuning window's moments through `engine.data.load_tuning_bars` (2,243 returns, last bar 2024-12-02). No bar after 2024-12-02 was loaded; the holdout stays sealed. No rule was tried on real data, no grid was run, no registry line was written: **the attempt count did not move (171).** The only reading of real bars is the autocorrelation of SPY's and QQQ's daily returns (data, not a rule).

## What was run, and where it is smaller than the spec

Raw output: `results/paired-measure-2026-12-10/` (`grw.json`, `block_shuffle.json`, `grw_ar1.json`, with their logs; `make_tables.py` turns them into the tables below). It is one run of `scripts/paired_measure.py`, split by recipe into three processes (a path's seed depends on the recipe and the path alone, so the split changes no number):

```
python scripts/paired_measure.py --paths 100 --paths-noedge 600 --boot-paths 100 --recipes grw --ar-phi 0 --out grw.json
python scripts/paired_measure.py --paths 100 --paths-noedge 600 --boot-paths 100 --recipes block_shuffle --ar-phi 0 --size-walks 0 --out block_shuffle.json
python scripts/paired_measure.py --paths 100 --paths-noedge 600 --boot-paths 100 --recipes "" --size-walks 0 --out grw_ar1.json
```

**Reduced run, a deviation from the spec.** The spec asks for 4,000 no-edge paths and 1,000 edge/lead paths a cell and 200 bootstrap paths. Timed on this machine (4 cores shared with other work), a no-edge path with every bar costs about 6 s and a path with its 12 edge, lead, worse and clone variants about 25 s, so the full run is about 34 CPU hours (about 9 hours on 4 cores) and was not run. Per recipe the run used 600 no-edge paths (the AR cell: 600, no variants), 100 paths for each edge, lead, worse-rule and clone cell, and 100 bootstrap paths a cell (500 resamples a look). The size check of the boundary is at its full 200,000 Gaussian walks. This is D132's fallback in spirit: the absolute check is read on the point estimate at 600 paths, and a Wilson interval is beside every rate. **What that costs:** a rate of 0.06 in 600 paths has an interval of 0.044 to 0.082, so the check cannot show that a true rate is at most 0.075 at H = 504; it shows the point estimates are. The edge, lead and worse-rule cells (100 paths) have intervals of up to plus or minus 0.10; the worse-rule to clone ratio is read from 0 to 6 clone adoptions in 100 paths and is not informative. Re-running with the spec's sizes changes no code, only `--paths`, `--paths-noedge` and `--boot-paths`.

Seeds. Run seed 20261208 (the default). A path's returns: `random.Random(f"20261208/{recipe}/{p}")` for recipe grw, block_shuffle and grw_ar1, p = 0 to 599; its edge-challenger pick: the same string plus `/edge`. Boundary size check: `numpy.random.default_rng` seeded from sha256 of `"20261208/size/<H>"`, the integers are in the size table (H 60: 4837026079641430798; 126: 18431940496959822271; 252: 17382781497449456071; 504: 12810192501942273856). Bootstrap resamples: seeded from a hash of the run seed, the path and the pair (`BootBars`). Unit tests use 20261209. No other seed.

## Findings

All rates are the share of paths with any change by H, at the stated bar; today's bar is limb 4 alone (DSR 0.95 at N = 168), limbs 1 to 3 applied to every bar, limbs 5 and 6 not simulated, so every rate here is an upper bound on the full bar's. "corr" is the look boundary (spec 30, D129), K = 7. Full tables with Wilson intervals follow.

1. **Today's bar with no edge** (grw, then block_shuffle): 0.053 / 0.058 by 60 sessions, 0.145 / 0.153 by 126, 0.247 / 0.230 by 252 and 0.325 / 0.298 by 504, at about 1.0 to 1.15 changes a year past the first (the budget allows one in 20 sessions). It is rising with H, as the earlier bar simulations (analysis-bar-sim-2026-12-09) found with other generators.
2. **The paired test as first written has no defence against its looks.** Uncorrected at m = 1: 0.195 to 0.697 (grw) and 0.232 to 0.747 (block_shuffle) from H 60 to 504; at m = K: 0.042 to 0.260 and 0.045 to 0.273; at m = 168: at most 0.023 (grw) and 0.015 (block_shuffle). This is SIM2-A and SIM2-B seen on these paths.
3. **With the look boundary the paired test holds close to its level.** At m = K, d = 0 (Memmel): grw 0.042, 0.032, 0.038, 0.055 and block_shuffle 0.045, 0.035, 0.047, 0.060 at H 60, 126, 252, 504. At m = 1 the boundary gives 0.195 to 0.267 (grw) and 0.223 to 0.257 (block_shuffle), 4 to 5 times 0.05, as expected: m = 1 spends 0.05 on each of the 7 challengers and a path changes if any of them crosses (about 7 x 0.05, less their overlap). That is the reason the absolute check is read at m = K; the boundary's own size is checked next. At m = 168: at most 0.003 (grw) and 0.008 (block_shuffle).
4. **The boundary's size is right.** On 200,000 Gaussian walks each of the 16 (H, m) rows is within four binomial standard errors of 0.05/m (for example H 252: 0.05034, 0.00676, 0.00125, 0.00029 against 0.05, 0.00714, 0.00128, 0.00030; the table lists all).
5. **The absolute check (D132): Memmel passes on the point estimate; so does the scaled difference.** Memmel's corrected rates at m = K are at most 0.060 in all eight cells (limit 0.075), so by the order of D132 **Memmel's Sharpe difference is the default.** The scaled difference passes too (0.038 to 0.062) and is within 0.004 of Memmel in every cell. Caveats: at H = 504 the point estimates (0.055 and 0.060) are above 0.05 and the interval at 600 paths reaches 0.082, so the check at this size cannot tell 0.060 from 0.08; the autocorrelated cell (below) is outside it by design.
6. **The AR(1) cell (phi 0.1 on the asset returns) is looser.** Memmel corrected at m = K: 0.060, 0.070, 0.068, 0.083 (scaled difference 0.058 to 0.083). At H = 504 it is above 0.075. Per D137 the cell is a stress setting and is outside the check, so no verdict changes; it shows that a modest positive autocorrelation of the rule differences (median lag 1 of the rule differences in this cell: +0.098) costs about 0.03 at H = 504.
7. **The data's own autocorrelation is negative, and outside the band.** SPY lag 1 is -0.120 and QQQ -0.126 on the tuning window (band 0.041; SPY outside the band at 13 of 21 lags, QQQ at 9; the table lists them). The rule differences on block-shuffled paths have median lag 1 of -0.058 (band 0.087 on a path), and between -0.04 and +0.03 at the other lags. D137 says that a lag-1 outside the band for SPY or QQQ makes the AR cell take the measured phi and join the check. The measured phi is negative, the opposite sign of the 0.1 stress, and a negative lag 1 makes a Sharpe-difference test conservative rather than liberal; the cell was **not** changed (30.4's decision) and is left to the owner or a later chunk. The block-shuffled recipe, which carries the data's dependence inside 21-day blocks, is in the check and passes.
8. **Power: the paired test cannot see the edges spec 21 listed, and neither can today's bar.** The 2%, 5% and 10% a year edges are Sharpe leads of about 0.12, 0.29 and 0.59 (grw) and 0.13, 0.32 and 0.65 (block_shuffle) over the edge challenger's own volatility. In 100 of 100 (recipe, horizon, bar) readings of each edge, the lead is below the smallest lead with 80% power. Power of the corrected test at m = K for the 10% edge: 0.21, 0.23, 0.32, 0.48 (grw) and 0.16, 0.25, 0.28, 0.40 (block_shuffle) at H 60 to 504; for 2% and 5% it is 0.09 to 0.19, near the no-edge rate of the chosen challenger's adoption. Today's bar on the same edge: 0.02 to 0.32 (grw) and 0.03 to 0.40 (block_shuffle). The uncorrected test at m = 1 has the highest power (0.79 and 0.73 at 504 for 10%) at a false-pass rate of 0.70 to 0.75 by 504, so its power is not usable.
9. **Smallest yearly Sharpe lead with 80% power** (m = K, corrected, d = 0; the one-look floor of BD's "A's form" in brackets): none up to 3.0 at H 60 in both recipes (floor 2.91 / 3.31); 2.20 (1.99) and 2.64 (2.34) at 126; 1.47 (1.46) and 1.60 (1.76) at 252; 1.22 (1.04) and 1.29 (1.32) at 504. At m = 1: 0.88 (0.78) and 0.93 (1.00) at 504. At m = 168: 1.64 (1.35) and 1.73 (1.73) at 504. Today's bar: none up to 3.0 at every H and recipe (it has no floor). A lead floor of 0.2 (d = 0.2) adds about 0.1 to 0.3 to the smallest lead (1.42 and 1.43 at 504, m = K) and brings the no-edge rate to 0.007 to 0.015. The sweep and floors are read from 100 paths a lead and are coarse (steps of 0.01 in power), so differences below about 0.2 in the smallest lead are not distinguishable.
10. **Worse rule against a clone.** Today's bar adopts the 0.2-worse rule 0.54 and 0.64 times as often as a clone on grw at H 504 and 252 (7 against 11 to 13 paths of 100) and 0.0 to 0.23 on block_shuffle. The paired test, corrected, adopts the worse rule in 0 of 100 paths at every H and recipe, against 1 to 5 clone adoptions in 100, so its ratio is 0 but rests on at most 5 clone events. Under SIM2-F (0.87 for the pre-corrected test) this is in the direction wanted and is not precise.
11. **Bootstrap check of the default** (100 paths a cell, m = K, d = 0, looks every 20 sessions and at H; block length by Politis and White, median 2 to 3, minimum 1, maximum 19 to 159 over 1,216 to 32,875 looks pooled; the table gives each cell). Corrected rates: bootstrap 0.04 to 0.10 against Memmel on the same looks 0.03 to 0.10, with intervals of about 0.03 to 0.16. Uncorrected: bootstrap 0.06 to 0.29 against Memmel 0.03 to 0.27. In no cell is the bootstrap's corrected rate lower than Memmel's by more than the interval allows, so the check gives no sign that Memmel's standard error is too eager here. Within this sample the check cannot separate rates that differ by 0.05. The Politis and White constants were checked against the 2004 paper in 30.4; the 2009 correction (Patton, Politis and White) could not be fetched, so its pages are not checked (30.4's close names this).
12. **No-edge changes a year.** Corrected Memmel at m = K: 0.03 to 0.04 a year at H 504 (0.14 to 0.20 uncorrected at m = K). Today's bar: 0.96 to 1.15. The audit's 19 a year was for chasing the leader and is not the same rule.

## What this does and does not say

- With the look boundary, at m = K, the paired test's no-edge any-change rate on these two recipes is 0.03 to 0.06, against 0.05 to 0.33 for today's limb 4 over the same horizons and paths. That is the whole of the claim on false passes, at the sizes above (600 paths, an interval of up to +0.03).
- Its power on a real edge inside a year is small. At m = K the smallest lead with 80% power within 252 sessions is about 1.5 to 1.6 in yearly Sharpe, within 504 about 1.2 to 1.3. The best Sharpe measured in this repo is 1.09 (analysis-loop-tightening-2026-12-08). A challenger with the leads listed as spec 21's edges (0.12 to 0.65) is seen in at most 0.09 to 0.48 of paths within 504 sessions.
- Which `m`, which look design and whether a lead floor a real limb would use are the owner's, asked only if Q-bar (spec 25) is answered with option (d). This file reports them side by side and chooses none. Replacing limb 4 is the owner's call by a new ADR.

## Limits of this reading

Limbs 5 and 6 are not simulated; the rates are upper bounds on the full bar's. The look clock counts from the forward start and does not restart after a change; no rate is claimed for changes after the first (changes per year are reported only). The statistic uses forward sessions only (the backtest history is not used). The two no-edge recipes share the tuning window's moments; the AR cell is a stress setting. Sizes are below the spec's, as stated above.

## Tables

### False-pass rate on no-edge data (share of paths with any change by H)

**grw, no edge**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.053 (0.038-0.074) | 0.145 (0.119-0.175) | 0.247 (0.214-0.283) | 0.325 (0.289-0.363) |
| paired_m1 | 0.195 (0.165-0.229) | 0.438 (0.399-0.478) | 0.588 (0.549-0.627) | 0.697 (0.659-0.732) |
| paired_m1_d0.2 | 0.083 (0.064-0.108) | 0.253 (0.220-0.290) | 0.343 (0.306-0.382) | 0.405 (0.366-0.445) |
| paired_m1_corr | 0.195 (0.165-0.229) | 0.205 (0.175-0.239) | 0.212 (0.181-0.246) | 0.267 (0.233-0.303) |
| paired_m1_corr_d0.2 | 0.083 (0.064-0.108) | 0.090 (0.070-0.116) | 0.080 (0.061-0.104) | 0.085 (0.065-0.110) |
| scaled_m1 | 0.195 (0.165-0.229) | 0.440 (0.401-0.480) | 0.593 (0.554-0.632) | 0.703 (0.666-0.738) |
| scaled_m1_corr | 0.195 (0.165-0.229) | 0.205 (0.175-0.239) | 0.213 (0.182-0.248) | 0.270 (0.236-0.307) |
| paired_m7 | 0.042 (0.028-0.061) | 0.142 (0.116-0.172) | 0.202 (0.172-0.236) | 0.260 (0.227-0.297) |
| paired_m7_d0.2 | 0.015 (0.008-0.028) | 0.052 (0.037-0.072) | 0.070 (0.052-0.093) | 0.102 (0.080-0.128) |
| paired_m7_corr | 0.042 (0.028-0.061) | 0.032 (0.020-0.049) | 0.038 (0.026-0.057) | 0.055 (0.039-0.076) |
| paired_m7_corr_d0.2 | 0.015 (0.008-0.028) | 0.015 (0.008-0.028) | 0.007 (0.003-0.017) | 0.012 (0.006-0.024) |
| scaled_m7 | 0.038 (0.026-0.057) | 0.140 (0.115-0.170) | 0.203 (0.173-0.237) | 0.263 (0.230-0.300) |
| scaled_m7_corr | 0.038 (0.026-0.057) | 0.032 (0.020-0.049) | 0.038 (0.026-0.057) | 0.055 (0.039-0.076) |
| paired_m39 | 0.008 (0.004-0.019) | 0.030 (0.019-0.047) | 0.043 (0.030-0.063) | 0.073 (0.055-0.097) |
| paired_m39_d0.2 | 0.000 (0.000-0.006) | 0.017 (0.009-0.030) | 0.018 (0.010-0.033) | 0.022 (0.013-0.037) |
| paired_m39_corr | 0.008 (0.004-0.019) | 0.008 (0.004-0.019) | 0.007 (0.003-0.017) | 0.015 (0.008-0.028) |
| paired_m39_corr_d0.2 | 0.000 (0.000-0.006) | 0.002 (0.000-0.009) | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) |
| scaled_m39 | 0.007 (0.003-0.017) | 0.030 (0.019-0.047) | 0.045 (0.031-0.065) | 0.073 (0.055-0.097) |
| scaled_m39_corr | 0.007 (0.003-0.017) | 0.008 (0.004-0.019) | 0.007 (0.003-0.017) | 0.015 (0.008-0.028) |
| paired_m168 | 0.002 (0.000-0.009) | 0.010 (0.005-0.022) | 0.013 (0.007-0.026) | 0.023 (0.014-0.039) |
| paired_m168_d0.2 | 0.000 (0.000-0.006) | 0.003 (0.001-0.012) | 0.003 (0.001-0.012) | 0.003 (0.001-0.012) |
| paired_m168_corr | 0.002 (0.000-0.009) | 0.003 (0.001-0.012) | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) |
| paired_m168_corr_d0.2 | 0.000 (0.000-0.006) | 0.002 (0.000-0.009) | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) |
| scaled_m168 | 0.002 (0.000-0.009) | 0.010 (0.005-0.022) | 0.013 (0.007-0.026) | 0.025 (0.015-0.041) |
| scaled_m168_corr | 0.002 (0.000-0.009) | 0.002 (0.000-0.009) | 0.000 (0.000-0.006) | 0.002 (0.000-0.009) |

Paths a cell: 600.

**block_shuffle, no edge**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.058 (0.042-0.080) | 0.153 (0.127-0.184) | 0.230 (0.198-0.265) | 0.298 (0.263-0.336) |
| paired_m1 | 0.232 (0.200-0.267) | 0.497 (0.457-0.537) | 0.635 (0.596-0.673) | 0.747 (0.710-0.780) |
| paired_m1_d0.2 | 0.140 (0.115-0.170) | 0.332 (0.295-0.370) | 0.433 (0.394-0.473) | 0.502 (0.462-0.542) |
| paired_m1_corr | 0.232 (0.200-0.267) | 0.227 (0.195-0.262) | 0.223 (0.192-0.258) | 0.257 (0.223-0.293) |
| paired_m1_corr_d0.2 | 0.140 (0.115-0.170) | 0.112 (0.089-0.139) | 0.093 (0.073-0.119) | 0.103 (0.081-0.130) |
| scaled_m1 | 0.235 (0.203-0.271) | 0.500 (0.460-0.540) | 0.635 (0.596-0.673) | 0.747 (0.710-0.780) |
| scaled_m1_corr | 0.235 (0.203-0.271) | 0.230 (0.198-0.265) | 0.220 (0.189-0.255) | 0.260 (0.227-0.297) |
| paired_m7 | 0.045 (0.031-0.065) | 0.143 (0.118-0.174) | 0.207 (0.176-0.241) | 0.273 (0.239-0.310) |
| paired_m7_d0.2 | 0.013 (0.007-0.026) | 0.065 (0.048-0.088) | 0.105 (0.083-0.132) | 0.132 (0.107-0.161) |
| paired_m7_corr | 0.045 (0.031-0.065) | 0.035 (0.023-0.053) | 0.047 (0.032-0.067) | 0.060 (0.044-0.082) |
| paired_m7_corr_d0.2 | 0.013 (0.007-0.026) | 0.007 (0.003-0.017) | 0.010 (0.005-0.022) | 0.012 (0.006-0.024) |
| scaled_m7 | 0.045 (0.031-0.065) | 0.142 (0.116-0.172) | 0.210 (0.179-0.244) | 0.278 (0.244-0.316) |
| scaled_m7_corr | 0.045 (0.031-0.065) | 0.035 (0.023-0.053) | 0.047 (0.032-0.067) | 0.062 (0.045-0.084) |
| paired_m39 | 0.005 (0.002-0.015) | 0.023 (0.014-0.039) | 0.048 (0.034-0.069) | 0.075 (0.057-0.099) |
| paired_m39_d0.2 | 0.000 (0.000-0.006) | 0.008 (0.004-0.019) | 0.013 (0.007-0.026) | 0.020 (0.011-0.035) |
| paired_m39_corr | 0.005 (0.002-0.015) | 0.003 (0.001-0.012) | 0.007 (0.003-0.017) | 0.012 (0.006-0.024) |
| paired_m39_corr_d0.2 | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) | 0.003 (0.001-0.012) | 0.005 (0.002-0.015) |
| scaled_m39 | 0.003 (0.001-0.012) | 0.023 (0.014-0.039) | 0.050 (0.035-0.070) | 0.075 (0.057-0.099) |
| scaled_m39_corr | 0.003 (0.001-0.012) | 0.003 (0.001-0.012) | 0.007 (0.003-0.017) | 0.012 (0.006-0.024) |
| paired_m168 | 0.000 (0.000-0.006) | 0.005 (0.002-0.015) | 0.008 (0.004-0.019) | 0.015 (0.008-0.028) |
| paired_m168_d0.2 | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) | 0.002 (0.000-0.009) | 0.007 (0.003-0.017) |
| paired_m168_corr | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) | 0.003 (0.001-0.012) | 0.008 (0.004-0.019) |
| paired_m168_corr_d0.2 | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) | 0.002 (0.000-0.009) |
| scaled_m168 | 0.000 (0.000-0.006) | 0.005 (0.002-0.015) | 0.008 (0.004-0.019) | 0.015 (0.008-0.028) |
| scaled_m168_corr | 0.000 (0.000-0.006) | 0.000 (0.000-0.006) | 0.003 (0.001-0.012) | 0.008 (0.004-0.019) |

Paths a cell: 600.

**grw_ar1, no edge**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.052 (0.037-0.072) | 0.147 (0.121-0.177) | 0.215 (0.184-0.250) | 0.330 (0.294-0.369) |
| paired_m1 | 0.247 (0.214-0.283) | 0.512 (0.472-0.551) | 0.663 (0.625-0.700) | 0.760 (0.724-0.792) |
| paired_m1_d0.2 | 0.127 (0.102-0.156) | 0.308 (0.273-0.346) | 0.415 (0.376-0.455) | 0.488 (0.449-0.528) |
| paired_m1_corr | 0.247 (0.214-0.283) | 0.257 (0.223-0.293) | 0.300 (0.265-0.338) | 0.318 (0.282-0.357) |
| paired_m1_corr_d0.2 | 0.127 (0.102-0.156) | 0.137 (0.111-0.166) | 0.125 (0.101-0.154) | 0.117 (0.093-0.145) |
| scaled_m1 | 0.248 (0.215-0.284) | 0.512 (0.472-0.551) | 0.663 (0.625-0.700) | 0.760 (0.724-0.792) |
| scaled_m1_corr | 0.248 (0.215-0.284) | 0.258 (0.225-0.295) | 0.302 (0.266-0.340) | 0.318 (0.282-0.357) |
| paired_m7 | 0.060 (0.044-0.082) | 0.168 (0.141-0.200) | 0.248 (0.215-0.284) | 0.343 (0.306-0.382) |
| paired_m7_d0.2 | 0.027 (0.016-0.043) | 0.097 (0.076-0.123) | 0.120 (0.096-0.148) | 0.175 (0.147-0.207) |
| paired_m7_corr | 0.060 (0.044-0.082) | 0.070 (0.052-0.093) | 0.068 (0.051-0.091) | 0.083 (0.064-0.108) |
| paired_m7_corr_d0.2 | 0.027 (0.016-0.043) | 0.023 (0.014-0.039) | 0.022 (0.013-0.037) | 0.025 (0.015-0.041) |
| scaled_m7 | 0.058 (0.042-0.080) | 0.173 (0.145-0.206) | 0.255 (0.222-0.291) | 0.352 (0.315-0.391) |
| scaled_m7_corr | 0.058 (0.042-0.080) | 0.072 (0.054-0.095) | 0.070 (0.052-0.093) | 0.083 (0.064-0.108) |
| paired_m39 | 0.010 (0.005-0.022) | 0.058 (0.042-0.080) | 0.083 (0.064-0.108) | 0.135 (0.110-0.165) |
| paired_m39_d0.2 | 0.003 (0.001-0.012) | 0.028 (0.018-0.045) | 0.040 (0.027-0.059) | 0.053 (0.038-0.074) |
| paired_m39_corr | 0.010 (0.005-0.022) | 0.022 (0.013-0.037) | 0.018 (0.010-0.033) | 0.032 (0.020-0.049) |
| paired_m39_corr_d0.2 | 0.003 (0.001-0.012) | 0.005 (0.002-0.015) | 0.003 (0.001-0.012) | 0.005 (0.002-0.015) |
| scaled_m39 | 0.012 (0.006-0.024) | 0.060 (0.044-0.082) | 0.085 (0.065-0.110) | 0.138 (0.113-0.168) |
| scaled_m39_corr | 0.012 (0.006-0.024) | 0.022 (0.013-0.037) | 0.018 (0.010-0.033) | 0.033 (0.022-0.051) |
| paired_m168 | 0.002 (0.000-0.009) | 0.023 (0.014-0.039) | 0.040 (0.027-0.059) | 0.060 (0.044-0.082) |
| paired_m168_d0.2 | 0.000 (0.000-0.006) | 0.007 (0.003-0.017) | 0.012 (0.006-0.024) | 0.015 (0.008-0.028) |
| paired_m168_corr | 0.002 (0.000-0.009) | 0.007 (0.003-0.017) | 0.003 (0.001-0.012) | 0.005 (0.002-0.015) |
| paired_m168_corr_d0.2 | 0.000 (0.000-0.006) | 0.003 (0.001-0.012) | 0.003 (0.001-0.012) | 0.005 (0.002-0.015) |
| scaled_m168 | 0.002 (0.000-0.009) | 0.025 (0.015-0.041) | 0.040 (0.027-0.059) | 0.060 (0.044-0.082) |
| scaled_m168_corr | 0.002 (0.000-0.009) | 0.007 (0.003-0.017) | 0.003 (0.001-0.012) | 0.005 (0.002-0.015) |

Paths a cell: 600.

### Power on known-edge data (share of paths on which the edge challenger is adopted at some change by H)

**grw, edge 2% a year**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.020 (0.006-0.070) | 0.080 (0.041-0.150) | 0.170 (0.109-0.255) | 0.210 (0.142-0.300) |
| paired_m1 | 0.200 (0.133-0.289) | 0.240 (0.167-0.332) | 0.260 (0.184-0.354) | 0.330 (0.246-0.427) |
| paired_m1_d0.2 | 0.020 (0.006-0.070) | 0.080 (0.041-0.150) | 0.100 (0.055-0.174) | 0.170 (0.109-0.255) |
| paired_m1_corr | 0.200 (0.133-0.289) | 0.170 (0.109-0.255) | 0.160 (0.101-0.244) | 0.180 (0.117-0.267) |
| paired_m1_corr_d0.2 | 0.020 (0.006-0.070) | 0.020 (0.006-0.070) | 0.030 (0.010-0.085) | 0.040 (0.016-0.098) |
| scaled_m1 | 0.110 (0.063-0.186) | 0.190 (0.125-0.278) | 0.220 (0.150-0.311) | 0.300 (0.219-0.396) |
| scaled_m1_corr | 0.110 (0.063-0.186) | 0.140 (0.085-0.221) | 0.100 (0.055-0.174) | 0.130 (0.078-0.210) |
| paired_m7 | 0.150 (0.093-0.233) | 0.190 (0.125-0.278) | 0.200 (0.133-0.289) | 0.230 (0.158-0.322) |
| paired_m7_d0.2 | 0.000 (0.000-0.037) | 0.020 (0.006-0.070) | 0.020 (0.006-0.070) | 0.040 (0.016-0.098) |
| paired_m7_corr | 0.150 (0.093-0.233) | 0.120 (0.070-0.198) | 0.120 (0.070-0.198) | 0.120 (0.070-0.198) |
| paired_m7_corr_d0.2 | 0.000 (0.000-0.037) | 0.010 (0.002-0.054) | 0.000 (0.000-0.037) | 0.010 (0.002-0.054) |
| scaled_m7 | 0.050 (0.022-0.112) | 0.150 (0.093-0.233) | 0.160 (0.101-0.244) | 0.200 (0.133-0.289) |
| scaled_m7_corr | 0.050 (0.022-0.112) | 0.060 (0.028-0.125) | 0.060 (0.028-0.125) | 0.040 (0.016-0.098) |
| paired_m39 | 0.120 (0.070-0.198) | 0.150 (0.093-0.233) | 0.150 (0.093-0.233) | 0.170 (0.109-0.255) |
| paired_m39_d0.2 | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.010 (0.002-0.054) |
| paired_m39_corr | 0.120 (0.070-0.198) | 0.120 (0.070-0.198) | 0.110 (0.063-0.186) | 0.110 (0.063-0.186) |
| paired_m39_corr_d0.2 | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) |
| scaled_m39 | 0.020 (0.006-0.070) | 0.080 (0.041-0.150) | 0.080 (0.041-0.150) | 0.110 (0.063-0.186) |
| scaled_m39_corr | 0.020 (0.006-0.070) | 0.060 (0.028-0.125) | 0.040 (0.016-0.098) | 0.030 (0.010-0.085) |
| paired_m168 | 0.120 (0.070-0.198) | 0.130 (0.078-0.210) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) |
| paired_m168_d0.2 | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) |
| paired_m168_corr | 0.120 (0.070-0.198) | 0.100 (0.055-0.174) | 0.100 (0.055-0.174) | 0.110 (0.063-0.186) |
| paired_m168_corr_d0.2 | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) | 0.000 (0.000-0.037) |
| scaled_m168 | 0.020 (0.006-0.070) | 0.070 (0.034-0.137) | 0.070 (0.034-0.137) | 0.090 (0.048-0.162) |
| scaled_m168_corr | 0.020 (0.006-0.070) | 0.040 (0.016-0.098) | 0.010 (0.002-0.054) | 0.030 (0.010-0.085) |

Paths a cell: 100.

**grw, edge 5% a year**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.020 (0.006-0.070) | 0.120 (0.070-0.198) | 0.200 (0.133-0.289) | 0.260 (0.184-0.354) |
| paired_m1 | 0.220 (0.150-0.311) | 0.280 (0.201-0.375) | 0.360 (0.273-0.458) | 0.530 (0.433-0.625) |
| paired_m1_d0.2 | 0.180 (0.117-0.267) | 0.250 (0.175-0.343) | 0.280 (0.201-0.375) | 0.400 (0.309-0.498) |
| paired_m1_corr | 0.220 (0.150-0.311) | 0.240 (0.167-0.332) | 0.310 (0.228-0.406) | 0.390 (0.300-0.488) |
| paired_m1_corr_d0.2 | 0.180 (0.117-0.267) | 0.150 (0.093-0.233) | 0.170 (0.109-0.255) | 0.190 (0.125-0.278) |
| scaled_m1 | 0.120 (0.070-0.198) | 0.260 (0.184-0.354) | 0.340 (0.255-0.437) | 0.530 (0.433-0.625) |
| scaled_m1_corr | 0.120 (0.070-0.198) | 0.200 (0.133-0.289) | 0.280 (0.201-0.375) | 0.370 (0.282-0.468) |
| paired_m7 | 0.170 (0.109-0.255) | 0.210 (0.142-0.300) | 0.240 (0.167-0.332) | 0.360 (0.273-0.458) |
| paired_m7_d0.2 | 0.100 (0.055-0.174) | 0.130 (0.078-0.210) | 0.150 (0.093-0.233) | 0.190 (0.125-0.278) |
| paired_m7_corr | 0.170 (0.109-0.255) | 0.170 (0.109-0.255) | 0.190 (0.125-0.278) | 0.190 (0.125-0.278) |
| paired_m7_corr_d0.2 | 0.100 (0.055-0.174) | 0.120 (0.070-0.198) | 0.110 (0.063-0.186) | 0.070 (0.034-0.137) |
| scaled_m7 | 0.070 (0.034-0.137) | 0.180 (0.117-0.267) | 0.220 (0.150-0.311) | 0.340 (0.255-0.437) |
| scaled_m7_corr | 0.070 (0.034-0.137) | 0.130 (0.078-0.210) | 0.160 (0.101-0.244) | 0.150 (0.093-0.233) |
| paired_m39 | 0.140 (0.085-0.221) | 0.180 (0.117-0.267) | 0.200 (0.133-0.289) | 0.240 (0.167-0.332) |
| paired_m39_d0.2 | 0.100 (0.055-0.174) | 0.120 (0.070-0.198) | 0.120 (0.070-0.198) | 0.140 (0.085-0.221) |
| paired_m39_corr | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) | 0.140 (0.085-0.221) | 0.130 (0.078-0.210) |
| paired_m39_corr_d0.2 | 0.100 (0.055-0.174) | 0.110 (0.063-0.186) | 0.090 (0.048-0.162) | 0.040 (0.016-0.098) |
| scaled_m39 | 0.050 (0.022-0.112) | 0.150 (0.093-0.233) | 0.180 (0.117-0.267) | 0.230 (0.158-0.322) |
| scaled_m39_corr | 0.050 (0.022-0.112) | 0.110 (0.063-0.186) | 0.090 (0.048-0.162) | 0.080 (0.041-0.150) |
| paired_m168 | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) | 0.170 (0.109-0.255) | 0.190 (0.125-0.278) |
| paired_m168_d0.2 | 0.100 (0.055-0.174) | 0.100 (0.055-0.174) | 0.100 (0.055-0.174) | 0.110 (0.063-0.186) |
| paired_m168_corr | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) | 0.120 (0.070-0.198) | 0.120 (0.070-0.198) |
| paired_m168_corr_d0.2 | 0.100 (0.055-0.174) | 0.100 (0.055-0.174) | 0.060 (0.028-0.125) | 0.020 (0.006-0.070) |
| scaled_m168 | 0.040 (0.016-0.098) | 0.110 (0.063-0.186) | 0.140 (0.085-0.221) | 0.170 (0.109-0.255) |
| scaled_m168_corr | 0.040 (0.016-0.098) | 0.110 (0.063-0.186) | 0.070 (0.034-0.137) | 0.060 (0.028-0.125) |

Paths a cell: 100.

**grw, edge 10% a year**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.020 (0.006-0.070) | 0.190 (0.125-0.278) | 0.270 (0.193-0.364) | 0.320 (0.237-0.417) |
| paired_m1 | 0.250 (0.175-0.343) | 0.470 (0.375-0.567) | 0.690 (0.594-0.772) | 0.790 (0.700-0.858) |
| paired_m1_d0.2 | 0.240 (0.167-0.332) | 0.350 (0.264-0.447) | 0.500 (0.404-0.596) | 0.650 (0.553-0.736) |
| paired_m1_corr | 0.250 (0.175-0.343) | 0.350 (0.264-0.447) | 0.530 (0.433-0.625) | 0.700 (0.604-0.781) |
| paired_m1_corr_d0.2 | 0.240 (0.167-0.332) | 0.270 (0.193-0.364) | 0.390 (0.300-0.488) | 0.500 (0.404-0.596) |
| scaled_m1 | 0.150 (0.093-0.233) | 0.440 (0.347-0.538) | 0.680 (0.583-0.763) | 0.790 (0.700-0.858) |
| scaled_m1_corr | 0.150 (0.093-0.233) | 0.320 (0.237-0.417) | 0.530 (0.433-0.625) | 0.680 (0.583-0.763) |
| paired_m7 | 0.210 (0.142-0.300) | 0.280 (0.201-0.375) | 0.420 (0.328-0.518) | 0.620 (0.522-0.709) |
| paired_m7_d0.2 | 0.170 (0.109-0.255) | 0.210 (0.142-0.300) | 0.300 (0.219-0.396) | 0.460 (0.366-0.557) |
| paired_m7_corr | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.320 (0.237-0.417) | 0.480 (0.385-0.577) |
| paired_m7_corr_d0.2 | 0.170 (0.109-0.255) | 0.170 (0.109-0.255) | 0.220 (0.150-0.311) | 0.240 (0.167-0.332) |
| scaled_m7 | 0.110 (0.063-0.186) | 0.250 (0.175-0.343) | 0.410 (0.319-0.508) | 0.610 (0.512-0.700) |
| scaled_m7_corr | 0.110 (0.063-0.186) | 0.210 (0.142-0.300) | 0.290 (0.210-0.385) | 0.470 (0.375-0.567) |
| paired_m39 | 0.180 (0.117-0.267) | 0.220 (0.150-0.311) | 0.300 (0.219-0.396) | 0.500 (0.404-0.596) |
| paired_m39_d0.2 | 0.140 (0.085-0.221) | 0.190 (0.125-0.278) | 0.220 (0.150-0.311) | 0.280 (0.201-0.375) |
| paired_m39_corr | 0.180 (0.117-0.267) | 0.190 (0.125-0.278) | 0.260 (0.184-0.354) | 0.330 (0.246-0.427) |
| paired_m39_corr_d0.2 | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) | 0.150 (0.093-0.233) | 0.150 (0.093-0.233) |
| scaled_m39 | 0.080 (0.041-0.150) | 0.210 (0.142-0.300) | 0.290 (0.210-0.385) | 0.500 (0.404-0.596) |
| scaled_m39_corr | 0.080 (0.041-0.150) | 0.150 (0.093-0.233) | 0.230 (0.158-0.322) | 0.310 (0.228-0.406) |
| paired_m168 | 0.150 (0.093-0.233) | 0.220 (0.150-0.311) | 0.250 (0.175-0.343) | 0.350 (0.264-0.447) |
| paired_m168_d0.2 | 0.140 (0.085-0.221) | 0.170 (0.109-0.255) | 0.200 (0.133-0.289) | 0.250 (0.175-0.343) |
| paired_m168_corr | 0.150 (0.093-0.233) | 0.180 (0.117-0.267) | 0.200 (0.133-0.289) | 0.180 (0.117-0.267) |
| paired_m168_corr_d0.2 | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) | 0.120 (0.070-0.198) | 0.110 (0.063-0.186) |
| scaled_m168 | 0.050 (0.022-0.112) | 0.180 (0.117-0.267) | 0.220 (0.150-0.311) | 0.330 (0.246-0.427) |
| scaled_m168_corr | 0.050 (0.022-0.112) | 0.140 (0.085-0.221) | 0.170 (0.109-0.255) | 0.150 (0.093-0.233) |

Paths a cell: 100.

**block_shuffle, edge 2% a year**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.030 (0.010-0.085) | 0.170 (0.109-0.255) | 0.210 (0.142-0.300) | 0.270 (0.193-0.364) |
| paired_m1 | 0.140 (0.085-0.221) | 0.230 (0.158-0.322) | 0.250 (0.175-0.343) | 0.310 (0.228-0.406) |
| paired_m1_d0.2 | 0.070 (0.034-0.137) | 0.110 (0.063-0.186) | 0.120 (0.070-0.198) | 0.170 (0.109-0.255) |
| paired_m1_corr | 0.140 (0.085-0.221) | 0.180 (0.117-0.267) | 0.170 (0.109-0.255) | 0.170 (0.109-0.255) |
| paired_m1_corr_d0.2 | 0.070 (0.034-0.137) | 0.080 (0.041-0.150) | 0.080 (0.041-0.150) | 0.060 (0.028-0.125) |
| scaled_m1 | 0.090 (0.048-0.162) | 0.170 (0.109-0.255) | 0.210 (0.142-0.300) | 0.280 (0.201-0.375) |
| scaled_m1_corr | 0.090 (0.048-0.162) | 0.130 (0.078-0.210) | 0.150 (0.093-0.233) | 0.140 (0.085-0.221) |
| paired_m7 | 0.100 (0.055-0.174) | 0.150 (0.093-0.233) | 0.170 (0.109-0.255) | 0.180 (0.117-0.267) |
| paired_m7_d0.2 | 0.020 (0.006-0.070) | 0.060 (0.028-0.125) | 0.070 (0.034-0.137) | 0.070 (0.034-0.137) |
| paired_m7_corr | 0.100 (0.055-0.174) | 0.130 (0.078-0.210) | 0.120 (0.070-0.198) | 0.090 (0.048-0.162) |
| paired_m7_corr_d0.2 | 0.020 (0.006-0.070) | 0.030 (0.010-0.085) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) |
| scaled_m7 | 0.040 (0.016-0.098) | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.160 (0.101-0.244) |
| scaled_m7_corr | 0.040 (0.016-0.098) | 0.070 (0.034-0.137) | 0.080 (0.041-0.150) | 0.060 (0.028-0.125) |
| paired_m39 | 0.090 (0.048-0.162) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) |
| paired_m39_d0.2 | 0.000 (0.000-0.037) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) |
| paired_m39_corr | 0.090 (0.048-0.162) | 0.090 (0.048-0.162) | 0.070 (0.034-0.137) | 0.070 (0.034-0.137) |
| paired_m39_corr_d0.2 | 0.000 (0.000-0.037) | 0.020 (0.006-0.070) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) |
| scaled_m39 | 0.030 (0.010-0.085) | 0.080 (0.041-0.150) | 0.100 (0.055-0.174) | 0.110 (0.063-0.186) |
| scaled_m39_corr | 0.030 (0.010-0.085) | 0.040 (0.016-0.098) | 0.030 (0.010-0.085) | 0.030 (0.010-0.085) |
| paired_m168 | 0.080 (0.041-0.150) | 0.090 (0.048-0.162) | 0.090 (0.048-0.162) | 0.090 (0.048-0.162) |
| paired_m168_d0.2 | 0.000 (0.000-0.037) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) |
| paired_m168_corr | 0.080 (0.041-0.150) | 0.080 (0.041-0.150) | 0.070 (0.034-0.137) | 0.070 (0.034-0.137) |
| paired_m168_corr_d0.2 | 0.000 (0.000-0.037) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) | 0.010 (0.002-0.054) |
| scaled_m168 | 0.020 (0.006-0.070) | 0.040 (0.016-0.098) | 0.050 (0.022-0.112) | 0.050 (0.022-0.112) |
| scaled_m168_corr | 0.020 (0.006-0.070) | 0.030 (0.010-0.085) | 0.030 (0.010-0.085) | 0.030 (0.010-0.085) |

Paths a cell: 100.

**block_shuffle, edge 5% a year**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.050 (0.022-0.112) | 0.170 (0.109-0.255) | 0.260 (0.184-0.354) | 0.340 (0.255-0.437) |
| paired_m1 | 0.170 (0.109-0.255) | 0.310 (0.228-0.406) | 0.390 (0.300-0.488) | 0.540 (0.443-0.634) |
| paired_m1_d0.2 | 0.150 (0.093-0.233) | 0.280 (0.201-0.375) | 0.320 (0.237-0.417) | 0.380 (0.291-0.478) |
| paired_m1_corr | 0.170 (0.109-0.255) | 0.250 (0.175-0.343) | 0.220 (0.150-0.311) | 0.320 (0.237-0.417) |
| paired_m1_corr_d0.2 | 0.150 (0.093-0.233) | 0.200 (0.133-0.289) | 0.180 (0.117-0.267) | 0.210 (0.142-0.300) |
| scaled_m1 | 0.120 (0.070-0.198) | 0.270 (0.193-0.364) | 0.360 (0.273-0.458) | 0.520 (0.423-0.615) |
| scaled_m1_corr | 0.120 (0.070-0.198) | 0.200 (0.133-0.289) | 0.210 (0.142-0.300) | 0.330 (0.246-0.427) |
| paired_m7 | 0.120 (0.070-0.198) | 0.200 (0.133-0.289) | 0.240 (0.167-0.332) | 0.310 (0.228-0.406) |
| paired_m7_d0.2 | 0.090 (0.048-0.162) | 0.150 (0.093-0.233) | 0.190 (0.125-0.278) | 0.210 (0.142-0.300) |
| paired_m7_corr | 0.120 (0.070-0.198) | 0.150 (0.093-0.233) | 0.160 (0.101-0.244) | 0.160 (0.101-0.244) |
| paired_m7_corr_d0.2 | 0.090 (0.048-0.162) | 0.120 (0.070-0.198) | 0.110 (0.063-0.186) | 0.080 (0.041-0.150) |
| scaled_m7 | 0.060 (0.028-0.125) | 0.150 (0.093-0.233) | 0.220 (0.150-0.311) | 0.300 (0.219-0.396) |
| scaled_m7_corr | 0.060 (0.028-0.125) | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.140 (0.085-0.221) |
| paired_m39 | 0.090 (0.048-0.162) | 0.150 (0.093-0.233) | 0.190 (0.125-0.278) | 0.210 (0.142-0.300) |
| paired_m39_d0.2 | 0.080 (0.041-0.150) | 0.120 (0.070-0.198) | 0.150 (0.093-0.233) | 0.160 (0.101-0.244) |
| paired_m39_corr | 0.090 (0.048-0.162) | 0.120 (0.070-0.198) | 0.140 (0.085-0.221) | 0.090 (0.048-0.162) |
| paired_m39_corr_d0.2 | 0.080 (0.041-0.150) | 0.090 (0.048-0.162) | 0.080 (0.041-0.150) | 0.050 (0.022-0.112) |
| scaled_m39 | 0.030 (0.010-0.085) | 0.100 (0.055-0.174) | 0.160 (0.101-0.244) | 0.190 (0.125-0.278) |
| scaled_m39_corr | 0.030 (0.010-0.085) | 0.060 (0.028-0.125) | 0.110 (0.063-0.186) | 0.060 (0.028-0.125) |
| paired_m168 | 0.090 (0.048-0.162) | 0.130 (0.078-0.210) | 0.160 (0.101-0.244) | 0.160 (0.101-0.244) |
| paired_m168_d0.2 | 0.070 (0.034-0.137) | 0.090 (0.048-0.162) | 0.100 (0.055-0.174) | 0.100 (0.055-0.174) |
| paired_m168_corr | 0.090 (0.048-0.162) | 0.110 (0.063-0.186) | 0.080 (0.041-0.150) | 0.090 (0.048-0.162) |
| paired_m168_corr_d0.2 | 0.070 (0.034-0.137) | 0.080 (0.041-0.150) | 0.070 (0.034-0.137) | 0.050 (0.022-0.112) |
| scaled_m168 | 0.030 (0.010-0.085) | 0.080 (0.041-0.150) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) |
| scaled_m168_corr | 0.030 (0.010-0.085) | 0.060 (0.028-0.125) | 0.050 (0.022-0.112) | 0.060 (0.028-0.125) |

Paths a cell: 100.

**block_shuffle, edge 10% a year**

| bar | H=60 | H=126 | H=252 | H=504 |
|---|---|---|---|---|
| today | 0.070 (0.034-0.137) | 0.200 (0.133-0.289) | 0.320 (0.237-0.417) | 0.400 (0.309-0.498) |
| paired_m1 | 0.260 (0.184-0.354) | 0.470 (0.375-0.567) | 0.640 (0.542-0.727) | 0.730 (0.636-0.807) |
| paired_m1_d0.2 | 0.210 (0.142-0.300) | 0.350 (0.264-0.447) | 0.520 (0.423-0.615) | 0.660 (0.563-0.745) |
| paired_m1_corr | 0.260 (0.184-0.354) | 0.350 (0.264-0.447) | 0.510 (0.413-0.606) | 0.600 (0.502-0.691) |
| paired_m1_corr_d0.2 | 0.210 (0.142-0.300) | 0.290 (0.210-0.385) | 0.340 (0.255-0.437) | 0.480 (0.385-0.577) |
| scaled_m1 | 0.200 (0.133-0.289) | 0.420 (0.328-0.518) | 0.620 (0.522-0.709) | 0.730 (0.636-0.807) |
| scaled_m1_corr | 0.200 (0.133-0.289) | 0.310 (0.228-0.406) | 0.500 (0.404-0.596) | 0.600 (0.502-0.691) |
| paired_m7 | 0.160 (0.101-0.244) | 0.290 (0.210-0.385) | 0.400 (0.309-0.498) | 0.610 (0.512-0.700) |
| paired_m7_d0.2 | 0.150 (0.093-0.233) | 0.230 (0.158-0.322) | 0.300 (0.219-0.396) | 0.400 (0.309-0.498) |
| paired_m7_corr | 0.160 (0.101-0.244) | 0.250 (0.175-0.343) | 0.280 (0.201-0.375) | 0.400 (0.309-0.498) |
| paired_m7_corr_d0.2 | 0.150 (0.093-0.233) | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.260 (0.184-0.354) |
| scaled_m7 | 0.100 (0.055-0.174) | 0.260 (0.184-0.354) | 0.390 (0.300-0.488) | 0.600 (0.502-0.691) |
| scaled_m7_corr | 0.100 (0.055-0.174) | 0.210 (0.142-0.300) | 0.280 (0.201-0.375) | 0.400 (0.309-0.498) |
| paired_m39 | 0.140 (0.085-0.221) | 0.220 (0.150-0.311) | 0.310 (0.228-0.406) | 0.420 (0.328-0.518) |
| paired_m39_d0.2 | 0.090 (0.048-0.162) | 0.190 (0.125-0.278) | 0.260 (0.184-0.354) | 0.300 (0.219-0.396) |
| paired_m39_corr | 0.140 (0.085-0.221) | 0.180 (0.117-0.267) | 0.190 (0.125-0.278) | 0.260 (0.184-0.354) |
| paired_m39_corr_d0.2 | 0.090 (0.048-0.162) | 0.150 (0.093-0.233) | 0.160 (0.101-0.244) | 0.140 (0.085-0.221) |
| scaled_m39 | 0.080 (0.041-0.150) | 0.180 (0.117-0.267) | 0.300 (0.219-0.396) | 0.430 (0.337-0.528) |
| scaled_m39_corr | 0.080 (0.041-0.150) | 0.150 (0.093-0.233) | 0.190 (0.125-0.278) | 0.250 (0.175-0.343) |
| paired_m168 | 0.100 (0.055-0.174) | 0.180 (0.117-0.267) | 0.250 (0.175-0.343) | 0.330 (0.246-0.427) |
| paired_m168_d0.2 | 0.090 (0.048-0.162) | 0.160 (0.101-0.244) | 0.210 (0.142-0.300) | 0.240 (0.167-0.332) |
| paired_m168_corr | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.160 (0.101-0.244) | 0.180 (0.117-0.267) |
| paired_m168_corr_d0.2 | 0.090 (0.048-0.162) | 0.120 (0.070-0.198) | 0.140 (0.085-0.221) | 0.100 (0.055-0.174) |
| scaled_m168 | 0.040 (0.016-0.098) | 0.140 (0.085-0.221) | 0.240 (0.167-0.332) | 0.330 (0.246-0.427) |
| scaled_m168_corr | 0.040 (0.016-0.098) | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.170 (0.109-0.255) |

Paths a cell: 100.

### Lead sweep: power by yearly Sharpe lead

**grw, H=60**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.020 (0.006-0.070) | 0.020 (0.006-0.070) | 0.020 (0.006-0.070) | 0.020 (0.006-0.070) | 0.040 (0.016-0.098) | 0.060 (0.028-0.125) | 0.060 (0.028-0.125) |
| paired_m1 | 0.230 (0.158-0.322) | 0.270 (0.193-0.364) | 0.320 (0.237-0.417) | 0.480 (0.385-0.577) | 0.540 (0.443-0.634) | 0.710 (0.615-0.790) | 0.820 (0.733-0.883) |
| paired_m1_d0.2 | 0.080 (0.041-0.150) | 0.240 (0.167-0.332) | 0.280 (0.201-0.375) | 0.350 (0.264-0.447) | 0.510 (0.413-0.606) | 0.640 (0.542-0.727) | 0.840 (0.756-0.899) |
| paired_m1_corr | 0.230 (0.158-0.322) | 0.270 (0.193-0.364) | 0.320 (0.237-0.417) | 0.480 (0.385-0.577) | 0.540 (0.443-0.634) | 0.710 (0.615-0.790) | 0.820 (0.733-0.883) |
| paired_m1_corr_d0.2 | 0.080 (0.041-0.150) | 0.240 (0.167-0.332) | 0.280 (0.201-0.375) | 0.350 (0.264-0.447) | 0.510 (0.413-0.606) | 0.640 (0.542-0.727) | 0.840 (0.756-0.899) |
| scaled_m1 | 0.130 (0.078-0.210) | 0.170 (0.109-0.255) | 0.220 (0.150-0.311) | 0.380 (0.291-0.478) | 0.440 (0.347-0.538) | 0.610 (0.512-0.700) | 0.720 (0.625-0.799) |
| scaled_m1_corr | 0.130 (0.078-0.210) | 0.170 (0.109-0.255) | 0.220 (0.150-0.311) | 0.380 (0.291-0.478) | 0.440 (0.347-0.538) | 0.610 (0.512-0.700) | 0.720 (0.625-0.799) |
| paired_m7 | 0.170 (0.109-0.255) | 0.230 (0.158-0.322) | 0.230 (0.158-0.322) | 0.300 (0.219-0.396) | 0.430 (0.337-0.528) | 0.500 (0.404-0.596) | 0.720 (0.625-0.799) |
| paired_m7_d0.2 | 0.010 (0.002-0.054) | 0.180 (0.117-0.267) | 0.230 (0.158-0.322) | 0.250 (0.175-0.343) | 0.370 (0.282-0.468) | 0.480 (0.385-0.577) | 0.680 (0.583-0.763) |
| paired_m7_corr | 0.170 (0.109-0.255) | 0.230 (0.158-0.322) | 0.230 (0.158-0.322) | 0.300 (0.219-0.396) | 0.430 (0.337-0.528) | 0.500 (0.404-0.596) | 0.720 (0.625-0.799) |
| paired_m7_corr_d0.2 | 0.010 (0.002-0.054) | 0.180 (0.117-0.267) | 0.230 (0.158-0.322) | 0.250 (0.175-0.343) | 0.370 (0.282-0.468) | 0.480 (0.385-0.577) | 0.680 (0.583-0.763) |
| scaled_m7 | 0.080 (0.041-0.150) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) | 0.200 (0.133-0.289) | 0.330 (0.246-0.427) | 0.400 (0.309-0.498) | 0.630 (0.532-0.718) |
| scaled_m7_corr | 0.080 (0.041-0.150) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) | 0.200 (0.133-0.289) | 0.330 (0.246-0.427) | 0.400 (0.309-0.498) | 0.630 (0.532-0.718) |
| paired_m39 | 0.140 (0.085-0.221) | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.240 (0.167-0.332) | 0.350 (0.264-0.447) | 0.430 (0.337-0.528) | 0.610 (0.512-0.700) |
| paired_m39_d0.2 | 0.000 (0.000-0.037) | 0.140 (0.085-0.221) | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.290 (0.210-0.385) | 0.390 (0.300-0.488) | 0.570 (0.472-0.663) |
| paired_m39_corr | 0.140 (0.085-0.221) | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.240 (0.167-0.332) | 0.350 (0.264-0.447) | 0.430 (0.337-0.528) | 0.610 (0.512-0.700) |
| paired_m39_corr_d0.2 | 0.000 (0.000-0.037) | 0.140 (0.085-0.221) | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.290 (0.210-0.385) | 0.390 (0.300-0.488) | 0.570 (0.472-0.663) |
| scaled_m39 | 0.040 (0.016-0.098) | 0.110 (0.063-0.186) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) | 0.260 (0.184-0.354) | 0.330 (0.246-0.427) | 0.520 (0.423-0.615) |
| scaled_m39_corr | 0.040 (0.016-0.098) | 0.110 (0.063-0.186) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) | 0.260 (0.184-0.354) | 0.330 (0.246-0.427) | 0.520 (0.423-0.615) |
| paired_m168 | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.290 (0.210-0.385) | 0.390 (0.300-0.488) | 0.510 (0.413-0.606) |
| paired_m168_d0.2 | 0.000 (0.000-0.037) | 0.130 (0.078-0.210) | 0.150 (0.093-0.233) | 0.210 (0.142-0.300) | 0.250 (0.175-0.343) | 0.360 (0.273-0.458) | 0.480 (0.385-0.577) |
| paired_m168_corr | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) | 0.210 (0.142-0.300) | 0.230 (0.158-0.322) | 0.290 (0.210-0.385) | 0.390 (0.300-0.488) | 0.510 (0.413-0.606) |
| paired_m168_corr_d0.2 | 0.000 (0.000-0.037) | 0.130 (0.078-0.210) | 0.150 (0.093-0.233) | 0.210 (0.142-0.300) | 0.250 (0.175-0.343) | 0.360 (0.273-0.458) | 0.480 (0.385-0.577) |
| scaled_m168 | 0.040 (0.016-0.098) | 0.050 (0.022-0.112) | 0.110 (0.063-0.186) | 0.130 (0.078-0.210) | 0.190 (0.125-0.278) | 0.290 (0.210-0.385) | 0.400 (0.309-0.498) |
| scaled_m168_corr | 0.040 (0.016-0.098) | 0.050 (0.022-0.112) | 0.110 (0.063-0.186) | 0.130 (0.078-0.210) | 0.190 (0.125-0.278) | 0.290 (0.210-0.385) | 0.400 (0.309-0.498) |

Paths a cell: 100.

**grw, H=126**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.100 (0.055-0.174) | 0.160 (0.101-0.244) | 0.190 (0.125-0.278) | 0.190 (0.125-0.278) | 0.230 (0.158-0.322) | 0.240 (0.167-0.332) | 0.280 (0.201-0.375) |
| paired_m1 | 0.270 (0.193-0.364) | 0.430 (0.337-0.528) | 0.540 (0.443-0.634) | 0.700 (0.604-0.781) | 0.810 (0.722-0.875) | 0.880 (0.802-0.930) | 0.940 (0.875-0.972) |
| paired_m1_d0.2 | 0.130 (0.078-0.210) | 0.320 (0.237-0.417) | 0.460 (0.366-0.557) | 0.580 (0.482-0.672) | 0.780 (0.689-0.850) | 0.860 (0.779-0.915) | 0.950 (0.888-0.978) |
| paired_m1_corr | 0.210 (0.142-0.300) | 0.340 (0.255-0.437) | 0.460 (0.366-0.557) | 0.550 (0.452-0.644) | 0.770 (0.678-0.842) | 0.850 (0.767-0.907) | 0.940 (0.875-0.972) |
| paired_m1_corr_d0.2 | 0.050 (0.022-0.112) | 0.230 (0.158-0.322) | 0.390 (0.300-0.488) | 0.480 (0.385-0.577) | 0.730 (0.636-0.807) | 0.830 (0.745-0.891) | 0.930 (0.863-0.966) |
| scaled_m1 | 0.240 (0.167-0.332) | 0.400 (0.309-0.498) | 0.520 (0.423-0.615) | 0.670 (0.573-0.754) | 0.790 (0.700-0.858) | 0.860 (0.779-0.915) | 0.930 (0.863-0.966) |
| scaled_m1_corr | 0.170 (0.109-0.255) | 0.310 (0.228-0.406) | 0.430 (0.337-0.528) | 0.520 (0.423-0.615) | 0.750 (0.657-0.825) | 0.830 (0.745-0.891) | 0.920 (0.850-0.959) |
| paired_m7 | 0.200 (0.133-0.289) | 0.260 (0.184-0.354) | 0.390 (0.300-0.488) | 0.480 (0.385-0.577) | 0.680 (0.583-0.763) | 0.810 (0.722-0.875) | 0.910 (0.838-0.952) |
| paired_m7_d0.2 | 0.040 (0.016-0.098) | 0.210 (0.142-0.300) | 0.290 (0.210-0.385) | 0.430 (0.337-0.528) | 0.560 (0.462-0.653) | 0.780 (0.689-0.850) | 0.900 (0.826-0.945) |
| paired_m7_corr | 0.160 (0.101-0.244) | 0.210 (0.142-0.300) | 0.340 (0.255-0.437) | 0.440 (0.347-0.538) | 0.550 (0.452-0.644) | 0.780 (0.689-0.850) | 0.880 (0.802-0.930) |
| paired_m7_corr_d0.2 | 0.020 (0.006-0.070) | 0.140 (0.085-0.221) | 0.240 (0.167-0.332) | 0.360 (0.273-0.458) | 0.520 (0.423-0.615) | 0.750 (0.657-0.825) | 0.870 (0.790-0.922) |
| scaled_m7 | 0.170 (0.109-0.255) | 0.220 (0.150-0.311) | 0.360 (0.273-0.458) | 0.450 (0.356-0.548) | 0.660 (0.563-0.745) | 0.780 (0.689-0.850) | 0.880 (0.802-0.930) |
| scaled_m7_corr | 0.110 (0.063-0.186) | 0.180 (0.117-0.267) | 0.310 (0.228-0.406) | 0.410 (0.319-0.508) | 0.540 (0.443-0.634) | 0.760 (0.668-0.833) | 0.860 (0.779-0.915) |
| paired_m39 | 0.170 (0.109-0.255) | 0.240 (0.167-0.332) | 0.290 (0.210-0.385) | 0.390 (0.300-0.488) | 0.540 (0.443-0.634) | 0.750 (0.657-0.825) | 0.880 (0.802-0.930) |
| paired_m39_d0.2 | 0.010 (0.002-0.054) | 0.170 (0.109-0.255) | 0.260 (0.184-0.354) | 0.300 (0.219-0.396) | 0.480 (0.385-0.577) | 0.610 (0.512-0.700) | 0.870 (0.790-0.922) |
| paired_m39_corr | 0.150 (0.093-0.233) | 0.170 (0.109-0.255) | 0.240 (0.167-0.332) | 0.350 (0.264-0.447) | 0.500 (0.404-0.596) | 0.660 (0.563-0.745) | 0.850 (0.767-0.907) |
| paired_m39_corr_d0.2 | 0.010 (0.002-0.054) | 0.140 (0.085-0.221) | 0.190 (0.125-0.278) | 0.260 (0.184-0.354) | 0.440 (0.347-0.538) | 0.550 (0.452-0.644) | 0.810 (0.722-0.875) |
| scaled_m39 | 0.120 (0.070-0.198) | 0.200 (0.133-0.289) | 0.250 (0.175-0.343) | 0.370 (0.282-0.468) | 0.520 (0.423-0.615) | 0.730 (0.636-0.807) | 0.860 (0.779-0.915) |
| scaled_m39_corr | 0.100 (0.055-0.174) | 0.130 (0.078-0.210) | 0.200 (0.133-0.289) | 0.310 (0.228-0.406) | 0.480 (0.385-0.577) | 0.650 (0.553-0.736) | 0.830 (0.745-0.891) |
| paired_m168 | 0.150 (0.093-0.233) | 0.200 (0.133-0.289) | 0.270 (0.193-0.364) | 0.340 (0.255-0.437) | 0.470 (0.375-0.567) | 0.570 (0.472-0.663) | 0.830 (0.745-0.891) |
| paired_m168_d0.2 | 0.000 (0.000-0.037) | 0.140 (0.085-0.221) | 0.210 (0.142-0.300) | 0.300 (0.219-0.396) | 0.400 (0.309-0.498) | 0.530 (0.433-0.625) | 0.800 (0.711-0.867) |
| paired_m168_corr | 0.140 (0.085-0.221) | 0.160 (0.101-0.244) | 0.190 (0.125-0.278) | 0.300 (0.219-0.396) | 0.410 (0.319-0.508) | 0.540 (0.443-0.634) | 0.810 (0.722-0.875) |
| paired_m168_corr_d0.2 | 0.000 (0.000-0.037) | 0.130 (0.078-0.210) | 0.170 (0.109-0.255) | 0.230 (0.158-0.322) | 0.370 (0.282-0.468) | 0.510 (0.413-0.606) | 0.790 (0.700-0.858) |
| scaled_m168 | 0.100 (0.055-0.174) | 0.160 (0.101-0.244) | 0.230 (0.158-0.322) | 0.300 (0.219-0.396) | 0.450 (0.356-0.548) | 0.570 (0.472-0.663) | 0.810 (0.722-0.875) |
| scaled_m168_corr | 0.080 (0.041-0.150) | 0.120 (0.070-0.198) | 0.150 (0.093-0.233) | 0.260 (0.184-0.354) | 0.410 (0.319-0.508) | 0.520 (0.423-0.615) | 0.790 (0.700-0.858) |

Paths a cell: 100.

**grw, H=252**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.190 (0.125-0.278) | 0.240 (0.167-0.332) | 0.280 (0.201-0.375) | 0.280 (0.201-0.375) | 0.320 (0.237-0.417) | 0.330 (0.246-0.427) | 0.360 (0.273-0.458) |
| paired_m1 | 0.340 (0.255-0.437) | 0.600 (0.502-0.691) | 0.750 (0.657-0.825) | 0.850 (0.767-0.907) | 0.900 (0.826-0.945) | 0.940 (0.875-0.972) | 1.000 (0.963-1.000) |
| paired_m1_d0.2 | 0.160 (0.101-0.244) | 0.440 (0.347-0.538) | 0.660 (0.563-0.745) | 0.810 (0.722-0.875) | 0.880 (0.802-0.930) | 0.920 (0.850-0.959) | 1.000 (0.963-1.000) |
| paired_m1_corr | 0.280 (0.201-0.375) | 0.460 (0.366-0.557) | 0.700 (0.604-0.781) | 0.780 (0.689-0.850) | 0.850 (0.767-0.907) | 0.900 (0.826-0.945) | 1.000 (0.963-1.000) |
| paired_m1_corr_d0.2 | 0.070 (0.034-0.137) | 0.280 (0.201-0.375) | 0.550 (0.452-0.644) | 0.700 (0.604-0.781) | 0.840 (0.756-0.899) | 0.880 (0.802-0.930) | 1.000 (0.963-1.000) |
| scaled_m1 | 0.330 (0.246-0.427) | 0.580 (0.482-0.672) | 0.760 (0.668-0.833) | 0.840 (0.756-0.899) | 0.900 (0.826-0.945) | 0.940 (0.875-0.972) | 1.000 (0.963-1.000) |
| scaled_m1_corr | 0.240 (0.167-0.332) | 0.430 (0.337-0.528) | 0.670 (0.573-0.754) | 0.750 (0.657-0.825) | 0.840 (0.756-0.899) | 0.890 (0.814-0.937) | 0.990 (0.946-0.998) |
| paired_m7 | 0.230 (0.158-0.322) | 0.350 (0.264-0.447) | 0.570 (0.472-0.663) | 0.740 (0.646-0.816) | 0.830 (0.745-0.891) | 0.880 (0.802-0.930) | 0.980 (0.930-0.994) |
| paired_m7_d0.2 | 0.060 (0.028-0.125) | 0.250 (0.175-0.343) | 0.460 (0.366-0.557) | 0.600 (0.502-0.691) | 0.800 (0.711-0.867) | 0.880 (0.802-0.930) | 0.980 (0.930-0.994) |
| paired_m7_corr | 0.190 (0.125-0.278) | 0.280 (0.201-0.375) | 0.450 (0.356-0.548) | 0.630 (0.532-0.718) | 0.810 (0.722-0.875) | 0.840 (0.756-0.899) | 0.950 (0.888-0.978) |
| paired_m7_corr_d0.2 | 0.020 (0.006-0.070) | 0.200 (0.133-0.289) | 0.310 (0.228-0.406) | 0.480 (0.385-0.577) | 0.770 (0.678-0.842) | 0.820 (0.733-0.883) | 0.920 (0.850-0.959) |
| scaled_m7 | 0.210 (0.142-0.300) | 0.330 (0.246-0.427) | 0.550 (0.452-0.644) | 0.720 (0.625-0.799) | 0.810 (0.722-0.875) | 0.870 (0.790-0.922) | 0.970 (0.915-0.990) |
| scaled_m7_corr | 0.140 (0.085-0.221) | 0.250 (0.175-0.343) | 0.430 (0.337-0.528) | 0.610 (0.512-0.700) | 0.790 (0.700-0.858) | 0.830 (0.745-0.891) | 0.950 (0.888-0.978) |
| paired_m39 | 0.200 (0.133-0.289) | 0.290 (0.210-0.385) | 0.440 (0.347-0.538) | 0.580 (0.482-0.672) | 0.790 (0.700-0.858) | 0.850 (0.767-0.907) | 0.950 (0.888-0.978) |
| paired_m39_d0.2 | 0.020 (0.006-0.070) | 0.210 (0.142-0.300) | 0.300 (0.219-0.396) | 0.480 (0.385-0.577) | 0.720 (0.625-0.799) | 0.820 (0.733-0.883) | 0.930 (0.863-0.966) |
| paired_m39_corr | 0.140 (0.085-0.221) | 0.240 (0.167-0.332) | 0.330 (0.246-0.427) | 0.470 (0.375-0.567) | 0.740 (0.646-0.816) | 0.820 (0.733-0.883) | 0.890 (0.814-0.937) |
| paired_m39_corr_d0.2 | 0.010 (0.002-0.054) | 0.120 (0.070-0.198) | 0.240 (0.167-0.332) | 0.360 (0.273-0.458) | 0.660 (0.563-0.745) | 0.800 (0.711-0.867) | 0.890 (0.814-0.937) |
| scaled_m39 | 0.160 (0.101-0.244) | 0.260 (0.184-0.354) | 0.410 (0.319-0.508) | 0.570 (0.472-0.663) | 0.790 (0.700-0.858) | 0.840 (0.756-0.899) | 0.940 (0.875-0.972) |
| scaled_m39_corr | 0.070 (0.034-0.137) | 0.200 (0.133-0.289) | 0.300 (0.219-0.396) | 0.460 (0.366-0.557) | 0.710 (0.615-0.790) | 0.800 (0.711-0.867) | 0.880 (0.802-0.930) |
| paired_m168 | 0.170 (0.109-0.255) | 0.250 (0.175-0.343) | 0.330 (0.246-0.427) | 0.490 (0.394-0.587) | 0.720 (0.625-0.799) | 0.820 (0.733-0.883) | 0.920 (0.850-0.959) |
| paired_m168_d0.2 | 0.020 (0.006-0.070) | 0.170 (0.109-0.255) | 0.270 (0.193-0.364) | 0.400 (0.309-0.498) | 0.640 (0.542-0.727) | 0.800 (0.711-0.867) | 0.890 (0.814-0.937) |
| paired_m168_corr | 0.110 (0.063-0.186) | 0.190 (0.125-0.278) | 0.260 (0.184-0.354) | 0.400 (0.309-0.498) | 0.670 (0.573-0.754) | 0.790 (0.700-0.858) | 0.870 (0.790-0.922) |
| paired_m168_corr_d0.2 | 0.010 (0.002-0.054) | 0.070 (0.034-0.137) | 0.180 (0.117-0.267) | 0.250 (0.175-0.343) | 0.510 (0.413-0.606) | 0.770 (0.678-0.842) | 0.850 (0.767-0.907) |
| scaled_m168 | 0.120 (0.070-0.198) | 0.220 (0.150-0.311) | 0.300 (0.219-0.396) | 0.460 (0.366-0.557) | 0.720 (0.625-0.799) | 0.810 (0.722-0.875) | 0.910 (0.838-0.952) |
| scaled_m168_corr | 0.040 (0.016-0.098) | 0.140 (0.085-0.221) | 0.230 (0.158-0.322) | 0.370 (0.282-0.468) | 0.640 (0.542-0.727) | 0.770 (0.678-0.842) | 0.860 (0.779-0.915) |

Paths a cell: 100.

**grw, H=504**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.240 (0.167-0.332) | 0.310 (0.228-0.406) | 0.360 (0.273-0.458) | 0.350 (0.264-0.447) | 0.380 (0.291-0.478) | 0.380 (0.291-0.478) | 0.410 (0.319-0.508) |
| paired_m1 | 0.480 (0.385-0.577) | 0.750 (0.657-0.825) | 0.880 (0.802-0.930) | 0.890 (0.814-0.937) | 0.960 (0.902-0.984) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| paired_m1_d0.2 | 0.280 (0.201-0.375) | 0.590 (0.492-0.681) | 0.780 (0.689-0.850) | 0.870 (0.790-0.922) | 0.940 (0.875-0.972) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| paired_m1_corr | 0.360 (0.273-0.458) | 0.610 (0.512-0.700) | 0.760 (0.668-0.833) | 0.840 (0.756-0.899) | 0.950 (0.888-0.978) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| paired_m1_corr_d0.2 | 0.070 (0.034-0.137) | 0.420 (0.328-0.518) | 0.670 (0.573-0.754) | 0.790 (0.700-0.858) | 0.890 (0.814-0.937) | 0.980 (0.930-0.994) | 1.000 (0.963-1.000) |
| scaled_m1 | 0.470 (0.375-0.567) | 0.740 (0.646-0.816) | 0.880 (0.802-0.930) | 0.890 (0.814-0.937) | 0.960 (0.902-0.984) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| scaled_m1_corr | 0.310 (0.228-0.406) | 0.590 (0.492-0.681) | 0.750 (0.657-0.825) | 0.820 (0.733-0.883) | 0.950 (0.888-0.978) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| paired_m7 | 0.300 (0.219-0.396) | 0.560 (0.462-0.653) | 0.750 (0.657-0.825) | 0.830 (0.745-0.891) | 0.870 (0.790-0.922) | 0.980 (0.930-0.994) | 1.000 (0.963-1.000) |
| paired_m7_d0.2 | 0.080 (0.041-0.150) | 0.390 (0.300-0.488) | 0.630 (0.532-0.718) | 0.770 (0.678-0.842) | 0.860 (0.779-0.915) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) |
| paired_m7_corr | 0.160 (0.101-0.244) | 0.450 (0.356-0.548) | 0.630 (0.532-0.718) | 0.760 (0.668-0.833) | 0.850 (0.767-0.907) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) |
| paired_m7_corr_d0.2 | 0.030 (0.010-0.085) | 0.110 (0.063-0.186) | 0.470 (0.375-0.567) | 0.650 (0.553-0.736) | 0.830 (0.745-0.891) | 0.910 (0.838-0.952) | 1.000 (0.963-1.000) |
| scaled_m7 | 0.290 (0.210-0.385) | 0.530 (0.433-0.625) | 0.750 (0.657-0.825) | 0.820 (0.733-0.883) | 0.870 (0.790-0.922) | 0.980 (0.930-0.994) | 1.000 (0.963-1.000) |
| scaled_m7_corr | 0.100 (0.055-0.174) | 0.410 (0.319-0.508) | 0.610 (0.512-0.700) | 0.740 (0.646-0.816) | 0.840 (0.756-0.899) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) |
| paired_m39 | 0.230 (0.158-0.322) | 0.440 (0.347-0.538) | 0.650 (0.553-0.736) | 0.770 (0.678-0.842) | 0.860 (0.779-0.915) | 0.910 (0.838-0.952) | 1.000 (0.963-1.000) |
| paired_m39_d0.2 | 0.030 (0.010-0.085) | 0.240 (0.167-0.332) | 0.490 (0.394-0.587) | 0.680 (0.583-0.763) | 0.840 (0.756-0.899) | 0.880 (0.802-0.930) | 0.990 (0.946-0.998) |
| paired_m39_corr | 0.120 (0.070-0.198) | 0.210 (0.142-0.300) | 0.480 (0.385-0.577) | 0.670 (0.573-0.754) | 0.820 (0.733-0.883) | 0.890 (0.814-0.937) | 1.000 (0.963-1.000) |
| paired_m39_corr_d0.2 | 0.020 (0.006-0.070) | 0.080 (0.041-0.150) | 0.250 (0.175-0.343) | 0.510 (0.413-0.606) | 0.770 (0.678-0.842) | 0.850 (0.767-0.907) | 0.990 (0.946-0.998) |
| scaled_m39 | 0.200 (0.133-0.289) | 0.420 (0.328-0.518) | 0.630 (0.532-0.718) | 0.780 (0.689-0.850) | 0.860 (0.779-0.915) | 0.910 (0.838-0.952) | 1.000 (0.963-1.000) |
| scaled_m39_corr | 0.050 (0.022-0.112) | 0.200 (0.133-0.289) | 0.460 (0.366-0.557) | 0.650 (0.553-0.736) | 0.810 (0.722-0.875) | 0.890 (0.814-0.937) | 1.000 (0.963-1.000) |
| paired_m168 | 0.190 (0.125-0.278) | 0.300 (0.219-0.396) | 0.510 (0.413-0.606) | 0.720 (0.625-0.799) | 0.840 (0.756-0.899) | 0.880 (0.802-0.930) | 0.990 (0.946-0.998) |
| paired_m168_d0.2 | 0.030 (0.010-0.085) | 0.190 (0.125-0.278) | 0.330 (0.246-0.427) | 0.560 (0.462-0.653) | 0.810 (0.722-0.875) | 0.870 (0.790-0.922) | 0.990 (0.946-0.998) |
| paired_m168_corr | 0.110 (0.063-0.186) | 0.190 (0.125-0.278) | 0.370 (0.282-0.468) | 0.550 (0.452-0.644) | 0.780 (0.689-0.850) | 0.850 (0.767-0.907) | 0.990 (0.946-0.998) |
| paired_m168_corr_d0.2 | 0.010 (0.002-0.054) | 0.040 (0.016-0.098) | 0.160 (0.101-0.244) | 0.390 (0.300-0.488) | 0.710 (0.615-0.790) | 0.830 (0.745-0.891) | 0.980 (0.930-0.994) |
| scaled_m168 | 0.150 (0.093-0.233) | 0.280 (0.201-0.375) | 0.490 (0.394-0.587) | 0.700 (0.604-0.781) | 0.840 (0.756-0.899) | 0.880 (0.802-0.930) | 0.990 (0.946-0.998) |
| scaled_m168_corr | 0.030 (0.010-0.085) | 0.130 (0.078-0.210) | 0.350 (0.264-0.447) | 0.550 (0.452-0.644) | 0.770 (0.678-0.842) | 0.860 (0.779-0.915) | 0.990 (0.946-0.998) |

Paths a cell: 100.

**block_shuffle, H=60**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.040 (0.016-0.098) | 0.060 (0.028-0.125) | 0.080 (0.041-0.150) | 0.090 (0.048-0.162) | 0.130 (0.078-0.210) | 0.140 (0.085-0.221) | 0.150 (0.093-0.233) |
| paired_m1 | 0.190 (0.125-0.278) | 0.240 (0.167-0.332) | 0.330 (0.246-0.427) | 0.390 (0.300-0.488) | 0.520 (0.423-0.615) | 0.620 (0.522-0.709) | 0.770 (0.678-0.842) |
| paired_m1_d0.2 | 0.100 (0.055-0.174) | 0.190 (0.125-0.278) | 0.270 (0.193-0.364) | 0.350 (0.264-0.447) | 0.480 (0.385-0.577) | 0.610 (0.512-0.700) | 0.750 (0.657-0.825) |
| paired_m1_corr | 0.190 (0.125-0.278) | 0.240 (0.167-0.332) | 0.330 (0.246-0.427) | 0.390 (0.300-0.488) | 0.520 (0.423-0.615) | 0.620 (0.522-0.709) | 0.770 (0.678-0.842) |
| paired_m1_corr_d0.2 | 0.100 (0.055-0.174) | 0.190 (0.125-0.278) | 0.270 (0.193-0.364) | 0.350 (0.264-0.447) | 0.480 (0.385-0.577) | 0.610 (0.512-0.700) | 0.750 (0.657-0.825) |
| scaled_m1 | 0.130 (0.078-0.210) | 0.180 (0.117-0.267) | 0.270 (0.193-0.364) | 0.350 (0.264-0.447) | 0.460 (0.366-0.557) | 0.560 (0.462-0.653) | 0.710 (0.615-0.790) |
| scaled_m1_corr | 0.130 (0.078-0.210) | 0.180 (0.117-0.267) | 0.270 (0.193-0.364) | 0.350 (0.264-0.447) | 0.460 (0.366-0.557) | 0.560 (0.462-0.653) | 0.710 (0.615-0.790) |
| paired_m7 | 0.130 (0.078-0.210) | 0.150 (0.093-0.233) | 0.220 (0.150-0.311) | 0.260 (0.184-0.354) | 0.410 (0.319-0.508) | 0.480 (0.385-0.577) | 0.620 (0.522-0.709) |
| paired_m7_d0.2 | 0.050 (0.022-0.112) | 0.140 (0.085-0.221) | 0.180 (0.117-0.267) | 0.250 (0.175-0.343) | 0.330 (0.246-0.427) | 0.440 (0.347-0.538) | 0.580 (0.482-0.672) |
| paired_m7_corr | 0.130 (0.078-0.210) | 0.150 (0.093-0.233) | 0.220 (0.150-0.311) | 0.260 (0.184-0.354) | 0.410 (0.319-0.508) | 0.480 (0.385-0.577) | 0.620 (0.522-0.709) |
| paired_m7_corr_d0.2 | 0.050 (0.022-0.112) | 0.140 (0.085-0.221) | 0.180 (0.117-0.267) | 0.250 (0.175-0.343) | 0.330 (0.246-0.427) | 0.440 (0.347-0.538) | 0.580 (0.482-0.672) |
| scaled_m7 | 0.070 (0.034-0.137) | 0.090 (0.048-0.162) | 0.170 (0.109-0.255) | 0.200 (0.133-0.289) | 0.360 (0.273-0.458) | 0.420 (0.328-0.518) | 0.560 (0.462-0.653) |
| scaled_m7_corr | 0.070 (0.034-0.137) | 0.090 (0.048-0.162) | 0.170 (0.109-0.255) | 0.200 (0.133-0.289) | 0.360 (0.273-0.458) | 0.420 (0.328-0.518) | 0.560 (0.462-0.653) |
| paired_m39 | 0.090 (0.048-0.162) | 0.130 (0.078-0.210) | 0.160 (0.101-0.244) | 0.200 (0.133-0.289) | 0.290 (0.210-0.385) | 0.420 (0.328-0.518) | 0.550 (0.452-0.644) |
| paired_m39_d0.2 | 0.020 (0.006-0.070) | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.170 (0.109-0.255) | 0.260 (0.184-0.354) | 0.380 (0.291-0.478) | 0.530 (0.433-0.625) |
| paired_m39_corr | 0.090 (0.048-0.162) | 0.130 (0.078-0.210) | 0.160 (0.101-0.244) | 0.200 (0.133-0.289) | 0.290 (0.210-0.385) | 0.420 (0.328-0.518) | 0.550 (0.452-0.644) |
| paired_m39_corr_d0.2 | 0.020 (0.006-0.070) | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.170 (0.109-0.255) | 0.260 (0.184-0.354) | 0.380 (0.291-0.478) | 0.530 (0.433-0.625) |
| scaled_m39 | 0.030 (0.010-0.085) | 0.070 (0.034-0.137) | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.240 (0.167-0.332) | 0.370 (0.282-0.468) | 0.490 (0.394-0.587) |
| scaled_m39_corr | 0.030 (0.010-0.085) | 0.070 (0.034-0.137) | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.240 (0.167-0.332) | 0.370 (0.282-0.468) | 0.490 (0.394-0.587) |
| paired_m168 | 0.080 (0.041-0.150) | 0.100 (0.055-0.174) | 0.130 (0.078-0.210) | 0.180 (0.117-0.267) | 0.240 (0.167-0.332) | 0.340 (0.255-0.437) | 0.480 (0.385-0.577) |
| paired_m168_d0.2 | 0.010 (0.002-0.054) | 0.090 (0.048-0.162) | 0.120 (0.070-0.198) | 0.140 (0.085-0.221) | 0.200 (0.133-0.289) | 0.300 (0.219-0.396) | 0.460 (0.366-0.557) |
| paired_m168_corr | 0.080 (0.041-0.150) | 0.100 (0.055-0.174) | 0.130 (0.078-0.210) | 0.180 (0.117-0.267) | 0.240 (0.167-0.332) | 0.340 (0.255-0.437) | 0.480 (0.385-0.577) |
| paired_m168_corr_d0.2 | 0.010 (0.002-0.054) | 0.090 (0.048-0.162) | 0.120 (0.070-0.198) | 0.140 (0.085-0.221) | 0.200 (0.133-0.289) | 0.300 (0.219-0.396) | 0.460 (0.366-0.557) |
| scaled_m168 | 0.020 (0.006-0.070) | 0.050 (0.022-0.112) | 0.080 (0.041-0.150) | 0.120 (0.070-0.198) | 0.190 (0.125-0.278) | 0.290 (0.210-0.385) | 0.430 (0.337-0.528) |
| scaled_m168_corr | 0.020 (0.006-0.070) | 0.050 (0.022-0.112) | 0.080 (0.041-0.150) | 0.120 (0.070-0.198) | 0.190 (0.125-0.278) | 0.290 (0.210-0.385) | 0.430 (0.337-0.528) |

Paths a cell: 100.

**block_shuffle, H=126**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.110 (0.063-0.186) | 0.140 (0.085-0.221) | 0.200 (0.133-0.289) | 0.210 (0.142-0.300) | 0.300 (0.219-0.396) | 0.280 (0.201-0.375) | 0.300 (0.219-0.396) |
| paired_m1 | 0.290 (0.210-0.385) | 0.450 (0.356-0.548) | 0.510 (0.413-0.606) | 0.620 (0.522-0.709) | 0.740 (0.646-0.816) | 0.880 (0.802-0.930) | 0.940 (0.875-0.972) |
| paired_m1_d0.2 | 0.190 (0.125-0.278) | 0.350 (0.264-0.447) | 0.490 (0.394-0.587) | 0.550 (0.452-0.644) | 0.690 (0.594-0.772) | 0.870 (0.790-0.922) | 0.930 (0.863-0.966) |
| paired_m1_corr | 0.210 (0.142-0.300) | 0.320 (0.237-0.417) | 0.440 (0.347-0.538) | 0.530 (0.433-0.625) | 0.660 (0.563-0.745) | 0.830 (0.745-0.891) | 0.930 (0.863-0.966) |
| paired_m1_corr_d0.2 | 0.170 (0.109-0.255) | 0.260 (0.184-0.354) | 0.380 (0.291-0.478) | 0.460 (0.366-0.557) | 0.640 (0.542-0.727) | 0.790 (0.700-0.858) | 0.920 (0.850-0.959) |
| scaled_m1 | 0.230 (0.158-0.322) | 0.410 (0.319-0.508) | 0.460 (0.366-0.557) | 0.580 (0.482-0.672) | 0.700 (0.604-0.781) | 0.860 (0.779-0.915) | 0.920 (0.850-0.959) |
| scaled_m1_corr | 0.160 (0.101-0.244) | 0.280 (0.201-0.375) | 0.400 (0.309-0.498) | 0.490 (0.394-0.587) | 0.640 (0.542-0.727) | 0.800 (0.711-0.867) | 0.890 (0.814-0.937) |
| paired_m7 | 0.200 (0.133-0.289) | 0.260 (0.184-0.354) | 0.390 (0.300-0.488) | 0.470 (0.375-0.567) | 0.610 (0.512-0.700) | 0.700 (0.604-0.781) | 0.900 (0.826-0.945) |
| paired_m7_d0.2 | 0.120 (0.070-0.198) | 0.230 (0.158-0.322) | 0.270 (0.193-0.364) | 0.430 (0.337-0.528) | 0.570 (0.472-0.663) | 0.660 (0.563-0.745) | 0.900 (0.826-0.945) |
| paired_m7_corr | 0.160 (0.101-0.244) | 0.210 (0.142-0.300) | 0.270 (0.193-0.364) | 0.420 (0.328-0.518) | 0.530 (0.433-0.625) | 0.660 (0.563-0.745) | 0.880 (0.802-0.930) |
| paired_m7_corr_d0.2 | 0.070 (0.034-0.137) | 0.200 (0.133-0.289) | 0.230 (0.158-0.322) | 0.330 (0.246-0.427) | 0.480 (0.385-0.577) | 0.620 (0.522-0.709) | 0.870 (0.790-0.922) |
| scaled_m7 | 0.150 (0.093-0.233) | 0.210 (0.142-0.300) | 0.340 (0.255-0.437) | 0.430 (0.337-0.528) | 0.570 (0.472-0.663) | 0.660 (0.563-0.745) | 0.870 (0.790-0.922) |
| scaled_m7_corr | 0.120 (0.070-0.198) | 0.170 (0.109-0.255) | 0.250 (0.175-0.343) | 0.380 (0.291-0.478) | 0.500 (0.404-0.596) | 0.630 (0.532-0.718) | 0.840 (0.756-0.899) |
| paired_m39 | 0.150 (0.093-0.233) | 0.210 (0.142-0.300) | 0.260 (0.184-0.354) | 0.370 (0.282-0.468) | 0.520 (0.423-0.615) | 0.640 (0.542-0.727) | 0.850 (0.767-0.907) |
| paired_m39_d0.2 | 0.090 (0.048-0.162) | 0.190 (0.125-0.278) | 0.230 (0.158-0.322) | 0.280 (0.201-0.375) | 0.460 (0.366-0.557) | 0.610 (0.512-0.700) | 0.830 (0.745-0.891) |
| paired_m39_corr | 0.110 (0.063-0.186) | 0.170 (0.109-0.255) | 0.210 (0.142-0.300) | 0.300 (0.219-0.396) | 0.450 (0.356-0.548) | 0.580 (0.482-0.672) | 0.810 (0.722-0.875) |
| paired_m39_corr_d0.2 | 0.040 (0.016-0.098) | 0.130 (0.078-0.210) | 0.200 (0.133-0.289) | 0.240 (0.167-0.332) | 0.430 (0.337-0.528) | 0.520 (0.423-0.615) | 0.750 (0.657-0.825) |
| scaled_m39 | 0.100 (0.055-0.174) | 0.160 (0.101-0.244) | 0.220 (0.150-0.311) | 0.340 (0.255-0.437) | 0.480 (0.385-0.577) | 0.600 (0.502-0.691) | 0.810 (0.722-0.875) |
| scaled_m39_corr | 0.060 (0.028-0.125) | 0.120 (0.070-0.198) | 0.170 (0.109-0.255) | 0.260 (0.184-0.354) | 0.410 (0.319-0.508) | 0.550 (0.452-0.644) | 0.760 (0.668-0.833) |
| paired_m168 | 0.110 (0.063-0.186) | 0.180 (0.117-0.267) | 0.230 (0.158-0.322) | 0.270 (0.193-0.364) | 0.450 (0.356-0.548) | 0.570 (0.472-0.663) | 0.780 (0.689-0.850) |
| paired_m168_d0.2 | 0.040 (0.016-0.098) | 0.150 (0.093-0.233) | 0.190 (0.125-0.278) | 0.250 (0.175-0.343) | 0.410 (0.319-0.508) | 0.520 (0.423-0.615) | 0.700 (0.604-0.781) |
| paired_m168_corr | 0.110 (0.063-0.186) | 0.140 (0.085-0.221) | 0.190 (0.125-0.278) | 0.230 (0.158-0.322) | 0.400 (0.309-0.498) | 0.510 (0.413-0.606) | 0.710 (0.615-0.790) |
| paired_m168_corr_d0.2 | 0.020 (0.006-0.070) | 0.110 (0.063-0.186) | 0.170 (0.109-0.255) | 0.210 (0.142-0.300) | 0.340 (0.255-0.437) | 0.470 (0.375-0.567) | 0.670 (0.573-0.754) |
| scaled_m168 | 0.070 (0.034-0.137) | 0.130 (0.078-0.210) | 0.200 (0.133-0.289) | 0.240 (0.167-0.332) | 0.420 (0.328-0.518) | 0.540 (0.443-0.634) | 0.740 (0.646-0.816) |
| scaled_m168_corr | 0.060 (0.028-0.125) | 0.090 (0.048-0.162) | 0.140 (0.085-0.221) | 0.190 (0.125-0.278) | 0.360 (0.273-0.458) | 0.480 (0.385-0.577) | 0.670 (0.573-0.754) |

Paths a cell: 100.

**block_shuffle, H=252**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.200 (0.133-0.289) | 0.300 (0.219-0.396) | 0.340 (0.255-0.437) | 0.360 (0.273-0.458) | 0.410 (0.319-0.508) | 0.400 (0.309-0.498) | 0.400 (0.309-0.498) |
| paired_m1 | 0.340 (0.255-0.437) | 0.550 (0.452-0.644) | 0.670 (0.573-0.754) | 0.780 (0.689-0.850) | 0.930 (0.863-0.966) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) |
| paired_m1_d0.2 | 0.230 (0.158-0.322) | 0.470 (0.375-0.567) | 0.650 (0.553-0.736) | 0.740 (0.646-0.816) | 0.880 (0.802-0.930) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) |
| paired_m1_corr | 0.220 (0.150-0.311) | 0.390 (0.300-0.488) | 0.570 (0.472-0.663) | 0.730 (0.636-0.807) | 0.860 (0.779-0.915) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) |
| paired_m1_corr_d0.2 | 0.140 (0.085-0.221) | 0.300 (0.219-0.396) | 0.470 (0.375-0.567) | 0.650 (0.553-0.736) | 0.840 (0.756-0.899) | 0.930 (0.863-0.966) | 1.000 (0.963-1.000) |
| scaled_m1 | 0.300 (0.219-0.396) | 0.520 (0.423-0.615) | 0.640 (0.542-0.727) | 0.760 (0.668-0.833) | 0.920 (0.850-0.959) | 0.960 (0.902-0.984) | 0.990 (0.946-0.998) |
| scaled_m1_corr | 0.200 (0.133-0.289) | 0.380 (0.291-0.478) | 0.570 (0.472-0.663) | 0.720 (0.625-0.799) | 0.850 (0.767-0.907) | 0.960 (0.902-0.984) | 0.990 (0.946-0.998) |
| paired_m7 | 0.220 (0.150-0.311) | 0.370 (0.282-0.468) | 0.500 (0.404-0.596) | 0.650 (0.553-0.736) | 0.830 (0.745-0.891) | 0.910 (0.838-0.952) | 1.000 (0.963-1.000) |
| paired_m7_d0.2 | 0.140 (0.085-0.221) | 0.280 (0.201-0.375) | 0.400 (0.309-0.498) | 0.550 (0.452-0.644) | 0.810 (0.722-0.875) | 0.890 (0.814-0.937) | 1.000 (0.963-1.000) |
| paired_m7_corr | 0.150 (0.093-0.233) | 0.230 (0.158-0.322) | 0.370 (0.282-0.468) | 0.490 (0.394-0.587) | 0.780 (0.689-0.850) | 0.880 (0.802-0.930) | 1.000 (0.963-1.000) |
| paired_m7_corr_d0.2 | 0.060 (0.028-0.125) | 0.170 (0.109-0.255) | 0.310 (0.228-0.406) | 0.410 (0.319-0.508) | 0.690 (0.594-0.772) | 0.840 (0.756-0.899) | 0.980 (0.930-0.994) |
| scaled_m7 | 0.200 (0.133-0.289) | 0.350 (0.264-0.447) | 0.490 (0.394-0.587) | 0.650 (0.553-0.736) | 0.810 (0.722-0.875) | 0.900 (0.826-0.945) | 0.990 (0.946-0.998) |
| scaled_m7_corr | 0.120 (0.070-0.198) | 0.230 (0.158-0.322) | 0.370 (0.282-0.468) | 0.480 (0.385-0.577) | 0.770 (0.678-0.842) | 0.870 (0.790-0.922) | 0.990 (0.946-0.998) |
| paired_m39 | 0.170 (0.109-0.255) | 0.260 (0.184-0.354) | 0.400 (0.309-0.498) | 0.530 (0.433-0.625) | 0.780 (0.689-0.850) | 0.870 (0.790-0.922) | 1.000 (0.963-1.000) |
| paired_m39_d0.2 | 0.100 (0.055-0.174) | 0.220 (0.150-0.311) | 0.320 (0.237-0.417) | 0.430 (0.337-0.528) | 0.670 (0.573-0.754) | 0.850 (0.767-0.907) | 0.990 (0.946-0.998) |
| paired_m39_corr | 0.130 (0.078-0.210) | 0.150 (0.093-0.233) | 0.240 (0.167-0.332) | 0.400 (0.309-0.498) | 0.640 (0.542-0.727) | 0.810 (0.722-0.875) | 0.960 (0.902-0.984) |
| paired_m39_corr_d0.2 | 0.020 (0.006-0.070) | 0.130 (0.078-0.210) | 0.180 (0.117-0.267) | 0.300 (0.219-0.396) | 0.500 (0.404-0.596) | 0.770 (0.678-0.842) | 0.910 (0.838-0.952) |
| scaled_m39 | 0.140 (0.085-0.221) | 0.240 (0.167-0.332) | 0.400 (0.309-0.498) | 0.530 (0.433-0.625) | 0.770 (0.678-0.842) | 0.860 (0.779-0.915) | 0.990 (0.946-0.998) |
| scaled_m39_corr | 0.090 (0.048-0.162) | 0.130 (0.078-0.210) | 0.230 (0.158-0.322) | 0.400 (0.309-0.498) | 0.630 (0.532-0.718) | 0.800 (0.711-0.867) | 0.950 (0.888-0.978) |
| paired_m168 | 0.120 (0.070-0.198) | 0.200 (0.133-0.289) | 0.330 (0.246-0.427) | 0.420 (0.328-0.518) | 0.660 (0.563-0.745) | 0.830 (0.745-0.891) | 0.950 (0.888-0.978) |
| paired_m168_d0.2 | 0.050 (0.022-0.112) | 0.170 (0.109-0.255) | 0.240 (0.167-0.332) | 0.360 (0.273-0.458) | 0.580 (0.482-0.672) | 0.780 (0.689-0.850) | 0.920 (0.850-0.959) |
| paired_m168_corr | 0.100 (0.055-0.174) | 0.140 (0.085-0.221) | 0.200 (0.133-0.289) | 0.320 (0.237-0.417) | 0.500 (0.404-0.596) | 0.760 (0.668-0.833) | 0.900 (0.826-0.945) |
| paired_m168_corr_d0.2 | 0.020 (0.006-0.070) | 0.100 (0.055-0.174) | 0.160 (0.101-0.244) | 0.250 (0.175-0.343) | 0.440 (0.347-0.538) | 0.660 (0.563-0.745) | 0.870 (0.790-0.922) |
| scaled_m168 | 0.100 (0.055-0.174) | 0.180 (0.117-0.267) | 0.320 (0.237-0.417) | 0.410 (0.319-0.508) | 0.660 (0.563-0.745) | 0.820 (0.733-0.883) | 0.940 (0.875-0.972) |
| scaled_m168_corr | 0.060 (0.028-0.125) | 0.110 (0.063-0.186) | 0.180 (0.117-0.267) | 0.300 (0.219-0.396) | 0.490 (0.394-0.587) | 0.750 (0.657-0.825) | 0.890 (0.814-0.937) |

Paths a cell: 100.

**block_shuffle, H=504**

| bar | 0.25 | 0.5 | 0.75 | 1.0 | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|
| today | 0.310 (0.228-0.406) | 0.370 (0.282-0.468) | 0.420 (0.328-0.518) | 0.440 (0.347-0.538) | 0.490 (0.394-0.587) | 0.500 (0.404-0.596) | 0.530 (0.433-0.625) |
| paired_m1 | 0.450 (0.356-0.548) | 0.670 (0.573-0.754) | 0.790 (0.700-0.858) | 0.900 (0.826-0.945) | 0.960 (0.902-0.984) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| paired_m1_d0.2 | 0.310 (0.228-0.406) | 0.610 (0.512-0.700) | 0.760 (0.668-0.833) | 0.840 (0.756-0.899) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| paired_m1_corr | 0.270 (0.193-0.364) | 0.500 (0.404-0.596) | 0.700 (0.604-0.781) | 0.840 (0.756-0.899) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| paired_m1_corr_d0.2 | 0.110 (0.063-0.186) | 0.330 (0.246-0.427) | 0.580 (0.482-0.672) | 0.760 (0.668-0.833) | 0.940 (0.875-0.972) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| scaled_m1 | 0.420 (0.328-0.518) | 0.640 (0.542-0.727) | 0.790 (0.700-0.858) | 0.900 (0.826-0.945) | 0.960 (0.902-0.984) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| scaled_m1_corr | 0.260 (0.184-0.354) | 0.500 (0.404-0.596) | 0.700 (0.604-0.781) | 0.840 (0.756-0.899) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| paired_m7 | 0.270 (0.193-0.364) | 0.490 (0.394-0.587) | 0.690 (0.594-0.772) | 0.820 (0.733-0.883) | 0.930 (0.863-0.966) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| paired_m7_d0.2 | 0.150 (0.093-0.233) | 0.340 (0.255-0.437) | 0.510 (0.413-0.606) | 0.720 (0.625-0.799) | 0.920 (0.850-0.959) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| paired_m7_corr | 0.150 (0.093-0.233) | 0.290 (0.210-0.385) | 0.510 (0.413-0.606) | 0.630 (0.532-0.718) | 0.920 (0.850-0.959) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| paired_m7_corr_d0.2 | 0.030 (0.010-0.085) | 0.160 (0.101-0.244) | 0.330 (0.246-0.427) | 0.560 (0.462-0.653) | 0.840 (0.756-0.899) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| scaled_m7 | 0.260 (0.184-0.354) | 0.480 (0.385-0.577) | 0.680 (0.583-0.763) | 0.820 (0.733-0.883) | 0.930 (0.863-0.966) | 0.990 (0.946-0.998) | 1.000 (0.963-1.000) |
| scaled_m7_corr | 0.120 (0.070-0.198) | 0.280 (0.201-0.375) | 0.500 (0.404-0.596) | 0.630 (0.532-0.718) | 0.920 (0.850-0.959) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| paired_m39 | 0.180 (0.117-0.267) | 0.310 (0.228-0.406) | 0.530 (0.433-0.625) | 0.720 (0.625-0.799) | 0.910 (0.838-0.952) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| paired_m39_d0.2 | 0.110 (0.063-0.186) | 0.240 (0.167-0.332) | 0.400 (0.309-0.498) | 0.560 (0.462-0.653) | 0.860 (0.779-0.915) | 0.960 (0.902-0.984) | 1.000 (0.963-1.000) |
| paired_m39_corr | 0.100 (0.055-0.174) | 0.190 (0.125-0.278) | 0.320 (0.237-0.417) | 0.550 (0.452-0.644) | 0.800 (0.711-0.867) | 0.950 (0.888-0.978) | 1.000 (0.963-1.000) |
| paired_m39_corr_d0.2 | 0.010 (0.002-0.054) | 0.080 (0.041-0.150) | 0.230 (0.158-0.322) | 0.370 (0.282-0.468) | 0.720 (0.625-0.799) | 0.920 (0.850-0.959) | 1.000 (0.963-1.000) |
| scaled_m39 | 0.160 (0.101-0.244) | 0.300 (0.219-0.396) | 0.530 (0.433-0.625) | 0.730 (0.636-0.807) | 0.910 (0.838-0.952) | 1.000 (0.963-1.000) | 1.000 (0.963-1.000) |
| scaled_m39_corr | 0.070 (0.034-0.137) | 0.180 (0.117-0.267) | 0.310 (0.228-0.406) | 0.540 (0.443-0.634) | 0.810 (0.722-0.875) | 0.970 (0.915-0.990) | 1.000 (0.963-1.000) |
| paired_m168 | 0.130 (0.078-0.210) | 0.250 (0.175-0.343) | 0.420 (0.328-0.518) | 0.580 (0.482-0.672) | 0.850 (0.767-0.907) | 0.950 (0.888-0.978) | 1.000 (0.963-1.000) |
| paired_m168_d0.2 | 0.060 (0.028-0.125) | 0.170 (0.109-0.255) | 0.300 (0.219-0.396) | 0.460 (0.366-0.557) | 0.780 (0.689-0.850) | 0.930 (0.863-0.966) | 1.000 (0.963-1.000) |
| paired_m168_corr | 0.080 (0.041-0.150) | 0.110 (0.063-0.186) | 0.280 (0.201-0.375) | 0.430 (0.337-0.528) | 0.710 (0.615-0.790) | 0.910 (0.838-0.952) | 1.000 (0.963-1.000) |
| paired_m168_corr_d0.2 | 0.010 (0.002-0.054) | 0.070 (0.034-0.137) | 0.160 (0.101-0.244) | 0.290 (0.210-0.385) | 0.590 (0.492-0.681) | 0.870 (0.790-0.922) | 1.000 (0.963-1.000) |
| scaled_m168 | 0.120 (0.070-0.198) | 0.240 (0.167-0.332) | 0.420 (0.328-0.518) | 0.590 (0.492-0.681) | 0.850 (0.767-0.907) | 0.950 (0.888-0.978) | 1.000 (0.963-1.000) |
| scaled_m168_corr | 0.040 (0.016-0.098) | 0.100 (0.055-0.174) | 0.270 (0.193-0.364) | 0.410 (0.319-0.508) | 0.710 (0.615-0.790) | 0.920 (0.850-0.959) | 1.000 (0.963-1.000) |

Paths a cell: 100.

### Smallest yearly Sharpe lead with 80% power, beside the one-look floor

| recipe | H | bar | smallest lead | one-look floor |
|---|---|---|---|---|
| grw | 60 | today | none up to 3.0 | - |
| grw | 60 | paired_m1 | 2.8182 | 2.150 |
| grw | 60 | paired_m1_d0.2 | 2.8000 | 2.150 |
| grw | 60 | paired_m1_corr | 2.8182 | 2.150 |
| grw | 60 | paired_m1_corr_d0.2 | 2.8000 | 2.150 |
| grw | 60 | scaled_m1 | none up to 3.0 | 2.150 |
| grw | 60 | scaled_m1_corr | none up to 3.0 | 2.150 |
| grw | 60 | paired_m7 | none up to 3.0 | 2.910 |
| grw | 60 | paired_m7_d0.2 | none up to 3.0 | 2.910 |
| grw | 60 | paired_m7_corr | none up to 3.0 | 2.910 |
| grw | 60 | paired_m7_corr_d0.2 | none up to 3.0 | 2.910 |
| grw | 60 | scaled_m7 | none up to 3.0 | 2.910 |
| grw | 60 | scaled_m7_corr | none up to 3.0 | 2.910 |
| grw | 60 | paired_m39 | none up to 3.0 | 3.480 |
| grw | 60 | paired_m39_d0.2 | none up to 3.0 | 3.480 |
| grw | 60 | paired_m39_corr | none up to 3.0 | 3.480 |
| grw | 60 | paired_m39_corr_d0.2 | none up to 3.0 | 3.480 |
| grw | 60 | scaled_m39 | none up to 3.0 | 3.480 |
| grw | 60 | scaled_m39_corr | none up to 3.0 | 3.480 |
| grw | 60 | paired_m168 | none up to 3.0 | 3.925 |
| grw | 60 | paired_m168_d0.2 | none up to 3.0 | 3.925 |
| grw | 60 | paired_m168_corr | none up to 3.0 | 3.925 |
| grw | 60 | paired_m168_corr_d0.2 | none up to 3.0 | 3.925 |
| grw | 60 | scaled_m168 | none up to 3.0 | 3.925 |
| grw | 60 | scaled_m168_corr | none up to 3.0 | 3.925 |
| grw | 126 | today | none up to 3.0 | - |
| grw | 126 | paired_m1 | 1.4545 | 1.491 |
| grw | 126 | paired_m1_d0.2 | 1.6250 | 1.491 |
| grw | 126 | paired_m1_corr | 1.6875 | 1.491 |
| grw | 126 | paired_m1_corr_d0.2 | 1.8500 | 1.491 |
| grw | 126 | scaled_m1 | 1.5714 | 1.491 |
| grw | 126 | scaled_m1_corr | 1.8125 | 1.491 |
| grw | 126 | paired_m7 | 1.9615 | 1.994 |
| grw | 126 | paired_m7_d0.2 | 2.1667 | 1.994 |
| grw | 126 | paired_m7_corr | 2.2000 | 1.994 |
| grw | 126 | paired_m7_corr_d0.2 | 2.4167 | 1.994 |
| grw | 126 | scaled_m7 | 2.2000 | 1.994 |
| grw | 126 | scaled_m7_corr | 2.4000 | 1.994 |
| grw | 126 | paired_m39 | 2.3846 | 2.358 |
| grw | 126 | paired_m39_d0.2 | 2.7308 | 2.358 |
| grw | 126 | paired_m39_corr | 2.7368 | 2.358 |
| grw | 126 | paired_m39_corr_d0.2 | 2.9615 | 2.358 |
| grw | 126 | scaled_m39 | 2.5385 | 2.358 |
| grw | 126 | scaled_m39_corr | 2.8333 | 2.358 |
| grw | 126 | paired_m168 | 2.8846 | 2.634 |
| grw | 126 | paired_m168_d0.2 | 3.0000 | 2.634 |
| grw | 126 | paired_m168_corr | 2.9630 | 2.634 |
| grw | 126 | paired_m168_corr_d0.2 | none up to 3.0 | 2.634 |
| grw | 126 | scaled_m168 | 2.9583 | 2.634 |
| grw | 126 | scaled_m168_corr | none up to 3.0 | 2.634 |
| grw | 252 | today | none up to 3.0 | - |
| grw | 252 | paired_m1 | 0.8750 | 1.099 |
| grw | 252 | paired_m1_d0.2 | 0.9833 | 1.099 |
| grw | 252 | paired_m1_corr | 1.1429 | 1.099 |
| grw | 252 | paired_m1_corr_d0.2 | 1.3571 | 1.099 |
| grw | 252 | scaled_m1 | 0.8750 | 1.099 |
| grw | 252 | scaled_m1_corr | 1.2778 | 1.099 |
| grw | 252 | paired_m7 | 1.3333 | 1.463 |
| grw | 252 | paired_m7_d0.2 | 1.5000 | 1.463 |
| grw | 252 | paired_m7_corr | 1.4722 | 1.463 |
| grw | 252 | paired_m7_corr_d0.2 | 1.8000 | 1.463 |
| grw | 252 | scaled_m7 | 1.4444 | 1.463 |
| grw | 252 | scaled_m7_corr | 1.6250 | 1.463 |
| grw | 252 | paired_m39 | 1.5833 | 1.722 |
| grw | 252 | paired_m39_d0.2 | 1.9000 | 1.722 |
| grw | 252 | paired_m39_corr | 1.8750 | 1.722 |
| grw | 252 | paired_m39_corr_d0.2 | 2.0000 | 1.722 |
| grw | 252 | scaled_m39 | 1.6000 | 1.722 |
| grw | 252 | scaled_m39_corr | 2.0000 | 1.722 |
| grw | 252 | paired_m168 | 1.9000 | 1.916 |
| grw | 252 | paired_m168_d0.2 | 2.0000 | 1.916 |
| grw | 252 | paired_m168_corr | 2.1250 | 1.916 |
| grw | 252 | paired_m168_corr_d0.2 | 2.3750 | 1.916 |
| grw | 252 | scaled_m168 | 1.9444 | 1.916 |
| grw | 252 | scaled_m168_corr | 2.3333 | 1.916 |
| grw | 504 | today | none up to 3.0 | - |
| grw | 504 | paired_m1 | 0.5962 | 0.782 |
| grw | 504 | paired_m1_d0.2 | 0.8056 | 0.782 |
| grw | 504 | paired_m1_corr | 0.8750 | 0.782 |
| grw | 504 | paired_m1_corr_d0.2 | 1.0500 | 0.782 |
| grw | 504 | scaled_m1 | 0.6071 | 0.782 |
| grw | 504 | scaled_m1_corr | 0.9286 | 0.782 |
| grw | 504 | paired_m7 | 0.9063 | 1.038 |
| grw | 504 | paired_m7_d0.2 | 1.1667 | 1.038 |
| grw | 504 | paired_m7_corr | 1.2222 | 1.038 |
| grw | 504 | paired_m7_corr_d0.2 | 1.4167 | 1.038 |
| grw | 504 | scaled_m7 | 0.9286 | 1.038 |
| grw | 504 | scaled_m7_corr | 1.3000 | 1.038 |
| grw | 504 | paired_m39 | 1.1667 | 1.219 |
| grw | 504 | paired_m39_d0.2 | 1.3750 | 1.219 |
| grw | 504 | paired_m39_corr | 1.4333 | 1.219 |
| grw | 504 | paired_m39_corr_d0.2 | 1.6875 | 1.219 |
| grw | 504 | scaled_m39 | 1.1250 | 1.219 |
| grw | 504 | scaled_m39_corr | 1.4688 | 1.219 |
| grw | 504 | paired_m168 | 1.3333 | 1.353 |
| grw | 504 | paired_m168_d0.2 | 1.4800 | 1.353 |
| grw | 504 | paired_m168_corr | 1.6429 | 1.353 |
| grw | 504 | paired_m168_corr_d0.2 | 1.8750 | 1.353 |
| grw | 504 | scaled_m168 | 1.3571 | 1.353 |
| grw | 504 | scaled_m168_corr | 1.6667 | 1.353 |
| block_shuffle | 60 | today | none up to 3.0 | - |
| block_shuffle | 60 | paired_m1 | none up to 3.0 | 2.442 |
| block_shuffle | 60 | paired_m1_d0.2 | none up to 3.0 | 2.442 |
| block_shuffle | 60 | paired_m1_corr | none up to 3.0 | 2.442 |
| block_shuffle | 60 | paired_m1_corr_d0.2 | none up to 3.0 | 2.442 |
| block_shuffle | 60 | scaled_m1 | none up to 3.0 | 2.442 |
| block_shuffle | 60 | scaled_m1_corr | none up to 3.0 | 2.442 |
| block_shuffle | 60 | paired_m7 | none up to 3.0 | 3.307 |
| block_shuffle | 60 | paired_m7_d0.2 | none up to 3.0 | 3.307 |
| block_shuffle | 60 | paired_m7_corr | none up to 3.0 | 3.307 |
| block_shuffle | 60 | paired_m7_corr_d0.2 | none up to 3.0 | 3.307 |
| block_shuffle | 60 | scaled_m7 | none up to 3.0 | 3.307 |
| block_shuffle | 60 | scaled_m7_corr | none up to 3.0 | 3.307 |
| block_shuffle | 60 | paired_m39 | none up to 3.0 | 3.955 |
| block_shuffle | 60 | paired_m39_d0.2 | none up to 3.0 | 3.955 |
| block_shuffle | 60 | paired_m39_corr | none up to 3.0 | 3.955 |
| block_shuffle | 60 | paired_m39_corr_d0.2 | none up to 3.0 | 3.955 |
| block_shuffle | 60 | scaled_m39 | none up to 3.0 | 3.955 |
| block_shuffle | 60 | scaled_m39_corr | none up to 3.0 | 3.955 |
| block_shuffle | 60 | paired_m168 | none up to 3.0 | 4.462 |
| block_shuffle | 60 | paired_m168_d0.2 | none up to 3.0 | 4.462 |
| block_shuffle | 60 | paired_m168_corr | none up to 3.0 | 4.462 |
| block_shuffle | 60 | paired_m168_corr_d0.2 | none up to 3.0 | 4.462 |
| block_shuffle | 60 | scaled_m168 | none up to 3.0 | 4.462 |
| block_shuffle | 60 | scaled_m168_corr | none up to 3.0 | 4.462 |
| block_shuffle | 126 | today | none up to 3.0 | - |
| block_shuffle | 126 | paired_m1 | 1.7143 | 1.752 |
| block_shuffle | 126 | paired_m1_d0.2 | 1.8056 | 1.752 |
| block_shuffle | 126 | paired_m1_corr | 1.9118 | 1.752 |
| block_shuffle | 126 | paired_m1_corr_d0.2 | 2.0769 | 1.752 |
| block_shuffle | 126 | scaled_m1 | 1.8125 | 1.752 |
| block_shuffle | 126 | scaled_m1_corr | 2.0000 | 1.752 |
| block_shuffle | 126 | paired_m7 | 2.5000 | 2.345 |
| block_shuffle | 126 | paired_m7_d0.2 | 2.5833 | 2.345 |
| block_shuffle | 126 | paired_m7_corr | 2.6364 | 2.345 |
| block_shuffle | 126 | paired_m7_corr_d0.2 | 2.7200 | 2.345 |
| block_shuffle | 126 | scaled_m7 | 2.6667 | 2.345 |
| block_shuffle | 126 | scaled_m7_corr | 2.8095 | 2.345 |
| block_shuffle | 126 | paired_m39 | 2.7619 | 2.773 |
| block_shuffle | 126 | paired_m39_d0.2 | 2.8636 | 2.773 |
| block_shuffle | 126 | paired_m39_corr | 2.9565 | 2.773 |
| block_shuffle | 126 | paired_m39_corr_d0.2 | none up to 3.0 | 2.773 |
| block_shuffle | 126 | scaled_m39 | 2.9524 | 2.773 |
| block_shuffle | 126 | scaled_m39_corr | none up to 3.0 | 2.773 |
| block_shuffle | 126 | paired_m168 | none up to 3.0 | 3.098 |
| block_shuffle | 126 | paired_m168_d0.2 | none up to 3.0 | 3.098 |
| block_shuffle | 126 | paired_m168_corr | none up to 3.0 | 3.098 |
| block_shuffle | 126 | paired_m168_corr_d0.2 | none up to 3.0 | 3.098 |
| block_shuffle | 126 | scaled_m168 | none up to 3.0 | 3.098 |
| block_shuffle | 126 | scaled_m168_corr | none up to 3.0 | 3.098 |
| block_shuffle | 252 | today | none up to 3.0 | - |
| block_shuffle | 252 | paired_m1 | 1.0667 | 1.324 |
| block_shuffle | 252 | paired_m1_d0.2 | 1.2143 | 1.324 |
| block_shuffle | 252 | paired_m1_corr | 1.2692 | 1.324 |
| block_shuffle | 252 | paired_m1_corr_d0.2 | 1.3947 | 1.324 |
| block_shuffle | 252 | scaled_m1 | 1.1250 | 1.324 |
| block_shuffle | 252 | scaled_m1_corr | 1.3077 | 1.324 |
| block_shuffle | 252 | paired_m7 | 1.4167 | 1.762 |
| block_shuffle | 252 | paired_m7_d0.2 | 1.4808 | 1.762 |
| block_shuffle | 252 | paired_m7_corr | 1.6000 | 1.762 |
| block_shuffle | 252 | paired_m7_corr_d0.2 | 1.8667 | 1.762 |
| block_shuffle | 252 | scaled_m7 | 1.4688 | 1.762 |
| block_shuffle | 252 | scaled_m7_corr | 1.6500 | 1.762 |
| block_shuffle | 252 | paired_m39 | 1.6111 | 2.074 |
| block_shuffle | 252 | paired_m39_d0.2 | 1.8611 | 2.074 |
| block_shuffle | 252 | paired_m39_corr | 1.9706 | 2.074 |
| block_shuffle | 252 | paired_m39_corr_d0.2 | 2.2143 | 2.074 |
| block_shuffle | 252 | scaled_m39 | 1.6667 | 2.074 |
| block_shuffle | 252 | scaled_m39_corr | 2.0000 | 2.074 |
| block_shuffle | 252 | paired_m168 | 1.9118 | 2.308 |
| block_shuffle | 252 | paired_m168_d0.2 | 2.1429 | 2.308 |
| block_shuffle | 252 | paired_m168_corr | 2.2857 | 2.308 |
| block_shuffle | 252 | paired_m168_corr_d0.2 | 2.6667 | 2.308 |
| block_shuffle | 252 | scaled_m168 | 1.9375 | 2.308 |
| block_shuffle | 252 | scaled_m168_corr | 2.3571 | 2.308 |
| block_shuffle | 504 | today | none up to 3.0 | - |
| block_shuffle | 504 | paired_m1 | 0.7727 | 0.997 |
| block_shuffle | 504 | paired_m1_d0.2 | 0.8750 | 0.997 |
| block_shuffle | 504 | paired_m1_corr | 0.9286 | 0.997 |
| block_shuffle | 504 | paired_m1_corr_d0.2 | 1.1111 | 0.997 |
| block_shuffle | 504 | scaled_m1 | 0.7727 | 0.997 |
| block_shuffle | 504 | scaled_m1_corr | 0.9286 | 0.997 |
| block_shuffle | 504 | paired_m7 | 0.9615 | 1.324 |
| block_shuffle | 504 | paired_m7_d0.2 | 1.2000 | 1.324 |
| block_shuffle | 504 | paired_m7_corr | 1.2931 | 1.324 |
| block_shuffle | 504 | paired_m7_corr_d0.2 | 1.4286 | 1.324 |
| block_shuffle | 504 | scaled_m7 | 0.9643 | 1.324 |
| block_shuffle | 504 | scaled_m7_corr | 1.2931 | 1.324 |
| block_shuffle | 504 | paired_m39 | 1.2105 | 1.555 |
| block_shuffle | 504 | paired_m39_d0.2 | 1.4000 | 1.555 |
| block_shuffle | 504 | paired_m39_corr | 1.5000 | 1.555 |
| block_shuffle | 504 | paired_m39_corr_d0.2 | 1.7000 | 1.555 |
| block_shuffle | 504 | scaled_m39 | 1.1944 | 1.555 |
| block_shuffle | 504 | scaled_m39_corr | 1.4815 | 1.555 |
| block_shuffle | 504 | paired_m168 | 1.4074 | 1.727 |
| block_shuffle | 504 | paired_m168_d0.2 | 1.5667 | 1.727 |
| block_shuffle | 504 | paired_m168_corr | 1.7250 | 1.727 |
| block_shuffle | 504 | paired_m168_corr_d0.2 | 1.8750 | 1.727 |
| block_shuffle | 504 | scaled_m168 | 1.4038 | 1.727 |
| block_shuffle | 504 | scaled_m168_corr | 1.7143 | 1.727 |

### Where spec 21's edges fall (count of readings below the smallest lead)

2% a year (median Sharpe lead 0.12) is below the smallest lead with 80% power in 100 of 100 readings; 5% a year (median Sharpe lead 0.29) is below the smallest lead with 80% power in 100 of 100 readings; 10% a year (median Sharpe lead 0.59) is below the smallest lead with 80% power in 100 of 100 readings. A reading is a recipe, horizon and bar; the edge's Sharpe is its return over the challenger's yearly sd.

2% a year (median Sharpe lead 0.13) is below the smallest lead with 80% power in 100 of 100 readings; 5% a year (median Sharpe lead 0.32) is below the smallest lead with 80% power in 100 of 100 readings; 10% a year (median Sharpe lead 0.65) is below the smallest lead with 80% power in 100 of 100 readings. A reading is a recipe, horizon and bar; the edge's Sharpe is its return over the challenger's yearly sd.

no lead sweep or no edge cell was run, so no edge is compared with the smallest lead seen

### Worse rule (0.2 Sharpe below its no-edge self) against a clone

| recipe | H | bar | worse | clone | ratio |
|---|---|---|---|---|---|
| grw | 60 | today | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m1 | 0.000 | 0.010 | 0.000 |
| grw | 60 | paired_m1_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m1_corr | 0.000 | 0.010 | 0.000 |
| grw | 60 | paired_m1_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | scaled_m1 | 0.000 | 0.010 | 0.000 |
| grw | 60 | scaled_m1_corr | 0.000 | 0.010 | 0.000 |
| grw | 60 | paired_m7 | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m7_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m7_corr | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m7_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | scaled_m7 | 0.000 | 0.000 | n/a |
| grw | 60 | scaled_m7_corr | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m39 | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m39_corr | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | scaled_m39 | 0.000 | 0.000 | n/a |
| grw | 60 | scaled_m39_corr | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m168 | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m168_corr | 0.000 | 0.000 | n/a |
| grw | 60 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 60 | scaled_m168 | 0.000 | 0.000 | n/a |
| grw | 60 | scaled_m168_corr | 0.000 | 0.000 | n/a |
| grw | 126 | today | 0.020 | 0.040 | 0.500 |
| grw | 126 | paired_m1 | 0.000 | 0.030 | 0.000 |
| grw | 126 | paired_m1_d0.2 | 0.000 | 0.020 | 0.000 |
| grw | 126 | paired_m1_corr | 0.000 | 0.010 | 0.000 |
| grw | 126 | paired_m1_corr_d0.2 | 0.000 | 0.010 | 0.000 |
| grw | 126 | scaled_m1 | 0.000 | 0.030 | 0.000 |
| grw | 126 | scaled_m1_corr | 0.000 | 0.010 | 0.000 |
| grw | 126 | paired_m7 | 0.000 | 0.010 | 0.000 |
| grw | 126 | paired_m7_d0.2 | 0.000 | 0.000 | n/a |
| grw | 126 | paired_m7_corr | 0.000 | 0.010 | 0.000 |
| grw | 126 | paired_m7_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 126 | scaled_m7 | 0.000 | 0.010 | 0.000 |
| grw | 126 | scaled_m7_corr | 0.000 | 0.010 | 0.000 |
| grw | 126 | paired_m39 | 0.000 | 0.010 | 0.000 |
| grw | 126 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| grw | 126 | paired_m39_corr | 0.000 | 0.000 | n/a |
| grw | 126 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 126 | scaled_m39 | 0.000 | 0.010 | 0.000 |
| grw | 126 | scaled_m39_corr | 0.000 | 0.000 | n/a |
| grw | 126 | paired_m168 | 0.000 | 0.000 | n/a |
| grw | 126 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| grw | 126 | paired_m168_corr | 0.000 | 0.000 | n/a |
| grw | 126 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 126 | scaled_m168 | 0.000 | 0.000 | n/a |
| grw | 126 | scaled_m168_corr | 0.000 | 0.000 | n/a |
| grw | 252 | today | 0.070 | 0.110 | 0.636 |
| grw | 252 | paired_m1 | 0.000 | 0.060 | 0.000 |
| grw | 252 | paired_m1_d0.2 | 0.000 | 0.030 | 0.000 |
| grw | 252 | paired_m1_corr | 0.000 | 0.030 | 0.000 |
| grw | 252 | paired_m1_corr_d0.2 | 0.000 | 0.010 | 0.000 |
| grw | 252 | scaled_m1 | 0.000 | 0.060 | 0.000 |
| grw | 252 | scaled_m1_corr | 0.000 | 0.030 | 0.000 |
| grw | 252 | paired_m7 | 0.000 | 0.010 | 0.000 |
| grw | 252 | paired_m7_d0.2 | 0.000 | 0.010 | 0.000 |
| grw | 252 | paired_m7_corr | 0.000 | 0.010 | 0.000 |
| grw | 252 | paired_m7_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 252 | scaled_m7 | 0.000 | 0.010 | 0.000 |
| grw | 252 | scaled_m7_corr | 0.000 | 0.010 | 0.000 |
| grw | 252 | paired_m39 | 0.000 | 0.010 | 0.000 |
| grw | 252 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| grw | 252 | paired_m39_corr | 0.000 | 0.000 | n/a |
| grw | 252 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 252 | scaled_m39 | 0.000 | 0.010 | 0.000 |
| grw | 252 | scaled_m39_corr | 0.000 | 0.000 | n/a |
| grw | 252 | paired_m168 | 0.000 | 0.000 | n/a |
| grw | 252 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| grw | 252 | paired_m168_corr | 0.000 | 0.000 | n/a |
| grw | 252 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 252 | scaled_m168 | 0.000 | 0.000 | n/a |
| grw | 252 | scaled_m168_corr | 0.000 | 0.000 | n/a |
| grw | 504 | today | 0.070 | 0.130 | 0.538 |
| grw | 504 | paired_m1 | 0.000 | 0.080 | 0.000 |
| grw | 504 | paired_m1_d0.2 | 0.000 | 0.050 | 0.000 |
| grw | 504 | paired_m1_corr | 0.000 | 0.030 | 0.000 |
| grw | 504 | paired_m1_corr_d0.2 | 0.000 | 0.010 | 0.000 |
| grw | 504 | scaled_m1 | 0.000 | 0.080 | 0.000 |
| grw | 504 | scaled_m1_corr | 0.000 | 0.030 | 0.000 |
| grw | 504 | paired_m7 | 0.000 | 0.030 | 0.000 |
| grw | 504 | paired_m7_d0.2 | 0.000 | 0.010 | 0.000 |
| grw | 504 | paired_m7_corr | 0.000 | 0.010 | 0.000 |
| grw | 504 | paired_m7_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 504 | scaled_m7 | 0.000 | 0.030 | 0.000 |
| grw | 504 | scaled_m7_corr | 0.000 | 0.010 | 0.000 |
| grw | 504 | paired_m39 | 0.000 | 0.010 | 0.000 |
| grw | 504 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| grw | 504 | paired_m39_corr | 0.000 | 0.000 | n/a |
| grw | 504 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 504 | scaled_m39 | 0.000 | 0.010 | 0.000 |
| grw | 504 | scaled_m39_corr | 0.000 | 0.000 | n/a |
| grw | 504 | paired_m168 | 0.000 | 0.000 | n/a |
| grw | 504 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| grw | 504 | paired_m168_corr | 0.000 | 0.000 | n/a |
| grw | 504 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| grw | 504 | scaled_m168 | 0.000 | 0.000 | n/a |
| grw | 504 | scaled_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | today | 0.000 | 0.010 | 0.000 |
| block_shuffle | 60 | paired_m1 | 0.000 | 0.030 | 0.000 |
| block_shuffle | 60 | paired_m1_d0.2 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 60 | paired_m1_corr | 0.000 | 0.030 | 0.000 |
| block_shuffle | 60 | paired_m1_corr_d0.2 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 60 | scaled_m1 | 0.000 | 0.030 | 0.000 |
| block_shuffle | 60 | scaled_m1_corr | 0.000 | 0.030 | 0.000 |
| block_shuffle | 60 | paired_m7 | 0.000 | 0.010 | 0.000 |
| block_shuffle | 60 | paired_m7_d0.2 | 0.000 | 0.010 | 0.000 |
| block_shuffle | 60 | paired_m7_corr | 0.000 | 0.010 | 0.000 |
| block_shuffle | 60 | paired_m7_corr_d0.2 | 0.000 | 0.010 | 0.000 |
| block_shuffle | 60 | scaled_m7 | 0.000 | 0.010 | 0.000 |
| block_shuffle | 60 | scaled_m7_corr | 0.000 | 0.010 | 0.000 |
| block_shuffle | 60 | paired_m39 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | paired_m39_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | scaled_m39 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | scaled_m39_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | paired_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | paired_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | scaled_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 60 | scaled_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | today | 0.000 | 0.030 | 0.000 |
| block_shuffle | 126 | paired_m1 | 0.000 | 0.050 | 0.000 |
| block_shuffle | 126 | paired_m1_d0.2 | 0.000 | 0.030 | 0.000 |
| block_shuffle | 126 | paired_m1_corr | 0.000 | 0.040 | 0.000 |
| block_shuffle | 126 | paired_m1_corr_d0.2 | 0.000 | 0.030 | 0.000 |
| block_shuffle | 126 | scaled_m1 | 0.000 | 0.050 | 0.000 |
| block_shuffle | 126 | scaled_m1_corr | 0.000 | 0.040 | 0.000 |
| block_shuffle | 126 | paired_m7 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 126 | paired_m7_d0.2 | 0.000 | 0.010 | 0.000 |
| block_shuffle | 126 | paired_m7_corr | 0.000 | 0.010 | 0.000 |
| block_shuffle | 126 | paired_m7_corr_d0.2 | 0.010 | 0.010 | 1.000 |
| block_shuffle | 126 | scaled_m7 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 126 | scaled_m7_corr | 0.000 | 0.010 | 0.000 |
| block_shuffle | 126 | paired_m39 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | paired_m39_corr | 0.000 | 0.010 | 0.000 |
| block_shuffle | 126 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | scaled_m39 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | scaled_m39_corr | 0.000 | 0.010 | 0.000 |
| block_shuffle | 126 | paired_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | paired_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | scaled_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 126 | scaled_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | today | 0.000 | 0.060 | 0.000 |
| block_shuffle | 252 | paired_m1 | 0.020 | 0.090 | 0.222 |
| block_shuffle | 252 | paired_m1_d0.2 | 0.010 | 0.060 | 0.167 |
| block_shuffle | 252 | paired_m1_corr | 0.000 | 0.050 | 0.000 |
| block_shuffle | 252 | paired_m1_corr_d0.2 | 0.010 | 0.020 | 0.500 |
| block_shuffle | 252 | scaled_m1 | 0.020 | 0.090 | 0.222 |
| block_shuffle | 252 | scaled_m1_corr | 0.000 | 0.050 | 0.000 |
| block_shuffle | 252 | paired_m7 | 0.000 | 0.040 | 0.000 |
| block_shuffle | 252 | paired_m7_d0.2 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 252 | paired_m7_corr | 0.000 | 0.020 | 0.000 |
| block_shuffle | 252 | paired_m7_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | scaled_m7 | 0.000 | 0.040 | 0.000 |
| block_shuffle | 252 | scaled_m7_corr | 0.000 | 0.020 | 0.000 |
| block_shuffle | 252 | paired_m39 | 0.000 | 0.010 | 0.000 |
| block_shuffle | 252 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | paired_m39_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | scaled_m39 | 0.000 | 0.010 | 0.000 |
| block_shuffle | 252 | scaled_m39_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | paired_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | paired_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | scaled_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 252 | scaled_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | today | 0.030 | 0.130 | 0.231 |
| block_shuffle | 504 | paired_m1 | 0.030 | 0.140 | 0.214 |
| block_shuffle | 504 | paired_m1_d0.2 | 0.010 | 0.080 | 0.125 |
| block_shuffle | 504 | paired_m1_corr | 0.000 | 0.050 | 0.000 |
| block_shuffle | 504 | paired_m1_corr_d0.2 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 504 | scaled_m1 | 0.030 | 0.140 | 0.214 |
| block_shuffle | 504 | scaled_m1_corr | 0.000 | 0.050 | 0.000 |
| block_shuffle | 504 | paired_m7 | 0.000 | 0.050 | 0.000 |
| block_shuffle | 504 | paired_m7_d0.2 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 504 | paired_m7_corr | 0.000 | 0.020 | 0.000 |
| block_shuffle | 504 | paired_m7_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | scaled_m7 | 0.000 | 0.050 | 0.000 |
| block_shuffle | 504 | scaled_m7_corr | 0.000 | 0.020 | 0.000 |
| block_shuffle | 504 | paired_m39 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 504 | paired_m39_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | paired_m39_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | paired_m39_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | scaled_m39 | 0.000 | 0.020 | 0.000 |
| block_shuffle | 504 | scaled_m39_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | paired_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | paired_m168_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | paired_m168_corr | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | paired_m168_corr_d0.2 | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | scaled_m168 | 0.000 | 0.000 | n/a |
| block_shuffle | 504 | scaled_m168_corr | 0.000 | 0.000 | n/a |

### Boundary size check (Gaussian walks)

| H | m | alpha | walks | crossed | share | tolerance | within | seed |
|---|---|---|---|---|---|---|---|---|
| 60 | 1 | 0.05 | 200000 | 9919 | 0.049595 | 0.0019493588689617927 | True | 4837026079641430798 |
| 60 | 7 | 0.0071428571428571435 | 200000 | 1451 | 0.007255 | 0.0007532243615122325 | True | 4837026079641430798 |
| 60 | 39 | 0.001282051282051282 | 200000 | 263 | 0.001315 | 0.0003200509492642036 | True | 4837026079641430798 |
| 60 | 168 | 0.00029761904761904765 | 200000 | 61 | 0.000305 | 0.0001542803864453397 | True | 4837026079641430798 |
| 126 | 1 | 0.05 | 200000 | 10284 | 0.05142 | 0.0019493588689617927 | True | 18431940496959822271 |
| 126 | 7 | 0.0071428571428571435 | 200000 | 1419 | 0.007095 | 0.0007532243615122325 | True | 18431940496959822271 |
| 126 | 39 | 0.001282051282051282 | 200000 | 267 | 0.001335 | 0.0003200509492642036 | True | 18431940496959822271 |
| 126 | 168 | 0.00029761904761904765 | 200000 | 55 | 0.000275 | 0.0001542803864453397 | True | 18431940496959822271 |
| 252 | 1 | 0.05 | 200000 | 10068 | 0.05034 | 0.0019493588689617927 | True | 17382781497449456071 |
| 252 | 7 | 0.0071428571428571435 | 200000 | 1351 | 0.006755 | 0.0007532243615122325 | True | 17382781497449456071 |
| 252 | 39 | 0.001282051282051282 | 200000 | 250 | 0.00125 | 0.0003200509492642036 | True | 17382781497449456071 |
| 252 | 168 | 0.00029761904761904765 | 200000 | 57 | 0.000285 | 0.0001542803864453397 | True | 17382781497449456071 |
| 504 | 1 | 0.05 | 200000 | 10072 | 0.05036 | 0.0019493588689617927 | True | 12810192501942273856 |
| 504 | 7 | 0.0071428571428571435 | 200000 | 1465 | 0.007325 | 0.0007532243615122325 | True | 12810192501942273856 |
| 504 | 39 | 0.001282051282051282 | 200000 | 275 | 0.001375 | 0.0003200509492642036 | True | 12810192501942273856 |
| 504 | 168 | 0.00029761904761904765 | 200000 | 69 | 0.000345 | 0.0001542803864453397 | True | 12810192501942273856 |

### The absolute check (m = K = 7, corrected, d = 0, point estimate at most 0.075)

| statistic | grw/60 | grw/126 | grw/252 | grw/504 | block_shuffle/60 | block_shuffle/126 | block_shuffle/252 | block_shuffle/504 | passes |
|---|---|---|---|---|---|---|---|---|---|
| memmel | 0.042 | 0.032 | 0.038 | 0.055 | 0.045 | 0.035 | 0.047 | 0.060 | True |
| scaled_difference | 0.038 | 0.032 | 0.038 | 0.055 | 0.045 | 0.035 | 0.047 | 0.062 | True |

Picked default: **memmel**

### Autocorrelations (lags 1 to 21)

Tuning window: `{"band": 0.04138485468208765, "last_date": "2024-12-02", "n": 2243, "qqq": [-0.12553212507999675, 0.035458069426589384, -0.0211894490438566, -0.022066665124625177, 0.020296827705583307, -0.07342380806468829, 0.10214169456328104, -0.12516103356506006, 0.12156154441033436, -0.05920064334221568, 0.022280833163113394, 0.0068549792081224635, -0.03468382234530276, 0.02924265646567543, -0.08082667655622892, 0.04538407703473399, -0.03560906653223918, 0.06345615266144981, -0.00874448415872085, -0.017141580411112748, 0.04031517848100589], "qqq_outside_band": [1, 6, 7, 8, 9, 10, 15, 16, 18], "spy": [-0.11999120372592707, 0.08371107624469327, -0.01829538838564551, -0.05218402798626172, 0.04238948056761049, -0.12313310029631451, 0.14731005755845986, -0.11806316333676861, 0.1312664358102986, -0.05306626713504733, 0.01783371384051884, 0.007710143333343071, -0.07446264388455354, 0.05515656005411046, -0.09360934641016992, 0.05123703807143251, -0.017212003050597648, 0.02608581841683794, -0.003426579548872927, -0.01927956678319057, 0.03581292457216479], "spy_outside_band": [1, 2, 4, 5, 6, 7, 8, 9, 10, 13, 14, 15, 16]}`

Rule differences, block_shuffle (100 paths, 700 series, band 0.087): median lag 1-21: -0.058, -0.014, -0.017, -0.027, 0.009, 0.004, 0.018, -0.035, 0.024, -0.003, 0.012, 0.013, -0.006, 0.004, -0.020, 0.003, -0.001, 0.001, -0.000, -0.009, 0.001

Rule differences, grw_ar1 (100 paths, 700 series, band 0.087): median lag 1-21: 0.098, 0.005, 0.006, -0.000, 0.003, -0.001, -0.001, -0.002, -0.002, 0.007, -0.001, -0.003, -0.001, -0.005, 0.002, -0.007, -0.005, -0.002, -0.000, 0.001, -0.004

### Bootstrap check (m = K, d = 0, looks every 20 sessions)

| recipe | H | paths | bootstrap | bootstrap_corr | paired_m7_looks | paired_m7_looks_corr | block length (n, min, median, max) |
|---|---|---|---|---|---|---|---|
| grw | 60 | 100 | 0.080 (0.041-0.150) | 0.080 (0.041-0.150) | 0.030 (0.010-0.085) | 0.030 (0.010-0.085) | 1270, 1, 2.0, 19 |
| grw | 126 | 100 | 0.160 (0.101-0.244) | 0.060 (0.028-0.125) | 0.110 (0.063-0.186) | 0.060 (0.028-0.125) | 6533, 1, 2, 41 |
| grw | 252 | 100 | 0.190 (0.125-0.278) | 0.090 (0.048-0.162) | 0.150 (0.093-0.233) | 0.090 (0.048-0.162) | 14797, 1, 2, 83 |
| grw | 504 | 100 | 0.210 (0.142-0.300) | 0.080 (0.041-0.150) | 0.180 (0.117-0.267) | 0.080 (0.041-0.150) | 32875, 1, 2, 159 |
| block_shuffle | 60 | 100 | 0.100 (0.055-0.174) | 0.100 (0.055-0.174) | 0.070 (0.034-0.137) | 0.070 (0.034-0.137) | 1216, 1, 2.0, 19 |
| block_shuffle | 126 | 100 | 0.170 (0.109-0.255) | 0.080 (0.041-0.150) | 0.100 (0.055-0.174) | 0.040 (0.016-0.098) | 6382, 1, 3.0, 41 |
| block_shuffle | 252 | 100 | 0.210 (0.142-0.300) | 0.040 (0.016-0.098) | 0.120 (0.070-0.198) | 0.030 (0.010-0.085) | 14615, 1, 3, 73 |
| block_shuffle | 504 | 100 | 0.290 (0.210-0.385) | 0.080 (0.041-0.150) | 0.190 (0.125-0.278) | 0.060 (0.028-0.125) | 32693, 1, 3, 98 |
| grw_ar1 | 60 | 100 | 0.060 (0.028-0.125) | 0.060 (0.028-0.125) | 0.060 (0.028-0.125) | 0.060 (0.028-0.125) | 1212, 1, 2.0, 19 |
| grw_ar1 | 126 | 100 | 0.140 (0.085-0.221) | 0.070 (0.034-0.137) | 0.120 (0.070-0.198) | 0.070 (0.034-0.137) | 6384, 1, 2.0, 33 |
| grw_ar1 | 252 | 100 | 0.190 (0.125-0.278) | 0.070 (0.034-0.137) | 0.200 (0.133-0.289) | 0.100 (0.055-0.174) | 14648, 1, 3.0, 83 |
| grw_ar1 | 504 | 100 | 0.270 (0.193-0.364) | 0.080 (0.041-0.150) | 0.270 (0.193-0.364) | 0.080 (0.041-0.150) | 32827, 1, 3, 126 |
