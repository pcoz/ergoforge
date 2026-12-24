# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""What would settle a question, by evidence and by size, on generated pieces. python -B settling_common.py FIRST COUNT"""
import itertools
import pathlib
import random
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import generate_size as G                    # noqa: E402
from ergoforge import questions as Q         # noqa: E402
from ergoforge import reason as R            # noqa: E402
from ergoforge import settling               # noqa: E402
from ergoforge.model import Lit              # noqa: E402


settling.FEW = 0            # small pieces go the way of large ones


def opened(piece, case):
    """For every literal asked of the piece: (system, comp, ids, rows, test, unknown) where the question is open."""
    for t in piece.things:
        for v in ((True,) if not t.values else t.values):
            system = Q.Body([piece])._system(piece, case, False)
            if any(not system.space(c, i) for c, i in system.components()):
                return
            system.withhold, _ = Q._withhold_for(system, t.handle)
            comp, ids = system.component({(0, t.handle)})
            test, rows = Q._test(Lit(t.handle, v, True)), system.space(comp, ids)
            if not R.settled(rows.outcome(test)):
                yield "%s = %s" % (t.handle, v), system, comp, ids, rows, test, Q._unknown(system, comp)


def by_size(system, comp, ids, rows, test, unknown):
    """The reference: every set tried by size, with no bound."""
    def sure(s):
        s = sorted(s)
        return bool(s) and all(not lr or R.settled(lr.outcome(test)) for vals in itertools.product(
            *[system.domains[t] for t in s]) for lr in [Q._learned(system, comp, ids, rows, dict(zip(s, vals)))])
    return set(R.minimal_sets_by_search(unknown, sure, budget=10 ** 9)[0])


def make(seed):
    r = random.Random("st-%d" % seed)
    p = G.small(r, n_things=(4, 9), exc=0.45)      # confirmed by the generator, every statement with it
    return p, (G.small_case(r, p) if r.random() < .5 else None), r


def run(first, count, larger=0):
    n = {"open": 0, "sets": 0, "tried": 0, "refutations": 0, "larger sets": 0, "unshown": 0}
    bad, t0 = [], time.time()
    for seed in range(first, first + count):
        p, case, r = make(seed)
        for name, system, comp, ids, rows, test, unknown in opened(p, case):
            kept = []
            real = settling.Evidence.refute

            def refute(self, assign, real=real, kept=kept):
                got = real(self, assign)
                kept.append((dict(assign), got))
                return got
            settling.Evidence.refute = refute
            try:
                got = settling.search(system, comp, ids, test, unknown)
            finally:
                settling.Evidence.refute = real
            n["open"] += 1
            n["tried"] += got.tried
            want = by_size(system, comp, ids, rows, test, unknown)
            n["sets"] += len(want)
            if set(got.sets) != want or not got.complete:
                bad.append((seed, name, "sets", sorted(map(sorted, set(got.sets) ^ want)), got.why))
            for assign, (apart, way) in kept:
                if way is None:
                    n["unshown"] += 1
                    continue
                n["refutations"] += 1
                free = [t for t in unknown if t not in assign and t not in apart]
                for _ in range(min(larger, 2 ** len(free) - 1)):
                    more = {t: way[t] for t in r.sample(free, r.randint(1, len(free)))}
                    n["larger sets"] += 1
                    lr = Q._learned(system, comp, ids, rows, {**assign, **more})
                    if not lr or R.settled(lr.outcome(test)):
                        bad.append((seed, name, "refutation", assign, more, sorted(apart)))
    n["seconds"] = round(time.time() - t0)
    return bad, n


if __name__ == "__main__":
    bad, n = run(int(sys.argv[1]), int(sys.argv[2]), 20)
    print(n, len(bad), "wrong")
    for b in bad[:6]:
        print(str(b)[:500])
