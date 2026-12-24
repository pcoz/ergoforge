# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The audit judges each
group of three or more joined pieces as a whole; amounts that cannot stand with their definitions are found
whether or not the piece has a thing, and every smallest set of them is given or the answer says it is not."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, ROOT]

import ergoforge as ef                                  # noqa: E402
from ergoforge import reason as R                       # noqa: E402


def piece(name, things, rule):
    p = ef.Piece.begin(about=name, by="the author")
    s = p.source("a note")
    for t in things:
        p.thing(t)
    p.state(kind=ef.FOLLOWS_FROM, when=[rule[0]], then=rule[1], holds=ef.NORMALLY, on=[s], held=ef.SURE).confirm()
    p.confirm(by="the author")
    return p


def joint(a, b, x, y, by="the author"):
    j = ef.Joint.begin(a, b, by=by)
    j.correspond(a=x, b=y, how=ef.EACH_EXACTLY, why="the same fire", held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
    j.confirm(by="the author")
    return j


def kilns():
    """Three kilns: a chain of two correspondences; the first kiln is lit, the third has no flame."""
    A = piece("kiln A", ["the kiln is lit", "the shed is warm"], ("the kiln is lit", "the shed is warm"))
    B = piece("kiln B", ["the fire is burning", "the chimney smokes"], ("the fire is burning", "the chimney smokes"))
    C = piece("kiln C", ["there is a flame", "the bricks glow"], ("there is a flame", "the bricks glow"))
    jab = joint(A, B, "the kiln is lit", "the fire is burning")
    jbc = joint(B, C, "the fire is burning", "there is a flame")
    ca = ef.Case.begin(A, about="Monday")
    ca.given("the kiln is lit", on=[ca.source("seen")], held=ef.SURE)
    cc = ef.Case.begin(C, about="Monday")
    cc.given(ef.Not("there is a flame"), on=[cc.source("seen")], held=ef.SURE)
    return (A, B, C), (jab, jbc), (ca, cc)


def chain(n):
    """A number n of pieces of one thing each, joined in a chain by correspondences that say they are one;
    the first is so, the last is not."""
    ps = []
    for i in range(n):
        p = ef.Piece.begin(about="link %d" % i, by="the planner")
        p.thing("p%d" % i)
        p.confirm(by="the planner")
        ps.append(p)
    js = []
    for i in range(n - 1):
        j = ef.Joint.begin(ps[i], ps[i + 1], by="the planner")
        j.correspond(a="p%d" % i, b="p%d" % (i + 1), how=ef.EACH_EXACTLY, why="one", held=ef.SURE,
                     carries=[ef.WHAT_FOLLOWS])
        j.confirm(by="the planner")
        js.append(j)
    first = ef.Case.begin(ps[0], about="today")
    first.given("p0", on=[first.source("seen")], held=ef.SURE)
    last = ef.Case.begin(ps[-1], about="today")
    last.given(ef.Not("p%d" % (n - 1)), on=[last.source("seen")], held=ef.SURE)
    return ps, js, [first, last]


def invoice(with_thing=False):
    inv = ef.Piece.begin(about="invoice arithmetic only", by="the author")
    src = inv.source("the invoice")
    for n in ("goods", "delivery", "total"):
        inv.amount(n, "pound")
    if with_thing:
        inv.thing("the invoice is paid")
    inv.define("total", "{goods} + {delivery}", on=[src], held=ef.SURE).confirm()
    inv.confirm(by="the author")
    form = ef.Case.begin(inv, about="one invoice")
    fs = form.source("the form")
    for n, v in (("goods", "75 pound"), ("delivery", "10 pound"), ("total", "20 pound")):
        form.amount(n, v, on=[fs], held=ef.SURE)
    return inv, form


def xyz(with_statement=True):
    p = ef.Piece.begin(about="three amounts", by="the author")
    s = p.source("a sheet")
    for n in ("x", "y", "z"):
        p.amount(n, "pound")
    if with_statement:
        p.thing("the sheet is signed")
        p.thing("the sheet is filed")
        p.state(kind=ef.FOLLOWS_FROM, when=["the sheet is signed"], then="the sheet is filed", holds=ef.NORMALLY,
                on=[s], held=ef.SURE).confirm()
    p.define("x", "{y}", on=[s], held=ef.SURE).confirm()
    p.define("z", "{y}", on=[s], held=ef.SURE).confirm()
    p.confirm(by="the author")
    c = ef.Case.begin(p, about="one sheet")
    cs = c.source("the sheet")
    for n, v in (("x", "1 pound"), ("y", "2 pound"), ("z", "3 pound")):
        c.amount(n, v, on=[cs], held=ef.SURE)
    return p, c


def grounds(clash):
    """A clash of an answer's record as (the definitions by the amount each defines, the amounts given)."""
    defs, amounts = set(), set()
    for m in clash:
        assert m["member"] == "arithmetic", m
        defs |= {d["text"].split(" is worked out")[0] for d in m.get("definitions", [])}
        amounts |= {a["amount"] for a in m["amounts"]}
    return frozenset(defs), frozenset(amounts)


THREE = {(frozenset({"X"}), frozenset({"x", "y"})), (frozenset({"Z"}), frozenset({"y", "z"})),
         (frozenset({"X", "Z"}), frozenset({"x", "z"}))}


class Bound(unittest.TestCase):
    def setUp(self):
        self.old = R.CLASH_STEP_LIMIT

    def tearDown(self):
        R.CLASH_STEP_LIMIT = self.old


class GroupAudit(Bound):
    """The audit judges each group of three or more joined pieces as a whole."""

    def test_kilns_cannot_stand_together_and_the_set_is_given(self):
        ps, js, cs = kilns()
        body = ef.Body(list(ps), list(js))
        au = body.audit(list(cs))
        rec = au.record()
        kinds = [i["kind"] for i in rec["items"]]
        # each piece and each pair
        self.assertEqual(kinds[:5], ["stands", "stands", "stands", "agree", "agree"])
        self.assertEqual(len(rec["groups"]), 1)
        g = rec["groups"][0]
        self.assertEqual(g["verdict"], "cannot stand")
        self.assertEqual(g["pieces"], ["kiln A", "kiln B", "kiln C"])
        self.assertTrue(g["sets_complete"])
        self.assertIsNone(g["why sets not complete"])
        self.assertEqual(len(g["sets"]), 1)
        words = " ".join(g["sets"][0])
        for w in ("the kiln is lit", "there is a flame", "the joint by the author", 'the case in "kiln A"',
                  'the case in "kiln C"'):
            self.assertIn(w, words)
        self.assertEqual(len(g["sets"][0]), 4)
        said = au.say()
        self.assertIn('"kiln A", "kiln B" and "kiln C", with their cases and the joints among them, cannot stand '
                      'together as a whole.', said)
        self.assertIn("examined as a whole", said.splitlines()[0])
        self.assertEqual(rec["examined"], said.splitlines()[0][len("THE AUDIT.  "):-len(
            "  This is the separate task; no question asks for it.")])
        # a question across the chain agrees
        a = body.ask(ef.IsItSo("the fire is burning"), standing_in=ps[1], case=list(cs), across=True)
        self.assertEqual(a.outcome, ef.CONTRADICTION)

    def test_a_chain_of_three_four_and_five(self):
        for n in (3, 4, 5):
            ps, js, cs = chain(n)
            body = ef.Body(ps, js)
            rec = body.audit(cs).record()
            self.assertEqual([i["kind"] for i in rec["items"]].count("agree"), n - 1, n)
            self.assertEqual(rec["groups"][0]["verdict"], "cannot stand", n)
            self.assertEqual(len(rec["groups"][0]["sets"]), 1)
            self.assertEqual(len(rec["groups"][0]["sets"][0]), n + 1)       # the joints and the two cases
            a = body.ask(ef.IsItSo("p0"), standing_in=ps[0], case=cs, across=True)
            self.assertEqual(a.outcome, ef.CONTRADICTION)

    def test_a_group_that_can_stand_is_said_to(self):
        ps, js, cs = kilns()
        rec = ef.Body(list(ps), list(js)).audit([cs[0]]).record()
        self.assertEqual(rec["groups"][0]["verdict"], "can stand")
        self.assertEqual(rec["groups"][0]["sets"], [])
        self.assertIn("group stands", [i["kind"] for i in rec["items"]])

    def test_a_ring_is_not_examined_and_never_said_to_stand(self):
        ps, js, cs = kilns()
        jca = joint(ps[2], ps[0], "there is a flame", "the kiln is lit", by="the ring")
        au = ef.Body(list(ps), list(js) + [jca]).audit([cs[0]])
        g = au.record()["groups"][0]
        self.assertEqual(g["verdict"], "not examined")
        self.assertIn("loop", g["why not examined"])
        self.assertNotIn("group stands", [i["kind"] for i in au.record()["items"]])
        self.assertIn("not examined as a whole", au.say())
        self.assertIn("This is not a finding that they can stand together.", au.say())
        self.assertFalse(g["sets_complete"])
        self.assertEqual(g["sets"], [])

    def test_bodies_of_one_or_two_pieces_are_audited_as_before(self):
        ps, js, cs = kilns()
        for body, cases in ((ef.Body([ps[0]]), [cs[0]]), (ef.Body(list(ps[:2]), [js[0]]), [cs[0]]),
                            (ef.Body(list(ps), [js[0]]), list(cs))):
            au = body.audit(cases)
            self.assertEqual(sorted(au.record()), ["audited", "items"])
            self.assertEqual(au.say().splitlines()[0], "THE AUDIT.  Every piece and every joint of the body was "
                             "examined.  This is the separate task; no question asks for it.")
            self.assertFalse(any(i["kind"].startswith("group") for i in au.record()["items"]))

    def test_two_groups_each_judged(self):
        ps, js, cs = kilns()
        qs, ks, ds = chain(3)
        rec = ef.Body(list(ps) + qs, list(js) + ks).audit([cs[0]] + ds).record()
        self.assertEqual([g["verdict"] for g in rec["groups"]], ["can stand", "cannot stand"])
        self.assertIn("2 groups", rec["examined"])


class GroupOverTheBound(Bound):
    """With the bound set low, a group shown unable to stand is said to be so, with the sets found and the list said to
    be incomplete; a group never reaches "can stand" or "not examined" through the bound."""

    def test_kilns_at_a_low_bound(self):
        ps, js, cs = kilns()
        body = ef.Body(list(ps), list(js))
        R.CLASH_STEP_LIMIT = 5
        au = body.audit(list(cs))
        g = au.record()["groups"][0]
        self.assertEqual(g["verdict"], "cannot stand")
        self.assertFalse(g["sets_complete"])
        self.assertIsNone(g["why not examined"])
        self.assertIn("reached its limit of 5 steps", g["why sets not complete"])
        self.assertIn("ERGOFORGE_CLASH_STEPS", g["why sets not complete"])
        kinds = [i["kind"] for i in au.record()["items"]]
        self.assertIn("group cannot stand", kinds)
        self.assertIn("group sets not complete", kinds)
        said = au.say()
        self.assertIn('"kiln A", "kiln B" and "kiln C", with their cases and the joints among them, cannot stand '
                      'together as a whole.', said)
        self.assertIn('The list of the sets among "kiln A", "kiln B" and "kiln C" that cannot stand together is not '
                      'complete, and there may be more.', said)

    def test_never_said_to_stand_at_any_low_bound(self):
        ps, js, cs = kilns()
        body = ef.Body(list(ps), list(js))
        cut = 0
        for limit in range(1, 80):
            R.CLASH_STEP_LIMIT = limit
            rec = body.audit(list(cs)).record()
            g = rec["groups"][0]
            self.assertEqual(g["verdict"], "cannot stand", limit)
            kinds = [i["kind"] for i in rec["items"]]
            self.assertNotIn("group stands", kinds)
            self.assertEqual(len(g["sets"]), kinds.count("group clash"))
            if g["sets_complete"]:
                self.assertEqual(len(g["sets"]), 1)
                self.assertNotIn("group sets not complete", kinds)
            else:
                cut += 1
                self.assertIn("reached its limit", g["why sets not complete"])
                self.assertIn("group sets not complete", kinds)
        self.assertGreater(cut, 0)

    def test_a_group_that_stands_is_found_to_at_a_low_bound(self):
        ps, js, cs = kilns()
        R.CLASH_STEP_LIMIT = 1
        g = ef.Body(list(ps), list(js)).audit([cs[0]]).record()["groups"][0]
        self.assertEqual(g["verdict"], "can stand")
        self.assertTrue(g["sets_complete"])


class AmountsWithoutAThing(Bound):
    """Amounts that cannot stand with their definitions, in a piece with no thing."""

    def test_the_invoice_audit_cannot_stand(self):
        inv, form = invoice()
        au = ef.Body([inv]).audit([form])
        rec = au.record()
        self.assertEqual([i["kind"] for i in rec["items"]], ["clash"])
        text = rec["items"][0]["text"]
        for w in ("goods, 75 pound", "delivery, 10 pound", "total, 20 pound",
                  "total is worked out as goods plus delivery"):
            self.assertIn(w, text)
        self.assertNotIn("can stand", au.say())

    def test_the_invoice_read_back_and_a_question_across(self):
        inv, form = invoice()
        notes = inv.check(form)
        self.assertIn("clash", notes.kinds())
        other = ef.Piece.begin(about="another", by="the author")
        other.thing("it rained")
        other.confirm(by="the author")
        j = ef.Joint.begin(other, inv, by="the author")
        j.confirm(by="the author")
        a = ef.Body([other, inv], [j]).ask(ef.IsItSo("it rained"), standing_in=other, case=[form], across=True)
        self.assertEqual(a.outcome, ef.PIECE_WANTING)
        self.assertEqual(len(a.record()["clashes"]), 1)
        self.assertTrue(a.record()["clashes_complete"])
        self.assertIn('This is a finding about the piece "invoice arithmetic only" and its case.', a.say())
        self.assertNotIn("This is a finding about the piece and the case.", a.say())

    def test_with_a_thing_the_answer_is_as_before(self):
        inv, form = invoice(with_thing=True)
        a = ef.Body([inv]).ask(ef.IsItSo("the invoice is paid"), standing_in=inv, case=form)
        self.assertEqual(a.outcome, ef.PIECE_WANTING)
        self.assertEqual(len(a.record()["clashes"]), 1)
        self.assertNotIn("can stand", ef.Body([inv]).audit([form]).say())

    def test_amounts_that_stand(self):
        inv, _ = invoice()
        form = ef.Case.begin(inv, about="a sound invoice")
        fs = form.source("the form")
        for n, v in (("goods", "75 pound"), ("delivery", "10 pound"), ("total", "85 pound")):
            form.amount(n, v, on=[fs], held=ef.SURE)
        self.assertEqual(ef.Body([inv]).audit([form]).say().splitlines()[1],
                         '  "invoice arithmetic only" can stand with its case.')


class EverySmallestSet(Bound):
    """Every smallest set of amounts and definitions that cannot stand together is given."""

    def test_xyz_three_sets_complete(self):
        p, c = xyz()
        a = ef.Body([p]).ask(ef.IsItSo("the sheet is filed"), standing_in=p, case=c)
        rec = a.record()
        self.assertEqual(a.outcome, ef.PIECE_WANTING)
        got = {grounds(s) for s in rec["clashes"]}
        self.assertEqual(len(rec["clashes"]), 3)
        self.assertEqual({(frozenset(d.upper() for d in ds), am) for ds, am in got}, THREE)
        self.assertTrue(rec["clashes_complete"])
        self.assertNotIn("I stopped before", a.say())
        self.assertIn("This is a finding about the piece and the case.", a.say())

    def test_xyz_audit_three_sets_also_without_a_thing(self):
        for with_statement in (True, False):
            p, c = xyz(with_statement)
            rec = ef.Body([p]).audit([c]).record()
            clashes = [i["text"] for i in rec["items"] if i["kind"] == "clash"]
            self.assertEqual(len(clashes), 3, with_statement)
            self.assertEqual(len(set(clashes)), 3)
            self.assertNotIn("not finished", [i["kind"] for i in rec["items"]])

    def test_one_set_where_there_is_one(self):
        inv, form = invoice(with_thing=True)
        rec = ef.Body([inv]).ask(ef.IsItSo("the invoice is paid"), standing_in=inv, case=form).record()
        self.assertEqual(len(rec["clashes"]), 1)
        self.assertTrue(rec["clashes_complete"])


class AmountsOverTheBound(Bound):
    """With the bound set low, clashes_complete is false and the limit is said; each set given is a smallest one."""

    def test_xyz_at_low_bounds(self):
        p, c = xyz()
        cut = 0
        for limit in range(1, 120):
            R.CLASH_STEP_LIMIT = limit
            a = ef.Body([p]).ask(ef.IsItSo("the sheet is filed"), standing_in=p, case=c)
            rec = a.record()
            self.assertEqual(a.outcome, ef.PIECE_WANTING, limit)
            got = [grounds(s) for s in rec["clashes"]]
            for ds, am in got:
                self.assertIn((frozenset(d.upper() for d in ds), am), THREE, limit)
            if rec["clashes_complete"]:
                self.assertEqual(len(got), 3, limit)
                self.assertNotIn("I stopped before", a.say())
            else:
                cut += 1
                self.assertIn("I stopped before finding every set that cannot stand: the search reached its limit "
                              "of %s.  There may be others." % ("1 step" if limit == 1 else "{:,} steps".format(limit)),
                              a.say())
        self.assertGreater(cut, 0)

    def test_the_audit_at_a_low_bound(self):
        p, c = xyz(with_statement=False)
        R.CLASH_STEP_LIMIT = 10
        rec = ef.Body([p]).audit([c]).record()
        kinds = [i["kind"] for i in rec["items"]]
        self.assertIn("not finished", kinds)
        self.assertNotIn("stands", kinds)
        self.assertIn("ERGOFORGE_CLASH_STEPS", [i["text"] for i in rec["items"] if i["kind"] == "not finished"][0])


if __name__ == "__main__":
    unittest.main()
