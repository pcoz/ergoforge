# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The stored form round-trips exactly. The same piece and question give the same words."""
import os
import random
import subprocess
import sys
import tempfile
import unittest

import ergoforge as I
from ergoforge import stored
import named_fixtures as F
import generate as G

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def fixtures():
    out = []
    p = F.carpet()
    out.append(("carpet unconfirmed", p, F.carpet_case(p, [F.D]), None))
    p = F.carpet()
    p.confirm(by="the practitioner", case=F.carpet_case(p))
    out.append(("carpet confirmed", p, F.carpet_case(p), None))
    p = F.carpet(I.HOLD_BACK)
    out.append(("carpet held back", p, None, None))
    p, c, _ = F.tweety()
    out.append(("tweety", p, c, None))
    out.append(("a or b", F.a_or_b(), None, None))
    out.append(("x y", F.x_equals_y(True), None, None))
    p, c = F.twice(["s1", "another"])
    out.append(("twice", p, c, None))
    A, ca, B, J = F.source_case()
    out.append(("source A", A, ca, None))
    out.append(("source B", B, None, J))
    out.append(("accounts", F.accounts(), None, None))
    q = I.Piece.begin(about='odd "quoted" words, commas, and = signs', by="someone\nwith a new line")
    q.complete("the items on the check-out report")
    q.thing("the state, as said", values=["open, really", 'closed "for good"'])
    q.state(when=I.Is("the state, as said", 'closed "for good"'), then=I.Not("not paid"), kind=I.FOLLOWS_FROM,
            holds=I.POSSIBLY, on=[q.source("a, b")], held=I.UNSURE, except_when=[I.Not("x"), "y"],
            if_unknown=[I.HOLD_BACK, I.TAKE_AS_NOT], said='he said "so"').confirm()
    q.same("the state as said", as_="the state, as said")
    q.state(this="the work", kind=I.MUST_OR_MAY, holds=I.ALWAYS, on=["a, b"], held=I.SURE)
    q.not_understood("none of these: été — and so on")
    cq = I.Case.begin(q, about="odd case")
    cq.given(I.Not(I.Is("the state, as said", "open, really")), on=[cq.source("r")], held=I.FAIRLY_SURE, said="x")
    cq.given("something no notion covers", on=["r"], held=I.UNSURE)
    out.append(("odd", q, cq, None))
    rng = random.Random(11)
    for n in range(30):
        a = G.piece(rng, "a", n_things=4)
        b = G.piece(rng, "b", n_things=3)
        out.append(("generated %d" % n, a, G.case(rng, a), G.joint(rng, a, b, conditional=0.5, bringing=0.5)))
    return out


class Stored(unittest.TestCase):
    def test_round_trip(self):
        n = 0
        for name, p, c, j in fixtures():
            text = stored.write_piece(p)
            p2 = stored.read_piece(text)
            self.assertEqual(p2.to_data(), p.to_data(), name)
            self.assertEqual(stored.write_piece(p2), text, name)
            if c is not None:
                t = stored.write_case(c)
                c2 = stored.read_case(t, p2)
                self.assertEqual(c2.to_data(), c.to_data(), name)
                self.assertEqual(stored.write_case(c2), t, name)
            if j is not None:
                t = stored.write_joint(j)
                j2 = stored.read_joint(t, j.piece_a, j.piece_b)
                self.assertEqual(j2.to_data(), j.to_data(), name)
                self.assertEqual(stored.write_joint(j2), t, name)
            n += 1
        self.assertGreaterEqual(n, 40)

    def test_files_and_answers(self):
        p = F.carpet()
        p.confirm(by="the practitioner")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "manager.piece")
            p.save(path)
            p2 = I.Piece.read(path)
            self.assertEqual(p2, p)
            c = F.carpet_case(p)
            cp = os.path.join(d, "case.case")
            c.save(cp)
            c2 = I.Case.read(cp, p2)
            a1 = I.Body([p]).ask(I.IsItSo(F.S), standing_in=p, case=c).say()
            a2 = I.Body([p2]).ask(I.IsItSo(F.S), standing_in=p2, case=c2).say()
            self.assertEqual(a1, a2)

    def test_readable(self):
        text = stored.write_piece(F.carpet())
        self.assertIn('thing carpet-worn: "the carpet is worn"', text)
        self.assertIn("statement 2: follows from", text)
        self.assertIn("  except when: carpet-already-near; if unknown: take as not", text)


SCRIPT = r'''
import sys
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
import ergoforge as I
import named_fixtures as F
out = []
p = F.carpet(); out.append(p.say(F.carpet_case(p))); out.append(p.statements[1].say()); out.append(p.statements[1].means())
p.confirm(by="x"); b = I.Body([p])
for extra in ([], [F.D], [F.F, F.D]):
    out.append(b.ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p, extra)).say())
out.append(b.ask(I.WhatWouldSettle(F.K), standing_in=p, case=F.carpet_case(p)).say())
out.append(b.ask(I.Why(F.S, so=False), standing_in=p, case=F.carpet_case(p)).say())
out.append(b.ask(I.CouldItBe(F.D), standing_in=p, case=F.carpet_case(p)).say())
out.append(b.ask(I.WhatIf(F.K, about=F.F), standing_in=p, case=F.carpet_case(p)).say())
A, ca, B, J = F.source_case(); body = I.Body([A, B], [J])
out.append(body.ask(I.IsItSo("b"), standing_in=B, case=[ca], across=True).say())
out.append(J.say()); out.append(body.audit([ca]).say())
sys.stdout.buffer.write("\n####\n".join(out).encode("utf-8"))
'''


class Determinism(unittest.TestCase):
    def test_same_words(self):
        runs = []
        for seed in ("0", "1", "12345"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            r = subprocess.run([sys.executable, "-B", "-c", SCRIPT, ROOT, HERE], capture_output=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            runs.append(r.stdout)
        self.assertEqual(runs[0], runs[1])
        self.assertEqual(runs[0], runs[2])
        self.assertGreater(len(runs[0]), 2000)
        p = F.carpet()
        p.confirm(by="x")
        b = I.Body([p])
        x = [b.ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p)).say() for _ in range(3)]
        self.assertEqual(len(set(x)), 1)

    def test_no_symbols_or_structures(self):
        p = F.carpet()
        text = p.say(F.carpet_case(p))
        p.confirm(by="x")
        b = I.Body([p])
        for extra in ([], [F.D], [F.F, F.D]):
            text += b.ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p, extra)).say()
        for bad in ("{", "}", "[", "]", "=>", "->", "&&", "||", "True", "False", "Lit(", "frozenset", "s1", "c1", "carpet-"):
            self.assertNotIn(bad, text, bad)


if __name__ == "__main__":
    unittest.main()
