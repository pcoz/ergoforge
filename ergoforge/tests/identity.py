# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The same questions put under the listing method and under the search, and the
whole of each answer's record compared."""
import json
import random

import ergoforge as I
from ergoforge import reason as R
from ergoforge import questions as Q


def _dump(x):
    return json.dumps(x, sort_keys=True, default=repr)


def _brings(piece):
    """Pairs (change, about) joined by a chain of "brings about"; and the literals some statement brings about."""
    edges = {}
    brought = []
    for st in piece.statements:
        if st.kind == I.BRINGS_ABOUT and st.reasoned():
            for x in st.this:
                for y in st.that:
                    edges.setdefault(x.h, set()).add(y.h)
            for y in st.that:
                if y not in brought:
                    brought.append(y)
    pairs = []
    for h in sorted(edges):
        seen, fr = set(), [h]
        while fr:
            u = fr.pop()
            for v in sorted(edges.get(u, ())):
                if v not in seen:
                    seen.add(v)
                    fr.append(v)
        for v in sorted(seen - {h}):
            pairs.append((h, v))
    return pairs, brought


def _target(piece, lit):
    t = piece.thing_of(lit.h)
    x = I.Is(t.phrase, lit.v) if t.values else t.phrase
    return x if lit.pos else I.Not(x)


def questions(piece, rng=None, whatif=True, accounts=True):
    """Every question form, for every thing (and every value of every listed thing)."""
    out = []
    for t in piece.things:
        targets = [t.phrase] if not t.values else [t.phrase] + [I.Is(t.phrase, v) for v in t.values]
        for x in targets:
            out.append(I.IsItSo(x))
            out.append(I.WhatWouldSettle(x))
            out.append(I.Why(x, so=True))
            out.append(I.Why(x, so=False))
            out.append(I.CouldItBe(x))
            if not isinstance(x, str) or not t.values:
                out.append(I.IsItSo(I.Not(x)))
                out.append(I.CouldItBe(I.Not(x)))
    pairs, brought = _brings(piece)
    if whatif:
        for h, v in pairs:
            a, b = piece.thing_of(h), piece.thing_of(v)
            ca = a.phrase if not a.values else I.Is(a.phrase, a.values[0])
            cb = b.phrase if not b.values else I.Is(b.phrase, b.values[-1])
            out.append(I.WhatIf(I.Not(ca), cb))
            out.append(I.WhatIf(ca, cb))
        if rng is not None and len(piece.things) >= 2:
            a, b = rng.sample(piece.things, 2)
            out.append(I.WhatIf(a.phrase if not a.values else I.Is(a.phrase, a.values[0]),
                                b.phrase if not b.values else I.Is(b.phrase, b.values[0])))
    if accounts:
        for lit in brought:
            out.append(I.WhatCouldAccountFor(_target(piece, lit)))
        if rng is not None and piece.things:
            t = rng.choice(piece.things)
            out.append(I.WhatCouldAccountFor(t.phrase if not t.values else I.Is(t.phrase, t.values[0])))
    return out


def answer(body, q, stand, case=None, across=False, method=None):
    old = R.METHOD
    if method is not None:
        R.METHOD = method
    try:
        try:
            a = body.ask(q, standing_in=stand, case=case, across=across)
            return a.record()
        except (KeyError, ValueError, TypeError) as e:
            return {"raised": type(e).__name__, "message": str(e)}
    finally:
        R.METHOD = old


def compare(body, qs, stand, case=None, across=False):
    """[(question, listing record, search record)] for every question whose records differ."""
    diffs = []
    for q in qs:
        a = _dump(answer(body, q, stand, case, across, "listing"))
        b = _dump(answer(body, q, stand, case, across, "search"))
        if a != b:
            diffs.append((q, a, b))
    return diffs


def compare_learning(piece, case, rng):
    """conclusions and learn, under both methods."""
    out = []
    for m in ("listing", "search"):
        old = R.METHOD
        R.METHOD = m
        try:
            c = Q.conclusions(piece, case)
            got = [_dump(sorted(((repr(k), v) for k, v in c.items())))]
            if case is not None and piece.things:
                t = piece.things[0]
                x = t.phrase if not t.values else I.Is(t.phrase, t.values[0])
                try:
                    _, withdrawn = Q.learn(case, x, on=[case.sources[0]] if case.sources else [case.source("seen")],
                                           held=I.SURE)
                    got.append(_dump(withdrawn))
                except (KeyError, ValueError, TypeError) as e:
                    got.append(repr(e))
            out.append(got)
        finally:
            R.METHOD = old
    return out[0] == out[1], out


def compare_readback(piece, case):
    from ergoforge import readback
    out = []
    for m in ("listing", "search"):
        old = R.METHOD
        R.METHOD = m
        try:
            out.append(readback.check(piece, case).say())
        finally:
            R.METHOD = old
    return out[0] == out[1], out
