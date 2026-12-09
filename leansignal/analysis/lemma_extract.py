#!/usr/bin/env python3
"""Intermediate `have` lemmas in saved whole-proof attempts: extraction, normalisation, agreement.

Pure text, no Lean and no outcome. For each attempt's verified-code block (the same
`full_code` the verifier compiles) it finds every line-start `have NAME [binders] : T :=`
tactic, the span of its proof, the earlier `have`s in scope and which of them the
lemma's statement or proof mentions, normalises the statement, applies the
non-trivial filter and counts agreement (other attempts of the theorem that state
the same normalised lemma).
"""
import re
import unicodedata

OPEN, CLOSE = '([{⟨⦃', ')]}⟩⦄'
IDENT = r"[^\W\d][\w'!?₀-₉ₐ-ₜ]*"
HAVE_RE = re.compile(r'^(\s*)((?:[·.]\s+)*)have\b')
BINDER_TOKENS = {'∀', '∃', '∃!', 'fun', 'λ', '∑', '∏', '⋃', '⋂', '⨆', '⨅', '∫'}
MIN_CHARS = 8


def theorem_header_end(code):
    """Index just after the main theorem's `:= by` (the verifier's statement/proof split)."""
    m = re.search(r'((?:^|\s)theorem\s+.*?:=\s*by)', code, re.DOTALL)
    return m.end() if m else None


def split_depth0(text, seps, stop=None):
    """Positions in text of any of seps (strings) at bracket depth 0, in order."""
    out, depth, i = [], 0, 0
    while i < len(text):
        c = text[i]
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            depth -= 1
        elif depth == 0:
            for s in seps:
                if text.startswith(s, i):
                    out.append((i, s))
                    if s == stop:
                        return out
                    break
        i += 1
    return out


def parse_header(code):
    """Theorem binders [(names, type_text)] and conclusion text from the statement header."""
    end = theorem_header_end(code)
    m = re.search(r'(?:^|\s)theorem\s+(\S+)', code)
    head = code[m.end():end - len('by')].rstrip()
    assert head.endswith(':=')
    head = head[:-2]
    binders, i = [], 0
    while i < len(head):
        c = head[i]
        if c.isspace():
            i += 1
            continue
        if c in '([{⦃':
            depth, j = 0, i
            while j < len(head):
                if head[j] in OPEN:
                    depth += 1
                elif head[j] in CLOSE:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            inner = head[i + 1:j]
            colon = split_depth0(inner, [':'])
            if colon:
                names = inner[:colon[0][0]].split()
                binders.append((names, inner[colon[0][0] + 1:].strip()))
            else:
                binders.append(([], inner.strip()))
            i = j + 1
            continue
        if c == ':':
            return binders, head[i + 1:].strip()
        i += 1
    return binders, ''


def tokens(text):
    text = unicodedata.normalize('NFC', text)
    for a, b in (('->', '→'), ('<=', '≤'), ('>=', '≥'), ('!=', '≠'), ('=>', '↦'), ('λ', 'fun'),
                 ('<->', '↔')):
        text = text.replace(a, b)
    return re.findall(IDENT + r"|\d+(?:\.\d+)?|\S", text)


def normalise(statement):
    """Canonical text: unified notation, single spacing, bound variables renamed, outer parens dropped."""
    toks = tokens(statement)
    rename, out, k, i = {}, [], 0, 0
    while i < len(toks):
        t = toks[i]
        if t in BINDER_TOKENS or (t == '∃' and i + 1 < len(toks) and toks[i + 1] == '!'):
            out.append(t)
            i += 1
            while i < len(toks) and toks[i] not in (',', ':', '↦', 'in', '∈', '<', '≤', '>', '≥', '≠'):
                if re.fullmatch(IDENT, toks[i]) and toks[i] not in ('fun',):
                    new = '_b%d' % k
                    k += 1
                    rename[toks[i]] = new
                    out.append(new)
                elif toks[i] == '(' or toks[i] == ')':
                    out.append(toks[i])
                elif toks[i] == '!':
                    out.append(toks[i])
                else:
                    break
                i += 1
            continue
        out.append(rename.get(t, t))
        i += 1
    while len(out) >= 2 and out[0] == '(' and out[-1] == ')' and _balanced(out[1:-1]):
        out = out[1:-1]
    return ' '.join(out)


def _balanced(toks):
    depth = 0
    for t in toks:
        if t in OPEN:
            depth += 1
        elif t in CLOSE:
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def compact_len(norm):
    return len(norm.replace(' ', ''))


def mentions(text, name):
    return re.search(r"(?<![\w'.₀-₉])" + re.escape(name) + r"(?![\w'!?₀-₉])", text) is not None


def indent(line):
    return len(line) - len(line.lstrip(' '))


def parse_haves(body):
    """Line-start `have`s of a proof body (text after the theorem's `:= by`).

    Returns dicts: line (index of the `have` line), col (column of `have`), name, binders,
    statement (None if untyped or unparsable), proof kind ('by' or 'term'), the offsets
    of ':=' and of the proof's first and last line, the inline proof text."""
    lines = body.split('\n')
    starts = [0]
    for ln in lines[:-1]:
        starts.append(starts[-1] + len(ln) + 1)
    out = []
    for li, ln in enumerate(lines):
        m = HAVE_RE.match(ln)
        if not m:
            continue
        col = m.end() - len('have')
        pos = starts[li] + m.end()
        rest = body[pos:]
        h = dict(line=li, col=col, name=None, binders='', statement=None)
        j = len(rest) - len(rest.lstrip())
        nm = re.match(IDENT, rest[j:])
        if nm and nm.group(0) not in ('by',):
            h['name'] = nm.group(0)
            j += nm.end()
        else:
            h['name'] = 'this'
        seps = split_depth0(rest[j:], [':=', ':'], stop=':=')
        colon = None
        for p, s in seps:
            if s == ':':
                colon = p
                break
            if s == ':=':
                break
        assign = next((p for p, s in seps if s == ':='), None)
        if assign is None:
            out.append(h)
            continue
        if colon is not None and colon < assign:
            h['binders'] = rest[j:j + colon].strip()
            h['statement'] = rest[j + colon + 1:j + assign].strip()
        a_abs = pos + j + assign
        h['assign'] = a_abs
        after = body[a_abs + 2:]
        a_line = body.count('\n', 0, a_abs)
        line_end = body.find('\n', a_abs)
        line_end = len(body) if line_end < 0 else line_end
        inline = body[a_abs + 2:line_end].strip()
        if re.match(r'by\b', inline):
            h['kind'] = 'by'
            inline = inline[2:].strip()
        else:
            h['kind'] = 'term'
        h['inline'] = inline
        last = a_line
        k = a_line + 1
        while k < len(lines):
            if lines[k].strip() == '':
                k += 1
                continue
            if indent(lines[k]) <= col:
                break
            last = k
            k += 1
        h['assign_line'] = a_line
        h['last_line'] = last
        h['statement_lines'] = (li, a_line)
        out.append(h)
    return out, lines


def in_scope(haves, lines, j, k):
    """Is have j (earlier) in scope at have k: k starts after j's proof, inside j's block."""
    hj, hk = haves[j], haves[k]
    if 'last_line' not in hj or hk['line'] <= hj['last_line']:
        return False
    for li in range(hj['line'] + 1, hk['line'] + 1):
        if lines[li].strip() and indent(lines[li]) < hj['col']:
            return False
    return hk['col'] >= hj['col']


def proof_text(h, lines):
    if 'last_line' not in h:
        return ''
    return '\n'.join([h['inline']] + lines[h['assign_line'] + 1:h['last_line'] + 1])


def self_test():
    assert normalise('∀ x : ℝ, x^2 >= 0') == normalise('∀ y:ℝ, y ^ 2 ≥ 0')
    assert normalise('(a + b = 2)') == normalise('a+b=2')
    assert normalise('a ≤ b') != normalise('b ≤ a')
    body = ('\n  have h₁ : x = 2 := by\n    linarith\n  have h₂ (y : ℝ) : y + x = y + 2 := by rw [h₁]\n'
            '  · have h₃ : x > 0 := by\n      nlinarith [h₁]\n    exact h₃\n  linarith')
    hs, lines = parse_haves(body)
    assert [h['name'] for h in hs] == ['h₁', 'h₂', 'h₃'], hs
    assert hs[1]['binders'] == '(y : ℝ)' and hs[1]['statement'] == 'y + x = y + 2'
    assert hs[2]['last_line'] == 5 and in_scope(hs, lines, 0, 2) and not in_scope(hs, lines, 2, 1)
    assert mentions('rw [h₁]', 'h₁') and not mentions('rw [h₁₂]', 'h₁') and mentions('h₁.le', 'h₁')
    b, c = parse_header('theorem t (x y : ℝ) (h₀ : x + y = 5) :\n  x = 3 := by\n')
    assert b == [(['x', 'y'], 'ℝ'), (['h₀'], 'x + y = 5')] and c == 'x = 3', (b, c)
    print('lemma_extract self-test passed')


if __name__ == '__main__':
    self_test()
