# Amendment 2 — 2026-11-25 23:15 SGT, before any sample

**State at this amendment. No 319 sample exists.** The pilot job `XXXXXX` was submitted at
22:35 SGT and queued; it had not started. Its frozen launch args did not pass `--model`, whose
module default was `None`, so the job would have stopped at engine load with `LLM(model='None')`;
the pilot was cancelled before it started and is resubmitted under this amendment as PBS
`XXXXXX` (2026-11-25 23:10 SGT). No generation, verification or reading of
any 319 row exists.

**Trigger.** Three defects found before the first sample, while checking the freeze against the
pilot's submission record (the lesson: a queued job's pinned inputs must be checked before it
starts, not at launch):

1. **The pilot would not have loaded a model.** The submission args omit `--model` (unlike 237's
   jobs) and the module's `--model` default was `None`; `generation_engine(None, …)` builds
   `LLM(model='None')`. Fixed with the frozen Goedel path as the default
   (`models/Goedel-LM__Goedel-Prover-V2-8B`, as 237 and the other studies
   use). This is launch plumbing, not design.
2. **Rounds r > 0 showed the round-0 diagnostic.** The plan's loop is "round r+1 shows round r's
   extracted code and round r's diagnostic", but `generate`'s prompt builder passed the *original
   attempt's* capture for every round (`arm_text(arm, diag_text(diags[...]))`, ignoring the
   previous round's diagnostic that `shown_context` had returned). Round 0 is unaffected; rounds 1-2
   would have shown a stale diagnostic next to the advancing code, and the Filler was sized from the
   advancing diagnostic while Own showed the stale one. Fixed: the Own arm takes the previous
   round's truncated diagnostic (the verify row's `diagnostic`), and `self_test` now checks a
   round-1 cell. This implements the frozen plan; it does not change it.
3. **The Filler was character-matched, not token-matched.** PLAN.md and `CRITIC_FIXES.md` claimed a
   character-length match, while 337's own plan (`experiments/337-diagnostic-test/PLAN.md`) says a
   character-matched filler is far shorter in tokens (Lean diagnostics tokenise at roughly one
   character per token on the GPU-cluster tokenizer; English at about 4.6), so Own − Filler confounded
   content with prompt tokens in the direction that favours a false positive. Fixed to 337's rule:
   the Filler is the frozen neutral passage (`leansignal/studies/filler_corpus.txt`, no Lean or
   task words), cut in **token space** so the FULL appended Filler prompt has the Own prompt's
   token count; a one-character suffix reaches the counts a direct prefix skips, and the realised
   residual is recorded per cell (`filler_token_delta`) and reported (`token_match` in
   `analysis.json`).

**Why this is not a goalpost move.** No sample exists and no outcome has been generated, let alone
read. The population, draws, seeds, arms, prompt templates, co-primaries A (λ = 0.3 token charge)
and B (call-matched), reading categories and the family of pre-declared secondaries are unchanged.
The Filler's matching rule is made what the plan already claimed and what 337 already documents;
the round-text fix makes the code do what the frozen plan states; the model default is launch
plumbing. The new `content_scope` rule is conservative: it forbids a content claim altogether
unless the token-matched contrast is positive, so it can only narrow what the record may say.

**What changed, file by file.**

- `leansignal/studies/rloop.py`: `--model` default; `shown_context` returns the cell's Own text (not
  its character length); `generate` uses the arm's shown text (round r > 0 = round r-1's
  diagnostic); `filler_for`/`cell_text` implement the token match; `freeze_inputs()` pins
  `filler_corpus.txt`; gen rows carry `shown_text_sha256` and `filler_token_delta`; `analyse`
  reports `token_match` and writes `content_scope`; `self_test` covers the round-1 text, the token
  match and the arm dispatch.
- `experiments/319-rloop/PLAN.md`: Filler row and prompt paragraph (token matching), content-scope
  rule, Filler secondary wording, pre-written positive sentence scoped by `content_scope`.
- `experiments/319-rloop/AMENDMENT-2.md`: this file.

**Freeze.** Re-issued pre-sample from the amended module: `freeze.json` (work folder
`work/p319/work`, committed record copy) now pins the amended module and plan and adds
`filler_corpus`. The cancelled pilot's job directory (`319-pilot-gpu`) stays as the record of the
pre-amendment submit; the resubmitted pilot is `319-pilot-gpu2` (PBS `XXXXXX`), recorded in the
record and the live queue board.

**Verification.** `python3 -m leansignal.studies.rloop self-test` passes; the full suite passes
(`tests/run.sh`, in the study container); a real-tokenizer probe over eight diagnostics from
`work/p237/work/diag-goedel-minif2f.jsonl` (137-1,200 characters) matched the appended
prompt token count **exactly (residual 0) in all eight**, at about 0.13 s per cell; the re-freeze
and the resubmitted pilot are checked against the staged work folder with the study's own
`check_freeze` before the job starts.
