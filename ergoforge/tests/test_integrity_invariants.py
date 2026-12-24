# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Invariants over generated pieces, cases and joints.

For each seed: saving and reading back a piece, a case and a joint keeps every answer of a fixed set of questions
(outcome, holds, firmness and record), whether the pieces read back are asked with the cases read back or with the
cases first given; the record of an answer read after a fact is added to its case equals the record read at once;
equal pieces have equal hashes; a case put to a body that does not hold its piece is refused. Every failure names its
seed. IG_SEEDS sets the number of seeds (200 or more for a full run)."""
import os
import random
import unittest

import ergoforge as I
from ergoforge import stored
import generate as G

SEEDS = int(os.environ.get("IG_SEEDS", "200"))


def world(seed):
    rng = random.Random(seed)
    a = G.piece(rng, "a", n_things=4)
    b = G.piece(rng, "b", n_things=3)
    ca = G.case(rng, a, n=(0, 3))
    cb = G.case(rng, b, n=(0, 2))
    j = G.joint(rng, a, b, conditional=0.3)
    return rng, a, b, ca, cb, j


def answers(body, a, cases):
    out = []
    for t in a.things:
        for form in (I.IsItSo, I.CouldItBe, I.WhatWouldSettle):
            for across in (False, True):
                ans = body.ask(form(t.phrase), standing_in=a, case=cases, across=across)
                out.append(((form.__name__, t.phrase, across), ans.outcome, ans.holds, ans.firmness, ans.record()))
    return out


class Invariants(unittest.TestCase):
    def test_saving_and_reading_keeps_every_answer(self):
        checked = 0
        for seed in range(SEEDS):
            rng, a, b, ca, cb, j = world(seed)
            a2 = stored.read_piece(stored.write_piece(a))
            b2 = stored.read_piece(stored.write_piece(b))
            ca2 = stored.read_case(stored.write_case(ca), a2)
            cb2 = stored.read_case(stored.write_case(cb), b2)
            j2 = stored.read_joint(stored.write_joint(j), a2, b2)
            for x, y in ((a, a2), (b, b2), (ca, ca2), (cb, cb2), (j, j2)):
                self.assertEqual(x, y, "seed %d" % seed)
                self.assertEqual(hash(x), hash(y), "seed %d" % seed)
            self.assertEqual(len({a, a2, b, b2}), 2, "seed %d" % seed)
            first = answers(I.Body([a, b], [j]), a, [ca, cb])
            again = answers(I.Body([a2, b2], [j2]), a2, [ca2, cb2])
            mixed = answers(I.Body([a2, b2], [j]), a2, [ca, cb2])
            for got in (again, mixed):
                self.assertEqual(len(got), len(first), "seed %d" % seed)
                for x, y in zip(first, got):
                    self.assertEqual(x, y, "seed %d, %r" % (seed, x[0]))
            checked += 1
        self.assertGreaterEqual(checked, SEEDS)

    def test_a_record_does_not_change_when_its_case_is_added_to(self):
        for seed in range(SEEDS):
            rng, a, b, ca, cb, j = world(seed)
            body = I.Body([a, b], [j])
            given = {p.lit.h for p in ca.particulars}
            made = []
            for t in a.things:
                for across in (False, True):
                    ans = body.ask(I.IsItSo(t.phrase), standing_in=a, case=[ca, cb], across=across)
                    made.append((ans, ans.record(), ans.say()))
            rest = [t for t in a.things if t.handle not in given]
            for t in rest:
                ca.given(I.Not(t.phrase) if rng.random() < 0.5 else t.phrase, on=["observed"], held=I.SURE)
            cb.given("a fact no thing covers", on=["observed"], held=I.UNSURE)
            for ans, rec, said in made:
                self.assertEqual(ans.record(), rec, "seed %d" % seed)
                self.assertEqual(ans.say(), said, "seed %d" % seed)

    def test_a_case_of_another_piece_is_refused(self):
        earlier = None
        for seed in range(SEEDS):
            rng, a, b, ca, cb, j = world(seed)
            with self.assertRaises(I.NotItsPiece, msg="seed %d" % seed):
                I.Body([b]).ask(I.IsItSo(b.things[0].phrase), standing_in=b, case=ca)
            if earlier is not None:         # the same subject and author, and the same handles: another piece
                self.assertEqual((earlier.piece.about, earlier.piece.by), (a.about, a.by))
                with self.assertRaises(I.NotItsPiece, msg="seed %d" % seed):
                    I.Body([a]).ask(I.IsItSo(a.things[0].phrase), standing_in=a, case=earlier)
                with self.assertRaises(I.NotItsPiece, msg="seed %d" % seed):
                    stored.read_case(stored.write_case(earlier), a)
            st = a.statements[0]
            amended = a.amend(st, held=I.UNSURE if st.held != I.UNSURE else I.SURE)
            for s in amended.statements:
                if not s.confirmed:
                    s.confirm()
            amended.confirm(by="generated")
            self.assertNotEqual(amended, a, "seed %d" % seed)
            self.assertEqual(hash(amended), hash(a), "seed %d" % seed)
            with self.assertRaises(I.NotItsPiece, msg="seed %d" % seed):
                I.Body([amended]).ask(I.IsItSo(a.things[0].phrase), standing_in=amended, case=ca)
            moved, left = ca.carried_to(amended)
            self.assertEqual(left, [], "seed %d" % seed)
            self.assertEqual(moved.say(), ca.say(), "seed %d" % seed)
            earlier = ca


if __name__ == "__main__":
    unittest.main()
