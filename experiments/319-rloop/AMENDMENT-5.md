# Amendment 5: the reduced cell resumes (decision 2026-11-27 13:01 SGT)

**State before this amendment.** No reduced-cell sample exists in this work folder's read: 617 of
the 2,478 frozen blocks were generated (all `goedel-minif2f`; the four one-GPU jobs were terminated
under the map-first stop rule at 3.76–3.83 h each). No analysis and no contrast has been read;
the record's `analyse` writes INCOMPLETE on 617 of 2,478 and is not run until 100%.

## Why it resumes now

The condition that stopped it is gone. The map was ordered first and the map landed with attention
The queue board shows its priority extractions finished and no priority job
queued; the paid window is open until 2026-12-02 20:00 SGT. The plan's own drop rule ("dropped
for this compute window if the GPUs have not freed by 2026-11-26 12:00 SGT", read under cluster
contention in [AMENDMENT-3](AMENDMENT-3.md)) was a scheduler guarantee, not a scientific one; the
arithmetic below shows the cell now closes inside the window, so the guarantee's purpose is met.

The decision value rose while it waited. 237's free-plan cell is read (2026-11-27): the model's
own diagnostic is no better than a same-theorem sibling's (+0.13 pp, −0.71 to +1.03; MDE 1.30 on
788 paired attempts). The whole-proof rewrite with the failed code visible is the remaining cell,
and it is the only one in which the model can see what Lean refused.

## Re-price (D1, at the D0 rate)

The 617 existing blocks used 15.24 GPU-h (PBS `resources_used.walltime`, four jobs): **88.9 s per
block**. The remaining 1,861 blocks (217 miniF2F + 1,644 ProofNet#) are 45.9 GPU-h; the whole
2,478-block cell is **61.2 GPU-h** including the 15.24 spent. That is under the 75 paid GPU-h D1
trigger, so **Filler stays** (Own / Proof / Filler).

## Submit plan

- Four one-GPU shard jobs (`--shard K/4`, the same argv as the first submission), 18 h wall,
  `--max-seconds 61200`, paid `auto` (`batch_gpu`), after `check-freeze` passes against the staged
  `work/p319-reduced/work`.
- Each shard has about 465 blocks left (11.5 h at 88.9 s/block), so one job per shard should finish
  its shard; if a shard stops at the 17 h cap its remainder resumes in a second job, exactly as the
  module already does ("stopping before walltime; the rest resumes next job").
- Worst paid-queue wait observed for this study is 7.4 h (the first submission). Two waves of at
  most 17 h plus verification put the read at 2026-11-28 20:00 to 2026-11-29 12:00 SGT, inside
  D3's 2026-11-30 12:00 SGT. If the queue makes that impossible, D3 still writes INCOMPLETE; the
  cell is not read partially.
- Budget after booking: the ledger's 83.31 booked GPU-h + 4 × 18 = **155.31 of 200**; actual use
  should be about 72 (61.2 cell + a resume margin), and the unused reservation is reconciled from
  PBS as before.

## Unchanged

Every arm, population, prompt, seed, gate, reading and budget; the frozen module (`9ac3b8ac…`,
`check-freeze` passes against the staged work folder) and every frozen input hash. The existing
617 blocks are the same frozen cell and are reused, not re-generated. The reduced cell remains
round 0 only, arms Own / Proof / Filler; Cue, Sibling, Foreign and rounds 1–2 stay postponed past
the deadline. The primary is Δ₀ = P(pass | previous code + own diagnostic) − P(pass | previous
code), paired over the 826 attempts, at 97.5%; a null bounds this one-rewrite channel at its
realised MDE and nothing else.

**Compute for this amendment:** CPU only (`check-freeze`, `submit`; no GPU, Lean, generation or
model call).
