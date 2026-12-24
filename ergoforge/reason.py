# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The meanings of an answer: what holds in every completion, and what holds in every completion that breaks the fewest
normal propositions.

A system is one standing piece, possibly with other pieces reached through joints. Pieces are never merged:
each piece enumerates its own completions; across a joint the sender sends, for each combination of its things
that the joint names, the minimal sets of normal propositions it must break to admit that combination; the
receiver applies the joint's correspondences as statements between the two sides and joins what it receives
to its own (rank = size of the union). The listing method, which writes every completion out, is written plainly, for pieces of up to about eighteen things (ROW_LIMIT).

The searches over sets (the smallest sets with a property) are taken from the library hole-form at its pin
(hole_form_pin.py); the four names below are thin calls to it.

That listing method is kept as the reference. The questions are put through `System.space`, which answers them either
from the listed rows (METHOD "listing") or by search without listing.
Both give the same answers wherever the listing method runs.
"""
import itertools
import os
from fractions import Fraction

from . import amounts as A
from . import terms as T
from .model import Lit
from . import search as S
from . import hole_form_pin

METHOD = os.environ.get("ERGOFORGE_METHOD", "search")
# How "what would settle it" finds the smallest sets of facts that would settle an open question. The default,
# "evidence", is settling.py's search. The others are kept for comparison: "size"
# tries sets by size under SEARCH_BUDGET; "proofs" is hole-form's find.ways by proofs; "bound" does as "proofs" where
# every member is strict, and elsewhere finds the sets by
# hole-form's method "bound", with the certifier's proof that a question is open as the function it asks for.
# "evidence" goes from a set that fails only to the sets that add something the evidence of its failing turns on, and
# works the sets out when the answer's open part is first looked at.
SETTLE = os.environ.get("ERGOFORGE_SETTLE", "evidence")
SETTLE_METHODS = ("size", "proofs", "bound", "evidence")
# How the lines of reasoning for an answer held in the normal course are searched for: "above" (the default) tries
# only the sets that contain a set every line must contain (supports.py); "size" tries every connected set, and is kept
# as the reference. Also settable by the environment variable ERGOFORGE_LINES.
LINES = os.environ.get("ERGOFORGE_LINES", "above")
# Whether what has been worked out for one set of statements, or one fact learned, is used for the others. "off"
# works each afresh, and is kept as the reference. Also settable by the environment variable ERGOFORGE_KEPT.
KEPT = os.environ.get("ERGOFORGE_KEPT", "on")
LINES_METHODS = ("size", "above")

def _clash_steps():
    """CLASH_STEP_LIMIT from ERGOFORGE_CLASH_STEPS, checked."""
    raw = os.environ.get("ERGOFORGE_CLASH_STEPS", "2000000")
    try:
        n = int(raw)
    except ValueError:
        n = 0
    if n < 1 or str(n) != raw.strip():
        raise ValueError("ERGOFORGE_CLASH_STEPS is a whole number of steps, one or more, not %r." % (raw,))
    return n


# The steps the search for statements that cannot stand together may take: calls made inside hole-form's
# search module while find.clashes runs. Also settable by the environment variable ERGOFORGE_CLASH_STEPS.
CLASH_STEP_LIMIT = _clash_steps()
SETTLE_LIMIT = 100000        # calls of the decision function one search by proofs may make (hole-form's own default)
# Calls one search by the method "bound" may make. Its second stage tests every set above a set of the first stage
# that is not itself a settling set, each by full evaluations, so its limit is set at the number of sets the search by
# size may try: where it cannot finish, it stops after about the work the search by size did, and says so.
SETTLE_BOUND_LIMIT = 1 << 14
CANDIDATE_LIMIT = 2000000    # candidate sets one search for connected minimal sets may produce (search method)

ROW_LIMIT = 1 << 18          # completions one piece may enumerate for one question
SEARCH_BUDGET = 1 << 14      # evaluations one search for minimal sets may make


class Unreached(Exception):
    """The method did not reach an answer. This is not 'does not follow'."""


def settle_method():
    """The method of "what would settle it" in force: SETTLE, checked."""
    if SETTLE not in SETTLE_METHODS:
        raise ValueError('The method of "what would settle it" is "size", "proofs", "bound" or "evidence", not %r. It is set by '
                         'ERGOFORGE_SETTLE.' % (SETTLE,))
    return SETTLE


def lines_method():
    """The method of the search for lines of reasoning in force: LINES, checked."""
    if LINES not in LINES_METHODS:
        raise ValueError('The method of the search for lines of reasoning is "size" or "above", not %r. It is set '
                         'by ERGOFORGE_LINES.' % (LINES,))
    return LINES


# ---------------------------------------------------------------- the searches over sets, from hole-form

def _search():
    """The searches of the pinned library."""
    return hole_form_pin.holeform().search


def minimal_hitting_sets(family):
    """The smallest sets that meet every set of the family (holeform.search.minimal_hitting_sets)."""
    return _search().minimal_hitting_sets(family)


def paired_minimal_sets(items, prop):
    """(minimal sets having prop, minimal sets whose removal destroys prop). prop must be kept when items are added
    (holeform.search.paired_minimal_sets)."""
    return _search().paired_minimal_sets(items, prop)


def minimal_sets_by_search(items, prop, connected=None, must=None, budget=SEARCH_BUDGET):
    """Every minimal subset of items having prop, for a prop that need not be kept under adding (normal consequence),
    tried by size under the budget (holeform.search.minimal_sets_by_search). Returns (sets, complete)."""
    return _search().minimal_sets_by_search(items, prop, connected=connected, must=must, budget=budget)


def minimal_sets_above(items, prop, seeds, things_of=None, start=None, must_item=None, budget=None, limit=None):
    """Every minimal set having prop among the sets that contain one of `seeds`, tried by size under the budget
    (holeform.search.minimal_sets_above; the budget and the limit are this module's where None). Returns
    (sets, complete)."""
    return _search().minimal_sets_above(items, prop, seeds, things_of=things_of, start=start, must_item=must_item,
                                        budget=SEARCH_BUDGET if budget is None else budget,
                                        limit=CANDIDATE_LIMIT if limit is None else limit)


def clashing_sets(system, comp, strict):
    """The smallest sets of the strict members `strict` that cannot stand together over the things `comp` (see
    clash_search), as a list of sets of member ids; the callers put them in their order."""
    return clash_search(system, comp, strict)[0]


_GENERATOR_FLAGS = 0x20 | 0x100 | 0x200       # CO_GENERATOR, CO_COROUTINE, CO_ASYNC_GENERATOR


class _StepCount:
    """Counts the calls made inside hole-form's search module while it is set, and at `limit` stops that search by
    hole-form's own stop, keeping the clashes its pair search had already found. Any trace function already
    set is handed every event."""

    def __init__(self, find, search, limit):
        self.find, self.file, self.limit = find, search.__file__, limit
        self.n, self.stopped, self.found = 0, False, []

    def __enter__(self):
        import sys
        self.before = sys.gettrace()
        sys.settrace(self)
        return self

    def __call__(self, frame, event, arg):
        if event == "call" and not self.stopped and frame.f_code.co_filename == self.file:
            self.n += 1
            if self.n > self.limit:
                if frame.f_code.co_flags & _GENERATOR_FLAGS:
                    # a stop raised as a generator is entered, resumed or closed is not carried out of it (the
                    # interpreter reports it as ignored and the search runs on): it is raised at the generator's next
                    # line, or, where it is being closed and has none, at the next step
                    return self._stop_at_line
                self._stop(frame)
        return self.before(frame, event, arg) if self.before is not None else None

    def _stop_at_line(self, frame, event, arg):
        if event == "line" and not self.stopped:
            self._stop(frame)
        return self._stop_at_line if not self.stopped else None

    def _stop(self, frame):
        import sys
        self.stopped = True
        f = frame
        while f is not None:
            if f.f_code.co_filename == self.file and f.f_code.co_name == "paired_minimal_sets":
                self.found = [frozenset(x) for x in f.f_locals.get("found", [])]
                break
            f = f.f_back
        sys.settrace(self.before)
        raise self.find._Stop()

    def __exit__(self, *exc):
        import sys
        sys.settrace(self.before)
        return False


def clash_search(system, comp, strict, extras=()):
    """(the smallest sets of the strict members `strict` that cannot stand together over the things `comp`, whether
    every such set was found), by hole-form's finder of clashes (find.clashes). Each member is given to it as a
    statement (a correspondence as a statement of its joint, a particular as a particular, what was observed as a
    report) with its words; whether a set can stand is whether its completions are not empty. No limit is put on the
    calls of that function; the search stops after CLASH_STEP_LIMIT steps, and the sets
    found by then are returned, each a smallest set that cannot stand together. `extras` are things taken as so in
    every completion, as the change of a "what if" is in the changed world; the sets are of members only."""
    from . import sentences
    if not strict:
        return paired_minimal_sets(strict, lambda s: not system.space(comp, s, extras=extras))[0], True
    whats = {"statement": "statement", "particular": "particular", "correspondence": "statement",
             "observation": "report", "worked out": "particular", "arithmetic": "statement"}
    statements, by_key = [], {}
    for mid in sorted(strict):
        m = system.by_id[mid]
        where = ("joint %d" if mid[0] == "j" else "piece %d") % mid[1]
        st = {"what": whats[m.kind], "piece": where, "number": mid[2], "text": sentences._inline(system, mid)}
        statements.append(st)
        by_key[(st["what"], st["piece"], st["number"])] = mid

    def consistent(sub):
        return bool(system.space(comp, frozenset(by_key[(x["what"], x["piece"], x["number"])] for x in sub),
                                 extras=extras))
    order = sorted(strict)
    found, complete = smallest_clashes(statements, consistent)
    sets = [frozenset(order[i] for i in f) for f in found]
    # the amounts of a piece that cannot stand with its definitions: their own search may have stopped at the bound
    complete = complete and all(getattr(system.by_id[m].obj, "complete", True) for m in strict
                                if system.by_id[m].kind == "arithmetic")
    return sets, complete


def smallest_clashes(statements, consistent):
    """(the smallest sets of `statements` that cannot stand together, as sets of their places in the list, whether every
    such set was found), by hole-form's finder of clashes under CLASH_STEP_LIMIT steps. `consistent(sub)` is
    given a list of the statements of a subset and says whether they can stand together; a set that cannot stand must
    still not stand when statements are added. Each set returned is a smallest one, whether or not the search
    finished."""
    import sys
    hf = hole_form_pin.holeform()
    find = hf.find
    with _StepCount(find, hf.search, CLASH_STEP_LIMIT) as steps:
        held = find.clashes(consistent, statements, limit=sys.maxsize)
    sets = [frozenset(h["position"]) for h in held["holes"]]
    if steps.stopped:
        for f in steps.found:
            s = frozenset(f)
            if s not in sets:
                sets.append(s)
        sets.sort(key=lambda s: (len(s), sorted(s)))
    return sets, not steps.stopped and held.get("complete", True) is not False


# ---------------------------------------------------------------- literals and conditions

def lit_true(env, pi, lit):
    return (env[(pi, lit.h)] == lit.v) == lit.pos


def condition(pi, st):
    """The condition a reasoned statement puts on completions, as a function of an environment."""
    k = st.kind
    if k in T.TWO_SIDED:
        a, b = st.this, st.that

        def A(env):
            return all(lit_true(env, pi, l) for l in a)

        def B(env):
            return all(lit_true(env, pi, l) for l in b)
        if k in (T.FOLLOWS_FROM, T.SUFFICIENT_FOR, T.KIND_OF, T.BRINGS_ABOUT, T.GOES_WITH):
            return lambda env: (not A(env)) or B(env)
        if k == T.REQUIRED_FOR:
            return lambda env: (not B(env)) or A(env)
        if k == T.DEFINED_AS:
            return lambda env: A(env) == B(env)
        if k == T.CANNOT_BOTH:
            return lambda env: not (A(env) and B(env))
    if k == T.ONE_OF:
        ls = st.among
        return lambda env: sum(1 for l in ls if lit_true(env, pi, l)) == 1
    if k == T.AT_LEAST_ONE:
        ls = st.among
        return lambda env: any(lit_true(env, pi, l) for l in ls)
    raise ValueError(k)


def witness(pi, st):
    """What a 'possibly' statement records as able to be so."""
    k = st.kind
    excs = [e for e, _ in st.exceptions]

    def clear(env):
        return not any(lit_true(env, pi, e) for e in excs)
    if k in T.TWO_SIDED and k != T.CANNOT_BOTH:
        ls = list(st.this) + list(st.that)
        return lambda env: clear(env) and all(lit_true(env, pi, l) for l in ls)
    c = condition(pi, st)
    return lambda env: clear(env) and c(env)


# ---------------------------------------------------------------- the same conditions as clauses (for the search)

def _L(pi, l):
    return ((pi, l.h), l.v, l.pos)


def _N(pi, l):
    return ((pi, l.h), l.v, not l.pos)


def neg_lit(x):
    return (x[0], x[1], not x[2])


def condition_clauses(pi, st):
    """The condition of `condition(pi, st)` as clauses: every clause must hold."""
    k = st.kind

    def imp(a, b):
        return [tuple(_N(pi, x) for x in a) + (_L(pi, y),) for y in b]
    if k in T.TWO_SIDED:
        a, b = st.this, st.that
        if k in (T.FOLLOWS_FROM, T.SUFFICIENT_FOR, T.KIND_OF, T.BRINGS_ABOUT, T.GOES_WITH):
            return imp(a, b)
        if k == T.REQUIRED_FOR:
            return imp(b, a)
        if k == T.DEFINED_AS:
            return imp(a, b) + imp(b, a)
        if k == T.CANNOT_BOTH:
            return [tuple(_N(pi, x) for x in a) + tuple(_N(pi, y) for y in b)]
    if k == T.ONE_OF:
        ls = list(st.among)
        out = [tuple(_L(pi, x) for x in ls)]
        for i in range(len(ls)):
            for j in range(i + 1, len(ls)):
                out.append((_N(pi, ls[i]), _N(pi, ls[j])))
        return out
    if k == T.AT_LEAST_ONE:
        return [tuple(_L(pi, x) for x in st.among)]
    raise ValueError(k)


def corr_clauses(pa, pb, c):
    a, b = _L(pa, c.a), _L(pb, c.b)
    if c.how == T.A_GIVES_B:
        out = [(neg_lit(a), b)]
    elif c.how == T.B_GIVES_A:
        out = [(neg_lit(b), a)]
    elif c.how == T.EACH_EXACTLY:
        out = [(neg_lit(a), b), (neg_lit(b), a)]
    elif c.how == T.NOT_BOTH:
        out = [(neg_lit(a), neg_lit(b))]
    else:
        return None
    if c.only_when is None:
        return out
    side, lit = c.only_when
    w = _N(pa if side == "a" else pb, lit)
    return [cl + (w,) for cl in out]


class Pred:
    """A proposition about a completion, as clauses that must all hold (`yes`), with the clauses of its denial (`no`)
    where it has a short one. Called on an environment, it says whether it holds there."""

    def __init__(self, yes, no=None):
        self.yes = tuple(tuple(c) for c in yes)
        self.no = None if no is None else tuple(tuple(c) for c in no)

    def __call__(self, env):
        return all(any((env[t] == v) == so for t, v, so in c) for c in self.yes)


def pred_lit(pi, lit):
    x = _L(pi, lit)
    return Pred([(x,)], [(neg_lit(x),)])


def pred_all(pi, lits):
    xs = [_L(pi, l) for l in lits]
    return Pred([(x,) for x in xs], [tuple(neg_lit(x) for x in xs)])


def pred_value(t, v):
    x = (t, v, True)
    return Pred([(x,)], [(neg_lit(x),)])


def witness_pred(pi, st):
    """`witness(pi, st)` as a Pred."""
    k = st.kind
    clear = [(_N(pi, e),) for e, _ in st.exceptions]
    if k in T.TWO_SIDED and k != T.CANNOT_BOTH:
        return Pred(clear + [(_L(pi, l),) for l in list(st.this) + list(st.that)])
    return Pred(clear + condition_clauses(pi, st))


def corr_condition(pa, pb, c):
    a, b = c.a, c.b

    def A(env):
        return lit_true(env, pa, a)

    def B(env):
        return lit_true(env, pb, b)
    if c.how == T.A_GIVES_B:
        f = lambda env: (not A(env)) or B(env)
    elif c.how == T.B_GIVES_A:
        f = lambda env: (not B(env)) or A(env)
    elif c.how == T.EACH_EXACTLY:
        f = lambda env: A(env) == B(env)
    elif c.how == T.NOT_BOTH:
        f = lambda env: not (A(env) and B(env))
    else:
        return None
    if c.only_when is None:
        return f
    side, lit = c.only_when
    pw = pa if side == "a" else pb
    return lambda env: (not lit_true(env, pw, lit)) or f(env)


# ---------------------------------------------------------------- members

class Member:
    """One thing a line of reasoning can be made of: a statement, a particular, or a correspondence."""

    def __init__(self, mid, kind, obj, firm, things, strict=None, normal=(), owner=None):
        self.mid, self.kind, self.obj, self.firm = mid, kind, obj, firm
        self.things = frozenset(things)
        self.strict = strict                 # function, or None
        self.normal = tuple(normal)          # (key, function, presumed exception key or None)
        self.owner = owner                   # piece index, or ("joint", index)
        self.excs = []                       # (exception id, literal, choice when not known)
        self.cond = None

    def __repr__(self):
        return "Member(%r)" % (self.mid,)

    def excs_ids(self):
        return [x for x, _, _ in getattr(self, "excs", [])]


def piece_members(pi, piece, case):
    """Members of a piece. A statement's part in the ranking is worked out at each evaluation, from the status
    of its exceptions: see System._normals."""
    out = []
    for st in piece.statements:
        if not st.reasoned() or st.holds == T.POSSIBLY:
            continue
        cond = condition(pi, st)
        excs = [e for e, _ in st.exceptions]

        def full(env, cond=cond, excs=excs):
            return any(lit_true(env, pi, e) for e in excs) or cond(env)
        potential = []                     # the normal propositions this statement can put on the ranking
        if st.holds == T.NORMALLY:
            potential.append(((pi, st.prop_key()), None, None))
        elif any(u == T.TAKE_AS_NOT for _, u in st.exceptions):
            potential.append(((pi, ("presumed", st.prop_key())), None, None))
        things = {(pi, h) for h in st.handles()}
        m = Member(("s", pi, st.number), "statement", st, st.held, things,
                   strict=full if st.holds == T.ALWAYS else None, normal=potential, owner=pi)
        m.cond = cond
        m.excs = [((pi, st.number, k), e, u) for k, (e, u) in enumerate(st.exceptions)]
        m.cond_clauses = condition_clauses(pi, st)
        if m.strict is not None:
            m.strict_clauses = [c + tuple(_L(pi, e) for e in excs) for c in m.cond_clauses]
        out.append(m)
    if case is not None:
        for p in case.particulars:
            m = Member(("p", pi, p.number), "particular", p, p.held, {(pi, p.lit.h)},
                       strict=(lambda env, l=p.lit: lit_true(env, pi, l)), owner=pi)
            m.strict_clauses = [(_L(pi, p.lit),)]
            out.append(m)
    return out


class WorkedOut:
    """A limit decided by the amounts of the case, or a set of limits that no amounts bring about."""

    def __init__(self, lits, used, defined=(), disagrees=None):
        self.lits, self.used = tuple(lits), tuple(used)         # used: the GivenAmount of each amount it rests on
        self.defined = tuple(defined)       # the definitions it is worked out through (definitions.py)
        self.disagrees = disagrees          # for a disagreement: the amount given that its definition contradicts

    def to_data(self):
        return {"lits": [list(l) for l in self.lits], "used": [g.to_data() for g in self.used]}


def amount_members(pi, piece, case):
    """(members, groups not worked out) from the limits of a piece and the amounts of a case. A piece that
    works amounts out from others is worked out with its definitions and the amounts given all at once."""
    if getattr(piece, "definitions", None):
        return linked_members(pi, piece, case)
    limits = piece.raw_limits() if hasattr(piece, "raw_limits") else {}
    if not limits:
        return [], []
    by = {g.handle: g for g in getattr(case, "amounts", [])} if case is not None else {}
    given = {h: (g.low, g.high) for h, g in by.items()}
    try:
        decided, sets, not_done = A.work_out(limits, given)
    except A.NotWorkedOut as e:
        return [], [(frozenset((pi, h) for h in limits), str(e))]

    def firm(o):
        return T.least_firm([g.held for g in o.used] or [T.SURE])
    out = []
    for n, (h, (v, used)) in enumerate(decided.items(), 1):
        o = WorkedOut([Lit(h, True, v)], [by[x] for x in used])
        m = Member(("w", pi, "w%d" % n), "worked out", o, firm(o),
                   {(pi, h)}, strict=(lambda env, l=o.lits[0]: lit_true(env, pi, l)), owner=pi)
        m.strict_clauses = [(_L(pi, o.lits[0]),)]
        out.append(m)
    for n, (core, used) in enumerate(sets, 1):
        o = WorkedOut([Lit(h, True, v) for h, v in sorted(core)], [by[x] for x in used])
        m = Member(("a", pi, "a%d" % n), "arithmetic", o, firm(o),
                   {(pi, h) for h, _ in core},
                   strict=(lambda env, ls=o.lits: not all(lit_true(env, pi, l) for l in ls)), owner=pi)
        m.strict_clauses = [tuple(_N(pi, l) for l in o.lits)]
        out.append(m)
    return out, [(frozenset((pi, h) for h in g), why) for g, why in not_done]


def ground_order(piece, case):
    """The order of preference among the amounts given and the definitions, which settles a choice between two sets of
    grounds held as firmly and as few: the firmest first; within one
    firmness, the amounts given that are not worked out, then definitions, then amounts given for amounts that are
    worked out; then by name."""
    defined = {d.handle for d in piece.definitions}
    grounds = [((-T._FIRM_ORDER[g.held], 2 if g.handle in defined else 0, g.handle), ("fact", g.handle))
               for g in (getattr(case, "amounts", []) if case is not None else [])]
    grounds += [((-T._FIRM_ORDER[d.held], 1, d.handle), ("equality", d.handle)) for d in piece.definitions]
    return [g for _, g in sorted(grounds)]


def linked_members(pi, piece, case):
    """(members, groups not worked out) for a piece with definitions: every definition an equality that holds whether
    or not the case gives the amount it defines, held together with every amount the case gives."""
    limits = piece.raw_limits()
    if not limits and not getattr(case, "amounts", None):
        return [], []
    defs = {d.handle: d for d in piece.definitions}
    equalities = {}
    for h, d in defs.items():
        c, k = d.row()                                  # the amount = sum(c) + k
        row = {x: -q for x, q in c.items()}
        row[h] = row.get(h, Fraction(0)) + 1
        equalities[h] = ({x: q for x, q in row.items() if q != 0}, -k)
    by = {g.handle: g for g in getattr(case, "amounts", [])} if case is not None else {}
    facts = {h: (g.low, g.high) for h, g in by.items()}
    try:
        firm = {("fact", g.handle): T._FIRM_ORDER[g.held] for g in by.values()}
        firm.update({("equality", d.handle): T._FIRM_ORDER[d.held] for d in defs.values()})
        decided, sets, not_done, clashes = A.work_out_linked(limits, equalities, facts, ground_order(piece, case),
                                                             firm, every_clash=_every_ground_clash)
    except A.NotWorkedOut as e:
        return [], [(frozenset((pi, h) for h in limits), str(e))]

    def parts(grounds):
        used = sorted((by[x] for kind, x in grounds if kind == "fact"), key=lambda g: g.handle)
        through = sorted((defs[x] for kind, x in grounds if kind == "equality"), key=lambda d: d.number)
        return used, through

    def firm(o):
        return T.least_firm([g.held for g in o.used] + [d.held for d in o.defined] or [T.SURE])
    out = []
    for n, (h, (v, grounds)) in enumerate(decided.items(), 1):
        used, through = parts(grounds)
        o = WorkedOut([Lit(h, True, v)], used, through)
        m = Member(("w", pi, "w%d" % n), "worked out", o, firm(o),
                   {(pi, h)}, strict=(lambda env, l=o.lits[0]: lit_true(env, pi, l)), owner=pi)
        m.strict_clauses = [(_L(pi, o.lits[0]),)]
        out.append(m)
    for n, (grounds, amounts, complete) in enumerate(clashes, 1):
        # the amounts given and the definitions cannot all hold: a member that no completion meets, joined to every
        # limit on an amount joined to them, so that a question turning on one of them reports it. Where no limit is,
        # it is joined to the piece's first thing: a case that cannot stand is wanting whatever is asked.
        # A piece with no thing has the member all the same, joined to nothing: it is a group of its own, which
        # cannot stand
        things = sorted(h for h, (how, (c, k)) in limits.items() if set(c) & set(amounts))
        first = None
        if things:
            first = Lit(things[0], True, True)
        elif piece.things:
            things = [piece.things[0].handle]
            first = Lit(things[0], True, piece.things[0].domain()[-1])
        used, through = parts(grounds)
        given_defined = [d for d in through if d.handle in by and any(g.handle == d.handle for g in used)]
        o = WorkedOut([], used, through, disagrees=(given_defined or through)[0].handle)
        o.complete = complete       # False where the search for every such set stopped at its bound
        m = Member(("d", pi, "d%d" % n), "arithmetic", o, firm(o), {(pi, h) for h in things},
                   strict=(lambda env: False), owner=pi)
        m.strict_clauses = [(_L(pi, first),), (_N(pi, first),)] if first is not None else [()]
        out.append(m)
    for n, (core, grounds) in enumerate(sets, 1):
        used, through = parts(grounds)
        o = WorkedOut([Lit(h, True, v) for h, v in sorted(core)], used, through)
        m = Member(("a", pi, "a%d" % n), "arithmetic", o, firm(o),
                   {(pi, h) for h, _ in core},
                   strict=(lambda env, ls=o.lits: not all(lit_true(env, pi, l) for l in ls)), owner=pi)
        m.strict_clauses = [tuple(_N(pi, l) for l in o.lits)]
        out.append(m)
    return out, [(frozenset((pi, h) for h in g), why) for g, why in not_done]


def _every_ground_clash(grounds, cannot):
    """For amounts.work_out_linked: (every smallest set of `grounds` for which `cannot` holds, as tuples in the order
    given; whether every such set was found), by the finder of clashes under its bound."""
    statements = [{"what": "particular" if kind == "fact" else "statement", "piece": "piece 0", "number": i,
                   "text": "%s %s" % (kind, name)} for i, (kind, name) in enumerate(grounds)]
    found, complete = smallest_clashes(statements, lambda sub: not cannot([grounds[x["number"]] for x in sub]))
    return [tuple(grounds[i] for i in sorted(f)) for f in found], complete


def joint_members(ji, joint, pa, pb):
    out = []
    for c in joint.correspondences:
        f = corr_condition(pa, pb, c)
        if f is None:
            continue
        things = {(pa, c.a.h), (pb, c.b.h)}
        if c.only_when is not None:
            things.add((pa if c.only_when[0] == "a" else pb, c.only_when[1].h))
        m = Member(("j", ji, c.number), "correspondence", c, c.held, things, strict=f, owner=("joint", ji))
        m.strict_clauses = corr_clauses(pa, pb, c)
        out.append(m)
    return out


# ---------------------------------------------------------------- the system and its evaluation

class System:
    """A standing piece (index 0) and the pieces reached from it through joints. Never merged."""

    def __init__(self, pieces, cases, joints):
        self.pieces = list(pieces)
        self.cases = dict(cases)                   # piece index -> Case or None
        self.joints = list(joints)                 # (joint index, Joint, index of its piece a, index of its piece b)
        self.domains = {}
        self.order = {}
        self.piece_things = {}
        for pi, p in enumerate(self.pieces):
            self.piece_things[pi] = [(pi, t.handle) for t in p.things]
            for k, t in enumerate(p.things):
                self.domains[(pi, t.handle)] = t.domain()
                self.order[(pi, t.handle)] = (pi, k)
        self.members = []
        self.not_worked_out = []                   # [(limits, why)]: no question that touches one is answered
        for pi, p in enumerate(self.pieces):
            self.members += piece_members(pi, p, self.cases.get(pi))
            more, not_done = amount_members(pi, p, self.cases.get(pi))
            self.members += more
            self.not_worked_out += not_done
        for ji, j, pa, pb in self.joints:
            self.members += joint_members(ji, j, pa, pb)
        self.by_id = {m.mid: m for m in self.members}
        self.all_ids = frozenset(self.by_id)
        self._cache = {}

    def add_observation(self, lit, pi=0):
        """Take a literal as learned for one question: a strict member of its own kind, apart from
        the case's particulars. Returns its member id."""
        m = Member(("o", pi, 1), "observation", lit, None, {(pi, lit.h)},
                   strict=(lambda env, l=lit: lit_true(env, pi, l)), owner=pi)
        m.strict_clauses = [(_L(pi, lit),)]
        self.members.append(m)
        self.by_id[m.mid] = m
        self.all_ids = frozenset(self.by_id)
        self._cache = {}
        return m.mid

    # --- structure
    def given_things(self):
        return ({(pi, p.lit.h) for pi, c in self.cases.items() if c is not None for p in c.particulars}
                | {t for m in self.members if m.kind == "worked out" for t in m.things})

    def component(self, start, ids=None):
        """The things connected to `start` through members, and the members touching them."""
        ids = self.all_ids if ids is None else ids
        ms = [self.by_id[i] for i in sorted(ids)]
        comp, frontier = set(start), list(start)
        while frontier:
            t = frontier.pop()
            for m in ms:
                if t in m.things:
                    for u in m.things:
                        if u not in comp:
                            comp.add(u)
                            frontier.append(u)
        return frozenset(comp), frozenset(m.mid for m in ms if m.things & comp)

    def components(self):
        seen, out = set(), []
        for pi in sorted(self.piece_things):
            for t in self.piece_things[pi]:
                if t not in seen:
                    c, ids = self.component({t})
                    seen |= c
                    out.append((c, ids))
        # members joined to no thing (amounts of a piece with no thing that cannot stand with its definitions) are a
        # group of their own, over no thing
        bare = frozenset(m.mid for m in self.members if not m.things)
        if bare:
            out.append((frozenset(), bare))
        return out

    def connected(self, ids, start):
        """Is every member of `ids` connected to the things `start` through members of `ids`?"""
        ms = [self.by_id[i] for i in ids]
        reach, grew = set(start), True
        while grew:
            grew = False
            for m in ms:
                if m.things & reach and not m.things <= reach:
                    reach |= m.things
                    grew = True
        return all(m.things & reach for m in ms)

    # --- evaluation
    def rows(self, things, active, extras=(), strict_normals=False, licence=None, withhold=None):
        """The completions of the component `things` under the members `active` and the learned literals `extras`.

        Returns a list of (environment, minimal sets of broken normal propositions). Every row returned is admitted.
        `licence`: the exceptions whose presumption may be used (None: those not known in this evaluation).
        `withhold`: exceptions whose presumption is not to be used (None: the system's own, set per question).
        """
        withhold = self.withhold if withhold is None else frozenset(withhold)
        key = (things, frozenset(active), tuple(sorted(extras, key=repr)), strict_normals,
               None if licence is None else frozenset(licence), withhold)
        if key in self._cache:
            return self._cache[key]
        pis = sorted({t[0] for t in things})
        if not pis:
            return [({}, [frozenset()])]
        active = frozenset(active)
        links = self._links(pis, active)
        status = self.statuses(things, active, extras)
        lic = self._licensed(status, active, licence, withhold)
        ctx = (things, active, tuple(extras), "strict normals" if strict_normals else "rank", (status, lic))
        out = self._grouped(pis, ctx, links)
        self._cache[key] = out
        return out

    withhold = frozenset()

    # --- the completions, asked about without listing them where the method is "search"
    def space(self, things, active, extras=(), strict_normals=False, licence=None, withhold=None):
        """The completions of `things` under `active` and `extras`, as an object the questions are put to (see
        ListedSpace and SearchedSpace). The arguments are those of `rows`."""
        for limits, why in self.not_worked_out:
            if limits & set(things):
                raise Unreached("This turns on limits that could not be worked out: %s." % why)
        if not things and any(not self.by_id[i].things for i in active):
            # the group of members joined to no thing: it stands where every such member is met by the empty completion
            bare = [self.by_id[i] for i in active if not self.by_id[i].things and self.by_id[i].strict is not None]
            return ListedSpace([] if any(not m.strict({}) for m in bare) else [({}, [frozenset()])])
        if METHOD == "listing":
            return ListedSpace(self.rows(things, active, extras, strict_normals, licence, withhold))
        withhold = self.withhold if withhold is None else frozenset(withhold)
        key = ("space", things, frozenset(active), tuple(sorted(extras, key=repr)), strict_normals,
               None if licence is None else frozenset(licence), withhold)
        if key in self._cache:
            return self._cache[key]
        pis = sorted({t[0] for t in things})
        active = frozenset(active)
        links = self._links(pis, active) if pis else {}
        status = self.statuses(things, active, extras, bearing=True) if pis else {}
        lic = self._licensed(status, active, licence, withhold)
        out = SearchedSpace(self._searched(things, active, extras, "strict normals" if strict_normals else "rank",
                                           status, lic, links))
        self._cache[key] = out
        return out

    def _searched(self, things, active, extras, mode, status, lic, links):
        """The search's problem for `things` under `active`: built once for each set of normal propositions in play,
        with what is learned (`extras`) added as clauses of one literal each."""
        pis = sorted({t[0] for t in things})
        joints = {ji for x in links.values() for _, ji in x}
        ms = []
        for i in sorted(active):
            m = self.by_id[i]
            if m.owner in pis or (isinstance(m.owner, tuple) and m.owner[1] in joints):
                ms.append(m)
        normals = []
        if mode != "strict only":
            for m in ms:
                if m.kind == "statement":
                    for k, _ in self._normals(m, status, lic):
                        normals.append((k, m.mid))
        bkey = ("base", things, frozenset(active), mode, tuple(normals))
        base = self._cache.get(bkey)
        if base is None:
            vars_ = sorted(things, key=lambda t: self.order[t])
            hard, soft = [], []
            for m in ms:
                if m.strict is not None:
                    hard += m.strict_clauses
            for k, mid in normals:
                if mode == "strict normals":
                    hard += self.by_id[mid].cond_clauses
                else:
                    soft += [(k, c) for c in self.by_id[mid].cond_clauses]
            # the things a row of the listing method shows (see _grouped and _rows_of)
            row_keys, seen = [], set()
            for root in pis:
                if root in seen:
                    continue
                seen |= self._reach(root, links)
                row_keys += [t for t in self.piece_things[root] if t in things]
                for z, ji in sorted(links.get(root, ())):
                    row_keys += self._joint_things(z, ji, (None, active))
            with _limit():
                base = S.Space(vars_, [self.domains[t] for t in vars_], hard, soft, row_keys)
            self._cache[bkey] = base
        units = [((t, v, pos),) for t, v, pos in sorted(extras, key=repr) if t[0] in pis]
        return base.with_extra(units) if units else base

    def _links(self, pis, active):
        links = {}
        for ji, j, pa, pb in self.joints:
            if pa in pis and pb in pis and any(self.by_id[i].owner == ("joint", ji) for i in active):
                links.setdefault(pa, []).append((pb, ji))
                links.setdefault(pb, []).append((pa, ji))
        self._check_tree(pis, links)
        return links

    def _grouped(self, pis, ctx, links):
        out, seen = None, set()
        for root in pis:
            if root in seen:
                continue
            group = self._reach(root, links)
            seen |= group
            part = self._rows_of(root, None, ctx, links)
            out = part if out is None else _product(out, part)
            if not out:
                break
        return out

    def statuses(self, things, active, extras=(), bearing=False):
        """For each exception of an active statement: 'so', 'not so' or 'not known', read from what the body holds
        strictly (ALWAYS statements, correspondences, particulars and what is learned; nothing normal).
        With `bearing`, only the exceptions whose status can change what a statement puts on the ranking (those of
        statements held normally, and of statements held always with an exception taken as not so when unknown):
        `_normals` gives nothing for any other statement whatever its exceptions' status."""
        key = ("status", things, frozenset(active), tuple(sorted(extras, key=repr)), bearing)
        if key in self._cache:
            return self._cache[key]
        pis = sorted({t[0] for t in things})
        active = frozenset(active)
        excs = [(m, x) for i in sorted(active) for m in [self.by_id[i]] if m.kind == "statement" for x in m.excs
                if not bearing or m.obj.holds == T.NORMALLY or any(u == T.TAKE_AS_NOT for _, _, u in m.excs)]
        out = {}
        if excs and METHOD != "listing":
            links = self._links(pis, active)
            sp = self._searched(things, active, extras, "strict only", {}, frozenset(), links)
            for m, (xid, e, u) in excs:
                group = self._reach(m.owner, links)
                with _limit():
                    out[xid] = sp.status(_L(m.owner, e), lambda v, g=group: v[0] in g)
        elif excs:
            links = self._links(pis, active)
            ctx = (things, active, tuple(extras), "strict only", ({}, frozenset()))
            per_piece = {}
            for m, (xid, e, u) in excs:
                pi = m.owner
                if pi not in per_piece:
                    per_piece[pi] = self._rows_of(pi, None, ctx, links)
                rows = per_piece[pi]
                vals = {lit_true(env, pi, e) for env, _ in rows}
                out[xid] = "so" if vals == {True} else "not so" if vals == {False} else "not known"
        self._cache[key] = out
        return out

    def licensed(self, things, active, extras=(), withhold=None):
        """The presumptions the whole evaluation may use: take-as-not exceptions that are not known."""
        withhold = self.withhold if withhold is None else frozenset(withhold)
        return self._licensed(self.statuses(things, frozenset(active), extras), frozenset(active), None, withhold)

    def _licensed(self, status, active, licence, withhold):
        lic = set()
        for i in active:
            m = self.by_id[i]
            if m.kind != "statement":
                continue
            for xid, e, u in m.excs:
                if u == T.TAKE_AS_NOT and status.get(xid) == "not known" and xid not in withhold:
                    if licence is None or xid in licence:
                        lic.add(xid)
        return frozenset(lic)

    def _normals(self, m, status, lic):
        """What a statement puts on the ranking, given the status of its exceptions.

        Known so: nothing. Not known and not presumed (held back, or not licensed): nothing. Every exception
        known not so: its condition. Not known and presumed: its condition without the exception, which does not
        mention the exception's thing. For an ALWAYS statement only the presumed form is normal."""
        st = m.obj
        states = [status.get(xid, "not known") for xid, _, _ in m.excs]
        if "so" in states:
            return []
        presumed = False
        for (xid, e, u), s in zip(m.excs, states):
            if s == "not known":
                if xid in lic:
                    presumed = True
                else:
                    return []
        if st.holds == T.NORMALLY:
            return [((m.owner, st.prop_key()), m.cond)]
        if presumed:
            return [((m.owner, ("presumed", st.prop_key())), m.cond)]
        return []

    def _reach(self, root, links):
        g, fr = {root}, [root]
        while fr:
            x = fr.pop()
            for y, _ in links.get(x, ()):
                if y not in g:
                    g.add(y)
                    fr.append(y)
        return g

    def _check_tree(self, pis, links):
        seen_edges = set()
        parent = {}
        for root in pis:
            if root in parent:
                continue
            parent[root] = None
            stack = [root]
            while stack:
                x = stack.pop()
                for y, ji in links.get(x, ()):
                    if ji in seen_edges:
                        continue
                    seen_edges.add(ji)
                    if y in parent:
                        raise Unreached("The joints consulted form a loop. The first build does not reason through a loop.")
                    parent[y] = x
                    stack.append(y)

    def _base_rows(self, pi, ctx):
        things, active, extras, mode, (status, lic) = ctx
        mine = [t for t in self.piece_things[pi] if t in things]
        ms = [self.by_id[i] for i in sorted(active) if self.by_id[i].owner == pi]
        stricts = [m.strict for m in ms if m.strict is not None]
        normals = []
        if mode != "strict only":
            for m in ms:
                if m.kind == "statement":
                    normals += self._normals(m, status, lic)
        ex = [(t, v, pos) for (t, v, pos) in extras if t[0] == pi]
        size = 1
        for t in mine:
            size *= len(self.domains[t])
        if size > ROW_LIMIT:
            raise Unreached(listing_sentence(len(mine)))
        out = []
        for vals in itertools.product(*[self.domains[t] for t in mine]):
            env = dict(zip(mine, vals))
            if any((env[t] == v) != pos for t, v, pos in ex):
                continue
            if not all(f(env) for f in stricts):
                continue
            if mode == "strict normals":
                if not all(f(env) for _, f in normals):
                    continue
                out.append((env, frozenset()))
            else:
                out.append((env, frozenset(k for k, f in normals if not f(env))))
        return out

    def _joint_things(self, pi, ji, ctx):
        """The things of piece pi that joint ji names, among the active correspondences."""
        hs = set()
        for i in ctx[1]:
            m = self.by_id[i]
            if m.owner == ("joint", ji):
                hs |= {t for t in m.things if t[0] == pi}
        return sorted(hs)

    def _rows_of(self, pi, exclude, ctx, links):
        rows = [(env, [b]) for env, b in self._base_rows(pi, ctx)]
        for z, ji in sorted(links.get(pi, ())):
            if z == exclude:
                continue
            msg = self._message(z, pi, ji, ctx, links)
            keys = self._joint_things(z, ji, ctx)
            corrs = [self.by_id[i].strict for i in sorted(ctx[1]) if self.by_id[i].owner == ("joint", ji)]
            new = []
            for env, bsets in rows:
                for combo in sorted(msg, key=repr):
                    e2 = dict(env)
                    e2.update(zip(keys, combo))
                    if all(f(e2) for f in corrs):
                        new.append((e2, _minimal([b | m for b in bsets for m in msg[combo]])))
            rows = new
            if not rows:
                break
        return rows

    def _message(self, z, to, ji, ctx, links):
        """What piece z sends piece `to` through joint ji: for each combination of z's things the joint names,
        the minimal sets of normal propositions z must break to admit it."""
        rows = self._rows_of(z, to, ctx, links)
        keys = self._joint_things(z, ji, ctx)
        msg = {}
        for env, bsets in rows:
            msg.setdefault(tuple(env[k] for k in keys), []).extend(bsets)
        return {k: _minimal(v) for k, v in msg.items()}


def _minimal(sets):
    sets = set(sets)
    return sorted((s for s in sets if not any(o < s for o in sets)), key=lambda s: (len(s), sorted(map(repr, s))))


def _product(rows_a, rows_b):
    out = []
    for ea, ba in rows_a:
        for eb, bb in rows_b:
            e = dict(ea)
            e.update(eb)
            out.append((e, _minimal([x | y for x in ba for y in bb])))
    return out


# ---------------------------------------------------------------- a quick proof that something is not settled

class Certifier:
    """Proves "not settled" for what is learned, without working the answer out, where it can (search method only).

    A completion that satisfies every strict member and the condition of every statement that could put a normal
    proposition on the ranking (held normally, or held always with an exception taken as not so when unknown) breaks
    nothing, whatever the statuses of the exceptions and whatever is held back. If two such completions agree with what
    is learned, and the thing asked is so in one and not so in the other, then under what is learned the completions are
    not empty, the least rank is 0, and both ways are among those of least rank: the outcome is "not settled".
    Where no such pair is found, nothing is concluded and the answer is worked out in full. Completions found are kept
    and reused."""

    def __init__(self, system, things, active, lit):
        self.lit = lit
        hard = []
        for i in sorted(active):
            m = system.by_id[i]
            if m.strict is not None:
                hard += m.strict_clauses
            if m.kind == "statement" and (m.obj.holds == T.NORMALLY or any(u == T.TAKE_AS_NOT for _, _, u in m.excs)):
                hard += m.cond_clauses
        vars_ = sorted(things, key=lambda t: system.order[t])
        self.part = S.Part(vars_, [system.domains[t] for t in vars_], hard, [], [])
        self.models = {True: [], False: []}
        self.index = {True: {}, False: {}}
        self.tried = set()
        self.limited = False          # a search for a completion met its bound: "not proved open" may then be wrong

    def _find(self, way, assign):
        idx = self.index[way]
        cands = None
        for tv in assign:
            got = idx.get(tv)
            if not got:
                return False
            cands = set(got) if cands is None else cands & got
            if not cands:
                return False
        return bool(cands) if cands is not None else bool(self.models[way])

    def _solve(self, way, assign):
        key = (way, assign)
        if key in self.tried:
            return False
        self.tried.add(key)
        t, v, so = self.lit
        fixed = dict(assign)
        try:
            res = self.part.solve((((t, v, so if way else not so),),), None, fixed)
        except S.StepLimit:
            self.limited = True
            return False
        if res is None:
            return False
        model = res[2]
        n = len(self.models[way])
        self.models[way].append(model)
        for x, val in model.items():
            self.index[way].setdefault((x, val), set()).add(n)
        return True

    def open(self, assign):
        """True if, under `assign` ({thing: value}) learned, the outcome is proved "not settled"."""
        a = tuple(sorted(assign.items(), key=repr))
        for way in (True, False):
            if not self._find(way, a) and not self._solve(way, a):
                return False
        return True


# ---------------------------------------------------------------- the two ways of answering the same questions

class _limit:
    """Turns a search that reached its bound into Unreached, with a sentence for a person."""

    def __enter__(self):
        return self

    def __exit__(self, kind, e, tb):
        if kind is not None and issubclass(kind, S.StepLimit):
            raise Unreached(not_reached_sentence(e.size)) from None
        return False


_WHAT_TO_DO = ("You can ask about something narrower, or take out or split statements that join many things, "
               "and ask again.")


def steps_words(n):
    """A number of steps as said: "1 step", "2,000,000 steps"."""
    return "1 step" if n == 1 else "%s steps" % "{:,}".format(n)


def not_reached_sentence(size):
    """What a person is told when a search stops at its bound."""
    return ("I stopped before finding out.  I was working through the ways a part of the piece with %d things "
            "joined together could fall, and I reached the limit of %s that one search may take.  This is not "
            "an answer that it does not follow, nor that it is not settled: I did not find out, and nothing in this "
            "answer beyond that point was worked out.  " % (size, steps_words(S.STEP_LIMIT)) + _WHAT_TO_DO)


def listing_sentence(size):
    """What a person is told when the listing method (kept for comparison) meets its limit."""
    return ("I did not answer this.  A part of the piece with %d things joined together is more than the older way "
            "of reasoning, which goes through every way they could fall, will take on.  This is not an answer that "
            "it does not follow, nor that it is not settled: nothing was worked out.  " % size + _WHAT_TO_DO)


_OUTCOMES = {"empty": (T.PIECE_WANTING, None), "yes always": (T.FOLLOWS, T.ALWAYS),
             "no always": (T.DENIAL_FOLLOWS, T.ALWAYS), "yes normally": (T.FOLLOWS, T.NORMALLY),
             "no normally": (T.DENIAL_FOLLOWS, T.NORMALLY), "open": (T.OPEN, None)}


class ListedSpace:
    """The questions answered from the listed rows: the reference."""

    def __init__(self, rows):
        self.rows = rows

    def __bool__(self):
        return bool(self.rows)

    def outcome(self, pred):
        return outcome_of(self.rows, pred)

    def exists(self, pred):
        return any(pred(e) for e, _ in self.rows)

    def least(self):
        return least_rows(self.rows)[0]

    def min_rank(self, pred):
        rs = [rank(b) for e, b in self.rows if pred(e)]
        return min(rs) if rs else None

    def values(self, t):
        _, best = least_rows(self.rows)
        return list({e[t] for e, _ in self.rows}), list({e[t] for e, _ in best})

    def broken_sets(self):
        least, best = least_rows(self.rows)
        return [b for _, bs in best for b in bs if len(b) == least]

    def witness(self, pred):
        yes = [(e, b) for e, b in self.rows if pred(e)]
        if not yes:
            return None
        r = min(rank(b) for _, b in yes)
        pick = [e for e, b in yes if rank(b) == r]
        pick.sort(key=lambda e: [(k, repr(e[k])) for k in sorted(e)])
        return pick[0]

    def row_keys(self):
        return list(self.rows[0][0].keys()) if self.rows else []


class SearchedSpace:
    """The same questions answered by search (search.Space), never listing the completions."""

    def __init__(self, space):
        self.space = space

    def __bool__(self):
        with _limit():
            return bool(self.space)

    def size(self):
        return self.space.size()

    def outcome(self, pred):
        with _limit():
            return _OUTCOMES[self.space.outcome(pred.yes, pred.no)]

    def exists(self, pred):
        with _limit():
            return self.space.exists(pred.yes)

    def least(self):
        with _limit():
            return self.space.least()

    def min_rank(self, pred):
        with _limit():
            return self.space.min_rank(pred.yes)

    def values(self, t):
        with _limit():
            return self.space.values(t)

    def broken_sets(self):
        with _limit():
            return self.space.broken_sets()

    def witness(self, pred):
        with _limit():
            return self.space.witness(pred.yes)

    def row_keys(self):
        return self.space.row_keys()


def minimal_connected_sets(items, prop, things_of, start, must_item, budget=SEARCH_BUDGET, limit=None):
    """The same as `minimal_sets_by_search(items, prop, connected=..., must=...)` where a set is connected when each
    of its members is reached from the things `start` through members of the set, and `must` asks that some member
    pass `must_item` (holeform.search.minimal_connected_sets). Returns (sets, complete); complete is False if the
    budget ran out, or more than `limit` candidates were produced (CANDIDATE_LIMIT, as this module holds it at the
    call, where limit is None)."""
    return _search().minimal_connected_sets(items, prop, things_of, start, must_item, budget=budget,
                                            limit=CANDIDATE_LIMIT if limit is None else limit)


def rank(bsets):
    return min(len(b) for b in bsets)


def least_rows(rows):
    if not rows:
        return 0, []
    r = min(rank(b) for _, b in rows)
    return r, [(e, b) for e, b in rows if rank(b) == r]


def outcome_of(rows, test):
    """(outcome, holds) of a proposition, given as a function of an environment, over the rows."""
    if not rows:
        return T.PIECE_WANTING, None
    vals = [test(e) for e, _ in rows]
    if all(vals):
        return T.FOLLOWS, T.ALWAYS
    if not any(vals):
        return T.DENIAL_FOLLOWS, T.ALWAYS
    _, best = least_rows(rows)
    bv = [test(e) for e, _ in best]
    if all(bv):
        return T.FOLLOWS, T.NORMALLY
    if not any(bv):
        return T.DENIAL_FOLLOWS, T.NORMALLY
    return T.OPEN, None


def settled(oc):
    return oc[0] in (T.FOLLOWS, T.DENIAL_FOLLOWS)
