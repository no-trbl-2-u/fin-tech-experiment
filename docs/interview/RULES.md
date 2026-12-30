# Interview rules: how to ask the owner questions

Status: adopted 2026-12-02. This is the repo copy, kept so cloud sessions have it. The owner's global copy is `~/.claude/interview-rules.md`; keep the two in step.

These rules are general. Nothing here is about finance. The evidence behind each rule, and how strong it is, is in `research/interview-method.md`.

## 1. Before asking

1. **Sort the questions by type.** Each type is asked differently (section 3).
   - Decision: the owner chooses between options.
   - Discovery: the owner tells you something only they know (goals, history, limits).
   - Comprehension check: you confirm the owner understood something.
2. **Tag every decision as reversible or hard to reverse.** Spend the deliberation on the hard-to-reverse ones. Settle reversible ones quickly and say they can be changed later.
3. **Order the questions so earlier answers narrow later ones.** Constraints first (time, money, what is allowed), preferences after.
4. **Teach before asking.** Open each bundle with a few plain lines defining every term the questions use. Add each new term to the glossary.

## 2. Bundling and the dialog

5. **Use the question dialog for every question, of every type.** Never list questions in chat for the owner to answer in prose. One bundle is 1 to 4 related questions. The most decisive question goes first.
6. **One idea per question.** Split anything joined by "and". Keep the question to about 20 words.
7. **Each question must stand on its own.** The owner may see only the dialog, so name the thing being decided in the question itself.
8. **Give 2 to 4 options, each with a trade-off line of similar length and in the same units.** Say what each option costs as well as what it gains. Use absolute amounts beside any percentage.
9. **Offer "Not sure yet" on every question except a plain fact about the owner.** Put it last. It is never the default. A "Not sure yet" answer goes to the open-questions list with what would be needed to answer it. It is not a failure and is not asked again in the same round.
10. **Stop a round at about three bundles.** If more remains, summarise and continue in a new round.

## 3. By question type

### Decisions

11. **Give a favourite, with the reason, a confidence level and what would change it.** A bare "recommended" tag is not enough. The favourite goes first in the option list with "(Recommended)" on its label, and the reason goes in its description.
12. **Give a favourite on the owner's own money, risk and values too** (owner, round 16, 2026-12-12; until then these got none). Same form as rule 11: the reason, a confidence level and what would change it. Lay the other options out in a logical order (smallest to largest, least to most risk). Every option still says what the evidence shows and what that answer would change in the project, so the owner is never choosing blind. A question that asks for a fact about the owner gets no favourite.
13. **For a hard-to-reverse decision, ask for the owner's first instinct in plain chat before showing the options.** A marked favourite pulls answers toward it; asking first keeps the owner's own view on the record.
14. **Neutral wording.** No adjectives that praise or condemn an option. No "because" clauses that suggest the answer.

### Discovery

15. **Use the dialog here too.** Offer the common answers as options, each saying what that answer would change in the project. The owner can always type their own answer. Follow up in chat only to pin down a detail of an answer already given.
16. **Ask about what the owner has done, not what they would do.** "What did you do the last time X happened?" beats "Would you do Y?". People predict their own behaviour poorly.
17. **Make amounts concrete.** Ask for a number in dollars or hours, in the owner's words, before offering ranges.
18. **Ask "why" until you reach a goal, then stop.** The aim is to separate what the owner wants from the first solution they thought of.

### Comprehension checks

19. **Ask the owner to say the consequence back in their own words.** Never "Does that make sense?", which gets a yes either way.
20. **No favourite and no recommended tag on a comprehension check.** Present it as checking your explanation, not testing the owner.

## 4. Closing a round

21. **Play it back.** End every round with a short summary of what was decided, what is still open and what you assumed. The owner corrects it before anything is recorded.
22. **Record the same day.** Answers as given go in the round notes. Each settled decision becomes a proposed decision record, with the options considered, the downsides accepted and what would reopen it.
23. **Before committing to anything hard to reverse, run a pre-mortem.** "It is six months from now and this failed badly. What happened?" The owner lists reasons first, then you add yours. Turn the top two into early-warning signs and stop conditions.
24. **Set stop conditions before starting.** "Keep going unless X by date Y." Agreed in advance, because nobody judges this well mid-effort.

## 5. What not to do

- Do not ask the owner to choose between things they have not had explained.
- Do not ask a question whose answer is already in the repo or can be looked up.
- Do not re-ask a settled decision. Reopen it only with new facts, and say what changed.
- Do not treat silence, a closed dialog or "sounds good" to a summary as approval of a specific decision.
- Do not fill an unanswered question with a default and move on. Park it.

## Feedback

- 2026-12-02, round 1: no rule says what to do when a comprehension check is answered wrongly. What worked: a visual explainer, then a simpler re-ask with concrete dollar amounts in the options.
- 2026-12-02, round 1: the owner answered a cost question in Claude usage, not dollars. Offer usage as a unit when asking about AI costs.
- 2026-12-04, round 4: the owner asked that every question say whether its value would make a good dashboard knob. Add "Knob? yes/no, why" to each question from now on.
- 2026-12-06, round 5: the owner asked for a visual explainer of the questions (few words, one picture each) and then to go through them one at a time. Worth offering by default when a round has unfamiliar terms.
- 2026-12-08, round 6: a dialog closed unanswered when the session restarted. No rule covers it. What worked: record nothing, say so, and ask the same bundle again unchanged.
- 2026-12-08, round 6: two figures Claude gave before asking were wrong (3 attempts for 6; a loop time that holds only in winter). What worked: state the correction in chat and ask the affected question again in the play-back bundle before recording. Check each figure in an option against the repo before it is shown.
- 2026-12-08, round 6: the round 4 knob line was left off every question. Keep a checklist of the Feedback rules and run it before each bundle.
- 2026-12-12, round 15: the owner's standing preference asks for a recommendation on every question; rule 12 asks for none on money. Round 13 followed the preference; round 15 followed rule 12 and said so before the first bundle. The dialog that opened the round still marked a favourite on a money question, and the owner chose against it. The two need one rule.
- 2026-12-12, round 15: the owner typed their own rule into a dialog and asked "does that make sense?". What worked: a two-row table in chat with one dollar example for each reading, then the readings as options in the next bundle.
- 2026-12-12, round 15: rule 13 (first instinct in plain chat) and rule 5 (the dialog for every question) pull apart. Here the owner had stated the instinct unprompted, so no chat question was needed.
- 2026-12-12, round 15: the play-back and the pre-mortem made a fourth dialog, past rule 10's "about three". The stop conditions of rule 23 were parked (Q-R15-2), not asked.
- 2026-12-12, round 16: the owner settled the round 15 conflict: a marked favourite, with evidence, on money questions too. Rule 12 is rewritten above. The owner's global copy (`~/.claude/interview-rules.md`) cannot be reached from a cloud session and is now out of step.
- 2026-12-12, round 16: every option carried a number from a simulation run for the round. What worked: run the numbers for each option before the dialog, so the trade-off lines are in the same units. The numbers shown were not rebuilt by a second agent before the dialog; say so in the notes.
- 2026-12-17, round 19: two sessions ran a round on the same day and both called it round 18. No rule says how a round takes its number. What worked: the second to open a pull request renumbered its file and said so in its first line. Check the open pull requests for a round file before naming a round.
- 2026-12-17, round 19: the owner gave a steer for the favourites before the round ("medium-high risk and most money remaining invested"). What worked: set every favourite by it, say so in the notes, and keep the lower and higher options beside it with the same numbers. One phrase of the steer had two readings; the reading taken went into the option it affected.
- 2026-12-17, round 19: the dialog takes four options, so with "Not sure yet" last a question has room for three. Plan the option ladder for three.
- 2026-12-17, round 19: prices for the options were read live from the broker's free feed just before the dialogs, and two of them disagreed by more than the thing was worth. Show such a figure with its source and time, and say in the notes when a reading is a feed error.
- 2026-12-30, round 20: an option ("Also passed-over winners") was shown without the plan line it ran into (plan 40: a hypothetical result feeds no gate, rule or count). What worked: say it in chat, then ask what the option means and confirm the limit in the play-back bundle. Check each option against the binding documents before it is shown, not only its figures.
