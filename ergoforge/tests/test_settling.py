# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""What would settle it, worked from evidence: exact on a few pieces, worked only when looked at, with why it
stopped, and the same whatever the hash seed. ST_FULL=1 sets more pieces."""
import os
import re
import subprocess
import sys
import unittest

import settling_common as S
import ergoforge as E
from ergoforge import questions as Q
from ergoforge import settling

FULL = os.environ.get("ST_FULL") == "1"


def counted(fn):
    """(what fn returns, how many times the search was called)."""
    real, calls = settling.search, []

    def search(*a, **k):
        calls.append(1)
        return real(*a, **k)
    settling.search = search
    try:
        return fn(), len(calls)
    finally:
        settling.search = real


class Settling(unittest.TestCase):
    def test_exact_and_refutations_hold(self):
        bad, n = S.run(20000, 60 if FULL else 12, 10)
        print("\ncounts:", n)
        self.assertEqual(bad, [])
        self.assertGreater(n["larger sets"], 100)

    def test_a_value_ruled_out_is_no_evidence(self):
        # a way that gives the thing asked a value the case has ruled out
        for seed in (11642, 11680):
            bad, n = S.run(seed, 1, 20)
            self.assertEqual(bad, [])
            self.assertGreater(n["refutations"], 0)

    def test_only_when_looked_at(self):
        opened = 0
        for seed in range(21000, 21040):
            p, case, _ = S.make(seed)
            body = E.Body([p])
            for t in p.things:
                target = t.phrase if not t.values else E.Is(t.phrase, t.values[0])
                a, calls = counted(lambda: body.ask(E.IsItSo(target), p, case))
                outcome, more = counted(lambda a=a: (a.outcome, a.holds))
                self.assertEqual((calls, more), (0, 0))
                if outcome[0] == E.OPEN:
                    opened += 1
                    first, calls = counted(lambda a=a: a.open)
                    again, more = counted(lambda a=a: a.open)
                    self.assertEqual((calls, more), (1, 0))
                    self.assertIs(first, again)
        print("\ncounts: %d open questions, no search until looked at" % opened)
        self.assertGreater(opened, 50)

    def test_why_it_stopped_is_right(self):
        stopped, at, real = 0, set(), settling.TRIES
        for seed in range(22000, 22000 + (300 if FULL else 40)):
            p, case, _ = S.make(seed)
            for name, system, comp, ids, rows, test, unknown in S.opened(p, case):
                want = set(settling.search(system, comp, ids, test, unknown).sets)
                for most in (1, 2, 4, 8, 16):
                    settling.TRIES = most
                    try:
                        got = settling.search(system, comp, ids, test, unknown)
                    finally:
                        settling.TRIES = real
                    self.assertLessEqual(set(got.sets), want, (seed, name, most))
                    if got.complete:
                        self.assertEqual(set(got.sets), want, (seed, name, most))
                        continue
                    stopped += 1
                    at.add(got.looked_at)
                    self.assertEqual(got.why, "bound")
                    missing = [s for s in want if len(s) <= got.looked_at and s not in got.sets]
                    self.assertEqual(missing, [], (seed, name, most))
        print("\ncounts: %d searches stopped early, having looked at every set of up to %s" % (stopped, sorted(at)))
        self.assertGreater(stopped, 50)
        self.assertGreater(len(at), 1)

    def test_same_bytes(self):
        code = ("import settling_common as S, json, ergoforge as E\n"
                "for seed in range(23000, 23004):\n"
                "    p, case, _ = S.make(seed)\n"
                "    for t in p.things:\n"
                "        a = E.Body([p]).ask(E.WhatWouldSettle(t.phrase), p, case)\n"
                "        print(json.dumps(a.record(), sort_keys=True, default=repr))\n")
        seen = {subprocess.run([sys.executable, "-B", "-c", code], cwd=os.path.dirname(os.path.abspath(__file__)),
                               env=dict(os.environ, PYTHONHASHSEED=str(s), PYTHONIOENCODING="utf-8"),
                               stdout=subprocess.PIPE, check=True).stdout for s in range(5)}
        # a piece's identifier is made afresh in each run; everything else must be the same
        seen = {re.sub(rb"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", b"<identifier>", out) for out in seen}
        self.assertEqual(len(seen), 1)
        self.assertGreater(len(seen.pop()), 1000)


if __name__ == "__main__":
    unittest.main()
