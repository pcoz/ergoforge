# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Amounts worked out from other amounts.

The oracle shares no code and no assumption with the library. Every definition is an equality and every amount
the case gives is a pair of bounds, and all of them are held at once, whether or not a defined amount is also given.
Amounts are eliminated one at a time (Fourier and Motzkin's elimination, on fractions): an equality is used to put an
amount out of every other row; otherwise each bound from above is paired with each bound from below. What is left on
the amount a limit is on is the exact least and greatest figure it can take, or none where it is not bounded, and the
limit is decided from those. Where nothing is left that can hold, the case cannot stand with the piece.

What it does not share with the library: the library works out with `certified-maths` (its finder, and its core
checking the evidence), an exact step that folds bounds on one amount, and the rows of a limit as written; the oracle
uses none of these, eliminates instead of solving, and decides each limit from the bounds of one amount. Where the
amounts cannot all hold, then, as for any clash of a piece and its case, every question of the case is answered that the
piece is wanting.
"""
import os
import random
import tempfile
import unittest
from fractions import Fraction

import ergoforge as ef

PIECES = 300
CASES = 4
GAP_CASES = 400
HOWS = [ef.OVER, ef.AT_LEAST, ef.UNDER, ef.AT_MOST, ef.EQUAL]


# ---------------------------------------------------------------- the oracle

def _interval(terms, const, value):
    """[low, high] of const + sum(q * x) with x in value(x) = (low, high), or None where an x is not known."""
    lo = hi = const
    for x, q in terms.items():
        r = value(x)
        if r is None:
            return None
        a, b = q * r[0], q * r[1]
        lo, hi = lo + min(a, b), hi + max(a, b)
    return lo, hi


def _expand(name, defs, given):
    """The amount `name` as ({leaf: coefficient}, constant), replacing every defined amount not given."""
    if name in given or name not in defs:
        return {name: Fraction(1)}, Fraction(0)
    terms, const = {}, defs[name][1]
    for x, q in defs[name][0].items():
        t, k = _expand(x, defs, given)
        for y, r in t.items():
            terms[y] = terms.get(y, Fraction(0)) + q * r
        const += q * k
    return {y: r for y, r in terms.items() if r != 0}, const


def _compare(lo, hi, how, f):
    """True, False or None: whether every figure from lo to hi is `how` f, none is, or some are and some are not. An
    end that is None is not bounded."""
    so = {ef.OVER: lo is not None and lo > f, ef.AT_LEAST: lo is not None and lo >= f,
          ef.UNDER: hi is not None and hi < f, ef.AT_MOST: hi is not None and hi <= f,
          ef.EQUAL: lo is not None and lo == hi == f}[how]
    never = {ef.OVER: hi is not None and hi <= f, ef.AT_LEAST: hi is not None and hi < f,
             ef.UNDER: lo is not None and lo >= f, ef.AT_MOST: lo is not None and lo > f,
             ef.EQUAL: (lo is not None and lo > f) or (hi is not None and hi < f)}[how]
    return True if so else False if never else None


# rows: ({name: figure}, figure, "<=" or "="), read as: sum + figure (op) 0

def _norm(c, k, op):
    """The row scaled so that its first figure is 1 or -1 (an equality: 1), for finding the same row twice."""
    first = next(q for _, q in sorted(c.items()))
    s = abs(first) if op == "<=" else first
    return tuple(sorted((n, q / s) for n, q in c.items())), k / s


def _tidy(rows):
    """None where a row with no amounts cannot hold; else the rows, each kept once, the tightest of each kind."""
    best, eq = {}, {}
    for c, k, op in rows:
        c = {n: q for n, q in c.items() if q != 0}
        if not c:
            if (op == "<=" and k > 0) or (op == "=" and k != 0):
                return None
            continue
        key, kk = _norm(c, k, op)
        if op == "=":
            if key in eq and eq[key] != kk:
                return None
            eq[key] = kk
        elif key not in best or kk > best[key]:
            best[key] = kk
    return ([(dict(key), kk, "=") for key, kk in eq.items()] + [(dict(key), kk, "<=") for key, kk in best.items()])


def _eliminate(rows, name):
    """The rows with `name` put out of them, keeping exactly the figures of the other amounts that can hold."""
    with_eq = [r for r in rows if r[2] == "=" and r[0].get(name, 0) != 0]
    if with_eq:
        c0, k0, _ = with_eq[0]
        q0 = c0[name]
        out = []
        for c, k, op in rows:
            if c is c0:
                continue
            q = c.get(name, 0)
            if q == 0:
                out.append((c, k, op))
                continue
            nc = dict(c)
            for n, v in c0.items():
                nc[n] = nc.get(n, Fraction(0)) - q / q0 * v
            nc.pop(name, None)
            out.append((nc, k - q / q0 * k0, op))
        return out
    up = [r for r in rows if r[0].get(name, 0) > 0]
    down = [r for r in rows if r[0].get(name, 0) < 0]
    out = [r for r in rows if r[0].get(name, 0) == 0]
    for cu, ku, _ in up:
        for cd, kd, _ in down:
            a, b = cu[name], -cd[name]
            nc = {}
            for n in set(cu) | set(cd):
                if n != name:
                    nc[n] = b * cu.get(n, Fraction(0)) + a * cd.get(n, Fraction(0))
            out.append((nc, b * ku + a * kd, "<="))
    return out


def _rows(spec, given):
    rows = []
    for d, (terms, const) in spec["defs"].items():
        c = {x: -q for x, q in terms.items()}
        c[d] = c.get(d, Fraction(0)) + 1
        rows.append((c, -const, "="))
    for x, (lo, hi) in given.items():
        if lo == hi:
            rows.append(({x: Fraction(1)}, -lo, "="))
        else:
            rows += [({x: Fraction(1)}, -hi, "<="), ({x: Fraction(-1)}, lo, "<=")]
    return rows


def bounds(rows, keep):
    """(low, high) of the amount `keep` over every figure meeting `rows`, None for an end not bounded; or None where no
    figures meet them."""
    rows = _tidy(rows)
    if rows is None:
        return None
    while True:
        names = sorted({n for c, _, _ in rows for n in c} - {keep})
        if not names:
            break

        def cost(n):
            if any(op == "=" and c.get(n, 0) for c, _, op in rows):
                return -1
            return sum(1 for c, _, _ in rows if c.get(n, 0) > 0) * sum(1 for c, _, _ in rows if c.get(n, 0) < 0)
        rows = _tidy(_eliminate(rows, min(names, key=lambda n: (cost(n), n))))
        if rows is None:
            return None
    lo = hi = None
    for c, k, op in rows:
        if keep not in c:
            continue
        at = -k / c[keep]
        if op == "=" or c[keep] > 0:
            hi = at if hi is None else min(hi, at)
        if op == "=" or c[keep] < 0:
            lo = at if lo is None else max(lo, at)
    if lo is not None and hi is not None and lo > hi:
        return None
    return lo, hi


def oracle(spec, case):
    """{question phrase: (outcome, holds)} for every limit and every rule's conclusion."""
    limits, given = spec["limits"], case["given"]
    rows = _rows(spec, given)
    names = sorted({n for c, _, _ in rows for n in c} | {a for a, _, _ in limits.values()})
    wanting = bounds(rows, names[0]) is None
    out = {}
    for name, (amount, how, f) in limits.items():
        rule = spec["rules"][name]
        if wanting:             # as for any clash of a piece and its case, every question is answered "wanting"
            out[name] = out[rule] = (ef.PIECE_WANTING, None)
            continue
        b = bounds(rows, amount)
        v = None if b is None else _compare(b[0], b[1], how, f)
        out[name] = (ef.OPEN, None) if v is None else ((ef.FOLLOWS, ef.ALWAYS) if v else (ef.DENIAL_FOLLOWS, ef.ALWAYS))
        out[rule] = (ef.FOLLOWS, ef.ALWAYS) if v else (ef.OPEN, None)
    return out


# ---------------------------------------------------------------- generated pieces and cases

def _sum_text(terms, const):
    parts = []
    for x, (q, pct) in terms.items():
        word = ("%d%% of {%s}" % (pct, x)) if pct else ("{%s}" % x if abs(q) == 1 else "%d * {%s}" % (abs(q), x))
        parts.append(("- " if q < 0 else "+ ") + word if parts else ("-1 * {%s}" % x if q == -1 and not pct else word))
    if const:
        parts.append(("- " if const < 0 else "+ ") + "%d pound" % abs(const))
    return " ".join(parts)


def generate(rng):
    n = rng.randint(3, 6)
    bases = ["base %d" % i for i in range(1, n + 1)]
    defs, texts, names = {}, {}, list(bases)
    for i in range(1, rng.randint(1, 3) + 1):
        d = "defined %d" % i
        pick = rng.sample(names, rng.randint(1, min(3, len(names))))
        if i > 1 and ("defined %d" % (i - 1)) not in pick:
            pick[0] = "defined %d" % (i - 1)            # definitions two and three deep
        terms, shown = {}, {}
        for x in pick:
            if rng.random() < 0.25:
                pct = rng.choice([10, 25, 50, 150])
                terms[x], shown[x] = Fraction(pct, 100), (Fraction(pct, 100), pct)
            else:
                q = rng.choice([1, 1, 2, 3, -1])
                terms[x], shown[x] = Fraction(q), (Fraction(q), None)
        if list(shown.values())[0][0] < 0:            # a sum begins with an amount taken positively
            first = list(shown)[0]
            terms[first], shown[first] = Fraction(1), (Fraction(1), None)
        const = rng.choice([0, 0, 0, 50, -20])
        defs[d], texts[d] = (terms, Fraction(const)), _sum_text(shown, const)
        names.append(d)
    limits, rules = {}, {}
    for j in range(1, rng.randint(2, 4) + 1):
        amount = rng.choice([x for x in names if x.startswith("defined")] * 3 + bases)
        limits["limit %d" % j] = (amount, rng.choice(HOWS), Fraction(rng.randint(0, 2000)))
        rules["limit %d" % j] = "consequence %d" % j
    return {"bases": bases, "defs": defs, "texts": texts, "limits": limits, "rules": rules}


def build(spec):
    p = ef.Piece.begin(about="generated amounts", by="generated")
    s = p.source("generated")
    for x in spec["bases"] + list(spec["defs"]):
        p.amount(x, "pound")
    for d in spec["defs"]:
        p.define(d, spec["texts"][d], on=[s], held=ef.SURE).confirm()
    for name, (amount, how, f) in spec["limits"].items():
        p.limit(name, "{%s}" % amount, how, "%d pound" % f)
        p.state(kind=ef.FOLLOWS_FROM, when=name, then=spec["rules"][name], holds=ef.ALWAYS, on=[s],
                held=ef.SURE).confirm()
    return p.confirm(by="generated")


def generate_case(rng, spec):
    given = {}
    for x in spec["bases"]:
        r = rng.random()
        if r < 0.55:
            v = Fraction(rng.randint(0, 1500))
            given[x] = (v, v)
        elif r < 0.8:
            lo = Fraction(rng.randint(0, 1500))
            given[x] = (lo, lo + rng.randint(1, 600))
    for d in spec["defs"]:
        if rng.random() < 0.2:
            terms, const = _expand(d, spec["defs"], set(given))
            r = _interval(terms, const, given.get)
            if r is not None and rng.random() < 0.5:
                given[d] = r                          # agreeing
                if rng.random() < 0.5:                # agreeing, and wider than what it is worked out from gives
                    given[d] = (r[0] - rng.randint(0, 300), r[1] + rng.randint(1, 300))
            else:
                v = Fraction(rng.randint(-500, 4000))
                given[d] = (v, v)
    return {"given": given}


def case_of(piece, case):
    c = ef.Case.begin(piece, about="generated case")
    src = c.source("generated")
    for x, (lo, hi) in case["given"].items():
        f = (lambda q: "%s pound" % (q.numerator if q.denominator == 1 else
                                     format(float(q), "f").rstrip("0").rstrip(".")))
        if any(q.denominator not in (1, 2, 4, 5, 10, 20, 25, 50, 100) for q in (lo, hi)):
            continue                                  # a figure that cannot be written exactly as a decimal
        if lo == hi:
            c.amount(x, f(lo), on=[src], held=ef.SURE)
        else:
            c.amount(x, between=(f(lo), f(hi)), on=[src], held=ef.SURE)
    return c


def _given_back(c):
    return {"given": {c.piece.amount_of(g.handle).phrase: (g.low, g.high) for g in c.amounts}}


class Oracle(unittest.TestCase):

    def test_every_answer_is_the_oracles(self):
        rng = random.Random(20261220)
        asked = wrong = 0
        kinds = {}
        for _ in range(PIECES):
            spec = generate(rng)
            p = build(spec)
            body = ef.Body([p])
            for _ in range(CASES):
                c = case_of(p, generate_case(rng, spec))
                want = oracle(spec, _given_back(c))
                for phrase, w in sorted(want.items()):
                    a = body.ask(ef.IsItSo(phrase), standing_in=p, case=c)
                    asked += 1
                    kinds[w[0]] = kinds.get(w[0], 0) + 1
                    if (a.outcome, a.holds) != w:
                        wrong += 1
                        self.assertEqual((a.outcome, a.holds), w, (spec, _given_back(c), phrase))
        print("\ncounts %d pieces, %d questions, %d wrong; by the oracle's outcome: %s" % (
            PIECES, asked, wrong, dict(sorted(kinds.items()))))


class Gap(unittest.TestCase):
    """A limit on a total written once, against the same written twice."""

    def _policies(self):
        once = ef.Piece.begin(about="orders, once", by="a clerk")
        s = once.source("the policy")
        for x in ("the goods value", "the delivery charge", "the total"):
            once.amount(x, "pound")
        once.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE).confirm()
        once.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
        once.state(kind=ef.FOLLOWS_FROM, when="the order is large", then="a manager must approve", holds=ef.ALWAYS,
                   on=[s], held=ef.SURE).confirm()
        twice = ef.Piece.begin(about="orders, twice", by="a clerk")
        s = twice.source("the policy")
        for x in ("the goods value", "the delivery charge", "the total"):
            twice.amount(x, "pound")
        twice.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
        twice.limit("the order is large by its parts", "{the goods value} + {the delivery charge}", ef.OVER,
                    "5000 pound")
        for when in ("the order is large", "the order is large by its parts"):
            twice.state(kind=ef.FOLLOWS_FROM, when=when, then="a manager must approve", holds=ef.ALWAYS, on=[s],
                        held=ef.SURE).confirm()
        return once.confirm(by="the clerk"), twice.confirm(by="the clerk")

    def test_written_once_answers_as_written_twice(self):
        once, twice = self._policies()
        rng = random.Random(16)
        seen = {}
        for _ in range(GAP_CASES):
            give = {}
            if rng.random() < 0.3:
                lo = rng.randint(3000, 7000)
                give["the total"] = (lo, lo if rng.random() < 0.6 else lo + rng.randint(1, 3000))
            else:
                for x in ("the goods value", "the delivery charge"):
                    if rng.random() < 0.85:
                        lo = rng.randint(0, 5000)
                        give[x] = (lo, lo if rng.random() < 0.6 else lo + rng.randint(1, 800))
            got = []
            for p in (once, twice):
                c = ef.Case.begin(p, about="an order")
                src = c.source("the order form")
                for x, (lo, hi) in give.items():
                    if lo == hi:
                        c.amount(x, "%d pound" % lo, on=[src], held=ef.SURE)
                    else:
                        c.amount(x, between=("%d pound" % lo, "%d pound" % hi), on=[src], held=ef.SURE)
                a = ef.Body([p]).ask(ef.IsItSo("a manager must approve"), standing_in=p, case=c)
                got.append((a.outcome, a.holds))
            self.assertEqual(got[0], got[1], give)
            seen[got[0]] = seen.get(got[0], 0) + 1
        print("\ncounts %d cases, the same answer each time: %s" % (GAP_CASES, seen))


class Words(unittest.TestCase):
    """The read-back of each form taken, the refusal of each form refused, a circle refused, and a disagreement said
    with both."""

    def _piece(self):
        p = ef.Piece.begin(about="a lease", by="a letting agent")
        s = p.source("the tenancy agreement")
        for x, u in (("the monthly rent", "pound"), ("the deposit", "pound"), ("the fee", "pound"),
                     ("the amount due", "pound"), ("the day it began", None), ("the day it ended", None),
                     ("the length of the tenancy", "day"), ("the weight", "kg")):
            if u is None:
                p.date(x)
            else:
                p.amount(x, u)
        return p, s

    def test_each_form_taken_is_read_back(self):
        kept = {
            "{the monthly rent} + {the fee}":
                "You are sure, on the tenancy agreement, that the amount due is worked out as the monthly rent plus the fee.",
            "2 * {the monthly rent} - {the fee}":
                "You are sure, on the tenancy agreement, that the amount due is worked out as 2 times the monthly rent "
                "less the fee.",
            "20% of {the deposit}":
                "You are sure, on the tenancy agreement, that the amount due is worked out as 20% of the deposit.",
            "0.5 * {the deposit}":
                "You are sure, on the tenancy agreement, that the amount due is worked out as 50% of the deposit.",
            "1.5 * {the deposit}":
                "You are sure, on the tenancy agreement, that the amount due is worked out as 1.5 times the deposit.",
            "12.5% * {the deposit} + 50 pound":
                "You are sure, on the tenancy agreement, that the amount due is worked out as 12.5% of the deposit "
                "plus 50 pound.",
        }
        for text, said in kept.items():
            with self.subTest(text=text):
                p, s = self._piece()
                self.assertEqual(p.define("the amount due", text, on=[s], held=ef.SURE).say(), said)
        p, s = self._piece()
        d = p.define("the length of the tenancy", "{the day it ended} - {the day it began}", on=[s], held=ef.SURE)
        self.assertEqual(d.say(), "You are sure, on the tenancy agreement, that the length of the tenancy is worked "
                                  "out as the day it ended less the day it began.")

    def test_each_form_refused_says_why(self):
        refused = {
            "{the monthly rent} * {the deposit}": "One amount is not multiplied or divided by another.",
            "{the deposit} / 2": "An amount is not worked out by dividing.",
            "({the monthly rent} + {the fee})": "without brackets or powers",
            "{the monthly rent} + {the weight}": "cannot be set against",
            "{the day it began} + {the day it ended}": "Dates can only be subtracted one from another",
            "12 months": "their length depends on the calendar",
            "{the rent}": "is not an amount of this piece",
        }
        for text, words in refused.items():
            with self.subTest(text=text):
                p, s = self._piece()
                with self.assertRaises((ValueError, KeyError)) as cm:
                    p.define("the amount due", text, on=[s], held=ef.SURE)
                self.assertIn(words, str(cm.exception))
        p, s = self._piece()
        with self.assertRaises(ef.Incomplete) as cm:
            p.define("the amount due", "{the fee}")
        self.assertIn("Still to be said: what it rests on (a source); how firmly you hold it", str(cm.exception))

    def test_a_circle_is_refused_in_words(self):
        p, s = self._piece()
        p.define("the amount due", "{the monthly rent} + {the fee}", on=[s], held=ef.SURE)
        with self.assertRaises(ValueError) as cm:
            p.define("the monthly rent", "{the amount due} - 10 pound", on=[s], held=ef.SURE)
        self.assertEqual(str(cm.exception), "An amount cannot be worked out from itself: the monthly rent, which is "
                                            "worked out from the amount due, which is worked out from the monthly rent.")
        d = p.define("the deposit", "2 * {the fee}", on=[s], held=ef.SURE)
        with self.assertRaises(ValueError) as cm:
            d.revise(as_="{the deposit} + 1 pound")
        self.assertIn("An amount cannot be worked out from itself: the deposit", str(cm.exception))

    def test_a_disagreement_is_said_with_both(self):
        p = ef.Piece.begin(about="orders", by="a clerk")
        s = p.source("the price list")
        for x in ("the goods value", "the delivery charge", "the total"):
            p.amount(x, "pound")
        p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE).confirm()
        p.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
        p.confirm(by="the clerk")
        c = ef.Case.begin(p, about="order 7")
        f = c.source("the order form")
        c.amount("the total", "6000 pound", on=[f], held=ef.SURE)
        c.amount("the goods value", "100 pound", on=[f], held=ef.SURE)
        c.amount("the delivery charge", "100 pound", on=[f], held=ef.SURE)
        a = ef.Body([p]).ask(ef.IsItSo("the order is large"), standing_in=p, case=c)
        self.assertEqual(a.outcome, ef.PIECE_WANTING)
        said = a.say()
        self.assertIn("These cannot all stand:\n    The amounts given do not agree with how the total is worked out.", said)
        for words in ("the total, 6,000 pound (the order form; sure)", "the goods value, 100 pound (the order form; sure)",
                      "the delivery charge, 100 pound (the order form; sure)",
                      "the total is worked out as the goods value plus the delivery charge (statement 1; the price "
                      "list; sure)"):
            self.assertIn(words, said)


class Stored(unittest.TestCase):
    """A stored definition, the grounds that name it, their firmness, and the input that is wanted."""

    def test_saved_and_read_back_and_answered_the_same(self):
        rng = random.Random(7)
        for _ in range(20):
            spec = generate(rng)
            p = build(spec)
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "piece.txt")
                p.save(path)
                q = ef.Piece.read(path)
            self.assertEqual(q, p)
            case = generate_case(rng, spec)
            for phrase in spec["limits"]:
                a = ef.Body([p]).ask(ef.IsItSo(phrase), standing_in=p, case=case_of(p, case)).record()
                b = ef.Body([q]).ask(ef.IsItSo(phrase), standing_in=q, case=case_of(q, case)).record()
                a.pop("piece"), b.pop("piece")
                self.assertEqual(a, b)

    def test_grounds_name_the_definition_and_firmness_is_the_least(self):
        p = ef.Piece.begin(about="orders", by="a clerk")
        s = p.source("the price list")
        for x in ("the goods value", "the delivery charge", "the total"):
            p.amount(x, "pound")
        p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.UNSURE).confirm()
        p.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
        p.confirm(by="the clerk")
        c = ef.Case.begin(p, about="order 8")
        f = c.source("the order form")
        c.amount("the goods value", "4800 pound", on=[f], held=ef.SURE)
        c.amount("the delivery charge", "300 pound", on=[f], held=ef.FAIRLY_SURE)
        a = ef.Body([p]).ask(ef.IsItSo("the order is large"), standing_in=p, case=c)
        self.assertEqual((a.outcome, a.firmness), (ef.FOLLOWS, [ef.UNSURE]))
        [member] = a.record()["grounds"][0]["members"]
        self.assertEqual(member["definitions"], [{"number": 1, "text": "The total is worked out as the goods value "
                                                  "plus the delivery charge.", "from": "the price list",
                                                  "firmness": ef.UNSURE}])
        self.assertEqual(sorted(x["amount"] for x in member["amounts"]), ["the delivery charge", "the goods value"])

    def test_a_missing_input_is_what_is_wanted(self):
        p = ef.Piece.begin(about="orders", by="a clerk")
        s = p.source("the price list")
        for x in ("the goods value", "the delivery charge", "the total"):
            p.amount(x, "pound")
        p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE).confirm()
        p.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
        p.confirm(by="the clerk")
        c = ef.Case.begin(p, about="order 9")
        c.amount("the goods value", "4800 pound", on=[c.source("the order form")], held=ef.SURE)
        a = ef.Body([p]).ask(ef.IsItSo("the order is large"), standing_in=p, case=c)
        self.assertEqual(a.outcome, ef.OPEN)
        [hole] = a.missing_amounts()
        self.assertEqual(hole["thing"], "the delivery charge")
        self.assertEqual({(x["range"], x["outcome"]) for x in hole["each_value"]},
                         {("below 200 pound", "no"), ("exactly 200 pound", "no"), ("above 200 pound", "yes")})


if __name__ == "__main__":
    unittest.main()
