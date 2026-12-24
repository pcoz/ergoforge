# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Shared by the tests of the crossings."""
import itertools
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(os.path.dirname(HERE))]

import ergoforge as I                              # noqa: E402
from ergoforge import crossings as X               # noqa: E402
from ergoforge import questions as Q               # noqa: E402
from ergoforge import reason as R                  # noqa: E402
from ergoforge import search as S                  # noqa: E402
import generate_size as G                          # noqa: E402


def random_part(rng):
    """(part, values, strict clauses, [(key, clause)]): a few things, some of three values; keys repeat."""
    n = rng.randint(2, 8)
    doms = [("a", "b", "c") if rng.random() < 0.25 else (True, False) for _ in range(n)]

    def lit():
        v = rng.randrange(n)
        return v, rng.choice(doms[v]), rng.random() < 0.5

    def clause():
        return tuple(lit() for _ in range(rng.randint(1 if rng.random() < 0.15 else 2, 3)))
    hard = [clause() for _ in range(rng.randint(0, n + 2))]
    soft = [("k%d" % rng.randint(0, 4), clause()) for _ in range(rng.randint(0, 7))]
    return S.Part(list(range(n)), doms, hard, soft, sorted({k for k, _ in soft})), doms, hard, soft


def listed(doms, hard, soft):
    """{(thing, value): fewest broken}, by going through every completion."""
    def holds(c, e):
        return any((e[v] == x) == so for v, x, so in c)
    best = {}
    for e in itertools.product(*doms):
        if all(holds(c, e) for c in hard):
            r = len({k for k, c in soft if not holds(c, e)})
            for v, x in enumerate(e):
                best[v, x] = min(best.get((v, x), r), r)
    return best


def world(p, facts, drop=None):
    c = I.Case.begin(p, about="a case")
    src = c.source("seen")
    for i, (h, so) in enumerate(facts):
        if i != drop:
            c.given(h if so else I.Not(h), on=[src], held=I.SURE)
    return c


def answers(p, case, method, most=None):
    """({thing: outcome}, not reached, seconds, {"searched", "swept", "too wide"}): every yes-or-no thing asked, the problem set up apart.
    After `most` seconds no further question is begun, and those left count as not reached."""
    X.CROSSINGS = method
    system = I.Body([p])._system(p, case, False)
    got, missed, used, spent = {}, 0, set(), 0.0
    for t in p.things:
        if most is not None and spent > most:
            missed += 1
            continue
        lit = Q.Lit(t.handle, True, True)
        t0 = time.perf_counter()
        try:
            system.withhold, _ = Q._withhold_for(system, t.handle)
            comp, ids = system.component({(0, t.handle)})
            sp = system.space(comp, ids)
            got[t.handle] = sp.outcome(Q._test(lit))
            for part in sp.space._comps.values():
                if method == "auto":
                    used.add("too wide" if part.case is False else "swept" if part.swept else "searched")
        except R.Unreached:
            missed += 1
        spent += time.perf_counter() - t0
    X.CROSSINGS = "auto"
    return got, missed, spent, used


def standing_body(rng, size, share=8, tries=60):
    """(piece, facts) whose facts can stand with it, or None."""
    p = G.realistic(rng, size)
    low = [t.phrase for t in p.things][:size // 3]
    for _ in range(tries):
        facts = [(h, rng.random() < 0.7) for h in rng.sample(low, size // share)]
        got, missed, _, _ = answers(p, world(p, facts), "auto")
        if got and not missed and not any(v[0] == I.PIECE_WANTING for v in got.values()):
            return p, facts
    return None
