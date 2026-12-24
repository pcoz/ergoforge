# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""What if; the audit kept apart; what was not taken in; firmness changes nothing; named values."""
import random
import unittest

import ergoforge as I
import named_fixtures as F
import generate as G


class WhatIf(unittest.TestCase):

    def piece(self):
        p = I.Piece.begin(about="pump", by="an engineer")
        g = p.source("the manual")
        p.state(this="excess pressure", that="seal failure", kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[g], held=I.SURE).confirm()
        p.state(this="seal failure", that="the pump stops", kind=I.BRINGS_ABOUT, holds=I.NORMALLY, on=[g],
                held=I.FAIRLY_SURE, except_when="the bypass is open", if_unknown=I.TAKE_AS_NOT).confirm()
        p.state(this="seal failure", that="a warning light", kind=I.GOES_WITH, holds=I.ALWAYS, on=[g], held=I.SURE).confirm()
        p.confirm(by="the engineer")
        return p

    def test_chain(self):
        p = self.piece()
        b = I.Body([p])
        a = b.ask(I.WhatIf("excess pressure", about="the pump stops"), standing_in=p)
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual(a.firmness, [I.FAIRLY_SURE])
        a = b.ask(I.WhatIf("a warning light", about="seal failure"), standing_in=p)
        self.assertEqual(a.outcome, I.NOT_LICENSED)
        a = b.ask(I.WhatIf("the pump stops", about="excess pressure"), standing_in=p)
        self.assertEqual(a.outcome, I.NOT_LICENSED, "a what-if never runs backwards along 'brings about'")

    def test_forcing_is_not_learning(self):
        """Learning a failed seal shows the warning light; making the seal fail does not produce the light."""
        p = self.piece()
        b = I.Body([p])
        c = I.Case.begin(p, about="c")
        c.given("seal failure", on=[c.source("seen")], held=I.SURE)
        self.assertEqual(b.ask(I.IsItSo("a warning light"), standing_in=p, case=c).outcome, I.FOLLOWS)
        self.assertEqual(b.ask(I.WhatIf("seal failure", about="a warning light"), standing_in=p).outcome, I.NOT_LICENSED)

    def test_joint_must_carry(self):
        A = I.Piece.begin(about="plant", by="x")
        A.state(this="the valve opens", that="flow rises", kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[A.source("m")],
                held=I.SURE).confirm()
        A.confirm(by="x")
        out = {}
        for carries in ([I.WHAT_FOLLOWS], [I.WHAT_FOLLOWS, I.WHAT_BRINGS_ABOUT]):
            B = I.Piece.begin(about="downstream", by="y")
            B.state(this="inflow is high", that="the tank fills", kind=I.BRINGS_ABOUT, holds=I.ALWAYS,
                    on=[B.source("n")], held=I.SURE).confirm()
            B.confirm(by="y")
            J = I.Joint.begin(A, B, by="z")
            J.correspond(a="flow rises", b="inflow is high", how=I.A_GIVES_B, why="the same pipe", held=I.SURE, carries=carries)
            J.confirm(by="z")
            body = I.Body([A, B], [J])
            a = body.ask(I.WhatIf("the valve opens", about="the tank fills"), standing_in=B, across=True)
            out[len(carries)] = a
            with self.assertRaises(KeyError):      # without across, the other piece's notions are not to hand
                body.ask(I.WhatIf("the valve opens", about="the tank fills"), standing_in=B)
        self.assertEqual(out[1].outcome, I.NOT_LICENSED)
        self.assertIn("not declared to carry what brings about what", out[1].say())
        self.assertEqual((out[2].outcome, out[2].holds), (I.FOLLOWS, I.ALWAYS))


class AuditApart(unittest.TestCase):

    def test_ask_never_audits(self):
        import ergoforge.readback as RB
        called = []
        real = RB.audit
        RB.audit = lambda *a, **k: called.append(1) or real(*a, **k)
        try:
            p = F.carpet()
            p.confirm(by="x")
            b = I.Body([p])
            for q in (I.IsItSo(F.S), I.CouldItBe(F.D), I.Why(F.S, so=False), I.WhatWouldSettle(F.K),
                      I.WhatIf(F.K, about=F.F)):
                a = b.ask(q, standing_in=p, case=F.carpet_case(p))
                self.assertFalse(a.examined["audited"])
                self.assertIn("Examined:", a.say())
                self.assertIn("the whole was not audited", a.say())
            self.assertEqual(called, [])
            au = b.audit([F.carpet_case(p)])
            self.assertEqual(called, [1])
            self.assertIn("THE AUDIT", au.say())
        finally:
            RB.audit = real

    def test_audit_finds_disagreement(self):
        A = I.Piece.begin(about="A", by="a")
        A.state(when="x", then="y", kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[A.source("s")], held=I.SURE).confirm()
        A.confirm(by="a")
        B = I.Piece.begin(about="B", by="b")
        B.thing("u")
        B.confirm(by="b")
        J = I.Joint.begin(A, B, by="j")
        J.correspond(a="y", b="u", how=I.A_GIVES_B, why="w", held=I.SURE, carries=[I.WHAT_FOLLOWS])
        J.correspond(a="x", b="u", how=I.NOT_BOTH, why="w", held=I.SURE, carries=[I.WHAT_FOLLOWS])
        J.confirm(by="j")
        ca = I.Case.begin(A, about="c")
        ca.given("x", on=[ca.source("r")], held=I.SURE)
        body = I.Body([A, B], [J])
        au = body.audit([ca])
        self.assertIn("disagree", [k for k, _ in au.items])
        a = body.ask(I.IsItSo("u"), standing_in=B, case=[ca], across=True)
        self.assertEqual(a.outcome, I.CONTRADICTION)
        a = body.ask(I.IsItSo("y"), standing_in=A, case=[ca])
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.ALWAYS))
        self.assertIn('"B" was not consulted.', a.say())


class NotTakenIn(unittest.TestCase):

    def test_listed_everywhere(self):
        p = F.carpet()
        p.state(this="the carpet", that="underlay and pile", kind=I.CONSISTS_OF, holds=I.ALWAYS,
                on=["the firm's inventory guide"], held=I.SURE).confirm()
        p.state(this="the check-in report", that="the check-out report", kind=I.COMES_BEFORE, holds=I.ALWAYS,
                on=["my own experience"], held=I.SURE).confirm()
        p.state(this="the wear", that="the deposit", kind=I.MORE_THAN, holds=I.NORMALLY,
                on=["my own experience"], held=I.UNSURE).confirm()
        p.state(this="this carpet", that="the hall carpet in its age", kind=I.IS_LIKE, holds=I.POSSIBLY,
                on=["my own experience"], held=I.UNSURE).confirm()
        p.state(this="the tenant must give notice", kind=I.MUST_OR_MAY, holds=I.ALWAYS,
                on=["the firm's inventory guide"], held=I.SURE).confirm()
        p.not_understood("the landlord is usually lenient")
        p.confirm(by="x")
        b = I.Body([p])
        for q in (I.IsItSo(F.S), I.CouldItBe(F.D), I.Why(F.S), I.WhatWouldSettle(F.K), I.WhatIf(F.K, about=F.F),
                  I.IsItSo(F.N)):
            a = b.ask(q, standing_in=p, case=F.carpet_case(p))
            kinds = [k for k, _, _ in a.not_taken_in]
            self.assertEqual(kinds.count("statement"), 5)
            self.assertEqual(kinds.count("not understood"), 2)
            text = a.say()
            for t in ("underlay and pile", "the check-out report", "the deposit", "the hall carpet", "must give notice",
                      F.PET, "usually lenient"):
                self.assertIn(t, text)
            self.assertIn("I cannot say whether it bears on this.", text)
        self.assertIn("taken down and kept", p.say())


class FirmnessChangesNothing(unittest.TestCase):

    def test_reheld(self):
        rng = random.Random(21)
        for n in range(80):
            p = G.piece(rng, "x", n_things=4)
            c = G.case(rng, p)
            q = p.copy_unconfirmed()
            for s in q.statements:
                s.held = rng.choice(I.FIRMNESS)
            q.confirm(by="x")
            # the same facts, each held anew, as a case of the reheld piece (a case's piece and facts are fixed)
            c2 = I.Case.begin(q, about=c.about)
            for x in c.particulars:
                c2.given(x.lit, on=[c2.source(c.source_phrase(x.on[0]))], held=rng.choice(I.FIRMNESS))
            for t in p.things:
                a = I.Body([p]).ask(I.IsItSo(t.phrase), standing_in=p, case=c)
                b = I.Body([q]).ask(I.IsItSo(t.phrase), standing_in=q, case=c2)
                self.assertEqual((a.outcome, a.holds), (b.outcome, b.holds))
                self.assertEqual([l.mids for l in a.grounds], [l.mids for l in b.grounds])
                self.assertEqual(a.overturned_by, b.overturned_by)


class NamedValues(unittest.TestCase):

    def test_values(self):
        p = F.accounts()
        b = I.Body([p])
        c = I.Case.begin(p, about="c")
        r = c.source("r")
        c.given("a payment is due", on=[r], held=I.SURE)
        a = b.ask(I.IsItSo("the account's state"), standing_in=p, case=c)
        self.assertEqual(a.outcome, I.OPEN)
        self.assertEqual(a.values[0], ["open", "suspended"])
        c.given(I.Not(I.Is("the account's state", "open")), on=[r], held=I.SURE)
        a = b.ask(I.IsItSo("the account's state"), standing_in=p, case=c)
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.ALWAYS))
        self.assertEqual(a.values[0], ["suspended"])
        self.assertIn("is suspended", a.say())
        c3 = I.Case.begin(p, about="c3")
        c3.given("the account is flagged", on=[c3.source("r")], held=I.SURE)
        a = b.ask(I.IsItSo(I.Is("the account's state", "suspended")), standing_in=p, case=c3)
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual(a.firmness, [I.FAIRLY_SURE])
        self.assertIn("consists of", a.say())


class Sentences(unittest.TestCase):
    """The read-back of a statement, and the definition read back both ways."""

    def test_means(self):
        p = F.carpet()
        s = p.statements[1]
        self.assertEqual(s.say(), "You are sure, on the firm's inventory guide and my own experience, that normally, "
                         "if the carpet is worn and the tenancy ran two years or more, then the wear is fair wear and "
                         "tear, unless the carpet was already near the end of its life.")
        m = s.means()
        self.assertIn("I will conclude that the wear is fair wear and tear, unless something in the case goes against it", m)
        self.assertIn("Where I do not know whether the carpet was already near the end of its life, I will take it "
                      "that it is not so, and I will say that I did.", m)
        self.assertIn("It does not mean that, where the wear is fair wear and tear, the carpet is worn and the "
                      "tenancy ran two years or more.", m)
        q = I.Piece.begin(about="d", by="d")
        d = q.state(this="the wear is damage", that=I.Not("the wear is fair wear and tear"), kind=I.DEFINED_AS,
                    holds=I.ALWAYS, on=[q.source("g")], held=I.SURE)
        self.assertIn("where the wear is fair wear and tear, it is not so that the wear is damage", d.means())
        self.assertIn("Where either is not so, neither is the other", d.means())


if __name__ == "__main__":
    unittest.main()
