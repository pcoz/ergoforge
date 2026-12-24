# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""What would settle an open question: the smallest sets of unknown things, found from evidence that others do not.

The argument. Where a set of things, once learned, can leave the question
open, two ways things could fall show it: both agree with what is learned, both are among the most normal, and they
differ on the question. No larger set settles the question unless it holds something on which they differ. So the search
goes from a set that fails only to the sets that add one of those things, and misses no smallest set."""
import itertools

from . import crossings
from . import reason as R
from . import terms as T

TRIES = 1 << 11             # the outcomes one search may work out
FEW = 12                    # a group of fewer things than this is worked without the passes, which do not pay there
TURNS = 8                   # the most times two ways are brought nearer, each to the other
NEARNESS = 4000             # the steps spent on bringing two ways nearer together, for each refutation


class Found:
    """sets: the smallest sets found. complete: whether they are all of them. looked_at: every set of up to this many
    things has been looked at. why: None, "bound" or the sentence of a step that could not be worked out."""

    def __init__(self, sets, complete, looked_at, why, tried):
        self.sets, self.complete, self.looked_at, self.why, self.tried = sets, complete, looked_at, why, tried


class _Bound(Exception):
    pass


class Evidence:
    """One question of one system, and the refutations found for it."""

    def __init__(self, system, comp, ids, test, unknown):
        self.system, self.comp, self.ids, self.test = system, comp, ids, test
        self.unknown = list(unknown)
        self.place = {t: i for i, t in enumerate(self.unknown)}
        self.bearing = []
        for i in sorted(ids):
            m = system.by_id[i]
            if m.kind == "statement" and m.excs and (
                    m.obj.holds == T.NORMALLY or any(u == T.TAKE_AS_NOT for _, _, u in m.excs)):
                self.bearing.append(m)
        self.tried = 0
        self.tables = None                  # the crossings last laid out in full, with the group they are of
        self.refutations = []               # (the things learned, D), each as bits

    def bits(self, things):
        return sum(1 << self.place[t] for t in things if t in self.place)

    @staticmethod
    def learned(assign):
        return tuple((t, v, True) for t, v in sorted(assign.items(), key=repr))

    def open_under(self, assign):
        """Whether the question is open once `assign` ({thing: value}) is learned: the one judge, as everywhere else."""
        self.tried += 1
        if self.tried > TRIES:
            raise _Bound()
        space = self.system.space(self.comp, self.ids, extras=self.learned(assign))
        return bool(space) and not R.settled(space.outcome(self.test))

    def refute(self, assign):
        """The things D of a refutation where the question is open under `assign`. Where none can be shown, every
        thing not learned, which refutes nothing beyond the set itself."""
        try:
            got = self._refute(assign)
        except R.S.StepLimit:
            got = None
        everything = [t for t in self.unknown if t not in assign]
        if got is None:
            return everything, None
        return got

    def _refute(self, assign):
        """Worked within what is left of the problem once `assign` is passed along: it falls into groups of things that
        bear on one another, and the two ways need differ only in the group that holds the thing asked."""
        system, extras = self.system, self.learned(assign)
        status = system.statuses(self.comp, self.ids, extras, bearing=True)
        lic = system._licensed(status, self.ids, None, system.withhold)
        active = {i for i in self.ids if system.by_id[i].kind == "statement"
                  and system._normals(system.by_id[i], status, lic)}
        space = system.space(self.comp, self.ids, extras=extras).space
        asked, no = self.test.yes[0][0], self.test.no[0][0]
        if space.impossible or len(self.test.yes) != 1 or len(self.test.yes[0]) != 1:
            return None
        first = self._a_way(space, asked)
        mine = self._group(space, asked[0])
        if mine is None:                        # nothing left bears on the thing asked: it can be either
            other = self._can_be(space, (asked[0], asked[1], not asked[2]))
            if not other:
                return None
            second = {**first, asked[0]: other[0]}
            got = (0, (), second)
            rank = 0
        else:
            a = self._least(mine, asked)
            if a is None:
                return None
            rank, got = a[0], self._nearest(mine, no, first)
            if got is False:
                got = self._least(mine, no, first)
                if got is not None and got[0] == rank and mine.swept is None:
                    got = self._near(mine, ((no,),), rank, first)
            elif got:
                # the two are brought nearer in turn, each to the other, for as long as that brings them nearer
                best = sum(first[t] != got[2][t] for t in mine.vars)
                for _ in range(TURNS):
                    a = self._nearest(mine, asked, got[2])
                    b = self._nearest(mine, no, a[2])
                    apart = sum(a[2][t] != b[2][t] for t in mine.vars)
                    if apart >= best:
                        break
                    first, got, best = {**first, **a[2]}, b, apart
            if got is None or got[0] != rank:
                return None
        second = {**first, **got[2]}
        apart = {t for t in self.unknown if first[t] != second[t]}
        strict = None
        for m in self.bearing:
            states = [status.get(x, "not known") for x, _, _ in m.excs]
            if "so" in states or "not known" not in states:
                continue
            breaks = [not m.cond(w) for w in (first, second)]
            if m.mid in active:
                if all(breaks):
                    continue                    # it would leave the ranking, and both ways break it
                guard = [(e, False) for (x, e, u), s in zip(m.excs, states) if s == "not known"]
            else:
                if not any(breaks):
                    continue                    # it would join the ranking, and both ways keep it
                waits = [e for (x, e, u), s in zip(m.excs, states) if s == "not known" and x not in lic]
                if any(R.lit_true(w, m.owner, e) for e in waits for w in (first, second)):
                    continue                    # one of them is still not known not to be so
                guard = [(e, True) for e in waits[:1]]
            for e, so in guard:
                if any(R.lit_true(w, m.owner, e) == so for w in (first, second)):
                    continue
                if strict is None:
                    pis = sorted({t[0] for t in self.comp})
                    links = system._links(pis, frozenset(self.ids))
                    strict = system._searched(self.comp, self.ids, extras, "strict only", {}, frozenset(), links)
                # a way that the strict statements allow, in which the exception is so (or not so); outside its own
                # group it can be the first way, which the strict statements allow too
                lit = ((m.owner, e.h), e.v, e.pos == so)
                group = self._group(strict, lit[0])
                if group is None:
                    others = self._can_be(strict, lit)
                    if not others:
                        return None
                    third = {lit[0]: others[0]}
                else:
                    # outside the things on which the ways differ already, as near to the first as may be
                    got = self._nearest(group, lit, first, apart)
                    if got is False:
                        got = self._near(group, ((lit,),), None, first)
                    if got is None:
                        return None
                    third = got[2]
                apart |= {t for t, v in third.items() if t in self.place and v != first[t]}
        return sorted(apart, key=lambda t: self.place[t]), first

    @staticmethod
    def _group(space, thing):
        """What is left that bears on the thing, as a search.Part; None where nothing does."""
        sig = space.residual(space.part_of[thing])[1].get(thing)
        return None if sig is None else space._comps[sig]

    @staticmethod
    def _can_be(space, lit):
        """The values that the thing can still take, of those that make the literal so."""
        pi = space.part_of[lit[0]]
        part, v = space.parts[pi], space.parts[pi].index[lit[0]]
        mask = space.residual(pi)[0][v]
        return [x for k, x in enumerate(part.doms[v]) if mask >> k & 1 and (x == lit[1]) == lit[2]]

    def _a_way(self, space, asked):
        """One of the most normal ways in which the thing asked is as asked."""
        way = {}
        for pi, part in enumerate(space.parts):
            masks, comps, _ = space.residual(pi)
            for v, m in zip(part.vars, masks):
                way[v] = part.doms[part.index[v]][(m & -m).bit_length() - 1]
            for sig in sorted(set(comps.values()), key=R.S._sigkey):
                group = space._comps[sig]
                way.update(self._least(group, asked if asked[0] in group.index else None)[2])
        if (way[asked[0]] == asked[1]) != asked[2]:          # free of everything left
            way[asked[0]] = self._can_be(space, asked)[0]
        return way

    def _least(self, group, lit, near=None):
        """One of the most normal ways of a group, with `lit` so where it is given: (how many normal statements it
        breaks, which, the way). By search while that is the cheaper, and otherwise read out of the group's crossings,
        as near to `near` as ties allow. What is read out is put back to the group and has to stand."""
        clauses = ((lit,),) if lit is not None else ()
        got = crossings.answer(group, lambda: group.least(clauses) or "none", lambda table: None, R.S.STEP_LIMIT)
        if got is not None:
            return None if got == "none" else got
        rows, case = group.swept
        if rows is None:
            return None
        v, k = (group.index[lit[0]], group.vidx[group.index[lit[0]]].get(lit[1])) if lit is not None else (0, None)
        rank = min([x for j, x in enumerate(rows[v]) if lit is None or (j == k) == lit[2]] or [crossings.NEVER])
        if rank >= crossings.NEVER:
            return None
        if case.split is None:
            if self.tables is None or self.tables[0] is not group:
                kept = []
                crossings.sweep(case, group.n, kept)
                self.tables = (group, kept)
            way = crossings.way(case, self.tables[1], group, lit, near)
            got = group.solve(clauses, rank, way)
            if got is None:
                raise AssertionError("a way read out of the crossings does not stand")
            return got
        return group.solve(clauses, rank)

    def _near(self, group, clauses, rank, first):
        """A way of the group that meets the clauses, of the rank given (any, where None), brought as near to the first
        way as it will come for a fair amount of work."""
        got = group.solve(clauses, rank)
        if got is None:
            return None
        fixed, most = {}, group.spent + NEARNESS
        for t in group.vars:
            if got[2][t] != first[t]:
                if group.spent > most:
                    continue
                near = group.solve(clauses, rank, {**fixed, t: first[t]})
                if near is None:
                    continue
                got = near
            fixed[t] = first[t]
        return got

    @staticmethod
    def _nearest(group, lit, first, free=frozenset()):
        """The nearest way to the first, as `_least` gives one; put back to the group, where it has to stand. False
        where the crossings are too wide, or what is worked out for one fact or set is not to be used for others."""
        got = crossings.nearest(group, lit, first, R.S.STEP_LIMIT, free) if R.KEPT == "on" and group.n >= FEW else False
        if not got:
            return got
        stood = group.solve(((lit,),), got[0], got[1])
        if stood is None or stood[0] != got[0]:
            raise AssertionError("a way read out of the crossings does not stand")
        return stood

    def known_to_fail(self, s):
        """The smallest D of a refutation already found that covers the set s (as bits), or None."""
        best = None
        for learned, d in self.refutations:
            if learned & ~s == 0 and d & s == 0 and (best is None or bin(d).count("1") < bin(best).count("1")):
                best = d
        return best


def one_fact(system, comp, ids, rows, test, unknown):
    """What learning one thing alone makes of the question, for as many (thing, value) as two passes over the crossings
    tell it: {(thing, value): an outcome of search.Space}. Left out are those that could change whether an exception
    is known, and everything where the crossings are too wide: those are for the caller to work out one by one."""
    space = rows.space
    if len(unknown) < FEW or len(test.yes) != 1 or len(test.yes[0]) != 1 or space.impossible or not space:
        return {}
    asked, no = test.yes[0][0], test.no[0][0]
    mine = Evidence._group(space, asked[0])
    if mine is None:
        return {}
    so, not_so = (crossings.where(mine, x, R.S.STEP_LIMIT) for x in (asked, no))
    if so is False or not_so is False:
        return {}
    never = crossings.NEVER
    # the values of each thing that could change what is known of an exception
    touched = set()
    status = system.statuses(comp, ids, (), bearing=True)
    waiting = sorted({((m.owner, e.h), e.v, e.pos) for i in ids for m in [system.by_id[i]] if m.kind == "statement"
                      for x, e, _ in m.excs if status.get(x) == "not known"}, key=repr)
    if waiting:
        strict = system._searched(comp, ids, (), "strict only", {}, frozenset(), system._links(
            sorted({t[0] for t in comp}), frozenset(ids)))
        for e in waiting:
            group = Evidence._group(strict, e[0])
            if group is None:
                touched |= {(e[0], v) for v in system.domains[e[0]]}
                continue
            a, b = (crossings.where(group, x, R.S.STEP_LIMIT) for x in (e, (e[0], e[1], not e[2])))
            if not a or not b:
                return {}
            for i, t in enumerate(group.vars):
                touched |= {(t, v) for k, v in enumerate(group.doms[i]) if (a[i][k] >= never) != (b[i][k] >= never)}
    out, beside = {}, {}                    # beside: for each other group, the values its things can take
    for t in unknown:
        pi = space.part_of[t]
        part, (masks, comps, _) = space.parts[pi], space.residual(pi)
        i = part.index[t]
        group = space._comps.get(comps.get(t))
        if group is not None and group is not mine:
            if id(group) not in beside:
                beside[id(group)] = crossings.where(group, None, R.S.STEP_LIMIT)
            here = beside[id(group)]
            if here is False:
                continue
        for k, v in enumerate(part.doms[i]):
            if (t, v) in touched:
                continue
            if not masks[i] >> k & 1:
                out[t, v] = "empty"
                continue
            if group is None:
                out[t, v] = "open"
                continue
            at, j = group.index[t], group.vidx[group.index[t]][v]
            if group is mine:
                a, b = (never if x is None else x[at][j] for x in (so, not_so))
                out[t, v] = ("empty" if a >= never and b >= never else "yes always" if b >= never else
                             "no always" if a >= never else "yes normally" if a < b else "no normally" if b < a else "open")
            else:
                out[t, v] = "empty" if here is None or here[at][j] >= never else "open"
    return out


def search(system, comp, ids, test, unknown, settled_by=frozenset()):
    """The smallest sets of `unknown` things whose being learned settles the question, however they fall.

    `settled_by`: (thing, value) pairs known to settle it for always, whatever else is learned."""
    ev = Evidence(system, comp, ids, test, unknown)
    found, level, size = [], {0}, 0
    things = ev.unknown

    def members(s):
        return [things[i] for i in range(len(things)) if s >> i & 1]
    try:
        while level:
            following = set()
            for s in sorted(level, key=lambda x: [i for i in range(len(things)) if x >> i & 1]):
                if any(f & ~s == 0 for f in found):
                    continue
                d = ev.known_to_fail(s)
                if d is None:
                    inside = members(s)
                    for vals in itertools.product(*[system.domains[t] for t in inside]):
                        assign = dict(zip(inside, vals))
                        if any(p in settled_by for p in assign.items()) or not ev.open_under(assign):
                            continue
                        apart, first = ev.refute(assign)
                        d = ev.bits(apart)
                        if first is not None:
                            ev.refutations.append((s, d))
                        break
                if d is None:
                    found.append(s)
                else:
                    following |= {s | 1 << i for i in range(len(things)) if d >> i & 1}
            level, size = following, size + 1
    except _Bound:
        return Found([frozenset(members(f)) for f in found], False, size - 1, "bound", ev.tried)
    except R.Unreached as e:
        return Found([frozenset(members(f)) for f in found], False, size - 1, str(e), ev.tried)
    return Found([frozenset(members(f)) for f in found], True, size, None, ev.tried)
