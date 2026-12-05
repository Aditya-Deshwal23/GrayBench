# experiments/gate-a — Gate A (customer validity) interview kit

Tracker M3, gate G-A (`progress-tracker.md` §4 and §6; `project-overview.md` §3; product strategy §2 H-P1–H-P3;
`docs/final-package/13_SERVICE_AND_PRODUCT_SCOPE.md` §5 items 1–2). Kit prepared in P-M3 (2026-12-06).
**Status: 0 of 8 interviews held. No interview, participant, quote or answer exists in this repository.**

## Purpose

Find out whether the people the project calls its target users actually see the problem GrayBench studies: one endpoint
family slow on some pods while the pods stay healthy, handled by hand. The gate tests the product framing only. The
benchmark research does not depend on it.

## Pass rule (tracker §6 → §4 G-A; project-overview §3)

Gate A **passes** when **≥ 5 of 8** interviewees report a **class-specific slowdown on a subset of pods in the last
12 months that needed manual action**, **and** can **name the endpoint family** and **the workaround**.

`tally.py` applies the rule to the coding fields of each `notes/P0n.md`. An interviewee counts toward the 5 only when every
one of these final codes is `yes`: `class_specific`, `subset_of_pods`, `last_12_months`, `manual_action`,
`names_family`, `names_workaround` (definitions in "Coding" below). `unclear` never counts as `yes`.

## Timeline (tracker §3: months 1–3, in parallel with M0–M2)

| Month | Work |
|---|---|
| 1 (Dec 2026) | kit ready (this folder); supervisor confirms whether the university's research-ethics process applies before the first contact; recruiting starts |
| 2 (Jan 2027) | interviews; notes written and anonymised within 48 h of each call; two coders code each note independently |
| 3 (Feb 2027) | remaining interviews; disagreements discussed and the `agreed` column filled; `tally.py`; D-row "Gate A outcome" |

## Consequence if it fails (tracker §4 G-A)

Fewer than 5 of 8: **keep the study** (the benchmark research remains valid) and **drop the product framing** in all
documents. The outcome is recorded as a D-row "Gate A outcome", with the consequence, in either case.

## Files

| File | What |
|---|---|
| `recruiting.md` | who qualifies, channels, outreach templates (email, LinkedIn) |
| `recruiting_tracker_TEMPLATE.md` | outreach log template (IDs only, no names); the filled copy lives in `private/` |
| `consent.md` | the consent text read at the start of every call |
| `guide.md` | the 7 questions (tracker §6, verbatim), probes, 30-minute timing, what not to ask |
| `notes/TEMPLATE.md` | the notes file; copy to `notes/P01.md` … `notes/P08.md` |
| `tally.py` | reads `notes/P*.md`, checks the coding, applies the pass rule |
| `tests/` | `tally.py` tests; `tests/fixtures_SYNTHETIC/` holds **fake** notes for parser tests only |
| `private/` | **git-ignored**: contact list, filled recruiting tracker, any consented recording. Never committed |

## Process rules

- The human team (RL, EL, SV) recruits and runs every interview and writes or pastes the notes. A coding agent may help
  anonymise and code notes it is given, quoting only what it was given. An agent never writes an answer, a quote or a
  participant, and never fills a coding field without a note to support it.
- Each note is coded by two people independently (`coder_1`, `coder_2`). Disagreements are listed by `tally.py`, then
  discussed; the result goes in `agreed`. Disagreements are never resolved silently.
- No personal data in git: no names, employers, e-mail addresses, handles, product or customer names, hostnames or
  locations. Only the anonymised ID, the date, a role category and a company-size band.

## Coding (the six fields `tally.py` uses)

| Field | `yes` when the notes show … | Values |
|---|---|---|
| `class_specific` | the slowdown affected some endpoints or request types while others on the same pods were normal (Q1/Q2) | yes / no / unclear |
| `subset_of_pods` | some pods (or replicas) were slow while others serving the same endpoints were not (Q1) | yes / no / unclear |
| `last_12_months` | the incident happened within the 12 months before the interview date | yes / no / unclear |
| `manual_action` | a person had to act: restart, cordon, drain, scale, disable an endpoint, change routing or config (Q3/Q4); fully automatic recovery is `no` | yes / no |
| `names_family` | the interviewee named the endpoint family or request type (anonymised in the notes as a generic family, e.g. "search") | yes / no |
| `names_workaround` | the interviewee named what was done or is done now to cope (Q4, Q5) | yes / no |

Screening fields in the notes (`screen_*`) record whether the interviewee matches the persona; `tally.py` reports
interviewees outside the persona and does not count them toward the 8.

## Running the tally

From the repository root (stdlib only, Python ≥ 3.13):

```
.venv/bin/python experiments/gate-a/tally.py experiments/gate-a/notes
cd experiments/gate-a && ../../.venv/bin/python -m tally notes     # equivalent
```

Exit 0: notes parsed and every coded field resolved (verdict PASS, FAIL or PENDING while fewer than 8 are complete).
Exit 1: missing fields, unresolved disagreements, interviewees outside the persona (all listed) or more than 8
complete interviews (the rule is defined for 8; needs a decision). Exit 2: a file is
malformed or marked SYNTHETIC (fixtures are refused unless `--allow-synthetic`, which only the tests use).
Tests: `make test` (runs `experiments/gate-a/tests`).
