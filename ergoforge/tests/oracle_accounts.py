# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An oracle for "what could account for it?".
For the tests only; it shares no code with the library.

It reads one piece's statements and one case's particulars as data, and works by plain enumeration over every
assignment of values to every thing of the piece (no components, no search budgets, no caches):

- W: the assignments that satisfy every statement held always (an exception, where so, lets it off), every
  particular, and the observation.
- Wanting: W empty. The clashing sets are the minimal sets of those strict items no assignment satisfies.
- Known: an exception is known so if so in all of W, known not so if so in none.
- Usable: "brings about" statements held always or normally, none of whose exceptions is known so.
- Licence: some usable statement has the observation, as a literal, on its second side.
- Rank: the distinct normal propositions an assignment breaks, counting only statements held
  normally whose every exception is known not so.
- Accounts: partial assignments to the other things, producing the observation by firing usable statements in
  their own direction until nothing changes; minimal under inclusion.
- Routes: minimal sets of usable statements through which the account alone produces the observation.
"""
import itertools

import ergoforge as I

_ORDER = {I.UNSURE: 0, I.FAIRLY_SURE: 1, I.SURE: 2}


def _true(a, lit):
    return (a[lit.h] == lit.v) == lit.pos


def _all(a, lits):
    return all(_true(a, l) for l in lits)


def _plain(st):
    k = st.kind
    if k == I.ONE_OF:
        return lambda a: sum(1 for l in st.among if _true(a, l)) == 1
    if k == I.AT_LEAST_ONE:
        return lambda a: any(_true(a, l) for l in st.among)
    A = lambda a: _all(a, st.this)
    B = lambda a: _all(a, st.that)
    if k == I.REQUIRED_FOR:
        return lambda a: (not B(a)) or A(a)
    if k == I.DEFINED_AS:
        return lambda a: A(a) == B(a)
    if k == I.CANNOT_BOTH:
        return lambda a: not (A(a) and B(a))
    return lambda a: (not A(a)) or B(a)


def _prop(st):
    if st.kind in (I.ONE_OF, I.AT_LEAST_ONE):
        sides = frozenset(st.among)
    elif st.kind in (I.DEFINED_AS, I.CANNOT_BOTH):
        sides = frozenset([frozenset(st.this), frozenset(st.that)])
    else:
        sides = (frozenset(st.this), frozenset(st.that))
    return (st.kind, st.holds, sides, frozenset(e for e, _ in st.exceptions))


def _minimal_hitting(family, n):
    """Minimal subsets of range(n) (as bitmasks) that meet every mask of `family`; by plain enumeration."""
    found = []
    for size in range(n + 1):
        for combo in itertools.combinations(range(n), size):
            m = 0
            for i in combo:
                m |= 1 << i
            if any(f & m == f for f in found):
                continue
            if all(x & m for x in family):
                found.append(m)
    return found


class Oracle:
    def __init__(self, piece, case, obs):
        self.piece, self.obs = piece, obs
        self.things = [t.handle for t in piece.things]
        self.dom = {t.handle: (t.values if t.values else (False, True)) for t in piece.things}
        self.stmts = [s for s in piece.statements if s.kind in I.REASONED and s.holds != I.POSSIBLY]
        strict = []
        for s in self.stmts:
            if s.holds == I.ALWAYS:
                f = _plain(s)
                ex = [e for e, _ in s.exceptions]
                strict.append((("s", s.number), lambda a, f=f, ex=ex: any(_true(a, e) for e in ex) or f(a)))
        for p in (case.particulars if case is not None else []):
            strict.append((("p", p.number), lambda a, l=p.lit: _true(a, l)))
        strict.append((("o", 1), lambda a: _true(a, obs)))
        self.strict = strict
        self.given = {p.lit.h for p in (case.particulars if case is not None else [])}
        self.every = []
        for vals in itertools.product(*[self.dom[h] for h in self.things]):
            a = dict(zip(self.things, vals))
            viol = 0
            for i, (_, f) in enumerate(strict):
                if not f(a):
                    viol |= 1 << i
            self.every.append((a, viol))
        self.W = [a for a, v in self.every if v == 0]

    def _ids(self, mask):
        return frozenset(self.strict[i][0] for i in range(len(self.strict)) if mask >> i & 1)

    def _rules_out(self, test):
        family = [v for a, v in self.every if test(a)]
        return sorted((self._ids(m) for m in _minimal_hitting(family, len(self.strict))),
                      key=lambda s: (len(s), sorted(s)))

    def _produce(self, start, sts):
        have = set(start)
        while True:
            new = {l for s in sts if all(x in have for x in s.this) for l in s.that} - have
            if not new:
                return have
            have |= new

    def _stands(self, test):
        if not self.W:
            return None
        if all(test(a) for a in self.W):
            return ("so", I.ALWAYS)
        least = min(self.rank[id(a)] for a in self.W)
        best = [a for a in self.W if self.rank[id(a)] == least]
        if all(test(a) for a in best):
            return ("so", I.NORMALLY)
        if any(test(a) for a in self.W):
            return ("can", None)
        return ("ruled out", None)

    def answer(self):
        obs = self.obs
        if not self.W:
            return {"outcome": I.PIECE_WANTING, "clashes": self._rules_out(lambda a: True)}
        status = {}
        for s in self.stmts:
            for k, (e, _) in enumerate(s.exceptions):
                vals = {_true(a, e) for a in self.W}
                status[(s.number, k)] = "so" if vals == {True} else "not so" if vals == {False} else "not known"
        usable = [s for s in self.stmts if s.kind == I.BRINGS_ABOUT
                  and not any(status[(s.number, k)] == "so" for k in range(len(s.exceptions)))]
        if not any(obs in s.that for s in usable):
            return {"outcome": I.NOT_LICENSED}
        props = {}
        for s in self.stmts:
            if s.holds == I.NORMALLY and all(status[(s.number, k)] == "not so" for k in range(len(s.exceptions))):
                props.setdefault(_prop(s), _plain(s))
        self.rank = {id(a): sum(1 for f in props.values() if not f(a)) for a in self.W}
        # the things that can take part: those on the first side of a usable statement (a literal on no first side
        # never fires anything, so no minimal account holds it)
        hs = [h for h in self.things if h != obs.h and any(l.h == h for s in usable for l in s.this)]
        choices = [[None] + [I.Lit(h, v, p) for v in (self.dom[h] if not isinstance(self.dom[h][0], bool) else (True,))
                             for p in (True, False)] for h in hs]
        producing = []
        for pick in itertools.product(*choices):
            S = frozenset(l for l in pick if l is not None)
            if S and obs in self._produce(S, usable):
                producing.append(S)
        accounts = [S for S in producing if not any(o < S for o in producing)]
        out = []
        for S in accounts:
            routes = []
            for size in range(1, len(usable) + 1):
                for combo in itertools.combinations(usable, size):
                    R = frozenset(s.number for s in combo)
                    if any(r <= R for r, _ in routes):
                        continue
                    if obs in self._produce(S, combo):
                        routes.append((R, combo))
            rs = []
            for R, combo in routes:
                holds = I.ALWAYS if all(s.holds == I.ALWAYS and not s.exceptions for s in combo) else I.NORMALLY
                firm = min((s.held for s in combo), key=lambda g: _ORDER[g])
                unknown = frozenset((s.number, e) for s in combo for k, (e, _) in enumerate(s.exceptions)
                                    if status[(s.number, k)] == "not known")
                rs.append((R, holds, firm, unknown))
            test = lambda a, S=S: _all(a, S)
            st = self._stands(test)
            out.append({"members": S, "routes": frozenset(rs),
                        "holds": I.ALWAYS if any(r[1] == I.ALWAYS for r in rs) else I.NORMALLY,
                        "stands": st,
                        "parts": {l: self._stands(lambda a, l=l: _true(a, l)) for l in S},
                        "ruled out by": self._rules_out(test) if st[0] == "ruled out" else []})
        live = [x for x in out if x["stands"][0] != "ruled out"]
        must = bool(live) and all(any(_all(a, x["members"]) for x in live) for a in self.W)
        apart = None
        if len(live) >= 2:
            apart = {}
            for h in self.things:
                if h == obs.h or h in self.given:
                    continue
                per = {}
                for v in self.dom[h]:
                    lr = [a for a in self.W if a[h] == v]
                    if lr:
                        per[v] = frozenset(x["members"] for x in live if not any(_all(a, x["members"]) for a in lr))
                if any(1 <= len(g) < len(live) for g in per.values()):
                    apart[h] = per
        return {"outcome": I.ACCOUNTS, "accounts": {x["members"]: x for x in out}, "must": must, "apart": apart}
