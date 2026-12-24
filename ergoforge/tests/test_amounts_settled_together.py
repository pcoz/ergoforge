# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""A given amount and its definition held together.

The invariants are tested on generated pieces and cases. Each piece names amounts and works some out from others
(sums, differences, multiples, percentages, figures, definitions inside definitions; one family of dates and the days
between them), with limits on single amounts and on differences of two. Each case is drawn from figures for every amount
that meet every definition, so that a case giving only those figures, or ranges around them, can stand. What a case
settles about an amount, and whether its amounts can stand at all, is found by the oracle of test_defined_amounts
(elimination on fractions), not by the library.
"""
import datetime
import random
import unittest
from fractions import Fraction

import ergoforge as ef
from test_defined_amounts import bounds

LARGE = "the order is large"
AUTO = "the order is approved automatically"


def orders(auto=False):
    p = ef.Piece.begin(about="orders", by="a shop")
    s = p.source("the order policy")
    for x in ("the goods value", "the delivery charge", "the total"):
        p.amount(x, "pound")
    p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE).confirm()
    p.limit(LARGE, "{the total}", ef.OVER, "50 pound")
    p.limit("the delivery is dear", "{the delivery charge}", ef.OVER, "20 pound")
    if auto:
        p.state(kind=ef.CANNOT_BOTH, this=AUTO, that=LARGE, holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    return p.confirm(by="the shop")


def order(p, amounts, auto=False, held=ef.SURE):
    c = ef.Case.begin(p, about="an order")
    f = c.source("the order form")
    for x, figure in amounts.items():
        if isinstance(figure, tuple):
            c.amount(x, between=figure, on=[f], held=held)
        else:
            c.amount(x, figure, on=[f], held=held)
    if auto:
        c.given(AUTO, on=[f], held=ef.SURE)
    return c


PARTS = {"the goods value": "75 pound", "the delivery charge": "10 pound"}
WIDE = dict(PARTS, **{"the total": ("0 pound", "100 pound")})


class AnOrderWithATotal(unittest.TestCase):

    def _ask(self, p, c, what=LARGE):
        a = ef.Body([p]).ask(ef.IsItSo(what), standing_in=p, case=c)
        return a.outcome, a.holds

    def test_a_range_the_parts_settle_changes_nothing(self):
        p = orders()
        self.assertEqual(self._ask(p, order(p, PARTS)), (ef.FOLLOWS, ef.ALWAYS))
        self.assertEqual(self._ask(p, order(p, WIDE)), (ef.FOLLOWS, ef.ALWAYS))

    def test_a_range_the_parts_settle_hides_no_clash(self):
        p = orders(auto=True)
        self.assertEqual(self._ask(p, order(p, PARTS, auto=True))[0], ef.PIECE_WANTING)
        self.assertEqual(self._ask(p, order(p, WIDE, auto=True))[0], ef.PIECE_WANTING)

    def test_a_part_is_worked_back_from_the_total(self):
        p = orders()
        c = order(p, {"the total": "100 pound", "the goods value": "75 pound"})
        self.assertEqual(self._ask(p, c, "the delivery is dear"), (ef.FOLLOWS, ef.ALWAYS))
        c = order(p, {"the total": ("0 pound", "40 pound"), "the goods value": "30 pound"})
        self.assertEqual(self._ask(p, c, "the delivery is dear"), (ef.DENIAL_FOLLOWS, ef.ALWAYS))

    def test_a_range_that_cannot_meet_the_parts_is_a_clash(self):
        p = orders()
        c = order(p, dict(PARTS, **{"the total": ("0 pound", "80 pound")}))
        a = ef.Body([p]).ask(ef.IsItSo(LARGE), standing_in=p, case=c)
        self.assertEqual(a.outcome, ef.PIECE_WANTING)
        self.assertIn("The amounts given do not agree with how the total is worked out.", a.say())


class TheRecord(unittest.TestCase):
    """An answer that rests on a total as given, its definition and a part names all three, each with its source."""

    def test_the_total_the_definition_and_the_part_are_named(self):
        p = orders()
        c = order(p, {"the total": ("0 pound", "40 pound"), "the goods value": "30 pound"})
        a = ef.Body([p]).ask(ef.IsItSo("the delivery is dear"), standing_in=p, case=c)
        self.assertEqual((a.outcome, a.holds), (ef.DENIAL_FOLLOWS, ef.ALWAYS))
        [member] = a.record()["grounds"][0]["members"]
        self.assertEqual(member["member"], "worked out")
        self.assertEqual(member["amounts"], [
            {"amount": "the goods value", "given": "30 pound", "from": "the order form", "firmness": ef.SURE},
            {"amount": "the total", "given": "between 0 pound and 40 pound", "from": "the order form",
             "firmness": ef.SURE}])
        self.assertEqual(member["definitions"], [
            {"number": 1, "text": "The total is worked out as the goods value plus the delivery charge.",
             "from": "the order policy", "firmness": ef.SURE}])
        self.assertIn("worked out, from the goods value, 30 pound (the order form; sure); the total, between 0 pound "
                      "and 40 pound (the order form; sure); the total is worked out as the goods value plus the "
                      "delivery charge (statement 1; the order policy; sure); the limit is more than 20 pound", a.say())

    def test_a_range_that_adds_nothing_is_not_a_ground(self):
        p = orders()
        once = ef.Body([p]).ask(ef.IsItSo(LARGE), standing_in=p, case=order(p, PARTS)).record()
        twice = ef.Body([p]).ask(ef.IsItSo(LARGE), standing_in=p, case=order(p, WIDE)).record()
        self.assertEqual(once["grounds"], twice["grounds"])


class NoLimitJoined(unittest.TestCase):
    """amounts that cannot hold with their definition make the case wanting, though no limit is on them."""

    def _hotel(self):
        p = ef.Piece.begin(about="a hotel stay", by="a manager")
        s = p.source("the house rules")
        for x in ("the room charge", "the meals", "the bill"):
            p.amount(x, "pound")
        p.define("the bill", "{the room charge} + {the meals}", on=[s], held=ef.SURE).confirm()
        p.state(kind=ef.FOLLOWS_FROM, when="the window is open", then="the room is cold", holds=ef.ALWAYS, on=[s],
                held=ef.SURE).confirm()
        return p.confirm(by="the manager")

    def _ask(self, bill):
        p = self._hotel()
        c = ef.Case.begin(p, about="room 12")
        f = c.source("the folio")
        c.amount("the room charge", "250 pound", on=[f], held=ef.SURE)
        c.amount("the meals", "80 pound", on=[f], held=ef.SURE)
        if isinstance(bill, tuple):
            c.amount("the bill", between=bill, on=[f], held=ef.SURE)
        else:
            c.amount("the bill", bill, on=[f], held=ef.SURE)
        c.given("the window is open", on=[c.source("the guest")], held=ef.SURE)
        return ef.Body([p]).ask(ef.IsItSo("the room is cold"), standing_in=p, case=c)

    def test_a_figure_and_a_range_that_cannot_hold_make_the_case_wanting(self):
        for bill, words in (("100 pound", "the bill, 100 pound (the folio; sure)"),
                            (("0 pound", "300 pound"), "the bill, between 0 pound and 300 pound (the folio; sure)")):
            with self.subTest(bill=bill):
                a = self._ask(bill)
                self.assertEqual((a.outcome, a.holds), (ef.PIECE_WANTING, None))
                said = a.say()
                self.assertIn("The amounts given do not agree with how the bill is worked out.", said)
                for w in (words, "the room charge, 250 pound (the folio; sure)", "the meals, 80 pound (the folio; sure)",
                          "the bill is worked out as the room charge plus the meals (statement 1; the house rules; "
                          "sure)"):
                    self.assertIn(w, said)

    def test_amounts_that_can_hold_change_nothing(self):
        a = self._ask(("300 pound", "400 pound"))
        self.assertEqual((a.outcome, a.holds), (ef.FOLLOWS, ef.ALWAYS))


class Invoice(unittest.TestCase):
    """The bound on limits worked out together counts only the limits a case leaves undecided, joined by
    definitions that still bind them."""

    LINES = 20

    def _invoice(self, total_limit=True):
        p = ef.Piece.begin(about="invoices", by="a clerk")
        s = p.source("the invoicing rules")
        for i in range(1, self.LINES + 1):
            p.amount("line %d" % i, "pound")
        p.amount("the total", "pound")
        p.define("the total", " + ".join("{line %d}" % i for i in range(1, self.LINES + 1)), on=[s],
                 held=ef.SURE).confirm()
        for i in range(1, self.LINES + 1):
            p.limit("line %d is dear" % i, "{line %d}" % i, ef.OVER, "100 pound")
        if total_limit:
            p.limit("the invoice is large", "{the total}", ef.OVER, "1000 pound")
        return p.confirm(by="the clerk")

    def _case(self, p, lines, total=None):
        c = ef.Case.begin(p, about="an invoice")
        f = c.source("the invoice")
        for i in lines:
            c.amount("line %d" % i, "%d pound" % (40 + 10 * i), on=[f], held=ef.SURE)
        if total is not None:
            c.amount("the total", total, on=[f], held=ef.SURE)
        return c

    def test_every_line_given_is_reached(self):
        p = self._invoice()
        c = self._case(p, range(1, self.LINES + 1))
        body = ef.Body([p])
        got = [body.ask(ef.IsItSo(q), standing_in=p, case=c).outcome
               for q in ["line %d is dear" % i for i in range(1, self.LINES + 1)] + ["the invoice is large"]]
        self.assertEqual(got, [ef.DENIAL_FOLLOWS] * 6 + [ef.FOLLOWS] * 14 + [ef.FOLLOWS])

    def test_thirteen_lines_left_open_are_not_reached(self):
        p = self._invoice()
        c = self._case(p, range(1, 8), total="2000 pound")
        a = ef.Body([p]).ask(ef.IsItSo("line 20 is dear"), standing_in=p, case=c)
        self.assertEqual(a.outcome, ef.NOT_REACHED)
        self.assertIn("13 limits share amounts, and at most 12 are worked out together", a.say())

    def test_lines_a_free_total_does_not_join_are_reached(self):
        p = self._invoice(total_limit=False)
        c = self._case(p, range(1, 8))
        body = ef.Body([p])
        self.assertEqual(body.ask(ef.IsItSo("line 20 is dear"), standing_in=p, case=c).outcome, ef.OPEN)
        self.assertEqual(body.ask(ef.IsItSo("line 7 is dear"), standing_in=p, case=c).outcome, ef.FOLLOWS)


# ---------------------------------------------------------------- generated pieces and cases

SEED = 20261221
CASES = 300
HOWS = [ef.OVER, ef.AT_LEAST, ef.UNDER, ef.AT_MOST, ef.EQUAL]
FIRM = [ef.SURE, ef.SURE, ef.FAIRLY_SURE, ef.UNSURE]


def fig(q):
    """A fraction whose denominator has no factor but 2 and 5, written exactly as a decimal."""
    sign, q = ("-" if q < 0 else ""), abs(Fraction(q))
    whole, rest, digits = q.numerator // q.denominator, q - q.numerator // q.denominator, ""
    while rest:
        rest *= 10
        d = rest.numerator // rest.denominator
        digits, rest = digits + str(d), rest - d
    return sign + str(whole) + ("." + digits if digits else "")


def _join(words):
    out = ""
    for negative, w in words:
        out += (" - " if negative else " + ") + w if out else w
    return out


def generate(rng):
    """A piece as plain data: amounts and units, definitions as coefficients, limits, and figures meeting all of them."""
    if rng.random() < 0.2:
        return _generate_dates(rng)
    bases = ["base %d" % i for i in range(1, rng.randint(3, 5) + 1)]
    names, defs, texts = list(bases), {}, {}
    for i in range(1, rng.randint(2, 4) + 1):
        d = "worked %d" % i
        pick = rng.sample(names, rng.randint(1, min(3, len(names))))
        if i > 1 and rng.random() < 0.7 and "worked %d" % (i - 1) not in pick:
            pick[0] = "worked %d" % (i - 1)                # a definition inside a definition
        terms, words = {}, []
        for j, x in enumerate(pick):
            r = rng.random()
            if r < 0.25:
                pct = rng.choice([10, 25, 50, 150])
                terms[x], w = Fraction(pct, 100), "%d%% of {%s}" % (pct, x)
            elif r < 0.45 and j > 0:
                terms[x], w = Fraction(-1), "{%s}" % x
            elif r < 0.6:
                m = rng.choice([2, 3])
                terms[x], w = Fraction(m), "%d * {%s}" % (m, x)
            else:
                terms[x], w = Fraction(1), "{%s}" % x
            words.append((terms[x] < 0, w))
        const = rng.choice([0, 0, 0, 50, -20])
        if const:
            words.append((const < 0, "%d pound" % abs(const)))
        defs[d], texts[d] = (terms, Fraction(const)), _join(words)
        names.append(d)
    world = {x: Fraction(rng.randint(0, 1000)) for x in bases}
    for d, (terms, const) in defs.items():
        world[d] = const + sum((q * world[x] for x, q in terms.items()), Fraction(0))
    units = {x: "pound" for x in names}
    return _limits(rng, {"names": names, "units": units, "defs": defs, "texts": texts, "world": world,
                         "dates": []})


def _generate_dates(rng):
    dates = ["day 1", "day 2", "day 3"]
    defs = {"span": ({"day 2": Fraction(1), "day 1": Fraction(-1)}, Fraction(0)),
            "late span": ({"span": Fraction(1), "day 3": Fraction(1), "day 2": Fraction(-1)}, Fraction(0)),
            "notice": ({"late span": Fraction(1)}, Fraction(rng.choice([0, 7, 14])))}
    texts = {"span": "{day 2} - {day 1}", "late span": "{span} + {day 3} - {day 2}",
             "notice": "{late span}" + (" + %d day" % defs["notice"][1] if defs["notice"][1] else "")}
    start = datetime.date(2024, 1, 1).toordinal() + rng.randint(0, 200)
    world = {"day 1": Fraction(start)}
    world["day 2"] = world["day 1"] + rng.randint(0, 90)
    world["day 3"] = world["day 2"] + rng.randint(-10, 60)
    for d, (terms, const) in defs.items():
        world[d] = const + sum((q * world[x] for x, q in terms.items()), Fraction(0))
    units = dict({x: "date" for x in dates}, **{d: "day" for d in defs})
    return _limits(rng, {"names": dates + list(defs), "units": units, "defs": defs, "texts": texts, "world": world,
                         "dates": dates})


def _limits(rng, spec):
    """Limits on single amounts and on the difference of two, near the figures of the world; a rule for each."""
    names, world, units = spec["names"], spec["world"], spec["units"]
    limits = {}
    numbers = [x for x in names if units[x] != "date"]
    for j in range(1, rng.randint(2, 4) + 1):
        if rng.random() < 0.3 or not numbers:
            same = [x for x in names if units[x] == "date"] if spec["dates"] and rng.random() < 0.5 else \
                [x for x in names if units[x] == "pound"]
            if len(same) < 2:
                same = [x for x in numbers]
            a, b = rng.sample(same, 2)
            value, side = world[a] - world[b], "{%s} - {%s}" % (a, b)
            unit = "day" if units[a] in ("date", "day") else "pound"
        else:
            a = rng.choice([x for x in numbers if x in spec["defs"]] * 2 + numbers)
            value, side, unit = world[a], "{%s}" % a, units[a]
        how = rng.choice(HOWS)
        f = value if rng.random() < 0.25 else Fraction(int(value) + rng.randint(-60, 60))
        limits["limit %d" % j] = (side, how, "%s %s" % (fig(f), unit), (value, how, f))
    spec["limits"] = limits
    spec["flag"] = rng.random() < 0.4
    return spec


def _holds(how, v, f):
    return {ef.OVER: v > f, ef.AT_LEAST: v >= f, ef.UNDER: v < f, ef.AT_MOST: v <= f, ef.EQUAL: v == f}[how]


def build(spec, rng):
    p = ef.Piece.begin(about="generated amounts", by="generated")
    s = p.source("generated")
    for x in spec["names"]:
        if spec["units"][x] == "date":
            p.date(x)
        else:
            p.amount(x, spec["units"][x])
    for d in spec["defs"]:
        p.define(d, spec["texts"][d], on=[s], held=rng.choice(FIRM)).confirm()
    for name, (side, how, figure, _) in spec["limits"].items():
        p.limit(name, side, how, figure)
        p.state(kind=ef.FOLLOWS_FROM, when=name, then="consequence of " + name, holds=ef.ALWAYS, on=[s],
                held=ef.SURE).confirm()
    if spec["flag"]:
        p.state(kind=ef.CANNOT_BOTH, this="the flag is raised", that="limit 1", holds=ef.ALWAYS, on=[s],
                held=ef.SURE).confirm()
    return p.confirm(by="generated")


def questions(spec):
    return sorted(spec["limits"]) + sorted("consequence of " + n for n in spec["limits"])


def text(spec, x, q):
    if spec["units"][x] == "date":
        return datetime.date.fromordinal(int(q)).isoformat()
    return "%s %s" % (fig(q), spec["units"][x])


def draw(rng, spec, leave_out=(), clash=False, flag_free=False):
    """{amount: (low, high)} around the world's figures; with `clash`, one figure given that does not meet them."""
    given = {}
    for x in spec["names"]:
        if x in leave_out:
            continue
        v, r = spec["world"][x], rng.random()
        worked = x in spec["defs"]
        if r < (0.15 if worked else 0.4):
            given[x] = (v, v)
        elif r < (0.3 if worked else 0.65):
            given[x] = (v - rng.randint(0, 80), v + rng.randint(1, 80))
    if clash:
        x = rng.choice(spec["names"])
        given[x] = (spec["world"][x] + 17, spec["world"][x] + 17)
    flag = False
    if spec["flag"]:
        value, how, f = spec["limits"]["limit 1"][3]
        flag = rng.random() < 0.5 and not (flag_free and _holds(how, value, f))
    return given, flag


def case_of(p, spec, given, flag, held, extra=None):
    c = ef.Case.begin(p, about="generated case")
    src = c.source("generated")
    for x, (lo, hi) in sorted(given.items()):
        h = held.get(x, ef.SURE)
        if lo == hi:
            c.amount(x, text(spec, x, lo), on=[src], held=h)
        else:
            c.amount(x, between=(text(spec, x, lo), text(spec, x, hi)), on=[src], held=h)
    if extra is not None:
        x, (lo, hi) = extra
        more = c.source("a second form")
        if lo == hi:
            c.amount(x, text(spec, x, lo), on=[more], held=ef.UNSURE)
        else:
            c.amount(x, between=(text(spec, x, lo), text(spec, x, hi)), on=[more], held=ef.UNSURE)
    if flag:
        c.given("the flag is raised", on=[src], held=ef.SURE)
    return c


def _named(record):
    """The amounts and definitions named anywhere in the grounds and clashes of a record."""
    out = set()

    def walk(x):
        if isinstance(x, dict):
            for a in x.get("amounts", []) or []:
                if isinstance(a, dict) and "amount" in a:
                    out.add(("amount", a["amount"]))
            for d in x.get("definitions", []) or []:
                if isinstance(d, dict) and "number" in d:
                    out.add(("definition", d["number"]))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk([record.get("grounds"), record.get("clashes")])
    return out


def answers(p, spec, c):
    body, out = ef.Body([p]), {}
    for q in questions(spec):
        a = body.ask(ef.IsItSo(q), standing_in=p, case=c)
        out[q] = (a.outcome, a.holds, tuple(a.firmness or ()), _named(a.record()))
    return out


def rows_of(spec, given):
    """The definitions and the ranges as the oracle's rows."""
    rows = []
    for d, (terms, const) in spec["defs"].items():
        c = {x: -q for x, q in terms.items()}
        c[d] = c.get(d, Fraction(0)) + 1
        rows.append((c, -const, "="))
    for x, (lo, hi) in given.items():
        rows += [({x: Fraction(1)}, -lo, "=")] if lo == hi else [({x: Fraction(1)}, -hi, "<="),
                                                                  ({x: Fraction(-1)}, lo, "<=")]
    return rows


def _fits(spec, x, lo, hi):
    """Whether a range can be written exactly in the unit of `x`."""
    return all(Fraction(v).denominator == 1 for v in (lo, hi)) if spec["units"][x] == "date" else all(
        set(_factors(Fraction(v).denominator)) <= {2, 5} for v in (lo, hi))


def _factors(n):
    out, d = [], 2
    while n > 1:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1
    return out


class Invariants(unittest.TestCase):
    """Each failure prints the seed of its case; `python -B -m unittest` reruns them all."""

    def _run(self, name, one):
        counted = skipped = seed = 0
        kinds = {}
        while counted < CASES:
            seed += 1
            rng = random.Random(SEED * 1000 + seed)
            spec = generate(rng)
            got = one(rng, spec, "%s seed %d" % (name, SEED * 1000 + seed))
            if got is None:
                skipped += 1
                continue
            counted += 1
            for k in got:
                kinds[k] = kinds.get(k, 0) + 1
        print("\ncounts %s %d cases, no failure (seeds %d to %d; %d drawn and passed over, having no amount to add); "
              "outcomes before: %s" % (name, counted, SEED * 1000 + 1, SEED * 1000 + seed, skipped,
                                       dict(sorted(kinds.items()))))

    def test_i_a_fact_already_settled_changes_nothing(self):
        def one(rng, spec, label):
            p = build(spec, rng)
            clash = rng.random() < 0.15
            given, flag = draw(rng, spec, clash=clash)
            held = {x: rng.choice(FIRM) for x in given}
            rows = rows_of(spec, given)
            stands = bounds(rows, spec["names"][0]) is not None
            extra = None
            for x in rng.sample(spec["names"], len(spec["names"])):
                if x in given:
                    continue
                if not stands:
                    v = spec["world"][x]
                    extra = (x, (v, v + rng.randint(0, 40)))
                    break
                b = bounds(rows, x)
                if b is None or b[0] is None or b[1] is None:
                    continue
                lo, hi = b
                wider = rng.random() < 0.5
                lo, hi = (lo - rng.randint(0, 40), hi + rng.randint(0, 40)) if wider else (lo, hi)
                if _fits(spec, x, lo, hi):
                    extra = (x, (lo, hi))
                    break
            if extra is None:
                return None
            before = answers(p, spec, case_of(p, spec, given, flag, held))
            wanting = {q for q, b in before.items() if b[0] == ef.PIECE_WANTING}
            # the oracle and the library agree whether the amounts can stand
            if not stands:
                self.assertEqual(wanting, set(before), "%s: the amounts cannot stand" % label)
            elif not flag:
                self.assertEqual(wanting, set(), "%s: the amounts can stand" % label)
            self.feasible[stands] = self.feasible.get(stands, 0) + 1
            after = answers(p, spec, case_of(p, spec, given, flag, held, extra))
            names = {d.number: {d.amount} | {p.amount_of(h).phrase for _, h, _ in d.terms if h}
                     for d in p.definitions}
            for q in before:
                b, a = before[q], after[q]
                if b[0] == ef.PIECE_WANTING:
                    # anything follows from a case that cannot stand, so the fact added can make a second set that
                    # cannot stand together, and the set named may change; the outcome may not
                    self.assertEqual(a[:2], b[:2], "%s, question %r: %r then %r" % (label, q, b[:2], a[:2]))
                    continue
                self.assertEqual(a[:3], b[:3], "%s, question %r: %r then %r" % (label, q, b[:3], a[:3]))
                new = a[3] - b[3] - {("amount", extra[0])}
                # a definition newly named is one that joins the fact added to the rest
                reach, links = {extra[0]}, {n for kind, n in new if kind == "definition"}
                grew = True
                while grew:
                    grew = False
                    for n in sorted(links):
                        if names[n] & reach and not names[n] <= reach:
                            reach |= names[n]
                            grew = True
                self.assertTrue(all(kind == "definition" and names[n] & reach for kind, n in new),
                                "%s, question %r: grounds %r then %r" % (label, q, b[3], a[3]))
                if new:
                    self.swapped.add(label)
            return [b[0] for b in before.values()]
        self.swapped, self.feasible = set(), {}
        self._run("(i)", one)
        print("counts: cases whose amounts can stand, by the oracle, and the library agreeing: %d; cannot: %d" % (
            self.feasible.get(True, 0), self.feasible.get(False, 0)))
        print("counts: cases in which a definition joining the fact added is named and was not before: %d"
              % len(self.swapped))

    def test_ii_a_figure_and_a_range_around_it_answer_alike(self):
        def one(rng, spec, label):
            p = build(spec, rng)
            worked = [d for d in spec["defs"]]
            d = rng.choice(worked)
            given, flag = draw(rng, spec, leave_out=(d,))
            if bounds(rows_of(spec, given), d) != (spec["world"][d], spec["world"][d]):
                for x in spec["names"]:                 # give every amount it is not worked out from exactly
                    if x not in spec["defs"]:
                        given[x] = (spec["world"][x], spec["world"][x])
                if bounds(rows_of(spec, given), d) != (spec["world"][d], spec["world"][d]):
                    return None
            v = spec["world"][d]
            lo, hi = v - rng.randint(0, 100), v + rng.randint(1, 100)
            if rng.random() < 0.5:
                lo, hi = (v - rng.randint(1, 100), v) if rng.random() < 0.5 else (lo, hi)
            exact = answers(p, spec, case_of(p, spec, dict(given, **{d: (v, v)}), flag, {}))
            wide = answers(p, spec, case_of(p, spec, dict(given, **{d: (lo, hi)}), flag, {}))
            for q in exact:
                self.assertEqual(wide[q][:2], exact[q][:2], "%s, question %r, %s given as %s and as %s to %s" % (
                    label, q, d, v, lo, hi))
            return [x[0] for x in exact.values()]
        self._run("(ii)", one)

    def test_iii_a_range_the_case_meets_keeps_what_followed_always(self):
        def one(rng, spec, label):
            p = build(spec, rng)
            given, flag = draw(rng, spec, flag_free=True)
            free = [x for x in spec["names"] if x not in given]
            if not free:
                return None
            x = rng.choice(free)
            v = spec["world"][x]
            lo, hi = (v, v) if rng.random() < 0.3 else (v - rng.randint(0, 100), v + rng.randint(0, 100))
            before = answers(p, spec, case_of(p, spec, given, flag, {}))
            after = answers(p, spec, case_of(p, spec, dict(given, **{x: (lo, hi)}), flag, {}))
            for q in before:
                self.assertNotEqual(before[q][0], ef.PIECE_WANTING, "%s: the world's figures meet the case" % label)
                self.assertNotEqual(after[q][0], ef.PIECE_WANTING, "%s: the world's figures meet the case" % label)
                if before[q][1] == ef.ALWAYS and before[q][0] in (ef.FOLLOWS, ef.DENIAL_FOLLOWS):
                    self.assertEqual(after[q][:2], before[q][:2], "%s, question %r, %s given as %s to %s" % (
                        label, q, x, lo, hi))
            return [b[0] for b in before.values()]
        self._run("(iii)", one)


if __name__ == "__main__":
    unittest.main()
