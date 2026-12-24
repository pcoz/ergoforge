# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Amounts, dates and limits: one limit against the oracle, a finder that lies, the grounds an answer names, days, the
pin, the stored form, and the package not read without need. Limits that share amounts and the amounts an open answer
asks for are checked on a small count of pieces. AM_FULL=1 sets the full counts."""
import datetime
import json
import os
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as F

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import amounts_together as G             # noqa: E402
import amounts_missing as M              # noqa: E402
import oracle_amounts as O                # noqa: E402
import ergoforge as E                # noqa: E402
from ergoforge import amounts as A   # noqa: E402
from ergoforge import stored         # noqa: E402

FULL = os.environ.get("AM_FULL") == "1"
GRAMS = {"kg": F(1000), "g": F(1), "pound": F(1)}


def fig(q):
    n = abs(q.numerator) * 1000 // q.denominator
    return ("-" if q < 0 else "") + "%d.%03d" % divmod(n, 1000)


class OneLimit(unittest.TestCase):
    def test_one_limit(self):
        r, n, on, bad = random.Random("am1"), 20000 if FULL else 2000, 0, []
        for i in range(n):
            like = r.random() < .5
            ua, ub, uk = ("pound",) * 3 if like else [r.choice(("kg", "g")) for _ in range(3)]
            p = E.Piece.begin("x", "y")
            p.amount("the first", ua)
            p.amount("the second", ub)
            m, two, how = r.choice([1, 1, 2, 3]), r.random() < .5, r.choice(G.HOWS)
            k = F(r.randint(0, 4000), r.choice([1, 10, 1000]))
            p.limit("it is met", "%d * {the first}" % m + (" - {the second}" if two else ""), how, "%s %s" % (fig(k), uk))
            c, vals = E.Case.begin(p, "c"), {}
            s = c.source("s")
            b = F(r.randint(-3000, 3000), r.choice([1, 10, 1000])) if two else F(0)
            edge = (k * GRAMS[uk] + b * GRAMS[ub]) / (m * GRAMS[ua])
            aim = r.random() < .25 and (edge * 1000).denominator == 1
            a = edge if aim else F(r.randint(-3000, 3000), r.choice([1, 10, 1000]))
            on += aim
            for name, u, v, use in (("the first", ua, a, True), ("the second", ub, b, two)):
                if not use or (not aim and r.random() < .1):
                    continue
                w = F(0) if aim or r.random() < .6 else F(r.randint(1, 900), r.choice([1, 100]))
                vals[name] = (v, v + w)
                if w:
                    c.amount(name, between=("%s %s" % (fig(v), u), "%s %s" % (fig(v + w), u)), on=s, held=E.SURE)
                else:
                    c.amount(name, "%s %s" % (fig(v), u), on=s, held=E.SURE)
            got, sets, undone = A.work_out(p.limits(), {g.handle: (g.low, g.high) for g in c.amounts})
            got = got[next(iter(p.limits()))][0] if got else None
            want = None
            if "the first" in vals and (not two or "the second" in vals):
                lo, hi = [m * GRAMS[ua] * vals["the first"][j] - (GRAMS[ub] * vals["the second"][1 - j] if two else 0)
                          - k * GRAMS[uk] for j in (0, 1)]
                t = {E.OVER: (lo > 0, hi <= 0), E.AT_LEAST: (lo >= 0, hi < 0), E.UNDER: (hi < 0, lo >= 0),
                     E.AT_MOST: (hi <= 0, lo > 0), E.EQUAL: (lo == hi == 0, lo > 0 or hi < 0)}[how]
                want = True if t[0] else False if t[1] else None
            if got != want or undone:
                bad.append((i, got, want))
        print("counts:", n, "limits,", on, "exactly on the limit,", len(bad), "wrong")
        self.assertEqual([], bad[:5])
        self.assertGreater(on, n // 10)


class Together(unittest.TestCase):
    def test_limits_that_share_amounts(self):
        self.assertEqual([], G.run(500, 60)[0][:3])

    def test_amounts_an_open_answer_asks_for(self):
        self.assertEqual([], M.run(500, 40)[0][:3])


class WrongSolver(unittest.TestCase):
    """The finder lies, and no wrong answer is given."""

    def test_a_finder_that_lies(self):
        A.maths()
        from certified_maths import servant_lp
        true, seen, total = servant_lp.solve, {}, 0
        r = random.Random("am3")

        def none(M_, b, c):
            return ("infeasible", [F(r.randint(0, 3)) for _ in M_])

        def point(M_, b, c):
            x = [F(r.randint(-9, 9)) for _ in c]
            return ("optimal", x, [F(r.randint(0, 2)) for _ in M_], sum((p * q for p, q in zip(c, x)), F(0)))

        def no_room(M_, b, c):
            got = true(M_, b, c)
            return got if got[0] != "optimal" else ("optimal", list(got[1][:-1]) + [F(0)], got[2], F(0))

        def another(M_, b, c):
            return true(M_, [x + 1 for x in b], c)

        def swapped(M_, b, c):
            got = true(M_, b, c)
            return ("infeasible", got[2]) if got[0] == "optimal" else ("optimal", [F(0)] * len(c), got[1], F(0))
        try:
            for lie, often in [(x, y) for x in (none, point, no_room, another, swapped) for y in (1, .04)]:
                wrong = refused = reached = 0
                for seed in range(700, 700 + (200 if FULL else 25)):
                    servant_lp.solve = true
                    A._CORES.clear()
                    p, case, names, limits, given, facts, always, normally = G.make(seed)
                    rows = O.completions(len(names), limits, given, facts, always, normally)
                    servant_lp.solve = lambda M_, b, c: (lie if r.random() < often else true)(M_, b, c)
                    A._CORES.clear()
                    for t, n in enumerate(names):
                        a = E.Body([p]).ask(E.IsItSo(n), p, case)
                        total += 1
                        if a.outcome == E.NOT_REACHED:
                            refused += 1
                        else:
                            reached += 1
                            wrong += (a.outcome, a.holds) != (O.outcome(rows, t) if rows else ("PIECE_WANTING", None))
                seen[lie.__name__, "always" if often == 1 else "now and then"] = (wrong, refused, reached)
        finally:
            servant_lp.solve = true
            A._CORES.clear()
        print("counts:", total, "questions; for each lie, (wrong, not reached, reached):", seen)
        self.assertEqual(0, sum(w for w, _, _ in seen.values()))
        self.assertTrue(all(x for _, x, _ in seen.values()), "every lie has to be refused at least once")
        self.assertTrue(all(x for (_, how), (_, _, x) in seen.items() if how != "always"),
                        "some answers have to get through, or nothing is judged")


class Grounds(unittest.TestCase):
    def test_grounds_name_the_amounts(self):
        worked = tied = 0
        for seed in range(900, 900 + (600 if FULL else 60)):
            p, case, names, limits, given, facts, always, normally = G.make(seed)
            ls = p.limits()
            full = {g.handle: (g.low, g.high) for g in case.amounts}
            for n in names:
                a = E.Body([p]).ask(E.IsItSo(n), p, case)
                for line in a.grounds:
                    for mid in line.mids:
                        m = a.system.by_id[mid]
                        if m.kind not in ("worked out", "arithmetic"):
                            continue
                        text = a.say()
                        for g in m.obj.used:
                            self.assertIn(p.amount_of(g.handle).phrase, text)
                            less = {h: v for h, v in full.items() if h != g.handle}
                            if m.kind == "worked out":
                                worked += 1
                                self.assertNotIn(m.obj.lits[0].h, A.work_out(ls, less)[0])
                            else:
                                tied += 1
                                only = {x.handle: full[x.handle] for x in m.obj.used if x is not g}
                                self.assertTrue(A._bring_about([(l.h, l.pos) for l in m.obj.lits], ls, only))
                        self.assertEqual(m.firm, E.least_firm([g.held for g in m.obj.used] or [E.SURE]))
                        self.assertIn("worked out, from" if m.kind == "worked out" else "by the arithmetic", text)
        print("counts:", worked, "amounts under worked-out facts,", tied, "under limits tied together")
        self.assertGreater(worked, 20)
        self.assertGreater(tied, 5)


class Dates(unittest.TestCase):
    def piece(self):
        p = E.Piece.begin("a tenancy", "the agent")
        p.date("the day it began")
        p.date("the day it ended")
        return p

    def test_days(self):
        """Against a count made one day at a time by the rules of the calendar, with nothing of datetime."""
        day, when, n = (1895, 1, 1), {}, 0
        while day[0] < 2105:
            when["%04d-%02d-%02d" % day] = n
            y, m, d = day
            leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
            last = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
            day = (y, m, d + 1) if d < last else (y, m + 1, 1) if m < 12 else (y + 1, 1, 1)
            n += 1
        r, keys = random.Random("am6"), sorted(when)
        near = [k for k in keys if k[5:] in ("02-28", "02-29", "03-01", "12-31", "01-01")]
        for _ in range(5000):
            a, b = r.choice(r.choice((keys, near))), r.choice(r.choice((keys, near)))
            self.assertEqual(when[b] - when[a], A.read_date(b) - A.read_date(a), (a, b))
            self.assertEqual(a, A.show_date(A.read_date(a)))

    def test_limit_and_refusals(self):
        p = self.piece()
        p.limit("it ran 730 days or more", "{the day it ended} - {the day it began}", E.AT_LEAST, "730 days")
        for end, want in (("2025-02-28", False), ("2025-03-01", True)):
            c = E.Case.begin(p, "c")
            s = c.source("the agreement")
            c.amount("the day it began", "2023-03-02", on=s, held=E.SURE)
            c.amount("the day it ended", end, on=s, held=E.SURE)
            got = A.work_out(p.limits(), {g.handle: (g.low, g.high) for g in c.amounts})[0]
            self.assertEqual([want], [v for v, _ in got.values()])
        for unit in ("2 years", "1 year", "24 months", "1 month"):
            with self.assertRaisesRegex(ValueError, "calendar"):
                p.limit("long enough", "{the day it ended} - {the day it began}", E.AT_LEAST, unit)
        for left, right in (("{the day it ended} + {the day it began}", "3 days"), ("{the day it ended}", "3 days"),
                            ("{the day it ended} - {the day it began}", "3"),
                            ("{the day it ended} - {the day it began}", "3 pound")):
            with self.assertRaises(ValueError):
                p.limit("odd", left, E.AT_LEAST, right)
        c = E.Case.begin(p, "c")
        s = c.source("s")
        for v in ("2023-02-29", "1900-02-29", "2024-13-01", "01/02/2024", "2024-1-5", 20240101, 5.0):
            with self.assertRaises(ValueError):
                c.amount("the day it began", v, on=s, held=E.SURE)
        c.amount("the day it began", datetime.date(2024, 2, 29), on=s, held=E.SURE)


class Refusals(unittest.TestCase):
    def test_said_plainly(self):
        p = E.Piece.begin("x", "y")
        src = p.source("s")
        p.amount("the claim", "pound")
        p.amount("the weight", "kg")
        p.limit("it is over 5", "{the claim}", E.OVER, "5 pound")
        for left, right, err in (("{the claim}", "5 kg", ValueError), ("{the claim}", "5", ValueError),
                                 ("{the claim} + {the weight}", "5 pound", ValueError), ("{the rent}", "5 pound", KeyError),
                                 ("5 pound", "6 pound", ValueError), ("{the claim} * {the claim}", "5 pound", ValueError),
                                 ("{the claim} {the claim}", "5 pound", ValueError), ("{the claim}", "5,00 pound", ValueError)):
            with self.assertRaises(err, msg=(left, right)):
                p.limit("odd", left, E.OVER, right)
        self.assertIsNone(p.find("odd"), "a refused limit leaves nothing behind")
        with self.assertRaises(ValueError):
            p.state(kind=E.SUFFICIENT_FOR, holds=E.ALWAYS, on=src, held=E.SURE, this="the claim", that="it is paid")
        c = E.Case.begin(p, "c")
        s = c.source("s")
        with self.assertRaises(TypeError):
            c.amount("the claim", 5200.0, on=s, held=E.SURE)
        for v in ("5200", "5200 kg", "about 5200 pound", "5,20 pound"):
            with self.assertRaises(ValueError):
                c.amount("the claim", v, on=s, held=E.SURE)
        with self.assertRaises(ValueError):
            c.amount("the claim", between=("6 pound", "5 pound"), on=s, held=E.SURE)
        with self.assertRaises(E.Incomplete):
            c.amount("the claim", "6 pound")
        self.assertEqual((), c.amounts)
        c.amount("the claim", "6 pound", on=s, held=E.SURE)
        with self.assertRaises(ValueError):
            c.amount("the claim", "7 pound", on=s, held=E.SURE)

    def test_given_and_worked_out_disagree(self):
        p = E.Piece.begin("x", "y")
        p.amount("the claim", "pound")
        p.limit("it is over 5", "{the claim}", E.OVER, "5 pound")
        p.confirm("y")
        c = E.Case.begin(p, "c")
        s = c.source("s")
        c.amount("the claim", "4 pound", on=s, held=E.SURE)
        c.given("it is over 5", on=s, held=E.SURE)
        a = E.Body([p]).ask(E.IsItSo("it is over 5"), p, c)
        self.assertEqual(E.PIECE_WANTING, a.outcome)
        self.assertEqual({"p", "w"}, {m[0] for m in a.clashes[0]})


class Pin(unittest.TestCase):
    CODE = ("import sys; sys.path.insert(0, %r)\nimport ergoforge as E\np = E.Piece.begin('x', 'y')\n%s\n"
            "p.confirm('y')\nprint(E.Body([p]).ask(E.IsItSo('it is so'), p).outcome, 'certified_maths' in sys.modules)")
    LIMIT = "p.amount('n')\np.limit('it is so', '{n}', E.OVER, '5')"

    def ask(self, body, home=None):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        env.pop("CERTIFIED_MATHS_HOME", None)
        if home:
            env["CERTIFIED_MATHS_HOME"] = str(home)
        r = subprocess.run([sys.executable, "-B", "-c", self.CODE % (str(HERE.parents[1]), body)], env=env,
                           capture_output=True, text=True, encoding="utf-8")
        return r.stdout.strip(), r.stderr.strip().split("\n")[-1]

    def test_not_read_without_need(self):
        self.assertEqual(("OPEN False", ""), self.ask("p.thing('it is so')"))
        self.assertEqual(("OPEN True", ""), self.ask(self.LIMIT))

    def test_a_pin_that_does_not_hold(self):
        site = pathlib.Path(A.maths().__file__).resolve().parents[1]
        rel = json.loads(A.PIN.read_text(encoding="utf-8"))["release"] + ".json"
        with tempfile.TemporaryDirectory() as tmp:
            def home(name):
                h = pathlib.Path(tmp) / name
                shutil.copytree(site / "certified_maths", h / "certified_maths", ignore=shutil.ignore_patterns("__pycache__"))
                (h / "releases").mkdir()
                shutil.copy(site / "certified_maths_releases" / rel, h / "releases" / rel)
                return h
            self.assertEqual(("OPEN True", ""), self.ask(self.LIMIT, home("true")))
            changed, manifest, short, other = home("changed"), home("manifest"), home("short"), home("other")
            with open(changed / "certified_maths" / "certify.py", "ab") as f:
                f.write(b"\n")
            with open(manifest / "releases" / rel, "ab") as f:
                f.write(b"\n")
            (short / "certified_maths" / "servant_lp.py").unlink()
            (other / "releases" / rel).rename(other / "releases" / "certified-maths-9.9.json")
            for h, words in ((changed, "certify.py"), (manifest, "sha256"), (short, "servant_lp.py"), (other, "is not in"),
                             (pathlib.Path(tmp) / "nowhere", "is not there")):
                out, err = self.ask(self.LIMIT, h)
                self.assertEqual("", out)
                self.assertIn("PinError", err)
                self.assertIn(words, err)
                self.assertEqual(("OPEN False", ""), self.ask("p.thing('it is so')", h), "without a limit it is not needed")


class Stored(unittest.TestCase):
    def test_round_trip(self):
        for seed in range(1200, 1200 + (3000 if FULL else 150)):
            p, case = G.make(seed)[:2]
            t, u = stored.write_piece(p), stored.write_case(case)
            q = stored.read_piece(t)
            d = stored.read_case(u, q)
            self.assertEqual((p, t, u), (q, stored.write_piece(q), stored.write_case(d)))
            self.assertEqual(case.to_data(), d.to_data())
            if seed % 10 == 0:
                for n in p.things[:3]:
                    self.assertEqual(E.Body([p]).ask(E.IsItSo(n.phrase), p, case).say(),
                                     E.Body([q]).ask(E.IsItSo(n.phrase), q, d).say())

    def test_the_same_whatever_the_hash_seed(self):
        code = ("import sys; sys.path[:0] = [%r, %r]\nimport hashlib, amounts_together as G, ergoforge as E\nh = hashlib.sha256()\n"
                "for s in range(40):\n    x = G.make(s)\n    for n in x[2]:\n        a = E.Body([x[0]]).ask(E.WhatWouldSettle(n), x[0], x[1])\n"
                "        h.update((a.say() + repr(a.missing_amounts())).encode())\nprint(h.hexdigest())") % (str(HERE), str(HERE.parents[1]))
        seen = {subprocess.run([sys.executable, "-B", "-c", code], env=dict(os.environ, PYTHONHASHSEED=str(s)),
                               capture_output=True, text=True).stdout for s in range(5)}
        self.assertEqual(1, len(seen))
        self.assertEqual(65, len(seen.pop()))


if __name__ == "__main__":
    unittest.main()
