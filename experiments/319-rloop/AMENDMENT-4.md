# Amendment 4: the reduced one-round cell (decided 2026-11-26 11:37 SGT)

**State before this amendment. No reduced-cell sample exists.** The pilot sampled 210 of
its 592 round-0 blocks at the 5 h cap (16:12 SGT) and its partial format gates PASS
(extraction 95.7%, no-code 4.3%, max prompt 15,984 tokens; ten rows read by hand, clean).
No pilot pass rate, q or primary sample was read before this amendment: the gates above
are the frozen format gates, and `analyse --pilot` has never been run on pilot rows.
The reduced cell's own primary sample does not exist yet, so this amendment is frozen
before it, as the memo requires.

## Why

The full design cannot fit the window. The measured GPU-cluster rate (77.8 tok/s at width 4;
6,772 tok/block = 87.0 GPU-s/block) makes the full 4,918-block round 0 about 119 GPU-h
and the whole design 250-300 h, against a paid window that closes 2026-12-02 20:00 SGT.
The reduced cell is about 60 GPU-h of generation. It extends the plan's own drop rule
(the pilot in, Cue/Sibling/Foreign out if the window closes early) instead of
inventing a new experiment.

## What it is

- **Round 0 only, arms Own / Proof / Filler, all 826 attempts: 2,478 blocks.** Cue,
  Sibling and Foreign and rounds 1-2 are postponed past the deadline. The three-round
  loop's co-primaries (solve-within-3; token-charged budget over three rounds) are not
  run in this window.
- **Primary: Δ₀ = P(rewrite passes | previous code + own diagnostic) − P(passes |
  previous code), paired over the 826 attempts, at 97.5%.** Δ₀ is a pre-declared
  round-0 secondary of the frozen plan (the per-round paired differences); this
  amendment promotes it to primary for the reduced cell, with the frozen thresholds
  (HELPS/HURTS/NO DETECTABLE EFFECT at a 1 pp bar). The reading is one frozen
  `analyse --rounds 1 --arms Own --arms Proof --arms Filler`.
- **Secondaries: Own − Filler at 95%** (the token-matched length control; it sets
  `content_scope`, so no "the diagnostic's content" sentence is written unless Own −
  Filler is positive at 95%, else the record names the bundle), A₀ (the frozen
  λ = 0.3, 3-unit budget within one round), the goal-state split, and format metrics.
  The pilot's planned MDE at q = 0.10 is about 4.4 pp (4.8 at α = 0.025).
- **Coverage: 100% of the 2,478 scheduled blocks, else INCOMPLETE.** D3: under 100%
  at 2026-11-30 12:00 the reading is INCOMPLETE and reported as such. There is no
  partial read and exactly one frozen `analyse`.
- **Unchanged:** population, prompts, seeds, token units, the token-matched Filler, the
  `### New Proof Plan` heading, the verify policy and every frozen input hash.
- **Pre-written null:** "no detectable one-step effect at MDE80 y pp (95% upper z pp);
  the three-round loop was not run in this window." A null bounds the one-rewrite
  channel at the realised bound; it does not bound the fixed-prefix (E/213b) or
  free-plan (237) channels, and it does not refute 1-2 pp effects like VERITAS's
  4-5 of 244 ablation — the planning MDE is larger than that.

## Build

- `rloop.py` gains `--arms` (repeated flags or comma lists; reported in frozen ARMS
  order; the paid submitter refuses commas in an argv entry, so jobs repeat the flag),
  `--shard K/N` (splits the round's attempts by attempt index in the frozen
  `rloop-order` hash, every selected arm of a taken attempt in the same shard),
  `--rounds N` for `verify`/`analyse`, and a `check-freeze` phase (re-hash the work
  folder's own freeze: module and every frozen input). The reduced restriction is by
  job argv and this amendment, not by the parser.
- One correction to the first build of these edits (uncommitted in
  `work/wt-319-reduced`, superseded by this landing): its self-test
  listed `Cue` as an arm `--arms` must reject, but `Cue` is a frozen arm of the full
  design and the parser correctly accepts it. The corrected self-test rejects only
  genuinely unknown arms and asserts `--arms Own,Cue` reads as `('Own', 'Cue')`.
- New work folder `work/p319-reduced/work` with its own freeze; the
  pilot's folder and freeze are untouched. `freeze --out
  experiments/319-rloop/freeze-reduced-one-round.json` writes the reduced freeze
  beside the record's full-design `freeze.json`, which is not overwritten. The
  re-freeze moves only `created` and `module`
  (`9ac3b8ac3bcd…`); every input hash is identical to the record freeze's (verified),
  and the population digest reproduces `cdfdd12b…` with the committed population's
  hashes, differing only in the work copy's `created` stamp. `check-freeze` passes on
  the new work folder.

## Jobs, gates, compute

- **D0 met:** the partial pilot's format gates PASS at the cap (16:12 SGT). A
  failed gate would have stopped the line.
- **D1 before submit:** re-price at the D0 rate; more than 75 paid GPU-h drops Filler
  and runs Own + Proof only.
- **D2:** four 18 h paid `batch_gpu` jobs (one shard each, `--max-seconds 61200`) after
  the 368 shards free the slots; `compute_guard` runs before every submit. The four
  jobs book 72 GPU-h; the ledger then reads 109 booked + 72 = 181 of 200. Before any
  submit, run `check-freeze` against the staged `work/p319-reduced/work`.
- **D3** above. **What this is not:** not a new experiment and not a substitute for
  the loop: the record states the reduction and its bounds.

**Compute for this amendment:** CPU only (`prepare`, `populate`, `freeze`,
`check-freeze`, `self-test`; no GPU, Lean, generation or model call).
