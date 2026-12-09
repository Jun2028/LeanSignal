# Experiment 291: how much of the sealed check-budget ranking is a free prompt-length order?

**Status.** Design frozen (this file + `freeze.json`) before any `S_len` outcome is computed. One
analysis, CPU only. **Descriptive, post hoc** control on 268's already-opened sealed population —
not a confirmatory test.

- **Question.** 268 replicated 236's check-budget theorem ranking on the three
  sealed test banks: pooled `RANK − RR` **+71.31** (95% +58.93 to +83.01) with 236's out-of-fold
  score (mode A) and **+71.31** (+60.08 to +84.73) with a score fitted on the valid counterpart
  (mode B). The abstract credits those rows to a *prompt-state ordering*. 265's development-bank
  control shows a difficulty-blind **prompt-length** order already gets 48.4 of the 71.4
  check-currency rows, leaving the learned score +23.0 (+11 to +34). 268 reports no length
  baseline, so the attribution is untested on the banks the abstract quotes (drift audit
  finding 3). How many of the sealed rows does the free length order get, and how many does the
  learned score add over it?

- **Population.** Identical to 268 and read through the same door: the three sealed test banks,
  16 saved attempts each with their saved Lean verdicts and prompt-state features — Goedel
  miniF2F-test (244), Goedel ProofNet# test (156), DeepSeek miniF2F-test (244): **644 theorem rows,
  400 unique statements**, 322 pooled checks at `b = 0.5`. `early_abort.load_bank(..., sealed_ok=True)`
  is called only by 268's frozen loader after 268's `check_freeze.py` passes; this record adds no
  new unsealing code and drops no theorem.

- **Policies (as 268; one new parameter-free policy).**
  - `RR` — verifier-only round-robin over 200 seeded theorem orders (the exchangeable baseline).
  - `RANK` — round-robin over 268's score order; mode A (out of fold on the sealed bank) and mode B
    (fitted on the valid counterpart, no sealed label in the fit). Replayed identically to 268.
  - `S_len` — **new here**: round-robin over `prompt_chars` ascending, a stable per-theorem order
    (`prompt_chars` is the statement-only prompt length, observable before generation). The same
    control was defined and run in 265's amendment (2026-11-24) on the development banks, before
    268's outcome; it has no fitted parameter.
  - One check = one saved attempt compiled. Budgets `b ∈ {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`; primary
    `b = 0.5`. The per-theorem attempt permutation is 268's.

- **Contrasts and intervals.** Descriptively, `S_len − RR` (what the free order buys over the
  exchangeable baseline) and `RANK − S_len` (what the learned score adds over the free order) at
  `b = 0.5`, pooled over the three banks and per bank, for both score modes where RANK is defined.
  Intervals use 268's **statement-clustered paired bootstrap** (2,000 replicates, one shared draw
  of the 400 unique statements per replicate, each bank replaying at its own budget scaled to the
  replicate's row count); `S_len` and `RANK` are replayed under the same draws, so the difference
  is paired. The `b`-sweep is reported descriptively.

- **Reading (declared before the run).** No gate and no `POSITIVE`/`NULL` decision: the sealed split
  is already open, so a frozen confirmatory claim is not available. The reading is the two
  contrasts as estimates: if `RANK − S_len` excludes 0, the score adds beyond the free length
  order; if it crosses 0, the sealed ranking gain is **not distinguishable from a difficulty-blind
  length order**, and the paper may not credit the whole 71 rows to the score. Either way the
  abstract's attribution must carry the length baseline; this record supplies the number.

- **Integrity.** `check_freeze.py` pins the analysis module and every primitive it imports, pins
  268's `analysis.json` / `inputs.json` / `freeze.json`, runs 268's own `check_freeze.py` (which
  re-hashes the six banks and feature dirs), and checks the frozen constants. Before any `S_len`
  number is written, the replayed `RR`/`RANK`/`ORACLE`/`PERFECT` solved counts must equal 268's
  recorded `solved_at` at every budget within `1e-6`; a mismatch stops the run. No change to the
  population, attempt permutation, budget, order seed or reading after this freeze.

- **What this can and cannot say.** It can say how the sealed +71.31 decomposes into a free
  observable order and the learned score's remainder, on the exact population and replay that the
  paper quotes. It cannot make that number confirmatory (post hoc on an opened split), cannot
  attribute the length order to difficulty per se (`prompt_chars` is length, not a difficulty
  label), and says nothing about generation cost or about currencies other than the uniform check.

- **Compute.** CPU only, login-1, host Python 3.9 + numpy; the sealed feature caches are warm
  under `work/sealed-ranking/cache` (no new I/O beyond reading them). One analysis:
  three banks × two score modes + the 2,000-replicate paired bootstrap; no GPU, no Lean, no
  generation, no API. Wall, CPU and peak RSS are written to `analysis.json` and the record's
  Compute section.
