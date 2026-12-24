# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The sets of members that every line of reasoning must contain.

A line of reasoning for an answer held in the normal course is a smallest set of members from which, taken alone, that
answer results. A larger set need not keep what a smaller one gave, so the search for lines cannot stop at the first
sets it finds. This module works out, without evaluating any set, sets of members such that every line contains one
of them. The search then tries only the sets that contain one (`reason.minimal_sets_above`).

The argument. Let a set of members s give the answer in the normal course. Then some completion of least rank has
the answer, and every completion that breaks no more normal propositions than it does has the answer too. Take the
strict clauses of s, what is learned, and the conditions of the normal propositions that completion keeps. They can
stand together, and the answer follows from them. So s contains:

1. the members of an **argument**: a smallest set of parts that can stand together and from which, with what is
   learned, the answer follows. A member has up to two parts: its strict clauses, if it has any, and its condition,
   if it is a statement that can put a normal proposition on the ranking;
2. for each exception of a statement whose condition the argument uses, unless the whole evaluation may presume that
   exception not so: strict members from which, with what is learned, the exception is known not to be so. A
   statement puts its normal proposition on the ranking only where each of its exceptions is known not to be so or
   is presumed not so (`System._normals`).

Both conditions are kept when members are added, so the smallest sets that meet them can be found once. They are
necessary and not sufficient: a set that meets them may still fail to give the answer, where another argument in it
points the other way. Such a set is found not to be a line when it is evaluated, and the sets above it are tried.

`supports` returns None where the sets cannot be found within its bounds, and the caller then tries every connected set.
"""
import itertools

from . import judge
from . import reason as R
from . import search as S
from . import terms as T

CHECK_LIMIT = 20000          # sets of parts one call may test for whether they can stand or give the answer


class _TooMany(Exception):
    pass


def can_be_normal(m):
    """Whether the member is a statement that can put a normal proposition on the ranking."""
    return m.kind == "statement" and (m.obj.holds == T.NORMALLY or any(u == T.TAKE_AS_NOT for _, _, u in m.excs))


def supports(system, comp, ids, test, target, licence, extras=()):
    """Sets of members of `ids`, smallest first, one of which every line of reasoning for `target` contains.

    `target` is (FOLLOWS or DENIAL_FOLLOWS, NORMALLY); `licence` is the exceptions the whole evaluation may presume
    not so; `extras` is what is learned. None where the denial of what is asked has no clauses, or a bound is met."""
    against = test.no if target[0] == T.FOLLOWS else test.yes
    if against is None:
        return None
    against = tuple(against)
    vars_ = sorted(comp, key=lambda t: system.order[t])
    doms = [system.domains[t] for t in vars_]
    pis = {t[0] for t in comp}
    units = [((t, v, pos),) for t, v, pos in sorted(extras, key=repr) if t[0] in pis]
    parts = []                               # (member id, 0 for its strict clauses or 1 for its condition)
    for i in sorted(ids):
        m = system.by_id[i]
        if m.strict is not None:
            parts.append((i, 0))
        if can_be_normal(m):
            parts.append((i, 1))
    made = [0]

    j = judge.of(system, comp) if R.KEPT == "on" else None

    def stands(chosen, clauses=()):
        """Whether the parts chosen can stand with what is learned and the clauses given."""
        made[0] += 1
        if made[0] > CHECK_LIMIT:
            raise _TooMany()
        if j is not None:
            marks = j.mark(("clauses", tuple(map(tuple, clauses))), clauses)
            for c in units:
                marks |= j.mark(("learned", c[0]), [c])
            for i, k in chosen:
                m = system.by_id[i]
                marks |= j.mark(("kept", i), m.cond_clauses) if k else j.mark(i, m.strict_clauses)
            try:
                return not j.conflict(marks)
            except judge.TooFar:
                pass
        hard = list(units)
        for i, k in sorted(chosen):
            m = system.by_id[i]
            hard += m.cond_clauses if k else m.strict_clauses
        return S.Part(vars_, doms, hard, [], []).sat(clauses)

    try:
        gives, _ = R.paired_minimal_sets(parts, lambda chosen: not stands(chosen, against))
        arguments = [a for a in gives if stands(a)]
        strict_parts = [p for p in parts if p[1] == 0]
        known_not = {}

        def not_so(owner, e):
            lit = R._L(owner, e)
            if lit not in known_not:
                got, _ = R.paired_minimal_sets(strict_parts, lambda chosen: not stands(chosen, ((lit,),)))
                known_not[lit] = [frozenset(i for i, _ in a) for a in got]
            return known_not[lit]

        out = set()
        for a in arguments:
            choices = [[frozenset(i for i, _ in a)]]
            for i, k in sorted(a):
                if not k:
                    continue
                m = system.by_id[i]
                for xid, e, _ in m.excs:
                    if xid not in licence:
                        choices.append(not_so(m.owner, e))
            for combo in itertools.product(*choices):
                out.add(frozenset().union(*combo))
    except (_TooMany, S.StepLimit):
        return None
    return sorted((u for u in out if not any(o < u for o in out)), key=lambda u: (len(u), sorted(u)))
