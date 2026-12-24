# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The smallest sets of amounts given and definitions that cannot all hold, against an oracle in exact fractions.

Each seed gives a piece of two to six amounts and one to four definitions (sums, differences and whole-number
multiples of other amounts), two things joined by one statement so that a question can be asked, and a case that
gives some or all of the amounts as figures. The oracle reads each amount given as an equation (the amount equals
its figure) and each definition as an equation (the amount equals its sum), and tries every subset of them: a
subset cannot hold where Gaussian elimination in fractions leaves an equation 0 = c with c not 0. The smallest
sets are the subsets that cannot hold and of which every smaller subset can. Nothing of the library's arithmetic
and nothing of certified-maths is used.

Where the answer says its list of clashes is complete, the sets it gives must be exactly the oracle's; where it
says the list is not complete, each set it gives must be one of the oracle's. A second, smaller pass runs in a new
process with the bound of the search for clashes set low, where the list may not be complete.

CHECK_SEEDS gives a smaller count for a trial; CHECK_OUT the folder for the progress file and the failures.
"""
import json
import os
import random
import sys
import unittest
from collections import Counter
from fractions import Fraction as F
from itertools import combinations

import ergoforge as ef
import generated_checks as G

FIRST_SEED = 120000
SEEDS = 300
LOW_STEPS = int(os.environ.get("CHECK_LOW_STEPS", "10"))
LOW_SEEDS = 30

SIGNED, FILED = "the sheet is signed", "the sheet is filed"
NAMES = ["the %s figure" % w for w in ("first", "second", "third", "fourth", "fifth", "sixth")]


def clash_as_set(clash):
    """One clash of `Answer.record()["clashes"]`, as a set of ("amount", phrase) for each amount given and
    ("definition", number) for each definition. A member that is not arithmetic of amounts is kept as
    ("other", its text), so that it shows as a difference from the oracle."""
    out = set()
    for member in clash:
        if member.get("member") == "arithmetic":
            out |= {("amount", a["amount"]) for a in member.get("amounts") or ()}
            out |= {("definition", d["number"]) for d in member.get("definitions") or ()}
        else:
            out.add(("other", member.get("text")))
    return frozenset(out)


# ---------------------------------------------------------------- the oracle

def solvable(equations):
    """equations: [({amount: coefficient}, constant)], each sum of coefficient times amount = constant. Whether
    some figures meet them all, by Gaussian elimination in fractions."""
    rows = [({x: F(q) for x, q in c.items()}, F(k)) for c, k in equations]
    while rows:
        c, k = rows.pop()
        c = {x: q for x, q in c.items() if q}
        if not c:
            if k != 0:
                return False
            continue
        v = sorted(c)[0]
        pivot = c[v]
        new = []
        for c2, k2 in rows:
            q = c2.get(v, 0)
            if q:
                f = q / pivot
                c3 = dict(c2)
                for x, w in c.items():
                    c3[x] = c3.get(x, 0) - f * w
                new.append((c3, k2 - f * k))
            else:
                new.append((c2, k2))
        rows = new
    return True


def smallest_sets(elements):
    """elements: {key: equation}. Every smallest set of keys whose equations cannot all hold."""
    keys = sorted(elements, key=repr)
    found = []
    for size in range(1, len(keys) + 1):
        for combo in combinations(keys, size):
            s = frozenset(combo)
            if any(f <= s for f in found):
                continue
            if not solvable([elements[k] for k in combo]):
                found.append(s)
    return set(found)


# ---------------------------------------------------------------- the pieces

def figure(q):
    """A fraction as a figure the library reads: a whole number or a decimal."""
    if q.denominator == 1:
        return "%d pound" % q.numerator
    return "%s pound" % format(float(q), "g")


class Spec:
    """amounts: the phrases; defs: [(amount, [(coefficient, amount)])], in the order taken down; given:
    [(amount, fraction)]."""

    def __init__(self, seed):
        rng = random.Random(seed)
        self.seed = seed
        n = rng.randint(2, 6)
        self.amounts = rng.sample(NAMES, n)
        defined = sorted(rng.sample(range(n - 1), min(rng.randint(1, 4), n - 1)))
        self.defs = []
        for i in defined:
            later = list(range(i + 1, n))
            terms = []
            for j in rng.sample(later, min(len(later), rng.choice((1, 2, 2, 3)))):
                coefficient = rng.choice((1, 1, 1, 2, 3))
                terms.append((coefficient if not terms or rng.random() < 0.6 else -coefficient, self.amounts[j]))
            self.defs.append((self.amounts[i], terms))
        rng.shuffle(self.defs)
        base = {}
        for i in reversed(range(n)):
            a = self.amounts[i]
            d = [t for x, t in self.defs if x == a]
            base[a] = sum(c * base[y] for c, y in d[0]) if d else F(rng.randint(0, 20)) + (
                F(1, 2) if rng.random() < 0.15 else 0)
        given = [a for a in self.amounts if rng.random() < 0.7] or [rng.choice(self.amounts)]
        self.given = []
        for a in given:
            v = base[a]
            if rng.random() < 0.3:
                v += rng.choice((F(1), F(-1), F(2), F(-2), F(1, 2)))
            self.given.append((a, v))
        rng.shuffle(self.given)

    def text(self, terms):
        out = ""
        for c, y in terms:
            part = ("{%s}" % y) if abs(c) == 1 else ("%d * {%s}" % (abs(c), y))
            out += (part if not out else (" + " if c > 0 else " - ") + part)
        return out

    def words(self):
        return {"amounts": self.amounts,
                "definitions": ["%s = %s" % (a, self.text(t)) for a, t in self.defs],
                "given": ["%s = %s" % (a, figure(v)) for a, v in self.given]}


def build(spec):
    """(piece, case, {amount defined: the definition's number})."""
    p = ef.Piece.begin(about="a sheet of figures", by="generated")
    src = p.source("the rules of the sheet")
    for a in spec.amounts:
        p.amount(a, "pound")
    p.thing(SIGNED)
    p.thing(FILED)
    p.state(kind=ef.FOLLOWS_FROM, when=[SIGNED], then=FILED, holds=ef.NORMALLY, on=[src], held=ef.SURE).confirm()
    numbers = {}
    for a, terms in spec.defs:
        d = p.define(a, spec.text(terms), on=[src], held=ef.SURE)
        d.confirm()
        numbers[a] = d.number
    p.confirm(by="generated")
    c = ef.Case.begin(p, about="one sheet")
    cs = c.source("the sheet as filled in")
    for a, v in spec.given:
        c.amount(a, figure(v), on=[cs], held=ef.SURE)
    return p, c, numbers


def oracle(spec, numbers):
    elements = {}
    for a, v in spec.given:
        elements[("amount", a)] = ({a: F(1)}, v)
    for a, terms in spec.defs:
        eq = {a: F(1)}
        for c, y in terms:
            eq[y] = eq.get(y, 0) - c
        elements[("definition", numbers[a])] = (eq, F(0))
    return smallest_sets(elements)


def judge(spec, log):
    S = Counter()
    p, c, numbers = build(spec)
    truth = oracle(spec, numbers)
    a = ef.Body([p]).ask(ef.IsItSo(FILED), standing_in=p, case=c)
    r = a.record()
    given = [clash_as_set(x) for x in (r.get("clashes") or [])] if a.outcome == ef.PIECE_WANTING else []
    complete = r.get("clashes_complete")
    k = len(truth)
    S["cases that stand" if k == 0 else "with one set" if k == 1 else "with two sets" if k == 2
      else "with three or more"] += 1
    if complete is False:
        S["the list said not complete"] += 1
        if given:
            S["not complete, with a set given"] += 1
    problems = []
    if truth and a.outcome != ef.PIECE_WANTING:
        problems.append("the oracle finds amounts that cannot stand; the library answers %s" % a.outcome)
    if not truth and a.outcome == ef.PIECE_WANTING:
        problems.append("the library finds the piece wanting; the oracle finds that every amount can stand")
    if len(set(given)) != len(given):
        problems.append("a set is given twice")
    if a.outcome == ef.PIECE_WANTING and truth:
        if complete is True and set(given) != truth:
            problems.append("the list is said to be complete and is not the oracle's")
        if complete is not True and not set(given) <= truth:
            problems.append("the list is said not to be complete and gives a set that is not one of the oracle's")
    if complete not in (True, False):
        problems.append("clashes_complete is neither true nor false")

    def words(s):
        return sorted("%s %s" % (kind, x) for kind, x in s)
    for problem in problems:
        S["failures"] += 1
        log.failure({"seed": spec.seed, "kind": problem, "spec": spec.words(),
                     "definition numbers": numbers, "piece read back": p.say(), "case read back": c.say(),
                     "question": "Is it so that %s?" % FILED, "library outcome": a.outcome,
                     "library clashes_complete": complete, "library sets": [words(s) for s in given],
                     "oracle sets": [words(s) for s in sorted(truth, key=lambda s: sorted(map(repr, s)))],
                     "library sentences": a.say()})
    return S


def run(seed_range, log):
    T = Counter()
    for seed in seed_range:
        S = judge(Spec(seed), log)
        T.update(S)
        log.seed(seed, S)
    return T


CLASSES = ("cases that stand", "with one set", "with two sets", "with three or more")


class SelfCheck(unittest.TestCase):
    def test_x_y_z(self):
        """x defined as y and z defined as y, given 1, 2 and 3: three smallest sets."""
        el = {("amount", "x"): ({"x": F(1)}, F(1)), ("amount", "y"): ({"y": F(1)}, F(2)),
              ("amount", "z"): ({"z": F(1)}, F(3)),
              ("definition", 1): ({"x": F(1), "y": F(-1)}, F(0)), ("definition", 2): ({"z": F(1), "y": F(-1)}, F(0))}
        self.assertEqual(smallest_sets(el), {
            frozenset({("amount", "x"), ("amount", "y"), ("definition", 1)}),
            frozenset({("amount", "z"), ("amount", "y"), ("definition", 2)}),
            frozenset({("amount", "x"), ("amount", "z"), ("definition", 1), ("definition", 2)})})

    def test_invoice(self):
        """An invoice: total = goods + delivery, given 75, 10 and 20: one set of all four."""
        el = {("amount", "g"): ({"g": F(1)}, F(75)), ("amount", "d"): ({"d": F(1)}, F(10)),
              ("amount", "t"): ({"t": F(1)}, F(20)),
              ("definition", 1): ({"t": F(1), "g": F(-1), "d": F(-1)}, F(0))}
        self.assertEqual(smallest_sets(el), {frozenset(el)})

    def test_fractions(self):
        """A half is kept exactly: x = 2 y with y 0.5 and x 1 stands; with x 1.5 it does not."""
        self.assertTrue(solvable([({"x": F(1)}, F(1)), ({"y": F(1)}, F(1, 2)), ({"x": F(1), "y": F(-2)}, F(0))]))
        self.assertFalse(solvable([({"x": F(1)}, F(3, 2)), ({"y": F(1)}, F(1, 2)),
                                   ({"x": F(1), "y": F(-2)}, F(0))]))

    def test_whole_coefficients(self):
        """Coefficients written as whole numbers are worked in fractions too: a = 2 b, b = 3 c, c 3, a 18 stands;
        a 19 does not."""
        rows = [({"a": 1, "b": -2}, 0), ({"b": 1, "c": -3}, 0), ({"c": 1}, 3)]
        self.assertTrue(solvable(rows + [({"a": 1}, 18)]))
        self.assertFalse(solvable(rows + [({"a": 1}, 19)]))


class AmountsAgainstFractions(unittest.TestCase):
    def test_sets(self):
        out = G.out_dir("check-amounts-")
        log = G.Log(out, "amounts")
        T = run(G.seeds(FIRST_SEED, SEEDS), log)
        low = G.second_pass(os.path.abspath(__file__), "--low-pass", LOW_STEPS,
                            min(LOW_SEEDS, len(G.seeds(FIRST_SEED, SEEDS))), out)
        report = ["", "Amounts that cannot stand, against fractions: %d pieces (seeds from %d), written to %s" % (
            sum(T[k] for k in CLASSES), FIRST_SEED, out),
            "  cases that stand %d, with one set %d, with two %d, with three or more %d; the library said its list "
            "was not complete in %d" % (tuple(T[k] for k in CLASSES) + (T["the list said not complete"],)),
            "  with the bound at %d steps, %d pieces: with sets %d; the list said not complete in %d (%d of them with "
            "a set given); failures %d" % (LOW_STEPS, low["pieces"], low["with sets"], low["not complete"],
                                           low["not complete, with a set given"], low["failures"]),
            "  failures: %d" % (T["failures"] + low["failures"])]
        print("\n".join(report))
        log.line("\n".join(report))
        for k in CLASSES:
            self.assertGreater(T[k], 0, "no piece fell in the class '%s': the generator must be widened" % k)
        self.assertGreater(low["not complete"], 0, "no list was said not to be complete with the bound at %d steps: "
                                                   "set the bound lower (CHECK_LOW_STEPS)" % LOW_STEPS)
        self.assertEqual(T["failures"] + low["failures"], 0, "see the files of failures in %s" % out)


def _low_pass():
    out = G.out_dir("check-amounts-low-")
    log = G.Log(out, "amounts-low-bound")
    T = run(G.seeds(FIRST_SEED, LOW_SEEDS), log)
    print(json.dumps({"pieces": sum(T[k] for k in CLASSES), "with sets": sum(T[k] for k in CLASSES[1:]),
                      "not complete": T["the list said not complete"],
                      "not complete, with a set given": T["not complete, with a set given"],
                      "failures": T["failures"]}))


if __name__ == "__main__":
    if sys.argv[1:] == ["--low-pass"]:
        _low_pass()
    else:
        unittest.main()
