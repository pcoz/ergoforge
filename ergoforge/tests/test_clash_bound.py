# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The search for statements that cannot stand together stops at
a stated bound, says so, and keeps what it found."""
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, ROOT]

import ergoforge as I                                   # noqa: E402
from ergoforge import reason as R                       # noqa: E402

SOUND = 3


def piece(k, normal=False):
    """Many statements held always, several of them contradicting others: for each of k rules a true form ("x is so
    exactly when y is") and a wrong form ("x is so exactly when y is not"), each joined to one thing that all share, and
    a few sound statements beside them. With `normal`, one more statement held normally."""
    p = I.Piece.begin(about="true and wrong forms of the same rules", by="generated")
    s = p.source("the rules as drafted")
    for i in range(k):
        p.state(kind=I.DEFINED_AS, this="x%d" % i, that="y%d" % i, holds=I.ALWAYS, held=I.SURE, on=[s]).confirm()
        p.state(kind=I.DEFINED_AS, this="x%d" % i, that=I.Not("y%d" % i), holds=I.ALWAYS, held=I.SURE,
                on=[s]).confirm()
        p.state(kind=I.FOLLOWS_FROM, when="x%d" % i, then="the claim is reviewed", holds=I.ALWAYS, held=I.SURE,
                on=[s]).confirm()
    for i in range(SOUND):
        p.state(kind=I.FOLLOWS_FROM, when="z%d" % i, then="z%d" % (i + 1), holds=I.ALWAYS, held=I.SURE,
                on=[s]).confirm()
    if normal:
        p.state(kind=I.FOLLOWS_FROM, when="the claim is reviewed", then="z0", holds=I.NORMALLY, held=I.SURE,
                on=[s]).confirm()
    return p


class Bounded(unittest.TestCase):
    def setUp(self):
        self.old = R.CLASH_STEP_LIMIT

    def tearDown(self):
        R.CLASH_STEP_LIMIT = self.old

    def smallest(self, p, sets):
        system = R.System([p], {0: None}, [])
        system.body = None
        for comp, ids in system.components():
            for s in sets:
                if s <= ids:
                    self.assertFalse(system.space(comp, s), s)
                    for m in s:
                        self.assertTrue(system.space(comp, s - {m}), (s, m))

    def test_check_confirm_audit_ask_stop_and_say_so(self):
        R.CLASH_STEP_LIMIT = 300
        p = piece(12)
        notes = p.check().items
        clashes = [n for n in notes if n.kind == "clash"]
        unfinished = [n for n in notes if n.kind == "clashes not finished"]
        self.assertEqual(len(unfinished), 1)
        self.assertGreater(len(clashes), 0)
        self.assertLess(len(clashes), 12)
        self.assertIn("I stopped before I had found every set of statements that cannot all stand together among "
                      "statements %s and 36: the search reached its limit of 300 steps.  These statements cannot all "
                      "stand together, so at least one set of them clashes; I found %d of those sets (listed above)" % (
                      ", ".join(map(str, range(1, 36))), len(clashes)), unfinished[0].text)
        self.assertIn("and there may be more.  This is not a finding that the rest can stand: the piece is not "
                      "confirmed as free of clashes.  The limit is set by ERGOFORGE_CLASH_STEPS.", unfinished[0].text)
        system = R.System([p], {0: None}, [])
        system.body = None
        for comp, ids in system.components():
            if not system.space(comp, ids):
                strict = [i for i in ids if system.by_id[i].strict is not None]
                sets, complete = R.clash_search(system, comp, strict)
                self.assertFalse(complete)
                self.assertEqual(len(sets), len(clashes))
                self.smallest(p, sets)
        p.confirm(by="the drafter")
        self.assertIn(unfinished[0].text, p.shown_at_confirmation)
        audit = I.Body([p]).audit()
        self.assertEqual(sum(k == "not finished" for k, _ in audit.items), 1)
        a = I.Body([p]).ask(I.IsItSo("the claim is reviewed"), standing_in=p)
        self.assertEqual(a.outcome, I.PIECE_WANTING)
        self.assertFalse(a.record()["clashes_complete"])
        self.assertIn("  I stopped before finding every set that cannot stand: the search reached its limit of 300 "
                      "steps.  There may be others.", a.say())

    def test_nothing_found_is_not_no_clash(self):
        R.CLASH_STEP_LIMIT = 1
        p = piece(6).confirm(by="the drafter")
        a = I.Body([p]).ask(I.IsItSo("the claim is reviewed"), standing_in=p)
        self.assertEqual(a.outcome, I.PIECE_WANTING)
        self.assertEqual(a.clashes, [])
        self.assertFalse(a.clashes_complete)
        self.assertIn("I found none of those sets", p.check().say())

    def test_finished_within_the_bound(self):
        """With the default bound a piece of the same generator, small enough, finishes, with every clash."""
        p = piece(5, normal=True)
        system = R.System([p], {0: None}, [])
        system.body = None
        for comp, ids in system.components():
            if not system.space(comp, ids):
                strict = [i for i in ids if system.by_id[i].strict is not None]
                sets, complete = R.clash_search(system, comp, strict)
                self.assertTrue(complete)
                R.CLASH_STEP_LIMIT = 10 ** 12
                self.assertEqual(sets, R.clash_search(system, comp, strict)[0])
                self.assertEqual(len(sets), 5)
                self.smallest(p, sets)
        self.assertNotIn("clashes not finished", p.check().kinds())

    def test_default_bound_returns(self):
        """With the default bound, a piece whose search would take far longer returns, and says it stopped."""
        p = piece(16)
        t = time.time()
        notes = p.check()
        took = time.time() - t
        print("\ncounts: 16 rules in both forms, the default bound of %s steps: %.1f s, %d clashes found" % (
            "{:,}".format(R.CLASH_STEP_LIMIT), took, notes.kinds().count("clash")))
        self.assertIn("clashes not finished", notes.kinds())


class Setting(unittest.TestCase):
    """The setting that gives the bound."""

    def run_with(self, value):
        env = dict(os.environ, ERGOFORGE_CLASH_STEPS=value, PYTHONPATH=ROOT)
        return subprocess.run([sys.executable, "-B", "-c", "from ergoforge import reason as R; print(R.CLASH_STEP_LIMIT)"],
                              env=env, capture_output=True, text=True, cwd=ROOT)

    def test_set(self):
        self.assertEqual(self.run_with("500").stdout.strip(), "500")

    def test_refused(self):
        for bad in ("0", "-3", "many"):
            got = self.run_with(bad)
            self.assertNotEqual(got.returncode, 0, bad)
            self.assertIn("ERGOFORGE_CLASH_STEPS is a whole number of steps, one or more, not %r." % bad, got.stderr)


if __name__ == "__main__":
    unittest.main()
