# 359 amendment: the definition string's direction (2026-11-27)

The frozen `analysis.json` and `error_localisation.py`'s `DEFINITION` described
the band percentile as "the share of band windows that are more uncertain than
the error window". The code returns the opposite share for the three named
families: the share *more confident* than the error window — `(wn > e)` for
`logprob`, `(wn < e)` for `entropy` and `mass_above` — so a higher value means
the error window is the more *uncertain* one. The prose, the gaps and this
page already read the value that way ("its uncertainty percentile"); a reader
of the frozen string alone would get the sign wrong.

Fix: `DEFINITION` in `leansignal/analysis/error_localisation.py` and in
`leansignal/analysis/band_unpaired.py` (386h) now states the counted share
("more confident than the error window, so a higher percentile means the error
window is more uncertain") and the `top20_mean_logprob` exception (it reads
the opposite under the record's flatter-head convention and is not a named
result). The direction is pinned deterministically: both modules' self-tests
now build, per family, a window that is the most uncertain and the most
confident in its band and assert the percentile reads above 0.9 and below 0.1
respectively, and assert the `DEFINITION` text carries the corrected phrase.
A reversal of the counted share fails the self-test suite.

Re-freeze and re-derivation: `freeze-printed.json`'s `module_sha` is repinned
to the corrected module (old `1c1a4648`, new `4820a2c2`); `plan_sha`, the bank
digests and the rule are unchanged. `freeze.json` (the withdrawn-population
freeze, module `087ffd82`) is untouched and kept as the historical record.
Re-running `analyse` under the new freeze reproduces `analysis.json` with
only the `definition` field changed: every count, gap, interval, yield and
the verdict are byte-identical to the committed read.

Downstream: 386h's `freeze.json` (module `e1cd1e35`, new) and its
`analysis.json` (only `definition` changed; [386h amendment 2](../386h-band-unpaired/AMENDMENT.md))
carry the same correction, and 360's `freeze-printed.json` repins `dep_sha`
and `source_359_sha` to the corrected module and read; 360
re-derives byte-identically because the percentile behaviour is unchanged.
No value, interval, population or verdict changes anywhere.

Compute: CPU only; no GPU, Lean verification, generation or API use. The two
re-derivations are `analyse`/`run` re-reads on saved arrays.
