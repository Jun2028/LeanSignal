**NO DETECTABLE EFFECT on the primary contrast (own vs foreign diagnostic): +1.32 pp (95% −0.26 to +3.15) at 8 candidate blocks over 248 theorems.** A matched **wrong** diagnostic *hurts* against the bare failure cue (−1.61 pp, −3.38 to −0.05), while the attempt's **own** diagnostic is neutral (−0.28 pp, −1.90 to +1.42); the bare cue itself is neutral against a blind redraw (−0.39 pp, −2.12 to +1.14). The diagnostic is not ignored, but it is the **wrong** one that moves behaviour: a matched foreign diagnostic lowers same-class recurrence and the pass rate, while the attempt's own diagnostic is close to the cue (Recurrence below). Goedel-Prover-V2-8B, both development banks, exploratory; no test bank.

# Experiment 213 (E): what should a failed Lean check change?

- **Question.** After a failed Lean check, does the compiler **diagnostic** change the next block, beyond the bare fact of failure, at equal tokens? Four revisions of one failed attempt, two blocks each: blind redraw `U4` (166's blocks), bare cue `F4`, cue + own diagnostic `E4`, cue + **matched wrong** diagnostic from another theorem of the same bank (`G4`). Primary **E4 − G4**; secondaries `G4 − F4`, `E4 − F4`; `F4 − U4` names the cue effect.
- **Status.** Done.
  - The plan and `freeze.json` were committed **before** any diagnostic or generation (213). One amendment before any contrast: verification anchors block extraction at the appended fence (token-boundary truncation; [AMENDMENT.md](AMENDMENT.md)); arms, prompts, pool and reading unchanged.
  - **Every planned row** was generated and verified: 4,998 rows (4,970 generated + 28 shared copies), 4,998 verify rows, attempt coverage **100%**; one analysis run ([analysis.json](analysis.json)), no test bank.
  - **Provenance.** Text-free reduction 2026-11-24 07:41, after the independent verification (07:03) and the recurrence fix's run (07:40); the JSONs are the distilled record, so `analyse`/`recurrence.py` can no longer be rerun (`work/e/work/TEXT-FREE.json`).
  - A fresh-context critic reviewed the frozen design during generation (23:55–00:07), before any outcome was read (213, 00:07); findings in [AMENDMENT.md](AMENDMENT.md).
- **Pool.** The 833 failed cut attempts of 166's sample: 282 over **101 of 139** miniF2F-valid sample theorems, 551 over **147 of 153** ProofNet#-valid ones; the other 38 + 6 (all first four in-scope attempts passed) carry **no revision contrast**.
  - **7 pooled attempts have no compiler message**, so E4 = G4 = F4 there: 28 shared rows, ≤ 0.85% per arm. **3 more** compiled with `rc = 0` but failed on `sorry`/axiom warnings (`imo_1962_p4/4`, `proofnet_Axler_exercise_7_6/1`, `proofnet_Rudin_exercise_3_20/2`): E4 shows the warning, G4 the foreign capture, and the cue "failed to compile" misleads for all ten (**10/833, 1.2%**); all 12 E4/G4 blocks of those attempts failed, so the primary contrast is unaffected.
- **Design.** 166's attempt prefix, then `F4`: `Your previous final Lean block failed to compile. Write a corrected complete Lean 4 proof.` + heading + fence; `E4` inserts `The Lean 4 compiler reported:` + the attempt's own truncated capture (6 messages / 1,200 chars); `G4` inserts a **wrong** capture from another theorem of the same bank, same pre-declared error class preferred (824/826 class-matched), closest truncated length (median |Δ| 0.4%), seeded tie-break, max reuse 9. The failed block is never shown; the prefix can end 1–2 characters short, but prompts are identical across arms and verification parses from the appended fence.
  - Replay: 166/F2's fresh order, 2 blocks from the next seeded pool draw after each failed fresh attempt that is itself pooled; candidate policy = 8 candidate blocks (4 attempts × 2), charge-free; F2's 4/16-unit budgets × charges 0/0.1/0.3/1.0 are cost secondaries. 200 orderings/theorem, clustered paired bootstrap, 2,000 replicates.
- **Result (8-candidate policy, 248 theorems).**

| contrast | Goedel pooled | miniF2F (101) | ProofNet# (147) |
| --- | --- | --- | --- |
| **E4 − G4 (primary)** | **+1.32 [−0.26, +3.15]** | +2.02 [+0.32, +4.67] | +0.85 [−1.28, +3.45] |
| G4 − F4 | −1.61 [−3.38, −0.05] | −3.48 [−6.62, −1.13] | −0.33 [−2.27, +1.73] |
| E4 − F4 | −0.28 [−1.90, +1.42] | −1.46 [−4.77, +1.69] | +0.52 [−0.51, +2.10] |
| F4 − U4 (cue) | −0.39 [−2.12, +1.14] | −1.19 [−4.53, +1.09] | +0.16 [−1.67, +2.04] |
| E4 − U4 | −0.67 [−2.64, +1.25] | −2.64 [−6.40, +0.35] | +0.68 [−1.36, +2.72] |
| G4 − U4 | −2.00 [−4.09, −0.13] | −4.66 [−8.91, −1.24] | −0.17 [−2.21, +1.86] |

  - **Frozen reading: NO DETECTABLE EFFECT.** +1.32 clears +1.0 pp but the 95% lower bound is below 0; MDE **1.71 pp** (a two-arm **independent** design, 248 clusters, would give a 95% half-width of 8.2 pp; 8.8 pp at p = 0.5), so effects below ~1.7 pp are not excluded. The abstract must say "no detectable effect", not "no effect".
  - **Absolute levels** (mean solved share, [strata.json](strata.json)): U4 32.12%, F4 31.73%, E4 31.45%, G4 30.12%; never-solved stratum (168 theorems) U4 3.0% / F4 1.8% / E4 1.8% / G4 0.6%, mixed (80 theorems) 93.3% / 94.6% / 93.7% / 92.1%. **Token-policy secondaries** (16 units, λ = 0.3): E4 − G4 +0.93 [−0.52, +2.66]; G4 − F4 −0.78 [−2.57, +0.81]; E4 − F4 +0.15 [−1.49, +1.79]; F4 − U4 −1.00 [−2.73, +0.60].
  - **Block level** (pass counts, 564 miniF2F / 1,102 ProofNet# blocks): U4 78/22, F4 90/25, E4 89/21, G4 49/13 — the wrong diagnostic nearly halves the miniF2F pass rate; the own is level with the cue.
  - **Pre-declared error-class split** (block-level, descriptive): shallow tactic-execution E4 5.84% / G4 3.61% (**+2.23 pp**), semantic E4 7.01% / G4 3.78% (**+3.23 pp**); 2610.26942's "mostly shallow" pattern is **not** concentrated in the shallow class here (post-hoc `other`-bucket regrouping +2.39 / +3.38; [class-sensitivity.json](class-sensitivity.json)).
  - **Recurrence secondary** (pre-registered, [RECURRENCE.md](RECURRENCE.md), [recurrence.json](recurrence.json)). Own-class recurrence among failed revisions: E4 **52.3%**, F4 51.2%, G4 **43.3%** (99.4% computable; 224 theorem clusters); **E4 − G4 = +10.16 pp (95% +6.74 to +13.56)**, miniF2F +12.94 (+6.83 to +18.51), ProofNet# +8.62 (+4.59 to +12.74), E4 − F4 +2.88 (−0.66 to +6.53). Both arms see a **class** (G4's matched in 824/826 pairs), so E4 − G4 is own-vs-foreign **content**: the **matched foreign diagnostic changes behaviour and makes the original class recur less**; the own diagnostic is not a demonstrated primer. F4 − U4 not computable. Descriptive only, no GO/KILL; [RECURRENCE.md](RECURRENCE.md) records the `messages`-bug rerun.
- **Relation to prior work.** 2610.22698 reports no resolved advantage of correct diagnostics over wrong-diagnostic controls without the failed proof, or of feedback over instruction-only resampling at equal token budgets; this whole-proof replication agrees — own vs foreign is **not detectable** (+1.32 pp), the wrong diagnostic is *worse* than the bare cue (−1.61 pp), the placebo is not neutral, and E4 − F4 is neutral. LEAP's "revisions do not beat one-shot" is consistent with F4 − U4 ≈ 0.
- **Threats.**
  - **G4 is own-vs-foreign, not correct-vs-plausible.** The wrong capture carries another theorem's goals/hypotheses, so E4 − G4 cannot separate "correct" from "target-coherent"; the next experiment is a **within-theorem** wrong draw: 796 attempts / 1,592 blocks, ≈2.1–2.5 GPU-h, excluded only by the 12 GPU-h cap.
  - **Power.** The frozen ±1.0 pp reading threshold sits inside the noise (MDE 1.71 pp); a small-effect claim needs a larger theorem population. The candidate policy equalises candidate blocks, not prompt tokens; 7 empty captures dilute E4/G4 by ≤ 0.85%; the classifier's `other` bucket is large (25–32%).
- **Compute.**

| | |
| --- | --- |
| GPU (scheduler walltime, one H200) | PBS `XXXXXX`, 1 GPU, **6:17:17** (6.29 GPU-h of 12 allotted); 6:14:44 CPU; 9 h reserve; queue wait ≈ 0 |
| model tokens | generated **13,558,529** output tokens (4,970 blocks); prefilled 31,289,142 input tokens (prompt + prefix + cue/diagnostic, no prefix caching); max_model_len 40,960, max_num_seqs 18, vLLM 0.8.5.post1 |
| Lean (login-2, 3 workers) | diagnose `e-diag`: 833 compiles, 9,880 CPU-s (2.74 CPU-h), 68 min wall; verify `e-verify`: 4,998 rows / 4,829 compiles, 46,203 CPU-s (**12.83 CPU-h**), 5 h 54 m wall (6 h 11 m total). Total **15.6 CPU-h of 80**; peak RSS 104.5 GB (verify), 58.9 GB (diagnose) |
| CPU | sample 1 s; boundary 14 min (study container); match 2 s; analysis 4 m 45 s; test suite 8 m 22 s |
| storage | work folder **4.6 MB** outside Git after the 2026-11-24 reduction (`work/e/work`; 73–76 MB with text/diagnostics before stripping), job snapshot 10 MB; 3.41 GB verifier cache on login-2, removed after use |
| API | 0 paid calls |

- **Next.**
  1. **Within-theorem G4′** (the decisive confound fix): another failed attempt of the *same* theorem with a non-empty capture, same class/length rule; 796 attempts / 1,592 blocks, ≈2.1–2.5 GPU-h, 211 theorems; E4 − G4′ is correct-vs-plausible; E4 − G4 stays the 2610.22698 replication.
  2. Report **fresh vs candidate decomposition** and a per-pool-size breakdown.
  3. A small effect needs a larger population; 248 clusters cannot resolve 1 pp.
