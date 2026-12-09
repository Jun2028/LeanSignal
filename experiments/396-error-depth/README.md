# 396: do first-error marks predict mode, depth, cascade or repair?

**Status: descriptive read of saved outputs, CPU only.** The first error's token mark separates tactic-failed from unsolved-goals on all four banks; its state, attention and depth links are weak or null; and no mark predicts whether 319's error message rescues the attempt. The join itself explains part of that: only 102 of 826 attempts have saved map signals, so the signal test runs on 12% of the population. [PLAN.md](PLAN.md) froze the design before the read; [AMENDMENT.md](AMENDMENT.md) records the statistics delivered after the first draft and the one frozen expectation the data corrected; [analysis.json](analysis.json) holds both entries; [read.py](read.py) reproduces them.

## Question (Job 4)

4A asks whether the first-error token, state or attention marks predict failure mode, survival distance or multi-error cascade, and whether hidden-state shifts repeat at later error lines wherever saved boundary states cover them. 4B joins 319's 826 failed Goedel attempts to their saved marks and tests whether mark sharpness predicts Own-arm rescue. Builds on 369 (check depth), 379 (first-printed rule), the class split in [386c](../386c-class-gap/README.md), the state split in [386l](../386l-state-class/README.md) and the later-error token dip in [386p](../386p-later-errors/README.md), not on a plant contrast: the estimand is inside-failure only, except for the 4B rates.

## Coverage (proven, not assumed)

The script checks digests and counts before reading any signal. 386: 1,969 failures (Goedel valid 416, sealed 635, DeepSeek valid 385, sealed 533) from 365,327 table rows. Classes use the first printed header in 360's vocabulary; tactic-failed 231/393/257/353 and unsolved-goals 56/103/42/67 per bank. 386p: 2,786 multi-site attempts (9,269 sites, 6,483 later); 967 of the map failures are multi-error, 1,002 single-error. 319: digest recomputed `cdfdd12b` over the ordered 826 rows; Own outcomes present 826/826 from the reduced cell.

The 4B join is 102/826 (12.3%): 102/278 on `goedel-minif2f`, 0/548 on `goedel-proofnet` (no table bank covers it), 97 with 361 delta-norm and attention. The 4B signal test therefore covers sibling-bearing miniF2F attempts only. Its Own pass rate is 28/102 (27%) against 33/278 (12%) on the full miniF2F population, so the joined subset is the easier slice and the scope is stated rather than widened.

Later-state coverage is enumerated from the saved artifacts, not assumed: 8 of 6,483 later sites (0.12%) have a saved `line_boundary` row with a non-empty `hs_shift_l4`/`hs_from_first_l4` — all 8 at grid T+2 (two lines after the first error) — and 79 (1.2%) have a boundary state in the failure npz: the 8 at T+2 plus 71 at grid T−3, mostly (70) the enclosing `unsolved goals` summaries Lean prints after its tactic errors (later in print order, earlier in the source). Only the 967 of 2,786 multi-site attempts that are also 386 map failures have either artifact; their 1,687 later sites are the only ones with any saved state. Both 8 and 79 are too few for a comparison, so no later-line state comparison is made; the later token dip (−0.079 word, −0.031 line) remains 386p's measurement.

## 4A: mode, depth, cascade

Inside failures, tactic minus unsolved at the first error (95% theorem-clustered intervals, seed 396):

| bank | logprob | entropy | state `hs0` | attention preamble `dec` |
| --- | --- | --- | --- | --- |
| Goedel valid | **−0.143** (−0.187,−0.097) | **+0.119** (+0.087,+0.151) | −66 (−227,+108) | +0.012 (−0.010,+0.035) |
| Goedel sealed | **−0.109** (−0.138,−0.080) | **+0.109** (+0.087,+0.131) | **−125** (−256,−0) | **−0.030** (−0.048,−0.011) |
| DeepSeek valid | **−0.133** (−0.173,−0.096) | **+0.119** (+0.090,+0.151) | **−27** (−50,−2) | −0.016 (−0.031,+0.002) |
| DeepSeek sealed | **−0.116** (−0.153,−0.083) | **+0.110** (+0.085,+0.136) | **−34** (−62,−8) | −0.009 (−0.018,+0.000) |

The 361 delta-norm column in `analysis.json` is unresolved on all four banks, and attention entropy separates only on Goedel sealed (+0.120, +0.019 to +0.220). Median survival is close across classes (median `n_tokens` 3,900–5,000; median `rel` 0.84–0.92), but state absolute values scale with length, so the negative state differences are read as null for a state-mode link, not as a reversed mark.

Depth (Spearman of mark vs `rel`): on sealed banks the dip deepens with survival (logprob rho −0.175 Goedel, −0.220 DeepSeek, both intervals below zero; entropy +0.161/+0.248); on valid banks the token intervals include zero. The 361 norm falls with survival on both DeepSeek banks (−0.260/−0.327, both resolved) while Goedel is flat. The preamble mass is not tied to the token mark: it falls on Goedel sealed (−0.121, −0.207 to −0.024) and DeepSeek valid (−0.125, −0.229 to −0.022), while on DeepSeek sealed the token falls but the preamble interval includes zero (−0.084, −0.223 to +0.063); on Goedel valid neither resolves. The pattern is a sealed-bank token-depth gradient, a DeepSeek 361-norm gradient and a preamble gradient on two of four banks — not a uniform depth law.

The frozen median-`rel` split (PLAN.md:76; `depth_median_split` in `analysis.json`) reports both halves' theorem-clustered means. It resolves the same DeepSeek cells: sealed logprob −0.053 (−0.104 to −0.010), sealed entropy +0.047 (+0.020 to +0.077), and the 361 norm −26.5/−30.6 on DeepSeek valid/sealed. On Goedel sealed the halves are coarser than the rank test (token −0.018, −0.053 to +0.015, while rho is −0.175) but resolve the preamble (−0.015) and attention entropy (+0.104); no half on Goedel valid resolves. The split agrees where the rank cells are strongest and adds no new conclusion.

Cascade (multi minus single at the first error): near zero everywhere except DeepSeek sealed logprob −0.069 (−0.114,−0.028) and the cascade-vs-independent split (state +144/+106 on Goedel valid/sealed, both intervals above zero; logprob −0.139 DeepSeek sealed). Multi-error attempts are longer (median `n` 4,500–5,100 vs 3,400–4,300 single), so both cells mix survival length with layout; the read does not separate them and reports the mix plainly.

## 4B: repair

Own-arm pass on the full 826 is 50/826 (6%). By diagnostic class (Wilson intervals) on miniF2F: tactic 11/92 (12.0%, 6.8–20.2) vs unsolved 5/57 (8.8%, 3.8–18.9); on proofnet: tactic 1/32 (3.1%, 0.6–15.7) vs unsolved 2/37 (5.4%, 1.5–17.7). The `other` masses (116 miniF2F, 327 proofnet) sit at 12.9% and 3.1% respectively. Pooled over all 826 (PLAN.md:85): tactic-failed 12/124 (9.7%, 5.6–16.2), unsolved-goals 7/94 (7.4%, 3.7–14.6), `other` 25/443 (5.6%, 3.9–8.2), unknown-name 6/143 (4.2%, 1.9–8.9), parse 0/22 (0%, 0–14.9). Every interval overlaps; the four compared intervals are 13.3–16.2 points wide and the point gaps are 3.2 points or less (3.18 pp between miniF2F tactic and unsolved). Own-only rescue (Own pass, Proof fail) is 6/92 tactic and 4/57 unsolved on miniF2F, 1/32 and 2/37 on proofnet.

Mark rank vs Own rescue on the joined 102 (AUROC with clustered interval): line logprob 0.557 (0.440–0.671), entropy 0.419 (0.300–0.541), `hs0` 0.461 (0.320–0.605), 361 norm 0.461 (0.334–0.602), preamble `dec` 0.372 (0.239–0.505), entropy `dec` 0.547 (0.403–0.691). Every interval includes 0.5. The frozen median-split and Spearman companions (PLAN.md:87) agree: every Spearman interval includes zero (largest |rho| 0.198 for preamble `dec`) and the median-split Own rates run 21–33% in both halves of every mark with overlapping Wilson intervals. With 28 rescues, the joined subset cannot resolve AUROCs in the 0.55–0.65 range this study would need; the honest reading is an underpowered null on a partial join, plus a full-population class null.

## Scope and reproduce

Scope is development banks and saved outputs only: no GPU, generation, Lean, paid queue, or tuning on outcomes; no classifier is fit and no cut is chosen. ProofNet rescue (548 attempts) has no map signal at all, so nothing here extends to that half. The later-state counts are enumerated from the same saved artifacts, so their shortness is data, not an assumption. This README keeps links to tracked pages only; `data/` and `work/` paths below are named in ticks, never linked.

Run from the repository root:

    python3 experiments/396-error-depth/read.py self-test
    python3 experiments/396-error-depth/read.py analyse
    python3 -m unittest experiments.396-error-depth.test_error_depth -v

Inputs outside Git: the 386 printed tables, the 361 and 386b feature directories under `work/leansignal-...`, the 386p population file, and the 319 work folder. Two 386 tables are labelled separately: the joined map table `table.csv` that the analysis reads (sha256 `4ca042a9`, the sha the tracked 386 `map.json` pins as `table_sha256`) and the token table `token-table.csv` the map was built from (sha256 `825ce2ed`, checked against `token-table-meta.json`). The script checks both table shas, the joined table's row count, the map pairs digest and the 319 population before reading; a mismatch stops the run. `analysis.json`'s `plan_sha256` is the sha256 of [PLAN.md](PLAN.md) recorded for provenance only: nothing pins or checks it (like the read-only 386l/386m/386n records, this record has no `freeze.json`), so it is not enforcement.

## Compute

CPU only. `analyse` took 97 s wall on one host (2,000-replicate clustered bootstraps over 1,969 failures plus 1,905 attention and ~1,900 state-array loads, and the later-state enumeration over 2,786 attempts and 967 map arrays); `self-test` and the 10 unit tests took <1 s. No GPU, no Lean verification, no generation. Model tokens: unavailable, not zero. No API use. Storage: the record is six small tracked files; run inputs remain outside Git in the folders named above.
