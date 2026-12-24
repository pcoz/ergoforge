# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An oracle for the tests only. It takes the pieces and the joint TOGETHER, as one world, and enumerates.

It shares no code with ergoforge.reason. It reads the pieces' statements as data and applies the
meanings of statements directly. The library never uses it.

The presumption: a statement whose exception is not known, and which the practitioner allowed
to take the exception as not so, is applied as though the exception were not so; this says nothing about the
exception. Here "known" is read from the strict completions of the whole (ALWAYS statements, correspondences and
particulars). A statement whose exception is known so says nothing; one whose exception is not known and is held
back says nothing. A question about an exception's own thing is answered without presuming it.
"""
import itertools

import ergoforge as I

TWO = (I.FOLLOWS_FROM, I.SUFFICIENT_FOR, I.KIND_OF, I.REQUIRED_FOR, I.DEFINED_AS, I.GOES_WITH, I.BRINGS_ABOUT,
       I.CANNOT_BOTH)


def _holds(a, label, lit):
    return (a[(label, lit.h)] == lit.v) == lit.pos


def _plain(label, st):
    """The statement's condition, leaving its exceptions aside."""
    k = st.kind

    def every(ls):
        return lambda a: all(_holds(a, label, l) for l in ls)
    if k in TWO:
        A, B = every(st.this), every(st.that)
        if k == I.REQUIRED_FOR:
            return lambda a: B(a) <= A(a)
        if k == I.DEFINED_AS:
            return lambda a: A(a) == B(a)
        if k == I.CANNOT_BOTH:
            return lambda a: not (A(a) and B(a))
        return lambda a: A(a) <= B(a)          # follows, sufficient, kind of, brings about, goes with (one way)
    if k == I.ONE_OF:
        return lambda a: sum(_holds(a, label, l) for l in st.among) == 1
    return lambda a: any(_holds(a, label, l) for l in st.among)


def _key(label, st):
    if st.kind in TWO:
        sides = (frozenset(st.this), frozenset(st.that))
        if st.kind in (I.DEFINED_AS, I.CANNOT_BOTH):
            sides = frozenset(sides)
    else:
        sides = frozenset(st.among)
    return (label, st.kind, sides, frozenset(e for e, _ in st.exceptions))


class World:
    """pieces: list of (label, piece, case or None); joints: list of (label, joint, label of a, label of b)."""

    def __init__(self, pieces, joints=()):
        self.things, self.dom = [], {}
        self.members = []      # (id, things, strict fn or None, firmness)
        self.stmts = {}        # id -> (label, statement, plain condition, [(exception id, literal, choice)])
        for label, p, case in pieces:
            for t in p.things:
                self.things.append((label, t.handle))
                self.dom[(label, t.handle)] = t.values if t.values else (False, True)
            for st in p.statements:
                if st.kind not in I.REASONED or st.holds == I.POSSIBLY:
                    continue
                mid = (label, "s", st.number)
                plain = _plain(label, st)
                exc = [((label, st.number, n), e, u) for n, (e, u) in enumerate(st.exceptions)]
                strict = None
                if st.holds == I.ALWAYS:
                    strict = (lambda a, plain=plain, exc=exc, lb=label:
                              any(_holds(a, lb, e) for _, e, _ in exc) or plain(a))
                ths = {(label, l.h) for l in (list(st.this) + list(st.that) if st.kind in TWO else list(st.among))}
                ths |= {(label, e.h) for _, e, _ in exc}
                self.members.append((mid, ths, strict, st.held))
                self.stmts[mid] = (label, st, plain, exc)
            if case is not None:
                for x in case.particulars:
                    self.members.append(((label, "p", x.number), {(label, x.lit.h)},
                                         (lambda a, l=x.lit, lb=label: _holds(a, lb, l)), x.held))
        for jl, j, la, lb in joints:
            for c in j.correspondences:
                if c.how == I.LOOK_ALIKE_ONLY:
                    continue
                A = lambda a, c=c, la=la: _holds(a, la, c.a)
                B = lambda a, c=c, lb=lb: _holds(a, lb, c.b)
                f = {I.A_GIVES_B: lambda a, A=A, B=B: A(a) <= B(a),
                     I.B_GIVES_A: lambda a, A=A, B=B: B(a) <= A(a),
                     I.EACH_EXACTLY: lambda a, A=A, B=B: A(a) == B(a),
                     I.NOT_BOTH: lambda a, A=A, B=B: not (A(a) and B(a))}[c.how]
                ths = {(la, c.a.h), (lb, c.b.h)}
                if c.only_when is not None:
                    wl = la if c.only_when[0] == "a" else lb
                    w = c.only_when[1]
                    f = (lambda a, f=f, wl=wl, w=w: (not _holds(a, wl, w)) or f(a))
                    ths.add((wl, w.h))
                self.members.append(((jl, "j", c.number), ths, f, c.held))
        self.byid = {m[0]: m for m in self.members}

    def strict_completions(self, ids, extra=None):
        out = []
        ms = [self.byid[i] for i in ids]
        for vals in itertools.product(*[self.dom[t] for t in self.things]):
            a = dict(zip(self.things, vals))
            if extra and any(a[t] != v for t, v in extra.items()):
                continue
            if all(m[2] is None or m[2](a) for m in ms):
                out.append(a)
        return out

    def known(self, ids, W):
        """Exception id -> True (so), False (not so) or None (not known), from the strict completions."""
        out = {}
        for i in ids:
            if i in self.stmts:
                label, st, plain, exc = self.stmts[i]
                for xid, e, u in exc:
                    vals = {_holds(a, label, e) for a in W}
                    out[xid] = True if vals == {True} else False if vals == {False} else None
        return out

    def presumable(self, ids, W, asked):
        k = self.known(ids, W)
        return {xid for i in ids if i in self.stmts for xid, e, u in self.stmts[i][3]
                if u == I.TAKE_AS_NOT and k[xid] is None and (self.stmts[i][0], e.h) != asked}

    def ranked(self, ids, extra=None, asked=None, licence=None):
        W = self.strict_completions(ids, extra)
        k = self.known(ids, W)
        may = self.presumable(ids, W, asked)
        if licence is not None:
            may &= licence
        props = []
        for i in ids:
            if i not in self.stmts:
                continue
            label, st, plain, exc = self.stmts[i]
            if any(k[x] is True for x, _, _ in exc):
                continue
            if any(k[x] is None and x not in may for x, _, _ in exc):
                continue
            presumed = any(k[x] is None for x, _, _ in exc)
            if st.holds == I.NORMALLY:
                props.append((_key(label, st), plain))
            elif presumed:
                props.append((("presumed",) + _key(label, st), plain))
        return [(a, len({key for key, f in props if not f(a)})) for a in W]

    def outcome(self, label, lit, ids=None, extra=None, licence=None):
        ids = list(self.byid) if ids is None else ids
        W = self.ranked(ids, extra, (label, lit.h), licence)
        if not W:
            return ("EMPTY", None)
        vals = [_holds(a, label, lit) for a, _ in W]
        if all(vals):
            return (I.FOLLOWS, I.ALWAYS)
        if not any(vals):
            return (I.DENIAL_FOLLOWS, I.ALWAYS)
        r = min(x for _, x in W)
        bv = [_holds(a, label, lit) for a, x in W if x == r]
        if all(bv):
            return (I.FOLLOWS, I.NORMALLY)
        if not any(bv):
            return (I.DENIAL_FOLLOWS, I.NORMALLY)
        return (I.OPEN, None)

    def component(self, thing):
        comp, grew = {thing}, True
        while grew:
            grew = False
            for m in self.members:
                if m[1] & comp and not m[1] <= comp:
                    comp |= m[1]
                    grew = True
        return [m[0] for m in self.members if m[1] & comp]

    def lines(self, label, lit):
        """Every minimal set of members from which, taken alone, the same outcome (and qualification) results,
        with no presumption the whole does not use."""
        target = self.outcome(label, lit)
        allids = list(self.byid)
        licence = self.presumable(allids, self.strict_completions(allids), (label, lit.h))
        items = sorted(self.component((label, lit.h)))
        found = []
        for n in range(len(items) + 1):
            for combo in itertools.combinations(items, n):
                s = frozenset(combo)
                if any(f <= s for f in found):
                    continue
                if self.outcome(label, lit, ids=list(s), licence=licence) == target:
                    found.append(s)
        return target, found

    def firmness(self, ids):
        order = {I.UNSURE: 0, I.FAIRLY_SURE: 1, I.SURE: 2}
        return min((self.byid[i][3] for i in ids), key=lambda g: order[g])
