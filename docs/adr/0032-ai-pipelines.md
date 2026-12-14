# 0032 — AI pipelines: the model suggests, a person decides

**Context.** Three jobs can run without anybody watching: a summary of a session from the
mentor's notes, a check of new review comments, and sorting of leads. The local model has 4
billion parameters and makes mistakes, so a mistake must not harm anyone.

**Decision.**
1. **One pattern for all three**: saving the record stages an outbox event in the same
   transaction, a Celery task on the `ai` queue asks the model for a small typed answer, and the
   result is written only if the text is still the one the model read. Edited texts have their
   own task, and a decision made by a person is never overwritten.
2. **Session notes** are private to the mentor. The AI drafts a summary and next steps, the
   mentor edits them and shares them. The mentee sees nothing before that. If the AI fails, the
   mentor writes the summary by hand.
3. **Review comments are shown first and checked after.** A comment with an insult, a threat,
   spam or personal data is hidden until an admin decides. The stars always count, so hiding
   can't improve a rating. The author is told that the comment is hidden.
4. **Leads** get a topic and an intent from the goal alone: the model gets no name or email. The
   labels only help an admin filter the list, everyone gets the same emails.
5. **Each prompt lives in the module it serves**, next to its task.

**Measured** with `make ai-eval-pipelines` on `qwen3.5:4b`, examples labelled by hand:

| | Prompts tuned on them | New examples |
|---|---|---|
| Bad reviews caught | 12 of 12 | 8 of 8 |
| Good reviews hidden by mistake | 1 of 10 | 1 of 8 |
| Lead topic right | 13 of 15 | 9 of 10 |
| Lead intent right | 14 of 15 | 9 of 10 |

The sets are small, so these numbers show that the idea works and not an exact error rate.

**Alternatives.**
- *Check a review before showing it*: with the AI down no review would appear.
- *Let the AI delete or reject*: about one good review in nine was hidden by mistake, which is
  acceptable only because a person looks at it.
- *Send the summary straight to the mentee*: in a trial it lost a deadline from the notes.
- *A word list*: misses threats and spam without swear words, and needs a list per language.

**Consequences.** A bad comment is visible for some seconds, longer when the queue is busy or the
AI is down. Comments that could not be checked stay "not checked yet" in the admin list, and
nothing checks them again by itself. An admin has to look at the list: there is no notification.
