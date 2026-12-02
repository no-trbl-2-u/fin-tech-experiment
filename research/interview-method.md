# Interview method: research notes (2026-12-02)

Reference material only (ADR-0001). Four Haiku agents, one lane each. Most findings come from search snippets and abstracts, not full-text reads, so wording is paraphrase. Strength: strong = standard or study, medium = respected practitioner, weak = opinion.

## Findings the rules rest on

| Finding | Rule | Strength | Source |
|---|---|---|---|
| Leading wording and "because" clauses make people echo the interviewer | 14 | strong | https://nngroup.com/articles/leading-questions/ ; https://www.pewresearch.org/writing-survey-questions/ |
| One idea per question; compound questions cannot be answered honestly | 6 | medium | https://www.nngroup.com/articles/interview-questions-mistakes/ |
| People predict their own future behaviour poorly; ask about real past events | 16 | medium | https://www.nngroup.com/articles/interview-questions-mistakes/ ; https://scholar.harvard.edu/sites/scholar.harvard.edu/files/todd_rogers/files/vote_self_prediction.pdf |
| Visual lists show primacy: the first plausible option gets picked more | 11, 12, 13 | strong | https://web.stanford.edu/dept/communication/faculty/krosnick/docs/2007/2007%20Response%20Order%20Effects%20in%20Dichotomous%20Categorical%20Questions.pdf |
| Defaults and "recommended" labels shift choices; size varies by context | 11, 13 | medium | https://pubmed.ncbi.nlm.nih.gov/15614141/ ; https://www.cambridge.org/core/product/48A391D40E7A5A54347BFDC757240F46 |
| Anchoring: people adjust too little from a first number or suggestion | 13, 17 | strong | https://pubmed.ncbi.nlm.nih.gov/17835457/ |
| Framing: the same outcome worded as gain or loss moved choice from 72% to 22% | 8 | strong | https://pubmed.ncbi.nlm.nih.gov/7455683/ |
| Offering "don't know" raises its use by 5 to 30 points; whether it hides real opinions is contested | 9 | medium | https://sk.sagepub.com/ency/edvol/embed/survey/chpt/dont-knows-dks |
| Teach-back: ask for a restatement, never "does that make sense?" | 19 | medium | https://www.ahrq.gov/teamstepps-program/curriculum/communication/tools/teachback.html |
| Novice analysts commonly end without a summary; playback catches misses | 21 | medium | https://iris.cnr.it/bitstream/20.500.14243/386973/2/prod_411068-doc_146675.pdf |
| Shared glossary in the stakeholder's words | 4 | medium | https://par.nsf.gov/servlets/purl/10105610 |
| Laddering: ask why until a goal is reached; "five whys" depth is arbitrary | 18 | weak to medium | https://en.wikipedia.org/wiki/Ladder_interview ; https://qualitysafety.bmj.com/content/qhc/early/2016/09/02/bmjqs-2016-005849.full.pdf |
| Pre-mortem (imagine it failed, list why) surfaces risks | 23 | medium | https://hbr.org/2007/09/performing-a-project-premortem |
| Kill criteria and tripwires set in advance counter escalation of commitment | 24 | medium | https://knowledge.wharton.upenn.edu/article/its-not-you-its-your-goals-knowing-when-to-quit/ ; https://heathbrothers.com/wp-content/uploads/2013/03/The_WRAP_Process_one_pager.pdf |
| Reversible and irreversible decisions deserve different amounts of process | 2 | medium | https://fortune.com/2017/05/11/jeff-bezos-shareholder-letter/ (secondary) |
| Decision records should list downsides and what would change the decision | 22 | medium | https://martinfowler.com/bliki/ArchitectureDecisionRecord.html |
| Plain language: about 20 words a sentence | 6 | strong (standard) | https://digital.gov/guides/plain-language/writing/clear-short |

## Financial discovery (feeds the fin-tech interview skill)

| Finding | Strength | Source |
|---|---|---|
| A client profile covers objectives, time horizon, liquidity needs, financial situation, experience, risk tolerance | strong | https://www.sec.gov/tm/standards-conduct-broker-dealers-and-investment-advisers ; https://www.finra.org/rules-guidance/rulebooks/finra-rules/2111 |
| Risk tolerance (willingness), capacity (ability to absorb loss) and perception are different and should be asked separately | medium | https://www.kitces.com/blog/separating-risk-tolerance-from-risk-capacity-just-because-you-can-afford-to-take-risk-doesnt-mean-you-should/ |
| Ask about time horizon before risk | medium | https://www.cfainstitute.org/-/media/documents/article/refresher-readings-free/rr-2018-l2v6r47.pdf |
| Self-reported tolerance predicts behaviour poorly; questionnaires blend constructs and are mostly validated by their own authors | medium | https://rpc.cfainstitute.org/research/foundation/2017/financial-risk-tolerance ; https://pmc.ncbi.nlm.nih.gov/articles/PMC6335455 |
| Non-experts often think a 50% gain offsets a 50% loss | medium | https://dlab.sauder.ubc.ca/sjdm/journal/16/16222/jdm16222.html |
| Regulators frame speculative money as money you could lose entirely | medium | https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins/crypto-asset-securities |

## Where the evidence is thin or disputed

- **A marked favourite.** No study found tests a "recommended" tag in a software dialog. Primacy and default effects suggest it pulls answers. The offsets in rules 11 to 13 are reasoned, not measured.
- **Choice overload.** A 50-study meta-analysis found an average effect near zero. "2 to 4 options" is the dialog's limit and a clarity preference, not an evidence-backed rule. Survey research favours 4 to 7 labelled points for rating scales, which is a different case.
- **Decision fatigue.** The well-known parole-judge result is disputed. "About three bundles a round" is a judgement call. No source gave a number of questions per sitting.
- **Not found:** how to group questions into rounds; techniques specific to interviewing non-experts beyond a glossary; handling "I don't know" answers; benchmarks or stop rules for play-money accounts.
- **Not read in full:** Klein's HBR article, BABOK, ISO/IEC/IEEE 29148, Nygard's ADR post, Dillman, Tourangeau, the Grable and Lytton item wording.
