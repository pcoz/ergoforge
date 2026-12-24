# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The whole read back and the separate task of auditing.

What was not said for the case; what can point different ways; strict statements that clash.
"""
import copy
import itertools

from . import terms as T
from . import reason as R
from . import sentences as S
from .model import Lit

CHECK_THING_LIMIT = 14


class Note:
    def __init__(self, kind, text, data=()):
        self.kind, self.text, self.data = kind, text, tuple(data)


class Notes:
    def __init__(self, items):
        self.items = items

    def say(self):
        return "\n".join(n.text for n in self.items)

    def kinds(self):
        return [n.kind for n in self.items]


def _member_words(system, mid):
    m = system.by_id[mid]
    if m.kind == "arithmetic" and getattr(m.obj, "disagrees", None) is not None:
        # amounts that cannot stand with their definitions: the amounts and the definitions are named
        return "%s (%s)" % (S.worked_out_body(system, m), S.worked_out_from(system, m))
    return S._inline(system, mid)


def _nums(ns):
    return S.join_and([str(n) for n in ns])


class Size:
    """How big a piece is against the reasoner's limit: under the search, the default, the steps one search may take;
    under listing, the completions it may list.

    things: the things the piece holds. joined: the things of its largest group joined through statements that are
    reasoned with; completions: that group's completions. limit: the reasoner's limit in completions, as the library
    holds it at the call (None if it holds none); can: how many things that are each so or not so it allows.
    state: "within", "near" (more than a sixteenth of the limit) or "beyond" (more than the limit).

    Under the search method the limit that matters is the step bound of one search,
    and `reach` is what `questions.reach` returned: the state is "beyond" where the piece is not answerable, "near"
    where finding whether it can stand took more than a sixteenth of the bound, and "within" otherwise. `stops` is
    then the library's plain sentence of what stops it, and `share` the share of the step bound used."""

    def __init__(self, things, joined, completions, limit, members, reach=None):
        self.things, self.joined, self.completions, self.limit = things, joined, completions, limit
        self.members = members              # the statement numbers of the largest group
        self.method = "listing" if reach is None else reach["method"]
        self.stops = self.share = self.steps = self.bound = None
        self.can = None
        if limit is not None:
            self.can, x = 0, limit
            while x >= 2:
                x //= 2
                self.can += 1
        if reach is not None and reach["method"] != "listing":
            self.stops, self.share = reach["what stops it"], reach["share of step bound used"]
            self.steps, self.bound = reach["most steps to stand"], reach["step bound"]
            if not reach["answerable"]:
                self.state = "beyond"
            elif self.share * 16 > 1:
                self.state = "near"
            else:
                self.state = "within"
        elif limit is None or completions <= limit // 16:
            self.state = "within"
        elif completions <= limit:
            self.state = "near"
        else:
            self.state = "beyond"

    def key(self):
        if self.method != "listing":
            return (self.state, self.things, self.joined, self.completions, self.method, self.steps, self.bound)
        return (self.state, self.things, self.joined, self.completions, self.limit)


def _step_limit():
    from . import search
    return search.STEP_LIMIT


def size(piece, case=None):
    """The piece's size against the reasoner's limit.

    With the listing method it reads `reason.ROW_LIMIT` at the call and enumerates nothing. With the search (the
    default) it asks `questions.reach`, which searches once for each part to find whether the piece can stand."""
    system = R.System([piece], {0: None}, [])
    best = (0, 0, frozenset(), frozenset())
    for comp, ids in system.components():
        n = 1
        for t in comp:
            n *= len(system.domains[t])
        if not ids:
            continue
        if (n, len(comp)) > best[:2]:
            best = (n, len(comp), comp, ids)
    n, joined, _, ids = best
    nums = sorted(i[2] for i in ids if i[0] == "s")
    r = None
    if R.METHOD != "listing" and joined:
        from . import questions as Q
        r = Q.reach(piece, case)
    return Size(len(piece.things), joined, n if joined else 0, getattr(R, "ROW_LIMIT", None), nums, reach=r)


def _things_count(n):
    return "%d %s" % (n, "thing" if n == 1 else "things")


def size_sentences(sz):
    """What the page says of a piece near or beyond the limit; "" when it is within it."""
    if sz.state == "within":
        return ""
    head = ("Your piece holds %s, and the largest group of them joined through your statements has %d." % (
        _things_count(sz.things), sz.joined))
    if sz.method != "listing":
        if sz.state == "near":
            return ("%s Finding out whether what you have said can all stand together took %s of the %s steps that "
                    "one search may take. Your piece is near that. Past it, I will still take down, read back and "
                    "keep everything you tell me, but I cannot check that group for statements that clash, and "
                    "questions that need it will not be answered. You can go on as you are, or take out or split "
                    "statements that join many things." % (head, "{:,}".format(sz.steps), "{:,}".format(sz.bound)))
        return ("%s %s Everything you have told me is kept, and you can go on. I cannot check that group for "
                "statements that clash, and questions that need it will not be answered. From the whole read-back "
                "you can remove a statement, save the piece as it stands, or confirm it as it is." % (head, sz.stops))
    can = ("This build can reason over a group of at most %d things that are each so or not so; a thing with more "
           "than two values counts for more than one." % sz.can)
    if sz.state == "near":
        return ("%s %s Your piece is near that. Past it, I will still take down, read back and keep everything you "
                "tell me, but I cannot check that group for statements that clash, and questions that need it will "
                "not be answered. You can go on as you are, or keep the piece within that size." % (head, can))
    return ("%s That is more than this build can reason over. %s Everything you have told me is kept, and you can go "
            "on. I cannot check that group for statements that clash, and questions that need it will not be "
            "answered. From the whole read-back you can remove a statement, save the piece as it stands, or confirm "
            "it as it is." % (head, can))


def clashes_unfinished(nums, found, others=False):
    """The sentence of a search for clashes stopped at its bound."""
    among = (("statement %d" % nums[0]) if len(nums) == 1 else "statements %s" % _nums(nums)) if nums else "them"
    if others and nums:
        among += ", with what is given"
    return ("I stopped before I had found every set of statements that cannot all stand together among %s: the search "
            "reached its limit of %s.  These statements cannot all stand together, so at least one set of them "
            "clashes; I found %s, and there may be more.  This is not a finding that the rest can stand: the piece is "
            "not confirmed as free of clashes.  The limit is set by ERGOFORGE_CLASH_STEPS." % (
                among, R.steps_words(R.CLASH_STEP_LIMIT),
                "none of those sets" if not found else "%d of those sets (listed above)" % found if found > 1
                else "one of those sets (listed above)"))


def check(piece, case=None):
    items = []
    system = R.System([piece], {0: case}, [])
    system.body = None
    # strict statements (and particulars) that cannot stand together
    for comp, ids in system.components():
        try:
            if system.space(comp, ids):
                continue
        except R.Unreached:
            nums = sorted(i[2] for i in ids if i[0] == "s")
            if nums:
                n = 1
                for t in comp:
                    n *= len(system.domains[t])
                sz = Size(len(piece.things), len(comp), n, getattr(R, "ROW_LIMIT", None), nums)
                most = ""
                if R.METHOD == "listing" and sz.can is not None:
                    most = " (at most %d things that are each so or not so)" % sz.can
                elif R.METHOD != "listing":
                    most = " (one search may take at most %s steps, and it stopped there)" % (
                        "{:,}".format(_step_limit()))
                items.append(Note("unchecked", "I could not check whether %s can all stand together: they join %d "
                                  "things, more than this build can reason over%s.  Nothing you said is lost." % (
                                      ("statement %d" % nums[0]) if len(nums) == 1 else "statements %s" % _nums(nums),
                                      len(comp), most), nums))
            continue
        strict = [i for i in ids if system.by_id[i].strict is not None]
        found, complete = R.clash_search(system, comp, strict)
        for s in sorted(found, key=lambda s: (len(s), sorted(s))):
            items.append(Note("clash", "These cannot all stand together: %s.  One of them needs to change." %
                              ";  ".join(_member_words(system, m) for m in sorted(s)),
                              [m[2] for m in sorted(s) if m[0] == "s"]))
        if not complete:
            nums = sorted(m[2] for m in strict if m[0] == "s")
            items.append(Note("clashes not finished", clashes_unfinished(nums, len(found), any(
                m[0] != "s" for m in strict)), nums))
    reasoned = [s for s in piece.statements if s.reasoned()]
    given = {p.lit.h for p in case.particulars} if case is not None else set()
    mentioned = []
    for t in piece.things:
        ms = [s.number for s in reasoned if t.handle in s.handles()]
        if ms:
            mentioned.append((t, ms))
    if case is not None:
        unsaid = [t.phrase for t, _ in mentioned if t.handle not in given]
        if unsaid:
            items.append(Note("unsaid", "You have not said, for this case:  %s." % ";  ".join(unsaid)))
        for u in case.unfitting:
            items.append(Note("unfitting", 'The case records "%s", which no notion of the piece covers.' % u.text))
    else:
        items.append(Note("no case", "No case has been given yet."))
    if piece.complete_texts:
        items.append(Note("complete", "You said this is complete: %s.  The first build does not reason with that, so "
                          "anything you have not said I will still treat as not known." %
                          "; ".join('"%s"' % c for c in piece.complete_texts)))
    else:
        items.append(Note("complete", "You have listed nothing as complete, so anything you have not said I will treat "
                          "as not known."))
    for t, ms in mentioned:
        if len(ms) == 1 and t.handle not in given:
            tail = ", and it is not given for this case" if case is not None else ""
            items.append(Note("one mention", "Statement %d is the only one that mentions %s%s." % (ms[0], t.phrase, tail),
                              ms))
    said = pointing_said(piece)
    if said is None:
        items.append(Note("point", "I did not look for statements that can point different ways: the piece has too "
                          "many things for this first build's read-back."))
    for x in [x for x in said or [] if x["kind"] == "a"]:
        items.append(Note("point", x["text"], x["nums"]))
    later = [x for x in said or [] if x["kind"] == "b"]
    if later:
        items.append(Note("read back lead", READ_BACK_LEAD))
    for x in later:
        items.append(Note("point", x["text"], x["nums"]))
    for st in reasoned:
        if st.holds != T.POSSIBLY:
            continue
        things = {(0, h) for h in st.handles()}
        comp, ids = system.component(things)
        try:
            rows = system.space(comp, ids)
        except R.Unreached:
            continue                    # said once, above, for the group it belongs to
        if rows and not rows.exists(R.witness_pred(0, st)):
            items.append(Note("possibly", "Statement %d says that this can be so: %s.  The rest of what you have said "
                              "rules it out." % (st.number, S.statement_body(st)[len("possibly, "):]), [st.number]))
    for st in piece.statements:
        if st.kind == T.NOT_ENOUGH:
            n = not_enough_note(piece, st)
            if n is not None:
                items.append(n)
    down = [s.number for s in piece.statements if not s.reasoned()]
    if down:
        items.append(Note("taken down", "%s taken down and kept.  I do not reason with %s in this first build, and "
                          "every answer will list %s." % (
                              ("Statement %d is" % down[0]) if len(down) == 1 else "Statements %s are" % _nums(down),
                              "it" if len(down) == 1 else "them", "it" if len(down) == 1 else "them"), down))
    if piece.not_understood_items:
        n = len(piece.not_understood_items)
        items.append(Note("not understood", "You told me %d %s I could not take in.  %s kept in your words, and every "
                          "answer will list %s." % (n, "thing" if n == 1 else "things", "It is" if n == 1 else "They are",
                                                     "it" if n == 1 else "them")))
    return Notes(items)


def pointing(piece):
    """Sets of up to three statements, at least one held normally, that can point different ways.

    A set M can point different ways when some particulars P about its things are such that M with P cannot stand,
    while M without any one of its members can, and P can stand with every ALWAYS statement of the piece. Returns a list of (numbers, normal numbers, always numbers), or None if not looked at.
    """
    sts = [s for s in piece.statements if s.reasoned() and s.holds in (T.ALWAYS, T.NORMALLY)]
    if not any(s.holds == T.NORMALLY for s in sts):
        return []
    handles = sorted({h for s in sts for h in s.handles()})
    if len(handles) > CHECK_THING_LIMIT:
        return None
    doms = [piece.thing_of(h).domain() for h in handles]
    conds = []
    for s in sts:
        c = R.condition(0, s)
        excs = [e for e, _ in s.exceptions]
        conds.append(lambda env, c=c, excs=excs: any(R.lit_true(env, 0, e) for e in excs) or c(env))
    rows = []
    for vals in itertools.product(*doms):
        env = {(0, h): v for h, v in zip(handles, vals)}
        mask = 0
        for i, f in enumerate(conds):
            if not f(env):
                mask |= 1 << i
        rows.append((vals, mask))
    always = 0
    for i, s in enumerate(sts):
        if s.holds == T.ALWAYS:
            always |= 1 << i
    out = []
    pos = {h: k for k, h in enumerate(handles)}
    for size in (2, 3):
        for combo in itertools.combinations(range(len(sts)), size):
            if not any(sts[i].holds == T.NORMALLY for i in combo):
                continue
            if any(set(r) <= set(combo) for r, _ in out if len(r) < size):
                continue
            ms = [sts[i] for i in combo]
            if len({s.prop_key() for s in ms}) < len(ms):
                continue
            # the members must hang together through their things
            reach = set(ms[0].handles())
            grew = True
            while grew:
                grew = False
                for s in ms:
                    if set(s.handles()) & reach and not set(s.handles()) <= reach:
                        reach |= set(s.handles())
                        grew = True
            if not all(set(s.handles()) & reach for s in ms):
                continue
            L = sorted(reach)
            idx = [pos[h] for h in L]
            M = 0
            for i in combo:
                M |= 1 << i
            groups = {}
            for vals, mask in rows:
                groups.setdefault(tuple(vals[k] for k in idx), set()).add(mask & (M | always))
            found = False
            for cube in itertools.product(*[(None,) + tuple(piece.thing_of(h).domain()) for h in L]):
                masks = set()
                for proj, ms_ in groups.items():
                    if all(c is None or c == v for c, v in zip(cube, proj)):
                        masks |= ms_
                # the particulars can stand with the piece's ALWAYS statements; the set with them cannot;
                # the set without any one of its members can
                if not any(m & always == 0 for m in masks):
                    continue
                if any(m & M == 0 for m in masks):
                    continue
                if all(any(m & (M & ~(1 << i)) == 0 for m in masks) for i in combo):
                    found = True
                    break
            if found:
                nums = tuple(sts[i].number for i in combo)
                out.append((combo, (nums, [sts[i].number for i in combo if sts[i].holds == T.NORMALLY],
                                    [sts[i].number for i in combo if sts[i].holds == T.ALWAYS])))
    return [x for _, x in out]


# ---------------------------------------------------------------- "is not by itself enough for"

def not_enough_note(piece, st):
    """Where the rest of the piece makes the first side enough for the second: from the first side's parts alone,
    with nothing else known, the second follows. A Note of kind "not enough", or None."""
    system = R.System([piece], {0: None}, [])
    start = {(0, l.h) for l in list(st.this) + list(st.that)}
    a_side, b_side = S.side(piece, st.this), S.side(piece, st.that)
    try:
        comp, ids = system.component(start)
        comp = frozenset(comp | start)
        extras = tuple(((0, l.h), l.v, l.pos) for l in st.this)
        rows = system.rows(comp, ids, extras=extras)
        if not rows:
            return None
        test = lambda env: all(R.lit_true(env, 0, l) for l in st.that)    # noqa: E731
        oc = R.outcome_of(rows, test)
        if oc[0] != T.FOLLOWS:
            return None
        licence = system.licensed(comp, ids, extras)

        def prop(s):
            return R.outcome_of(system.rows(comp, s, extras=extras, licence=licence), test) == oc
        if oc[1] == T.ALWAYS:
            strict = [i for i in ids if system.by_id[i].strict is not None]
            found, _ = R.paired_minimal_sets(strict, prop)
        else:
            found, _ = R.minimal_sets_by_search(ids, prop, must=lambda s: any(system.by_id[i].normal for i in s))
    except R.Unreached as e:
        return Note("not enough", "I could not check statement %d against the rest of your piece: %s  Nothing you said "
                    "is lost." % (st.number, e), [st.number])
    lines = sorted({tuple(sorted(i[2] for i in s if i[0] == "s")) for s in found}, key=lambda x: (len(x), x))
    lines = [x for x in lines if x]
    if not lines:
        return None
    through = ";  or ".join(("statement %d" % x[0]) if len(x) == 1 else "statements %s" % _nums(x) for x in lines)
    return Note("not enough", "Statement %d says that, where %s, that by itself is not enough to conclude that %s; but "
                "from that alone the rest of your piece concludes that %s, %s, through %s. The two disagree. Change one "
                "of them, or remove one." % (
                    st.number, a_side, b_side, b_side,
                    "always" if oc[1] == T.ALWAYS else "in the normal course", through),
                [st.number] + sorted({n for x in lines for n in x}))


# ---------------------------------------------------------------- what is actually so

READ_BACK_LEAD = ("The statements below do not disagree as written.  Read back from a case where its conclusion is not "
                  "so, a statement can deny what another concludes.  Each place where that can happen is said below, so "
                  "that you can check it is what you intend.")


def _neg(l):
    return l._replace(pos=not l.pos)


def own_rules(st):
    """What a statement concludes in its own direction, as its read-back says it does:
    (premises, mode, literals). Mode "all": each literal is
    so; mode "not all": not all of them are so."""
    k = st.kind
    if k in T.MANY_SIDED:
        L = list(st.among)
        out = []
        for i, l in enumerate(L):
            others = [x for j, x in enumerate(L) if j != i]
            if k == T.ONE_OF:
                out.append(((l,), "all", tuple(_neg(x) for x in others)))
            out.append((tuple(_neg(x) for x in others), "all", (l,)))
        return out
    A, B = tuple(st.this), tuple(st.that)
    none_a = [((_neg(a),), "not all", B) for a in A]
    if k in (T.FOLLOWS_FROM, T.SUFFICIENT_FOR, T.KIND_OF, T.BRINGS_ABOUT, T.GOES_WITH):
        return [(A, "all", B)]
    if k == T.REQUIRED_FOR:
        return ([(B, "all", A)] if st.holds == T.ALWAYS else []) + none_a
    if k == T.DEFINED_AS:
        return [(A, "all", B), (B, "all", A)] + none_a + [((_neg(b),), "not all", A) for b in B]
    if k == T.CANNOT_BOTH:
        return [(A, "not all", B), (B, "not all", A)]
    return []


class _Closure:
    """Literals given, and literals the statements conclude in their own direction from them."""

    def __init__(self, piece, sts, given):
        self.piece = piece
        self.given = list(given)
        self.concluded = []
        changed = True
        while changed:
            changed = False
            for st in sts:
                if not all(self.so(_neg(e)) for e, _ in st.exceptions):
                    continue
                for prem, mode, L in own_rules(st):
                    if not all(self.so(l) for l in prem):
                        continue
                    if mode == "all":
                        adds = list(L)
                    elif len(L) == 1:
                        adds = [_neg(L[0])]
                    else:
                        adds = [_neg(l) for l in L if all(self.so(x) for x in L if x != l)]
                    for l in adds:
                        if l not in self.concluded:
                            self.concluded.append(l)
                            changed = True

    def _values(self, h, lits):
        return [v for v in self.piece.thing_of(h).domain() if all((v == l.v) == l.pos for l in lits if l.h == h)]

    def so(self, l):
        vals = self._values(l.h, self.given + self.concluded)
        return bool(vals) and all((v == l.v) == l.pos for v in vals)

    def clash(self):
        """A thing the concluded literals leave no value."""
        return any(not self._values(h, self.concluded) for h in {l.h for l in self.concluded})


def _lits_say(piece, lits):
    return ", and ".join("that %s" % S.lit_text(piece, l) for l in lits)


def _cube_lits(piece, L, cube):
    out = []
    for h, v in zip(L, cube):
        if v is None:
            continue
        out.append(Lit(h, True, v) if not piece.thing_of(h).values else Lit(h, v, True))
    return out


def _prevail(nums, normal, strict):
    both = "both" if len(nums) == 2 else "all"
    st_ = ("statement %d" % strict[0]) if len(strict) == 1 else "statements %s" % _nums(strict)
    if len(normal) == 1:
        return ("Statement %d holds normally and %s always, so where %s apply, %s will prevail." % (
            normal[0], st_, both, st_))
    if not strict:
        return ("%s hold normally, so where %s apply, neither prevails over the other and an answer that turns on "
                "them will be not settled." % (S.cap(both), both))
    return ("Statements %s hold normally and %s always.  Where all apply, the ones held normally do not prevail over "
            "each other, and an answer that turns on them will be not settled." % (_nums(normal), st_))


def _present_sentence(nums, normal, strict):
    both = "both" if len(nums) == 2 else "all"
    st_ = ("statement %d" % strict[0]) if len(strict) == 1 else "statements %s" % _nums(strict)
    if len(normal) == 1:
        return ("Statements %s can point different ways.  Statement %d holds normally and %s always, so where %s "
                "apply, %s will prevail.  Is that what you intend?" % (_nums(nums), normal[0], st_, both, st_))
    if not strict:
        return ("Statements %s can point different ways, and %s hold normally, so where %s apply, neither prevails "
                "over the other and an answer that turns on them will be not settled.  Is that what you intend?" % (
                    _nums(nums), both, both))
    return ("Statements %s can point different ways.  Statements %s hold normally and %s always.  Where all "
            "apply, the ones held normally do not prevail over each other, and an answer that turns on them "
            "will be not settled.  Is that what you intend?" % (_nums(nums), _nums(normal), st_))


def _consistent(piece, lits):
    for h in {l.h for l in lits}:
        if not any(all((v == l.v) == l.pos for l in lits if l.h == h) for v in piece.thing_of(h).domain()):
            return False
    return True


def _premises_for(st, p):
    """The particulars from which statement st concludes literal p in its own direction: the first rule's premises,
    or None."""
    for prem, mode, L in own_rules(st):
        if mode == "all" and p in L:
            return list(prem)
        if mode == "not all" and _neg(p) in L:
            return list(prem) + [x for x in L if x != _neg(p)]
    return None


def _read_backs(st):
    """Each read-back of one step of a statement: (the case G, the premise p it then denies)."""
    out = []
    for prem, mode, L in own_rules(st):
        for p in prem:
            rest = [q for q in prem if q != p]
            if mode == "all":
                for x in L:
                    out.append(([_neg(x)] + rest, p))
            else:
                out.append((list(L) + rest, p))
    return out


def pointing_said(piece):
    """Each set `pointing` reports, said as what is actually so: kind "a" where the statements
    themselves conclude things that cannot both be so, kind "b" otherwise. None where `pointing` did not look.

    Each is a dict: nums, kind, text, witness (the literals of a case found), readback (for a read-back of one step:
    R, O, G, p, O premises; else None)."""
    pts = pointing(piece)
    if pts is None:
        return None
    if not pts:
        return []          # nothing to say: the ways the things could fall are not listed
    sts_all = [s for s in piece.statements if s.reasoned() and s.holds in (T.ALWAYS, T.NORMALLY)]
    handles = sorted({h for s in sts_all for h in s.handles()})
    conds = [(s, R.condition(0, s), [e for e, _ in s.exceptions]) for s in sts_all]

    def holds(s_c_e, env):
        s, c, excs = s_c_e
        return any(R.lit_true(env, 0, e) for e in excs) or c(env)
    rows = []
    for vals in itertools.product(*[piece.thing_of(h).domain() for h in handles]):
        env = {(0, h): v for h, v in zip(handles, vals)}
        if all(holds(x, env) for x in conds if x[0].holds == T.ALWAYS):
            rows.append(env)

    def stands(lits):
        return any(all(R.lit_true(env, 0, l) for l in lits) for env in rows)

    def none_stand(sts, lits):
        hs = sorted({h for s in sts for h in s.handles()} | {l.h for l in lits})
        cs = [(s, R.condition(0, s), [e for e, _ in s.exceptions]) for s in sts]
        for vals in itertools.product(*[piece.thing_of(h).domain() for h in hs]):
            env = {(0, h): v for h, v in zip(hs, vals)}
            if all(R.lit_true(env, 0, l) for l in lits) and all(holds(x, env) for x in cs):
                return False
        return True

    out = []
    for nums, normal, strict in pts:
        sts = [piece.statement(n) for n in nums]
        L = sorted({h for s in sts for h in s.handles()})
        entry = {"nums": tuple(nums), "kind": None, "text": None, "witness": None, "readback": None}
        for cube in itertools.product(*[(None,) + tuple(piece.thing_of(h).domain()) for h in L]):
            given = _cube_lits(piece, L, cube)
            if not stands(given):
                continue
            if _Closure(piece, sts, given).clash():
                entry.update(kind="a", text=_present_sentence(nums, normal, strict), witness=given)
                break
        if entry["kind"] is None:
            entry["kind"] = "b"
            if len(sts) == 2:
                order = sorted(sts, key=lambda s: (s.holds != T.ALWAYS, s.number))
                for r in order:
                    o = [s for s in sts if s is not r][0]
                    for g, p in _read_backs(r):
                        prem = _premises_for(o, p)
                        if prem is None:
                            continue
                        exc = [_neg(e) for e, _ in r.exceptions] + [_neg(e) for e, _ in o.exceptions]
                        wit = list(dict.fromkeys(g + exc + prem))
                        if not _consistent(piece, wit) or not stands(wit) or not none_stand([r, o], wit):
                            continue
                        if p not in _Closure(piece, [o], wit).concluded:
                            continue
                        entry["witness"] = wit
                        entry["readback"] = {"R": r.number, "O": o.number, "G": g, "p": p, "O premises": prem}
                        entry["text"] = _read_back_sentence(piece, r, o, g, p)
                        break
                    if entry["text"]:
                        break
            if entry["text"] is None:
                for cube in itertools.product(*[(None,) + tuple(piece.thing_of(h).domain()) for h in L]):
                    given = _cube_lits(piece, L, cube)
                    if not stands(given) or not none_stand(sts, given):
                        continue
                    if all(not none_stand(sts[:k] + sts[k + 1:], given) for k in range(len(sts))):
                        entry["witness"] = given
                        break
                entry["text"] = ("Statements %s do not disagree as written, but they can when one is read back from "
                                 "a case where its conclusion is not so: if a case says %s, they cannot %s apply.  "
                                 "%s  Is that what you intend?" % (
                                     _nums(nums), _lits_say(piece, entry["witness"] or []),
                                     "both" if len(nums) == 2 else "all", _prevail(nums, normal, strict)))
        out.append(entry)
    return out


def _read_back_sentence(piece, r, o, g, p):
    G = _lits_say(piece, g)
    notp, yes = S.lit_text(piece, _neg(p)), S.lit_text(piece, p)
    if r.holds == T.ALWAYS:
        return ("Statement %d holds always.  So if a case says %s, statement %d means that %s, and statement %d's "
                "normal conclusion that %s will give way to it.  Is that what you intend?" % (
                    r.number, G, r.number, notp, o.number, yes))
    if o.holds == T.ALWAYS:
        return ("Statement %d holds normally.  So if a case says %s, statement %d normally means that %s, and "
                "statement %d, which holds always, concludes that %s, so statement %d will give way.  Is that what "
                "you intend?" % (r.number, G, r.number, notp, o.number, yes, r.number))
    return ("Statements %s both hold normally.  So if a case says %s, statement %d normally means that %s, while "
            "statement %d normally concludes that %s, and neither prevails: an answer that turns on them will be not "
            "settled.  Is that what you intend?" % (_nums(sorted((r.number, o.number))), G, r.number, notp, o.number,
                                                    yes))


# ---------------------------------------------------------------- the audit

class Audit:
    """What the audit found: `items`, (kind, text) in the order said; `groups`, None where the body has no group of
    pieces joined to one another that is more than one piece with one joint, else one dict for each such group:
    the pieces, each named exactly with its
    identifier and revision, the joints, its verdict ("can stand", "cannot stand" or "not examined"), the
    smallest sets found that cannot stand together (`sets`, in words, and `sets_named`, each member as an answer's record
    gives it, with its piece named exactly), whether every such set was found (`sets_complete`) and if not why,
    and why it was not examined as a whole. "cannot stand" is given wherever a part of the group was shown unable to
    stand, whether or not the search for its sets finished."""

    def __init__(self, items, groups=None):
        self.items = items
        self.groups = groups

    def _examined(self):
        """The sentence of what was examined, after the first."""
        if not self.groups:
            return ""
        n = len(self.groups)
        k = sum(1 for g in self.groups if g["verdict"] == "not examined")
        pairs = sum(1 for g in self.groups if len(g["pieces"]) == 2)
        parts = []
        if n - pairs:
            parts.append("%s of three or more pieces joined to one another by joints" % (
                "a group" if n - pairs == 1 else "%d groups" % (n - pairs)))
        if pairs:
            parts.append("a pair of pieces joined to each other by more than one joint" if pairs == 1 else
                         "%d pairs of pieces, each pair joined by more than one joint" % pairs)
        head = "The body has %s" % " and ".join(parts)
        whole = "with all the cases of %s pieces and all the joints among them" % ("its" if n == 1 else "their")
        if k == 0:
            return "  %s; %s examined as a whole, %s." % (head, "it was" if n == 1 else "each was", whole)
        if k == n:
            return "  %s; %s examined as a whole, for the %s below." % (
                head, "it was not" if n == 1 else "none was", "reason said" if n == 1 else "reasons said")
        return "  %s; %d %s examined as a whole, %s, and %d %s not, for the reason said below." % (
            head, n - k, "was" if n - k == 1 else "were", whole, k, "was" if k == 1 else "were")

    def say(self):
        out = ["THE AUDIT.  Every piece and every joint of the body was examined.%s  This is the separate task; no "
               "question asks for it." % self._examined()]
        for kind, text in self.items:
            out.append("  " + text)
        return "\n".join(out)

    def record(self):
        rec = {"audited": True, "items": [{"kind": k, "text": t} for k, t in self.items]}
        if self.groups is not None:
            rec["examined"] = "Every piece and every joint of the body was examined.%s" % self._examined()
            rec["groups"] = copy.deepcopy(self.groups)
        return rec


def _groups(body):
    """The places in the body of each group of pieces joined to one another that is more than one piece with one
    joint: three or more pieces, and two pieces joined by two or more joints. In the body's order."""
    up = list(range(len(body.pieces)))

    def top(i):
        while up[i] != i:
            i = up[i]
        return i
    for ia, ib in body._ends:
        a, b = top(ia), top(ib)
        if a != b:
            up[max(a, b)] = min(a, b)
    out = {}
    for i in range(len(body.pieces)):
        out.setdefault(top(i), []).append(i)
    joints = {}
    for ia, ib in body._ends:
        joints[top(ia)] = joints.get(top(ia), 0) + 1
    return [g for r, g in sorted(out.items()) if len(g) >= 3 or (len(g) == 2 and joints.get(r, 0) >= 2)]


def _group_words(system, mid):
    """A member of a group of pieces as it reads inside a sentence, with the piece or joint it is of."""
    m = system.by_id[mid]
    if m.kind == "arithmetic" and getattr(m.obj, "disagrees", None) is not None:
        return '%s, in "%s"' % (_member_words(system, mid), system.pieces[m.owner].about)
    if m.kind == "statement":
        return '%s (statement %d of "%s")' % (S.statement_body(m.obj), m.obj.number, system.pieces[m.owner].about)
    if m.kind == "particular":
        return '%s (the case in "%s")' % (S.lit_text(system.pieces[m.owner], m.obj.lit), system.pieces[m.owner].about)
    if m.kind == "correspondence":
        joint = [j for i, j, _, _ in system.joints if i == m.owner[1]][0]
        return "%s (the joint by %s)" % (S.correspondence_body(joint, m.obj)[0], joint.by)
    return '%s, in "%s"' % (S._inline(system, mid), system.pieces[m.owner].about)


def _audit_group(body, places, cases):
    """The judgement of one group of pieces as a whole: (items, the group's dict)."""
    ps = [body.pieces[i] for i in places]
    pos = {at: k for k, at in enumerate(places)}
    js = [(ji, j, pos[ia], pos[ib]) for ji, (j, (ia, ib)) in enumerate(zip(body.joints, body._ends))
          if ia in pos and ib in pos]
    names = S.join_and(['"%s"' % p.about for p in ps])
    # each piece of the group named exactly, in the order of "pieces", as it stood when audited
    rec = {"pieces": [p.about for p in ps],
           "pieces_named": [{"piece": p.about, "by": p.by, "identifier": p.identifier, "revision": p.revision}
                            for p in ps],
           "joints": [j.by for _, j, _, _ in js], "verdict": None, "sets": [], "sets_named": [],
           "sets_complete": True, "why sets not complete": None, "why not examined": None}
    sets, named, unreached, stopped, cannot = [], [], [], [], False
    system = R.System(ps, {k: cases.get(p) for k, p in enumerate(ps)}, js)
    system.body = body
    for comp, ids in system.components():
        try:
            if system.space(comp, ids):
                continue
        except R.Unreached as e:
            if str(e) not in unreached:
                unreached.append(str(e))
            continue
        cannot = True                       # established: this part cannot stand, whatever the search finds
        strict = [i for i in ids if system.by_id[i].strict is not None]
        try:
            found, complete = R.clash_search(system, comp, strict)
        except R.Unreached as e:
            found, complete = [], False
            if str(e) not in stopped:
                stopped.append(str(e))
        in_order = sorted(found, key=lambda s: (len(s), sorted(s)))
        sets += [[_group_words(system, m) for m in sorted(s)] for s in in_order]
        # the same sets for a machine to read: each member as an answer's record gives it, its piece named exactly
        named += [[S._mid_record(system, m) for m in sorted(s)] for s in in_order]
        if not complete and not stopped:
            stopped.append("The search for the sets among them that cannot stand together reached its limit of %s "
                           "before it finished.  The limit is set by ERGOFORGE_CLASH_STEPS." % R.steps_words(
                               R.CLASH_STEP_LIMIT))
    rec["sets"], rec["sets_named"] = sets, named
    with_cases = ", with their cases and the joints among them," if any(cases.get(p) for p in ps) else (
        ", with the joints among them,")
    items = []
    if cannot:
        rec["verdict"] = "cannot stand"
        items.append(("group cannot stand", "%s%s cannot stand together as a whole." % (names, with_cases)))
        for s in sets:
            items.append(("group clash", "Among %s, these cannot all stand together: %s." % (names, ";  ".join(s))))
        if stopped or unreached:
            # the group cannot stand; only the list of the sets at fault is not complete
            rec["sets_complete"], rec["why sets not complete"] = False, "  ".join(stopped + unreached)
            items.append(("group sets not complete", "The list of the sets among %s that cannot stand together is not "
                          "complete, and there may be more.  %s" % (names, rec["why sets not complete"])))
    elif unreached:
        rec["verdict"], rec["why not examined"] = "not examined", "  ".join(unreached)
        rec["sets_complete"] = False
        items.append(("group not examined", "%s were not examined as a whole.  %s  This is not a finding that they "
                      "can stand together." % (names, rec["why not examined"])))
    else:
        rec["verdict"] = "can stand"
        items.append(("group stands", "%s%s can stand together as a whole." % (names, with_cases)))
    return items, rec


def audit(body, cases=None):
    # each case matched to its piece in the body, by identifier and revision; any other is refused
    at = body._cases(cases or [])
    cases = {body.pieces[i]: c._kept(body.pieces[i]) for i, c in at.items()}
    items = []
    for p in body.pieces:
        system = R.System([p], {0: cases.get(p)}, [])
        system.body = body
        bad = False
        unreached = False
        for comp, ids in system.components():
            try:
                if system.space(comp, ids):
                    continue
            except R.Unreached:
                unreached = True
                continue
            bad = True
            strict = [i for i in ids if system.by_id[i].strict is not None]
            found, complete = R.clash_search(system, comp, strict)
            for s in sorted(found, key=lambda s: (len(s), sorted(s))):
                items.append(("clash", '"%s": these cannot all stand together: %s.' % (
                    p.about, ";  ".join(_member_words(system, m) for m in sorted(s)))))
            if not complete:
                items.append(("not finished", '"%s": %s' % (p.about, clashes_unfinished(
                    sorted(m[2] for m in strict if m[0] == "s"), len(found), any(m[0] != "s" for m in strict)))))
        if unreached:
            items.append(("not reached", '"%s": part of it is larger than this build can reason over, so whether it '
                          'can stand was not checked there.' % p.about))
        elif not bad:
            items.append(("stands", '"%s" can stand%s.' % (p.about, " with its case" if cases.get(p) else "")))
        for n in check(p, cases.get(p)).items:
            if n.kind in ("possibly", "unchecked"):
                items.append((n.kind, '"%s": %s' % (p.about, n.text)))
    for ji, j in enumerate(body.joints):
        system = R.System([j.piece_a, j.piece_b], {0: cases.get(j.piece_a), 1: cases.get(j.piece_b)}, [(ji, j, 0, 1)])
        system.body = body
        bad = False
        try:
            comps = system.components()
            for comp, ids in comps:
                if system.space(comp, ids):
                    continue
                bad = True
                strict = [i for i in ids if system.by_id[i].strict is not None]
                found, complete = R.clash_search(system, comp, strict)
                for s in sorted(found, key=lambda s: (len(s), sorted(s))):
                    if any(m[0] == "j" for m in s):
                        items.append(("disagree", 'Through the joint by %s, these cannot all stand together: %s.' % (
                            j.by, ";  ".join(S._member(system, m, True)[0].rstrip(".") for m in sorted(s)))))
                if not complete:
                    items.append(("not finished", "Through the joint by %s, %s" % (j.by, clashes_unfinished(
                        [], len(found)))))
        except R.Unreached as e:
            items.append(("not reached", "The joint by %s was not reached: %s" % (j.by, e)))
            continue
        if not bad:
            items.append(("agree", '"%s" and "%s" can stand together through the joint by %s.' % (
                j.piece_a.about, j.piece_b.about, j.by)))
        for c in j.correspondences:
            if c.how == T.LOOK_ALIKE_ONLY:
                items.append(("look alike", "The joint by %s records that %s; nothing is carried between them." % (
                    j.by, S.correspondence_body(j, c)[0])))
    # each group of three or more pieces joined to one another, and each pair joined by two or more joints, judged as a
    # whole; a pair joined by one joint is that joint, judged above
    groups = None
    for places in _groups(body):
        more, rec = _audit_group(body, places, cases)
        items += more
        groups = (groups or []) + [rec]
    return Audit(items, groups)
