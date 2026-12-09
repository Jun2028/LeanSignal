# Experiment 160 (S1): zero-generation splicing of kernel-checked `have` proofs across attempts

Status: **frozen** by the merge that adds this file and `freeze.json`, before
any spliced proof is checked. Record 160. The GO/KILL rule
is the issue's, open points fixed below.

## What was read before this plan

144's work files and 154's counts including E0's free bound (83 of 305
never-solved Goedel theorems), the banks' saved generations and verifier rows
(development only), label-blind `splice.py plan` counts (below), and toy Lean
files; no spliced proof was compiled. Stage 0 only recompiles **unchanged**
truncated failed attempts to locate their errors. Nothing from 145,
miniF2F-test, ProofNet# test or the sealed Lean Workbook part.

## Question and hypothesis

How much of pass@k is hidden in failed sibling attempts? Without new
generation, replace a failed attempt's failing `have` proofs by proofs of the
same statement Lean already checked elsewhere (a sibling attempt, X; 144's
automation portfolio, F) and check the whole theorem. Is splicing among 8
attempts worth as much as 16 fresh attempts?

Hypothesis (E0's bound): many failed attempts are true plans with broken
`have` proofs whose statements a sibling proved; risks are differing contexts
and names, automation fill, and the bound evaporating.

## Data (development only)

| bank key | prover | bank | samples | pass@all | never solved |
| --- | --- | --- | --- | --- | --- |
| `goedel-minif2f` | Goedel-Prover-V2-8B | miniF2F-valid | 244 × 16 | 202 | 42 |
| `goedel-proofnet` | Goedel-Prover-V2-8B | ProofNet# valid | 154 × 16 | 28 | 126 |
| `goedel-leanworkbook` | Goedel-Prover-V2-8B | Lean Workbook development part | 202 × 8 | 65 | 137 |
| `deepseek-minif2f` | DeepSeek-Prover-V2-7B | miniF2F-valid | 244 × 16 | 193 | 51 |

Paths and the `split == valid` guard are 144's (`lemma_labels.BANKS`);
verdicts are the banks' own (016 policy). An attempt with no code or a
CPU-limit verdict is never spliced but still counts as a sample.

## Method (frozen with this plan)

Code: `scripts/splice.py` (self-test included), reusing 144's extractor and
normaliser (`lemma_extract.py`), bank access (`lemma_labels.py`) and the
verifier's `with_heartbeats`/`axioms_ok` (`rollouts.py`). Hashes in
`freeze.json`.

### Error sites and targets

An **error site** is every `Candidate.lean:L:C: error` in the attempt's
verifier messages; where these are truncated (4,000 characters), stage 0
recompiles the unchanged attempt under the same policy, and an attempt whose
stage 0 shows no `lean_error` is not spliced (counted). A site lies in a `have`
if inside its proof (from `:=`); a **target** is a typed line-start `have`
(144's extractor) whose proof contains a site, and every enclosing level is a
target. An attempt with a non-heartbeat error outside every typed `have`'s
proof (main proof or a statement) is **not spliceable**. The 400,000-heartbeat
budget is per declaration, so an expensive failing proof can time out later
tactics; a heartbeat timeout outside every typed `have` therefore does not
exclude the attempt, needs no target, and the whole-theorem check decides.

### Candidates per target, in this order

1. **own** (all arms): the attempt's own proof, kept, only when every site
   inside the target is a heartbeat timeout.
2. **F** (arms F, FX): each portfolio tactic (`norm_num`, `simp`, `linarith`,
   `positivity`, `omega`, `decide`, `nlinarith`, `aesop`, in that order) that
   closed the same lifted lemma at any instance 144 checked, written
   `:= by <tactic>`.
3. **X** (arms X, FX): another attempt's proof of the same normalised
   statement (144's normaliser on binders and type; no kernel equivalence)
   that compiled in place (`situ` ok) or in the lifted context (`own` ok); one
   instance per donor attempt (its first), donors in sample order, identical
   texts merged with every donor kept, at most 15 texts per target, copied
   verbatim and re-indented. No renaming of hypotheses.

### Stage 1: each candidate in place

Test order: targets innermost first, then by line; the first candidate of every
target, then the second, and so on. Each test compiles the attempt with the
target's proof replaced, every other target that neither encloses nor lies
inside it replaced by `sorry` (so its errors and heartbeats do not interfere),
and a `trace "LSREACH"` after the target. A candidate is **verified** if the
marker printed and no error lies in its span. Caps: 60 tests per attempt and
600 per theorem (attempts in sample order); tests past a cap are not run and
count as unverified.

Only **coverable** attempts are tested: every site has some target with at
least one candidate. Planning counts before the freeze (stage 0 excluded), in
Data's order: 2,506 / 2,213 / 823 / 2,150 stage-1 tests over 262 / 257 / 125 /
253 coverable attempts.

### Composition and the whole-theorem check

For an attempt `r`, an arm (F, X or FX) and donor set `D`: for each site take
the innermost enclosing target with a verified candidate the arm allows (own
always; X only if one donor is in `D`, `r` excluded), and its first such
candidate in the order above; drop choices nested inside another chosen
target. If any site has none, or every choice is `own`, `r` is not spliced
under `(arm, D)`. Otherwise the composition is compiled as a whole theorem
under the 016 policy: Lean 4.9.0, Mathlib `f0957a7`, the header's
`maxHeartbeats 0` replaced by 400,000, a 300 CPU-second limit, return code 0,
and `#print axioms` within `propext`, `Classical.choice`, `Quot.sound` (so no
`sorry`). Passing it is a **splice**; one check per distinct composition, and a
composition failing although every part verified is counted, not retried.

### Lean process policy

Every compile goes through `scripts/lean_slots.py` (six Lean processes at most,
all agents). 144's watchdog kills a compile silent 300 s and retries once
alone; a second silence fails (`silence`).

### Outcomes

- **splice@all (arm):** a theorem is solved if some attempt passed, or some
  failed attempt is spliced with `D` = all its siblings.
- **splice@k against pass@k and pass@2k.** Per theorem, 200 random `k`-subsets
  of its samples (`k` = 8 of 16; 4 of 8 for Lean Workbook), seeded by
  `sha256("s160-subsets/<bank>/<theorem>")`. In a subset, pass@k = some
  attempt passed; splice@k = pass@k or some failed attempt is spliced with `D`
  = the subset. Mean splice@k solved = summed per-theorem share of subsets
  solved. pass@2k = pass@all.
- **Interval:** theorem-clustered paired bootstrap (2,000 replicates, 95%
  percentile) of the per-theorem difference splice@k(FX) − pass@all, summed.

## Frozen rule (Goedel development banks)

**GO** needs all three:
- (a) FX solves at least **24** of the 305 never-solved theorems (splice@all,
  three Goedel banks);
- (b) X adds at least **10** theorems over F alone: never-solved theorems
  solved by FX and not by F;
- (c) mean splice@8 (FX) solved is **at least** pass@16 solved, pooled over
  Goedel miniF2F and ProofNet# (point estimate), and DeepSeek miniF2F's
  splice@8 (FX) − pass@16 is also ≥ 0.

**KILL** if any of these hold: FX solves fewer than 10; X adds fewer than 5;
Goedel's pooled splice@8 (FX) is below pass@16.

**Otherwise** descriptive only, not a main bet. (DeepSeek below while Goedel
meets (c) is "otherwise".)

Refinements fixed before any splice: "X adds over F" is FX minus F on the
never-solved theorems; (c) uses the FX arm; "same sign" for DeepSeek means ≥ 0;
the population for (a) and (b) is the 305 never-solved Goedel theorems with all
their attempts.

## Reported, not in the rule

Also reported: solved never-solved theorems per bank and arm, mean splice@k /
pass@k / pass@all with the interval, Lean Workbook's splice@4 against pass@8,
Lean seconds per stage against the banks' own verification CPU seconds,
residual holes, failed compositions whose parts all verified. Hypothesis
renaming was not run.

## Shrink rule

Banks run in Data's order, each phase (stage 1, then final) bank by bank.
Expected Lean time is about 5-8 h on six slots. If the 36 h Lean budget or
2026-11-20 12:00 SGT arrives first, unrun stage-1 tests are dropped from the
highest candidate index (their candidates count as unverified), and any final
check not run counts as not spliced; a missing DeepSeek result leaves (c) unmet
(no GO). Both choices are label-independent.

## Compute and limits

No GPU and no paid API. Lean only through `scripts/lean_slots.py` on
login-2 (login-1 gives this account one CPU), as systemd user units.
One disposable cache from the pinned archive: `/var/tmp/leansignal-lean49-ua20c5w0`
(3,410,287,001 bytes, archive sha256 `d48db361…` checked), removed after the
run. Work files with proof text stay in `work/s160/work`,
outside Git.

## Commands

```sh
P=/var/tmp/leansignal-lean49-ua20c5w0
for b in goedel-minif2f goedel-proofnet goedel-leanworkbook deepseek-minif2f; do
  python3 scripts/splice.py stage0 --bank $b --project $P
  python3 scripts/splice.py plan --bank $b
  python3 scripts/splice.py stage1 --bank $b --project $P
  python3 scripts/splice.py final --bank $b --project $P
done
python3 scripts/splice.py analyse --out experiments/160-splicing/analysis.json
```
