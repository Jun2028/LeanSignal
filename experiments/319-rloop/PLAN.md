# 319 (E5, R-loop): in a repair loop, does the failed check's text change the next whole proof?

Status: **design frozen before any generation.** This plan resolves the two critic passes
(319, 2026-11-24 11:35Z and 11:42Z) before any sample exists. Relation to those passes is mapped in
CRITIC_FIXES.md. Related: 237 (the free-plan cell, queued on both GPU slots),
213/213b (the fixed-prefix cells).

## Question, and why this is a new cell

E (213) holds a failed attempt's reasoning prefix fixed and re-draws only the final Lean block,
never showing the failed code: the attempt's own diagnostic is not detectably better than a bare cue
(E4 − F4 −0.28 pp) or than a **same-theorem sibling's** diagnostic (213b: E4 − G4P +0.38 pp,
−0.56 to +1.27). 237 frees the plan but still hides the failed block. This experiment tests the
unobserved cell next to both: the model **sees the previous proof's Lean code** and, in the Own arm,
**the compiler's text about it**, rewrites the whole proof, up to **K = 3 rounds, stop-on-pass**.

This is a restart of the diagnostic line, not a rescue of E's null: it changes the channel (the
failed code is visible), the population (826 attempts, see below), and the estimand (a
budget-matched co-primary plus a call-matched mechanism contrast). A null here bounds this repair
channel at the stated MDE; it says nothing about the fixed-prefix or free-plan channels.

## Population (E's 826, not 213b's 788)

E's pool is the **833** failed cut attempts over **248** theorems (282/101 miniF2F, 551/147
ProofNet#) of `goedel-minif2f` and `goedel-proofnet`. Seven attempts have empty captures
(`cpu_limit` originals, no compiler message); the population is those **826** with a non-empty
captured diagnostic (278/101, 548/147). 213b's 788 is the subset whose theorem has a second
non-empty capture (38 single-capture attempts are excluded there); here the Sibling arm runs only on
that 788 subset, and every other arm runs on all 826. The seven empty attempts are listed
individually in `population.json`.

Provenance. E's work folder was reduced to text-free rows, so the own captures are 237's frozen
re-capture (`work/p237/work/diag-*.jsonl`, hashes in 237's committed `freeze.json`,
reproduced at prepare). The failed code is reconstructed at prepare from the banks' gen rows with
`rollouts.full_code` (the bank gen/verify directories and r1 blocks are hashed in `freeze.json`,
as 237 does). The diagnostic shown is E's frozen `diag_text` (normalised, fences defused, first
6 Lean messages, 1,200 characters); its line numbers refer to the reconstructed `full_code`, which
is exactly the code round 0 shows (its sha256 is stored per attempt).

## Arms and the byte-exact round template (must-fix 1, 4)

The loop is **iterative**: round r+1 shows round r's extracted `full_code` (original statement
restored) and round r's truncated diagnostic. Every cell is one generated block per round;
a cell stops when a round passes or when a round yields no checkable block (truncated /
`no_code_block` / `no_theorem` / `search_tactic` terminate the cell as a failure; they are never
re-prompted). Six arms, 1 block per (attempt, arm, round):

| arm | population | shown code | shown text |
| --- | --- | --- | --- |
| **Own** | 826 | previous round's `full_code` (round 0: the attempt's) | previous round's truncated own diagnostic (round 0: the attempt's capture) |
| **Proof** | 826 | previous round's `full_code` | none |
| **Cue** | 826 | none | none (the round-0 prompt, redrawn; best-of-3 at fixed context) |
| **Filler** | 826 | previous round's `full_code` | the neutral frozen passage, **token-matched to the appended Own prompt** (the 337 rule; realised per-cell residual recorded; round 0: matched to the attempt's capture, round r+1: matched to round r's diagnostic) |
| **Sibling** | 788 | previous round's `full_code` | a **same-theorem sibling's** capture, frozen at round 0 (213b's draw, pinned by hash) |
| **Foreign** | 826 | previous round's `full_code` | **another theorem's** capture from the same bank, frozen at round 0 (draw rule below; E's `wrong-*.jsonl` is not reused because no committed hash pins it) |

"The shown code updates but the provenance text does not" is the design: Sibling and Foreign show
the same sibling/foreign text at every round while the code advances, so Own − Sibling is
provenance/specificity (not correctness) and Own − Foreign is relevance. No arm is called "wrong".

The Foreign draw (frozen rule, E's `wrong` rule on the 826 pool): candidates are the other
population attempts of the same bank with a different theorem; prefer the same pre-declared class
(E's `error_class`); among candidates choose the closest truncated length; ties broken by
`sha256("rloop-foreign/<bank>/<theorem>/<sample>/<source-theorem>/<source-sample>")`. It is
computed at `populate` from the frozen captures, written to `foreign-<bank>.jsonl`, and hashed in
`freeze.json`. Sibling texts are 213b's committed `sibling-*.jsonl` (hashes reproduced at prepare).

Prompt (byte-exact). The prompt is the bank's chat prompt token ids plus this appended text
(tokenised without special tokens), where `<diag>` is the arm's shown text and, for Own/Filler/
Proof/Sibling/Foreign, `<code>` is the shown `full_code`:

```
\n\nYour previous complete Lean 4 proof failed to compile.\n\nYour previous complete proof attempt was:\n\n```lean4\n<code>\n```\n\nThe Lean 4 compiler reported:\n\n<diag>(then the instruction below)
\n\nProvide a new detailed proof plan, then the complete corrected Lean 4 code.\n\n### New Proof Plan\n\n
```

**The plan heading (amended 2026-11-25 SGT, before any sample).** Every arm's text ends with
`\n\n### New Proof Plan\n\n` after the instruction. 237's first generation run (the same model and
engine) showed that free text ending at the instruction sentence lets the model end its turn: 18 of
its first 310 blocks (5.8%, arm-symmetric B 7/D 6/G 5) emitted EOS as their only token, which fired
its frozen extraction pilot; E's protocol ends with a heading and an open fence and has 0 empty
completions in 4,998 blocks. The plan-first cell needs the same determinate first token without
giving up the plan, so all six arms get the same suffix; nothing else in the prompt moves and no arm
is favoured. Details and the re-freeze are in [AMENDMENT.md](AMENDMENT.md).

Cue appends only the first line and the instruction (identical to 237's arm B string). Filler puts
the token-matched neutral passage under `Notes:` in the same slot: the cut is chosen on the **full
appended prompt's token count**, not on characters, because Lean diagnostics tokenise at about one
char per token against English at about 4.6 and a character cut would leave the control hundreds of
tokens short (337's FILL arm documents the same rule; AMENDMENT-2). The realised Own − Filler
prompt-token difference is recorded per cell and reported. The model writes a new plan and then the
proof; extraction is **anchored at the last Lean code block of the generated text** (`full_code`
with the original statement restored), never searched in the prompt, so the shown block cannot be
re-extracted as the candidate. A candidate whose statement differs from the original is a counted
failure (kind `statement_edited`); a harness failure to restore the statement is an abort, not a
result. Both are distinguished in the verify row and never conflated.

## The two co-primaries, and their currencies (must-fix 2, Q1)

There are two co-primaries, each tested at two-sided α = 0.025 (Bonferroni split of 0.05; intervals
are 97.5%). Both are computed on Own vs Proof, 826 attempts, solved-within-3 unless stated.

- **A. Token-charged (the deployment claim).** Solve-within-budget at **λ = 0.3, budget 3 units**,
  F2's convention adapted: a round costs `g + 0.3·p` (g = generated tokens, p = prompt tokens),
  a unit is the **per-bank mean fresh output tokens** (measured from the banks' stored gen rows at
  prepare, frozen and hashed), and a cell is solved if a passing round's cumulative cost ≤
  3 units. Own's prompt carries the diagnostic, so under the charge Own buys fewer rounds; a
  positive A is a claim at matched token currency, which is the paper's standard (claims A3).
  The round's output is a whole plan+proof while the Own arm's extra prompt is only the truncated
  diagnostic (1,200 characters at the cap), so the charge difference is expected to be small
  relative to a round's cost; the realised charge difference is reported beside it.
- **B. Call-matched mechanism.** Solve-within-3 (three Lean checks per arm), the natural-prompt
  presence contrast. Since Own's prompt is longer, B is **not** token-matched; planning numbers
  (213b: sibling messages average 741 characters; 125/788 own diagnostics hit the 1,200-char cap)
  say the extra prompt is on the order of 200–400 tokens. B is the mechanism contrast; A carries
  the matched-currency claim. The actual prompt-token difference (Own − Proof mean input tokens) is
  reported beside both.

**HELPS** iff the 97.5% lower bound is > 0 and the point ≥ +1.0 pp; **HURTS** iff the upper
bound < 0 and the point ≤ −1.0 pp; otherwise **NO DETECTABLE EFFECT** (never "no effect"). If A
and B disagree, both stand; neither is headlined alone.

**Content scope (pre-registered).** A and B ask whether showing the compiler's text changes the
next proof; they do not separate the Lean diagnostic's content from the extra prompt material. The
token-matched Filler secondary is that separation. No sentence claims the Lean diagnostic's
*content* carries the effect unless the 95% Own − Filler contrast is positive (point ≥ +1.0 pp and
lower bound > 0, `content_scope = content_licensed`); otherwise every record and talk sentence
names the bundle (text presence and format at matched calls) and says the content is not separated.
The analysis writes `content_scope` from the realised interval, so the scope is not chosen after
the fact.

Variance, pre-registered. The paired binary difference has discordance q (share of attempts where
the two arms disagree on solved-within-3). The closed-form MDE80 is
`2.802 × 100 × sqrt(2q/826) = 9.75·sqrt(2q)` pp; at the pilot-measured q it is recomputed before
the full run. Prior range: E's per-round pass is ~4.8%, so solve-within-3 is ~13.6% and an
independent-arm discordance would be up to ~23%; at q = 1.9–4.5% (213b's per-block discordance) the
formula would give 1.9–2.9 pp, but q for the binary outcome is expected larger, so the planning
MDE is **2.5–6.7 pp** until the pilot measures it. The analysis also reports the theorem-level
sign-flip MDE (2.802 × null SD, E/213b's method) on the realised rows and, always, the realised
95% CI upper bound. The pre-written null sentence is "no detectable effect at MDE80 y pp (95% CI
upper bound z pp) in this repair channel", never "the text is inert". Effect sizes are stated in
the estimand's units; E's +1.97 pp per-block effect is not compared to a solve-within-3 MDE.

## Rounds, coverage, abort (must-fix 5)

- **Barriers.** generate round r → verify round r (every scheduled cell; the diagnostic of each
  block is captured at verify and stored per code hash) → build round r+1 (a cell whose round r
  passed is never scheduled again) → generate round r+1 → …, one GPU job per (round, bank),
  resumable, attempt-major label-independent order (`sha256("rloop-order/<bank>/<theorem>")`).
  Partial rounds are never read; a stopped job resumes.
- **Coverage denominator** is the scheduled rows (round 1: 4,918 = 826×4 + 788 + 826; max 14,754
  across three rounds; expected ~14,055 at 4.8%/round). The reading is **INCOMPLETE** below 100%
  scheduled coverage in any round or below 75% surviving theorems, with per-round coverage stated.
- **Pilot** (GPU-gated, outside the primary): 100 attempts (seeded
  `sha256("rloop-pilot/<bank>/<theorem>/<sample>")` order; per-bank counts stated in
  `population.json`) × 6 arms × round 0 only, written to `pilot-*` files and never mixed into
  `gen-*`. Gates: extraction ≥ 95%, no-code < 5%, every prompt < 40,960 tokens, ten rows read by
  hand confirming the intended final proof is the extracted block, format metrics (plan share,
  truncation, near-copy to the shown code, output length vs the banks' own attempts) and the
  pilot's measured p and q → recomputed prospective MDE, all recorded in `dev_log.md`. Format-gate
  failure stops the line for an amended design before any full-run contrast is computed.
  If the pilot's overall pass rate is < 1% across arms, the full run is postponed for a revisit
  (the MDE would exceed ~8 pp); this is a recorded go/no-go, not a silent drop.
- **Aborts.** Harness restore failures abort; candidate statement edits are counted failures;
  "Own and Cue both 0/100" in the pilot is reported as measured data, not treated as a power
  check.
- **Cache.** One disposable Lean-4.9.0/Mathlib-`f0957a7` verifier cache (3.41 GB) staged on
  login-2, metered, removed after the single analysis run. Recorded before acquisition.

## Generation and verification (must-fix 4)

- **Protocol** unchanged from the banks: Goedel-ProVer-V2-8B, vLLM through
  `harness.engine.generation_engine` (prefix caching off, as the structure rules require), T = 1.0,
  top-p 0.95, 40,960-token context, `max_tokens` = remaining context, seed
  `sha256("rloop/<bank>/<theorem>/<sample>/<arm>/<round>")[:8]`, `max_num_seqs` 18. Prompt
  token ids are the bank chat template's; every scheduled prompt's length is checked at generate
  (the `analyse` phase refuses a row whose prompt exceeded the context).
- **Extraction (frozen):** the last Lean code block of the generated text; a stop on length is
  `truncated`, no block is `no_code_block`; both count as failures and terminate the cell (above).
  Format metrics at every round: extraction/truncation/no-code rates, plan share (character share
  of the generated text before the final code block), near-copy (edit similarity ≥ 0.9 to the
  shown code, 166's definition) and exact-copy rates.
- **Verification** under the frozen 016 policy (`--heartbeats 400000 --cpu-limit 300 --timeout
  3600 --silence 300`), six workers, through `harness.lean.run_lean`. Each unique code is
  compiled once (dedup by code hash across the whole run; bank verdicts are **not** reused because
  the per-round diagnostic text is required). The truncated diagnostic (`diag_text` rule) is stored
  per block for the next round. Nothing is dropped: truncations and parse failures are failures.

## Goal-state split (must-fix 7)

Each original diagnostic is classified by E's `error_class` of its first message into
error-only / goal-state (`unsolved_goals` first) / both (an error first and an `unsolved goals`
message anywhere). The co-primaries are reported pooled and per class with 95% intervals. If a
co-primary is positive pooled but its error-only interval includes 0 while its goal-state interval
excludes 0, the record's sentence is scoped to goal-state diagnostics ("the gain is carried by
goal-state feedback") and no general "error text helps" sentence is written. This scoping rule is
frozen here, before any sample.

## Pre-declared secondaries and descriptives (must-fix 6)

All with 95% intervals, computed on the realised rows: per-round pass rates by arm and the
per-round paired pass-rate differences (the higher-powered currency: round-1 N = 4,918 blocks);
Own − Cue (rewriting with the code); Own − Filler (the token-matched length control: Lean
diagnostic versus a neutral passage at the same appended-prompt token count, so content is
separated from prompt length); Own − Sibling on the
788 subset (provenance/specificity, with Own restricted to the same 788 rows); Own − Foreign
(relevance); Sibling − Foreign; λ ∈ {0.1, 0.3, 1.0} solve-within-budget at 3 units for every
pair; per-arm prompt/output token totals; own-vs-sibling and own-vs-foreign truncated-length deltas
and token Jaccard; the post-verification class-match share (the shown class vs the new block's
actual first error class), per round. Cross-run references (descriptive, format-confounded, never a
factorial claim): Cue vs 237 B, Own round 0 vs 237 D, Sibling round 0 vs 237 G, read only if the
237 rows exist by then.

## What this does not say

- Development banks only, Goedel-ProVer-V2-8B, one prover; no test or sealed bank.
- The repair task is a new setting: the model sees the previous code, which the bank's generation
  never had, and writes a new plan. The absolute solve-within-3 rate is not comparable to the
  banks' pass@k or to E's one-block pass rate, and the record says so wherever the number appears.
- The shown code is `full_code` (statement plus code, planning text not shown); the diagnostic's
  line numbers refer to that string. No claim covers a loop that shows the prior plan.
- A null bounds this channel at its MDE. It does not answer the diagnostic question for any other
  channel.

## Paper decision and go/no-go (must-fix 8)

**Record/talk only.** The abstract is due 2026-12-01; 237 holds both GPU slots and this line
needs 22–28 GPU-h (drop rule below) plus ~36–40 Lean CPU-h, so no result can be in the abstract,
and no abstract edit will be made by this line. The pre-written sentences (record/talk only) are:

- positive: "In a proof-visible repair loop, seeing the previous code plus the compiler's error
  solves within three rounds at +X pp (97.5% CI …) over the same loop without the error text at
  matched calls; under a λ = 0.3 token charge the gain is +Y pp." If `content_scope` is not
  `content_licensed`, the sentence says "the compiler's text (presence and format at matched
  prompt tokens)" and makes no content claim.
- null: "No detectable effect of the error text at MDE80 y pp (95% CI upper bound z pp) in this
  repair-loop channel."

**Go/no-go.** The full run starts only if the pilot passes its gates and GPUs are free after
237; if the GPUs have not freed by 2026-11-26 12:00 SGT, this cell parks post-deadline. If the
pilot or the window is not clean, the pre-declared drop rule removes Sibling and Foreign and runs
Own/Proof/Cue/Filler at the same per-arm block count (round 1 = 3,304; the co-primaries, which
need only Own and Proof, are unaffected).

## Compute (planned; actual recorded at completion)

| | |
| --- | --- |
| GPU | pilot 600 blocks ≈ 1–2 GPU-h; full run E[14,055] (max 14,754) blocks ≈ **22–28 GPU-h** at the measured plan+code rates (drop rule: ≈ 15–19 GPU-h); one 1-GPU job per (round, bank), within the two-GPU cap |
| Lean | no re-diagnose (captures frozen from 237); verify ≈ 36–40 CPU-h at 6 workers over three rounds (per-block diagnostics captured in the same compiles) |
| CPU | prepare/populate/freeze/analyse minutes; self-test seconds; no GPU reservation before the pilot gate |
| storage | work folder outside Git; disposable cache ≈ 3.41 GB staged once and removed |

## Files

| File | Role |
| --- | --- |
| `PLAN.md` | this design |
| `CRITIC_FIXES.md` | finding-by-finding resolutions from the two critic passes |
| `leansignal/studies/rloop.py` | prepare, populate, freeze, generate (pilot + rounds), verify, analyse, self-test |
| `freeze.json` | module/plan/inputs/work-inputs/population/draw/unit hashes; committed before generation |
| `population.json` | the fixed 826 attempts, the 7 exclusions, the 788-subset check, draws, units, pilot subset |
| `dev_log.md` | what ran, where, raw log paths, gate readouts, cache retention |
