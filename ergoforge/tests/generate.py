# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Small random pieces, cases and joints, built through the library's calls."""
import random

import ergoforge as I

KINDS = [I.FOLLOWS_FROM, I.FOLLOWS_FROM, I.SUFFICIENT_FOR, I.KIND_OF, I.REQUIRED_FOR, I.DEFINED_AS, I.GOES_WITH,
         I.BRINGS_ABOUT, I.CANNOT_BOTH, I.ONE_OF, I.AT_LEAST_ONE]
HOLDS = [I.ALWAYS, I.ALWAYS, I.NORMALLY, I.NORMALLY, I.NORMALLY, I.POSSIBLY]
HOWS = [I.A_GIVES_B, I.B_GIVES_A, I.EACH_EXACTLY, I.NOT_BOTH, I.A_GIVES_B, I.B_GIVES_A, I.LOOK_ALIKE_ONLY]


def _lit(rng, name):
    return I.Not(name) if rng.random() < 0.35 else name


def piece(rng, prefix, n_things=3, n_statements=(3, 5), dup=0.2, exc=0.25, name=None):
    names = ["%s%d" % (prefix, i) for i in range(1, n_things + 1)]
    p = I.Piece.begin(about=name or "piece %s" % prefix, by="generated")
    srcs = [p.source("source %s%d" % (prefix, i)) for i in (1, 2)]
    for nm in names:
        p.thing(nm)
    for _ in range(rng.randint(*n_statements)):
        k = rng.choice(KINDS)
        h = rng.choice(HOLDS)
        held = rng.choice(I.FIRMNESS)
        on = rng.sample(srcs, rng.choice((1, 2)))
        kw = {}
        if k in (I.ONE_OF, I.AT_LEAST_ONE):
            kw["among"] = [_lit(rng, x) for x in rng.sample(names, rng.choice((2, 3)))]
            used = set()
        else:
            this = rng.sample(names, rng.choice((1, 1, 2)))
            rest = [x for x in names if x not in this]
            if not rest:
                this = this[:1]
                rest = [x for x in names if x not in this]
            that = rng.choice(rest)
            kw["this"] = [_lit(rng, x) for x in this]
            kw["that"] = _lit(rng, that)
            used = set(this) | {that}
        free = [x for x in names if x not in used] if k not in (I.ONE_OF, I.AT_LEAST_ONE) else []
        if free and rng.random() < exc:
            kw["except_when"] = _lit(rng, rng.choice(free))
            kw["if_unknown"] = rng.choice(I.IF_UNKNOWN)
        s = p.state(kind=k, holds=h, on=on, held=held, **kw)
        s.confirm()
        if rng.random() < dup:
            s2 = p.state(**dict(s._args(), on=[rng.choice(srcs)], held=rng.choice(I.FIRMNESS)))
            s2.confirm()
    p.confirm(by="generated")
    return p


def case(rng, p, n=(0, 2)):
    c = I.Case.begin(p, about="a case")
    src = c.source("observed")
    names = [t.phrase for t in p.things]
    for x in rng.sample(names, min(len(names), rng.randint(*n))):
        c.given(_lit(rng, x), on=[src], held=rng.choice(I.FIRMNESS))
    return c


def joint(rng, A, B, n=(1, 2), conditional=0.2, bringing=0.0):
    J = I.Joint.begin(A, B, by="a generated joiner")
    na, nb = [t.phrase for t in A.things], [t.phrase for t in B.things]
    for _ in range(rng.randint(*n)):
        a, b = rng.choice(na), rng.choice(nb)
        kw = {}
        if rng.random() < conditional:
            if rng.random() < 0.5:
                kw["only_when"] = _lit(rng, rng.choice([x for x in na if x != a] or na))
                kw["only_when_in"] = "a"
            else:
                kw["only_when"] = _lit(rng, rng.choice([x for x in nb if x != b] or nb))
                kw["only_when_in"] = "b"
        carries = [I.WHAT_FOLLOWS] + ([I.WHAT_BRINGS_ABOUT] if rng.random() < bringing else [])
        J.correspond(a=_lit(rng, a), b=_lit(rng, b), how=rng.choice(HOWS), why="generated",
                     held=rng.choice(I.FIRMNESS), carries=carries, **kw)
    J.confirm(by="a generated joiner")
    return J
