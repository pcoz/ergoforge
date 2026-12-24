# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""No answer is stronger than what it rests on."""
import random
import unittest

import ergoforge as I
import generate as G
import oracle_merged as O

ORDER = {I.UNSURE: 0, I.FAIRLY_SURE: 1, I.SURE: 2}


def is_normal(system, mid):
    m = system.by_id[mid]
    return bool(m.normal)


class Generated(unittest.TestCase):
    """(a), (b) and (c) on 300 generated pieces, every thing asked."""

    def test_generated(self):
        rng = random.Random(3)
        n_pieces = n_answers = n_always = n_normally = 0
        for n in range(300):
            p = G.piece(rng, "x", n_things=rng.choice((3, 4)), n_statements=(2, 5))
            c = G.case(rng, p)
            body = I.Body([p])
            w = O.World([("A", p, c)])
            n_pieces += 1
            for t in p.things:
                a = body.ask(I.IsItSo(t.phrase), standing_in=p, case=c)
                n_answers += 1
                truth = w.outcome("A", I.Lit(t.handle, True, True))
                got = (a.outcome, a.holds) if a.outcome not in (I.PIECE_WANTING, I.CONTRADICTION) else ("EMPTY", None)
                # (c): the library gives what the oracle gives: no converse, nothing stronger
                self.assertEqual(got, truth, "piece %d, thing %s" % (n, t.phrase))
                for l in a.grounds:
                    # (b): each line's firmness is the least of its members
                    least = min((a.system.by_id[m].firm for m in l.mids), key=lambda g: ORDER[g])
                    self.assertEqual(l.firmness, least)
                    # (a)
                    if a.holds == I.ALWAYS:
                        self.assertFalse(any(is_normal(a.system, m) and a.system.by_id[m].strict is None for m in l.mids),
                                         "an ALWAYS line uses a statement held normally")
                    if a.holds == I.NORMALLY:
                        self.assertTrue(any(is_normal(a.system, m) for m in l.mids), "a NORMALLY line with nothing normal")
                if a.holds == I.ALWAYS:
                    n_always += 1
                if a.holds == I.NORMALLY:
                    n_normally += 1
        self.assertEqual(n_pieces, 300)
        self.assertGreater(n_always, 50)
        self.assertGreater(n_normally, 50)
        print("\ncounts generated: %d pieces, %d answers, %d always, %d normally" % (n_pieces, n_answers, n_always, n_normally))


class Converse(unittest.TestCase):
    """(c): a one-way statement or correspondence never yields the converse."""

    def test_one_way_statement(self):
        p = I.Piece.begin(about="one way", by="t")
        s = p.source("s")
        p.state(when="A", then="B", kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
        p.state(this="A", that="C", kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
        p.state(this="D", that="E", kind=I.KIND_OF, holds=I.NORMALLY, on=[s], held=I.SURE).confirm()
        p.confirm(by="t")
        c = I.Case.begin(p, about="c")
        k = c.source("k")
        for x in ("B", "C", "E"):
            c.given(x, on=[k], held=I.SURE)
        b = I.Body([p])
        for x in ("A", "D"):
            self.assertEqual(b.ask(I.IsItSo(x), standing_in=p, case=c).outcome, I.OPEN, x)

    def test_one_way_correspondence(self):
        A = I.Piece.begin(about="the manager's", by="m")
        A.thing("a deduction can be supported")
        A.thing("other")
        A.state(when="other", then="a deduction can be supported", kind=I.FOLLOWS_FROM, holds=I.NORMALLY,
                on=[A.source("g")], held=I.SURE).confirm()
        A.confirm(by="m")
        B = I.Piece.begin(about="the lawyer's", by="l")
        B.thing("a deduction is lawful")
        B.state(when="the scheme was used", then="a deduction is lawful", kind=I.REQUIRED_FOR, holds=I.ALWAYS,
                on=[B.source("law")], held=I.SURE).confirm()
        B.confirm(by="l")
        J = I.Joint.begin(A, B, by="a third person")
        J.correspond(a="a deduction can be supported", b="a deduction is lawful", how=I.B_GIVES_A,
                     why="lawful also needs the scheme route", held=I.FAIRLY_SURE, carries=[I.WHAT_FOLLOWS])
        J.confirm(by="a third person")
        body = I.Body([A, B], [J])
        ca = I.Case.begin(A, about="c")
        ca.given("a deduction can be supported", on=[ca.source("r")], held=I.SURE)
        a = body.ask(I.IsItSo("a deduction is lawful"), standing_in=B, case=[ca], across=True)
        self.assertEqual(a.outcome, I.OPEN)
        cb = I.Case.begin(B, about="c")
        cb.given("a deduction is lawful", on=[cb.source("r")], held=I.SURE)
        a = body.ask(I.IsItSo("a deduction can be supported"), standing_in=A, case=[cb], across=True)
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.ALWAYS))
        self.assertEqual(a.firmness, [I.FAIRLY_SURE])
        self.assertIn("This does not say whether, where a deduction can be supported (the manager's), a deduction "
                      "is lawful (the lawyer's). I will leave that open.", J.say())


class Incomplete(unittest.TestCase):
    """(d): no defaults. Every required part must be said."""

    def setUp(self):
        self.p = I.Piece.begin(about="t", by="t")
        self.g = self.p.source("g")
        self.full = dict(when="A", then="B", kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[self.g], held=I.SURE)

    def test_each_part(self):
        for part in ("kind", "holds", "on", "held", "when", "then"):
            kw = dict(self.full)
            del kw[part]
            with self.assertRaises(I.Incomplete, msg=part):
                self.p.state(**kw)
            kw[part] = None if part != "on" else []
            with self.assertRaises(I.Incomplete, msg=part):
                self.p.state(**kw)
        with self.assertRaises(I.Incomplete):
            self.p.state(except_when="C", **self.full)
        with self.assertRaises(I.Incomplete):
            self.p.state(except_when=["C", "D"], if_unknown=I.TAKE_AS_NOT, **self.full)
        self.assertEqual(self.p.statements, ())
        self.assertEqual(self.p.things, (), "an incomplete statement must not leave things behind")
        s = self.p.state(except_when="C", if_unknown=I.HOLD_BACK, **self.full)
        self.assertEqual(s.exceptions[0][1], I.HOLD_BACK)

    def test_kinds_not_reasoned_also(self):
        with self.assertRaises(I.Incomplete):
            self.p.state(this="the motor", that="three parts", kind=I.CONSISTS_OF, on=[self.g], held=I.SURE)

    def test_particular_and_correspondence(self):
        self.p.state(**self.full).confirm()
        self.p.confirm(by="t")
        c = I.Case.begin(self.p, about="c")
        with self.assertRaises(I.Incomplete):
            c.given("A", held=I.SURE)
        with self.assertRaises(I.Incomplete):
            c.given("A", on=[c.source("r")])
        q = I.Piece.begin(about="u", by="u")
        q.thing("Z")
        J = I.Joint.begin(self.p, q, by="j")
        base = dict(a="A", b="Z", how=I.A_GIVES_B, why="w", held=I.SURE, carries=[I.WHAT_FOLLOWS])
        for part in ("how", "held", "carries", "why"):
            kw = dict(base)
            del kw[part]
            with self.assertRaises(I.Incomplete, msg=part):
                J.correspond(**kw)

    def test_unconfirmed_cannot_be_asked(self):
        self.p.state(**self.full)
        with self.assertRaises(I.NotConfirmed):
            self.p.confirm(by="t")
        with self.assertRaises(I.NotConfirmed):
            I.Body([self.p]).ask(I.IsItSo("A"), standing_in=self.p)


if __name__ == "__main__":
    unittest.main()
