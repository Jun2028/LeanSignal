# 338: an assortment of proof-search signals, by decision

**Synthesis (final, 2026-11-30).** AUROC: chance a score ranks a positive above a negative (0.5 = chance). "No detectable effect" means the tested cell at its power, not everywhere. A **bank** is a theorem set at a fixed attempt count; a **plant/sibling** is a same-theorem passing attempt at the same position; **valid** is development, **sealed** held out. Every number below ties to its verified record in `experiments/`. A refused line is one row in this assortment, not the frame: each row answers a different decision.

| Level | Signals tested | Result |
|---|---|---|
| Theorem: will it be solved? | prompt hidden state, statement reader, base model | 0.92-0.93 sealed, but it reads difficulty |
| Attempt: is it correct, which to keep? | whole-output confidence variants, probes, length, end-state reader, pool agreement, Lean messages | the model's own signals near chance; pool agreement 0.62-0.67 |
| Step: where does a proof break? | log-probability, entropy, margin (one distribution), hidden-state shift, attention, cross-reads | clear marks at the refused line |
| Search decision: where to spend the next sample or check? | likelihood-guided allocation, repair choice, error text as guidance, negation checks | allocation gain bounded below the 5-point bar (tactic) / none established (repair); error text helps a rewrite but loses to a fresh draw; negation is sound and separate |

## Theorem

**Across theorems, the prompt's hidden state reads difficulty, not self-knowledge.** Never-solved vs solvable 0.920/0.933 sealed, over the statement reader by +0.061/+0.083 (051/107). An untrained base model is level (0.905 vs 0.939; 086); training-data exposure is not excluded. The theorem is legible before any attempt.

## Attempt

**Within a theorem, model-internal reads rank attempts weakly.** Over the whole output they are at chance (0.459/0.490; 0.472/0.465 over 77 sealed; 0.542/0.532 over 58). Over the exact proof body: **0.543 (0.514-0.573)** over 215 mixed theorems, two sealed provers (365), level with length. Whole-output confidence variants tell the same story on initial responses: within-theorem concordance 0.460-0.556 over 48 mixed groups (402). Worst-line minimum: 0.541/0.533 sealed; adding internal ranks to pool agreement moves one-check selection **+0.8/0.0 pp, NOT CONFIRMED** (395).

**The pool ranks attempts.** Keeping the proof most like its siblings (5-word-shingle Jaccard, label-free) scores within-theorem AUROC **0.623** (sealed Goedel), **0.669** (sealed DeepSeek); pooled solved gain +7.7 pp (2.7 to 12.5; 340). Decontaminated 0.647/0.690; length-adjusted 0.590/0.629. Eight samples and one check capture +7.1/+9.9 pp (341). **Selection after the pool, not generation.** Length alone 0.562 (0.523-0.599; 165) and the end-state reader 0.585 (lower 0.529; 130) rank a single attempt; acting on length does not pay (longest 55 of 121, shortest 69; 348).

## Step: where the signal lives

Nats are natural-log units; ratios compare failure with sibling (1 = no difference); intervals resample theorems. The 386 map's three marks are read on the map's own pairs by 394.

| Signal | Unit | What was measured |
| --- | --- | --- |
| token log-probability at first-error line | attempt, position | paired vs passing sibling: -0.078 to -0.103 nats; refused tactics -0.095 to -0.134, open-goal summaries +0.005 to +0.021; at the line, not +3 lines (386). Within the same proof (same tactic word, length within 2 tokens): refused line **-0.190 nats** below its own accepted lines, the matched accepted line +0.072 above references; pre-declared contrast -0.262 (390). |
| token mark at later error lines | attempt, position | repeats: -0.079 nats at later sites, -0.110/-0.107/-0.061 at k = 1/2/3+ (386p, read in 398). |
| hidden-state shift at first-error line | attempt, position | +8.3-15.2% vs sibling at the deepest layer; above in 16/16 cells; refused steps carry it (5.9-20.0%), open-goal summaries do not. Within-pair marks: mark in 71-76% of refused-step pairs, state shift in 62-68%; near-independent co-occurrence (44-50%); with line and prefix length fixed, -0.12 to +0.04 including zero (386/387/389). |
| hidden-state shift at later sites | attempt, position | shallower later: Goedel later ratio **0.881x (0.817, 0.943)** at k > 1, k = 1 at 1.000; DeepSeek 0.972 (0.935, 1.014), includes 1. Position-nearest accepted line does not account for the dip (398). |
| attention at first-error line | attempt, position | deepest layer 47-63% on the preamble, 0.2-1.0% on the statement; at the line +0.008 to +0.023 to the preamble (all five banks), off the transcript (386b). |
| attention at later sites | attempt, position | sign differs by reference: vs the same attempt's earlier accepted lines, preamble **-0.0062 (-0.0088, -0.0034)**, own distant transcript +0.0180 (n = 868); vs the nearest accepted neighbour +0.0019 (n = 608). A different question from the first-error vs-sibling cell above; never pooled with it (398). |
| attention x token cross-read | pair | joint share vs product of marginals: Goedel **+0.051/+0.053** (lower bounds above zero), DeepSeek +0.018/+0.000 (include zero). Primary verdict **not resolved** (2 of 4 banks above zero is neither rule). Partial r holding own-prefix and line length: Goedel -0.338/-0.278 (exclude zero), DeepSeek -0.102/-0.015 (include zero). Pooled +0.035 is reading only (394). |
| state x attention | pair | excess +0.018/-0.006/-0.019/-0.002 across the four banks, every interval includes zero; partial r -0.105 to +0.045, all include zero: **no detectable dependence** (descriptive, not a separateness claim) (394). |
| mode, depth, cascade, repair | failure | token mark separates tactic-failed from unsolved-goals (**-0.143/-0.109/-0.133/-0.116** nats; entropy +0.11 throughout). Depth gradient weak and sealed-bank only (logprob rho -0.175/-0.220 sealed; valid includes zero). Rescue by diagnostic class is null (pooled tactic 12/124 vs unsolved 7/94, intervals overlapping); mark-rank AUROC vs rescue 0.372-0.557, every interval includes 0.5 on only 102 of 826 joins: an underpowered null, not a bound (396). |
| 32B step marks (dev banks) | attempt, position | ProofNet# tactic-failed within-attempt gap **-0.031 (-0.052, -0.013)**, paired delta -0.091 (-0.124, -0.068, n = 40); miniF2F tactic n = 6 (below the 30-attempt floor). Proof length strongest ranking row both banks (0.654/0.693); mean confidence at chance; prompt layer-48 norm 0.801/0.887 (part length: correlates -0.56/-0.46 with prompt tokens). First-4,096-token window only, no state channel, no sealed 32B (401). |

## Search decision

| Decision | What was measured | Result |
| --- | --- | --- |
| likelihood-guided allocation | 1,888 tactic searches, 236 validation theorems; four policies share one likelihood-ordered frontier, extra quota and caps (402) | higher-likelihood **+1.27 pp (-1.69, 4.45)** vs random, lower **-1.91 (-4.87, 0.85)**; both upper bounds below the 5-point bar. Random 251/472 (53.18%), uniform 249, lower 242, higher 257. |
| repair-parent choice | 67 unsolved theorems, 304 failed parents, 3 fresh repairs each; utility vs uniform 6.38% (402) | higher concentration **+1.08 pp (-2.74, 4.93)**; attention heads vs matched rescoring **-1.99 / -0.50 pp** (two scorers, same bank). Recipe replication (1,824 requests): Pro concentration +2.53 pp (family -3.52 to 8.79), difference in benefit +2.61 (-4.64 to 9.99): inconclusive. |
| error text as guidance | attempt | own text vs bare cue -0.19 pp (MDE 1.38); free plan +0.13 pp (MDE 1.30; 213/237). A one-rewrite pass with the message reaches 6.1% from 2.8% (+2.66 pp over filler), still below one fresh draw ~10.5% (319). |
| negation checks | check | sound verdict: 10 of 60 audited-false (16.7%), 0 of 60 true controls. After 16 failures, 8 negation checks certify 8/60 false against 1/188 resampled (13.3% vs 0.5%; posterior 0.969 at the audited 19.5% false share; 368). At equal tokens negation wins once the false share exceeds **3.8-5.1%** (k = 5-8 by yield; 5.3-7.0% by tokens; 397). Stopping after 3 non-goal draws saves 38.5% (k = 8) / 50.1% (k = 16) of checks. Four current-audit-false statements: **0 of 4 refuted at 16 attempts** (0-60.2%), 64/64 verified (376). |

## Can / cannot (at the tested power)

The prompt-state difficulty estimate, the pool rule, the step marks, and the priced disproof channel stand. Nothing names the winning attempt from the model's own signals (lemma 0.535, sketch 0.507, error-count 0.546), recovers falsity passively (0.534 against a 0.70 bar; 197), or turns error text into better search than a fresh draw. Tactic allocation is bounded below the 5-point bar and repair-parent choice shows no established gain. The later-line dip, cross-read non-resolution, and 32B difference stay open puzzles.

## Open cells (not results)

- **Prefix resampling (400):** frozen `HURTS` (-24.5/-21.5 pp), but capped at 8 draws and 31%/36% of fresh tokens, so matched tokens were never tested (`experiments/400-prefix-resample/README.md`). Open, draw-capped cell.
- **Second-prover negation:** dropped (2026-11-29); not run.
- **32B internals on GPU:** not run (single-GPU engine; 32B needs ~64 GB against 48 GB). Carry 401's dev-bank read with its limits.
- **Next whole proof (319 held-out read):** not planned; the message read stays below one fresh draw.

## Compute

CPU-only synthesis: no GPU, generation, Lean or API call. Records price their own compute.
