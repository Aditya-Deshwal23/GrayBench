# Gate A — interview guide (30 minutes)

The seven questions are quoted **verbatim** from `progress-tracker.md` §6 and are asked in this order and wording. Probes
are neutral follow-ups; use them only to get facts about what the interviewee already said. Write answers verbatim (or
as close as notes allow) in `notes/P0n.md`, then anonymise.

## Timing

| Minutes | Part |
|---|---|
| 0–3 | thanks; consent short version (`consent.md`); screening check if not done; "there are no right answers" |
| 3–8 | Q1 |
| 8–12 | Q2 |
| 12–16 | Q3 |
| 16–20 | Q4 |
| 20–23 | Q5 |
| 23–25 | Q6 |
| 25–28 | Q7 |
| 28–30 | anything we did not ask?; referral (optional); thanks; how to withdraw |

If time runs short, keep Q1–Q4 (the pass rule depends on them) and shorten Q5–Q7.

## The seven questions (tracker §6, verbatim)

**Q1.** Describe the last time one pod was slow but healthy.
- Probes: "Roughly when was that (month and year)?" · "How many pods were slow, out of how many?" · "What did the health
  checks or readiness probes show?" · "What was the cause, if you found one?"
- If there was no such incident: "Has anything like it ever happened?" Record "no incident" verbatim; do not suggest one.

**Q2.** Was it slow for all endpoints or some? Which?
- Probes: "Which endpoints or request types were slow?" · "Were other endpoints on the same pods normal?" · "What do the
  slow ones have in common (database, CPU, a dependency, a cache)?"
- Write the family as said; anonymise product-specific names to a generic family (e.g. "[search endpoints]").

**Q3.** How was it detected and how long did it take?
- Probes: "Who or what noticed first (alert, customer, dashboard)?" · "From the start of the slowdown to detection, and
  to mitigation, roughly how long?" · "Which signal showed it?"

**Q4.** What did you do?
- Probes: "Did someone have to act by hand? What exactly (restart, cordon, scale, disable, config change)?" · "Was it
  the first time you used that workaround?" · "What do you do now if it happens again?"

**Q5.** What load-balancing settings do you use per route?
- Probes: "Which algorithm (round robin, least request, other)?" · "Any outlier detection, retries, timeouts or hedging?"
  · "Is it the same for every route?"

**Q6.** Would you add a small response-header middleware to get faster mitigation?
- Probes: "What would you need to know first?" · "Who would have to approve it?" · "What would stop you?"

**Q7.** What would make you trust an automatic steering component (shadow, canary, kill switch)?
- Probes: "Which of these matters most to you, and why?" · "What would you need to see before turning it on in
  production?"

## What not to ask (and not to say)

- Do not describe GrayBench, the hypothesis or the project's results before or during Q1–Q5. If asked what we build,
  answer briefly after Q7: "a research benchmark for load balancing under partial slowdowns; nothing is offered".
- No leading questions: not "Have you had one endpoint slow on some pods?", not "Wouldn't per-endpoint routing have
  helped?", not "Is that a big problem for you?". Ask what happened, not whether they agree with us.
- No hypotheticals before the incident questions; no questions about willingness to pay.
- Do not ask for company, customer, product or colleague names, internal hostnames, URLs or screenshots. If they are
  said, do not write them down.
- Do not interpret during the call ("so that was class-specific?"). Coding happens afterwards, by two coders.
- Do not promise anything (access, results, features, a product).

## After the call (within 48 hours)

1. Copy `notes/TEMPLATE.md` to `notes/P0n.md`; fill metadata and answers; anonymise (see the template's rules).
2. If recorded: check the notes against the recording, then delete the recording (`consent.md`).
3. Two coders fill `coder_1` and `coder_2` independently, without looking at each other's codes.
4. Run `tally.py`; discuss the listed disagreements; fill `agreed` only after the discussion.
