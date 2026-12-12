# Packet buyer follow-up survey (DRAFT: nothing is sent without Will's yes)

Who gets it: each real (non-test) packet buyer, once, about two weeks after the filing deadline for their state
(the `survey_due` column of the private outcomes table). A second short note can go after the board's decision
(Ohio boards usually decide in the summer).

| State | Last day to file (tax year 2026) | Survey goes out |
|---|---|---|
| Ohio (Board of Revision) | March 31, 2027 | April 14, 2027 |
| Massachusetts (abatement, quarterly-billing towns) | February 1, 2027 | February 15, 2027 |

Answers are kept one file per purchase in the private bucket (`activity/outcomes/answers/<session_id>.json`)
and land in `activity/outcomes.parquet` on the next daily run. Nothing is filled in from guesses: a question
left unanswered stays blank.

## Email

Subject: Did your property tax appeal go anywhere?

Hi,

You bought an appeal packet from Fair Assessment Check for your home. The filing deadline has passed, and we'd
love to know how it went. Reply with the letter or number for each question. It takes a minute, and you can
skip any question.

1. Did you file your appeal?
   a) Yes  b) No, not this year  c) Not yet, still planning to
2. If you filed, how far has it gone?
   a) Filed, waiting for a hearing  b) Had a hearing, waiting for a decision  c) Got a decision  d) Settled before a hearing
3. If you got a decision, what happened to your home's value?
   a) Lowered  b) Stayed the same  c) Raised
4. Your home's value before, and after the decision (from your notice), if you have them:
   Before: ________  After: ________
5. If your value was lowered, about how much will your yearly tax bill drop? $________
6. Anything we should change about the packet?

Thanks. Your answers stay private and help us make the packet better. We'll never share them with your county.

Fair Assessment Check
Not an appraisal, not legal advice, not affiliated with any county.

## How answers map to the table

| Question | Column |
|---|---|
| 1 | `filed` (yes / no / planning) |
| 2 | `step_reached` (filed / hearing held / decided / settled) |
| 3 | `result` (lowered / unchanged / raised) |
| 4 | `value_before`, `value_after` |
| 5 | `tax_saved_dollars` (the buyer's own figure) |
| 6 | `comment` |
| reply date | `answered_at`, `answer_source` = "email reply" |
