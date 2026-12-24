# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The search for lines of reasoning, and the switch that chooses how it is made.

- The switch: ERGOFORGE_LINES chooses "above" or "size"; the default is "above"; any other value is refused in a plain
  sentence.
- On generated pieces every question form of every thing gets the same answer, every field of it, with the lines
  searched for above the sets every line must contain as by size, and with the settling sets found by the method
  "bound" as by size.
- The lines kept: "is it so", its denial and "why" of one thing make one search; a change to the piece or to the case
  that bears on the search makes another; an answer given from the kept lines is the answer given without them.
- Not reached is still said: with each bound set low, an answer whose search did not finish says so.
"""
import os
import random
import subprocess
import sys
import unittest

import ergoforge as I
from ergoforge import questions as Q
from ergoforge import reason as R
from ergoforge import supports
import generate_size as GS
import compare_whole_answers as H
import identity as ID

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


class Switch(unittest.TestCase):
    def _lines(self, value):
        env = dict(os.environ)
        env.pop("ERGOFORGE_LINES", None)
        if value is not None:
            env["ERGOFORGE_LINES"] = value
        code = ("import sys; sys.path.insert(0, %r); from ergoforge import reason as R\n"
                "try:\n    print(R.lines_method())\nexcept ValueError as e:\n    print('REFUSED', e)" % ROOT)
        got = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, env=env, timeout=120)
        return got.stdout.strip()

    def test_default_is_above(self):
        self.assertEqual(self._lines(None), "above")

    def test_size_and_above(self):
        self.assertEqual(self._lines("size"), "size")
        self.assertEqual(self._lines("above"), "above")

    def test_other_refused(self):
        got = self._lines("quickest")
        self.assertTrue(got.startswith("REFUSED"), got)
        self.assertIn('"size" or "above"', got)
        self.assertIn("ERGOFORGE_LINES", got)


class _Kept(unittest.TestCase):
    def setUp(self):
        self.saved = (R.LINES, R.SETTLE, R.SEARCH_BUDGET, R.CANDIDATE_LIMIT, supports.CHECK_LIMIT, R.S.STEP_LIMIT)
        Q.LINES_KEPT.clear()

    def tearDown(self):
        R.LINES, R.SETTLE, R.SEARCH_BUDGET, R.CANDIDATE_LIMIT, supports.CHECK_LIMIT, R.S.STEP_LIMIT = self.saved
        Q.LINES_KEPT.clear()


class SameAnswers(_Kept):
    def test_lines_above_as_by_size(self):
        rng = random.Random(8901)
        with_lines = 0
        for n in range(40):
            p = GS.small(rng, n_things=(3, 7), n_statements=(2, 9))
            c = GS.small_case(rng, p) if n % 2 else None
            body = I.Body([p])
            for q in ID.questions(p, random.Random(n)):
                out = []
                for m in ("size", "above"):
                    R.LINES = m
                    Q.LINES_KEPT.clear()
                    out.append(H.answer_line(body, q, p, c))
                self.assertEqual(out[0], out[1], (n, q.form, getattr(q, "target", None)))
                with_lines += '"grounds": [{' in out[1]
        print("\ncounts: 40 generated pieces, answers with lines of reasoning compared: %d" % with_lines)
        self.assertGreater(with_lines, 100)

    def test_settling_sets_by_bound_as_by_size(self):
        rng = random.Random(8902)
        used = {"bound": 0, "proofs": 0, "size": 0}
        for n in range(40):
            p = GS.small(rng, n_things=(3, 6), n_statements=(2, 8), listed=0.4)
            c = GS.small_case(rng, p, (0, 2))
            body = I.Body([p])
            for t in p.things:
                q = I.WhatWouldSettle(t.phrase if not t.values else I.Is(t.phrase, t.values[0]))
                out = []
                for m in ("size", "bound"):
                    R.SETTLE = m
                    Q.SETTLED_BY.clear()
                    out.append(H.answer_line(body, q, p, c))
                    if m == "bound" and Q.SETTLED_BY:
                        used[Q.SETTLED_BY["used"]] += 1
                self.assertEqual(out[0], out[1], (n, t.phrase))
        print("\ncounts: settling sets found under the default by: %r" % (used,))
        self.assertGreater(used["bound"], 20)


class LinesKept(_Kept):
    def _piece(self, extra=False, holds=None, sure=True):
        p = I.Piece.begin(about="a small piece", by="a test")
        src = p.source("a source")
        for x in "abcd":
            p.thing(x)
        p.state(kind=I.FOLLOWS_FROM, when=["a"], then="b", holds=holds or I.NORMALLY, on=[src], held=I.SURE).confirm()
        p.state(kind=I.FOLLOWS_FROM, when=["b"], then="c", holds=I.NORMALLY, on=[src], held=I.SURE).confirm()
        if extra:
            p.state(kind=I.FOLLOWS_FROM, when=["d"], then="c", holds=I.NORMALLY, on=[src], held=I.SURE).confirm()
        p.confirm(by="a test")
        return p

    def _case(self, p, things=("a",)):
        c = I.Case.begin(p, about="a case")
        src = c.source("seen")
        for x in things:
            c.given(x, on=[src], held=I.SURE)
        return c

    def _searched(self, p, c, q):
        before = Q.LINES_COUNT["searched"]
        a = I.Body([p]).ask(q, standing_in=p, case=c)
        return a, Q.LINES_COUNT["searched"] - before

    def test_three_forms_one_search(self):
        p = self._piece()
        c = self._case(p)
        a, n1 = self._searched(p, c, I.IsItSo("c"))
        self.assertEqual(a.outcome, I.FOLLOWS)
        _, n2 = self._searched(p, c, I.Why("c"))
        _, n3 = self._searched(p, c, I.IsItSo(I.Not("c")))
        _, n4 = self._searched(p, c, I.IsItSo("c"))
        self.assertEqual((n1, n2, n3, n4), (1, 0, 0, 0))

    def test_a_change_searches_again(self):
        p = self._piece()
        c = self._case(p)
        self._searched(p, c, I.IsItSo("c"))
        for label, p2, c2 in (
                ("a statement added", self._piece(extra=True), None),
                ("a statement held always", self._piece(holds=I.ALWAYS), None),
                ("a particular given", self._piece(), ("a", "b")),
                ("the particular's thing changed", self._piece(), ("b",))):
            c2 = self._case(p2, c2 or ("a",))
            a, n = self._searched(p2, c2, I.IsItSo("c"))
            self.assertEqual(n, 1, label)
            self.assertEqual(a.outcome, I.FOLLOWS, label)
        # a particular of a thing that no statement joins to the thing asked does not bear, and nothing is searched
        # (a case is put only to the piece it was made for, so each piece here is built once)
        q = self._piece()
        _, n = self._searched(q, self._case(q, ("a", "d")), I.IsItSo("c"))
        self.assertEqual(n, 0)
        # and a piece and case with the content of the first, asked again, are still answered from what was kept
        q = self._piece()
        _, n = self._searched(q, self._case(q), I.IsItSo("c"))
        self.assertEqual(n, 0)

    def test_answers_from_kept_lines_are_the_answers_without(self):
        rng = random.Random(8904)
        reused = 0
        for n in range(40):
            p = GS.small(rng, n_things=(3, 7), n_statements=(2, 9))
            c = GS.small_case(rng, p)
            body = I.Body([p])
            qs = ID.questions(p, random.Random(n))
            Q.LINES_KEPT.clear()
            before = Q.LINES_COUNT["reused"]
            kept = [H.answer_line(body, q, p, c) for q in qs]
            reused += Q.LINES_COUNT["reused"] - before
            fresh = []
            for q in qs:
                Q.LINES_KEPT.clear()
                fresh.append(H.answer_line(body, q, p, c))
            self.assertEqual(kept, fresh, n)
        print("\ncounts: 40 generated pieces, searches answered from the kept lines: %d" % reused)
        self.assertGreater(reused, 100)

    def test_the_oldest_is_dropped(self):
        most = Q.LINES_KEPT_MOST
        Q.LINES_KEPT_MOST = 1
        try:
            p = self._piece(extra=True)
            c = self._case(p, ("a", "d"))
            self._searched(p, c, I.IsItSo("c"))
            self._searched(p, c, I.IsItSo("b"))
            self.assertEqual(len(Q.LINES_KEPT), 1)
            _, n = self._searched(p, c, I.IsItSo("c"))
            self.assertEqual(n, 1)
        finally:
            Q.LINES_KEPT_MOST = most


class NotReachedIsSaid(_Kept):
    """Each bound set low in turn, on pieces whose searches finish under the bounds as shipped."""

    def _pieces(self):
        rng = random.Random(8906)
        for n in range(25):
            p = GS.small(rng, n_things=(5, 8), n_statements=(6, 12))
            yield n, p, GS.small_case(rng, p, (1, 3))

    def _full(self, body, q, p, c):
        Q.LINES_KEPT.clear()
        return body.ask(q, standing_in=p, case=c)

    def _run(self, lower, restore):
        incomplete = 0
        for n, p, c in self._pieces():
            body = I.Body([p])
            for t in p.things:
                x = t.phrase if not t.values else I.Is(t.phrase, t.values[0])
                for q in (I.IsItSo(x), I.WhatWouldSettle(x)):
                    restore()
                    full = self._full(body, q, p, c)
                    lower()
                    low = self._full(body, q, p, c)
                    restore()
                    if low.outcome == I.NOT_REACHED:
                        incomplete += 1
                        continue
                    self.assertEqual(low.outcome, full.outcome, (n, t.phrase))
                    if full.lines_complete and full.grounds:
                        whole = {l.mids for l in full.grounds}
                        got = {l.mids for l in low.grounds}
                        self.assertTrue(got <= whole, (n, t.phrase))
                        if got != whole:
                            self.assertFalse(low.lines_complete, (n, t.phrase))
                            incomplete += 1
                    if full.open is not None and full.open.complete and low.open is not None:
                        whole = set(full.open.surely)
                        got = set(low.open.surely)
                        self.assertTrue(got <= whole, (n, t.phrase))
                        if got != whole:
                            self.assertFalse(low.open.complete, (n, t.phrase))
                            incomplete += 1
        return incomplete

    def test_the_budget_of_sets(self):
        saved = R.SEARCH_BUDGET

        def lower():
            R.SEARCH_BUDGET = 1

        def restore():
            R.SEARCH_BUDGET = saved
        n = self._run(lower, restore)
        print("\ncounts: the budget of sets at 1: answers that say they are not complete: %d" % n)
        self.assertGreater(n, 0)

    def test_the_candidate_limit(self):
        saved = R.CANDIDATE_LIMIT

        def lower():
            R.CANDIDATE_LIMIT = 0

        def restore():
            R.CANDIDATE_LIMIT = saved
        n = self._run(lower, restore)
        print("\ncounts: the candidate limit at 0: answers that say they are not complete: %d" % n)

    def test_the_bound_of_supports(self):
        saved = supports.CHECK_LIMIT

        def lower():
            supports.CHECK_LIMIT = 3

        def restore():
            supports.CHECK_LIMIT = saved
        before = Q.LINES_COUNT["size"]
        n = self._run(lower, restore)
        print("\ncounts: the bound of supports at 3: searches made by size instead: %d; not complete: %d" % (
            Q.LINES_COUNT["size"] - before, n))
        self.assertGreater(Q.LINES_COUNT["size"] - before, 0)
        self.assertEqual(n, 0)

    def test_the_certifiers_step_bound(self):
        saved = R.S.STEP_LIMIT

        def lower():
            R.S.STEP_LIMIT = 1

        def restore():
            R.S.STEP_LIMIT = saved
        n = self._run(lower, restore)
        print("\ncounts: the step bound at 1: answers not reached or not complete: %d" % n)
        self.assertGreater(n, 0)


if __name__ == "__main__":
    unittest.main()
