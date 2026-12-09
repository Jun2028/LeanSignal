# 237 amendments — the design critic's must-fixes, applied before the freeze

The design critic's review of 2026-11-24 13:40 SGT (237 comment)
recommended "amend before generation"; the amendments landed before the freeze and before any sample
existed. Decisions:

| critic finding | decision |
| --- | --- |
| 1. Arms measure provenance, not correctness | **Accepted.** Arms are named *own-attempt* and *same-theorem sibling* in the PLAN, module and record; no sentence asserts correctness, and the fixed block is never shown. |
| 2. The "clean 2×2" is cross-run and bundled; the interaction interval is invalid | **Accepted.** "Clean 2×2" is deleted; the fixed cell is a *cross-run reference* bundling format, extraction and run; the interaction interval is removed from the module. |
| 3. Decision metric vs direct estimand; replay promised an MDE; multiplicity | **Accepted.** Frozen hierarchy: the per-candidate D − G decides; the replay is a pre-declared secondary that can only qualify, with its own prospective MDE (`replay_mde`, theorem-level sign-flip, 2,802 × null SD). One primary contrast; the rest descriptive; disagreement reported, never headlined. |
| 4. Free-generation prompts and last-block extraction unvalidated | **Partly accepted.** Two-stage plan-then-prove does not fit the window; the single stage is kept with a frozen **100-block extraction pilot and abort rule** (≥95/100 must yield a Lean block, ten rows read by hand), truncation/no-code sensitivities and a plan-share report. |
| 5. Power borrowed from 213b; B is 1/3 of the cost for confounded cross-run contrasts | **Partly accepted.** Allocation unchanged: the 213b-comparable 2-block design is the point of the 2×2 reference. B is kept because **D − B is a within-run contrast and the plan-free analogue of E4 − F4** (A16's own-vs-cue row); the cross-run B − F4/U4 contrasts are descriptive. Pre-generation MDE bound is 213b's 1.38 pp; the realised sign-flip MDE is an analysis-time quantity. |
| 6. Uninterpretability checks: truncation, near-copies, weak diagnostic contrast, hidden block, cue-misleading attempts, prefix fence | **Accepted as pre-declared descriptives.** Analyse reports per-arm truncation/no-code, near-copy similarity to the original, the plan's share of output, own-vs-sibling exact-match and token Jaccard, and the share of blocks whose actual first error class matches the class shown. Cue-misleading attempts are a frozen exclusion sensitivity; hidden-block locatability is a scope limit, not measured. |
| 7. Technical defects: generation blocker (`<788` boundaries), sibling mismatch, weak freeze checks, unhashed cross-run inputs, block count, primary/cross coupling, replay MDE, seed, reproduction gate, freeze ordering | **All fixed.** Boundary check per population attempt; sibling reproduction fatal on any source/text/digest mismatch; `check_freeze` verifies `work_inputs` and the population digest and `analyse` checks the frozen module; `freeze_inputs` hashes E's and 213b's gen/verify rows; block count per row; primary and cross-run coverages reported separately; seed `p237-mde`; the E4 − G4P gate (within 0.05 pp) decides whether the cross-run table is read; diagnose provenance in `dev_log.md`. |
| 8. Deadline: pre-write the sentence; do not let 237 delay the abstract | **Accepted.** The abstract is not edited by this line; the possible sentence is in the record and on 237 only. Go/no-go: generation must be submitted when 197 frees a GPU and before 2026-11-25 12:00 SGT, else this cell is parked and A16 stands. |
| 9. Wording: MDE sentence, "clean", arm labels, population mixing, B's claim | **Accepted.** The PLAN's MDE sentence is rewritten (1.38 pp is a paired-variance bound, not a cluster-count consequence), populations are named with each number, and B's role is D − B only. |

One disagreement is recorded: the critic argued B should be dropped or halved. D − B is the only
within-run "diagnostic vs bare cue" contrast in the free-plan cell and the one that maps to the
paper's confirmed own-vs-cue sentence, so it is kept at two blocks; at 1,576 blocks against
~174 h of GPU budget left, cost is not binding.

## Post-freeze, pre-generation dry-run fix (2026-11-24 14:35 SGT)

The whole analysis was dry-run on a synthetic copy of the frozen work folder (real cross-run rows,
fake B/D/G rows with an injected +4 pp D − G effect and 2% truncation) before any GPU request.
It caught two defects, fixed before generation exists:

- **Replay keying.** The theorem-solved replay indexed a theorem's blocks by
  sample index, but the new code passed `(theorem, sample)` keys, so no candidate slot opened and
  every replay score was 0. Blocks are now re-keyed per theorem inside `analyse`; replay contrasts
  move (D − B +12.5 pp, B − G −6.8 pp on the injected data).
- **Reproduction gate.** The gate required 213b's percentile endpoints within 0.06 pp; they
  move with the bootstrap seed, so it now gates on the exact point (+0.38 within 0.05 pp) and on
  interval overlap. The dry run reproduces the point exactly (0.38071065989847713).

The freeze was re-issued (`88a9860a…`) with no generated sample in existence; the diagnose re-capture
(`e8771c23…`) is unaffected. Dry-run artefacts stay outside Git (`work/p237/dryrun`).

## Amendment after the extraction pilot fired (2026-11-24 23:10 SGT)

The first generation run (PBS `XXXXXX`/`XXXXXX`, engine up 22:22 SGT) was aborted by the frozen
extraction pilot: it fired at **6 of 104 verified blocks (5.8%)** without checkable Lean code, above
the 5% bar; the failed stop on login-2 let the jobs run another ~19 minutes, so the final state
was 310 generated / 306 verified, of which 24 (7.8%) had no checkable code. Rows are kept
at `work/p237/aborted-20261124T2252/` with an `abort.json` as amendment evidence, unread
by the amended run.

**What the pilot exposed.** 18 of the 310 blocks (5.8%) were empty completions: `output_tokens=1`,
`finish_reason='stop'`, `text=''`, `max_tokens` 31,091–39,551, nearly even over the arms (B 7/104,
D 6/104, G 5/102; chi-square ~0.3). 16 of the 56 attempts had an empty block against **16.9
expected** at the uniform 5.8% rate (chi-square 11.6 on 15 df), a uniform per-block turn-end rather
than a theorem-specific prompt.
The extractor is not at fault: the text contains no code. E's protocol, whose appended text ends with the heading
`### Complete Lean 4 Proof` and an open ```` ```lean4 ```` fence (`CANON`), has **0** empty
completions in 4,998 blocks on the same model and engine. The free-plan prompt ended at the
instruction sentence, with no determinate first token, so the model could end its turn.

**Amendment.** `appended_text` now ends with the instruction plus the heading `### New Proof Plan`,
giving a determinate first token without making the model write code first — weaker than E's heading
plus open fence, which is where E's zero rate comes from. Cue, diagnostic and instruction are
unchanged. The generation job now enforces the extraction pilot itself on the bank's first 100
generated rows (spanning resumes, recorded once in `pilot-<bank>.json`), using the verify-side rule
(`full_code`: `no_code_block`, `no_theorem`, `search_tactic`, or a length stop), so a plan-only output
with a Lean snippet does not pass. On ABORT it writes the shared `pilot-abort.json` + `verify-stop`;
every generate job refuses an aborted work folder at startup and checks the shared marker in its loop,
and `verify`/`analyse` honour the marker. The gate no longer
depends on a host-side `qdel` and cannot be silently skipped where `qdel`/`gh` are absent — the
failure mode of the 2026-11-24 22:33 stop, which only the host-side re-run completed at 22:52.

Everything else (population, arms, seeds, block count, extraction rule, reading) is unchanged; the
freeze is re-issued with the new module and plan hashes and now also pins the imported modules
(`e_revision`, `g4prime`, `reformalise`, `rollouts`, `lean`, `engine`). The 310 old rows are
discarded because the prompt changed. Pre-declared expectation: the plan heading removes the empty
completions, as E's determinate start does; if the amended pilot still fires, the cell returns to
amendment rather than proceeding.

## GPU-cluster host amendment (2026-11-25)

**Why.** The GPU work moved from the H200 cluster to the A40 cluster and the 398-block proofnet tail must resume
there. Two consequences:

1. **Data paths.** repointed `reformalise.py`'s `ROOT` and `harness/lean.py`'s `ARCHIVE` to the
   GPU-cluster homes of the same files. The freeze is re-issued: only those two input hashes move, and the
   change is the path string alone (same content, new home).
2. **Engine concurrency.** `generate` hardcoded the H200-cluster engine width (`max_num_seqs = 18`);
   `harness/engine.py` raises when that width times the 40,960-token length exceeds the KV cache —
   the failure already seen on 323's first GPU-cluster job. `generate` now takes `--max-num-seqs` (default:
   the frozen value, so old invocations are unchanged) and the tail resume submits with 4, which fits
   the GPU-cluster cache (4 x 40,960 = 163,840 <= 184,448 tokens).

**What does not change.** Population, arms, seeds, prompts and the 4,330 rows already generated:
`verify_prompts.py` over the present rows gives the same 0 mismatches as the H200-cluster run, and the
freeze re-issue moves only `module` (the new argv), `created`, and the two path files above. It
generates only the missing 398.
