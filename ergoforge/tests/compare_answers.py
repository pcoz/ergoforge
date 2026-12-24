# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Compares the answers of one state of the library with those of another, whatever the wording of a statement.

For a fixed set of questions (the named fixtures, pieces made by
tests/generate.py, and the six examples, each with every question form put of every thing), every answer's record
is taken whole, and the text of each statement that sentences.py makes is MAPPED to a token naming the statement
("<<S0.2>>": statement 2 of the piece at place 0 of the answer's system), using the sentences of the code that is
running. So the before and the after are compared byte for byte in every other field, the answer's own sentences
included: only the words of a statement may differ. The read-back's notes (their kinds and the statement numbers
they name) and the conclusions of each case are compared too.

    python ergoforge/tests/compare_answers.py write  DIR      the records, one file per unit, written as each lands
    python ergoforge/tests/compare_answers.py compare DIR     the same records made now, compared with DIR's
"""
import contextlib
import importlib.util
import io
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import ergoforge as I                       # noqa: E402
from ergoforge import sentences as S        # noqa: E402
from ergoforge import questions as Q        # noqa: E402
from ergoforge import readback as RB        # noqa: E402
import named_fixtures as F                  # noqa: E402
import generate as G                        # noqa: E402
import identity as ID                       # noqa: E402

N_GENERATED = 150
N_ACROSS = 10


def _tokens(system):
    """[(text, token)] for every statement of every piece of the system: its body and its body with a capital, the
    longest first."""
    pairs = []
    seen = {}
    for pi, p in enumerate(system.pieces):
        for st in p.statements:
            body = S.statement_body(st)
            tok = seen.setdefault(body, "<<S%d.%d>>" % (pi, st.number))
            pairs.append((body, tok))
            pairs.append((S.cap(body), tok))
    pairs.sort(key=lambda x: -len(x[0]))
    return pairs


def _map(x, pairs):
    if isinstance(x, str):
        for text, tok in pairs:
            if text and text in x:
                x = x.replace(text, tok)
        return x
    if isinstance(x, dict):
        return {k: _map(v, pairs) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_map(v, pairs) for v in x]
    return x


IDENTIFIER_MARK = "<<identifier>>"


def masked(rec):
    """The record with each piece's identifier, which is made afresh at every run, replaced by a fixed mark wherever
    the record gives one: the record's own, each of `pieces_named`, each ground and every other place that names a
    piece, and the groups of an audit. The revision, a digest of what the piece holds, is kept."""
    if isinstance(rec, dict):
        return {k: (IDENTIFIER_MARK if k == "identifier" else masked(v)) for k, v in rec.items()}
    if isinstance(rec, (list, tuple)):
        return type(rec)(masked(v) for v in rec)
    return rec


def mapped_record(a):
    return masked(_map(a.record(), _tokens(a.system)))


def _dump(x):
    return json.dumps(x, sort_keys=True, default=repr, ensure_ascii=False)


def answer_line(body, q, stand, case=None, across=False):
    try:
        a = body.ask(q, standing_in=stand, case=case, across=across)
        rec = mapped_record(a)
    except (KeyError, ValueError, TypeError) as e:
        rec = {"raised": type(e).__name__, "message": str(e)}
    return _dump({"question": [q.form, repr(getattr(q, "target", None)), repr(getattr(q, "change", None)),
                               getattr(q, "so", None)], "record": rec})


def piece_lines(piece, case):
    """The read-back's notes as kinds and numbers, and the case's conclusions: what the piece concludes apart from
    any question."""
    out = []
    notes = RB.check(piece, case)
    out.append(_dump({"notes": [[n.kind, list(n.data)] for n in notes.items]}))
    if piece.confirmed:
        try:
            c = Q.conclusions(piece, case)
            out.append(_dump({"conclusions": sorted([repr(k), repr(v)] for k, v in c.items())}))
        except Exception as e:      # noqa: BLE001
            out.append(_dump({"conclusions raised": type(e).__name__}))
    return out


def unit_lines(body, stand, case, across=False, seed=0):
    cs = case if isinstance(case, list) else ([case] if case is not None else [])
    own = [c for c in cs if c.piece is stand]
    lines = piece_lines(stand, own[0] if own else None)
    for q in ID.questions(stand, random.Random(seed)):
        lines.append(answer_line(body, q, stand, case, across))
    return lines


# ---------------------------------------------------------------- the fixed set of questions, as units

def named_units():
    out = []

    def add(name, body, stand, case, across=False):
        out.append((name, lambda: unit_lines(body, stand, case, across, seed=len(name))))
    for unknown in (I.TAKE_AS_NOT, I.HOLD_BACK):
        for extra in ([], [F.D], [F.F, F.D], [F.N]):
            p = F.carpet(unknown)
            p.confirm(by="the practitioner", case=F.carpet_case(p))
            add("carpet %s %s" % (unknown, "+".join(extra) or "plain"), I.Body([p]), p, F.carpet_case(p, extra))
    p, c, _ = F.tweety()
    add("tweety", I.Body([p]), p, c)
    p = F.a_or_b()
    add("a or b", I.Body([p]), p, None)
    for wb in (False, True):
        p = F.x_equals_y(wb)
        add("x y %s" % wb, I.Body([p]), p, None)
    p, c = F.twice(["s1", "another"])
    add("twice", I.Body([p]), p, c)
    A, ca, B, J = F.source_case()
    body = I.Body([A, B], [J])
    add("source A", body, A, [ca])
    add("source B across", body, B, [ca], True)
    add("source A across", body, A, [ca], True)
    p = F.accounts()
    add("accounts", I.Body([p]), p, None)
    p = I.Piece.read(os.path.join(HERE, "fixtures", "bosun.piece"))
    add("bosun", I.Body([p]), p, None)
    return out


def generated_units():
    out = []
    rng = random.Random(80)
    for n in range(N_GENERATED):
        p = G.piece(rng, "g", n_things=rng.choice((3, 4)))
        c = G.case(rng, p)
        out.append(("generated %d" % n, (lambda p=p, c=c, n=n: unit_lines(I.Body([p]), p, c, seed=n))))
    rng = random.Random(81)
    for n in range(N_ACROSS):
        a = G.piece(rng, "a", n_things=3)
        b = G.piece(rng, "b", n_things=3)
        j = G.joint(rng, a, b, conditional=0.3, bringing=0.5)
        ca, cb = G.case(rng, a), G.case(rng, b)
        body = I.Body([a, b], [j])
        out.append(("across %d" % n, (lambda body=body, a=a, ca=ca, cb=cb, n=n:
                                      unit_lines(body, a, [ca, cb], True, seed=100 + n))))
    return out


EXAMPLES = ("claim_decision", "fault_diagnosis", "examine_a_claim", "teaching", "across_departments", "interview")


def example_units():
    out = []
    for name in EXAMPLES:
        out.append(("example " + name, (lambda name=name: _example_lines(name))))
    return out


def _example_lines(name):
    """Every question the example asks, as it asks it; then every question form of every thing of each piece it
    stood in, with the case it gave."""
    asked = []
    real = Q.Body.ask

    def spy(self, question, standing_in, case=None, across=False):
        a = real(self, question, standing_in, case=case, across=across)
        asked.append((self, question, standing_in, case, across, a))
        return a
    Q.Body.ask = spy
    try:
        spec = importlib.util.spec_from_file_location("rb1_example_" + name,
                                                      os.path.join(ROOT, "ergoforge", "examples", name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with contextlib.redirect_stdout(io.StringIO()):
            module.main()
    finally:
        Q.Body.ask = real
    lines = []
    done = set()
    for k, (body, q, stand, case, across, a) in enumerate(asked):
        lines.append(_dump({"asked": k, "record": mapped_record(a)}))
    for k, (body, q, stand, case, across, a) in enumerate(asked):
        key = (id(body), id(stand), id(case) if not isinstance(case, list) else tuple(map(id, case)), across)
        if key in done:
            continue
        done.add(key)
        lines.extend(unit_lines(body, stand, case, across, seed=k))
    return lines


def units():
    return named_units() + generated_units() + example_units()


def _fname(name):
    return name.replace(" ", "_").replace("+", "-") + ".jsonl"


def write(folder):
    os.makedirs(folder, exist_ok=True)
    total = 0
    for name, fn in units():
        t0 = time.time()
        lines = fn()
        with open(os.path.join(folder, _fname(name)), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        total += len(lines)
        print("%-40s %5d lines  %.1fs" % (name, len(lines), time.time() - t0), flush=True)
    print("total lines:", total)


def compare(folder, log=None):
    """(units compared, lines compared, [(unit, line number, before, after)])."""
    diffs, n_units, n_lines = [], 0, 0
    for name, fn in units():
        t0 = time.time()
        with open(os.path.join(folder, _fname(name)), encoding="utf-8") as f:
            before = f.read().rstrip("\n").split("\n")
        after = fn()
        n_units += 1
        n_lines += max(len(before), len(after))
        here = 0
        for i in range(max(len(before), len(after))):
            x = before[i] if i < len(before) else None
            y = after[i] if i < len(after) else None
            if x != y:
                diffs.append((name, i + 1, x, y))
                here += 1
        if log:
            log("%-40s %5d lines  %d differ  %.1fs" % (name, len(after), here, time.time() - t0))
    return n_units, n_lines, diffs


if __name__ == "__main__":
    what, folder = sys.argv[1], sys.argv[2]
    if what == "write":
        write(folder)
    else:
        u, n, d = compare(folder, log=lambda s: print(s, flush=True))
        print("units %d, lines %d, differences %d" % (u, n, len(d)))
        for name, i, x, y in d[:5]:
            print("DIFF %s line %d\n  before %s\n  after  %s" % (name, i, (x or "")[:2000], (y or "")[:2000]))
