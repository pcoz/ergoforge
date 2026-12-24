# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""limits that share amounts, every thing asked of, against the oracle. python -B amounts_together.py FIRST COUNT"""
import pathlib
import random
import sys
import time
from fractions import Fraction as F

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2]), str(pathlib.Path(__file__).resolve().parent)]
import oracle_amounts as O                # noqa: E402
import ergoforge as E                # noqa: E402

HOWS = [E.OVER, E.AT_LEAST, E.UNDER, E.AT_MOST, E.EQUAL]


def make(seed):
    r = random.Random("am2-%d" % seed)
    amounts = ["the amount %s" % x for x in "pqr"[:r.randint(1, 3)]]
    p = E.Piece.begin("seed %d" % seed, "nobody")
    src = p.source("the generator")
    for a in amounts:
        p.amount(a, "pound")
    names, limits = [], []
    for i in range(r.randint(2, 5)):
        use = r.sample(amounts, r.randint(1, min(2, len(amounts))))
        c = {a: F(r.choice([1, 1, 1, 2, -1])) for a in use}
        k, how, name = F(r.randint(-4, 4)), r.choice(HOWS), "limit %d is met" % i
        left = " + ".join("%d * {%s}" % (q, a) if q > 0 else "0 pound - {%s}" % a for a, q in c.items())
        p.limit(name, left, how, "%d pound" % k if k >= 0 else "0 pound - %d pound" % -k)
        names.append(name)
        limits.append((how, c, -k))
    names += ["plain thing %d" % i for i in range(r.randint(1, 8 - len(names)))]
    for n in names:
        p.thing(n)
    always, normally = [], {}
    for _ in range(r.randint(1, 5)):
        x, y = r.sample(range(len(names)), 2)
        px, py, kind = r.random() < .75, r.random() < .75, r.choice([E.SUFFICIENT_FOR, E.SUFFICIENT_FOR, E.CANNOT_BOTH])
        holds = r.choice([E.ALWAYS, E.ALWAYS, E.NORMALLY])
        say = lambda t, v: names[t] if v else E.Not(names[t])
        st = p.state(kind=kind, holds=holds, on=src, held=E.SURE, this=say(x, px), that=say(y, py)).confirm()
        test = (lambda w, x=x, y=y, px=px, py=py: w[x] != px or w[y] == py) if kind == E.SUFFICIENT_FOR else (
            lambda w, x=x, y=y, px=px, py=py: not (w[x] == px and w[y] == py))
        if holds == E.ALWAYS:
            always.append(test)
        else:
            normally[st.prop_key()] = test           # the same proposition twice is broken once
    case, given, facts = E.Case.begin(p, "a case"), {}, []
    s = case.source("the case")
    for a in amounts:
        u = r.random()
        if u < .3:
            v = F(r.randint(-5, 5))
            given[a] = (v, v)
            case.amount(a, "%d pound" % v, on=s, held=E.SURE)
        elif u < .55:
            lo, hi = sorted((F(r.randint(-5, 5)), F(r.randint(-5, 5))))
            given[a] = (lo, hi)
            case.amount(a, between=("%d pound" % lo, "%d pound" % hi), on=s, held=E.SURE)
    for t in range(len(names)):
        if r.random() < .15:
            v = r.random() < .5
            facts.append((t, v))
            case.given(names[t] if v else E.Not(names[t]), on=s, held=E.SURE)
    p.confirm("nobody")
    return p, case, names, limits, given, facts, always, list(normally.values())


def run(first, count):
    bad, asked, kinds, t0 = [], 0, {}, time.time()
    for seed in range(first, first + count):
        p, case, names, limits, given, facts, always, normally = make(seed)
        rows = O.completions(len(names), limits, given, facts, always, normally)
        body = E.Body([p])
        for t, n in enumerate(names):
            a = body.ask(E.WhatWouldSettle(n), p, case)
            asked += 1
            got = (a.outcome, a.holds)
            want = O.outcome(rows, t) if rows else ("PIECE_WANTING", None)
            if rows and want[0] == "OPEN":
                free = [x for x in range(len(names)) if len({w[x] for w, _ in rows}) == 2]
                sets = {frozenset(names.index(p.thing_of(h).phrase) for _, h in s) for s in a.open.surely}
                if a.open.complete and {s for s in sets} != O.settling(rows, t, range(len(names))):
                    got += ("sets", sorted(map(sorted, sets)))
                    want += ("sets", sorted(map(sorted, O.settling(rows, t, range(len(names))))))
            kinds[want[0]] = kinds.get(want[0], 0) + 1
            if got != want:
                bad.append((seed, n, got, want))
    return bad, asked, kinds, time.time() - t0


if __name__ == "__main__":
    bad, asked, kinds, took = run(int(sys.argv[1]), int(sys.argv[2]))
    print("%d questions, %d different, %.0f s, %s" % (asked, len(bad), took, kinds))
    for b in bad[:12]:
        print(b)
