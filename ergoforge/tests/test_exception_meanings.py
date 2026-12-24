# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The presumption serves its statement only; "goes with" is one direction."""
import os
import random
import sys
import unittest

import ergoforge as I
from ergoforge import stored
import named_fixtures as F
import generate as G
import oracle_merged as O

HERE = os.path.dirname(os.path.abspath(__file__))


def names(answer, line):
    out = set()
    for m in line.mids:
        mem = answer.system.by_id[m]
        if mem.kind == "statement":
            out.add("st%d" % mem.obj.number)
        else:
            lit = mem.obj.lit
            out.add(("case " if lit.pos else "case not ") + answer.piece.thing_of(lit.h).phrase)
    return frozenset(out)


def exception_piece(holds):
    p = I.Piece.begin(about="e", by="t")
    s = p.source("rule")
    p.state(when="A", then="B", kind=I.FOLLOWS_FROM, holds=holds, except_when="E", if_unknown=I.TAKE_AS_NOT,
            on=[s], held=I.SURE).confirm()
    p.confirm(by="t")
    c = I.Case.begin(p, about="c")
    c.given("A", on=[c.source("seen")], held=I.SURE)
    return p, c


class Presumption(unittest.TestCase):
    def test_always_and_normally(self):
        for holds in (I.ALWAYS, I.NORMALLY):
            p, c = exception_piece(holds)
            a = I.Body([p]).ask(I.IsItSo("B"), standing_in=p, case=c)
            self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY), holds)
            self.assertEqual([names(a, l) for l in a.grounds], [frozenset({"case A", "st1"})])
            self.assertEqual(len(a.presumed), 1)
            self.assertIn("Taken as not so, because you allowed it:   that E.", a.say())

    def test_exception_not_known(self):
        p = F.carpet()
        p.confirm(by="x")
        a = I.Body([p]).ask(I.IsItSo(F.N), standing_in=p, case=F.carpet_case(p))
        self.assertEqual(a.outcome, I.OPEN)
        self.assertIn("Not known.  Where statement 2 needed it, it was taken as not so", a.say())
        for holds in (I.ALWAYS, I.NORMALLY):
            q, c = exception_piece(holds)
            self.assertEqual(I.Body([q]).ask(I.IsItSo("E"), standing_in=q, case=c).outcome, I.OPEN)

    def test_generated_against_oracle(self):
        rng = random.Random(31)
        checked = 0
        for n in range(300):
            p = G.piece(rng, "x", n_things=rng.choice((3, 4)), exc=0.6)
            c = G.case(rng, p)
            w = O.World([("A", p, c)])
            for st in p.statements:
                for e, u in st.exceptions:
                    if u != I.TAKE_AS_NOT:
                        continue
                    a = I.Body([p]).ask(I.IsItSo(I.Lit(e.h, True, True)), standing_in=p, case=c)
                    got = (a.outcome, a.holds) if a.outcome != I.PIECE_WANTING else ("EMPTY", None)
                    self.assertEqual(got, w.outcome("A", I.Lit(e.h, True, True)))
                    checked += 1
        self.assertGreater(checked, 100)
        print("\ncounts generated: %d exception things asked" % checked)

    def test_unrelated_particular(self):
        p = F.carpet()
        p.confirm(by="x")
        b = I.Body([p])
        before = b.ask(I.IsItSo(F.N), standing_in=p, case=F.carpet_case(p))
        after = b.ask(I.IsItSo(F.N), standing_in=p, case=F.carpet_case(p, [F.D]))
        self.assertEqual((before.outcome, before.holds), (I.OPEN, None))
        self.assertEqual((after.outcome, after.holds), (I.OPEN, None))

    def test_learning_the_exception(self):
        p = F.carpet()
        p.confirm(by="x")
        b = I.Body([p])
        a = b.ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p, [F.N]))
        self.assertEqual(a.outcome, I.OPEN)
        self.assertFalse(any("st2" in names(a, l) for l in a.grounds))
        a = b.ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p, [I.Not(F.N)]))
        self.assertEqual((a.outcome, a.holds), (I.DENIAL_FOLLOWS, I.NORMALLY))
        self.assertEqual([names(a, l) for l in a.grounds],
                         [frozenset({"case " + F.W, "case " + F.TEN, "case not " + F.N, "st2", "st3"})])
        self.assertEqual(a.presumed, [])
        for holds in (I.ALWAYS, I.NORMALLY):
            q, c = exception_piece(holds)
            c2, withdrawn = c.learn("E", on=["seen"], held=I.SURE)
            self.assertEqual(I.Body([q]).ask(I.IsItSo("B"), standing_in=q, case=c2).outcome, I.OPEN)
            self.assertIn("B", [w["thing"] for w in withdrawn])
            c3, _ = c.learn(I.Not("E"), on=["seen"], held=I.SURE)
            a = I.Body([q]).ask(I.IsItSo("B"), standing_in=q, case=c3)
            self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, holds))
            self.assertEqual(a.presumed, [])
            self.assertEqual([names(a, l) for l in a.grounds], [frozenset({"case A", "case not E", "st1"})])


class GoesWith(unittest.TestCase):
    def piece(self, both):
        p = I.Piece.begin(about="symptoms", by="a clinician")
        s = p.source("practice")
        p.state(this="fever", that="flu", kind=I.GOES_WITH, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
        if both:
            p.state(this="flu", that="fever", kind=I.GOES_WITH, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
        p.confirm(by="the clinician")
        return p

    def ask(self, p, given):
        c = I.Case.begin(p, about="c")
        c.given(given, on=[c.source("seen")], held=I.SURE)
        a = I.Body([p]).ask(I.IsItSo("flu"), standing_in=p, case=c)
        return (a.outcome, a.holds)

    def test_one_direction_only(self):
        one, two = self.piece(False), self.piece(True)
        self.assertEqual(self.ask(one, I.Not("fever")), (I.OPEN, None))
        self.assertEqual(self.ask(two, I.Not("fever")), (I.DENIAL_FOLLOWS, I.ALWAYS))
        self.assertEqual(self.ask(one, "fever"), (I.FOLLOWS, I.ALWAYS))
        m = one.statement(1).means()
        self.assertIn("This means: where fever, flu.", m)
        self.assertIn("It does not mean that, where flu, fever", m)
        self.assertIn("or that either produces the other", m)


class StoredForm(unittest.TestCase):
    def test_earlier_forms(self):
        text = stored.write_piece(F.carpet())
        self.assertTrue(text.startswith("ergoforge piece, stored form 3\n"))
        old = text.replace("ergoforge piece, stored form 3", "ergoforge piece, stored form 1", 1)
        with self.assertRaises(I.EarlierForm):          # an earlier form is read only when asked for
            stored.read_piece(old)
        with self.assertRaises(stored.OldForm) as cm:
            stored.read_piece(old, earlier=True)
        self.assertIn("statements 4 would change their meaning", str(cm.exception))
        p, _, _ = F.tweety()
        old = stored.write_piece(p).replace("stored form 3", "stored form 1", 1)
        self.assertEqual(stored.read_piece(old, earlier=True).to_data(), p.to_data())


if __name__ == "__main__":
    unittest.main()
