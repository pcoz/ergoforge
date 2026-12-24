# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Questions near to the one asked, judged by the oracle and never by the code.

Each test takes a piece and case, makes a neighbour of it that differs in one small way, and asks both in one process,
in either order. An answer kept for the one must never be given for the other."""
import pathlib
import random
import sys
import unittest
from fractions import Fraction as F

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import oracle_amounts as O                # noqa: E402
import ergoforge as E                # noqa: E402
from ergoforge import amounts as A   # noqa: E402

HOWS = [E.OVER, E.AT_LEAST, E.UNDER, E.AT_MOST, E.EQUAL]


def said(q):
    n = abs(q.numerator) * 10 ** 6 // q.denominator
    return "%d.%06d" % divmod(n, 10 ** 6)


def figure(q, unit):
    return ("" if q >= 0 else "0 %s - " % unit) + "%s %s" % (said(q), unit)


def build(spec):
    """spec: amounts {name: unit}, limits [(how, {name: figure}, figure)], given {name: (low, high)}, rules, facts."""
    p = E.Piece.begin("near", "nobody")
    src = p.source("s")
    for n, u in spec["amounts"].items():
        p.amount(n, u)
    unit = next(iter(spec["amounts"].values()))
    names = ["limit %d is met" % i for i in range(len(spec["limits"]))] + ["it is paid", "it is told"]
    for n, (how, c, k) in zip(names, spec["limits"]):
        left = "".join((" + " if q > 0 else " - ") + "%s * {%s}" % (said(abs(q)), a) for a, q in c.items())
        p.limit(n, "0 %s%s" % (unit, left), how, figure(k, unit))
    for n in names:
        p.thing(n)
    for x, px, y, py in spec["rules"]:
        p.state(kind=E.SUFFICIENT_FOR, holds=E.ALWAYS, on=src, held=E.SURE, this=names[x] if px else E.Not(names[x]),
                that=names[y] if py else E.Not(names[y])).confirm()
    p.confirm("nobody")
    c = E.Case.begin(p, "c")
    s = c.source("s")
    for n, (lo, hi) in spec["given"].items():
        f = lambda q: ("-" if q < 0 else "") + "%s %s" % (said(q), spec["amounts"][n])
        if lo == hi:
            c.amount(n, f(lo), on=s, held=E.SURE)
        else:
            c.amount(n, between=(f(lo), f(hi)), on=s, held=E.SURE)
    for t, v in spec["facts"]:
        c.given(names[t] if v else E.Not(names[t]), on=s, held=E.SURE)
    return p, c, names


def judge(spec):
    limits = [(how, c, -k) for how, c, k in spec["limits"]]
    rules = [lambda w, r=r: w[r[0]] != r[1] or w[r[2]] == r[3] for r in spec["rules"]]
    n = len(limits) + 2
    rows = O.completions(n, limits, spec["given"], spec["facts"], rules, [])
    return [O.outcome(rows, t) if rows else ("PIECE_WANTING", None) for t in range(n)]


def draw(r):
    names = ["the sum", "the rent"][:r.randint(1, 2)]
    n = r.randint(2, 4)
    spec = {"amounts": {a: "pound" for a in names}, "given": {}, "facts": [], "rules": [], "limits": []}
    for _ in range(n):
        use = r.sample(names, r.randint(1, len(names)))
        spec["limits"].append((r.choice(HOWS), {a: F(r.choice([1, 1, 2, -1])) for a in use}, F(r.randint(-2, 3))))
    for a in names:
        if r.random() < .55:
            lo, hi = sorted((F(r.randint(-3, 3)), F(r.randint(-3, 3))))
            spec["given"][a] = (lo, lo) if r.random() < .4 else (lo, hi)
    for _ in range(r.randint(1, 4)):
        x = r.randrange(n)
        spec["rules"].append((x, r.random() < .7, n + r.randrange(2), r.random() < .7))
    if r.random() < .3:
        spec["facts"].append((r.randrange(n), r.random() < .5))
    return spec


def near(r, spec):
    """(what was changed, the neighbour)."""
    s = {k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in spec.items()}
    i, small = r.randrange(len(s["limits"])), F(1, 10 ** r.randint(1, 6))
    how, c, k = s["limits"][i]
    twin = {E.OVER: E.AT_LEAST, E.AT_LEAST: E.OVER, E.UNDER: E.AT_MOST, E.AT_MOST: E.UNDER, E.EQUAL: E.AT_MOST}
    what = r.choice(["edge", "edge", "figure", "end", "end", "side", "missing", "amount", "fact"])
    if what == "edge":
        s["limits"][i] = (twin[how], c, k)
    elif what == "figure":
        s["limits"][i] = (how, c, k + r.choice([small, -small]))
    elif what == "side":
        s["limits"][i] = (how, {a: -q for a, q in c.items()}, k)
    elif what == "amount" and len(s["amounts"]) == 2 and len(c) == 1:
        (a, q), = c.items()
        s["limits"][i] = (how, {[b for b in s["amounts"] if b != a][0]: q}, k)
    elif what == "end" and s["given"]:
        a = r.choice(sorted(s["given"]))
        lo, hi = s["given"][a]
        s["given"][a] = r.choice([(lo - small, hi), (lo, hi + small), (lo, lo), (hi, hi)])
    elif what == "missing" and s["given"]:
        del s["given"][r.choice(sorted(s["given"]))]
    elif what == "fact":
        s["facts"] = [(i, r.random() < .5)] if not s["facts"] else []
    else:
        return near(r, spec)
    return what, s


class Near(unittest.TestCase):
    COUNT = 1500 if __import__("os").environ.get("AM_FULL") == "1" else 150

    def test_neighbours(self):
        r, moved, asked, bad = random.Random("am10"), {}, 0, []
        for n in range(self.COUNT):
            one = draw(r)
            what, two = near(r, one)
            want = [judge(one), judge(two)]
            moved.setdefault(what, [0, 0])[0] += 1
            moved[what][1] += want[0] != want[1]
            built = [build(one), build(two)]
            for j in (r.sample([0, 1], 2) + [0]):              # either first, and the first once more after the other
                p, c, names = built[j]
                for t, name in enumerate(names):
                    a = E.Body([p]).ask(E.IsItSo(name), p, c)
                    asked += 1
                    if (a.outcome, a.holds) != want[j][t]:
                        bad.append((n, what, j, name, (a.outcome, a.holds), want[j][t]))
        print("counts:", asked, "questions,", len(bad), "wrong; for each change, (made, changing an answer):", moved)
        self.assertEqual([], bad[:4])
        self.assertTrue(all(m > 0 for _, m in moved.values()), "every kind of change has to change some answer")

    def test_one_case_changed_in_place(self):
        """The same case asked, given more, and asked again: nothing kept from before is used."""
        r = random.Random("in place")
        for _ in range(60):
            spec = draw(r)
            spec["given"], spec["facts"] = {}, []
            p, c, names = build(spec)
            s = c.source("s")
            for a in [None] + list(spec["amounts"]):
                if a is not None:
                    v = F(r.randint(-3, 3))
                    spec["given"][a] = (v, v)
                    c.amount(a, "%d pound" % v, on=s, held=E.SURE)
                got = [(x.outcome, x.holds) for x in (E.Body([p]).ask(E.IsItSo(n), p, c) for n in names)]
                self.assertEqual(judge(spec), got)


class Look(unittest.TestCase):
    """Units and words that look alike."""

    def piece(self, unit):
        p = E.Piece.begin("x", "y")
        p.amount("the load", unit)
        return p

    def test_units(self):
        for held, limit, given, want in (("kg", "2 kg", "2000 g", False), ("kg", "2 kg", "2001 g", True),
                                         ("g", "2 kg", "2001 g", True), ("m", "1 km", "1000 m", False),
                                         ("km", "1000 m", "1.001 km", True), ("h", "1 h", "3601 s", True)):
            p = self.piece(held)
            p.limit("too much", "{the load}", E.OVER, limit)
            c = E.Case.begin(p, "c")
            c.amount("the load", given, on=c.source("s"), held=E.SURE)
            got = A.work_out(p.limits(), {g.handle: (g.low, g.high) for g in c.amounts})[0]
            self.assertEqual([want], [v for v, _ in got.values()], (held, limit, given))

    def test_units_refused(self):
        for held, other in (("pound", "pounds"), ("pound", "Pound"), ("kg", "Kg"), ("m", "kg"), ("euro", "pound"),
                            ("kg", "pound"), ("h", "m"), (None, "kg")):
            with self.assertRaises(ValueError, msg=(held, other)):
                self.piece(held).limit("too much", "{the load}", E.OVER, "5 %s" % other)

    def test_figures_refused(self):
        for text in ("1e3 kg", "5. kg", ".5 kg", "5 000 kg", "\u0665 kg", "5\u00a0000 kg", "+5 kg", "--5 kg", "5 kg kg", "NaN kg",
                     "5/2 kg", "0x10 kg", "1,0000 kg", "", "kg"):
            p = self.piece("kg")
            with self.assertRaises((ValueError, TypeError, E.Incomplete), msg=repr(text)):
                p.limit("too much", "{the load}", E.OVER, text)
            c = E.Case.begin(p, "c")
            with self.assertRaises((ValueError, TypeError, E.Incomplete), msg=repr(text)):
                c.amount("the load", text, on=c.source("s"), held=E.SURE)


if __name__ == "__main__":
    unittest.main()
