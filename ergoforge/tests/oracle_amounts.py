# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The oracle for amounts, written apart from ergoforge/amounts.py.

Whether some amounts bring a way of falling about is decided by taking the amounts out one at a time (Fourier and
Motzkin), in exact fractions. Nothing of certified-maths and nothing of ergoforge is used here."""
import itertools
from fractions import Fraction as F


def meets(rows):
    """rows: [(coefficients, constant, strict)], each sum + constant <= 0, or < 0 where strict."""
    rows = [(dict(c), F(k), s) for c, k, s in rows]
    for v in sorted({x for c, _, _ in rows for x in c}):
        up = [r for r in rows if r[0].get(v, 0) > 0]
        down = [r for r in rows if r[0].get(v, 0) < 0]
        rows = [r for r in rows if not r[0].get(v, 0)]
        for (c1, k1, s1), (c2, k2, s2) in itertools.product(up, down):
            a, b = F(1) / c1[v], F(-1) / c2[v]
            c = {x: a * c1.get(x, 0) + b * c2.get(x, 0) for x in set(c1) | set(c2) if x != v}
            rows.append(({x: q for x, q in c.items() if q}, a * k1 + b * k2, s1 or s2))
        rows = list({(tuple(sorted(c.items())), k, s): (c, k, s) for c, k, s in rows}.values())
    return all(k < 0 if s else k <= 0 for _, k, s in rows)


def ways(how, so, c, k):
    """The rows for sum + k `how` 0 being so, or not so; two ways where it is "not equal"."""
    up, down = (dict(c), k), ({x: -q for x, q in c.items()}, -k)
    if how == "equal to":
        return [[up + (False,), down + (False,)]] if so else [[up + (True,)], [down + (True,)]]
    if how in ("more than", "at most"):
        return [[down + (True,)]] if so == (how == "more than") else [[up + (False,)]]
    return [[down + (False,)]] if so == (how == "at least") else [[up + (True,)]]


def brought_about(limits, fall, given):
    """limits: [(how, coefficients, constant)]; fall: so or not for each; given: {amount: (low, high)}."""
    box = []
    for a, (lo, hi) in given.items():
        box += [({a: F(1)}, -hi, False), ({a: F(-1)}, lo, False)]
    return any(meets(box + [r for w in pick for r in w])
               for pick in itertools.product(*[ways(h, s, c, k) for (h, c, k), s in zip(limits, fall)]))


def completions(n, limits, given, facts, always, normally):
    """Every way the n things can fall that the amounts, the facts and the "always" statements allow, with the number
    of "normally" statements it breaks. The first len(limits) things are the limits. A statement is a test of a way."""
    real = {f: brought_about(limits, f, given) for f in itertools.product((True, False), repeat=len(limits))}
    out = []
    for w in itertools.product((True, False), repeat=n):
        if real[w[:len(limits)]] and all(w[t] == v for t, v in facts) and all(s(w) for s in always):
            out.append((w, sum(not s(w) for s in normally)))
    return out


def outcome(rows, t):
    least = min(b for _, b in rows)
    for how, some in (("always", rows), ("normally", [r for r in rows if r[1] == least])):
        said = {w[t] for w, _ in some}
        if len(said) == 1:
            return ("FOLLOWS" if said.pop() else "DENIAL_FOLLOWS"), how
    return "OPEN", None


def settling(rows, t, unknown):
    """The smallest sets of unknown things whose being known settles t, however they fall."""
    def sure(s):
        for vals in itertools.product((True, False), repeat=len(s)):
            left = [r for r in rows if all(r[0][x] == v for x, v in zip(s, vals))]
            if left and outcome(left, t)[0] == "OPEN":
                return False
        return True
    found = []
    for size in range(1, len(unknown) + 1):
        for s in itertools.combinations(unknown, size):
            if not any(set(f) <= set(s) for f in found) and sure(s):
                found.append(s)
    return {frozenset(s) for s in found}
