# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Two pieces joined by more than one joint are spoken of by the audit as a group; the search for the sets that
make a changed world unable to stand is under the bound of every other clash; each ground of an answer's
record names its piece with the piece's identifier and revision."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, ROOT]

import ergoforge as ef                                  # noqa: E402
from ergoforge import questions as Q                    # noqa: E402
from ergoforge import reason as R                       # noqa: E402

LOOP = "The joints consulted form a loop. The first build does not reason through a loop."


def one_thing(about, thing, by="the planner"):
    p = ef.Piece.begin(about=about, by=by)
    p.thing(thing)
    return p.confirm(by=by)


def joined(a, b, x, y, how, by):
    j = ef.Joint.begin(a, b, by=by)
    j.correspond(a=x, b=y, how=how, why="as the two agreed", held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
    j.confirm(by=by)
    return j


def given(p, about, *facts):
    c = ef.Case.begin(p, about=about)
    seen = c.source("what was seen")
    for f in facts:
        c.given(f, on=[seen], held=ef.SURE)
    return c


def ready_pair():
    """Two pieces: A is ready exactly when B is; A and B are not both ready; the case says A is ready."""
    A, B = one_thing("A", "A is ready"), one_thing("B", "B is ready")
    j1 = joined(A, B, "A is ready", "B is ready", ef.EACH_EXACTLY, "the first joint")
    j2 = joined(A, B, "A is ready", "B is ready", ef.NOT_BOTH, "the second joint")
    return (A, B), (j1, j2), [given(A, "today", "A is ready")]


def lamp_pair():
    """The same shape in other words, with three joints: by the wiring, the lamp lit gives the switch on; by the meter
    reader, the lamp is lit exactly when the meter turns; by the electrician, the lamp is never lit with the switch on.
    The case: the lamp is lit."""
    lamp = one_thing("the lamp", "the lamp is lit", by="the electrician")
    board = ef.Piece.begin(about="the switchboard", by="the electrician")
    board.thing("the switch is on")
    board.thing("the meter turns")
    board.confirm(by="the electrician")
    js = (joined(lamp, board, "the lamp is lit", "the switch is on", ef.A_GIVES_B, "the wiring"),
          joined(lamp, board, "the lamp is lit", "the meter turns", ef.EACH_EXACTLY, "the meter reader"),
          joined(lamp, board, "the lamp is lit", "the switch is on", ef.NOT_BOTH, "the electrician"))
    return (lamp, board), js, [given(lamp, "this evening", "the lamp is lit")]


class Bound(unittest.TestCase):
    def setUp(self):
        self.old = R.CLASH_STEP_LIMIT

    def tearDown(self):
        R.CLASH_STEP_LIMIT = self.old


class TwoPiecesSeveralJoints(Bound):
    """Two pieces joined by more than one joint are a group: the audit says of it that it was not examined as a
    whole, with the reason; its opening sentence counts it; nothing says the two can stand together as a whole."""

    def check_pair(self, pieces, joints, cases):
        body = ef.Body(list(pieces), list(joints))
        au = body.audit(cases)
        rec = au.record()
        said = au.say()
        names = '"%s" and "%s"' % (pieces[0].about, pieces[1].about)
        # each piece and each joint
        kinds = [i["kind"] for i in rec["items"]]
        self.assertEqual(kinds.count("agree"), len(joints))
        self.assertEqual(kinds.count("stands"), 2)
        # the pair, as a group
        self.assertEqual(len(rec["groups"]), 1)
        g = rec["groups"][0]
        self.assertEqual(g["pieces"], [p.about for p in pieces])
        self.assertEqual(g["joints"], [j.by for j in joints])
        self.assertEqual(g["verdict"], "not examined")
        self.assertEqual(g["why not examined"], LOOP)
        self.assertEqual(g["sets"], [])
        self.assertFalse(g["sets_complete"])
        self.assertIn(("group not examined", "%s were not examined as a whole.  %s  This is not a finding that they can "
                       "stand together." % (names, LOOP)), au.items)
        self.assertNotIn("group stands", kinds)
        self.assertNotIn("can stand together as a whole", said)
        # the opening sentence counts it, and the record's "examined" is that sentence
        first = said.splitlines()[0]
        self.assertEqual(first, "THE AUDIT.  Every piece and every joint of the body was examined.  The body has a "
                                "pair of pieces joined to each other by more than one joint; it was not examined as a "
                                "whole, for the reason said below.  This is the separate task; no question asks for it.")
        self.assertEqual(rec["examined"], first[len("THE AUDIT.  "):-len(
            "  This is the separate task; no question asks for it.")])
        # each piece of the group named exactly
        self.assertEqual(g["pieces_named"], [{"piece": p.about, "by": p.by, "identifier": p.identifier,
                                              "revision": p.revision} for p in pieces])
        # a question across the joints is refused in the same words
        a = body.ask(ef.IsItSo(pieces[0].things[0].phrase), standing_in=pieces[0], case=cases, across=True)
        self.assertEqual(a.outcome, ef.NOT_REACHED)
        self.assertEqual(a.explanation, LOOP)
        return au

    def test_a_pair_with_two_joints(self):
        self.check_pair(*ready_pair())

    def test_a_pair_with_three_joints(self):
        self.check_pair(*lamp_pair())

    def test_two_pieces_with_one_joint_are_that_joint(self):
        (A, B), (j1, _), cases = ready_pair()
        au = ef.Body([A, B], [j1]).audit(cases)
        self.assertEqual(sorted(au.record()), ["audited", "items"])
        self.assertEqual(au.say().splitlines()[0], "THE AUDIT.  Every piece and every joint of the body was examined.  "
                                                   "This is the separate task; no question asks for it.")

    def test_a_pair_beside_a_group_of_three(self):
        (A, B), js, cases = ready_pair()
        ks = [one_thing("kiln %d" % i, "kiln %d is lit" % i, by="the electrician") for i in range(3)]
        kj = [joined(ks[i], ks[i + 1], "kiln %d is lit" % i, "kiln %d is lit" % (i + 1), ef.EACH_EXACTLY,
                     "the electrician") for i in range(2)]
        au = ef.Body([A, B] + ks, list(js) + kj).audit(cases)
        rec = au.record()
        self.assertEqual([(g["pieces"], g["verdict"]) for g in rec["groups"]], [
            (["A", "B"], "not examined"), (["kiln 0", "kiln 1", "kiln 2"], "can stand")])
        self.assertEqual(rec["examined"], "Every piece and every joint of the body was examined.  The body has a group "
                                          "of three or more pieces joined to one another by joints and a pair of "
                                          "pieces joined to each other by more than one joint; 1 was examined as a "
                                          "whole, with all the cases of their pieces and all the joints among them, "
                                          "and 1 was not, for the reason said below.")

    def test_a_pair_whose_joints_make_no_loop_is_examined(self):
        """Two joints between the same two pieces, over different things: no loop is formed, so the pair is examined
        as a whole and the verdict agrees with a question across it."""
        def two(name):
            p = ef.Piece.begin(about=name, by="the electrician")
            p.thing("%s is ready" % name)
            p.thing("%s is open" % name)
            return p.confirm(by="the electrician")
        A, B = two("A"), two("B")
        js = [joined(A, B, "A is ready", "B is ready", ef.EACH_EXACTLY, "the first joint"),
              joined(A, B, "A is open", "B is open", ef.NOT_BOTH, "the second joint")]
        body = ef.Body([A, B], js)
        for cases, verdict, outcome in (([given(A, "today", "A is ready")], "can stand", ef.FOLLOWS),
                                        ([given(A, "today", "A is open"), given(B, "today", "B is open")],
                                         "cannot stand", ef.CONTRADICTION)):
            with self.subTest(verdict=verdict):
                au = body.audit(cases)
                g = au.record()["groups"][0]
                self.assertEqual(g["verdict"], verdict)
                self.assertTrue(g["sets_complete"])
                # the sets in words, and the same sets with each member's piece named exactly
                self.assertEqual(len(g["sets_named"]), len(g["sets"]))
                for words, members in zip(g["sets"], g["sets_named"]):
                    self.assertEqual(len(words), len(members))
                    for m in members:
                        for d in (m["joins"] if m["member"] == "correspondence" else [m]):
                            self.assertIn((d["piece"], d["identifier"], d["revision"]),
                                          {(p.about, p.identifier, p.revision) for p in (A, B)})
                if verdict == "cannot stand":
                    self.assertEqual(sorted(m["member"] for m in g["sets_named"][0]),
                                     ["correspondence", "particular", "particular"])
                self.assertIn("The body has a pair of pieces joined to each other by more than one joint; it was "
                              "examined as a whole, with all the cases of its pieces and all the joints among them.",
                              au.say().splitlines()[0])
                a = body.ask(ef.IsItSo("B is ready"), standing_in=B, case=cases, across=True)
                self.assertEqual(a.outcome, outcome)

    def test_a_look_alike_joint_counts(self):
        """The rule is the number of joints between the two pieces, whatever their kind: a joint that only records
        that things look alike makes the pair a group. It carries nothing, so it makes no loop, and the pair is judged
        as a whole."""
        (A, B), (j1, _), cases = ready_pair()
        alike = ef.Joint.begin(A, B, by="a clerk")
        alike.correspond(a="A is ready", b="B is ready", how=ef.LOOK_ALIKE_ONLY, why="the same words", held=ef.SURE,
                         carries=[ef.WHAT_FOLLOWS])
        alike.confirm(by="a clerk")
        body = ef.Body([A, B], [j1, alike])
        au = body.audit(cases)
        g = au.record()["groups"][0]
        self.assertEqual((g["pieces"], g["joints"]), (["A", "B"], ["the first joint", "a clerk"]))
        self.assertEqual(g["verdict"], "can stand")
        self.assertIn("The body has a pair of pieces joined to each other by more than one joint; it was examined as a "
                      "whole", au.say().splitlines()[0])
        self.assertEqual(body.ask(ef.IsItSo("B is ready"), standing_in=B, case=cases, across=True).outcome, ef.FOLLOWS)

    def test_two_pairs(self):
        (A, B), js, cases = ready_pair()
        (L, S), ls, more = lamp_pair()
        rec = ef.Body([A, B, L, S], list(js) + list(ls)).audit(cases + more).record()
        self.assertEqual([g["verdict"] for g in rec["groups"]], ["not examined", "not examined"])
        self.assertEqual(rec["examined"], "Every piece and every joint of the body was examined.  The body has 2 pairs "
                                          "of pieces, each pair joined by more than one joint; none was examined as a "
                                          "whole, for the reasons said below.")


def switches(many=False):
    """A piece whose case stands, and a change that makes a world that cannot stand. With `many`, two smallest sets."""
    p = ef.Piece.begin(about="switches", by="an electrician")
    s = p.source("the wiring diagram")
    p.state(kind=ef.BRINGS_ABOUT, this=["A", "B"], that=ef.Not("C"), holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    p.state(kind=ef.BRINGS_ABOUT, this="B", that="C", holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    if many:
        p.state(kind=ef.FOLLOWS_FROM, when="D", then="C", holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    p.confirm(by="the electrician")
    facts = ("B", "C", "D") if many else ("B", "C")
    return p, given(p, "a test", *facts)


def unbounded(system, comp, strict, extras=()):
    """The search without its bound: every smallest set, by the pair search alone."""
    return R.paired_minimal_sets(strict, lambda s: not system.space(comp, s, extras=extras))[0], True


class ChangedWorldBound(Bound):
    """At a bound of one step and as shipped, the search for why a changed world cannot stand is under
    ERGOFORGE_CLASH_STEPS."""

    def ask(self, many=False):
        p, c = switches(many)
        return ef.Body([p]).ask(ef.WhatIf("A", about="C"), standing_in=p, case=c)

    def test_at_one_step_the_verdict_is_kept_and_the_limit_said(self):
        whole = self.ask(many=True)
        self.assertEqual(whole.outcome, ef.PIECE_WANTING)
        self.assertTrue(whole.clashes_complete)
        self.assertEqual(len(whole.clashes), 2)
        R.CLASH_STEP_LIMIT = 1
        a = self.ask(many=True)
        self.assertEqual((a.outcome, a.holds), (whole.outcome, whole.holds))
        self.assertEqual(a.explanation, Q.CHANGED_WORLD_WANTING)
        self.assertFalse(a.clashes_complete)
        rec = a.record()
        self.assertFalse(rec["clashes_complete"])
        for s in a.clashes:                                    # whatever was found is one of the whole list
            self.assertIn(s, whole.clashes)
        said = a.say()
        self.assertIn("No answer is given.  The piece and the case stand as given.", said)
        self.assertIn("  I stopped before finding every set that cannot stand: the search reached its limit of 1 "
                      "step.  There may be others.", said)
        self.assertNotIn("1 steps", said)
        R.CLASH_STEP_LIMIT = 2
        self.assertIn("reached its limit of 2 steps.  There may be others.", self.ask(many=True).say())
        self.assertNotIn("I stopped before", whole.say())

    def test_as_shipped_the_sets_are_those_of_the_unbounded_search(self):
        self.assertEqual(R.CLASH_STEP_LIMIT, R._clash_steps())
        for many in (False, True):
            with self.subTest(many=many):
                p, c = switches(many)
                body, question = ef.Body([p]), ef.WhatIf("A", about="C")
                a = body.ask(question, standing_in=p, case=c)
                kept = R.clash_search
                R.clash_search = unbounded
                try:
                    b = body.ask(question, standing_in=p, case=c)
                finally:
                    R.clash_search = kept
                self.assertTrue(a.clashes_complete)
                self.assertEqual(a.clashes, b.clashes)
                self.assertEqual(len(a.clashes), 2 if many else 1)
                self.assertEqual(a.record()["clashes"], b.record()["clashes"])


def readiness():
    p = ef.Piece.begin(about="Readiness", by="the planner")
    s = p.source("a note")
    p.state(kind=ef.FOLLOWS_FROM, when="ready", then="go", holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    return p.confirm(by="the planner")


def pieces_in(rec):
    """Every place in an answer's record where a piece is named for a machine to read, as (where, the dict)."""
    out = []

    def walk(x, where):
        if isinstance(x, dict):
            if "piece" in x and where not in ("", "pieces_named"):
                out.append((where, x))
            for k, v in x.items():
                if k != "sentences":
                    walk(v, k if where in ("", "pieces_named") else where)
        elif isinstance(x, list):
            for v in x:
                walk(v, where)
    walk(rec, "")
    return out


class GroundsNameTheirPiece(unittest.TestCase):
    """Two pieces of the same name, by the same author, in the same words: every ground of the record carries the
    identifier and revision of its own piece, and the two differ."""

    def setUp(self):
        self.P1, self.P2 = readiness(), readiness()
        j = joined(self.P1, self.P2, "go", "ready", ef.EACH_EXACTLY, "the electrician")
        self.body = ef.Body([self.P1, self.P2], [j])
        self.cases = [given(self.P1, "today", "ready"), given(self.P2, "today")]

    def test_every_ground_names_its_own_piece(self):
        P1, P2 = self.P1, self.P2
        self.assertNotEqual(P1.identifier, P2.identifier)
        a = self.body.ask(ef.IsItSo("go"), standing_in=P2, case=self.cases, across=True)
        self.assertEqual(a.outcome, ef.FOLLOWS)
        rec = a.record()
        members = [m for g in rec["grounds"] for m in g["members"] if "piece" in m]
        self.assertEqual(len(members), 3)
        # the correspondence names its joint, by place and by who made it, and the two pieces it joins, exactly
        corr = [m for g in rec["grounds"] for m in g["members"] if m["member"] == "correspondence"]
        self.assertEqual(len(corr), 1)
        self.assertEqual((corr[0]["joint"], corr[0]["by"]), (0, "the electrician"))
        self.assertEqual(corr[0]["joins"], [{"piece": "Readiness", "identifier": P1.identifier, "revision": P1.revision},
                                            {"piece": "Readiness", "identifier": P2.identifier, "revision": P2.revision}])
        exactly = {(m["member"], m["identifier"], m["revision"]) for m in members}
        self.assertEqual(exactly, {("particular", P1.identifier, P1.revision),
                                   ("statement", P1.identifier, P1.revision),
                                   ("statement", P2.identifier, P2.revision)})
        # the two statements read the same in every other field, and differ by their identifier
        sts = [m for m in members if m["member"] == "statement"]
        self.assertEqual([{k: v for k, v in m.items() if k != "identifier"} for m in sts][0],
                         [{k: v for k, v in m.items() if k != "identifier"} for m in sts][1])
        self.assertNotEqual(sts[0]["identifier"], sts[1]["identifier"])
        # every other place the record names a piece carries the two as well, and each is a piece consulted
        named = {(p["identifier"], p["revision"]) for p in rec["pieces_named"]}
        for where, d in pieces_in(rec):
            with self.subTest(where=where):
                self.assertIn((d["identifier"], d["revision"]), named)
        # the sentences are unchanged by it: no identifier is said
        self.assertNotIn(P1.identifier, rec["sentences"])
        self.assertNotIn(P2.identifier, rec["sentences"])

    def test_a_statement_number_names_its_piece(self):
        """Two pieces whose statements share their numbers, asked across: each entry of `rests_on` and of `presumed`
        names the piece whose statement 1 or whose exception it is."""
        def launching(if_unknown):
            p = ef.Piece.begin(about="launching", by="an officer of the day")
            rules = p.source("the sailing instructions")
            p.state(kind=ef.SUFFICIENT_FOR, this=["the session is open", "the wind is within the limit"],
                    that="the sailor may launch", holds=ef.ALWAYS, held=ef.SURE, except_when=["the ebb rule applies"],
                    if_unknown=[if_unknown], except_holds=[ef.NORMALLY], except_held=[ef.FAIRLY_SURE],
                    on=[rules]).confirm()
            return p.confirm(by="the officer of the day")
        for if_unknown, ebb, where in ((ef.HOLD_BACK, True, "rests_on"), (ef.TAKE_AS_NOT, False, "presumed")):
            with self.subTest(where=where):
                P1, P2 = launching(if_unknown), launching(if_unknown)
                j = joined(P1, P2, "the sailor may launch", "the session is open", ef.EACH_EXACTLY, "the harbour")
                facts1 = ["the session is open", "the wind is within the limit"]
                facts2 = ["the wind is within the limit"]
                if ebb:
                    facts1.append(ef.Not("the ebb rule applies"))
                    facts2.append(ef.Not("the ebb rule applies"))
                a = ef.Body([P1, P2], [j]).ask(ef.IsItSo("the sailor may launch"), standing_in=P2,
                                               case=[given(P1, "this morning", *facts1),
                                                     given(P2, "this morning", *facts2)], across=True)
                self.assertEqual(a.outcome, ef.FOLLOWS, a.say())
                rec = a.record()
                entries = ([r for g in rec["grounds"] for r in g["rests_on"]] if where == "rests_on" else
                           rec["presumed"])
                self.assertEqual(sorted((e["identifier"], e["revision"]) for e in entries),
                                 sorted([(P1.identifier, P1.revision), (P2.identifier, P2.revision)]), rec)
                self.assertTrue(all(e["piece"] == "launching" for e in entries))
                if where == "rests_on":
                    self.assertEqual([e["statement"] for e in entries], [1, 1])

    def test_a_witness_and_what_gave_way_name_their_piece(self):
        """`witness` gives each thing with its piece named exactly; each of `gave_way`'s alternatives is its words
        with its piece named exactly."""
        p = readiness()
        a = ef.Body([p]).ask(ef.CouldItBe("go"), standing_in=p, case=given(p, "today"))
        w = a.record()["witness"]
        self.assertTrue(w)
        for d in w:
            self.assertEqual(sorted(d), ["identifier", "piece", "revision", "thing", "value"])
            self.assertEqual((d["piece"], d["identifier"], d["revision"]), (p.about, p.identifier, p.revision))
        q = ef.Piece.begin(about="birds", by="a keeper")
        s = q.source("the bird book")
        q.state(kind=ef.FOLLOWS_FROM, when="it is a bird", then="it flies", holds=ef.NORMALLY, on=[s],
                held=ef.SURE).confirm()
        q.state(kind=ef.FOLLOWS_FROM, when="it is a penguin", then=ef.Not("it flies"), holds=ef.ALWAYS, on=[s],
                held=ef.SURE).confirm()
        q.confirm(by="the keeper")
        b = ef.Body([q]).ask(ef.IsItSo("it flies"), standing_in=q, case=given(q, "Pingu", "it is a bird",
                                                                            "it is a penguin"))
        gw = b.record()["gave_way"]
        self.assertIsNotNone(gw, b.say())
        for alt in gw["alternatives"]:
            for d in alt:
                self.assertEqual(sorted(d), ["identifier", "piece", "revision", "text"])
                self.assertEqual((d["identifier"], d["revision"]), (q.identifier, q.revision))
                self.assertIn("statement", d["text"])

    def test_the_answer_keeps_what_it_names(self):
        a = self.body.ask(ef.IsItSo("go"), standing_in=self.P2, case=self.cases, across=True)
        before = a.record()
        with self.assertRaises(Exception):
            self.P1.identifier = "another"
        self.assertEqual(a.record(), before)

    def test_a_thing_named_in_what_could_overturn_it(self):
        """A ground's "thing" names its piece exactly too: the open part and what would overturn an answer."""
        p = ef.Piece.begin(about="Readiness", by="the planner")
        s = p.source("a note")
        p.state(kind=ef.FOLLOWS_FROM, when="ready", then="go", holds=ef.NORMALLY, on=[s], held=ef.SURE,
                except_when="held back", if_unknown=ef.TAKE_AS_NOT).confirm()
        p.confirm(by="the planner")
        a = ef.Body([p]).ask(ef.IsItSo("go"), standing_in=p, case=given(p, "today", "ready"))
        rec = a.record()
        things = [d for _, d in pieces_in(rec) if "thing" in d]
        self.assertTrue(things, rec)
        for d in things:
            self.assertEqual((d["piece"], d["identifier"], d["revision"]), (p.about, p.identifier, p.revision))


if __name__ == "__main__":
    unittest.main()
