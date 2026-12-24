# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Named cases, through the library."""
import random
import unittest

import ergoforge as I
import named_fixtures as F
import generate as G
import oracle_merged as O


def oc(a):
    return (a.outcome, a.holds)


def phrases(piece, sets):
    return {frozenset(piece.thing_of(t[1]).phrase for t in s) for s in sets}


class Tweety(unittest.TestCase):
    def test_tweety(self):
        p, c, o = F.tweety()
        b = I.Body([p])
        self.assertEqual(oc(b.ask(I.IsItSo("it flies"), standing_in=p, case=c)), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual(oc(b.ask(I.IsItSo("it is a bird"), standing_in=p, case=c)), (I.FOLLOWS, I.ALWAYS))
        self.assertEqual(oc(b.ask(I.IsItSo("it is a penguin"), standing_in=p, case=c)), (I.DENIAL_FOLLOWS, I.NORMALLY))
        c2, withdrawn = c.learn("it is a penguin", on=[o], held=I.SURE)
        self.assertEqual(oc(b.ask(I.IsItSo("it flies"), standing_in=p, case=c2)), (I.DENIAL_FOLLOWS, I.ALWAYS))
        self.assertEqual(oc(b.ask(I.IsItSo("it is a bird"), standing_in=p, case=c2)), (I.FOLLOWS, I.ALWAYS))
        self.assertIn("it flies", [w["thing"] for w in withdrawn])
        before = I.conclusions(p, c)
        after = I.conclusions(p, c2)
        for lit, x in before.items():
            if x[1] == I.ALWAYS:
                self.assertEqual(after[lit], x, "a strict conclusion was not kept")
        c3, withdrawn3 = c.learn(I.Not("it is a penguin"), on=[o], held=I.SURE)
        self.assertEqual(oc(b.ask(I.IsItSo("it flies"), standing_in=p, case=c3)), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual([w for w in withdrawn3 if w["after"][0] not in (w["before"][0],)], [])


class AOrB(unittest.TestCase):
    def test_settle(self):
        p = F.a_or_b()
        b = I.Body([p])
        a = b.ask(I.WhatWouldSettle("Q"), standing_in=p)
        self.assertEqual(a.outcome, I.OPEN)
        sure = phrases(p, a.open.surely)
        self.assertEqual(sure, {frozenset({"A", "B"}), frozenset({"Q"})})
        self.assertEqual({s for s in sure if "Q" not in s}, {frozenset({"A", "B"})})
        settles = {(p.thing_of(t[1]).phrase, v) for t, v, _, _ in a.open.in_this_case}
        self.assertIn(("A", True), settles)
        self.assertNotIn(("A", False), settles)
        self.assertIn(("B", True), settles)
        self.assertNotIn(("B", False), settles)
        c = I.Case.begin(p, about="A so")
        c.given("A", on=[c.source("seen")], held=I.SURE)
        self.assertEqual(oc(b.ask(I.IsItSo("Q"), standing_in=p, case=c)), (I.FOLLOWS, I.ALWAYS))
        c = I.Case.begin(p, about="A not so")
        c.given(I.Not("A"), on=[c.source("seen")], held=I.SURE)
        self.assertEqual(b.ask(I.IsItSo("Q"), standing_in=p, case=c).outcome, I.OPEN)


class XEqualsY(unittest.TestCase):
    def test_settle_and_what_if(self):
        p = F.x_equals_y()
        b = I.Body([p])
        a = b.ask(I.WhatWouldSettle("X"), standing_in=p)
        self.assertEqual(phrases(p, a.open.surely), {frozenset({"X"}), frozenset({"Y"})})
        self.assertEqual(b.ask(I.WhatIf("Y", about="X"), standing_in=p).outcome, I.NOT_LICENSED)
        p2 = F.x_equals_y(with_bringing=True)
        b2 = I.Body([p2])
        self.assertEqual(oc(b2.ask(I.WhatIf("Y", about="X"), standing_in=p2)), (I.FOLLOWS, I.ALWAYS))
        self.assertEqual(b2.ask(I.WhatIf(I.Not("Y"), about="X"), standing_in=p2).outcome, I.OPEN)


class Twice(unittest.TestCase):
    def all_outcomes(self, p, c):
        b = I.Body([p])
        return {t.phrase: oc(b.ask(I.IsItSo(t.phrase), standing_in=p, case=c)) for t in p.things}

    def test_twice(self):
        p, c = F.twice()
        base = self.all_outcomes(p, c)
        self.assertEqual(base["P"], (I.OPEN, None))
        for extra in (["s1"], ["another source"], ["s1", "another source"]):
            p2, c2 = F.twice(extra)
            self.assertEqual(self.all_outcomes(p2, c2), base)

    def test_twice_generated(self):
        rng = random.Random(9)
        checked = 0
        for n in range(150):
            p = G.piece(rng, "x", n_things=4, dup=0.0)
            c = G.case(rng, p)
            normals = [s for s in p.statements if s.holds == I.NORMALLY]
            if not normals:
                continue
            base = self.all_outcomes(p, c)
            p2 = p.copy_unconfirmed()
            s = rng.choice([x for x in p2.statements if x.holds == I.NORMALLY])
            p2.state(**dict(s._args(), on=[rng.choice(p2.sources)])).confirm()
            p2.confirm(by="x")
            c2 = I.Case.begin(p2, about=c.about)
            c2.sources = c.sources
            c2.particulars = c.particulars
            self.assertEqual(self.all_outcomes(p2, c2), base)
            checked += 1
        self.assertGreater(checked, 100)


class SourceCase(unittest.TestCase):
    def test_source_case(self):
        A, ca, B, J = F.source_case()
        body = I.Body([A, B], [J])
        # the message carries both minimal ways of admitting the combination: break X, or break Y and Z
        sysm = body._system(A, [ca], False)
        from ergoforge import reason as R
        sysm2 = R.System([A, B], {0: ca, 1: None}, [(0, J, 0, 1)])
        comp, ids = sysm2.component({(0, A.find("s").handle), (1, B.find("t").handle)})
        status = sysm2.statuses(comp, ids)
        ctx = (comp, ids, (), "rank", (status, sysm2.licensed(comp, ids)))
        links = {0: [(1, 0)], 1: [(0, 0)]}
        msg = sysm2._message(0, 1, 0, ctx, links)
        sets = msg[(True,)]
        self.assertEqual(sorted(len(s) for s in sets), [1, 2])
        # and the cross-joint answers equal the oracle's
        w = O.World([("A", A, ca), ("B", B, None)], [("J", J, "A", "B")])
        for t in B.things:
            a = body.ask(I.IsItSo(t.phrase), standing_in=B, case=[ca], across=True)
            self.assertEqual(oc(a), w.outcome("B", I.Lit(t.handle, True, True)), t.phrase)


if __name__ == "__main__":
    unittest.main()
