# 374: what does a failed refutation check fail on?

**Five of six failed disproof checks fail first at elaboration; one in six fails at a goal.** On
the frozen 323 refutation arm (60 audited-false ProofNet# statements, 16
Goedel-ProVer-V2-8B samples each), 693 checks fail with a known first Lean error. The
first error is the first header Lean *printed* (Lean prints in processing order): **83.1%
fail first at elaboration** — 55.3% on type or construction elaboration, 14.3% on unknown
identifiers or fields, 13.6% on syntax — **16.2%** at a goal or tactic, and 0.7% at a
deterministic timeout. The cue-free replicate reads 78.3% / 20.2% on the same statements
with a bare prompt; the guard — a different 60 audited-true control statements, asked for
the negation — reads 71.3% / 28.1%. The shape is the negation task's, not one prompt's.

| arm | draws | known failures | type | unknown | syntax | **elaboration** | **goals** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cued prompt (primary) | 960 | 693 | 55.3% | 14.3% | 13.6% | **83.1%** | **16.2%** |
| bare prompt (plain-false) | 480 | 346 | 55.2% | 12.1% | 11.0% | **78.3%** | **20.2%** |
| full guard (60) | 480 | 335 | 46.9% | 13.7% | 10.7% | **71.3%** | **28.1%** |

The cued and bare arms are the same 60 audited-false statements under two prompts. The guard is a
disjoint set of 60 audited-true statements; its negation is what the prover was asked to prove, and
323's soundness reading uses the **clean 51** whose audit row is clean (`q4 == none`, 0/51). The
census reports all 60 and the split: the clean 51 read **72.9% elaboration / 26.4% goals** (284
known failures), the 9 audit-flagged read 62.7% / 37.3% (51). A verified negation on a flagged row
is a new Lean label, not a soundness failure, so the full-guard line is not a clean-guard reading.

Shares are over known failures, not all draws: 153 of the 960 primary draws truncate at the
generation cap, 66 hit the verifier's 4,000-character message cap (whether the first error survives
that tail cut is unknown, so they are excluded), 5 silence, 43 verify. Of all primary draws, 39.9%
are first-type, 11.7% first-goal, 4.5% verify. No known failure is left in `other`: every
one matches a class rule, including elaboration patterns the first draft's regex missed (`no goals`
is a goal error; failed to infer a `let` type, an argument already set, and a field-projection
error are elaboration errors).

**Most failures report a goal somewhere — as the cascade of the earlier failure.** Of the 693
primary failures, 85.4% carry two or more error headers, 65.7% (455) contain a goal or tactic
header somewhere, 53.4% (370) an `unsolved goals` header somewhere, and 36.4% (252) have a goal
header at an *earlier* source position than the first-printed header. Lean prints errors in
processing order, not source order: the earlier-positioned goal header is usually the summary
emitted when a failed nested declaration closes, i.e. the consequence of the error printed before
it, not an independent search failure. The census partitions by the first-printed header and
reports these goal counts as diagnostics (`header_diagnostics` in `analysis.json`), not as the
headline.

**Certified statements' failing checks get past elaboration more often.** Splitting the primary arm by
whether a statement ever verified (10 certified, 50 not), among failing checks the certified
statements read **63.3% elaboration and 36.7% goals**, the uncertified **86.4% and 12.8%**. The
uncertified arm also truncates more (17.5% of draws against 8.1%). A goal is a precondition of a
certificate, so this is not a surprise; the size of the gap is the descriptive point.

## Correction

This page has now moved twice, and the second move restores the first rule. The first
version read the first-*printed* error header and reported 16.0% goals. Drift audit
finding 2 showed Lean's message is not in source order (592 of 693 failures carry two or
more headers; 252 have a goal header at an earlier source position than the printed-first
one), and then re-partitioned by **earliest source position**, reporting 32.2% goals.
That inference was backwards: the earlier-positioned header is normally the declaration's
`unsolved goals` summary, which Lean prints *after* the specific error that caused it, so
source order is not causal. 379 measures the three rules on these same rows and shows
that the first-printed header is the first error raised — 83.1% / 16.2% on the primary
arm, 32.2% only under the withdrawn earliest rule — and that the half-correction that
dropped declaration-pinned summaries changes only rows where the summary was printed
first, where the substitute is downstream. This page is corrected to the first-printed
rule; the class rules and the certified/clean splits are recomputed, and the withdrawn
numbers are kept in the git history and in 379's three-rule table, not here.

## Why this read

323's 16.7% (10 of 60) is the submission's headline. 372 showed the failed draws break near the
start of the proof, but not what stops them. The raw verifier rows answer that: the first-printed error
header separates a parsing, name-resolution or type-elaboration failure from a tactic that ran
on a goal. The distinction matters for interpretation. A check whose first error is elaboration
is not evidence the counterexample search came up empty — but a type error does not prove the
mathematics was right either, and one in six failures dies first at a goal or tactic, where the
search genuinely ran and failed. The census locates where the check dies,
not why, and the recall is neither only a formalisation count nor only a search count.

The practical consequence is a hypothesis for the next arm, not a result: with 83% first
elaboration and 16% first goal failure, the form of the negation attempt (a state-the-witness
decomposition, or a syntax/type repair step) and a stronger search are both first-order levers.
The record does not test either.

**Related to** 372 (where the recall concentrates): the census is consistent with formalisation
ease, not the audit's defect class, ordering the recall — the same direction as 372's shorter
signatures and lower truncation on certified statements. It does not separate Ireland–Rosen from
the rest by itself.

## Population and classification

The three run directories are 323's frozen banks and generations (outside Git at
`work/leansignal-323/` for `cued-false`, `plain-false`, `cued-true`); the bank's own
`lean4_code` is the statement Lean checked. Each draw's status comes from
`leansignal.analysis.refutation_reach.reach_of`, so truncated, silence, message-cut and unassembled
draws are the categories 372 already reported for the same rows; only draws whose status is
`failed` are classified here, by the first-printed error header (syntax-first messages stay
`syntax`), with the class order syntax, unknown name, type, goal/tactic, timeout, other. No
draw is re-verified; no model, GPU or Lean call is made. The read is exploratory; it changes no count in 323's verified tally or 323's verdict.

Limits: one 8B prover, two statement populations (60 audited-false, 60 audited-true); the
4,000-character message tail and the generation cap are harness limits, reported as their own
statuses rather than read as proof failures; a type error does not prove the mathematics was right.
The coding is a regex over Lean's error text, not a Lean elaborator.

**Module:** `leansignal/analysis/refutation_census.py` — `run --out F`, `check F`, `--self-test`.
**Result:** [analysis.json](analysis.json) (regenerable; `check` fails if it moves).

## Compute

CPU only: no GPU reservation, no Lean verification, no generation, no API or model call. The census
is 1,920 saved verifier rows classified in about 10 seconds of wall time on the login node; storage
is this page and `analysis.json` (under 100 KiB). The generation that produced the attempts is priced in 323.
