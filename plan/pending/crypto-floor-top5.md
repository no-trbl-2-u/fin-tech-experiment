---
date: 2026-12-11
---

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
(`docs/interview/round-11.md`, recorded as ADR-0053, Proposed):
~~~
~~~ new
(`docs/interview/round-11-crypto.md`, recorded as ADR-0054, Proposed):
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
that pot is $2,000. ADR-0053 item 1 puts the past-data test
~~~
~~~ new
that pot is $2,000. ADR-0054 item 1 puts the past-data test
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
1. **The owner's answers** (round 11, ADR-0053): past data first;
~~~
~~~ new
1. **The owner's answers** (round 11, ADR-0054): past data first;
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
   (ADR-0053 item 1, ADR-0048 item 2). The result of this test does
~~~
~~~ new
   (ADR-0054 item 1, ADR-0048 item 2). The result of this test does
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
- its median daily dollar volume (close x volume, summed over the
  day's bars) over those 30 days is at least $250,000, a light floor
  next to the pot's $500 position (Alpaca's own venue may report
  less volume than the whole market, so the floor stays low);
- at least 95% of the 8,640 five-minute slots of those 30 days have
  a bar (a gap fills nothing, so a coin that trades in bursts cannot
  honour a stop).
~~~
~~~ new
- at least 95% of the 8,640 five-minute slots of those 30 days have
  a bar (a gap fills nothing, so a coin that trades in bursts cannot
  honour a stop);
- of the coins that pass both and traded at all, the 5 with the
  largest median daily dollar volume (close x volume, summed over
  the day's bars) over those 30 days are eligible that day
  (D?cdt-top5: the owner's answer of 2026-12-11, after the dry run
  found no coin over the first floor of $250,000 on Alpaca's own
  venue; set from volumes only, before any return of the rule).
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
- Accept ADR-0053 (Proposed). Nothing here sends an order, so the
~~~
~~~ new
- Accept ADR-0054 (Proposed). Nothing here sends an order, so the
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
  (ADR-0053 consequences). All wait on the result and the owner.
~~~
~~~ new
  (ADR-0054 consequences). All wait on the result and the owner.
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
  30 prior days, median dollar volume of $250,000 or more, 95% of
  slots present; a test that a bar of the day itself, or later,
~~~
~~~ new
  30 prior days, 95% of slots present, then the 5 coins with the
  largest median dollar volume; a test that a bar of the day itself, or later,
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
- `needs` lists only chunks of this spec. ADR-0053 is Proposed; no
~~~
~~~ new
- `needs` lists only chunks of this spec. ADR-0054 is Proposed; no
~~~

## Decisions
- **D?cdt-top5** · 2026-12-11 · (owner) Replaces D?cdt-universe's $250,000 floor: each UTC day the eligible coins are, of those with 30 prior days and 95% slot coverage and any volume, the 5 with the largest median daily dollar volume over those 30 days, in that order for sizing. Warm-up, coverage and the stop at a median under 3 a day are unchanged. *Why:* the owner's answer ("Top 5 by volume each day"); on Alpaca's venue $250,000 left 0 coins, $100,000 left 2. *Would change it:* the owner choosing a dollar floor or another count.
- **D?adr-0054** · 2026-12-11 · (proposed) The crypto ADR moves from 0053 to 0054 and its round is restored as `docs/interview/round-11-crypto.md`; the Accepted stock-pot ADR keeps 0053 and `docs/interview/round-11.md`. *Why:* two ADRs held 0053; an Accepted ADR is never edited, a Proposed one may be. Confidence 80. Queue as `[needs-user-call]`.
