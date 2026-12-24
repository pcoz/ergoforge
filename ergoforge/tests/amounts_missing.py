# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The amounts an open answer asks for, and their holes, against the oracle. python -B amounts_missing.py FIRST COUNT"""
import itertools
import re
import sys
import time
from fractions import Fraction as F

import amounts_together as G
import oracle_amounts as O
import ergoforge as E


def span(words):
    figs = [F(x.replace(",", "").split()[0]) for x in re.findall(r"-?[\d,]+(?:\.\d+|/\d+)?", words)]
    if words.startswith("exactly"):
        return [figs[0]] * 3
    if words.startswith("below"):
        return [figs[0] - F(1, 7), figs[0] - 2, figs[0] - 90]
    if len(figs) == 1:
        return [figs[0] + F(1, 7), figs[0] + 2, figs[0] + 90]
    d = figs[1] - figs[0]
    return [figs[0] + d / 9, figs[0] + d / 2, figs[1] - d / 9]


def run(first, count):
    from ergoforge import hole_form_pin
    hole_form_pin.holeform()
    import holeform.form as form
    bad, n = [], {"open": 0, "holes": 0, "rows": 0, "left out": 0, "sets": 0}
    for seed in range(first, first + count):
        p, case, names, limits, given, facts, always, normally = G.make(seed)
        rows = O.completions(len(names), limits, given, facts, always, normally)
        if not rows:
            continue
        body = E.Body([p])
        ph = {a.handle: a.phrase for a in p.amounts}

        def at(t, more):
            r = O.completions(len(names), limits, {**given, **more}, facts, always, normally)
            return O.outcome(r, t) if r else None
        for t, name in enumerate(names):
            a = body.ask(E.WhatWouldSettle(name), p, case)
            if a.outcome != "OPEN":
                continue
            n["open"] += 1
            want = {p.thing_of(x[1]).phrase: {ph[h] for h, _ in need} for x, need in E.questions.amounts_wanted(a)}
            for x, need in want.items():
                real = {h for h in limits[names.index(x)][1] if h not in given or given[h][0] != given[h][1]}
                if need != real:
                    bad.append((seed, name, "b", x, need, real))
            for s in a.open.surely:
                s = [p.thing_of(h).phrase for _, h in s]
                if all(x in want for x in s):
                    n["sets"] += 1
                    hs = sorted(set().union(*[want[x] for x in s]))
                    for vals in itertools.product((-3, 0, 2), repeat=len(hs)):
                        more = {h: (F(v), F(v)) for h, v in zip(hs, vals) if h not in given or given[h][0] <= v <= given[h][1]}
                        if len(more) == len(hs):
                            o = at(t, more)
                            if o and o[0] == "OPEN" and E.questions.figures_say_more(a):
                                n["said it may stay open"] = n.get("said it may stay open", 0) + 1
                            elif o and o[0] == "OPEN":
                                bad.append((seed, name, "a", s, vals))
            for h in a.missing_amounts():
                n["holes"] += 1
                if form.validate(h):
                    bad.append((seed, name, "d", h))
                if isinstance(h["each_value"], dict):
                    continue
                x, said = h["thing"], {r["range"]: (r["outcome"], r["holds"]) for r in h["each_value"]}
                from ergoforge.holes import _ranges
                handle = p.find_amount(x).handle
                for words, _ in _ranges(a, 0, handle):
                    for v in span(words):
                        if x in given and not given[x][0] <= v <= given[x][1]:
                            continue
                        o = at(t, {x: (v, v)})
                        if o is None:
                            continue
                        o = None if o[0] == "OPEN" else ("yes" if o[0] == "FOLLOWS" else "no", o[1])
                        n["rows" if words in said else "left out"] += 1
                        if said.get(words) != o:
                            bad.append((seed, name, "c", x, words, str(v), said.get(words), o))
    return bad, n


if __name__ == "__main__":
    t = time.time()
    bad, n = run(int(sys.argv[1]), int(sys.argv[2]))
    print(n, len(bad), "wrong, %.0f s" % (time.time() - t))
    for b in bad[:8]:
        print(str(b)[:600])
