# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Across a joint, the library (which never merges) equals an oracle that takes both pieces together."""
import random
import unittest

import ergoforge as I
import generate as G
import oracle_merged as O

N_PAIRS = 220
N_LINES = 45


def label_of(answer, mid, labels):
    kind, idx, n = mid
    if kind == "j":
        return ("J", "j", n)
    return (labels[answer.system.pieces[idx]], kind, n)


class Across(unittest.TestCase):
    def test_pairs(self):
        rng = random.Random(4)
        pairs = answers = lines_pairs = lines_checked = with_normal = partial = 0
        while pairs < N_PAIRS:
            A = G.piece(rng, "a", n_things=3, n_statements=(2, 4), name="piece A")
            B = G.piece(rng, "b", n_things=3, n_statements=(2, 4), name="piece B")
            J = G.joint(rng, A, B)
            ca, cb = G.case(rng, A, (0, 1)), G.case(rng, B, (0, 1))
            pairs += 1
            if any(s.holds == I.NORMALLY for s in A.statements + B.statements):
                with_normal += 1
            if any(c.how != I.EACH_EXACTLY for c in J.correspondences):
                partial += 1
            body = I.Body([A, B], [J])
            w = O.World([("A", A, ca), ("B", B, cb)], [("J", J, "A", "B")])
            labels = {A: "A", B: "B"}
            do_lines = lines_pairs < N_LINES and pairs % 4 == 0
            if do_lines:
                lines_pairs += 1
            for stand, lab in ((A, "A"), (B, "B")):
                for t in stand.things:
                    a = body.ask(I.IsItSo(t.phrase), standing_in=stand, case=[ca, cb], across=True)
                    answers += 1
                    lit = I.Lit(t.handle, True, True)
                    truth = w.outcome(lab, lit)
                    got = (a.outcome, a.holds) if a.outcome not in (I.PIECE_WANTING, I.CONTRADICTION) else ("EMPTY", None)
                    self.assertEqual(got, truth, "pair %d, standing in %s, thing %s" % (pairs, lab, t.phrase))
                    if do_lines and truth[0] in (I.FOLLOWS, I.DENIAL_FOLLOWS):
                        _, olines = w.lines(lab, lit)
                        mine = {frozenset(label_of(a, m, labels) for m in l.mids): l.firmness for l in a.grounds}
                        theirs = {s: w.firmness(s) for s in olines}
                        self.assertEqual(set(mine), set(theirs), "lines, pair %d, %s, %s" % (pairs, lab, t.phrase))
                        self.assertEqual(mine, theirs, "firmness, pair %d" % pairs)
                        self.assertTrue(a.lines_complete)
                        lines_checked += 1
        self.assertGreaterEqual(lines_pairs, 40)
        print("\ncounts: %d pairs (%d with a normal statement, %d with a partial correspondence), %d answers; "
              "lines compared on %d pairs, %d answers" % (pairs, with_normal, partial, answers, lines_pairs, lines_checked))


class ThreePieces(unittest.TestCase):
    """A chain of three pieces and two joints, against the oracle."""

    def test_chain(self):
        rng = random.Random(5)
        for n in range(40):
            A = G.piece(rng, "a", n_things=3, n_statements=(2, 3), name="piece A")
            B = G.piece(rng, "b", n_things=3, n_statements=(2, 3), name="piece B")
            C = G.piece(rng, "c", n_things=3, n_statements=(2, 3), name="piece C")
            J1, J2 = G.joint(rng, A, B), G.joint(rng, B, C)
            body = I.Body([A, B, C], [J1, J2])
            w = O.World([("A", A, None), ("B", B, None), ("C", C, None)], [("J1", J1, "A", "B"), ("J2", J2, "B", "C")])
            for stand, lab in ((A, "A"), (C, "C")):
                for t in stand.things:
                    a = body.ask(I.IsItSo(t.phrase), standing_in=stand, across=True)
                    got = (a.outcome, a.holds) if a.outcome not in (I.PIECE_WANTING, I.CONTRADICTION) else ("EMPTY", None)
                    self.assertEqual(got, w.outcome(lab, I.Lit(t.handle, True, True)))


if __name__ == "__main__":
    unittest.main()
