# 386h amendment: the definition field's direction (2026-11-27)

The frozen `analysis.json` and [PLAN.md](PLAN.md) define the band percentile as
the share of band windows *more uncertain* than the error window. For the three
probability families the code returns the share *more confident* than the error
window: `(wn > e)` for `logprob` and `(wn < e)` for `entropy` and `mass_above`.
A constructed deep dip in log-probability reads about 0.9, and 0.604 means
60.4% of the band is more confident than the error window — the error line's
**uncertainty percentile**, which is the direction the README and the
failed-versus-plant gap use.

`top20_mean_logprob` is the exception. The frozen `LOSSY` maps it to `'lower'`,
and the record's own convention reads a higher (less negative) value as a
flatter head and *lower* confidence, so the same code returns the share *more
uncertain*: a confidence percentile, the opposite direction. That family is not
a named result in either record; 359's PLAN sentence "the four families, all
read identically" describes the procedure, not the direction.

No value, interval, population or verdict changes. The frozen artifacts stay
byte-identical because `freeze.json` pins the module and `PLAN.md`; this page is
the erratum. [359's
record](../359-error-localisation/README.md#definition-note-2026-11-27-what-the-percentile-counts)
carries the same note.


## Amendment 2 (2026-11-27): the definition string corrected in code

`DEFINITION` in `leansignal/analysis/band_unpaired.py` now states the counted
share ("more confident than the error window, so a higher percentile means the
error window is more uncertain") instead of the inverted "more uncertain"
phrasing [359's amendment](../359-error-localisation/AMENDMENT.md) corrects in
359's module. The self-test asserts the corrected phrase and pins the
direction per family through `error_localisation`'s self-test. `freeze.json`'s
`module_sha` is repinned (old `bda7e64d`, new `e1cd1e35`); `plan_sha`, the
bank digests and the rule are unchanged, and re-running `run` under the new
freeze reproduces `analysis.json` with only the `definition` field and the embedded
`freeze.module_sha` changed (650 fields compared, every number byte-identical).
No value, interval, population or verdict changes.

Compute: CPU only; no GPU, Lean verification, generation or API use.

## Amendment 3 (2026-11-27): the self-test pins the direction in this module too

Verifier (FAIL, narrow) found Amendment 2's "pins the direction per family
through `error_localisation`'s self-test" was the whole coverage: this module's
own self-test had only the `lower` dip above 0.9, with no below-0.1 case and no
`higher` family. It now builds, per family via `E.LOSSY`/`E.near_percentile`,
the most-uncertain and most-confident windows in the band and asserts above
0.9 and below 0.1 respectively (and the `lower` peak, `higher` dip cases).
`freeze.json`'s `module_sha` is repinned (old `e1cd1e35`, new `baf99958`);
`plan_sha`, the bank digests and the rule are unchanged, and re-running `run`
under the new freeze reproduces `analysis.json` with only the embedded
`freeze.module_sha` changed (every number byte-identical). The paired 386i
empty-first-word guard is likewise now asserted in that module's self-test;
its committed read reproduces byte-identically and needs no repin.
No value, interval, population or verdict changes.

Compute: CPU only; no GPU, Lean verification, generation or API use.
