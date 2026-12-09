# 345: where does proof-text agreement live — tactic choice or statement echo?

Descriptive, pre-registered (`PLAN.md`, `freeze.json`) mechanism ablation of
340's `text5` on the sealed miniF2F-test banks (same 340 population: 16
samples, mixed theorems only). `text5` reproduces 340 exactly on both
banks (Goedel AUROC 0.623, +5.3pp, 80/121; DeepSeek 0.669, +10.7pp,
67/94), so the instrument matches. Two restrictions discriminate the
mechanism (why agreement works):

| feature | Goedel 121 mixed: AUROC / policy | DeepSeek 94 mixed: AUROC / policy |
| --- | --- | --- |
| `tac5` (tactic-keyword-only stream) | **0.532 / −0.5pp (−7.4, +7.1)** — chance | **0.632 / +11.7pp (+4.2, +18.9)** — keeps the gain |
| `nostmt5` (statement tokens deleted) | **0.574 / +7.0pp (+1.0, +13.3)** — keeps, policy resolved | **0.644 / +9.6pp (+2.7, +16.2)** — keeps |
| `support` (lemma control) | 0.506 / −2.9pp | 0.580 / +4.3pp |
| `body` (negative-length control) | 0.577 / −15.3pp (harmful) | 0.562 / −18.1pp (harmful) |

Tactic-stream coverage is 0.958 (Goedel) and 0.944 (DeepSeek) of loaded
attempts, so the Goedel `tac5` null is not a sparsity artifact.

## What it means

- **Statement echo is ruled out on both banks.** Deleting every token that
  appears in the theorem statement leaves the policy gain intact on both
  (indeed resolved on Goedel, where the full text is not). Agreement is
  proof-body agreement, not the attempts echoing the statement.
- **Tactic choice alone is not the mechanism on Goedel.** Restricting
  shingles to the tactic-keyword stream drops ranking to chance (AUROC
  0.532, policy −0.5pp). The signal lives in the remaining proof lexemes —
  identifiers, constants and literals, i.e. the applied content, not the
  tactic skeleton.
- **On DeepSeek, tactic agreement alone carries the gain** (0.632,
  +11.7pp, at least the full-text policy). The two provers differ in
  where the agreement signal lives; a single mechanism story ("shared
  idioms" or "correct reasoning") is not supported across both.

## Caveats

- Descriptive ablation; no head is selected and nothing here enters
  `paper/` without a fresh frozen confirmation.
- `tac5` and `nostmt5` are different statistics from `text5`, so their
  AUROCs are not nested tests; the comparison is against chance and
  against the `text5` policy.
- One pool size (16), sealed miniF2F only; the Lean Workbook bank is not
  re-read here.

## Reproduce

```bash
python3 -m leansignal.analysis.attempt_mechanism freeze --out experiments/345-mechanism/freeze.json
python3 -m leansignal.analysis.attempt_mechanism analyse \
  --freeze experiments/345-mechanism/freeze.json \
  --out experiments/345-mechanism/analysis.json
```

## Compute

CPU only. No GPU, Lean, API, generation or model call; the read re-reads
saved generations and verifier verdicts from the frozen sealed banks.
`freeze` took a few seconds; `analyse` took ~2 min wall (2000-rep
theorem-clustered bootstrap, single core) on the GPU cluster's login node. Storage
is this folder plus the freeze.
