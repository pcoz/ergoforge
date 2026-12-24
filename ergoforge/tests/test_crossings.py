# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The search along the crossings is exact, says when it has not
reached an answer, and gives the same answers whatever the hash seed."""
import os
import random
import subprocess
import sys
import unittest

import crossings_common as C
from crossings_common import I, R, S, X

PROBLEMS = int(os.environ.get("ERGOFORGE_CR1", "3000"))        # a larger number takes longer


class Crossings(unittest.TestCase):
    def tearDown(self):
        X.CROSSINGS, S.STEP_LIMIT, X.TABLE_CELLS = "auto", 200000, 1 << 22

    def test_equal_to_the_listing_and_to_the_present_search(self):
        self.exact(20261216, "without a split")

    def test_settling_a_thing_each_way_is_exact(self):
        X.TABLE_CELLS = 1                            # nothing fits, so every thing that joins another is settled
        self.exact(20261217, "with a split", split=True)

    def exact(self, seed, label, split=False):
        rng = random.Random(seed)
        n = cases = 0
        for _ in range(PROBLEMS):
            part, doms, hard, soft = C.random_part(rng)
            case = X.plan(part, 10 ** 9)
            cases += case.split is not None
            table = X.sweep(case, part.n)
            true = C.listed(doms, hard, soft)
            self.assertEqual(table is None, not true)
            for v, dom in enumerate(doms):
                for k, val in enumerate(dom):
                    if table is not None:
                        self.assertEqual(table[v][k], true.get((v, val), X.NEVER), (hard, soft, v, val))
                    for so in (True, False):
                        now = S._outcome_on(part, (((v, val, so),),), (((v, val, not so),),))
                        self.assertEqual(X.outcome(table, part, (v, val, so)), now, (hard, soft, v, val, so))
                        n += 1
        print("\n%s: %d problems, %d of them split, %d outcomes, none different" % (label, PROBLEMS, cases, n))
        self.assertEqual(cases > PROBLEMS * 0.9, split)

    def test_not_reached_is_said(self):
        S.STEP_LIMIT = 1
        p = C.G.realistic(random.Random(5), 50)
        said = 0
        for t in p.things[:12]:
            try:
                system = I.Body([p])._system(p, None, False)
                comp, ids = system.component({(0, t.handle)})
                system.space(comp, ids).outcome(C.Q._test(C.Q.Lit(t.handle, True, True)))
            except R.Unreached as e:
                self.assertIn("I stopped before finding out", str(e))
                said += 1
        self.assertGreater(said, 0)

    def test_the_same_whatever_the_hash_seed(self):
        code = ("import sys; sys.path.insert(0, %r); import random, crossings_common as C; p = C.G.realistic(random.Random(6), 50); "
                "print(sorted((k, v) for k, v in C.answers(p, None, 'auto')[0].items()))" % C.HERE)
        seen = {subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, check=True,
                               env=dict(os.environ, PYTHONHASHSEED=str(s))).stdout for s in range(5)}
        self.assertEqual(len(seen), 1)
        self.assertGreater(len(seen.pop()), 500)

    def test_the_switch_is_read(self):
        X.CROSSINGS = "sideways"
        with self.assertRaises(ValueError):
            part = C.random_part(random.Random(1))[0]
            X.answer(part, part.sat, bool, 10)


if __name__ == "__main__":
    unittest.main()
