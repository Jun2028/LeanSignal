#!/usr/bin/env python3
"""237: verify the arm manipulation from the raw generation rows, before any contrast is read.

The experiment's only independent variable is the appended text: B shows the bare failure cue,
D shows the attempt's own diagnostic, G shows a same-theorem sibling's. This script reconstructs
each row's appended text from the frozen inputs (the boundary, diagnostic and sibling files the
generation read), tokenises it with the bank's tokenizer, and compares the length with the row's
`appended_tokens`. It also checks the frozen token arithmetic

    input_tokens = prompt_tokens + prefix_tokens + appended_tokens
    max_tokens   = 40960 - input_tokens

and that the row's prefix length equals its boundary row's. The check is length-exact: it compares
the token count of the reconstructed appended text, not token IDs, so a different appended string of
the same token length would not be caught. The constants below are copied from the frozen modules
(`plan_revision.py` for the cue/instruction, `e_revision.py` for the diagnostic truncation) and the
bank protocols (40,960-token context) at the freeze (`f620bfcd…`, pinned in `freeze.json`); the
module itself is frozen, so this check lives beside the record instead.

Usage, inside the study container (needs `transformers`; see `dev_log.md` for the command):

    python3 experiments/237-plan-revision/verify_prompts.py --work work/p237/work

Exit code 0 only if every checked row matches. `--first N` checks only the first N rows per bank
(the extraction pilot's window); `--no-tokenizer` checks the token arithmetic only.
"""
import argparse
import json
import re
from pathlib import Path

CUE = 'Your previous complete Lean 4 proof failed to compile.'
DIAG_LABEL = 'The Lean 4 compiler reported:'
INSTRUCTION = 'Provide a new detailed proof plan, then the complete corrected Lean 4 code.'
PLAN_HEAD = '\n\n### New Proof Plan\n\n'
DIAG_CHARS = 1200
DIAG_MESSAGES = 6
# The banks' `generation.max_model_len` in each frozen protocol.json (both 40960).
MAX_MODEL_LEN = 40960


def truncate_diag(text):
    """The frozen truncation rule: first 6 Lean messages, then the first 1,200 characters."""
    starts = [m.start() for m in re.finditer(r'(?m)^Candidate\.lean:\d+:\d+: (?:error|warning): ', text)]
    if len(starts) > DIAG_MESSAGES:
        text = text[:starts[DIAG_MESSAGES]]
    return text[:DIAG_CHARS].rstrip()


def appended_text(arm, diagnostic):
    text = '\n\n' + CUE
    if diagnostic:
        text += '\n\n' + DIAG_LABEL + '\n\n' + diagnostic
    return text + '\n\n' + INSTRUCTION + PLAN_HEAD


def rows(path):
    for line in Path(path).read_text().splitlines():
        if line.strip():
            yield json.loads(line)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--model', default='models/Goedel-LM__Goedel-Prover-V2-8B')
    p.add_argument('--banks', nargs='+', default=['goedel-proofnet', 'goedel-minif2f'])
    p.add_argument('--first', type=int, default=0, help='check only the first N rows per bank (0 = all)')
    p.add_argument('--no-tokenizer', action='store_true')
    a = p.parse_args()

    tok = None
    if not a.no_tokenizer:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(a.model)

    failed = 0
    for bank in a.banks:
        boundary = {(r['theorem'], r['sample']): r for r in rows(a.work / ('boundary-%s.jsonl' % bank))}
        diag = {(r['theorem'], r['sample']): r['diagnostic']
                for r in rows(a.work / ('diag-%s.jsonl' % bank))}
        sibling = {(r['theorem'], r['sample']): r['wrong_diagnostic']
                   for r in rows(a.work / ('sibling-%s.jsonl' % bank))}
        checked, bad = 0, []
        for r in rows(a.work / ('gen-%s.jsonl' % bank)):
            if a.first and checked >= a.first:
                break
            checked += 1
            key = (r['theorem'], r['sample'])
            b = boundary[key]
            if r['prefix_tokens'] != b['prefix_tokens']:
                bad.append(('prefix', r['arm'], r['theorem'], r['sample'], r['k'],
                            r['prefix_tokens'], b['prefix_tokens']))
            want_in = b['prompt_tokens'] + r['prefix_tokens'] + r['appended_tokens']
            if r['input_tokens'] != want_in:
                bad.append(('input', r['arm'], r['theorem'], r['sample'], r['k'],
                            r['input_tokens'], want_in))
            if r['max_tokens'] + r['input_tokens'] != MAX_MODEL_LEN:
                bad.append(('max', r['arm'], r['theorem'], r['sample'], r['k'],
                            r['max_tokens'], MAX_MODEL_LEN - r['input_tokens']))
            if tok is None:
                continue
            shown = (truncate_diag(diag[key]) if r['arm'] == 'D'
                     else sibling[key] if r['arm'] == 'G' else '')
            want = len(tok.encode(appended_text(r['arm'], shown), add_special_tokens=False))
            if want != r['appended_tokens']:
                bad.append(('appended', r['arm'], r['theorem'], r['sample'], r['k'],
                            r['appended_tokens'], want))
        print('%s: %d rows checked, %d mismatches' % (bank, checked, len(bad)), flush=True)
        for row in bad[:20]:
            print('  MISMATCH', row)
        failed += len(bad)
    if failed:
        raise SystemExit('%d mismatching rows; do not read a contrast from this folder' % failed)
    print('all checked rows reproduce the frozen prompts')


if __name__ == '__main__':
    main()
