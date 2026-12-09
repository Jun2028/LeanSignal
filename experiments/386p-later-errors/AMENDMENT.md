# 386p amendment: corrections before the read

Dated 2026-11-27/28. [PLAN.md](PLAN.md) stays as frozen; this file records what the
verification rounds found and the corrected realised counts. The read is frozen against
both.

The plan's realised counts are superseded by [analysis.json](analysis.json)'s `counts` and
`yields`; the 35 / 51 / 18 split is re-derived from the banks and the 188 / 2 relation split from
`population.json`. The plan's class split (later 2,539 / 1,904 / 1,588 / 410 / 187 / 10; first 1,741 / 373 /
458 / 172 / 69 / 24) is now later 2,449 / 1,865 / 1,574 / 405 / 181 / 9 and first 1,711 / 368 / 449 /
170 / 69 / 19; its "first site unalignable 30 / fewer than two 23" is 35 / 51 / 18; its "163 of
1,794" primary cascades is 286 of 1,726; its paired 278 / 148 is 273 / 140; its later-with-a-delta
901 is 868. The plan's "so sites are at least 3 code lines apart" is not a property of the
print-order first-fit: 28 attempts end with two sites closer than 3 code lines (25 at distance 2, 3
at distance 1; the named lines are never closer than 3), because a later header can attach to an
earlier site — e.g. `…/algebra_ineq_nto1onlt2m1on/12`: {89, 91} and {93, 94}. It holds for the
source-connected reading in [source_partition.py](source_partition.py).

## 2026-11-27: the first verification

The first read was failed on a blocking bug and three deviations.

- **The first word was cut on characters, not bytes.** A non-ASCII first word (Lean's `·`) was
  stored wrong and matched no earlier line: 145 sites (63 first, 65 `tactic-failed`; 30 primary
  first, 21 primary later) lost every reference; fixed with `first_word`.
- **F and A were not the stated primary population.** They covered all 1,741 first-refused-step
  attempts, not the 1,047 with a later one; `primary_sites` gates every primary cell.
- **The positional control** gave up when the latest in-band reference had no set of its own; it now
  scans the band and falls back to the nearest reference with one, both self-tested.
- **The first-only branch** accepted an `L` interval above 0; it now requires `L`'s to include 0,
  self-tested.
- Reporting: examples print code lines; an unused import and a duplicated `sha_file` went.

## 2026-11-28, ~00:05: the inclusion rule

At an earlier head an unaligned **later** site was dropped while the attempt stayed, where the plan
admits an attempt only if every site maps to a non-empty span.

- 104 attempts / 156 sites leave (`no_grid_line`: 35 first-site, 51 later-site, 18
  fewer-than-two; the span/word disjuncts never fire).
- The line window's paired gap then includes 0: **both windows label all-error-lines**, so the
  earlier word-vs-line disagreement was the inclusion rule.
- Also: `encloses` requires the `unsolved goals` class; the per-attempt L sensitivity is emitted;
  the control-by-k cells are primary-only; the examples' threshold and the fallback reason were
  corrected.

## 2026-11-28, ~00:45: the site convention and the counts

At an earlier head the read reproduced and the record failed on definitions and reporting.

- **The site convention is stated**: headers are visited in print order and each joins the first
  existing site holding a header within 2 code lines; a site's line and class are its first-printed
  header's, so its lines need not be adjacent. The plan's "maximal cluster" wording also permits a
  source-connected partition; [source_partition.py](source_partition.py) reruns the read under it:
  2,781 attempts / 9,235 sites / 6,454 later, F −0.111 (−0.185, −0.042), L −0.079 (−0.122, −0.040),
  L_D −0.151, P −0.034 (−0.124, +0.055) word / −0.037 (−0.079, +0.008) line, controls +0.064 /
  +0.035, both labels all-error-lines. The net reduction is 34 sites (23 kept attempts lose 24 to
  merges; the 5 that leave held 2 each, 5 more merges, 10 sites out: 29 events).
- **Cascade counts are condition counts**, superseded by the ~04:30 all-header reclassification.
- The old `first_site_unaligned` / `one_aligned_site` guards were unreachable; `place_site` returns
  the placed site or a counted reason, self-tested for no-grid-line, no-span and a good site.
- The README's example column is "word mean (refs)", `F_D` is in both tables, the reasons name
  conditions.

## 2026-11-28, ~01:10: storage, one reason, the current state

At an earlier head the read, population, cells, examples and source-connected sensitivity
reproduced, and three claims failed.

- The Compute section put the arrays on the population file's scratch path. The 2,786 arrays are
  **1.60 GB** in the banks' feature directories under `data/` (about
  4 GB per parent); the population file is 8.6 MB at `work/leansignal-386p/`.
- One decision reason was false (with `L` above 0 and `P` below it said "the paired interval lies
  above 0"); it now says the later sites are not below 0, asserted in full.
- README and docstrings state the print-order first-fit.
- An earlier reply said "600 of 806 controls in-band"; it is 467 (198 first controls, 126 in-band;
  608 later, 341 in-band).

## Corrected realised counts

| | PLAN | first fix | final |
| --- | ---: | ---: | ---: |
| eligible attempts | 2,837 | 2,837 | **2,786** |
| sites / later sites | 9,475 / 6,638 | 9,475 / 6,638 | **9,269 / 6,483** |
| primary attempts (first site a refused step) | 1,741 | 1,741 | **1,711** |
| … with a later refused step | 1,047 | 1,047 | **1,018** |
| later refused steps | 1,794 | 1,794 | **1,726** |
| first / later with a delta (primary) | 649 / 901 | 352 / 909 | **339 / 868** |
| first / later with a control (primary) | 406 / 636 | 207 / 641 | **198 / 608** |
| paired attempts / with a control | 278 / 148 | 285 / 148 | **273 / 140** |
| accepted control readings (primary) | 1,042 | 848 | **806** |
| controls over all sites | 3,298 | 3,349 | **3,269** |
| references dropped as refused | 2,862 | 2,883 | **2,787** |
| cascade counts (later; the final column counts a site under every relation it satisfies) | — | 1,433/115/426/4,664 | **1,363/370/573/4,369** |

The rule is unchanged; both windows say all-error-lines.

## 2026-11-28, ~01:30-02:55: the record's history and the admission site

Later heads failed only record and test claims: counted history, untested predicates and call
sites, unenumerated numbers, page caps.


- `primary_sites` and the admission decision have synthetic tests; `admit_sites` returns
  `(keep, reasons, admitted)`, `collect_bank` leaves the attempt when `admitted` is false, and the
  self-test drives `collect_bank` on a one-theorem synthetic bank. Its three-site fixture (two
  aligned, one on a blank line) must leave although two aligned sites remain, so the old "drop the
  site, keep the attempt" rule fails it (checked by simulating it).
- The plan's remaining realised numbers are superseded: per-bank eligible 526 / 698 / 687 / 875,
  bank sites 1,791 / 2,464 / 2,194 / 2,820, bank later 1,265 / 1,766 / 1,507 / 1,945, controls 3,269
  (1,880 band, 1,389 nearest), and the freeze pins 2,786 arrays (the plan said 2,837).
- Docstrings say the nearest fallback is used when no in-band reference has a reference set of its
  own, not only when the band is empty; the README's example rule says "a refused first step".


## 2026-11-28, ~04:30: cascade lines

The classifier compared a later site only with each earlier site's **first-printed** line. The plan
says "an earlier error line", and a site is a cluster, so every header counts: 1,363 encloses, 370
inside, 573 same-block, 4,369 independent; 190 sites satisfy two or more relations (188 two, 2
three; the counts sum to 6,675 over 6,483 later sites); 286 of 1,726 primary later steps are
cascades. The independence sensitivity reads 738 sites at −0.089 (−0.136, −0.047) and 236 paired
attempts at −0.034 (−0.139, +0.062); the other cells' means are unchanged, their intervals redrawn.
The self-test covers a later site inside a block whose header is an earlier site's second header,
and the k=1st cell reuses the F cell's draw.

## 2026-11-28, ~05:15: one draw per cell, and the record's own numbers

After the all-header reclassification every later interval was redrawn, so the README tables and two
summary values were stale; they are re-copied from the frozen read, and the population digest is
`7836e623…`. The k=1st cell and the F cell, and the paired tests' cells, now reuse one draw each
instead of drawing the same sites twice; the 3rd+ line cell is not bolded because its interval
includes 0; the cascade summary is 190 sites with two or more relations; the accepted-control unit
is "readings".

## 2026-11-28, ~07:15: the refused-step cells

The k cells are site index, so a "second" row is not the attempt's second refused step; the read
also emits `cells.delta_refused_*` (−0.110 / −0.075 / −0.084 word), so the second refused step is
weaker. Refused-step 1 reuses the F draw; a cell is bolded only when its interval excludes 0.
