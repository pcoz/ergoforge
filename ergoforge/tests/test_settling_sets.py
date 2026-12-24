# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The ways of finding what would settle a question give the same answers, and the switch between them.

- The switch: ERGOFORGE_SETTLE chooses "size", "proofs", "bound" or "evidence"; the default is "evidence";
  any other value is refused in a plain sentence.
- On pieces of tests/generate.py, every question form of every thing gets the same answer, every field of it, by
  "proofs" as by "size" (compare_whole_answers.py compares whole answers).
- A search that stops before an answer (Unreached) inside the search by proofs gives the answer NOT_REACHED, as it
  does inside the search by size, and is not turned into another error.
- The clashing sets that hole-form's finder gives are the sets the paired search gives, in the same order.
"""
import os
import random
import subprocess
import sys
import unittest

import ergoforge as I
from ergoforge import questions as Q
from ergoforge import reason as R
import generate as G
import generate_size as GS
import compare_whole_answers as H
import identity as ID

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


class Switch(unittest.TestCase):
    def _settle(self, value):
        env = dict(os.environ)
        env.pop("ERGOFORGE_SETTLE", None)
        if value is not None:
            env["ERGOFORGE_SETTLE"] = value
        code = ("import sys; sys.path.insert(0, %r); from ergoforge import reason as R\n"
                "try:\n    print(R.settle_method())\nexcept ValueError as e:\n    print('REFUSED', e)" % ROOT)
        got = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, env=env, timeout=120)
        return got.stdout.strip()

    def test_default_is_evidence(self):
        self.assertEqual(self._settle(None), "evidence")

    def test_size_proofs_and_bound(self):
        self.assertEqual(self._settle("size"), "size")
        self.assertEqual(self._settle("proofs"), "proofs")
        self.assertEqual(self._settle("bound"), "bound")

    def test_other_refused(self):
        got = self._settle("quickest")
        self.assertTrue(got.startswith("REFUSED"), got)
        self.assertIn('"size", "proofs", "bound" or "evidence"', got)
        self.assertIn("ERGOFORGE_SETTLE", got)


class SameAnswers(unittest.TestCase):
    def setUp(self):
        self.old = R.SETTLE

    def tearDown(self):
        R.SETTLE = self.old

    def _both(self, body, q, p, c):
        out = []
        for m in ("size", "proofs", "bound"):
            R.SETTLE = m
            out.append(H.answer_line(body, q, p, c))
        self.assertEqual(out[0], out[2])
        return out[:2]

    def test_generated_pieces_every_form(self):
        rng = random.Random(88)
        n_open = 0
        for n in range(40):
            p = G.piece(rng, "g", n_things=rng.choice((3, 4)))
            c = G.case(rng, p) if n % 2 else None
            body = I.Body([p])
            for q in ID.questions(p, random.Random(n)):
                a, b = self._both(body, q, p, c)
                self.assertEqual(a, b, (n, q.form))
                n_open += '"open": {' in a or '"open": [["' in a
        print("\ncounts: 40 generated pieces, answers with settling sets compared: %d" % n_open)

    def test_listed_values(self):
        rng = random.Random(89)
        for n in range(15):
            p = GS.small(rng, n_things=(3, 6), n_statements=(2, 8), listed=0.5)
            c = GS.small_case(rng, p, (0, 2))
            body = I.Body([p])
            for t in p.things:
                for q in (I.WhatWouldSettle(t.phrase if not t.values else I.Is(t.phrase, t.values[0])),
                          I.IsItSo(t.phrase if not t.values else I.Is(t.phrase, t.values[-1]))):
                    a, b = self._both(body, q, p, c)
                    self.assertEqual(a, b, (n, t.phrase))


class Unreached(unittest.TestCase):
    def setUp(self):
        self.old, self.learned, self.cert = R.SETTLE, Q._learned, Q._certifier

    def tearDown(self):
        R.SETTLE, Q._learned, Q._certifier = self.old, self.learned, self.cert

    def test_stop_inside_the_search_is_not_reached(self):
        p = I.Piece.begin(about="three things", by="a test")
        src = p.source("a source")
        p.thing("a")
        p.thing("b")
        p.thing("c")
        p.state(kind=I.FOLLOWS_FROM, when=["a", "b"], then="c", holds=I.ALWAYS, on=[src], held=I.SURE).confirm()
        p.confirm(by="a test")
        body = I.Body([p])
        for m in ("size", "proofs"):
            R.SETTLE = m

            def learned(system, comp, ids, rows, assign):
                # single values are worked out before the search, sets of two and more only inside it
                if len(assign) >= 2:
                    raise R.Unreached("A search stopped.")
                return self.learned(system, comp, ids, rows, assign)
            Q._learned = learned
            Q._certifier = lambda *args: None       # so that every assignment is worked out
            a = body.ask(I.WhatWouldSettle("c"), standing_in=p)
            Q._learned, Q._certifier = self.learned, self.cert
            self.assertEqual(a.outcome, I.NOT_REACHED, m)
            self.assertEqual(a.explanation, "A search stopped.", m)


class Clashes(unittest.TestCase):
    def test_same_sets_as_the_paired_search(self):
        rng = random.Random(7)
        seen = 0
        for n in range(150):
            p = GS.small(rng)
            c = GS.small_case(rng, p, (2, 5))
            system = R.System([p], {0: c}, [])
            for comp, ids in system.components():
                if system.space(comp, ids):
                    continue
                strict = [i for i in ids if system.by_id[i].strict is not None]
                a, _ = R.paired_minimal_sets(strict, lambda s: not system.space(comp, s))
                b = R.clashing_sets(system, comp, strict)
                key = lambda s: (len(s), sorted(s))        # noqa: E731
                self.assertEqual(sorted(a, key=key), sorted(b, key=key))
                seen += 1
        self.assertGreater(seen, 0)
        print("\ncounts: %d groups that cannot stand, the same sets" % seen)


if __name__ == "__main__":
    unittest.main()
