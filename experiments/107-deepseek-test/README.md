Replicated on sealed miniF2F-test with a second prover family (DeepSeek-Prover-V2-7B, every head fitted on its contaminated valid bank, analysis frozen and run once): neither primary says which attempt fails (DeepConf 0.542, 90% 0.489-0.594; probe 0.532, 0.481-0.580; 58 mixed theorems, power 1.00), and the prompt state separates never-solved theorems at 0.933 (0.896-0.966), beyond length and source (+0.124) and `STE:cv` (+0.083, 0.047 to 0.123). But Goedel-Prover-V2-8B's prompt state (0.969) and Goedel's own pass rate (0.979) read DeepSeek's failures better than DeepSeek's own state does, so difficulty is shared across provers and no self-knowledge is claimed.

# 107: DeepSeek-Prover-V2-7B on sealed miniF2F-test

Record 107 (freeze) and (run).
Status: **done**. Record: [plan](PLAN.md) (frozen, no
amendment), dev log, outputs [test.json](test.json) and
[test-extension.json](test-extension.json), [pool.json](pool.json) (K = 16),
[screen-test.json](screen-test.json) (proceed), dry runs at K = 8 and
K = 16 on valid, [power.json](power.json).

## Question

Does the dissociation 051 confirmed for Goedel-Prover-V2-8B hold for a
prover from another family on the same sealed split? Within theorems: no
useful signal (C4 as an equivalence). Between theorems: a strong
prompt-only signal beyond the statement (B1-B3). The declared
cross-prover rows ask whether DeepSeek's own prompt state reads its
failures better than other models' states or another prover's measured
difficulty.

## What was done

054 generated, verified (016 policy) and prefilled DeepSeek's valid and
test banks (244 x 16 each) and ran the frozen test screen once: proceed
([054](../054-second-prover/README.md)). This task then,
(all nine pinned script hashes and the exclusion list match `freeze.json`):

1. Ran the three self-tests (pass) and the sample-count rule: every valid
   theorem has samples 0-15 generated, verified and featurized, so
   **K = 16**.
2. Reran both dry runs at K = 16 on DeepSeek valid, as the dev log asked
   (valid only, not evidence). They ran without error; nothing changed.
3. Ran the two frozen analysis commands of the plan **once**, unchanged.
   No DeepSeek test number was read before them.

- Machine: login-2, user systemd units, study container, 4 CPU threads.
- Cost (this task): the test run took 1:07 wall and 80 CPU-s
  (`dissociation_test.py`), and 1:26 wall and 133 CPU-s (extension); peak
  RSS 3.4 GB. All ten units summed (self-tests, pool rule, four dry runs,
  test run) used 511 CPU-s (user + sys). No GPU, Lean or API.
  Upstream cost (13.4 GPU-h, Lean verification) is in
  [054](../054-second-prover/README.md).

## Results (all frozen rules)

Test bank: 244 x 16, pass@16 0.734 (pass@1 0.581). 65 never solved,
94 mixed, 85 always (Goedel: 45, 123, 76). 58 mixed theorems at risk at
4,096 tokens.

| Rule | Result | Verdict |
| --- | --- | --- |
| Power rule (detection at AUROC 0.70 on test's own labels >= 0.80) | 1.00 at 58 mixed theorems | null not downgraded |
| C4 null (both upper 90% bounds < 0.60) | DeepConf 0.542 (0.489-0.594), probe 0.532 (0.481-0.580) | **holds**; the stronger two-sided null holds too; C4 not supported |
| B1 prompt (layer 23) lower bound > 0.75 | 0.933 (0.896-0.966) | **holds** |
| B2 prompt minus S > 0 | +0.124 (0.080 to 0.173) | **holds** |
| B3 prompt minus `STE:cv` > 0 | +0.083 (0.047 to 0.123) | **holds** |
| Replicated (null and B1, power rule) | | **replicated** |
| Within families, prompt minus `STE:cv` (reported) | +0.119 (0.052 to 0.207) | not a gate |
| Never vs mixed (reported) | prompt 0.894, S 0.716, `STE:cv` 0.768 | |
| Unlisted 160 (sensitivity) | within: DeepConf 0.553 (0.499-0.603), probe 0.555 (0.509-0.603), **inconclusive**; B1-B3 hold (B3 +0.128, 0.074 to 0.190) | see interpretation |

**Declared secondaries** (outside the B sequence):

| Row | Result | Label |
| --- | --- | --- |
| (a) Goedel's prompt state on DeepSeek's never-solved | 0.969; own minus Goedel −0.035 (−0.069 to −0.004) | **Goedel above own** |
| (a) Qwen3-8B's prompt state | 0.893; own minus Qwen +0.040 (0.008 to 0.077) | own above Qwen |
| (b) minus Goedel's 16-sample test pass rate | 0.979; own minus it −0.045 (−0.082 to −0.011) | **Goedel's pass rate above own** |
| (b) never-solved overlap | DeepSeek 65, Goedel 45, both 42 | |
| (c) 5-fold refit on test: prompt | 0.940; refit minus valid fit +0.006 (−0.017 to 0.032) | no fit shift |
| (c) refit prompt minus `STE:cv` | +0.066 (0.027 to 0.111) | |
| (c) refit Goedel state; Qwen; S; `STE:cv` | 0.944 (−0.025 vs valid fit); 0.889; 0.841; 0.874 | |
| (c) refit within probe (not a C4 test) | 0.447 (90% 0.394-0.502) | |
| (d) A1 M1 minus U at 10% | +33.0 (19.3 to 44.4) | **holds** |
| (d) A2 M1 minus S+L at 10% | +11.4 (5.6 to 15.6) | **holds** |
| (d) M1 minus M_STE at 10/20/30% | +12.5 (6.3 to 16.9); +6.0 (2.8 to 9.1); +5.3 (2.2 to 7.2) | descriptive |
| (d) M_STE minus S+L at 10/20/30% | −1.1 (−2.8 to 1.8); −2.5; −3.4 | descriptive |
| (e) never-solved share, test minus valid | DeepSeek +0.057 (−0.016 to 0.131); Goedel +0.012; difference +0.045 (−0.053 to 0.148); Fisher p 0.17 | descriptive |

Reported, not tested: at 20% M1 beats U by +6.6 (2.9 to 10.6) and S+L by
+3.5 (0.5 to 6.3); at 30% by +3.2 (−0.8 to 6.8) and +2.0 (−0.2 to 4.1).
The oracle's headroom over U is +49.8 at 10% and +20.7 at 20%.

## Interpretation

The two claims 051 confirmed hold for a second prover family, with heads
fitted on a bank the prover was trained on. Within theorems, both
primaries sit inside the ±0.10 margin on 58 mixed theorems, with
detection power 1.00 at AUROC 0.70. Between theorems, DeepSeek's prompt
state clears B1-B3, and the refit (c) shows no loss from the contaminated
fit (+0.006). So the contamination risk the plan named did not
materialise in these rows.

The cross-prover rows deflate any self-knowledge reading, as the frozen
reading of (a) and (b) says. Goedel's prompt state, given a head fitted
on DeepSeek's valid labels, reads DeepSeek's never-solved theorems better
than DeepSeek's own state (0.969 against 0.933). Goedel's measured pass
rate does better still (0.979), and 42 of Goedel's 45 never-solved
theorems are among DeepSeek's 65. Qwen3-8B's state is below DeepSeek's
(+0.040). Combined with 051's B4 for Goedel, this says the signal is
which miniF2F-test theorems are hard for 7-8B provers, read from the
statement by a prover-trained LM at least as well as by the prover that
fails them. It is not a prover's knowledge of its own limits. Whether
Goedel's edge comes from being the stronger prover or from having been
distilled from DeepSeek-Prover-V2 is not separable here.

The allocation secondary replicates at 10% (+33.0 over round-robin,
+11.4 over failed-draw lengths). Unlike Goedel, at 20% DeepSeek's prompt
signal still beats failed-draw lengths (+3.5, 0.5 to 6.3; reported, not
tested). The statement-only prior M_STE does no better than S+L, so the
allocation gain needs the LM's prompt state, not the statement readers.

**Unlisted sensitivity.** On the 160 theorems without public solutions
the between-theorem rows hold, but the within-theorem null is
inconclusive: both upper bounds are 0.603, just above 0.60, and the
probe's 90% interval (0.509-0.603) lies above 0.5. The headline decision
uses all 244 theorems as frozen, and this row changes no decision, but it
means a small within-theorem signal (AUROC about 0.55) on DeepSeek's
unlisted theorems is not excluded. It is still inside what the paper
calls not useful (DeepConf 0.553, probe 0.555), and no aborting policy
was tested.

**Does not show.** One more prover on the same 244 theorems: the
cross-prover rows describe this benchmark's difficulty structure. Heads
fitted on valid are held fixed. DeepSeek's context (32,768) differs from
Goedel's (40,960). The equivalence claim covers the two primaries at
4,096 tokens only.

## Next

- Paper: DeepSeek is in the abstract, Results and Limitations.
- Whether Goedel's state reads DeepSeek's failures better because it is
  the stronger prover or because it was distilled from DeepSeek-Prover-V2
  would need a third prover family; not planned in the window.
- The encoder copy (`work/leansignal-encoders/all-MiniLM-L6-v2-1110a243`)
  and 107's scratch folder were deleted after this run (dev log).
