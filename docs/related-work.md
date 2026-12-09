# Related work and comparison requirements

What the closest work already shows, and what this study must therefore measure or report. A
claim is only ours if the comparison below is in the record; a number from someone else is quoted
with its caveat, never merged into our results.

## Workshop framing and revision after a failed check

A failed check is one bit; the literature splits on what it should change. **Routing**
(2606.04883) chooses between continuing and restarting from a new breakdown and is the nearest
cost-aware decision rule; our claim is the matched-token, final-block comparison it lacks. BFS-
Prover-V2's planner gain and Maestro's replanning are published counter-cases in step-level
search, so the narrow claim is "on whole-proof Lean sampling, at matched generated tokens,
re-formalising a random own attempt is as good as re-formalising the failed one"; never "a new
plan is not the revision that helps". **Retry and hindsight** (2610.22698) already finds no
resolved advantage of a correct diagnostic over a wrong one without the failed proof, and no
feedback condition beating instruction-only resampling; our 213 is the whole-proof,
matched-token, message-only version and reports its result either way. **Veritas** (2606.19399)
prices Lean's messages at 4-5 of 244 theorems when the verified prefix and goal are shown, so
319 is the code-visible test of that cell. **Cheaper generation** (EconProver 2509.12603, SCOPE
2610.08319, diffusion-based provers) is the published family for cheaper draws; the head-to-head
with re-formalisation is ours, and 178's non-CoT gain is development-only until 214 decides it.
**Verifier cost** is not binding until 215 measures it: report generated tokens, Lean CPU-seconds
and verifier calls per solved theorem side by side (2610.21881, ProofServe, 2610.02488); if only
tokens are measured, say "we also report verifier cost", not "the verifier is the binding
resource". No borrowed number enters the paper without its source caveat: BFS's +8.98 pp has no
seed count, ProofServe's 1.24x is one comparison at one resource point, 2610.21881's 4.2x is a
training-throughput figure.

## Re-formalisation, plan redundancy and the headroom ledger

The question is whether a new plan buys more than a new formalisation of the same plan.
**DSP** (2210.12283) and **PlanSearch** (2409.03733) predict new plans do; **166/176** test the
opposite at equal generated tokens, so both must be reported per theorem, with the reused prefix
once free and once charged (2610.22698's result changes with the accounting). Copying must be
measured (exact and near-copy at similarity >= 0.9) as 2610.22698 does. Feedback relatives
(Magenta, Goedel-Prover-V2 self-correction, LEAP) use compiler feedback and are named, not
compared numerically. Plan correctness needs labels (FATE's rates are expert-graded); a
Monte-Carlo plan/formalisation split is a resampling estimate and is called that. Any
salvageable-plan signal is scored within theorem against a difficulty baseline (2609.03436,
2611.06372). The **headroom ledger** states the perfect-verifier and exchangeable-prior
assumptions (2411.17501, 2611.06372), cites the published instance beside each row (2609.03436,
2607.28576, 2610.22698, 2605.19228, 2410.20274), and claims the tally and the Lean measurements,
not the slogan.

## The prover's own false conjectures: repair, splicing and false claims

**154** asks whether a prover's internal state flags which of its own intermediate `have`s are
false, beyond text, length, confidence and a base LM, including lemmas automation cannot refute.
**Repair** relatives: Hilbert, ProofCompass (2507.14335), MechMath (2603.24465), APOLLO
(2505.05758), Sorrify, Goedel-Code-Prover; step-anchored ones are EBFS (Li et al., EMNLP 2026, +3.2 ProofNet / +1.9 miniF2F), *Fix, Not Just Resample* (2610.26942, first repair 84-96% of the gain) and BlueprintRepair (2607.28110, local edits cheapest per solved state). Kept-prefix-below-error is partly published; the whole-proof low-probability anchor is not, so a repair claim here factors the anchor (error vs mark vs uncertainty) and charges kept-prefix prefill separately. **Splicing** across attempts: APOLLO's unique-`have`
pools, ProofCompass's verbatim reuse, ProofAug (2501.18310). **False vs hard:** FormalMATH's
negation filter yields 1.6%; Seed-Prover 1.5 and Goedel-Architect refute at a budget; Maestro
accepts a compiled negation as a label; `quickcheck`/Plausible and an automation portfolio are
the cheap-refuter floor. Required comparison: prompted-LLM judges (Hilbert/ProofCompass/MechMath
style) and the prover's own forfeit judgement as baselines; one sample of the prover on the
negation at matched budget, held out from the label; text/TF-IDF (FormalIn's margins are 0.1-0.2
at most), length and token-confidence controls; and labels only from compiled certificates, never
LLM verdicts. Any abort-on-false-`have` claim is scored against plain resampling at equal tokens
(repair conditioned on failures loses to it, 2610.22698), and ProofNet# stays sealed.

## Lemma-level consensus

**144/160** test whether agreement between independent whole-proof attempts on intermediate
`have`s, against kernel labels of each lemma's truth, can choose which lemmas to prove or splice.
The closest work is informal-maths **SCA** and **ConsensusBench**: agreement over unfiltered
samples can fall to about 0.5, which is exactly stage A's main risk. Where a theorem has
kernel-proved attempts, report a correct-anchored variant too (agreement with lemmas stated in
passing attempts — SCA/ConsensusBench's design with free kernel labels); stage B targets unsolved
theorems, where no anchor exists. Baselines: Seed-Prover 1.0's proof rate, per-`have` compile
status (2606.20068's first-error label), closability by automation, token confidence, lemma length
and position. Lift lemmas mechanically `extract_goal`-style, keeping the context and earlier
`have`s as hypotheses (AXLE); Hilbert's LLM premise selection can change a lemma's truth. The
defensible claim is the formal counterpart of SCA/ConsensusBench: label-free, within a theorem,
against kernel labels; a frequency-ranked lemma pool alone is partly anticipated.

## Theorem-level allocation and difficulty signals

**051/107/236/268** ask whether a model's state reads theorem difficulty before any attempt,
and whether that read allocates checks better than round-robin. Closest work: **DeepConf** for
confidence over reasoning traces; difficulty prediction for allocation (2611.06372, with
round-robin optimal only under a perfect free verifier, independent attempts and an exchangeable
prior); **2609.03436**'s pre-registered within-problem null and its within-problem reconstruction;
**2607.28576** (Sample More, Reflect Less: 36 comparisons, none better, self-inspection negative);
**2605.19228** (consensus near-random); **2411.17501** (coverage bound from imperfect verifiers);
**2410.20274** (library learning); repeated-sampling coverage scaling (2407.21787). Required
comparison: a free statement-text reader and a prompt-length order beside the learned score, at
the same check budget and the same theorem unit; a base model's read of the identical prompt as
the "is it prover knowledge?" control; and clean-subset and near-duplicate checks (below). The
between-theorem read is a difficulty description, not evidence of self-knowledge, and the
within-theorem null is a null at its stated power.

## Hidden-state signals of where a reasoning trace fails

**361** asks whether the prover's own hidden state marks the step Lean rejects. The
closest work is **Subhnil, Belkhiter, Miehling, Lindström and Daly (2026), "Effectiveness of
Hidden-State Probes for Localizing Reasoning Failures"** ([arXiv
2610.22046](https://arxiv.org/abs/2610.22046), NeurIPS 2026 InterpScience workshop): on
Qwen3-4B/8B math traces it trains probes on final labels, rollout values and the *pit step*
— the first step at which the best reachable continuation value (the maximum rollout
success rate over the rest of the trace) falls to 0.1 or below, so one success in 16 still
counts as unrecoverable. Its confidence probe detects a wrong answer (0.81 AUROC), but **no
single tested probe locates the pit step better than a rule based only on trace length**
(4B pointer probe: 0 of 10 runs; 8B value probe below the length rule in all five seeds);
the five-probe ensemble beats the rule under inverse-frequency weighting (+0.026, 95% CI
0.002-0.050) but not under uniform weights (+0.017, -0.007 to +0.040). Changing the probe's
training design reverses the failure-type ordering at 8B (AUROC 0.76 vs 0.40). A
localisation claim here must therefore beat a position/length rule, not only chance; 361's
read is between attempts, and the planned within-attempt test uses a position-adjusted
baseline. The label differs: Lean's first error line is a definite verifier label, not a
rollout-defined pit. The detection literature that paper names — Azaria and Mitchell (2023),
Marks and Tegmark (2024), Kadavath et al. (2022) — probes statement truth or answer
correctness. 361's read is level with proof length alone: the state is a thin,
length-confounded correlate, not a locator
([record](../experiments/361-step-states/README.md)).

## Attention at the rejected step

**386b** reads the prover's attention at Lean's rejected line; its
[closest external work](../experiments/386b-failure-attention/README.md#closest-external-work)
holds the citations (Lookback Lens; Attention-Graph Curvature) and the per-head baseline a
later usability claim must add. No published read of a Lean prover's attention at its
rejected line was found on 2026-11-27; repeat the search before any novelty claim.

## Scope, contamination and what is left

- **Contamination.** miniF2F-test has public solutions; **131** audits statement-level
  near-duplicates in five public Lean corpora and reports the signals on the 72 statements with
  none. Exposure through the provers' unreleased training data is not excluded, and the record
  says so.
- **Scale.** Two 7-8B provers; one 32B probe (167) is inconclusive at its pre-declared margin.
  No claim beyond small provers.
- **Search limits.** Keyword search misses quotes and OR; OpenReview ICLR 2027 and NeurIPS 2026
  lists and Google Scholar were reached through a search engine only. Repeat the search before
  any new claim of novelty.
- **Dropped sources.** The DeepWiki "replanning prover" page (HTTP 429), a 2026 blog on the
  economics of verified software, and the non-peer-reviewed cost-theoretic note
  (`github.com/anetigone/cssc`) are theory or unreachable and are not cited as prior measurement.
