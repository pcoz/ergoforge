# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Whether a "what if" is refused for reaching a thing worked out from amounts does not depend on the day.

Each seed gives a piece with one or two amounts, limits on them (each a thing that is so or not so, worked out
from the amounts), other things, and statements of what brings about what, some of which bring about a thing that is
a limit. The same facts are given on three days that differ only in their amounts: every amount given as a figure,
none given, and some given (one of two amounts; for a piece of one amount, that amount given as a range). Every
"what if" from one thing to another is asked on each day. Wherever each of the three days stands, whether the
answer is the refusal for reaching a thing worked out from amounts must be the same on all three.

CHECK_SEEDS gives a smaller count for a trial; CHECK_OUT the folder for the progress file and the failures.
"""
import random
import unittest
from collections import Counter

import ergoforge as ef
import generated_checks as G

FIRST_SEED = 121000
SEEDS = 100

AMOUNTS = ["the temperature", "the pressure"]
PLAIN = ["switch %d is on" % i for i in range(1, 5)]
LIMITS = ["mark %d is passed" % i for i in range(1, 4)]
SIGNS = [ef.OVER, ef.AT_LEAST, ef.UNDER, ef.AT_MOST]
OTHER_KINDS = [ef.FOLLOWS_FROM, ef.REQUIRED_FOR, ef.CANNOT_BOTH, ef.GOES_WITH, ef.DEFINED_AS]


def refused_for_amounts(answer):
    """Whether an answer to a "what if" is the refusal for a change that would reach a thing worked out from
    amounts. Read from what an answer reports of a refusal: its outcome (NOT_REACHED, a question not answered) and
    its explanation, which says the change would be to something worked out from amounts."""
    explanation = (answer.record().get("explanation") or "").lower()
    return answer.outcome == ef.NOT_REACHED and "worked out from amounts" in explanation


class Spec:
    def __init__(self, seed):
        rng = random.Random(seed)
        self.seed = seed
        self.amounts = AMOUNTS[:rng.choice((1, 2, 2))]
        self.limits = []
        for phrase in LIMITS[:rng.randint(1, 3)]:
            parts = rng.sample(self.amounts, rng.randint(1, len(self.amounts)))
            left = " + ".join(("{%s}" % a) if rng.random() < 0.7 else ("2 * {%s}" % a) for a in parts)
            self.limits.append((phrase, left, rng.choice(SIGNS), "%d degree" % rng.randint(20, 80)))
        self.plain = PLAIN[:rng.randint(2, 4)]
        lims = [l[0] for l in self.limits]
        everything = self.plain + lims
        self.statements = []
        for _ in range(rng.randint(2, 5)):
            causes = rng.sample(self.plain, 1) if rng.random() < 0.85 or not lims else rng.sample(lims, 1)
            if rng.random() < 0.3 and len(self.plain) > 1:
                causes = rng.sample(self.plain, 2)
            effects = [x for x in (lims if rng.random() < 0.55 else self.plain) if x not in causes] or \
                [x for x in everything if x not in causes]
            self.statements.append(G.St(ef.BRINGS_ABOUT, rng.choice((ef.ALWAYS, ef.ALWAYS, ef.NORMALLY, ef.NORMALLY, ef.POSSIBLY)),
                                        rng.choice(ef.FIRMNESS), this=[(x, True) for x in causes],
                                        that=(rng.choice(effects), rng.random() < 0.85), src=rng.randrange(2)))
        for _ in range(rng.randint(0, 2)):
            self.statements.append(G.random_statement(rng, everything, OTHER_KINDS, exception=0.0))
        self.facts = []
        for x in rng.sample(self.plain, rng.randint(0, 2)):
            self.facts.append((x, rng.random() < 0.6))
        if rng.random() < 0.35:
            self.facts.append((rng.choice(lims), rng.random() < 0.5))
        figures = {a: rng.randint(0, 100) for a in self.amounts}
        if len(self.amounts) == 2:
            keep = rng.choice(self.amounts)
            some = [(keep, figures[keep], figures[keep])]
        else:
            low = rng.randint(0, 60)
            some = [(self.amounts[0], low, low + rng.randint(5, 40))]
        self.days = [("every amount given", [(a, v, v) for a, v in figures.items()]),
                     ("no amount given", []),
                     ("some amounts given", some)]

    def words(self):
        def lit(l):
            return l[0] if l[1] else "not " + l[0]
        return {"amounts": self.amounts,
                "limits": ["%s: %s %s %s" % l for l in self.limits],
                "statements": [s.words() for s in self.statements],
                "facts": [lit(f) for f in self.facts],
                "days": {d: ["%s %s" % (a, lo if lo == hi else "between %s and %s" % (lo, hi)) for a, lo, hi in g]
                         for d, g in self.days}}


def build(spec):
    p = ef.Piece.begin(about="a machine", by="generated")
    srcs = [p.source("the manual"), p.source("the engineer")]
    for a in spec.amounts:
        p.amount(a, "degree")
    for phrase, left, how, right in spec.limits:
        p.limit(phrase, left, how, right)
    for x in spec.plain:
        p.thing(x)
    for st in spec.statements:
        G.state(p, srcs, st)
    p.confirm(by="generated")
    cases = []
    for about, given in spec.days:
        c = ef.Case.begin(p, about=about)
        src = c.source("the log")
        for x, so in spec.facts:
            c.given(x if so else ef.Not(x), on=[src], held=ef.SURE)
        for a, lo, hi in given:
            if lo == hi:
                c.amount(a, "%d degree" % lo, on=[src], held=ef.SURE)
            else:
                c.amount(a, between=("%d degree" % lo, "%d degree" % hi), on=[src], held=ef.SURE)
        cases.append(c)
    return p, cases


def judge(spec, log):
    S = Counter()
    p, cases = build(spec)
    body = ef.Body([p])
    things = [t.phrase for t in p.things]
    standing = []
    for (about, _), c in zip(spec.days, cases):
        stands = body.ask(ef.IsItSo(things[0]), standing_in=p, case=c).outcome != ef.PIECE_WANTING
        standing.append(stands)
        S["days that stand" if stands else "days that do not stand"] += 1
    for change in things:
        for x in things:
            if x == change:
                continue
            S["questions"] += 1
            seen = []
            for (about, _), c, stands in zip(spec.days, cases, standing):
                a = body.ask(ef.WhatIf(change, about=x), standing_in=p, case=c)
                S["outcome " + a.outcome] += 1
                if stands:
                    seen.append((about, refused_for_amounts(a), a.outcome, a.holds,
                                 a.record().get("explanation")))
            if len(seen) < 2:
                S["fewer than two days stand"] += 1
                continue
            kinds = {r for _, r, _, _, _ in seen}
            if kinds == {True}:
                S["refused on every day that stands"] += 1
            elif kinds == {False}:
                S["answered on every day that stands"] += 1
            else:
                S["differing"] += 1
                S["failures"] += 1
                log.failure({"seed": spec.seed, "kind": "refused on some days and not on others",
                             "question": "What if %s, %s?" % (change, x),
                             "days": [{"day": d, "refused for amounts": r, "outcome": o, "holds": h,
                                       "explanation": e} for d, r, o, h, e in seen],
                             "spec": spec.words(), "piece read back": p.say(),
                             "cases read back": [c.say() for c in cases]})
    return S


CLASSES = ("refused on every day that stands", "answered on every day that stands", "days that do not stand")


class SelfCheck(unittest.TestCase):
    def test_motor(self):
        """A motor, with the temperature given as 20 degrees: the "what if" reaches a thing worked out from
        the temperature and is refused, and the reader sees the refusal. Without amounts, an ordinary answer is
        not read as one."""
        m = ef.Piece.begin(about="a motor", by="the author")
        ms = m.source("the manual")
        m.amount("the temperature", "degree")
        m.thing("the motor is switched on")
        m.thing("the fan runs")
        m.limit("the temperature is high", "{the temperature}", ef.OVER, "50 degree")
        m.state(kind=ef.BRINGS_ABOUT, when=["the motor is switched on"], then="the temperature is high",
                holds=ef.ALWAYS, on=[ms], held=ef.SURE).confirm()
        m.state(kind=ef.BRINGS_ABOUT, when=["the motor is switched on"], then="the fan runs",
                holds=ef.ALWAYS, on=[ms], held=ef.SURE).confirm()
        m.confirm(by="the author")
        known = ef.Case.begin(m, about="known")
        known.amount("the temperature", "20 degree", on=[known.source("the gauge")], held=ef.SURE)
        body = ef.Body([m])
        a = body.ask(ef.WhatIf("the motor is switched on", about="the temperature is high"), standing_in=m,
                     case=known)
        self.assertTrue(refused_for_amounts(a), (a.outcome, a.record().get("explanation")))
        plain = ef.Piece.begin(about="a fan", by="the author")
        src = plain.source("the manual")
        plain.state(kind=ef.BRINGS_ABOUT, when=["the switch is on"], then="the fan runs", holds=ef.ALWAYS, on=[src],
                    held=ef.SURE).confirm()
        plain.confirm(by="the author")
        a = ef.Body([plain]).ask(ef.WhatIf("the switch is on", about="the fan runs"), standing_in=plain)
        self.assertEqual(a.outcome, ef.FOLLOWS)
        self.assertFalse(refused_for_amounts(a))


class WhatIfDoesNotVary(unittest.TestCase):
    def test_three_days(self):
        out = G.out_dir("check-what-if-")
        log = G.Log(out, "what-if")
        T = Counter()
        n = 0
        for seed in G.seeds(FIRST_SEED, SEEDS):
            S = judge(Spec(seed), log)
            T.update(S)
            log.seed(seed, S)
            n += 1
        report = ["", "What if, on three days: %d pieces (seeds from %d), %d questions, written to %s" % (
            n, FIRST_SEED, T["questions"], out),
            "  outcomes: " + ", ".join("%s %d" % (k[len("outcome "):], v) for k, v in sorted(T.items())
                                       if k.startswith("outcome ")),
            "  refused on every day that stands %d, answered on every day that stands %d, differing %d; "
            "fewer than two days stand %d" % (T[CLASSES[0]], T[CLASSES[1]], T["differing"],
                                              T["fewer than two days stand"]),
            "  days that stand %d, days that do not stand %d" % (T["days that stand"], T["days that do not stand"]),
            "  failures: %d" % T["failures"]]
        print("\n".join(report))
        log.line("\n".join(report))
        for k in CLASSES:
            self.assertGreater(T[k], 0, "nothing fell in the class '%s': the generator must be widened" % k)
        self.assertEqual(T["failures"], 0, "see %s" % log.failures_path)


if __name__ == "__main__":
    unittest.main()
