# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The carpet piece through the library's calls."""
import unittest

import ergoforge as I
import named_fixtures as F


def mids(answer):
    """Lines as sets of plain names: 'st2' for statement 2, 'case W' for a particular, by phrase."""
    out = []
    for l in answer.grounds:
        names = set()
        for m in l.mids:
            mem = answer.system.by_id[m]
            if mem.kind == "statement":
                names.add("st%d" % mem.obj.number)
            elif mem.kind == "particular":
                names.add("case " + answer.piece.thing_of(mem.obj.lit.h).phrase)
            else:
                names.add("joint %d" % mem.obj.number)
        out.append(frozenset(names))
    return out


def things(answer, pairs):
    return [(answer.system.pieces[t[0]].thing_of(t[1]).phrase, v) for t, v in pairs]


class Carpet(unittest.TestCase):
    def setUp(self):
        self.p = F.carpet()
        self.p.confirm(by="the practitioner")
        self.body = I.Body([self.p])

    def ask(self, extra=(), q=None):
        return self.body.ask(q or I.IsItSo(F.S), standing_in=self.p, case=F.carpet_case(self.p, extra))

    def test_the_deduction_is_not_supported(self):
        a = self.ask()
        self.assertEqual((a.outcome, a.holds), (I.DENIAL_FOLLOWS, I.NORMALLY))
        self.assertEqual(mids(a), [frozenset({"case " + F.W, "case " + F.TEN, "st2", "st3"})])
        self.assertEqual(a.firmness, [I.SURE])
        self.assertEqual(set(things(a, a.overturned_by)), {(F.F, False), (F.N, True), (F.D, True), (F.K, True)})
        self.assertEqual(len(a.presumed), 1)
        self.assertEqual(a.presumed[0]["key"][1][1].h, self.p.find(F.N).handle)
        self.assertIsNone(a.gave_way)
        self.assertEqual(a.not_taken_in, [("not understood", 0, 1)])
        self.assertIn(F.PET, a.say())
        self.assertEqual(a.examined["pieces"], [0])
        self.assertFalse(a.examined["audited"])
        self.assertIn("Examined:   this piece only.", a.say())
        self.assertIn("Taken as not so, because you allowed it:   that the carpet was already near the end of its life.", a.say())

    def test_the_exception_held_back(self):
        p = F.carpet(I.HOLD_BACK)
        p.confirm(by="the practitioner")
        a = I.Body([p]).ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p))
        self.assertEqual(a.outcome, I.OPEN)
        settle = [(p.thing_of(t[1]).phrase, v, oc, h) for t, v, oc, h in a.open.in_this_case]
        self.assertIn((F.N, False, I.DENIAL_FOLLOWS, I.NORMALLY), settle)
        self.assertEqual(a.presumed, [])
        # and the first answer says, in words, what it would have been
        a1 = self.ask()
        self.assertEqual(a1.presumed[0]["if held back"], (I.OPEN, None))

    def test_damage_overturns_it(self):
        a = self.ask([F.D])
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.ALWAYS))
        self.assertEqual(mids(a), [frozenset({"case " + F.D, "st5"})])
        self.assertEqual(a.firmness, [I.SURE])
        gw = a.gave_way
        self.assertIsNotNone(gw)
        alts = []
        for alt in gw["alternatives"]:
            names = set()
            for k in alt:
                if k[1][0] == "presumed not so":
                    names.add("presume " + self.p.thing_of(k[1][1].h).phrase)
                else:
                    names |= {"st%d" % i[2] for i in gw["holders"][k]}
            alts.append(frozenset(names))
        # a presumption is not a proposition, so statement 2 alone gives way
        self.assertEqual(set(alts), {frozenset({"st2"})})
        to = set()
        for s in gw["to what"]:
            names = set()
            for m in s:
                mem = a.system.by_id[m]
                names.add("st%d" % mem.obj.number if mem.kind == "statement" else "case " + self.p.thing_of(mem.obj.lit.h).phrase)
            to.add(frozenset(names))
        self.assertEqual(to, {frozenset({"case " + F.W, "case " + F.TEN, "case " + F.D, "st1"}),
                              frozenset({"case " + F.W, "case " + F.TEN, "case " + F.D, "st3", "st5"})})
        self.assertEqual(a.presumed, [])
        self.assertEqual(a.not_taken_in, [("not understood", 0, 1)])
        self.assertEqual(a.overturned_by, [])

    def test_a_what_if_that_is_not_licensed(self):
        a = self.body.ask(I.WhatIf(F.K, about=F.F), standing_in=self.p, case=F.carpet_case(self.p))
        self.assertEqual(a.outcome, I.NOT_LICENSED)
        self.assertEqual(a.whatif["mentions"], [(0, 4)])
        self.assertIn("say what goes together.  None says what brings it about.", a.say())

    def test_a_case_that_cannot_stand(self):
        a = self.ask([F.F, F.D])
        self.assertEqual(a.outcome, I.PIECE_WANTING)
        sets = set()
        for s in a.clashes:
            names = set()
            for m in s:
                mem = a.system.by_id[m]
                names.add("st%d" % mem.obj.number if mem.kind == "statement" else "case " + self.p.thing_of(mem.obj.lit.h).phrase)
            sets.add(frozenset(names))
        self.assertEqual(sets, {frozenset({"case " + F.F, "case " + F.D, "st1"}),
                                frozenset({"case " + F.F, "case " + F.D, "st3", "st5"})})


if __name__ == "__main__":
    unittest.main()
