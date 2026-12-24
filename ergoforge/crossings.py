# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Every outcome of a part of a piece at once, worked along its crossings.

The search (search.py) goes through the ways a part could fall, one question at a time. Here the things are
taken out one at a time (variable elimination): first the one whose removal joins the fewest pairs of its neighbours not
yet joined, then, among those, the one joining fewest others. When a thing is taken out, what it contributes is a table
over the things it still joins: its crossing. The table gives, for each joint possibility there, the fewest normal
propositions broken by anything already taken out, or NEVER where the strict clauses do not allow it. When everything
has been taken out the tables are passed back in the other order, and each thing then has, for each of its values, the
fewest broken in any completion with that value.

The ranking counts the normal propositions broken, and a count can be carried across a crossing and added to, so
nothing is lost by working in this way. A normal proposition with several clauses is broken once however many of them
fail; it is given a yes-or-no of its own, which the clauses share.

Where a table would be too large to hold, the thing in most of the largest tables is given each of its values in turn
(conditioning), the values the strict clauses then force are passed along (`_fix_and_propagate`), and each case is
worked by itself. The fewest over the cases is the fewest.

Which method is used (`answer`). The work of the crossings can be told before it is done and the work of the search
cannot. So the search goes first, with an allowance: what the crossings would cost, less what the search has already
spent on questions about the same part. When the allowance is used up the crossings are worked once, and every later
question about the part is read from them. Work is counted in steps and cells, never by the clock, so a question takes
the same course every time. Nothing here depends on the order of a set or a dictionary of strings.
"""
import itertools
import os

import numpy as np

CROSSINGS = os.environ.get("ERGOFORGE_CROSSINGS", "auto")
METHODS = ("auto", "off")
NEVER = 1 << 28                     # more than any number of normal propositions; two of them added still fit

# What one step of the search is worth, measured on generated pieces.
CELLS_IN_A_STEP = 250               # cells of a table worked in the time of one step (221 and 338 in two runs)
STEPS_IN_A_TABLE = 5                # what setting up one table costs besides its cells (5.4 and 4.3)
STEPS_IN_A_PLAN = 2                 # what laying out the work costs, for each thing of the part (0.8 to 3.4)

# What is held in memory at once: cells of one table, and of all the tables of one case together (four bytes a cell).
TABLE_CELLS = 1 << 22
HELD_CELLS = 1 << 25
KEPT_CELLS = 1 << 22                # the most cells of one case kept, with its clauses in, for a further sweep


class Enough(Exception):
    """The search has used up its allowance. Never an answer, and never seen outside this module."""


class Case:
    """One way of laying out the work: the things taken out in order, or, where that is too large, a thing given each value in turn
    way with a Case for each. `steps` is the cost told in advance."""
    __slots__ = ("sizes", "clauses", "fixed", "broken", "order", "steps", "parts", "split", "dead", "base", "ready")


def _problem(part):
    """(sizes, [(literals, the cost of breaking the clause)]): the part with one clause or one yes-or-no to a key."""
    sizes = [len(d) for d in part.doms]
    clauses = [(tuple(c), NEVER) for c in part.hard]
    of_key = {}
    for c, k in zip(part.soft, part.skey):
        of_key.setdefault(k, []).append(tuple(c))
    for k in sorted(of_key):
        cs = of_key[k]
        if len(cs) == 1:
            clauses.append((cs[0], 1))
            continue
        v = len(sizes)                                           # broken or not: the yes-or-no the clauses share
        sizes.append(2)
        clauses.append((((v, 1, True),), 1))
        clauses += [(c + ((v, 2, True),), NEVER) for c in cs]
    return sizes, clauses


def _fix_and_propagate(sizes, clauses, fixed, broken, v, k):
    """The problem with thing v given its value k, and every value the strict clauses then force given in turn (unit
    propagation): (clauses, fixed, broken), or None where a strict clause can no longer hold."""
    fixed, todo = dict(fixed), [(v, k)]
    while todo:
        v, k = todo.pop()
        if v in fixed:
            if fixed[v] != k:
                return None
            continue
        fixed[v] = k
        left = []
        for lits, cost in clauses:
            keep = []
            for u, bit, so in lits:
                if u != v:
                    keep.append((u, bit, so))
                elif (bit == 1 << k) == so:
                    break
            else:
                if keep:
                    left.append((tuple(keep), cost))
                elif cost >= NEVER:
                    return None
                else:
                    broken += cost
        clauses = left
        for lits, cost in clauses:
            if cost >= NEVER and len(lits) == 1:
                u, bit, so = lits[0]
                at = bit.bit_length() - 1
                if so:
                    todo.append((u, at))
                elif sizes[u] == 2:
                    todo.append((u, 1 - at))
    return clauses, fixed, broken


def _order(sizes, clauses, fixed, most):
    """[(thing, its crossing, the cells of its table)] in the order the things are taken out; None once the cells in all
    pass `most`. The neighbours of a thing are the bits of one number."""
    near = {v: 0 for v in range(len(sizes)) if v not in fixed}
    for c, _ in clauses:
        bits = 0
        for lit in c:
            bits |= 1 << lit[0]
        for lit in c:
            near[lit[0]] |= bits
    for v in near:
        near[v] &= ~(1 << v)

    def things(bits):
        out = []
        while bits:
            low = bits & -bits
            out.append(low.bit_length() - 1)
            bits ^= low
        return out

    def score_of(v):
        n = near[v]                                   # pairs of neighbours not joined to each other, then how many
        return sum((n & ~near[a]).bit_count() - 1 for a in things(n)) // 2, n.bit_count(), v
    score = {v: score_of(v) for v in near}
    order, total = [], 0
    while score:
        v = min(score, key=score.get)
        del score[v]
        bits = near.pop(v)
        n = things(bits)
        size = sizes[v]
        for x in n:
            size *= sizes[x]
        total += size
        if total > most:
            return None
        order.append((v, tuple(n), size))
        again = bits
        for a in n:
            near[a] = (near[a] | bits) & ~(1 << v) & ~(1 << a)
            again |= near[a]
        for a in things(again):
            score[a] = score_of(a)
    return order


def _lay_out(sizes, clauses, fixed, broken, bound):
    """The Case for a problem, or None when its cost is above `bound` steps."""
    case = Case()
    case.sizes, case.clauses, case.fixed, case.broken = sizes, clauses, fixed, broken
    case.split, case.parts, case.dead, case.base, case.ready = None, (), False, None, {}
    # conditioning on a thing leaves about as many cells in all, so a part with too many is given up here
    laid = _order(sizes, clauses, fixed, max(bound, 0) * CELLS_IN_A_STEP)
    if laid is None:
        return None
    case.order = [(v, n) for v, n, _ in laid]
    cells = [size for _, _, size in laid]
    total, largest = sum(cells), max(cells or [0])
    if largest <= TABLE_CELLS and total <= HELD_CELLS:
        case.steps = total // CELLS_IN_A_STEP + STEPS_IN_A_TABLE * len(cells)
        return case if case.steps <= bound else None
    wide = {}                                                    # the thing in most of the largest tables
    for (v, n), size in zip(case.order, cells):
        if size * 4 >= largest:
            for x in n + (v,):
                wide[x] = wide.get(x, 0) + 1
    case.split = min(wide, key=lambda x: (-wide[x], x))
    case.order, case.parts, case.steps = None, [], 0
    for k in range(sizes[case.split]):
        got = _fix_and_propagate(sizes, clauses, fixed, broken, case.split, k)
        if got is None:
            continue
        part = _lay_out(sizes, *got, bound - case.steps)
        if part is None:
            return None
        case.steps += part.steps
        case.parts.append(part)
    return case


def plan(part, bound):
    """How the crossings of a search.Part would be worked, with its cost in steps; None where that is above `bound`."""
    sizes, clauses = _problem(part)
    return _lay_out(sizes, clauses, {}, 0, bound)


def _add(to, scope, table, n, sizes):
    """Add a table over the things n, in order, to one over `scope`, which holds them all."""
    shape = [sizes[v] if v in n else 1 for v in scope]
    to += table.reshape(shape)
    np.minimum(to, NEVER, out=to)


def _clause_table(c, cost, sizes):
    """A clause over its own things, in order: `cost` where every literal of it fails, 0 elsewhere."""
    vs = tuple(sorted({lit[0] for lit in c}))
    table = np.zeros([sizes[v] for v in vs], dtype=np.int32)
    fails = [[k for k in range(sizes[v]) if not any(u == v and ((bit == 1 << k) == so) for u, bit, so in c)]
             for v in vs]
    if all(fails):
        table[np.ix_(*fails)] = cost
    return table, vs


def _with_clauses(case, at, scopes):
    """The tables of a case with its clauses in them and nothing passed yet. A case made by `_more` starts from a copy
    of the tables of the one it was made from."""
    sizes, clauses, held = case.sizes, case.clauses, None
    if case.base is not None:
        first, times = case.base
        ready = first.ready.get(times)
        if ready is None:
            ready = _with_clauses(first, at, scopes)
            if times != 1:
                ready = [np.where(h >= NEVER, NEVER, h * times).astype(np.int32) for h in ready]
            if sum(h.size for h in ready) <= KEPT_CELLS:
                first.ready[times] = ready
        held, clauses = [h.copy() for h in ready], clauses[len(first.clauses):]
    if held is None:
        held = [np.zeros([sizes[x] for x in s], dtype=np.int32) for s in scopes]
    for c, cost in clauses:
        i = min(at[lit[0]] for lit in c)
        table, vs = _clause_table(c, cost, sizes)
        _add(held[i], scopes[i], table, vs, sizes)
    return held


def sweep(case, n_things, keep=None):
    """For each thing's index, the fewest broken with each of its values (NEVER where there is no such completion);
    None if there is no completion. With `keep` (a list, for a case that is not split) the tables are put in it, with
    their things and which hangs from which: each cell is then the fewest broken by anything that agrees with it."""
    if case.split is not None:
        best = None
        for part in case.parts:
            got = sweep(part, n_things)
            if got is not None:
                best = got if best is None else [[min(a, b) for a, b in zip(x, y)] for x, y in zip(best, got)]
        return best
    sizes = case.sizes
    at = {v: i for i, (v, _) in enumerate(case.order)}
    scopes = [tuple(sorted(n + (v,))) for v, n in case.order]
    held = _with_clauses(case, at, scopes)
    up, parent, total = [], [], case.broken
    for i, (v, n) in enumerate(case.order):
        table = held[i].min(axis=scopes[i].index(v))
        up.append(table)
        if n:
            q = min(at[x] for x in n)
            parent.append(q)
            _add(held[q], scopes[q], table, n, sizes)
        else:
            parent.append(None)
            total += int(table)
            if total >= NEVER:
                return None
    out = [None] * n_things
    for v, k in case.fixed.items():
        if v < n_things:
            out[v] = [total if j == k else NEVER for j in range(sizes[v])]
    for i in range(len(case.order) - 1, -1, -1):
        v, n = case.order[i]
        scope = scopes[i]
        if parent[i] is not None:
            q = parent[i]
            shape = [sizes[x] if x in n else 1 for x in scopes[q]]
            rest = held[q] - np.where(up[i] >= NEVER, 0, up[i]).reshape(shape)
            over = tuple(j for j, x in enumerate(scopes[q]) if x not in n)
            down = np.minimum(rest.min(axis=over) if over else rest, NEVER)
            _add(held[i], scope, down, n, sizes)
        if v < n_things:
            j = scope.index(v)
            row = held[i].min(axis=tuple(k for k in range(len(scope)) if k != j))
            least = int(row.min())
            out[v] = [NEVER if x >= NEVER else total + int(x) - least for x in row]
    if keep is not None:
        keep += [scopes, parent, held]
    return out


def way(case, kept, part, lit=None, near=None):
    """A completion with the fewest broken, read back out of the tables: {thing: value}. With `lit` so, where given, and
    where several do as well, agreeing with `near` ({thing: value}) as far as each table in turn allows."""
    scopes, parent, held = kept
    n_things, at = part.n, dict(case.fixed)
    beside = [[] for _ in scopes]
    for i, q in enumerate(parent):
        if q is not None:
            beside[i].append(q)
            beside[q].append(i)
    starts = list(range(len(scopes)))
    if lit is not None:
        v = part.index[lit[0]]
        starts.sort(key=lambda i: v not in scopes[i])           # the thing asked is given its value first
    seen = set()
    for start in starts:
        todo = [start] if start not in seen else []
        while todo:
            i = todo.pop()
            if i in seen:
                continue
            seen.add(i)
            scope = scopes[i]
            free = [x for x in scope if x not in at]
            cell = held[i][tuple(at[x] if x in at else slice(None) for x in scope)]
            if free:
                cell = np.minimum(cell, NEVER).astype(np.int64) * (len(free) + 1)
                for j, x in enumerate(free):
                    cost = np.zeros(case.sizes[x], dtype=np.int64)
                    if x < n_things:
                        values = part.doms[x]
                        if near is not None and part.vars[x] in near:
                            cost += [value != near[part.vars[x]] for value in values]
                        if lit is not None and x == v:
                            cost += [0 if (value == lit[1]) == lit[2] else NEVER * (len(free) + 1) for value in values]
                    cell = cell + cost.reshape([-1 if k == j else 1 for k in range(len(free))])
                best = np.unravel_index(int(cell.argmin()), cell.shape)
                for x, k in zip(free, best):
                    at[x] = int(k)
            todo += [j for j in beside[i] if j not in seen]
    return {part.vars[x]: part.doms[x][at[x]] if x in at else part.doms[x][0] for x in range(n_things)}


def laid(part, bound):
    """The part's Case, laid out once and kept with it; None where it would cost more than `bound` steps."""
    if part.laid is None:
        part.laid = (part.swept[1] if part.swept else None) or part.case or plan(part, bound) or False
    return part.laid or None


def _more(case, clauses, times=1):
    """The case with clauses of one literal each added, [((thing, bit, so), cost)], and every other cost of breaking a
    clause multiplied by `times`. Such clauses join nothing to anything, so the order of the work stands. None where
    it can no longer be."""
    new = Case()
    new.sizes, new.fixed, new.order, new.steps = case.sizes, case.fixed, case.order, case.steps
    new.split, new.parts, new.dead, new.broken = case.split, (), False, case.broken * times
    new.base, new.ready = (case, times), {}
    new.clauses = [(c, cost if cost >= NEVER else cost * times) for c, cost in case.clauses]
    if case.split is not None:
        new.parts = [x for x in (_more(y, clauses, times) for y in case.parts) if x is not None]
        return new
    for lit, cost in clauses:
        v, bit, so = lit
        if v not in case.fixed:
            new.clauses.append(((lit,), cost))
        elif (bit == 1 << case.fixed[v]) != so:
            if cost >= NEVER:
                return None
            new.broken += cost
    return new


def where(part, lit, bound):
    """For each thing's index, the fewest broken with each of its values among the completions in which `lit` is so,
    or among all where it is None (None if there is none); and False where the crossings are too wide to say."""
    case = laid(part, bound)
    if case is None:
        return False
    got = part.lits(((lit,),)) if lit is not None else []
    if got and not got[0]:
        return None
    case = _more(case, [(got[0][0], NEVER)] if got else [])
    return None if case is None else sweep(case, part.n)


def nearest(part, lit, near, bound, free=frozenset()):
    """Of the completions in which `lit` is so and the fewest are broken, one that differs from `near` ({thing:
    value}) on as few things as any, those in `free` left out of the count: (how many are broken, the completion). None if there is none, and False where the
    crossings are too wide to say."""
    case = laid(part, bound)
    if case is None:
        return False
    got = part.lits(((lit,),))
    if got and not got[0]:
        return None
    times = part.n + 1
    extra = [((v, 1 << part.vidx[v][near[t]], True), 1) for v, t in enumerate(part.vars) if t not in free]
    case = _more(case, extra + ([(got[0][0], NEVER)] if got else []), times)
    if case is None:
        return None
    best = None
    todo = [case]
    while todo:
        c = todo.pop()
        if c.split is not None:
            todo += reversed(c.parts)
            continue
        kept = []
        rows = sweep(c, part.n, kept)
        if rows is not None:
            least = min(rows[0])
            if best is None or least < best[0]:
                best = (least, c, kept)
    return None if best is None else (best[0] // times, way(best[1], best[2], part))


def outcome(table, part, lit):
    """The outcome for one literal (thing, value, so) from a sweep, in the words of search._outcome_on."""
    var, val, so = lit
    if table is None:
        return "empty"
    v = part.index[var]
    k = part.vidx[v].get(val)
    row = table[v]
    a = NEVER if k is None else row[k]
    b = min([x for j, x in enumerate(row) if j != k] or [NEVER])
    if not so:
        a, b = b, a
    if a >= NEVER:
        return "no always"
    if b >= NEVER:
        return "yes always"
    return "yes normally" if a < b else "no normally" if b < a else "open"


def _within(part, allowance, search):
    """What `search` finds, or Enough once the part has had `allowance` steps spent on it in all."""
    part.allowance = allowance
    try:
        return search()
    finally:
        part.allowance = None


def answer(part, search, read, bound):
    """What is asked of a part: by `search()` while it stays within its allowance, and otherwise `read(table)` from the
    sweep of its crossings. `bound` is the most steps that one question may take."""
    if CROSSINGS not in METHODS:
        raise ValueError("ERGOFORGE_CROSSINGS is auto or off, not %r" % (CROSSINGS,))
    if CROSSINGS == "off":
        return search()
    if part.swept is None:
        try:
            return _within(part, STEPS_IN_A_PLAN * part.n, search)     # over before a plan is worth making
        except Enough:
            pass
        if part.case is None:
            part.case = plan(part, bound) or False
        if part.case is False:
            return search()
        try:
            return _within(part, max(part.case.steps, STEPS_IN_A_PLAN * part.n), search)
        except Enough:
            part.swept = (sweep(part.case, part.n), part.case)
            part.case = None
    return read(part.swept[0])
