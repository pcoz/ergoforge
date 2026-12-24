# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""What is kept between the parts of an answer changes nothing in it: whole answers, the judge of sets and single facts
on a few pieces, and the nearest ways. WA_FULL=1 sets the full count of the last."""
import os
import random
import unittest

import crossings_common as C
import whole_answers_common as W
from ergoforge import crossings as X

FULL = os.environ.get("WA_FULL") == "1"


class Whole(unittest.TestCase):
    def test_same_answers(self):
        bad, n = W.answers(30000, 6)
        print("\ncounts:", n)
        self.assertEqual(bad, [])

    def test_the_judge(self):
        bad, n = W.judged(31000, 8)
        print("\ncounts:", n)
        self.assertEqual(bad, [])
        self.assertGreater(n["conflict"], 50)

    def test_one_fact(self):
        bad, n = W.facts(32000, 12)
        print("\ncounts:", n)
        self.assertEqual(bad, [])
        self.assertGreater(n["told"], 200)

    def test_nearest_and_where(self):
        import itertools
        pairs = none = 0
        for seed in range(2000 if FULL else 300):
            rng = random.Random("wa4-%d" % seed)
            part, doms, hard, soft = C.random_part(rng)
            v = rng.randrange(part.n)
            lit, near = (v, rng.choice(doms[v]), rng.random() < .5), {t: rng.choice(d) for t, d in enumerate(doms)}
            free = frozenset(t for t in range(part.n) if rng.random() < .2)

            def holds(c, e):
                return any((e[u] == x) == so for u, x, so in c)
            ways = [(len({k for k, c in soft if not holds(c, e)}), sum(e[t] != near[t] for t in near if t not in free), e)
                    for e in itertools.product(*doms) if all(holds(c, e) for c in hard) and holds((lit,), e)]
            got, rows = X.nearest(part, lit, near, 10 ** 6, free), X.where(part, lit, 10 ** 6)
            if not ways:
                self.assertIsNone(got, seed)
                self.assertIsNone(rows, seed)
                none += 1
                continue
            e = tuple(got[1][t] for t in range(part.n))
            least = min(w[:2] for w in ways)
            self.assertIn((got[0], sum(e[t] != near[t] for t in near if t not in free), e), ways, seed)
            self.assertEqual((got[0], sum(e[t] != near[t] for t in near if t not in free)), least, seed)
            for t, d in enumerate(doms):
                for k, x in enumerate(d):
                    self.assertEqual(min(rows[t][k], X.NEVER), min([w[0] for w in ways if w[2][t] == x] or [X.NEVER]), seed)
            pairs += 1
        print("\ncounts: %d nearest ways, the least there is; %d with none" % (pairs, none))
        self.assertGreater(pairs, 200)


if __name__ == "__main__":
    unittest.main()
