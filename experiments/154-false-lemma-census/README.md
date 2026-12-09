**Few genuine false conjectures to act on (development banks; flagged on the vacuity-aware count, not on the raw count).** Of 4,605 failed Goedel-Prover-V2-8B attempts, 10.5% contain a kernel-refuted `have`, but 86% of refuted lemmas sit where the prover is deliberately deriving a contradiction (`by_contra`, `have _ : False`, `intro` under a `¬`/`≠` goal). Excluding those, only 1.5% of failed attempts (1.1% instance-level) contain a "live" refuted `have`, and the tokens generated after it are 0.28% of failed-attempt tokens. E1 is left with 61 live refuted Goedel lemmas, about 70% of them genuine false conjectures by hand check, in 35 theorems that also have prover-only-true lemmas.

# Experiment 154: census of false lemmas in failed attempts (E0)

- **Question.** How much false-lemma failure is there to act on, from 144's existing kernel labels? This sets the significance ceiling of "the prover's own false conjectures" and the class sizes for E1.
- **Reading rule** (frozen on 154 before counting): the significance claim is flagged if fewer than 3% of failed Goedel attempts contain a refuted `have` **and** the tokens after the first refuted `have` are under 3% of failed-attempt tokens. If it is flagged, the direction continues only if E2 at least triples the false-lemma share.
- **Status.** Done.
- **Data.** 144's work files (`work/ls144/work`) and the banks' saved generations and verifier records (Goedel miniF2F-valid, ProofNet# valid, Lean Workbook development part, DeepSeek-Prover-V2-7B miniF2F-valid). Development splits only; no Lean was run and no sealed bank was read.
- **Code.** `scripts/false_lemma_census.py` (self-test included); numbers in [census.json](census.json). dev_log.md has the steps.

## Definitions

- **Refuted, instance-level:** an actively checked instance (144's representative or a round-2 instance) whose lifted negation closed.
- **Refuted, propagated:** any instance of a unique lemma (theorem, normalised statement) whose representative is refuted.
- **In a contradiction** (text detector, written after the raw counts were seen): the `have` has `by_contra`/`contrapose`/`exfalso`/`absurd` among enclosing or earlier sibling tactics, an enclosing `have _ : False`, or is `intro` under an enclosing `have` whose statement is a binder-free `¬`/`≠`/`∉` goal.
- **Live refuted:** refuted, not in a contradiction, and its in-place proof does not compile (a compiling in-place proof means an inconsistent in-place context, since lifting only clears hypotheses).
- **Prover-only true:** the attempt's own proof closes the lifted lemma and the portfolio does not. Excluded: 10 Goedel lemmas with a skipped portfolio check or a vacuous context.
- **Tokens after:** generated tokens after the `:=` of the earliest refuted `have` in the final Lean block (token-aligned as in 144), over all failed-attempt tokens.

## Results

**Doomed attempts** (per-bank rows in [census.json](census.json)). Goedel total: 4,605 failed; 485 (10.5%) propagated and 337 (7.3%) instance-level containing a refuted `have`; live, 68 (1.5%) propagated and 49 (1.1%) instance-level; tokens after the first refuted `have` 1.60%, live 0.28%. DeepSeek-Prover-V2-7B miniF2F-valid: 1,250 failed; 163 (13.0%) and 74 (5.9%); live 45 (3.6%) and 19 (1.5%); tokens 2.63%, live 0.75%.

Failed attempts with at least one actively checked instance: 797 / 1,319 / 839 (Goedel banks) and 746 (DeepSeek), so instance-level counts are lower bounds.

**Propagation.** Of 1,042 non-representative instances of refuted Goedel lemmas, 395 (38%) compile in place, 542 fail in place and 105 have no in-place status; scoped context-changing tactics (`intro`, `cases`, `obtain`, `by_cases`, bullets…) differ for 588 (56%), so propagated labels overstate and instance-level counts are safer.

**Vacuous contexts.** No passing attempt contains a live refuted `have`: every refuted lemma in a passing attempt compiles in place (22 Goedel lemmas in 45 + 4 attempts, 7 DeepSeek lemmas).

**Class sizes for E1** (per-bank rows in [census.json](census.json)).

| bank | refuted | in a contradiction | in-place ok | **live** | prover-only true | of which in a contradiction | theorems with live refuted + prover-only true | live refuted / prover-only true in them |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Goedel total** | **483** | **415 (86%)** | **7** | **61** | **5,385** | **1,089 (20%)** | **35** | **58 / 540** |
| DeepSeek miniF2F-valid | 110 | 83 | 6 | 21 | 1,250 | 169 | 9 | 16 / 133 |

**Detector precision (hand checks, seeded samples).** The `intro` rule alone: 10 of 10 checked lemmas sit inside proofs of `¬`/`≠`/`∉` goals by `intro`. Of 20 live Goedel refuted lemmas, 14 are genuine false conjectures (arithmetic slips such as `Nat.gcd 9999 100001 = 1`, a wrong factorisation of `20!`, false inequalities, Lean-semantics traps such as `(8 : ℝ) ^ (1 / 3) = 2` with `1 / 3 = 0`) and 6 are dead branches the detector misses (`interval_cases`, impossible `by_cases`, `k = 0 → False`); so about 40-45 Goedel lemmas are genuine false conjectures automation refutes.

**Reading rule.**
- **Raw count, as worded:** not flagged. 10.5% of attempts (7.3% instance-level) and 1.6% of tokens; the attempt share is above 3%.
- **Vacuity-aware count:** flagged. 1.5% of attempts (1.1%) and 0.28% of tokens (0.21%); both are under 3%.

**Splicing, free upper bound** (side count, not a direction). Goedel has 305 never-solved theorems; for 83 of them (16 / 33 / 34 by bank; DeepSeek 19 of 51) some failed attempt has every located error inside a typed `have`'s proof, proved elsewhere, none refuted. The rule is generous; 285 of 3,784 attempts qualify, with per-reason exclusions in [census.json](census.json).

## Interpretation

- **The raw count says false lemmas are common; the vacuity-aware count says they rarely doom an attempt.** Most kernel-refuted `have`s sit inside a proof by contradiction, which the strategy's premise already excepts ("a false `have` dooms its attempt, unless the context is vacuous"), so the vacuity-aware count is the one that matches the claim — and on it the claim is flagged. It uses a detector chosen after the raw counts were seen (~70% precision on live lemmas).
- **Consequences for E1.** "In a contradiction" is a near-trivial text feature (86% of refuted lemmas, 20% of prover-only-true ones), so a probe for "refuted vs prover-only true" without that control would mostly read whether the prover is in a contradiction branch. The live class is small: 61 Goedel lemmas, 58 of them in 35 theorems with both kinds,'s threshold of 40 theorems for within-theorem AUROC.
- **Consequences for E2.** Hard-false labels from the prover's own negation attempts need the same exclusion, since a negation also closes in contradiction contexts; measure E2's "false-lemma share" on live lemmas.
- **The use ceiling is low.** Even a perfect detector of live false `have`s, aborting at the `:=`, would save at most 0.28% of failed-attempt tokens on Goedel (propagated).
- **What this does not show.** Unknown-label lemmas (36% in 144) and unlabelled trivial lemmas may hold more false conjectures automation cannot refute, so live counts are lower bounds.

## Next

- Decide which count the frozen rule meant. On the vacuity-aware count the direction continues only if E2's hard-false labels at least triple the live false-lemma share among the sampled unknowns' attempts.
- E1's plan should exclude contradiction-context lemmas from both classes, or add the flag as a baseline, and use pooled theorem-centred AUROC, since 35 theorems are fewer than 40.
- RELATED_WORK's new part narrows two strategy statements: the "published null at equal tokens" for frozen-prover repair (2610.22698) covers whole-proof prompt repair only, and several systems ask an LLM or the prover whether its own lemmas are false (ProofCompass, MechMath, Hilbert, Seed-Prover 1.5, Goedel-Architect's STATEMENT WRONG forfeit) without reporting accuracy; these are baselines E1/E2 should consider.
- The `in_contradiction` detector could be replaced by the harness's Lean `False` check (`vac`) if exact labels are needed.

## Config, commands, machine, cost

- **Command.** `python3 scripts/false_lemma_census.py census --work work/ls144/work --out census.json`. Script sha256 `d6b64d3ce2be2a189c4cdcd1935ac1825a22e885fcff0b82d6db959a257b21c4`.
- **Machine.** login-1 (login node), system Python 3 with numpy.
- **Compute.** Final run: wall 49.5 s, CPU 38.9 s, max RSS 3.3 GB. About six earlier development runs of about 1 min each, not individually metered; hand checks and ad hoc counts a few CPU-minutes. Total task wall time about 1.5 h (2026-11-17 16:30-18:00 SGT).
- **GPU, Lean, API.** None, none, none (no paid API).
- **Storage.** `census.json` (9 KB) is in Git; per-attempt keys without lemma text are in `work/ls144/work/census-detail.jsonl` (50 KB), sharing 144's retention; scratch output is `work/e154` (28 KB).
