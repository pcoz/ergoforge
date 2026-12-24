# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Whole answers and their parts, with what is kept and with everything worked afresh.

    python -B whole_answers_common.py judge FIRST COUNT      sets of statements, conflict or not, by both methods
    python -B whole_answers_common.py facts FIRST COUNT      what each fact alone would make of every open question
    python -B whole_answers_common.py answers FIRST COUNT    every question form on every thing, the whole records compared"""
import json
import random
import sys
import time

import settling_common as ST
import identity
import ergoforge as E
from ergoforge import judge
from ergoforge import questions as Q
from ergoforge import reason as R
from ergoforge import settling

FEW = 0             # so that small pieces go the way of large ones; as the library has it for times


def judged(first, count, most=40):
    n, bad, t0 = {"sets": 0, "conflict": 0, "worked out": 0, "kept, sets": 0, "kept, clash": 0}, [], time.time()
    for seed in range(first, first + count):
        p, case, r = ST.make(seed)
        system = E.Body([p])._system(p, case, False)
        for comp, ids in system.components():
            if not system.space(comp, ids):
                continue
            strict = [i for i in ids if system.by_id[i].strict is not None]
            normals = [i for i in ids if system.by_id[i].normal]
            t = r.choice(sorted(comp))
            test = R.pred_value(t, r.choice(system.domains[t]))

            def afresh(s):
                return not system.space(comp, s).exists(test)

            def clash(s):
                return not system.space(comp, frozenset(s) | frozenset(normals), strict_normals=True)

            def never(s):
                raise AssertionError("given up")
            out, kept = judge.rules_out(system, comp, test.yes, (), never), judge.clash(system, comp, normals, never)
            for _ in range(most):
                s = frozenset(i for i in strict if r.random() < r.choice((.5, .8, .95)))
                for name, new, old in (("kept, sets", out, afresh), ("kept, clash", kept, clash)):
                    n["sets"] += 1
                    n[name] += 1
                    want = old(s)
                    n["conflict"] += want
                    if new(s) != want:
                        bad.append((seed, name, sorted(s), want))
            n["worked out"] += judge.of(system, comp).worked_out
    n["seconds"] = round(time.time() - t0)
    return bad, n


def facts(first, count):
    n, bad, t0 = {"open": 0, "told": 0, "left to work out": 0}, [], time.time()
    for seed in range(first, first + count):
        p, case, _ = ST.make(seed)
        for name, system, comp, ids, rows, test, unknown in ST.opened(p, case):
            n["open"] += 1
            settling.FEW, few = 0, settling.FEW
            told = settling.one_fact(system, comp, ids, rows, test, unknown)
            settling.FEW = few
            for t in unknown:
                for v in system.domains[t]:
                    if (t, v) not in told:
                        n["left to work out"] += 1
                        continue
                    n["told"] += 1
                    lr = Q._learned(system, comp, ids, rows, {t: v})
                    want = lr.outcome(test) if lr else R._OUTCOMES["empty"]
                    if R._OUTCOMES[told[t, v]] != want:
                        bad.append((seed, name, t, v, told[t, v], want))
    n["seconds"] = round(time.time() - t0)
    return bad, n


def records(p, case, kept):
    R.KEPT = kept
    Q.LINES_KEPT.clear()
    settling.FEW, few = FEW, settling.FEW
    body, out = E.Body([p]), []
    try:
        for q in identity.questions(p):
            try:
                a = body.ask(q, p, case)
                out.append(json.dumps(a.record(), sort_keys=True, default=repr))
            except (KeyError, ValueError, TypeError) as e:
                out.append(repr(e))
    finally:
        R.KEPT, settling.FEW = "on", few
    return out


def answers(first, count):
    n, bad, t0 = {"questions": 0, "afresh s": 0, "kept s": 0}, [], time.time()
    for seed in range(first, first + count):
        p, case, _ = ST.make(seed)
        t1 = time.time()
        old = records(p, case, "off")
        t2 = time.time()
        new = records(p, case, "on")
        n["afresh s"] += t2 - t1
        n["kept s"] += time.time() - t2
        n["questions"] += len(old)
        bad += [(seed, k, x, y) for k, (x, y) in enumerate(zip(old, new)) if x != y]
    return bad, {k: round(v) for k, v in n.items()}


if __name__ == "__main__":
    bad, n = {"judge": judged, "facts": facts, "answers": answers}[sys.argv[1]](int(sys.argv[2]), int(sys.argv[3]))
    print(n, len(bad), "wrong", flush=True)
    for b in bad[:4]:
        print(str(b)[:1500])
