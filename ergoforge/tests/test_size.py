# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Reasoning without listing every completion.

The search gives the answers the listing method gives, and says when it has not reached an answer."""
import json
import os
import re
import random
import subprocess
import sys
import unittest

import ergoforge as I
from ergoforge import reason as R
from ergoforge import search as S
from ergoforge import questions as Q
import generate_size as G
import identity as ID
import named_fixtures as F

HERE = os.path.dirname(os.path.abspath(__file__))


def _fixtures():
    out = []
    p = F.carpet()
    p.confirm(by="the manager")
    out.append(("carpet", p, F.carpet_case(p)))
    p = F.carpet(if_unknown=I.HOLD_BACK)
    p.confirm(by="the manager")
    out.append(("carpet held back", p, F.carpet_case(p, extra=[F.N])))
    p, c, _ = F.tweety()
    out.append(("tweety", p, c))
    out.append(("a or b", F.a_or_b(), None))
    out.append(("x = y", F.x_equals_y(), None))
    out.append(("x = y, bringing", F.x_equals_y(True), None))
    p, c = F.twice(["s3"])
    out.append(("twice", p, c))
    out.append(("accounts", F.accounts(), None))
    return out


class SameAsTheListing(unittest.TestCase):
    def test_named_fixtures_every_form(self):
        n = 0
        for name, p, c in _fixtures():
            body = I.Body([p])
            qs = ID.questions(p, random.Random(1))
            diffs = ID.compare(body, qs, p, c)
            n += len(qs)
            self.assertEqual([], [(q.form, repr(getattr(q, "target", None)), x, y) for q, x, y in diffs], name)
            ok, out = ID.compare_learning(p, c, random.Random(2))
            self.assertTrue(ok, name)
            ok, out = ID.compare_readback(p, c)
            self.assertTrue(ok, name)
        print("\ncounts: %d questions on the named fixtures, identical" % n)

    def test_source_case_across(self):
        A, ca, B, J = F.source_case()
        body = I.Body([A, B], [J])
        for stand, case in ((A, [ca]), (B, [ca])):
            qs = [q for q in ID.questions(stand, None, whatif=False, accounts=False)]
            diffs = ID.compare(body, qs, stand, case, across=True)
            self.assertEqual([], [(q.form, x, y) for q, x, y in diffs])

    def test_generated_small(self):
        n = 0
        for seed in range(1000, 1012):
            rng = random.Random(seed)
            p = G.small(rng, n_things=(3, 6), n_statements=(2, 7))
            c = G.small_case(rng, p)
            qs = ID.questions(p, rng)
            diffs = ID.compare(I.Body([p]), qs, p, c)
            n += len(qs)
            self.assertEqual([], [(q.form, repr(getattr(q, "target", None)), x, y) for q, x, y in diffs], seed)
        print("\ncounts: %d questions on 12 pieces, identical" % n)

    def test_pairs_across(self):
        import generate as GG
        rng = random.Random(28)
        for _ in range(12):
            A = GG.piece(rng, "a", n_things=3, n_statements=(2, 4), name="piece A")
            B = GG.piece(rng, "b", n_things=3, n_statements=(2, 4), name="piece B")
            J = GG.joint(rng, A, B)
            ca, cb = GG.case(rng, A, (0, 1)), GG.case(rng, B, (0, 1))
            body = I.Body([A, B], [J])
            for stand in (A, B):
                qs = []
                for t in stand.things:
                    qs += [I.IsItSo(t.phrase), I.Why(t.phrase), I.WhatWouldSettle(t.phrase), I.CouldItBe(t.phrase)]
                diffs = ID.compare(body, qs, stand, [ca, cb], across=True)
                self.assertEqual([], [(q.form, x, y) for q, x, y in diffs])


class Honesty(unittest.TestCase):
    def test_low_bound_never_a_wrong_answer(self):
        seen = {"reached": 0, "not reached": 0}
        for seed in range(2000, 2008):
            rng = random.Random(seed)
            p = G.small(rng, n_things=(4, 7), n_statements=(3, 8))
            c = G.small_case(rng, p)
            body = I.Body([p])
            qs = ID.questions(p, rng)
            full = [ID._dump(ID.answer(body, q, p, c, False, "search")) for q in qs]
            old = S.STEP_LIMIT
            try:
                for bound in (1, 3, 20):
                    S.STEP_LIMIT = bound
                    for q, f in zip(qs, full):
                        rec = ID.answer(body, q, p, c, False, "search")
                        if rec.get("outcome") == I.NOT_REACHED and json.loads(f).get("outcome") != I.NOT_REACHED:
                            seen["not reached"] += 1
                            _check_sentence(self, p, rec)
                            continue
                        seen["reached"] += 1
                        self.assertEqual(f, ID._dump(rec), (seed, bound, q.form))
            finally:
                S.STEP_LIMIT = old
        self.assertGreater(seen["not reached"], 0)
        print("\ncounts: %s" % seen)

    def test_padded_to_two_hundred(self):
        rng = random.Random(4)
        done = 0
        while done < 2:
            core = G.small(rng, n_things=(4, 6), n_statements=(3, 6), listed=0.0)
            cc = G.small_case(rng, core, (0, 2))
            body0 = I.Body([core])
            if any(ID.answer(body0, I.IsItSo(t.phrase), core, cc, False, "listing")["outcome"]
                   in (I.PIECE_WANTING, I.CONTRADICTION) for t in core.things):
                continue
            exc = {e.h for st in core.statements for e, _ in st.exceptions}
            big, padding = _padded(core, 200, exc)
            cb = I.Case.begin(big, about="the same case")
            src = cb.source("observed")
            for prt in cc.particulars:
                th = core.thing_of(prt.lit.h)
                cb.given(th.phrase if prt.lit.pos else I.Not(th.phrase), on=[src], held=prt.held)
            body = I.Body([big])
            self.assertEqual(len(big.things), 200)
            want = {}
            for t in core.things:
                a0 = ID.answer(body0, I.IsItSo(t.phrase), core, cc, False, "listing")
                want[t.phrase] = (a0["outcome"], a0["holds"])
            # the outcome and qualification of every thing of the large piece, by the search (conclusions)
            got = {big.thing_of(l.h).phrase: oc for l, oc in Q.conclusions(big, cb).items()}
            for t in core.things:
                self.assertEqual(got[t.phrase], want[t.phrase], t.phrase)
                if t.handle in exc:
                    continue      # asked of the copy, a presumption about the thing itself is not withheld
                self.assertEqual(got["copy of " + t.phrase], want[t.phrase], "copy of " + t.phrase)
            for x, trio in padding:
                follows = want[x][0] == I.FOLLOWS
                for y in trio:
                    self.assertEqual(got[y], (I.FOLLOWS, I.NORMALLY) if follows else (I.OPEN, None), y)
            done += 1

    def test_chain_of_two_hundred(self):
        # worked out by hand
        p, c = G.chain(200, presumed_at=101)
        a = I.Body([p]).ask(I.Why("c200"), standing_in=p, case=c)
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual(len(a.grounds), 1)
        self.assertEqual(len(a.grounds[0].mids), 200)
        self.assertTrue(a.lines_complete)
        want = {((0, "c%d" % i), False) for i in range(3, 200)} | {((0, "link-broken"), True)}
        self.assertEqual(set(a.overturned_by), want)
        self.assertEqual(len(a.presumed), 1)


def _padded(core, n_total, exc):
    p = I.Piece.begin(about="%s, padded" % core.about, by="generated")
    src = p.source("the core")
    pad = p.source("padding")
    for t in core.things:
        p.thing(t.phrase, values=t.values)
    for st in core.statements:
        a = st._args()
        a["on"] = [p.source(core.source_phrase(k)) for k in a["on"]]
        p.state(**a).confirm()
    for t in core.things:
        p.state(this=t.phrase, that="copy of " + t.phrase, kind=I.DEFINED_AS, holds=I.ALWAYS, on=[src],
                held=I.SURE).confirm()
    xs = [t.phrase for t in core.things if t.handle not in exc]
    padding, k = [], 0
    while len(p.things) + 3 <= n_total:
        k += 1
        x = xs[k % len(xs)]
        a_, b_, c_ = "fresh %da" % k, "fresh %db" % k, "fresh %dc" % k
        p.state(when=x, then=a_, kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[pad], held=I.SURE).confirm()
        p.state(when=a_, then=b_, kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[pad], held=I.SURE).confirm()
        p.state(when=b_, then=c_, kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[pad], held=I.SURE).confirm()
        padding.append((x, (a_, b_, c_)))
    while len(p.things) < n_total:
        k += 1
        p.state(when=xs[0], then="fresh %d" % k, kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[pad],
                held=I.SURE).confirm()
        padding.append((xs[0], ("fresh %d" % k,)))
    p.confirm(by="generated")
    return p, padding


INTERNAL = ("Unreached", "StepLimit", "Traceback", "('s',", "('p',", "('o',", "('j',", "(0, '", "Lit(", "None",
            "completions)", "Error")


def _check_sentence(tc, piece, rec):
    text = rec["sentences"]
    for x in INTERNAL:
        tc.assertNotIn(x, text)
    for t in piece.things:
        if len(t.handle) > 3:
            tc.assertNotIn(" %s " % t.handle, " %s " % text.replace(".", " ").replace(",", " "))
    tc.assertIn(R.not_reached_sentence(0).split("  ")[0], text)


if __name__ == "__main__":
    unittest.main()
