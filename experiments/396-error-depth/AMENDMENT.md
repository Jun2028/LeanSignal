# 396 amendment: the corrected later-state expectation and the delivered frozen statistics

Dated 2026-11-28. [PLAN.md](PLAN.md) stays as frozen; this file records what the first read
missed and what the repair delivered, so no reader has to infer a deviation. `analysis.json`
is the record of the repaired run at the same seed and inputs.

## The frozen later-state expectation was wrong

PLAN.md:79-83 expected zero saved boundary states for 386p later sites, "because failure npz
have one `target` and the joined table one `target_token` per failure", and planned to prove it
by enumeration. The premise is false: `leansignal/features/failure_state_shift.py:35,70-79`
stores the boundaries `b_{T-3}..b_{T+2}` (six positions plus the first generated token's state),
and the joined table writes `line_boundary` rows for the shifts at line indexes −2..+2.
`read.py` now enumerates both saved artifacts over every 386p later site
(`q4A.later_state_coverage`):

- **8 of 6,483 later sites (0.12%)** have a table boundary row with a non-empty
  `hs_shift_l4`/`hs_from_first_l4`; all 8 are at grid T+2, two lines after the first error.
- **79 of 6,483 (1.22%)** have a boundary state in the failure npz: the 8 at T+2 plus 71 at grid
  T−3. The T−3 group is mostly (70) the enclosing `unsolved goals` summaries Lean prints after its
  tactic errors — later in print order but earlier in the source.
- Only the 967 of 2,786 multi-site attempts that are also 386 map failures have either artifact;
  their 1,687 later sites are the only ones with any saved state.

The first read hardcoded zero and the README said no comparison was "possible". Both counts are
too few for a comparison, so the record makes none; it does not claim impossibility.

## Frozen statistics delivered after the first draft

The first `analysis.json` did not carry three statistics the plan had frozen.
This revision delivers all three from the same saved inputs under the same frozen bootstrap; the
plan text is unchanged.

- **PLAN.md:76** median-`rel` split: `q4A.by_bank.*.depth_median_split`, both halves'
  theorem-clustered means and their difference for all six marks.
- **PLAN.md:85** 4B class rates pooled over all 826: `q4B.pooled.by_class` with Wilson intervals.
- **PLAN.md:87** 4B median-split and Spearman: `q4B.signal.*.median_split` and
  `q4B.signal.*.spearman`, rates with Wilson intervals and Spearman with clustered intervals.

## Provenance corrections

- **Two tables, labelled separately.** The analysis reads the joined map table `table.csv`
  (sha256 `4ca042a9...`, the value the tracked `experiments/386-failure-map/map.json` pins as
  `table_sha256`) and `read.py` now checks that sha; it also checks the joined table's row count.
  `token-table.csv` (sha256 `825ce2ed...`) is the token array the map was built from, checked
  against `token-table-meta.json`. The first read checked only the token table while reading the
  joined one, so a mismatch in the file actually read could not stop the run.
- **The plan hash is recorded, not enforced.** `analysis.json`'s `plan_sha256` (sha256 of
  [PLAN.md](PLAN.md)) is provenance only; nothing pins or checks it, and this read-only record,
  like 386l/386m/386n, has no `freeze.json`. It is not a freeze pin.
