# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The completions of a part of a piece, searched and never listed.

A problem is given as variables (the things), each with its list of values; strict clauses, which every completion
satisfies; and normal propositions, each a key with its clauses, which a completion may break. A clause is a tuple of
literals (variable, value, so): it holds when at least one literal holds; a literal holds when the variable has the
value (so=True) or has another value (so=False). The rank of a completion is the number of distinct keys it breaks.

The search assigns a variable at a time, depth first, and passes consequences along: whenever a variable is given or a
value ruled out, every clause on it is examined, and a strict clause left with one way to hold forces it. A normal
proposition is broken as soon as one of its clauses cannot hold. A search runs under a bound on rank: once that many
keys are broken, every key not yet broken is treated as strict. Each search is bounded in steps (decisions); at the
bound it raises StepLimit, and the caller must say the question was not reached. Nothing here depends on the order of
iteration of a set or a dictionary of strings, so the answers do not depend on the hash seed.
"""

from . import crossings

STEP_LIMIT = 200000
MOST_STEPS = [0]          # the most steps any one search has taken since this was last set to [0] (for `reach`)


class StepLimit(Exception):
    """A search reached its bound before finding out. Never an answer."""

    def __init__(self, steps, size):
        Exception.__init__(self, steps, size)
        self.steps, self.size = steps, size


_NOTHING = None
_FALSE = False


class Part:
    """Variables that no clause and no normal proposition joins to any variable outside them."""

    def __init__(self, vars_, doms, hard, soft, keys):
        self.vars = list(vars_)                       # global variable keys, in a fixed order
        self.index = {v: i for i, v in enumerate(self.vars)}
        self.doms = [tuple(d) for d in doms]
        self.vidx = [{val: k for k, val in enumerate(d)} for d in self.doms]
        self.full = [(1 << len(d)) - 1 for d in self.doms]
        self.n = len(self.vars)
        self.keys = list(keys)                        # the normal propositions' keys, in a fixed order
        self.kidx = {k: i for i, k in enumerate(self.keys)}
        self.hard = [self._clause(c) for c in hard]
        self.hard = [c for c in self.hard if c is not True]
        self.soft = []
        self.skey = []
        for k, c in soft:
            cc = self._clause(c)
            if cc is True:
                continue
            self.soft.append(cc)
            self.skey.append(self.kidx[k])
        self.occ_h = [[] for _ in range(self.n)]
        for ci, c in enumerate(self.hard):
            for v in sorted({l[0] for l in c}):
                self.occ_h[v].append(ci)
        self.occ_s = [[] for _ in range(self.n)]
        for si, c in enumerate(self.soft):
            for v in sorted({l[0] for l in c}):
                self.occ_s[v].append(si)
        self.soft_of_key = [[] for _ in self.keys]
        for si, k in enumerate(self.skey):
            self.soft_of_key[k].append(si)
        # a fixed order of variables (most clauses first) and of values (those keeping most normal clauses first)
        deg = [len(self.occ_h[v]) + len(self.occ_s[v]) for v in range(self.n)]
        self.order = sorted(range(self.n), key=lambda v: (-deg[v], v))
        self.rank_of = [0] * self.n
        for r, v in enumerate(self.order):
            self.rank_of[v] = r
        score = [[0] * len(d) for d in self.doms]
        for c in self.soft:
            for v, bit, so in c:
                k = bit.bit_length() - 1
                if so:
                    score[v][k] += 1
                else:
                    for j in range(len(self.doms[v])):
                        if j != k:
                            score[v][j] += 1
        self.prefer = [[1 << k for k in sorted(range(len(self.doms[v])), key=lambda k: (-score[v][k], k))]
                       for v in range(self.n)]
        self._memo = {}
        self.spent = 0                                # steps taken on every question put to this part
        self.allowance = None                         # the most of them before crossings.Enough is raised
        self.case = self.swept = None                 # crossings.py's: how its crossings would be worked, and the sweep
        self.laid = None                              # crossings.py's: the case kept for `where` and `nearest`

    def _clause(self, c):
        """Into (variable index, bit, so). True if the clause always holds; literals that never hold are dropped."""
        out = []
        for var, val, so in c:
            i = self.index[var]
            k = self.vidx[i].get(val)
            if k is None:                 # a value the thing cannot take: never so
                if not so:
                    return True
                continue
            lit = (i, 1 << k, bool(so))
            if (i, 1 << k, not so) in out:
                return True
            if lit not in out:
                out.append(lit)
        return tuple(out)

    def lits(self, clauses):
        out = []
        for c in clauses:
            cc = self._clause(c)
            if cc is not True:
                out.append(cc)
        return out

    # ------------------------------------------------------------ the one search
    def solve(self, extra=(), limit=None, fixed=None, hold=frozenset()):
        """A completion satisfying the strict clauses, `extra` (clauses in global form), `fixed` ({variable: value})
        and every clause of the keys in `hold`, breaking at most `limit` keys (None: any number).
        Returns (rank, broken keys as a tuple, {variable: value}) or None if there is none."""
        mk = (tuple(extra), limit, None if fixed is None else tuple(sorted(fixed.items(), key=repr)),
              tuple(sorted(hold, key=repr)))
        if mk in self._memo:
            return self._memo[mk]
        res = self._solve(self.lits(extra), limit, fixed or {}, hold)
        self._memo[mk] = res
        return res

    def _solve(self, extra, limit, fixed, hold):
        n = self.n
        nkeys = len(self.keys)
        if limit is None or limit > nkeys:
            limit = nkeys
        masks = list(self.full)
        hard = self.hard
        occ_h = self.occ_h
        held = sorted(self.kidx[k] for k in hold if k in self.kidx)
        units = [c[0] for c in extra if len(c) == 1]       # forced at the start: never undone below it
        extra = [c for c in extra if len(c) != 1]
        if extra or held:
            hard = list(hard)
            occ_h = [list(x) for x in occ_h]
            more = list(extra)
            for k in held:
                more += [self.soft[si] for si in self.soft_of_key[k]]
            for c in more:
                ci = len(hard)
                hard.append(c)
                for v in sorted({l[0] for l in c}):
                    occ_h[v].append(ci)
        else:
            more = []
        heldset = set(held)
        soft, skey, occ_s = self.soft, self.skey, self.occ_s
        broken = [False] * nkeys
        for k in held:
            broken[k] = True          # never counted: its clauses are strict here; marked so they are skipped as soft
        state = [0]                   # keys broken (not counting those held)
        trail = []
        steps = [0]

        def scan(c):
            unk = None
            cnt = 0
            for lit in c:
                v, bit, so = lit
                m = masks[v]
                if m & bit:
                    if m == bit:
                        if so:
                            return _NOTHING
                    else:
                        cnt += 1
                        if cnt > 1:
                            return _NOTHING
                        unk = lit
                elif not so:
                    return _NOTHING
            if cnt == 0:
                return _FALSE
            return unk

        def force(lit, queue):
            v, bit, so = lit
            m = masks[v]
            new = (m & bit) if so else (m & ~bit)
            if new == 0:
                return False
            if new != m:
                trail.append((v, m))
                masks[v] = new
                queue.append(v)
            return True

        def rescan(queue):
            for si in range(len(soft)):
                if broken[skey[si]]:
                    continue
                r = scan(soft[si])
                if r is _NOTHING:
                    continue
                if r is _FALSE:
                    return False
                if not force(r, queue):
                    return False
            return True

        def propagate(queue):
            while queue:
                v = queue.pop()
                for ci in occ_h[v]:
                    r = scan(hard[ci])
                    if r is _NOTHING:
                        continue
                    if r is _FALSE or not force(r, queue):
                        return False
                for si in occ_s[v]:
                    k = skey[si]
                    if broken[k]:
                        continue
                    r = scan(soft[si])
                    if r is _NOTHING:
                        continue
                    if r is _FALSE:
                        broken[k] = True
                        trail.append((-1, k))
                        state[0] += 1
                        if state[0] > limit:
                            return False
                        if state[0] == limit and not rescan(queue):
                            return False
                    elif state[0] == limit:
                        if not force(r, queue):
                            return False
            return True

        def undo(mark):
            while len(trail) > mark:
                x, y = trail.pop()
                if x >= 0:
                    masks[x] = y
                else:
                    broken[y] = False
                    state[0] -= 1

        # the start: what is fixed, every strict clause once, every normal clause once
        queue = []
        for lit in units:
            if not force(lit, queue):
                return None
        for var, val in sorted(fixed.items(), key=repr):
            i = self.index[var]
            k = self.vidx[i].get(val)
            if k is None or not force((i, 1 << k, True), queue):
                return None
        for c in hard:
            r = scan(c)
            if r is _FALSE or (r is not _NOTHING and not force(r, queue)):
                return None
        for si in range(len(soft)):
            k = skey[si]
            if broken[k]:
                continue
            r = scan(soft[si])
            if r is _FALSE:
                broken[k] = True
                trail.append((-1, k))
                state[0] += 1
                if state[0] > limit:
                    return None
            elif r is not _NOTHING and state[0] == limit:
                if not force(r, queue):
                    return None
        if state[0] == limit and not rescan(queue):
            return None
        if not propagate(queue):
            return None
        prefer, rank_of = self.prefer, self.rank_of

        def pick():
            """An unassigned variable of the first clause not yet satisfied (strict clauses first, then the clauses
            of normal propositions not yet broken); -1 if every clause is satisfied, when the variables left can
            take any value without changing whether the completion is admitted or its rank."""
            for group in (hard, None):
                cs = hard if group is not None else soft
                for ci in range(len(cs)):
                    if group is None and broken[skey[ci]]:
                        continue
                    best = -1
                    for v, bit, so in cs[ci]:
                        m = masks[v]
                        if so:
                            if m == bit:
                                best = -2
                                break
                            if m & bit and (best < 0 or rank_of[v] < rank_of[best]):
                                best = v
                        else:
                            if not m & bit:
                                best = -2
                                break
                            if m != bit and (best < 0 or rank_of[v] < rank_of[best]):
                                best = v
                    if best >= 0:
                        return best
            return -1

        def dfs():
            steps[0] += 1
            self.spent += 1
            if self.allowance is not None and self.spent > self.allowance:
                raise crossings.Enough()
            if steps[0] > STEP_LIMIT:
                raise StepLimit(steps[0] - 1, n)
            v = pick()
            if v < 0:
                return True
            m = masks[v]
            for bit in prefer[v]:
                if not m & bit:
                    continue
                mark = len(trail)
                trail.append((v, m))
                masks[v] = bit
                if propagate([v]) and dfs():
                    return True
                undo(mark)
            return False

        try:
            ok = dfs()
        finally:
            if steps[0] > MOST_STEPS[0]:
                MOST_STEPS[0] = steps[0]
        if not ok:
            return None
        model = {}
        for i in range(n):
            m = masks[i]
            model[self.vars[i]] = self.doms[i][(m & -m).bit_length() - 1]     # free ones: their first value left
        bk = tuple(self.keys[k] for k in range(nkeys) if broken[k] and k not in heldset)
        return (state[0], bk, model)

    # ------------------------------------------------------------ what is asked of a part
    def sat(self, extra=(), fixed=None):
        return self.solve(extra, None, fixed) is not None

    def least(self, extra=(), fixed=None, hold=frozenset()):
        """The least rank of a completion with `extra` and `fixed`, and one such completion; None if there is none."""
        res = self.solve(extra, None, fixed, hold)
        if res is None:
            return None
        while res[0] > 0:
            nxt = self.solve(extra, res[0] - 1, fixed, hold)
            if nxt is None:
                break
            res = nxt
        return res

    def below(self, extra, bound):
        """Is there a completion with `extra` of rank at most `bound`? Its rank, or None."""
        res = self.solve(extra, bound)
        return None if res is None else res[0]

    def broken_sets(self, r, extra=()):
        """Every distinct set of keys broken by a completion of least rank r (r is the least rank of the part)."""
        if r == 0:
            return [frozenset()]
        found, seen = set(), set()
        stack = [frozenset()]
        while stack:
            h = stack.pop()
            if h in seen:
                continue
            seen.add(h)
            res = self.solve(extra, r, None, h)
            if res is None:
                continue
            b = frozenset(res[1])
            found.add(b)
            for k in sorted(b, key=repr, reverse=True):
                stack.append(h | {k})
        return sorted(found, key=lambda s: sorted(map(repr, s)))


def _sigkey(sig):
    return (sig[0], sorted(sig[1]))


def _stands(part):
    """Has the part a completion?"""
    return crossings.answer(part, part.sat, lambda table: table is not None, STEP_LIMIT)


def _outcome_on(part, yes, no):
    y = part.sat(yes)
    n = part.sat(no)
    if y and not n:
        return "yes always"
    if n and not y:
        return "no always"
    if not y and not n:
        return "empty"
    a = part.least(yes)[0]
    b = part.below(no, a)
    if b is None:
        return "yes normally"
    if b < a:
        return "no normally"
    if a == 0:
        return "open"
    return "open" if part.below(no, a - 1) is None else "no normally"


def _parts(vars_, doms, hard, soft):
    """Split into parts. `soft` is a list of (key, clause)."""
    parent = {v: v for v in vars_}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def join(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            if repr(ra) < repr(rb):
                parent[rb] = ra
            else:
                parent[ra] = rb
    for c in hard:
        vs = [l[0] for l in c]
        for x in vs[1:]:
            join(vs[0], x)
    first_of_key = {}
    for k, c in soft:
        vs = [l[0] for l in c]
        for x in vs[1:]:
            join(vs[0], x)
        if vs:
            if k in first_of_key:
                join(first_of_key[k], vs[0])
            else:
                first_of_key[k] = vs[0]
    groups = {}
    for v in vars_:
        groups.setdefault(find(v), []).append(v)
    dom = dict(zip(vars_, doms))
    part_of = {}
    parts = []
    for root in sorted(groups, key=repr):
        vs = groups[root]
        pi = len(parts)
        for v in vs:
            part_of[v] = pi
        parts.append(vs)
    hard_by = [[] for _ in parts]
    for c in hard:
        if not c:
            hard_by.append(None)          # an empty clause: nothing can stand
            continue
        hard_by[part_of[c[0][0]]].append(c)
    soft_by = [[] for _ in parts]
    keys_by = [[] for _ in parts]
    empty_keys = []
    for k, c in soft:
        if not c:
            empty_keys.append(k)
            continue
        p = part_of[c[0][0]]
        soft_by[p].append((k, c))
        if k not in keys_by[p]:
            keys_by[p].append(k)
    built = []
    for p, vs in enumerate(parts):
        built.append(Part(vs, [dom[v] for v in vs], hard_by[p], soft_by[p], sorted(keys_by[p], key=repr)))
    impossible = len(hard_by) > len(parts)
    return built, part_of, impossible, sorted(set(empty_keys), key=repr)


class Space:
    """The completions of a problem, asked about and never listed.

    vars_: the variables (things) in a fixed order; doms: their values; hard: strict clauses; soft: (key, clause)
    pairs; row_keys: the variables a row of the listing method shows (for the first completion in its order).
    `with_extra(clauses)` gives the same problem with more strict clauses of one literal each (what is learned),
    sharing the parts and what they have already found."""

    def __init__(self, vars_, doms, hard, soft, row_keys):
        self.vars = list(vars_)
        self.dom = dict(zip(self.vars, [tuple(d) for d in doms]))
        self.parts, self.part_of, self.impossible, self.always_broken = _parts(self.vars, doms, hard, soft)
        self.row_keys_ = list(row_keys)
        self._merged = {}
        self.extra = {}
        self._least = None
        self._comps = {}          # residual part's signature -> Part (shared by every view of this problem)
        self._resid = {}

    def with_extra(self, units):
        """The same problem with each clause of `units` (one literal each) added."""
        other = Space.__new__(Space)
        other.__dict__.update(self.__dict__)
        other._least = None
        other._resid = {}
        extra = {}
        for c in units:
            extra.setdefault(self.part_of[c[0][0]], []).append(tuple(c))
        other.extra = {p: tuple(sorted(set(cs), key=repr)) for p, cs in extra.items()}
        return other

    def size(self):
        return max([p.n for p in self.parts] or [0])

    def _x(self, ps):
        out = []
        for p in ps:
            out += self.extra.get(p, ())
        return tuple(out)

    # --- which part a question is about
    def _group(self, clauses):
        touched = sorted({self.part_of[l[0]] for c in clauses for l in c})
        if len(touched) == 1:
            return touched, self.parts[touched[0]], self._x(touched)
        if not touched:
            return touched, None, ()
        key = tuple(touched)
        if key not in self._merged:
            vs, doms, hard, soft = [], [], [], []
            for p in touched:
                part = self.parts[p]
                vs += part.vars
                doms += part.doms
                hard += [self._back(part, c) for c in part.hard]
                soft += [(part.keys[part.skey[si]], self._back(part, c)) for si, c in enumerate(part.soft)]
            keys = sorted({k for k, _ in soft}, key=repr)
            self._merged[key] = Part(vs, doms, hard, soft, keys)
        return touched, self._merged[key], self._x(touched)

    @staticmethod
    def _back(part, c):
        return tuple((part.vars[v], part.doms[v][bit.bit_length() - 1], so) for v, bit, so in c)

    def _sat(self, p):
        return self.parts[p].sat(self._x([p]))

    def _pleast(self, p):
        return self.parts[p].least(self._x([p]))

    def _others_sat(self, touched):
        return all(self._sat(p) for p in range(len(self.parts)) if p not in touched)

    def _others_least(self, touched):
        tot = 0
        for p in range(len(self.parts)):
            if p in touched:
                continue
            r = self._pleast(p)
            if r is None:
                return None
            tot += r[0]
        return tot

    # --- the questions
    def __bool__(self):
        return not self.impossible and all(self._sat(p) for p in range(len(self.parts)))

    def empty(self):
        return not self

    def sat_where(self, keep):
        """Are the parts whose variables pass `keep` all satisfiable? (for the statuses of one joined group)"""
        if self.impossible:
            return False
        return all(self._sat(p) for p in range(len(self.parts)) if self.parts[p].vars and keep(self.parts[p].vars[0]))

    def exists(self, clauses, local=False):
        """Is there a completion satisfying `clauses`? With `local`, only the parts the clauses touch are looked at."""
        if self.impossible or any(not c for c in clauses):
            return False
        touched, part, ext = self._group(clauses)
        if not local and not self._others_sat(touched):
            return False
        return True if part is None else part.sat(ext + tuple(clauses))

    def least(self):
        if self._least is None:
            if not self:
                self._least = 0
            else:
                self._least = len(self.always_broken) + sum(self._pleast(p)[0] for p in range(len(self.parts)))
        return self._least

    def min_rank(self, clauses):
        if self.impossible or any(not c for c in clauses):
            return None
        touched, part, ext = self._group(clauses)
        rest = self._others_least(touched)
        if rest is None:
            return None
        if part is None:
            return rest + len(self.always_broken)
        r = part.least(ext + tuple(clauses))
        return None if r is None else rest + r[0] + len(self.always_broken)

    # --- residual parts: what is left of a part once what is learned is passed along through its strict clauses
    def residual(self, pi):
        """(None if what is learned cannot stand with the part's strict clauses; else (masks, components)), where
        each component is (Part, its variables) of the clauses left. Components with the same clauses are one Part."""
        if pi in self._resid:
            return self._resid[pi]
        part = self.parts[pi]
        masks = list(part.full)
        units = [c[0] for c in part.lits(self._x([pi])) if len(c) == 1] if self.extra.get(pi) else []
        res = None
        ok = all(len(c) for c in part.lits(self._x([pi])))
        changed = True
        if ok:
            for v, bit, so in units:
                new = (masks[v] & bit) if so else (masks[v] & ~bit)
                if new == 0:
                    ok = False
                    break
                masks[v] = new
        while ok and changed:
            changed = False
            for c in part.hard:
                unk, sat_ = [], False
                for v, bit, so in c:
                    m = masks[v]
                    if m & bit:
                        if m == bit:
                            if so:
                                sat_ = True
                                break
                        else:
                            unk.append((v, bit, so))
                    elif not so:
                        sat_ = True
                        break
                if sat_:
                    continue
                if not unk:
                    ok = False
                    break
                if len(unk) == 1:
                    v, bit, so = unk[0]
                    new = (masks[v] & bit) if so else (masks[v] & ~bit)
                    if new == 0:
                        ok = False
                        break
                    if new != masks[v]:
                        masks[v] = new
                        changed = True
        if ok:
            def left(c):
                out = []
                for v, bit, so in c:
                    m = masks[v]
                    if m & bit:
                        if m == bit:
                            if so:
                                return None
                        else:
                            out.append((v, bit, so))
                    elif not so:
                        return None
                return tuple(out)
            hard = [x for x in (left(c) for c in part.hard) if x is not None]
            broken = set()
            soft = []
            for si, c in enumerate(part.soft):
                k = part.skey[si]
                x = left(c)
                if x is None:
                    continue
                if not x:
                    broken.add(k)
                else:
                    soft.append((k, x))
            soft = [(k, x) for k, x in soft if k not in broken]
            # components of what is left
            par = list(range(part.n))

            def find(a):
                while par[a] != a:
                    par[a] = par[par[a]]
                    a = par[a]
                return a
            first = {}
            for c in hard + [x for _, x in soft]:
                for l in c[1:]:
                    ra, rb = find(c[0][0]), find(l[0])
                    if ra != rb:
                        par[max(ra, rb)] = min(ra, rb)
            for k, x in soft:
                if k in first:
                    ra, rb = find(first[k]), find(x[0][0])
                    if ra != rb:
                        par[max(ra, rb)] = min(ra, rb)
                else:
                    first[k] = x[0][0]
            groups = {}
            for c in hard:
                groups.setdefault(find(c[0][0]), ([], []))[0].append(c)
            for k, x in soft:
                groups.setdefault(find(x[0][0]), ([], []))[1].append((k, x))
            comps = {}
            for root in sorted(groups):
                hc, sc = groups[root]
                vs = sorted({l[0] for c in hc for l in c} | {l[0] for _, x in sc for l in x})
                # a dictionary key only: equal sets make one key whatever their order; the Part is built sorted
                sig = (pi, frozenset((v, masks[v]) for v in vs), frozenset(hc), frozenset(sc))
                if sig not in self._comps:
                    hc = sorted(hc)
                    sc = sorted(sc)
                    doms, back = [], {}
                    for v in vs:
                        vals = tuple(part.doms[v][j] for j in range(len(part.doms[v])) if masks[v] >> j & 1)
                        doms.append(vals)
                    conv = lambda c: tuple((part.vars[v], part.doms[v][bit.bit_length() - 1], so) for v, bit, so in c)
                    keys = sorted({part.keys[k] for k, _ in sc}, key=repr)
                    self._comps[sig] = Part([part.vars[v] for v in vs], doms, [conv(c) for c in hc],
                                            [(part.keys[k], conv(x)) for k, x in sc], keys)
                for v in vs:
                    comps[part.vars[v]] = sig
            res = (masks, comps, len(broken))
        self._resid[pi] = res
        return res

    def _part_ok(self, q):
        """Can part q stand with what is learned? (every component of what is left of it can)"""
        ok = self._resid.get(("ok", q))
        if ok is None:
            r = self.residual(q)
            ok = r is not None and all(_stands(self._comps[sig]) for sig in sorted(set(r[1].values()), key=_sigkey))
            self._resid[("ok", q)] = ok
        return ok

    def status(self, lit, keep):
        """'so', 'not so' or 'not known': the literal's value over the completions of the parts whose variables pass
        `keep` ('not known' also when those parts cannot stand, as the listing method finds no row there)."""
        if self.impossible:
            return "not known"
        for q in range(len(self.parts)):
            if self.parts[q].vars and keep(self.parts[q].vars[0]) and not self._part_ok(q):
                return "not known"
        var, val, so = lit
        pi = self.part_of[var]
        masks, comps, _ = self.residual(pi)
        part = self.parts[pi]
        v = part.index[var]
        k = part.vidx[v].get(val)
        m = masks[v]
        mine = comps.get(var)
        if k is None or not m & (1 << k):
            return "not so" if so else "so"
        if m == 1 << k:
            return "so" if so else "not so"
        if mine is None:
            return "not known"
        sub = self._comps[mine]

        def search():
            y = sub.sat(((lit,),))
            n = sub.sat((((var, val, not so),),))
            return "so" if y and not n else "not so" if n and not y else "not known"

        def read(table):
            return {"yes always": "so", "no always": "not so"}.get(crossings.outcome(table, sub, lit), "not known")
        return crossings.answer(sub, search, read, STEP_LIMIT)

    def _resid_outcome(self, lit):
        """The outcome for one literal, from the residual parts (None if this way does not apply)."""
        var, val, so = lit
        pi = self.part_of[var]
        for q in range(len(self.parts)):
            if not self._part_ok(q):
                return "empty"
        masks, comps, _ = self.residual(pi)
        part = self.parts[pi]
        mine = comps.get(var)
        v = part.index[var]
        k = part.vidx[v].get(val)
        m = masks[v]
        if mine is None:
            # the thing is given by what is learned, or free of every clause left
            holds_ = None
            if k is not None and m == 1 << k:
                holds_ = so
            elif k is None or not m & (1 << k):
                holds_ = not so
            if holds_ is None:
                return "open"          # free: some completion of least rank has it each way
            return "yes always" if holds_ else "no always"
        sub = self._comps[mine]

        def search():
            return _outcome_on(sub, ((lit,),), ((((var, val, not so),),))) if sub.sat() else "empty"
        return crossings.answer(sub, search, lambda table: crossings.outcome(table, sub, lit), STEP_LIMIT)

    def outcome(self, yes, no):
        """('empty'|'yes always'|'no always'|'yes normally'|'no normally'|'open'), by the meanings reason.py gives."""
        if len(yes) == 1 and len(yes[0]) == 1 and len(no) == 1 and len(no[0]) == 1 and not self.impossible:
            return self._resid_outcome(yes[0][0])
        if not self:
            return "empty"
        touched, part, ext = self._group(list(yes) + list(no))
        if part is None:
            raise ValueError("a proposition about nothing")
        yes, no = ext + tuple(yes), ext + tuple(no)
        y = part.sat(yes)
        n = part.sat(no)
        if y and not n:
            return "yes always"
        if n and not y:
            return "no always"
        if not y and not n:
            return "empty"
        a = part.least(yes)[0]
        b = part.below(no, a)
        if b is None:
            return "yes normally"
        if b < a:
            return "no normally"
        if a == 0:
            return "open"
        return "open" if part.below(no, a - 1) is None else "no normally"

    def values(self, var):
        """(values the variable takes in some completion, values it takes in some completion of least rank)."""
        if not self:
            return [], []
        pi = self.part_of[var]
        p, ext = self.parts[pi], self._x([pi])
        r = p.least(ext)[0]
        every, best = [], []
        for val in self.dom[var]:
            if p.sat(ext, fixed={var: val}):
                every.append(val)
                if p.solve(ext, r, {var: val}) is not None:
                    best.append(val)
        return every, best

    def broken_sets(self):
        """Every distinct set of keys broken by a completion of least rank."""
        if not self:
            return []
        out = [frozenset(self.always_broken)]
        for pi, p in enumerate(self.parts):
            ext = self._x([pi])
            r = p.least(ext)[0]
            if r == 0:
                continue
            mine = p.broken_sets(r, ext)
            out = [a | b for a in out for b in mine]
        return out

    def row_keys(self):
        return list(self.row_keys_)

    def witness(self, clauses):
        """The first row, in the listing's order (keys sorted, values compared by repr), of a completion satisfying
        `clauses`, of least rank among those. None if there is none."""
        if self.min_rank(clauses) is None:
            return None
        touched, merged, mext = self._group(clauses)

        def group_of(var):
            p = self.part_of[var]
            if p in touched:
                return ("m",), merged, mext + tuple(clauses)
            return ("p", p), self.parts[p], self._x([p])
        targets, fixed, env = {}, {}, {}
        for var in sorted(self.row_keys_):
            gk, part, cl = group_of(var)
            if gk not in targets:
                targets[gk] = part.least(cl)[0]
                fixed[gk] = {}
            for val in sorted(self.dom[var], key=repr):
                trial = dict(fixed[gk])
                trial[var] = val
                if part.solve(cl, targets[gk], trial) is not None:
                    fixed[gk] = trial
                    env[var] = val
                    break
            else:
                raise AssertionError("no value of a row key can be had at least rank")
        return env
