# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Three kinds of defeat kept apart in an answer.

The generated tests compare the library with oracle_merged.World, which shares no code with ergoforge.reason, on
generated pieces. The use case is the household claim with two lines of reasoning. TD_PIECES sets the number of
generated pieces (1,000 by default)."""
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(os.path.dirname(HERE))]

import ergoforge as I                                   # noqa: E402
import generate as G                                    # noqa: E402
import oracle_merged as O                               # noqa: E402

N = int(os.environ.get("TD_PIECES", "1000"))
SETTLED = (I.FOLLOWS, I.DENIAL_FOLLOWS)


def _oid(mid, labels=("A",)):
    kind, pi, n = mid
    if kind == "j":
        return ("J", "j", n)
    return (labels[pi], kind, n)


def oracle_lists(w, p, c, lit, lines, label="A", labels=("A",), given=None):
    """(outcome, overturned, reversed, [defeated of each line]) as the oracle works them; the lines are the library's,
    with their members mapped. `given`: the things of the cases, as (label, handle)."""
    asked = (label, lit.h)
    target = w.outcome(label, lit)
    allids = list(w.byid)
    if given is None:
        given = {(label, x.lit.h) for x in c.particulars}
    comp = set()
    for i in w.component(asked):
        comp |= w.byid[i][1]
    comp.add(asked)
    unknown = [t for t in w.things if t in comp and t not in given and t != asked]
    over, rev, possible = [], [], []
    for t in unknown:
        for v in w.dom[t]:
            got = w.outcome(label, lit, extra={t: v})
            if got[0] == "EMPTY":
                continue
            possible.append((t, v))
            if got[0] != target[0]:
                over.append((t, v))
                if got[0] in SETTLED:
                    rev.append((t, v, got[1]))
    defeated = []
    for mids in lines:
        ids = [_oid(m, labels) for m in mids]
        d = []
        for t, v in possible:
            lic = w.presumable(allids, w.strict_completions(allids, {t: v}), asked)
            got = w.outcome(label, lit, ids=ids, extra={t: v}, licence=lic)
            if got[0] != "EMPTY" and got[0] != target[0]:
                d.append((t, v))
        defeated.append(d)
    return target, over, rev, defeated


class AgainstOracle(unittest.TestCase):
    """The three kinds on one piece, against the oracle."""

    def test_generated(self):
        counts = dict(pieces=0, answers=0, normally=0, always=0, overturned=0, reversed=0, lines=0, defeats=0,
                      one_of_several_stands=0, one_of_several_overturns=0)
        for n in range(N):
            rng = random.Random(370000 + n)
            p = G.piece(rng, "x", n_things=rng.choice((3, 4, 5)), n_statements=(2, 6), exc=0.5)
            c = G.case(rng, p, n=(0, 3))
            body = I.Body([p])
            w = O.World([("A", p, c)])
            counts["pieces"] += 1
            for t in p.things:
                a = body.ask(I.IsItSo(t.phrase), standing_in=p, case=c)
                if a.outcome not in SETTLED:
                    continue
                counts["answers"] += 1
                where = "piece %d, thing %s" % (n, t.phrase)
                lit = a.target[1]
                target, over, rev, defeated = oracle_lists(w, p, c, lit, [l.mids for l in a.grounds])
                self.assertEqual((a.outcome, a.holds), target, where)
                got_over = sorted((("A", x[1]), v) for x, v in a.overturned_by)
                got_rev = sorted((("A", x[1]), v, h) for x, v, h in a.reversed_by)
                self.assertEqual(got_over, sorted(over), where)
                self.assertEqual(got_rev, sorted(rev), where)
                for l, d in zip(a.grounds, defeated):
                    self.assertEqual(sorted((("A", x[1]), v) for x, v in l.defeated_by), sorted(d), where)
                if a.holds == I.ALWAYS:
                    counts["always"] += 1
                    self.assertEqual((over, rev), ([], []), where)
                    self.assertTrue(all(d == [] for d in defeated), where)
                    continue
                counts["normally"] += 1
                counts["overturned"] += len(over)
                counts["reversed"] += len(rev)
                counts["lines"] += len(a.grounds)
                counts["defeats"] += sum(len(d) for d in defeated)
                # a fact that defeats one line and leaves another standing
                if len(a.grounds) > 1:
                    every = {f for d in defeated for f in d}
                    for f in sorted(every, key=repr):
                        if all(f in d for d in defeated):
                            continue
                        if f in over:
                            counts["one_of_several_overturns"] += 1
                        else:
                            counts["one_of_several_stands"] += 1
        print("\ncounts: %s" % ", ".join("%s %d" % kv for kv in counts.items()))
        self.assertEqual(counts["pieces"], N)
        if N >= 1000:
            self.assertGreater(counts["normally"], 100)
            self.assertGreater(counts["one_of_several_stands"], 0)


class Across(unittest.TestCase):
    """Two pieces and a joint, asked across it, against the oracle."""

    def test_pairs(self):
        n_answers = n_normally = n_facts = 0
        for n in range(N // 4):
            rng = random.Random(371000 + n)
            A = G.piece(rng, "a", n_things=3, n_statements=(2, 4), exc=0.5, name="piece A")
            B = G.piece(rng, "b", n_things=3, n_statements=(2, 4), exc=0.5, name="piece B")
            J = G.joint(rng, A, B)
            ca, cb = G.case(rng, A, (0, 1)), G.case(rng, B, (0, 1))
            body = I.Body([A, B], [J])
            w = O.World([("A", A, ca), ("B", B, cb)], [("J", J, "A", "B")])
            given = {("A", x.lit.h) for x in ca.particulars} | {("B", x.lit.h) for x in cb.particulars}
            for stand, lab, other in ((A, "A", "B"), (B, "B", "A")):
                labels = (lab, other)
                for t in stand.things:
                    a = body.ask(I.IsItSo(t.phrase), standing_in=stand, case=[ca, cb], across=True)
                    if a.outcome not in SETTLED:
                        continue
                    n_answers += 1
                    where = "pair %d, standing in %s, thing %s" % (n, lab, t.phrase)
                    target, over, rev, defeated = oracle_lists(w, None, None, a.target[1], [l.mids for l in a.grounds],
                                                               lab, labels, given)
                    self.assertEqual((a.outcome, a.holds), target, where)

                    def name(x):
                        return (labels[x[0]], x[1])
                    self.assertEqual(sorted((name(x), v) for x, v in a.overturned_by), sorted(over), where)
                    self.assertEqual(sorted((name(x), v, h) for x, v, h in a.reversed_by), sorted(rev), where)
                    for l, d in zip(a.grounds, defeated):
                        self.assertEqual(sorted((name(x), v) for x, v in l.defeated_by), sorted(d), where)
                    n_normally += a.holds == I.NORMALLY
                    n_facts += len(over) + sum(len(d) for d in defeated)
        print("\ncounts across: %d pairs, %d settled answers, %d held normally, %d facts listed" % (
            N // 4, n_answers, n_normally, n_facts))


ESCAPE = "water escaped from a pipe"
DAMAGED = "the contents are damaged"
EXTENSION = "the policy carries the accidental damage extension"
UNOCCUPIED = "the home had been unoccupied for more than thirty days"
DELIBERATE = "the policyholder caused the damage deliberately"
COVERED = "the loss is covered"


def claim_piece():
    p = I.Piece.begin(about="household contents cover", by="a claims specialist")
    wording = p.source("the policy wording, 2026 edition")
    p.state(kind=I.FOLLOWS_FROM, when=[ESCAPE, DAMAGED], then=COVERED, holds=I.NORMALLY,
            except_when=UNOCCUPIED, if_unknown=I.TAKE_AS_NOT, on=[wording], held=I.SURE).confirm()
    p.state(kind=I.FOLLOWS_FROM, when=[EXTENSION, DAMAGED], then=COVERED, holds=I.NORMALLY,
            on=[wording], held=I.SURE).confirm()
    p.state(kind=I.FOLLOWS_FROM, when=DELIBERATE, then=I.Not(COVERED), holds=I.ALWAYS,
            on=[wording], held=I.SURE).confirm()
    return p.confirm(by="the claims specialist")


class UseCase(unittest.TestCase):
    """A household claim with two lines of reasoning."""

    def ask(self, given):
        p = claim_piece()
        c = I.Case.begin(p, about="claim HC-20417")
        form = c.source("the claim form")
        for x in given:
            c.given(x, on=[form], held=I.SURE)
        a = I.Body([p]).ask(I.IsItSo(COVERED), standing_in=p, case=c)
        name = {t.handle: t.phrase for t in p.things}

        def facts(xs):
            return [(name[x[0][1]], x[1]) + tuple(x[2:]) for x in xs]
        return a, facts

    def test_two_lines(self):
        a, facts = self.ask([ESCAPE, DAMAGED, EXTENSION])
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual(len(a.grounds), 2)
        self.assertEqual(facts(a.grounds[0].defeated_by), [(UNOCCUPIED, True)])
        self.assertEqual(facts(a.grounds[1].defeated_by), [])
        self.assertEqual(facts(a.overturned_by), [(DELIBERATE, True)])
        self.assertEqual(facts(a.reversed_by), [(DELIBERATE, True, I.ALWAYS)])
        text = a.say()
        self.assertIn("    This line would be defeated by learning:  that the home had been unoccupied for more than "
                      "thirty days.\n  Line 2:", text)
        self.assertIn("  This would be overturned by learning:  that the policyholder caused the damage deliberately.\n"
                      "  Of these, the opposite would follow from learning:  that the policyholder caused the damage "
                      "deliberately, always.\n  None of these is recorded for this case.", text)
        self.assertEqual(text.count("This line would be defeated"), 1)
        rec = a.record()
        # each fact names its piece with the piece's identifier and revision
        exactly = {"piece": "household contents cover", "identifier": a.piece.identifier, "revision": a.piece.revision}
        self.assertEqual([g["defeated_by"] for g in rec["grounds"]],
                         [[dict(exactly, thing=UNOCCUPIED, value=UNOCCUPIED)], []])
        self.assertEqual(rec["reversed_by"], [dict(exactly, thing=DELIBERATE, value=DELIBERATE, holds=I.ALWAYS)])

    def test_one_line(self):
        a, facts = self.ask([ESCAPE, DAMAGED])
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual(len(a.grounds), 1)
        self.assertIn((UNOCCUPIED, True), facts(a.overturned_by))
        self.assertNotIn(UNOCCUPIED, [f[0] for f in facts(a.reversed_by)])
        self.assertIn((DELIBERATE, True, I.ALWAYS), facts(a.reversed_by))
        self.assertIn((UNOCCUPIED, True), facts(a.grounds[0].defeated_by))
        self.assertNotIn("This line would be defeated", a.say())        # said only with two or more lines

    def test_always(self):
        a, facts = self.ask([DELIBERATE])
        self.assertEqual((a.outcome, a.holds), (I.DENIAL_FOLLOWS, I.ALWAYS))
        self.assertEqual((a.overturned_by, a.reversed_by), ([], []))
        self.assertTrue(all(l.defeated_by == [] for l in a.grounds))
        self.assertNotIn("Of these, the opposite", a.say())


if __name__ == "__main__":
    unittest.main()
