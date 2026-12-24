# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Every sentence parses back.

For every statement of a fixed set of pieces (the named fixtures, pieces of tests/generate.py, the pieces of the
examples and the bosun's piece), the sentence `sentences.statement_body` makes is given to the small reader of
sentence_reader.py, written apart from sentences.py; it must be read back exactly one way, and that way must be the
statement's kind, sides, way of holding and exceptions. Every pair said as one sentence is read back the same way. The
same is done once more with negative phrases given to the things. And within each piece, no two different statements say
the same sentence.
"""
import contextlib
import importlib.util
import io
import os
import random
import unittest

import ergoforge as I
from ergoforge import sentences as S
from ergoforge import questions as Q
import named_fixtures as F
import generate as G
import sentence_reader as RD

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def identity_pieces():
    """(name, piece) for the fixed set."""
    out = []
    for unknown in (I.TAKE_AS_NOT, I.HOLD_BACK):
        out.append(("carpet %s" % unknown, F.carpet(unknown)))
    out.append(("tweety", F.tweety()[0]))
    out.append(("a or b", F.a_or_b()))
    out.append(("x y", F.x_equals_y(False)))
    out.append(("x y bringing", F.x_equals_y(True)))
    out.append(("twice", F.twice(["s1", "another"])[0]))
    A, _, B, _ = F.source_case()
    out += [("source A", A), ("source B", B)]
    out.append(("accounts", F.accounts()))
    out.append(("bosun", I.Piece.read(os.path.join(HERE, "fixtures", "bosun.piece"))))
    rng = random.Random(80)
    for n in range(150):
        p = G.piece(rng, "g", n_things=rng.choice((3, 4)))
        G.case(rng, p)
        out.append(("generated %d" % n, p))
    rng = random.Random(81)
    for n in range(10):
        a = G.piece(rng, "a", n_things=3)
        b = G.piece(rng, "b", n_things=3)
        out += [("across a %d" % n, a), ("across b %d" % n, b)]
    for name in ("claim_decision", "fault_diagnosis", "examine_a_claim", "teaching", "across_departments",
                 "interview"):
        for k, p in enumerate(example_pieces(name)):
            out.append(("example %s %d" % (name, k), p))
    return out


def example_pieces(name):
    seen = []
    real = Q.Body.ask

    def spy(self, question, standing_in, case=None, across=False):
        for p in self.pieces:
            if not any(p is x for x in seen):
                seen.append(p)
        return real(self, question, standing_in, case=case, across=across)
    Q.Body.ask = spy
    try:
        spec = importlib.util.spec_from_file_location("rb2_example_" + name,
                                                      os.path.join(ROOT, "ergoforge", "examples", name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with contextlib.redirect_stdout(io.StringIO()):
            module.main()
    finally:
        Q.Body.ask = real
    return seen


def lit_words(p, lit):
    """A literal as the model holds it, in words, by rules written here (not by sentences.py)."""
    t = p.thing_of(lit.h)
    if t.values:
        return "%s is %s%s" % (t.phrase, "" if lit.pos else "not ", lit.v)
    if lit.pos:
        return t.phrase
    return getattr(t, "not_phrase", None) or "it is not so that %s" % t.phrase


def expected(st):
    p = st.piece
    k = st.kind
    if k in I.MANY_SIDED:
        return (k, st.holds, tuple(lit_words(p, l) for l in st.among), (), ())
    if k == I.MUST_OR_MAY:
        return (k, st.holds, (st.this + ((" " + st.that) if st.that else ""),), (), ())
    if k in (I.CONSISTS_OF, I.MORE_THAN, I.LESS_THAN, I.COMES_BEFORE, I.IS_LIKE):
        return (k, st.holds, (st.this,), (st.that,), ())
    own = tuple(getattr(st, "exception_own", ()) or ()) or ((None, None),) * len(st.exceptions)
    return (k, st.holds, tuple(lit_words(p, l) for l in st.this), tuple(lit_words(p, l) for l in st.that),
            tuple((lit_words(p, e), h) for (e, _), (h, _f) in zip(st.exceptions, own)))


def reader(p):
    return RD.reader_for([(t.phrase, t.values, getattr(t, "not_phrase", None)) for t in p.things])


EQUIVALENT = []          # (piece, sentence, the two readings) read two ways that mean the same


def equivalent(want, r):
    """The other statement that says the same sentence and means the same: "A required
    for not b" is said "if <not A>, then b", which is also how "<not A> follows from... then b" is said; a pair "A if,
    and only if, <not b>" reads the same with its sides either way round. None where there is none."""
    k, h, A, B, e = want
    if k == "pair":
        return ("pair", h, B, A, e)
    if k == I.REQUIRED_FOR and len(A) == 1 and len(B) == 1 and B[0] in r.neg and B[0] not in r.plain_pos \
            and A[0] in r.neg:
        return (I.FOLLOWS_FROM, h, (r.neg[A[0]],), (r.neg[B[0]],), e)
    if k == I.FOLLOWS_FROM and len(A) == 1 and len(B) == 1 and B[0] in r.plain_pos and A[0] in r.neg:
        return (I.REQUIRED_FOR, h, (r.neg[A[0]],), (r.neg[B[0]],), e)
    return None


def _judge(r, name, what, body, got, want, faults):
    if got == [want]:
        return
    eq = equivalent(want, r)
    if eq is not None and sorted(got) == sorted({want, eq}):
        EQUIVALENT.append((name, body, tuple(sorted(got))))
        return
    faults.append("%s, %s: %r read as %r, wanted %r" % (name, what, body, got, want))


def check_piece(test, name, p):
    """(statements read, pairs read, faults)."""
    r = reader(p)
    faults = []
    said = {}
    n_st = n_pairs = 0
    for st in p.statements:
        body = S.statement_body(st)
        want = expected(st)
        n_st += 1
        _judge(r, name, "statement %d" % st.number, body, r.read(body), want, faults)
        key = st.prop_key()
        if body in said and said[body][0] != key and equivalent(want, r) != said[body][1]:
            faults.append("%s: two different statements say %r" % (name, body))
        said.setdefault(body, (key, want))
    pairs = getattr(S, "pairs", None)
    for r_st, s_st in (pairs(p) if pairs else []):
        body = S.pair_body(r_st, s_st)
        e = expected(r_st)
        n_pairs += 1
        _judge(r, name, "statements %d and %d" % (r_st.number, s_st.number), body, r.read(body), ("pair",) + e[1:],
               faults)
    return n_st, n_pairs, faults


def negative_pieces(rng, n):
    """Pieces with "is required for" and pairs whose conclusion is negative, which the fixed set may
    hold few of: one to four conditions, some negative, held always or normally, some with an exception."""
    out = []
    for k in range(n):
        names = ["n%d" % i for i in range(1, 8)]
        p = I.Piece.begin(about="negative conclusions %d" % k, by="generated")
        src = p.source("s")
        for nm in names:
            p.thing(nm, not_phrase=("%s fails" % nm) if rng.random() < 0.3 else None)
        for _ in range(rng.randint(2, 5)):
            this = [I.Not(x) if rng.random() < 0.3 else x for x in rng.sample(names[:4], rng.choice((1, 1, 2, 3, 4)))]
            that = I.Not(rng.choice(names[4:6]))
            kw = dict(this=this, that=that, holds=rng.choice((I.ALWAYS, I.NORMALLY)), on=[src], held=I.SURE)
            if rng.random() < 0.3:
                kw.update(except_when=names[6], if_unknown=I.HOLD_BACK)
            p.state(kind=I.REQUIRED_FOR, **kw)
            if rng.random() < 0.5:
                p.state(kind=I.SUFFICIENT_FOR, **kw)
        out.append(p)
    return out


class ParseBack(unittest.TestCase):
    def test_identity_set(self):
        del EQUIVALENT[:]
        faults, n_st, n_pairs, n_p = [], 0, 0, 0
        for name, p in identity_pieces():
            a, b, f = check_piece(self, name, p)
            n_st += a
            n_pairs += b
            n_p += 1
            faults += f
        print("\ncounts: %d pieces, %d statements, %d pairs read back; %d read two ways that mean the same; "
              "%d faults" % (n_p, n_st, n_pairs, len(EQUIVALENT), len(faults)))
        for f in faults[:20]:
            print("  " + f)
        self.assertGreater(n_st, 500)
        self.assertGreater(n_pairs, 1)
        self.assertEqual(faults, [])

    def test_generated_pairs(self):
        """Pairs made on purpose (the generator of test_read_back_pairs), each read back as one sentence."""
        import test_read_back_pairs as P5
        rng = random.Random(7)
        faults, n_pairs, n_said = [], 0, 0
        for k in range(100):
            p, x, y = P5.make(rng)
            r_, s_ = sorted((p.statement(x), p.statement(y)), key=lambda t: t.kind != I.REQUIRED_FOR)
            n_said += S.pair_said(r_, s_)     # a pair with both sides negative is said apart
            _, b, f = check_piece(self, "pairs %d" % k, p)
            n_pairs += b
            faults += f
        print("\ncounts generated pairs: %d pairs said as one sentence (of 100 made; the rest have both sides negative "
              "and are said apart); %d faults" % (n_pairs, len(faults)))
        for f in faults[:10]:
            print("  " + f)
        self.assertEqual(n_pairs, n_said)
        self.assertGreater(n_pairs, 50)
        self.assertEqual(faults, [])

    def test_negative_conclusions(self):
        """Generated "is required for" statements and pairs with negative conclusions."""
        del EQUIVALENT[:]
        faults, n_st, n_pairs = [], 0, 0
        for k, p in enumerate(negative_pieces(random.Random(3), 120)):
            a, b, f = check_piece(self, "negative %d" % k, p)
            n_st += a
            n_pairs += b
            faults += f
        print("\ncounts negative conclusions: %d statements, %d pairs; %d read two ways that mean the same; "
              "%d faults" % (n_st, n_pairs, len(EQUIVALENT), len(faults)))
        for x in EQUIVALENT[:3]:
            print("  read two ways, the same in meaning: %r" % (x[1],))
        for f in faults[:10]:
            print("  " + f)
        self.assertGreater(n_pairs, 20)
        self.assertEqual(faults, [])

    def test_with_negative_phrases(self):
        """The same, with every second thing given a negative phrase of its own."""
        faults, n_st = [], 0
        for name, p in identity_pieces():
            p = p.copy_unconfirmed()            # a confirmed piece's things cannot be changed
            for i, t in enumerate(p.things):
                if not t.values and i % 2 == 0:
                    t.not_phrase = "%s fails to hold" % t.phrase
            a, _, f = check_piece(self, name + " (negative phrases)", p)
            n_st += a
            faults += f
        print("\ncounts with negative phrases: %d statements; %d faults" % (n_st, len(faults)))
        for f in faults[:10]:
            print("  " + f)
        self.assertEqual(faults, [])

    def test_bosun_with_proposed_negatives(self):
        """The bosun's piece with each negative the proposer can make, taken as given."""
        p = I.Piece.read(os.path.join(HERE, "fixtures", "bosun.piece")).copy_unconfirmed()
        for t in p.things:
            t.not_phrase = S.propose_not(t.phrase)
        _, _, f = check_piece(self, "bosun (proposed negatives)", p)
        self.assertEqual(f, [])


if __name__ == "__main__":
    unittest.main()
