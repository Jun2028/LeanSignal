# 319 (E5, R-loop): does the failed check's text change the next whole proof?

**[Record]** `experiments/319-rloop/` (record 319). The design is frozen before
any generation; E held the prefix fixed and hid the failed block, 237 freed the plan and still
hid it. This experiment fills the next cell: the model sees the previous proof's Lean code and,
in the Own arm, the compiler's text about it, and rewrites the whole proof (round 0 of a
stop-on-pass loop; the three-round loop was not run).

**Result (2026-11-28, one frozen read on 2,478/2,478 verified blocks).** With the failed code
visible, showing Lean's message raises a one-rewrite pass from **23 of 826 (2.8%)** to **50 of
826 (6.1%)**: **+3.27 pp (97.5% 1.41 to 5.26), HELPS**, at a prospective (design) MDE80 of 2.43
pp. A length-matched neutral passage gets 28 of 826 (3.4%), so **+2.66 pp (95% 0.86 to 4.56) of
the gain survives the length control and the message's content is licensed**. The frame as a whole
is still a worse buy than a redraw at one call: the pre-read forecast says one fresh draw from
the same statement passes 86.4 of 826 (95% predictive 72 to 101; the 319 post wrote 73, MLE
variant 66.0), and at equal token charge neither arm clears the redraw on either bank. The message
narrows a gap; it does not close it.

## Design in one page

- **Population.** E's 826 pooled failed attempts with a non-empty captured diagnostic (248
  theorems, `goedel-minif2f` 278/101, `goedel-proofnet` 548/147). Population digest
  `cdfdd12b…`; the failed code is reconstructed from the banks' gen rows and the diagnostic is
  237's frozen re-capture. Seven empty-capture attempts are excluded by name in
  [population.json](population.json).
- **What ran.** The **reduced one-round cell** ([AMENDMENT-4](AMENDMENT-4.md)): three arms over
  all 826 attempts, 2,478 blocks — **Own** (previous `full_code` + own truncated diagnostic),
  **Proof** (the code alone), **Filler** (the code + a neutral passage token-matched to the Own
  prompt, max realised difference 0 tokens). Cue, Sibling, Foreign and rounds 1-2 were not run
  in this window; the full design is in [PLAN.md](PLAN.md).
- **Co-primaries (Own vs Proof, α = 0.025 each).** A, token-charged: solve within a
  λ = 0.3 charge and 3 per-bank output-token units. B, call-matched: solve within one call. In
  one round the two nearly coincide; both are reported. Verdicts use the frozen 1 pp bar, and
  the null (had it been one) would have been "no detectable effect at MDE80 y pp".
- **Content scope (pre-registered).** No "the Lean diagnostic's content" sentence unless the
  95% Own − Filler contrast is positive (point ≥ +1 pp, lower bound > 0); the analysis writes
  `content_scope` from the realised interval.
- **Pilot.** 100 seeded attempts × 6 arms × round 0 with format gates; the pilot finished at
  its 5 h cap with 210 of 592 blocks, and the gates passed (extraction 95.7%, no-code 4.3%, max
  prompt 15,984 tokens; ten rows read by hand). Details in dev_log.md.

## The read

Frozen `analyse --rounds 1 --arms Own --arms Proof --arms Filler`, written to
[analysis.json](analysis.json); the per-bank split, the fresh-draw scoring and the declared
truncation sensitivity are in [read.json](read.json) ([read.py](read.py)).

- **Coverage.** 2,478 of 2,478 scheduled blocks generated and verified, status COMPLETE. Every
  attempt has all three arms.
- **Co-primaries.**

  | | Own | Proof | Δ (pp) | 97.5% interval | verdict |
  | --- | ---: | ---: | ---: | --- | --- |
  | A, token-charged | 50/826 | 23/826 | **+3.27** | 1.45 to 5.30 | **HELPS** |
  | B, call-matched | 50/826 | 23/826 | **+3.27** | 1.41 to 5.26 | **HELPS** |

  The prospective (design) theorem-level sign-flip MDE80 is 2.43 pp (2.802 × null SD, not an
  observed interval); the arms disagree on 45 of 826 pairs (5.45%), and the closed-form MDE uses
  q = 2.72%, half that discordance, giving MDE80 2.28 pp. Both design MDE80s sit below the
  realised +3.27 pp.
- **Length and content.** Filler 28/826 (3.4%): Own − Filler **+2.66 pp** (95% 0.86 to 4.56),
  `content_scope = content_licensed`; Filler − Proof is +0.61 pp (28 against 23), so the
  message's *content*, not the appended-prompt length, carries the gain. The Filler prompt is
  exactly matched to Own on all 826 attempts (mean input tokens 2,464.25 for both; Own is +325.2
  longer than Proof, 2,464.25 against 2,139.06).
- **Per bank.** miniF2F: Own 33/278 (11.9%) against Proof 18/278 (6.5%). ProofNet#: Own 17/548
  (3.1%) against Proof 5/548 (0.9%). The direction is the same on both banks.
- **Goal-state split (95%).** error-only +4.17 pp (2.05 to 6.52; 480 attempts); goal-state
  +5.38 pp (0.00 to 11.11; 93); both +0.79 pp (-1.23 to 2.95; 253). The pre-registered scoping
  rule does not fire (error-only excludes 0; the goal-state interval includes it), so the pooled
  sentence stands.
- **Format and truncation.** Output-cap truncation: Own 79 blocks (9.6%), Proof 64 (7.7%),
  Filler 75 (9.1%); no checkable block 9.6% / 7.9% / 9.1%; near-copy 18.3% / 31.0% / 27.2%;
  plan share of generated characters 50.1-56.2%. The declared sensitivity over the
  695 attempts whose Own and Proof blocks both finished is **+3.60 pp**, so the truncation
  asymmetry does not drive the verdict.
- **Fresh-draw forecast scored** ([fresh-forecast.json](fresh-forecast.json), fixed before the
  read). Call-matched: 50 and 23 passes are both at or below the 72 threshold, i.e. **worse than
  one fresh draw**. Charge-matched at the study's λ = 0.3: the frozen rule from the posted
  charges is that a rewrite must pass 34.6% (miniF2F) and 4.2% (ProofNet#) at equal charge;
  Own reaches 11.9% and 3.1%, Proof 6.5% and 0.9%. A post-hoc descriptive recomputation from the
  realised rewrite/fresh charge ratios (the realised Own charge divided by the posted fresh
  charge: 1.78 and 0.81) puts the thresholds at 36.2% and 4.4%; it is a sensitivity only. Neither
  arm clears the redraw on either bank. Descriptively, on ProofNet# the Own count (17) is above
  the MLE forecast (14.4) but below the Beta predictive (29.7); on miniF2F it is below both (33
  against 51.6 and 56.7). The forecast's pre-read caveat stands: the 16 bank draws are the ones
  these failures came from, not an independent sample, and a heading-matched fresh arm would sit
  slightly above 10.5% (pre-read forecast
  post).

## What it means

- **The failed check's text carries a real one-step effect in the code-visible frame.** It is
  the project's second positive next-check result, and the first where the text's content is
  separated from its length by a token-matched control.
- **The frame is not thereby a better buy than a redraw.** At one call, one fresh draw on the
  same statement is forecast to solve more (86.4 of 826 against Own's 50), and the charge-matched
  reading agrees on both banks. Whether a *loop* of repairs closes that gap is untested: the
  three-round cell was not run ([AMENDMENT-4](AMENDMENT-4.md)), so this record bounds the
  one-rewrite channel only.
- **It is development-only.** A 2026-11-28 decision closed the held-out test as not
  planned, so the result stands as a scoped one-rewrite-channel positive, and no
  follow-up run is planned.

## What it does not say

- Development banks only, Goedel-ProVer-V2-8B, one prover; no test or sealed bank is read here.
- The one-rewrite task is a new setting: the bank's generation never saw the failed code, and
  the rewrite writes a plan first. The absolute 6.1% is not comparable to the banks' pass@k or
  to E's one-block pass rate.
- Goal-state messages are not separately established at this size (93 attempts), and the "both"
  class is flat.

## Compute

| | |
| --- | --- |
| GPU | **64.49 paid GPU-h actual**: 15.24 first submission + 49.25 resume, from PBS `resources_used.walltime` (four 18 h shards booked, unused reservation reconciled). Ledger 128.86 of 200 paid GPU-h. Pilot 5.02 free-queue GPU-h. |
| Lean CPU | 8 h 8 min 27 s (systemd unit accounting), 6 workers, wall 1:28:11 for 2,478 blocks (257 already verified when the second chain started); disposable verifier cache about 3.2 GB |
| CPU analysis | minutes for `analyse`, `read.py` and the forecast scoring; no GPU |
| model tokens | unavailable (not metered) |
| API use | none |
| storage | work folder `work/p319-reduced` and cache outside Git |
