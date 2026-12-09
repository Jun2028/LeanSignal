# 359: do the model's per-token probabilities mark Lean's first error?

**MARKED, on a corrected alignment.** On the sealed miniF2F-test banks the
model's per-token probabilities mark the line Lean refuses, above the frozen 0.10 bar.
Pooled over both provers (1,247 failed attempts, 214 theorems), the mean log-probability at
the first-error line sits at the **64th percentile** of its +-10% relative-position
uncertainty band, against the **50th** for the same theorem's passing attempts planted at
the same relative position; the gap is **+0.132 (95% CI 0.108-0.156, 363's theorem-clustered bootstrap)**, meeting the frozen
rule (gap >= 0.10 with the interval above zero). Goedel +0.134 (0.098-0.168, 694 failures),
DeepSeek +0.130 (0.097-0.162, 553). This is a corrected re-read of the same sealed sample
after 379 fixed the first-error alignment, not independent confirmation. The mark is a
matched-position excess, not a local peak: the globally most uncertain window in a failed
proof is still 0.60 (Goedel) / 0.52 (DeepSeek) of the proof length from the error and falls
inside the band in only 1.4% / 1.8% of attempts.

| sealed bank | failed attempts | theorems | logprob gap (95% CI, 363 bootstrap) | argmin distance | argmin in band |
| --- | ---: | ---: | --- | ---: | ---: |
| Goedel-ProVer-V2-8B | 694 | 120 | +0.134 (0.098-0.168) | 0.596 | 1.4% |
| DeepSeek-ProVer-V2-7B | 553 | 94 | +0.130 (0.097-0.162) | 0.522 | 1.8% |
| **Pooled** | **1,247** | **214** | **+0.132 (0.108-0.156)** | | |

Secondaries (same quantity; intervals are the frozen, understated ones; 363's corrected
bootstrap widens them modestly): entropy pooled +0.135 (0.113-0.155), `mass_above` +0.121
(0.093-0.149); `top20_mean_logprob` reads -0.135 Goedel / -0.016 DeepSeek (under the old
alignment -0.093 / +0.052) and is still not named a family. The global-band percentile
averages 0.45/0.40: over the whole proof the error window is *less* uncertain than typical
windows, because the model is most uncertain at the start of generation.

A token-normalized control ([363](../363-trace-token-control/README.md)) does not shrink the
gap: subtracting each token's bank-level mean log-probability leaves +0.130 (0.105-0.154)
pooled against the raw +0.132 (paired per-theorem change -0.005, -0.027 to +0.017), so the
trace is not the rarity of the tokens the refused line happens to use.

## Correction (2026-11-26): the first printed error, not the earliest position

The frozen read used the withdrawn earliest-position rule: for a nested declaration
whose body fails, it aligned the `unsolved goals` summary pinned at the declaration's `:= by`
instead of the specific error printed before it. 379 fixed `first_error_line` to the first
printed header; this page re-runs `freeze` and `analyse` on the same saved token arrays, with
the same quantity, banks, window, bar and bootstrap. The withdrawn read was pooled **+0.070
(0.045-0.093; 363-corrected 0.041-0.097) over 1,131 failures, verdict TRACE**.

The alignment moves 228 of 1,055 alignable failed rows in Goedel (21.6%) and 335 of 1,315 in
DeepSeek (25.5%); within the withdrawn read's included rows, 140/644 and 143/487 moved, and
50/66 rows the old header check excluded now enter. No old included row is lost. The increase
is the realignment, not the added rows: on the 283 re-aligned rows the mark moves from
**-0.083 to +0.172**; the 848 rows that never moved read **+0.120**; the 116 newly admitted
rows read **+0.122**. Example (Goedel `mathd_numbertheory_277` sample 0): the earliest header
was `11:30 unsolved goals`, the summary of a `have`; the first printed is `70:4 omega could
not prove the goal`, and the window's band percentile moves 0.03 -> 0.57 against the sibling
plant's 0.34 -> 0.53. Not every row improves (`amc12a_2020_p10` sample 15: 0.81 -> 0.30
against 0.44 -> 0.68); the moved average does. Because this is the same sealed sample, the frozen 0.10 rule clears on this re-read,
not in a fresh confirmation.

## Why this read

025 showed whole-proof confidence and a hidden-state probe do not rank attempts within a
theorem; 340 showed pool text agreement does. Neither asked where, inside one failed
proof, Lean refuses it. This read is the junction test: the per-token
probabilities the model emits during generation (saved as `prefill-v1` token arrays) are
aligned to Lean's first error line, and ranked inside their local band against the same
theorem's passing attempts. The corrected magnitude clears the frozen bar, but the global
argmin still sits half a proof away: a repair loop can use the mark as a matched-position
score, not as a pointer to the edit, and whether that beats Lean-message guidance is still
untested (237, 319).

The closest external work for this channel is **Thoria, Jafari, Schlichting and
Kochenderfer (2026), "How Language Models Fail: Token-Level Signatures of Committed
and Persistent Reasoning Failures"** (arXiv 2606.06635): token-level uncertainty over
reasoning traces splits into *committed* failure (the model locks onto a wrong path
early; beyond a commitment point more tokens hurt detection) and *persistent*
uncertainty (signal accumulates across the trace); its falsifiable predictions hold
in 20 of 23 model-dataset configurations. That read is prospective and label-free —
it characterises failure from the trace alone. Ours is the reverse: Lean names the
error line, and the read is at that line, matched at relative position against the
same theorem's passing attempt. **TokUR** aggregates token-level uncertainty to a
response-level score for filtering faulty reasoning; ours reports a matched-position
correlate and explicitly does not locate the error (the most uncertain window falls
inside the band in 1.4% / 1.8% of attempts, above). The detection literature in
`RELATED_WORK.md` — Kadavath et al. (2022), Azaria and Mitchell (2023), Marks and
Tegmark (2024) — probes answer correctness or statement truth, not a verifier's
error line.

## Population and yield

Loaded attempts (144 population) with a first Lean error in the proof body, un-truncated
saved messages, aligned error line, per-token features, and a passing sibling: 1,247 of
3,004 failures (41.5% yield; the withdrawn yield was 1,131, 37.6%). The rest are refused
before the features for no parseable body error line (Goedel 245, DeepSeek 170), message
truncation, unalignable line (13/12), or a theorem with no passing attempt (446/871). More
rows pass the first-error check now because the first printed header is a body error where
the earliest header was the declaration's summary. One frozen read; no test row was read
before the freeze. Excluded rows are never imputed.

**Plan:** [PLAN.md](PLAN.md) **Result:** [analysis.json](analysis.json) (corrected read)
**Freeze:** [freeze-printed.json](freeze-printed.json) produced `analysis.json`;
[freeze.json](freeze.json) is the withdrawn read's freeze, kept as history.
**Module:** `leansignal/analysis/error_localisation.py`

## Compute

CPU only; no GPU reservation, no new generation, no new Lean verification, no API use.
The corrected sealed read (`freeze` + `analyse`) took **69 s wall / 59 s user** on the login
node; the withdrawn-rule reconstruction used to check that the old numbers reproduce took
about 90 s, and the moved-row decomposition about 3 min. Model input/output tokens are not
metered (unavailable); storage is the freeze, analysis and record files only.

**Related:** 374, 378, 379.

## Definition note (2026-11-27): what the percentile counts

The frozen `analysis.json` and [PLAN.md](PLAN.md) define the band percentile as
the share of band windows *more uncertain* than the error window. For
`logprob`, `entropy` and `mass_above` the code returns the share *more
confident* than the error window (higher log-probability, lower entropy): 0.64
means 64% of the band is more confident than the error line, its uncertainty
percentile, which the prose above and the failed-versus-plant gap use.
`top20_mean_logprob` is the exception: the record reads a higher value as a
flatter head and lower confidence, so its frozen `'lower'` direction returns
the share *more uncertain*, a confidence percentile. The definition string has
since been corrected in code, under a re-pinned freeze and a re-derivation
that reproduces every number; see [AMENDMENT.md](AMENDMENT.md).
