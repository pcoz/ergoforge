# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Whether sets of statements conflict, judged from what is already known.

The searches for the statements an answer rests on ask the same thing of thousands of sets: can these stand together?
Here the clauses are laid out once, each marked with the statement it is from. A set found to conflict gives the
statements that the conflict used, and every set that holds those conflicts too. A set that can stand gives a way in
which it stands, and every set of statements that all hold in that way stands too. Only a set that neither covers is
worked out. Sets of marks are the bits of one number."""

NODES = 20000               # the branches one working out may take before it is given up


class TooFar(Exception):
    """Given up. Never an answer: the caller works the set out another way."""


class Judge:
    def __init__(self, domains):
        """domains: {thing: its values}."""
        self.things = list(domains)
        self.index = {t: i for i, t in enumerate(self.things)}
        self.at = [{v: 1 << k for k, v in enumerate(domains[t])} for t in self.things]
        self.full = [(1 << len(domains[t])) - 1 for t in self.things]
        self.marks, self.clauses = {}, []           # {name: bit}; [(bit, [(thing, the values that meet it)])]
        self.meeting = [[] for _ in self.things]    # the clauses each thing is in
        self.conflicts, self.ways = [], []
        self.worked_out = 0

    def mark(self, name, clauses):
        """The bit of a named set of clauses, laid out the first time. A clause is a list of (thing, value, so)."""
        if name in self.marks:
            return self.marks[name]
        bit = self.marks[name] = 1 << len(self.marks)
        for c in clauses:
            meets = {}
            for t, v, so in c:
                i = self.index[t]
                one = self.at[i].get(v, 0)
                meets[i] = meets.get(i, 0) | (one if so else self.full[i] & ~one)
            if any(m == self.full[i] for i, m in meets.items()):
                continue                                            # it always holds
            for i in meets:
                self.meeting[i].append(len(self.clauses))
            self.clauses.append((bit, [(i, m) for i, m in meets.items() if m]))
        self.ways = []                                              # they were not looked at for this mark
        return bit

    def conflict(self, marks):
        """Whether the clauses of these marks cannot all hold."""
        if any(c & ~marks == 0 for c in self.conflicts):
            return True
        if any(marks & ~w == 0 for w in self.ways):
            return False
        self.worked_out += 1
        self.left = NODES
        used, way = self._work(marks, list(self.full), [0] * len(self.full), None, len(self.marks))
        if way is None:
            self.conflicts = [c for c in self.conflicts if used & ~c] + [used]
            return True
        fails = 0
        for bit, c in self.clauses:
            if not fails & bit and not any(way[i] & m for i, m in c):
                fails |= bit
        self.ways.append(((1 << len(self.marks)) - 1) & ~fails)
        return False

    def _pass_along(self, marks, left, why, todo):
        """What follows, passed along. `left`: the values each thing may still take; `why`: the marks that took the
        others away. The marks of a conflict, or None."""
        while todo:
            bit, c = self.clauses[todo.pop()]
            if not bit & marks:
                continue
            open_, used = None, bit
            for i, m in c:
                now = left[i]
                if not now & ~m:
                    break                                           # it holds whatever happens
                if now & m:
                    if open_ is not None:
                        break                                       # two ways are left to meet it
                    open_ = (i, m)
                else:
                    used |= why[i]
            else:
                if open_ is None:
                    return used
                i, m = open_
                left[i] &= m
                why[i] |= used
                todo += self.meeting[i]
        return None

    def _work(self, marks, left, why, todo, depth):
        """(the marks of a conflict, None) or (None, a way: one value for each thing)."""
        self.left -= 1
        if self.left < 0:
            raise TooFar()
        used = self._pass_along(marks, left, why, list(range(len(self.clauses))) if todo is None else todo)
        if used is not None:
            return used, None
        pick = None
        for bit, c in self.clauses:
            if bit & marks and not any(not left[i] & ~m for i, m in c):
                pick = next(i for i, m in c if left[i] & m)
                break
        if pick is None:
            return None, [x & -x for x in left]
        here, taken, rest = 1 << depth, why[pick], left[pick]
        while rest:
            one = rest & -rest
            rest ^= one
            l2, w2 = list(left), list(why)
            l2[pick], w2[pick] = one, why[pick] | here
            used, way = self._work(marks, l2, w2, list(self.meeting[pick]), depth + 1)
            if way is not None or not used & here:
                return used, way
            taken |= used & ~here
        return taken, None


def of(system, comp):
    """The judge kept for one group of things of one system."""
    key = ("judge", comp)
    if key not in system._cache:
        system._cache[key] = Judge({t: system.domains[t] for t in sorted(comp, key=lambda t: system.order[t])})
    return system._cache[key]


def strict(system, j, ids):
    """The marks of what the members `ids` hold always."""
    out = 0
    for i in ids:
        m = system.by_id[i]
        if m.strict is not None:
            out |= j.mark(i, m.strict_clauses)
    return out


def rules_out(system, comp, clauses, extras, otherwise):
    """A function of a set of members: whether what they hold always, with what is learned, rules the clauses out.
    `otherwise` is the same function worked afresh, for a set given up here."""
    j = of(system, comp)
    asked = j.mark(("clauses", tuple(map(tuple, clauses))), clauses)
    for x in extras:
        asked |= j.mark(("learned", x), [(x,)])

    def fn(s):
        try:
            return j.conflict(strict(system, j, s) | asked)
        except TooFar:
            return otherwise(s)
    return fn


def clash(system, comp, normals, otherwise):
    """A function of a set of members: whether what they hold always cannot stand with every normal statement kept.
    Which normal statements are in play turns on what the set shows of their exceptions. Used where the members taken
    all together can stand, so every set of them can."""
    j = of(system, comp)
    normals = frozenset(normals)

    def fn(s):
        active = frozenset(s) | normals
        try:
            held = strict(system, j, active)
            status = {}
            for i in active:
                m = system.by_id[i]
                if m.kind != "statement":
                    continue
                for xid, e, _ in m.excs:
                    t = (m.owner, e.h)
                    so = j.mark(("literal", t, e.v, e.pos), [((t, e.v, e.pos),)])
                    no = j.mark(("literal", t, e.v, not e.pos), [((t, e.v, not e.pos),)])
                    status[xid] = "so" if j.conflict(held | no) else "not so" if j.conflict(held | so) else "not known"
            licensed = system._licensed(status, active, None, system.withhold)
            for i in active:
                m = system.by_id[i]
                if m.kind == "statement" and system._normals(m, status, licensed):
                    held |= j.mark(("kept", i), m.cond_clauses)
            return j.conflict(held)
        except TooFar:
            return otherwise(s)
    return fn
