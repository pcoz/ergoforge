# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Questions put to a body of pieces and joints, and the answers they get."""
import collections
import copy
import json

from . import terms as T
from . import reason as R
from . import judge
from . import supports
from .model import Lit, Not, Is, Case, Piece, Joint, Statement, _as_list, not_its_piece, piece_words


def cap_words(s):
    return s[:1].upper() + s[1:]


# ---------------------------------------------------------------- the question objects

_QUESTION_SEALED = "A question cannot be changed once it is made. Make a new question to ask another."


class _Question(T.Sealed):
    """A question object cannot be changed once made; an answer keeps its own copy of it as well."""

    def _made(self):
        T.seal(self, _QUESTION_SEALED)


class IsItSo(_Question):
    form = "is it so"

    def __init__(self, target):
        self.target = target
        self._made()


class CouldItBe(_Question):
    form = "could it be"

    def __init__(self, target):
        self.target = target
        self._made()


class Why(_Question):
    form = "why"

    def __init__(self, target, so=True):
        if so not in (True, False):
            raise ValueError("so must be True or False")
        self.target, self.so = target, so
        self._made()


class WhatWouldSettle(_Question):
    form = "what would settle"

    def __init__(self, target):
        self.target = target
        self._made()


class WhatIf(_Question):
    form = "what if"

    def __init__(self, change, about):
        self.change, self.about = change, about
        self._made()


class WhatCouldAccountFor(_Question):
    """What could account for it? The target is the observation."""
    form = "what could account for it"

    def __init__(self, target):
        self.target = target
        self._made()


def _kept_question(question):
    """The answer's own copy of the question it was asked: its target and change copied too, and sealed."""
    q = copy.deepcopy(question)
    T.seal(q, _QUESTION_SEALED)
    return q


QUESTION_FORMS = (IsItSo, CouldItBe, Why, WhatWouldSettle, WhatIf, WhatCouldAccountFor)


def _describe_target(x):
    return repr(x)


# ---------------------------------------------------------------- answers

class Line:
    """A line of reasoning: a minimal set of members from which, taken alone, the same outcome results."""

    def __init__(self, mids, firmness):
        self.mids = tuple(sorted(mids))
        self.firmness = firmness
        self.defeated_by = []         # (thing, value) whose learning leaves this line, taken alone, not giving it
        self.rests_on = []            # (statement id, exception's place, how it holds, how firmly) relied on


class Open:
    def __init__(self, surely, in_this_case, complete, looked_at=None, why=None):
        if not complete and looked_at is not None:
            # where the search stopped: every set of up to this many things was looked at; and why it stopped, as
            # "bound" (its own) or as the sentence of a step inside it that could not be worked out
            self.looked_at, self.why = looked_at, why
        self.surely = surely                  # list of tuples of things (namespaced handles)
        self.in_this_case = in_this_case      # list of (thing, value, outcome, holds)
        self.complete = complete


class Answer:
    def __init__(self, form, system, question):
        self.form, self.system, self.question = form, system, question
        self.target = None            # (piece index, Lit) or None
        self.target_thing = None      # namespaced handle
        self.outcome = None
        self.holds = None
        self.values = None            # for a thing with a named list: (values in all completions, values in the least ranked)
        self.grounds = []
        self.lines_complete = True
        self.needed = []
        self.removal_sets = []
        self.overturned_by = []
        self.reversed_by = []         # (thing, value, holds) of overturned_by whose learning makes the opposite follow
        self.presumed = []
        self.gave_way = None
        self.pointing = []
        self.open = None
        self.not_taken_in = []
        self.examined = {}
        self.findings = []
        self.clashes = []
        self.clashes_complete = True  # False where the search for clashes stopped at its bound
        self.could_normally = None
        self.witness = None
        self.whatif = None
        self.explanation = None
        self.confirmed_shown = []
        self.presumed_about = []      # statements whose exception is the thing asked, taken as not so there
        self.accounting = None        # for "what could account for it?": see _accounts
        self.accounts = []            # Account objects: those not ruled out first, then those ruled out

    def __getattr__(self, name):
        """What would settle an open question is worked out when it is first looked at."""
        if name == "open" and "open_later" in self.__dict__:
            later = self.__dict__.pop("open_later")
            self.open = None
            later()
            return self.open
        raise AttributeError(name)

    @property
    def firmness(self):
        return [l.firmness for l in self.grounds]

    @property
    def piece(self):
        return self.system.pieces[0]

    def say(self):
        from . import sentences
        return sentences.answer_say(self)

    def missing_amounts(self):
        """The amounts this answer waits on, each as a hole of hole-form: what is wanted, in what unit, by which
        statements, and what each range of figures would settle."""
        from . import holes
        return holes.missing_amounts(self)

    def record(self):
        from . import sentences
        return sentences.answer_record(self)


# ---------------------------------------------------------------- the body

_BODY_SEALED = "A body cannot be changed once it is made. Make a new body with the pieces and joints it is to hold."


class Body(T.Sealed):
    """Pieces and the joints between them. A piece, a case and a joint are matched to the body's pieces by identifier
    and revision, whichever objects they are; whatever is not of the body is refused, never set aside."""

    def __init__(self, pieces, joints=()):
        self.pieces = tuple(pieces)
        self.joints = tuple(joints)
        for i, p in enumerate(self.pieces):
            if not isinstance(p, Piece):
                raise TypeError("A body is made of pieces.")
            if p in self.pieces[:i]:
                raise ValueError("%s is in this body twice." % cap_words(piece_words(p)))
        self._ends = []                 # for each joint, the places in the body of its two pieces
        for j in self.joints:
            ends = []
            for p in (j.piece_a, j.piece_b):
                at = self._place(p)
                if at is None:
                    raise T.NotItsPiece("The joint by %s joins %s, which is not among the pieces of this body." % (
                        j.by, piece_words(p)))
                ends.append(at)
            self._ends.append(tuple(ends))
        self._ends = tuple(self._ends)
        # a body cannot be changed once made: its joints and the places of their pieces stay together, and an answer
        # never meets a body other than the one it was asked of
        T.seal(self, _BODY_SEALED)

    def _place(self, piece):
        """Where in the body a piece equal to `piece` stands (the same identifier and revision), or None."""
        for i, p in enumerate(self.pieces):
            if p == piece:
                return i
        return None

    def _cases(self, case):
        """{place in the body: the case}, for a case or a list of cases. A case whose piece is not among the body's
        pieces, or a second case for one piece, is refused."""
        cases = {}
        for c in _as_list(case):
            if not isinstance(c, Case):
                raise TypeError("A case must be a Case.")
            at = self._place(c.piece)
            if at is None:
                raise T.NotItsPiece(not_its_piece(c, "among the pieces of this body"))
            if at in cases:
                raise T.NotItsPiece('One case to a piece: the cases "%s" and "%s" are both of %s.' % (
                    cases[at].about, c.about, piece_words(self.pieces[at])))
            cases[at] = c
        return cases

    def _system(self, standing_in, case, across):
        at0 = self._place(standing_in) if isinstance(standing_in, Piece) else None
        if at0 is None:
            raise ValueError("The piece to stand in is not in this body.")
        if not self.pieces[at0].confirmed:
            raise T.NotConfirmed("Only a confirmed piece can be asked. Read it back and confirm it first.")
        cases = self._cases(case)
        order = [at0]
        joints = []
        if across:
            frontier = [at0]
            while frontier:
                i = frontier.pop(0)
                for ji, (j, (ia, ib)) in enumerate(zip(self.joints, self._ends)):
                    if i in (ia, ib) and ji not in joints:
                        if not j.confirmed:
                            raise T.NotConfirmed("A joint consulted has not been confirmed.")
                        other = ib if ia == i else ia
                        if not self.pieces[other].confirmed:
                            raise T.NotConfirmed("A piece consulted has not been confirmed.")
                        joints.append(ji)
                        if other not in order:
                            order.append(other)
                            frontier.append(other)
        pos = {at: k for k, at in enumerate(order)}
        js = sorted((ji, self.joints[ji], pos[self._ends[ji][0]], pos[self._ends[ji][1]]) for ji in joints)
        pieces = [self.pieces[at] for at in order]
        # each case as it is now, belonging to the body's own piece and sealed: the answer reads only this
        kept = {k: (cases[at]._kept(self.pieces[at]) if at in cases else None) for k, at in enumerate(order)}
        sysm = R.System(pieces, kept, js)
        sysm.body = self
        # what the answer's record and sentences say of the body, kept as it stood when the question was asked: for
        # each piece of the body, what it is about, by whom, its identifier and revision
        sysm.body_pieces = copy.deepcopy(tuple((p.about, p.by, p.identifier, p.revision) for p in self.pieces))
        return sysm

    def ask(self, question, standing_in, case=None, across=False):
        if not isinstance(question, QUESTION_FORMS):
            raise TypeError("ask takes a question object; no call takes free text as a question.")
        system = self._system(standing_in, case, across)
        # the answer keeps its own sealed copy of the question; what the caller does with theirs changes nothing
        question = _kept_question(question)
        a = Answer(question.form, system, question)
        _common(a, system, across)
        try:
            if isinstance(question, WhatIf):
                _what_if(a, system, question, across)
            elif isinstance(question, WhatCouldAccountFor):
                _accounts(a, system, question, across)
            else:
                _question(a, system, question)
        except R.Unreached as e:
            a.outcome, a.holds = T.NOT_REACHED, None
            a.explanation = str(e)
            a.grounds = []
        return a

    def audit(self, cases=None):
        from . import readback
        return readback.audit(self, cases)


# ---------------------------------------------------------------- the parts every answer has

def _common(a, system, across):
    for pi, p in enumerate(system.pieces):
        for st in p.statements:
            if not st.reasoned():
                a.not_taken_in.append(("statement", pi, st.number))
        for n in p.not_understood_items:
            a.not_taken_in.append(("not understood", pi, n.number))
        for i, _ in enumerate(p.complete_texts):
            a.not_taken_in.append(("complete", pi, i))
    body = system.body
    a.examined = {
        "pieces": [pi for pi in range(len(system.pieces))],
        "joints": [ji for ji, _, _, _ in system.joints],
        "not consulted": [i for i, p in enumerate(body.pieces) if p not in system.pieces],
        "joints not consulted": [i for i, j in enumerate(body.joints) if i not in [x[0] for x in system.joints]],
        "across": bool(across),
        "audited": False,
    }
    for pi, c in system.cases.items():
        if c is not None:
            for u in c.unfitting:
                a.findings.append(("case fits no notion", pi, u.number))


def _resolve(piece, x):
    """A target in the piece's own notions. A phrase of a thing with a named list asks for its values."""
    if isinstance(x, str):
        t = piece.find(x)
        if t is None:
            raise T.UnknownThing("%r is not a thing of this piece. A question is put in the piece's own notions." % x)
        if t.values:
            return None, t.handle
    lit = piece._lit(x, False)
    return lit, lit.h


def _test(lit):
    return R.pred_lit(0, lit)


def _wanting(a, system):
    """If the completions are empty anywhere, report the minimal clashing sets."""
    wanting = []
    for comp, ids in system.components():
        if system.space(comp, ids):
            continue
        strict = [i for i in ids if system.by_id[i].strict is not None]
        found, complete = R.clash_search(system, comp, strict)
        a.clashes += [tuple(sorted(s)) for s in sorted(found, key=lambda s: (len(s), sorted(s)))]
        a.clashes_complete = a.clashes_complete and complete
        wanting.append(strict)
    if not wanting:
        return False
    # a group that cannot stand is wanting whether or not a clash was found within the bound
    across = any(any(i[0] == "j" for i in s) or len({i[1] for i in s}) > 1 for s in a.clashes + (
        [] if a.clashes_complete else wanting))
    a.outcome = T.CONTRADICTION if across else T.PIECE_WANTING
    a.holds = None
    return True


def _learned(system, comp, ids, rows, assign):
    # always recomputed: what is learned can change whether an exception is known, and so a statement's part
    return system.space(comp, ids, extras=tuple((t, v, True) for t, v in sorted(assign.items(), key=repr)))


# The lines of reasoning found, kept between questions. "Is it so", its denial and "why" of one thing
# ask for the same lines, and so does the same question asked again of the same piece and case. A search is keyed by
# everything its result depends on (`_lines_key`), so a piece or a case that has changed in any way that bears on the
# search has another key. LINES_COUNT is for the tests and the timings; never part of an answer.
LINES_KEPT = collections.OrderedDict()
LINES_KEPT_MOST = 512
LINES_COUNT = {"searched": 0, "reused": 0, "above": 0, "size": 0}


def _member_data(system, i):
    m = system.by_id[i]
    obj = m.obj.to_data() if hasattr(m.obj, "to_data") else repr(m.obj)
    return (i, m.kind, json.dumps(obj, sort_keys=True, default=repr), repr(m.owner))


def _lines_key(system, comp, ids, test, target, start, extras, licence):
    """Everything a search for lines depends on: the methods and bounds in force, what is asked, the things with
    their values and order, the joints, and every member as it is stored."""
    yes, no, target = test.yes, test.no, tuple(target)
    if (len(yes) == 1 and len(yes[0]) == 1 and not yes[0][0][2] and no is not None and len(no) == 1
            and len(no[0]) == 1 and target[0] in (T.FOLLOWS, T.DENIAL_FOLLOWS)):
        # "it is not so that x" follows exactly where the denial of "x" follows, from the same sets: one key for both
        yes, no = no, yes
        target = (T.DENIAL_FOLLOWS if target[0] == T.FOLLOWS else T.FOLLOWS,) + target[1:]
    return (R.METHOD, R.lines_method(), R.SEARCH_BUDGET, R.CANDIDATE_LIMIT, R.ROW_LIMIT, R.S.STEP_LIMIT,
            supports.CHECK_LIMIT, target, yes, no, tuple(sorted(start)),
            tuple(sorted(extras, key=repr)), tuple(sorted(licence)), tuple(sorted(system.withhold)),
            tuple((t, tuple(system.domains[t]), system.order[t]) for t in sorted(comp)),
            tuple((ji, pa, pb) for ji, _, pa, pb in system.joints),
            tuple(_member_data(system, i) for i in sorted(ids)))


def _lines(system, comp, ids, test, target, start, extras=()):
    """Every line of reasoning for the outcome `target`, among the members `ids`: (the lines, whether every line was
    reached, the removal sets). Kept between questions: see LINES_KEPT.

    A subset uses the presumptions the whole evaluation may use, and no others: leaving out the particular that
    says an exception is not so does not earn a presumption in its place."""
    licence = system.licensed(comp, ids, extras)
    key = _lines_key(system, comp, ids, test, target, start, extras, licence)
    kept = LINES_KEPT.get(key)
    if kept is None:
        LINES_COUNT["searched"] += 1
        found, complete, removal = _find_lines(system, comp, ids, test, target, start, extras, licence)
        kept = LINES_KEPT[key] = (tuple(found), complete, tuple(removal))
        while len(LINES_KEPT) > LINES_KEPT_MOST:
            LINES_KEPT.popitem(last=False)
    else:
        LINES_COUNT["reused"] += 1
        LINES_KEPT.move_to_end(key)
    return list(kept[0]), kept[1], list(kept[2])


def _kept():
    if R.KEPT not in ("on", "off"):
        raise ValueError("ERGOFORGE_KEPT is on or off, not %r" % (R.KEPT,))
    return R.KEPT == "on" and R.METHOD == "search"


def _ruled_out(system, comp, test):
    """A function of a set of members: whether what they hold always rules the proposition out."""
    def afresh(s):
        return not system.space(comp, s).exists(test)
    return judge.rules_out(system, comp, test.yes, (), afresh) if _kept() else afresh


def _find_lines(system, comp, ids, test, target, start, extras, licence):
    def prop(s):
        return system.space(comp, s, extras=extras, licence=licence).outcome(test) == target
    if target[1] == T.ALWAYS:
        strict = [i for i in ids if system.by_id[i].strict is not None]
        if _kept():
            prop = judge.rules_out(system, comp, test.no if target[0] == T.FOLLOWS else test.yes, extras, prop)
        found, removal = R.paired_minimal_sets(strict, prop)
        return found, True, removal

    def things_of(i):
        return system.by_id[i].things

    def must_item(i):
        return bool(system.by_id[i].normal)
    if R.lines_method() == "above":
        # only the sets that contain a set every line must contain (supports.py); every connected set where none can be
        # found
        seeds = supports.supports(system, comp, ids, test, target, licence, extras)
        if seeds is not None:
            LINES_COUNT["above"] += 1
            found, complete = R.minimal_sets_above(ids, prop, seeds, things_of, start, must_item)
            return found, complete, []
    LINES_COUNT["size"] += 1
    if R.METHOD == "listing":
        found, complete = R.minimal_sets_by_search(
            ids, prop,
            connected=lambda s: system.connected(s, start),
            must=lambda s: any(system.by_id[i].normal for i in s))
    else:
        found, complete = R.minimal_connected_sets(ids, prop, things_of, start, must_item)
    return found, complete, []


def _sorted_sets(sets):
    return sorted((frozenset(s) for s in sets), key=lambda s: (len(s), sorted(s)))


def _grounds(a, system, sets):
    a.grounds = [Line(s, T.least_firm(system.by_id[i].firm for i in s)) for s in _sorted_sets(sets)]


def _rests_on(a, system, comp, ids, extras=(), lower=True):
    """What the exceptions with something of their own said add to an answer. Each line's `rests_on`:
    the exceptions of its statements with something of their own said, that it relies on, being so or not so in the
    answer's evaluation or presumed not so there; the line's firmness is the least of its own and theirs. With `lower`,
    an answer that follows always, every line of which rests on an exception held normally, holds normally. Nothing
    else of the answer is worked differently."""
    if not a.grounds:
        return
    status = lic = None
    every = True
    for l in a.grounds:
        for i in l.mids:
            m = system.by_id[i]
            if m.kind != "statement":
                continue
            own = tuple(getattr(m.obj, "exception_own", ()) or ())
            if len(own) != len(m.excs) or not any(h or f for h, f in own):
                continue
            if status is None:
                status, lic = system.statuses(comp, ids, extras), system.licensed(comp, ids, extras)
            for k, ((xid, e, u), (h, f)) in enumerate(zip(m.excs, own)):
                if (h or f) and (status.get(xid) in ("so", "not so") or xid in lic):
                    l.rests_on.append((i, k, h, f))
        firm = [f for _, _, _, f in l.rests_on if f]
        if firm:
            l.firmness = T.least_firm([l.firmness] + firm)
        if not any(h == T.NORMALLY for _, _, h, _ in l.rests_on):
            every = False
    if lower and every and a.holds == T.ALWAYS and R.settled((a.outcome, a.holds)):
        a.holds = T.NORMALLY


def _defeats(a, system, comp, ids, test, oc, possible):
    """Each line's `defeated_by`: the values of `possible` after whose learning the line, taken alone, can
    stand and no longer gives the outcome. Taken alone as it was found (`_lines`): its own members, with the presumptions
    the whole evaluation allows, here with the value learned.

    A line is worked again only for a value of a thing its members mention, or one that takes away a presumption of
    its own: with neither, its evaluation is the one that found it. Learning more never adds a presumption, since a
    presumption is made only of an exception that is not known."""
    if not a.grounds or not possible:
        return
    before = system.licensed(comp, ids)
    lines = []
    for l in a.grounds:
        mids = frozenset(l.mids)
        things = frozenset(t for i in mids for t in system.by_id[i].things)
        xids = frozenset(x for i in mids for x in system.by_id[i].excs_ids())
        lines.append((l, mids, things, xids, before & xids))
    for t, v in possible:
        extra = ((t, v, True),)
        licence = None
        for l, mids, things, xids, presumed in lines:
            if t not in things and not presumed:
                continue
            if licence is None:
                licence = system.licensed(comp, ids, extra)
            if t not in things and licence & xids == presumed:
                continue
            alone = system.space(comp, mids, extras=extra, licence=licence)
            if alone and alone.outcome(test)[0] != oc[0]:
                l.defeated_by.append((t, v))


def _unknown(system, comp):
    given = system.given_things()
    return sorted((t for t in comp if t not in given), key=lambda t: system.order[t])


def _certifier(system, comp, ids, test):
    """A Certifier for the thing asked (search method, a question about one literal), or None."""
    if R.METHOD == "listing" or len(test.yes) != 1 or len(test.yes[0]) != 1:
        return None
    return R.Certifier(system, comp, ids, test.yes[0][0])


# How the last "what would settle it" was worked out (the method asked, the method that found the sets, the calls made,
# whether it was complete). For the scripts that compare and time the methods; never part of an answer.
SETTLED_BY = {}


def _settle(a, system, comp, ids, rows, test):
    unknown = _unknown(system, comp)
    in_case = []
    strict = set()       # (thing, value) learned alone: no completion, or the outcome follows always (search only)
    cert = _certifier(system, comp, ids, test)
    for t in unknown:
        for v in system.domains[t]:
            if cert is not None and cert.open({t: v}):
                continue                       # proved not settled: not "in this case"
            lr = _learned(system, comp, ids, rows, {t: v})
            if lr:
                oc = lr.outcome(test)
                if R.settled(oc):
                    in_case.append((t, v, oc[0], oc[1]))
                    if oc[1] == T.ALWAYS:
                        strict.add((t, v))
            else:
                strict.add((t, v))
    if R.METHOD == "listing":
        strict = set()
    method = R.settle_method()
    got = None
    if method in ("proofs", "bound") and _keeps_answers(system, ids):
        got = _settle_by_proofs(system, comp, ids, rows, test, unknown, strict, cert)
    elif method == "bound" and cert is not None and cert.open({}):
        # only where the certifier shows the question open with what is known: without that the library's method
        # has nothing to work from, and would search by size itself before this search by size did
        got = _settle_by_proofs(system, comp, ids, rows, test, unknown, strict, cert, method="bound")
    if got is not None:
        found, complete = got
    else:
        def sure(s):
            import itertools
            s = sorted(s)
            for vals in itertools.product(*[system.domains[t] for t in s]):
                # learning more keeps an outcome that follows always (or leaves no completion): such an assignment is
                # settled without being worked out again
                if any((t, v) in strict for t, v in zip(s, vals)):
                    continue
                if cert is not None and cert.open(dict(zip(s, vals))):
                    return False
                lr = _learned(system, comp, ids, rows, dict(zip(s, vals)))
                if lr and not R.settled(lr.outcome(test)):
                    return False
            return True
        found, complete = R.minimal_sets_by_search(unknown, lambda s: bool(s) and sure(s))
        SETTLED_BY.clear()
        SETTLED_BY.update({"asked": method, "used": "size", "calls": None, "complete": complete})
    found = sorted(found, key=lambda s: (len(s), sorted(system.order[t] for t in s)))
    a.open = Open([tuple(sorted(s, key=lambda t: system.order[t])) for s in found], in_case, complete)


def amounts_wanted(a):
    """The amounts that would work out the limits an open answer waits on: [(limit, [(amount, "missing" or "too
    wide")])], in the order the limits are named."""
    out, seen = [], set()
    if a.open is None or a.outcome != T.OPEN:
        return out
    for t in [t for s in a.open.surely for t in s] + [x[0] for x in a.open.in_this_case]:
        p = a.system.pieces[t[0]]
        limit = getattr(p.thing_of(t[1]), "limit", None)
        if limit is None or t in seen:
            continue
        seen.add(t)
        case = a.system.cases.get(t[0])
        given = {g.handle: g for g in getattr(case, "amounts", [])} if case is not None else {}
        need = [(h, "missing" if h not in given else "too wide") for h in p.limits(case)[t[1]][1][0]
                if h not in given or given[h].low != given[h].high]
        out.append((t, sorted(need)))
    return out


def _settle_from_evidence(a, system, comp, ids, rows, test):
    """The open part of an answer, by settling.search. An outcome already reached is not lost where this is not."""
    from . import settling
    unknown = _unknown(system, comp)
    in_case, always, stopped = [], set(), None
    cert = _certifier(system, comp, ids, test)
    try:
        told = settling.one_fact(system, comp, ids, rows, test, unknown) if _kept() else {}
    except (R.Unreached, R.S.StepLimit):
        told = {}
    for t in unknown:
        for v in system.domains[t]:
            try:
                known = told.get((t, v))
                if known == "open" or known is None and cert is not None and cert.open({t: v}):
                    continue
                lr = known != "empty" if known else _learned(system, comp, ids, rows, {t: v})
                if lr:
                    oc = R._OUTCOMES[known] if known else lr.outcome(test)
                    if R.settled(oc):
                        in_case.append((t, v, oc[0], oc[1]))
                        if oc[1] == T.ALWAYS:
                            always.add((t, v))
                else:
                    always.add((t, v))
            except R.Unreached as e:
                stopped = str(e)
    got = settling.search(system, comp, ids, test, unknown, always)
    sets = sorted(got.sets, key=lambda s: (len(s), sorted(system.order[t] for t in s)))
    a.open = Open([tuple(sorted(s, key=lambda t: system.order[t])) for s in sets], in_case,
                  got.complete and stopped is None, got.looked_at, got.why or stopped)
    SETTLED_BY.clear()
    SETTLED_BY.update({"asked": "evidence", "used": "evidence", "calls": got.tried, "complete": got.complete})


def figures_say_more(a):
    """Whether a figure given for an amount wanted may leave the question open although its limit would settle it: the
    figure also bears on another limit, and something here is held only normally, so that learning more can unsettle."""
    wanted = {(t[0], h) for t, need in amounts_wanted(a) for h, _ in need}
    for pi, p in enumerate(a.system.pieces):
        rows = p.limits(a.system.cases.get(pi)) if wanted else {}
        if any(sum(h in c for _, (c, _) in rows.values()) > 1 for q, h in wanted if q == pi) and any(
                st.reasoned() and (st.holds == T.NORMALLY or st.exceptions) for st in p.statements):
            return True
    return False


SETTLE_QUESTION = "What would settle it?"
SETTLED = "settled"


def _keeps_answers(system, ids):
    """Whether learning more can never unsettle the question here, which the method "proofs" relies on.

    It can where a member can put a normal proposition on the ranking (a statement held normally, or held always with
    an exception taken as not so when not known): a conclusion held in the normal course gives way when more is
    learned, and the question asked is then no longer settled, or settled otherwise. hole-form's finder checks for this
    only among the cases it has worked out, and can miss it, and then reports too few sets as complete.
Where no member can, every member is strict: learning
    more only removes completions, and a question settled (or left with no completion) stays settled. The search by
    proofs is used only there; elsewhere the sets are found by size."""
    for i in ids:
        m = system.by_id[i]
        if m.kind == "statement" and (m.obj.holds == T.NORMALLY or any(u == T.TAKE_AS_NOT for _, _, u in m.excs)):
            return False
    return True


def _fact_words(dom):
    """The words by which hole-form is given the values of a thing, in the thing's own order."""
    if list(dom) == [False, True]:
        return ["not so", "so"]
    words = [v if isinstance(v, str) else repr(v) for v in dom]
    if len(set(words)) != len(words) or not all(w.strip() for w in words):
        words = ["value %d" % (k + 1) for k in range(len(dom))]
    return words


def _settle_by_proofs(system, comp, ids, rows, test, unknown, strict, cert, method="proofs"):
    """The smallest settling sets found by hole-form's find.ways, by its method
    "proofs" or its method "bound".

    The method "bound" is for a group in which a conclusion held in the normal course can give way as more is learned,
    so that a question settled by some facts can be open again with more. It asks for a function that returns true
    only where the question is open and that is kept when facts are left out. The certifier's proof is such a
    function: it finds two completions that agree with what is learned, break nothing and differ on the thing asked,
    and two completions that agree with what is learned agree with any part of it. The library first finds the
    smallest sets no assignment of which the certifier proves open, and then tries, by the definition, the sets that
    contain one of them. Returns None, and the caller then searches by size, where the library did not use the
    method (it says which it used), or where a search of the certifier's met its bound, since "not proved open"
    could then be wrong for a reason that is not kept.

    The method "proofs" is used only where every member is strict (`_keeps_answers`). The facts are the unknown things, declared in the order
    in which the search by size tries them, each with its values in its own order. The decision function says whether
    what is learned settles the question (`_learned`, as the search by size asks it), with the one answer "settled"
    whether the thing asked follows, its denial follows, or no completion is left: what would settle it asks only
    whether the question is settled, and so the answer kept as more is learned is that it is settled. ErgoForge's two
    shortcuts go with it: an assignment holding a value learned alone to settle always, or to leave no completion, is
    known to settle; the certifier's proof that one does not. Where the library sees a settled answer change as more is
    learned, it finds the sets by size itself. A search that stops before an answer is reached (Unreached) stops this
    one, as it does the search by size."""
    find = R.hole_form_pin.holeform().find
    things = sorted(unknown)
    facts, by_name, values = [], {}, {}
    for k, t in enumerate(things):
        name = "piece %d: %s" % (t[0], t[1])
        words = _fact_words(system.domains[t])
        facts.append({"name": name, "takes": "one of", "values": words})
        by_name[name] = t
        values[name] = dict(zip(words, system.domains[t]))
    stopped = []

    def learned(m):
        return {by_name[n]: values[n][w] for n, w in m.items()}

    def decide(m):
        try:
            lr = _learned(system, comp, ids, rows, learned(m))
            if lr and not R.settled(lr.outcome(test)):
                return None
        except R.Unreached as e:
            stopped.append(e)
            raise
        return {"settled": True, "answer": SETTLED, "holds": T.ALWAYS}

    def settled(m):
        return any(pair in strict for pair in learned(m).items())

    unsettled = None
    if cert is not None:
        def unsettled(m):
            return cert.open(learned(m))
    try:
        got = find.ways(decide, facts, SETTLE_QUESTION,
                        limit=R.SETTLE_BOUND_LIMIT if method == "bound" else R.SETTLE_LIMIT, method=method,
                        settled=settled if strict else None, unsettled=unsettled)
    except find.FindError:
        if stopped:
            raise stopped[-1]
        raise
    if method == "bound" and (got["method"] != "bound" or cert.limited):
        return None
    SETTLED_BY.clear()
    SETTLED_BY.update({"asked": method, "used": got["method"], "calls": got["calls"], "complete": got["complete"],
                       "bound": got.get("bound")})
    return [frozenset(by_name[n] for n in w) for w in got["ways"]], got["complete"]


def _presumptions(system, comp, ids):
    """The presumptions this evaluation uses, grouped by the exception taken as not so."""
    lic = system.licensed(comp, ids)
    out = {}
    for i in sorted(ids):
        m = system.by_id[i]
        if m.kind != "statement":
            continue
        for xid, e, u in m.excs:
            if xid in lic:
                g = out.setdefault((m.owner, ("presumed not so", e)), {"statements": [], "xids": []})
                g["statements"].append(i)
                g["xids"].append(xid)
    return out


def _withhold_for(system, h):
    """Exceptions on the thing asked about: their presumptions are not used to answer about that thing."""
    xs, about = set(), []
    for m in system.members:
        if m.kind == "statement" and m.owner == 0:
            for xid, e, u in m.excs:
                if e.h == h:
                    xs.add(xid)
                    if u == T.TAKE_AS_NOT:
                        about.append(m.obj.number)
    return frozenset(xs), sorted(set(about))


def _question(a, system, q):
    piece = system.pieces[0]
    lit, h = _resolve(piece, q.target)
    a.target = (0, lit) if lit is not None else None
    a.target_thing = (0, h)
    if _wanting(a, system):
        return
    system.withhold, about = _withhold_for(system, h)
    start = {(0, h)}
    comp, ids = system.component(start)
    st_ = system.statuses(comp, ids)
    a.presumed_about = [n for n in about
                        if any(st_.get(x) == "not known" for x in system.by_id[("s", 0, n)].excs_ids())]
    if not ids:
        a.findings.append(("nothing bears", 0, h))
    rows = system.space(comp, ids)
    _possibly_findings(a, system)
    if lit is None:
        _values(a, system, comp, ids, rows, h)
        return
    test = _test(lit)
    if isinstance(q, CouldItBe):
        _could(a, system, comp, ids, rows, test, start)
        return
    oc = rows.outcome(test)
    a.outcome, a.holds = oc
    if R.settled(oc):
        sets, complete, removal = _lines(system, comp, ids, test, oc, start)
        _grounds(a, system, sets)
        _rests_on(a, system, comp, ids)
        a.lines_complete = complete
        if complete and a.grounds:
            common = set(a.grounds[0].mids)
            for l in a.grounds[1:]:
                common &= set(l.mids)
            a.needed = sorted(common)
        a.removal_sets = [tuple(sorted(s)) for s in _sorted_sets(removal)]
        if oc[1] == T.NORMALLY:
            cert = _certifier(system, comp, ids, test)
            possible = []                              # values whose learning leaves the whole able to stand
            for t in _unknown(system, comp):
                if t == (0, h):
                    continue
                for v in system.domains[t]:
                    if cert is not None and cert.open({t: v}):
                        a.overturned_by.append((t, v))     # proved not settled under it: no longer following
                        possible.append((t, v))
                        continue
                    lr = _learned(system, comp, ids, rows, {t: v})
                    if lr:
                        possible.append((t, v))
                        got = lr.outcome(test)
                        if got[0] != oc[0]:
                            a.overturned_by.append((t, v))
                            if R.settled(got):
                                a.reversed_by.append((t, v, got[1]))     # the opposite follows
            _defeats(a, system, comp, ids, test, oc, possible)
    elif R.METHOD == "search" and R.settle_method() == "evidence":
        del a.open
        a.open_later = lambda: _settle_from_evidence(a, system, comp, ids, rows, test)
    else:
        _settle(a, system, comp, ids, rows, test)
    if isinstance(q, WhatWouldSettle) and "open_later" not in a.__dict__ and a.open is None:
        a.open = Open([], [], True)
    # presumptions relied on, and what the answer would have been had the practitioner chosen to hold back
    for ek, g in sorted(_presumptions(system, comp, ids).items(), key=repr):
        alt = system.space(comp, ids, withhold=system.withhold | frozenset(g["xids"])).outcome(test)
        if alt != oc:
            a.presumed.append({"key": ek, "statements": g["statements"], "if held back": alt})
    _gave_way(a, system, comp, ids, rows, test)


def _gave_way(a, system, comp, ids, rows, test):
    if not rows:
        return
    least = rows.least()
    if least == 0:
        return
    alts = R._minimal(rows.broken_sets())
    holders = {}
    for i in sorted(ids):
        for k, f, ek in system.by_id[i].normal:
            holders.setdefault(k, []).append(i)
    if R.settled((a.outcome, a.holds)):
        strict = [i for i in ids if system.by_id[i].strict is not None]
        normals = [i for i in ids if system.by_id[i].normal]

        def clash(s):
            return not system.space(comp, frozenset(s) | frozenset(normals), strict_normals=True)
        # the same for every question of one part of a piece and case, but for what is held back for the thing asked
        key = ("gave way", R.METHOD, R.ROW_LIMIT, R.S.STEP_LIMIT, tuple(sorted(system.withhold)),
               tuple((t, tuple(system.domains[t]), system.order[t]) for t in sorted(comp)),
               tuple((ji, pa, pb) for ji, _, pa, pb in system.joints), tuple(_member_data(system, i) for i in sorted(ids)))
        to_what = LINES_KEPT.get(key)
        if to_what is None:
            to_what, _ = R.paired_minimal_sets(strict, judge.clash(system, comp, normals, clash) if _kept() else clash)
            LINES_KEPT[key] = to_what
            while len(LINES_KEPT) > LINES_KEPT_MOST:
                LINES_KEPT.popitem(last=False)
        a.gave_way = {"alternatives": [sorted(x, key=repr) for x in alts], "holders": holders,
                      "to what": [tuple(sorted(s)) for s in _sorted_sets(to_what)]}
        from . import readback
        gave = {i[2] for x in alts for k in x for i in holders.get(k, []) if i[1] == 0}
        to = {i[2] for s in to_what for i in s if i[0] == "s" and i[1] == 0}
        notes = _checked(system.pieces[0])
        shown = system.pieces[0].shown_at_confirmation
        a.confirmed_shown = [n.text for n in notes if n.kind == "point" and n.text in shown
                             and set(n.data) & gave and set(n.data) <= gave | to]
    else:
        keys = sorted({k for x in alts for k in x}, key=repr)
        a.pointing = sorted({i for k in keys for i in holders.get(k, [])})


def _checked(piece):
    """The read-back's notes of a confirmed piece (which cannot change), worked out once for each method."""
    from . import readback
    held = piece.__dict__.get("_notes_by_method")
    if held is None or held[0] != id(piece) or held[1] != piece.confirmed_by:   # a copy, or amended: not its own
        held = piece.__dict__["_notes_by_method"] = (id(piece), piece.confirmed_by, {})
    memo = held[2]
    if R.METHOD not in memo:
        memo[R.METHOD] = readback.check(piece, None).items
    return memo[R.METHOD]


def _possibly_findings(a, system):
    piece = system.pieces[0]
    for st in piece.statements:
        if st.reasoned() and st.holds == T.POSSIBLY:
            things = {(0, h) for h in st.handles()}
            comp, ids = system.component(things)
            rows = system.space(comp, ids)
            if rows and not rows.exists(R.witness_pred(0, st)):
                a.findings.append(("possibly ruled out", 0, st.number))


def _values(a, system, comp, ids, rows, h):
    every, best = rows.values((0, h))
    vals_all = sorted(set(every), key=repr)
    vals_best = sorted(set(best), key=repr)
    thing = system.pieces[0].thing_of(h)
    order = list(thing.domain())
    a.values = ([v for v in order if v in vals_all], [v for v in order if v in vals_best])
    if len(vals_all) == 1:
        a.outcome, a.holds = T.FOLLOWS, T.ALWAYS
    elif len(vals_best) == 1:
        a.outcome, a.holds = T.FOLLOWS, T.NORMALLY
    else:
        a.outcome, a.holds = T.OPEN, None
    if a.outcome == T.FOLLOWS:
        v = a.values[1][0]
        lit = Lit(h, v, True)
        a.target = (0, lit)
        test = _test(lit)
        sets, complete, removal = _lines(system, comp, ids, test, (a.outcome, a.holds), {(0, h)})
        _grounds(a, system, sets)
        _rests_on(a, system, comp, ids)
        a.lines_complete = complete


def _could(a, system, comp, ids, rows, test, start):
    if rows.exists(test):
        a.outcome, a.holds = T.FOLLOWS, T.ALWAYS
        a.could_normally = rows.min_rank(test) == rows.least()
        a.witness = rows.witness(test)
    else:
        a.outcome, a.holds = T.DENIAL_FOLLOWS, T.ALWAYS
        strict = [i for i in ids if system.by_id[i].strict is not None]
        found, removal = R.paired_minimal_sets(strict, _ruled_out(system, comp, test))
        _grounds(a, system, found)
        _rests_on(a, system, comp, ids, lower=False)


# ---------------------------------------------------------------- what if

def _edges(system, across):
    """Directed links of producing: statements of the 'brings about' kind, and correspondences that carry them."""
    edges = []     # (from thing, to thing, member id)
    blocked = []   # links a joint names but does not carry
    for m in system.members:
        if m.kind == "statement" and m.obj.kind == T.BRINGS_ABOUT:
            pi = m.owner
            for x in m.obj.this:
                for y in m.obj.that:
                    edges.append(((pi, x.h), (pi, y.h), m.mid))
    for ji, j, pa, pb in system.joints:
        for c in j.correspondences:
            pairs = []
            a_, b_ = (pa, c.a.h), (pb, c.b.h)
            if c.how in (T.A_GIVES_B, T.EACH_EXACTLY):
                pairs.append((a_, b_))
            if c.how in (T.B_GIVES_A, T.EACH_EXACTLY):
                pairs.append((b_, a_))
            for x, y in pairs:
                if T.WHAT_BRINGS_ABOUT in c.carries:
                    edges.append((x, y, ("j", ji, c.number)))
                else:
                    blocked.append((x, y, ("j", ji, c.number)))
    return edges, blocked


def _reach(start, edges):
    seen, fr = {start}, [start]
    while fr:
        x = fr.pop()
        for u, v, _ in edges:
            if u == x and v not in seen:
                seen.add(v)
                fr.append(v)
    return seen


def _what_if(a, system, q, across):
    piece = system.pieces[0]
    alit, ah = _resolve(piece, q.about)
    if alit is None:
        raise KeyError("Say which value of %r the question is about." % piece.thing_of(ah).phrase)
    a.target, a.target_thing = (0, alit), (0, ah)
    system.withhold, _ = _withhold_for(system, ah)
    # the change: in the standing piece, or (across) in a piece reached
    cpi, clit = None, None
    for pi, p in enumerate(system.pieces):
        try:
            clit = p._lit(q.change, False)
            cpi = pi
            break
        except (KeyError, ValueError):
            continue
    if clit is None:
        raise KeyError("%r is not a thing of the piece%s." % (q.change, "s consulted" if across else ""))
    hc = (cpi, clit.h)
    a.whatif = {"change": (cpi, clit), "chain": [], "mentions": []}
    if _wanting(a, system):
        return                                # the case must stand first, as for every other form
    edges, blocked = _edges(system, across)
    down = _reach(hc, edges) - {hc}
    if (0, ah) not in down:
        a.outcome, a.holds = T.NOT_LICENSED, None
        a.whatif["mentions"] = sorted({(m.owner, m.obj.number) for m in system.members
                                       if m.kind == "statement" and hc in m.things})
        if (0, ah) in _reach(hc, edges + blocked):
            a.whatif["blocked by joint"] = True
        return
    a.whatif["downstream"] = sorted(down)
    # a thing the piece declares as a limit on amounts is worked out from them, whether or not the case gives the
    # amounts: read from the pieces, never from the members made for this case
    limits = {(pi, t.handle) for pi, p in enumerate(system.pieces) for t in p.things
              if getattr(t, "limit", None) is not None}
    if limits & (down | {hc}):
        raise R.Unreached("The change would be to something worked out from amounts. Ask with the amount changed in the "
                          "case.")
    active = set()
    for m in system.members:
        if m.kind == "statement" and m.obj.kind == T.BRINGS_ABOUT:
            if hc in {(m.owner, l.h) for l in m.obj.that}:
                continue                      # cut from what produces the changed thing
            active.add(m.mid)
        elif m.kind in ("worked out", "arithmetic"):
            active.add(m.mid)
        elif m.kind == "particular":
            t = next(iter(m.things))
            if t != hc and t not in down:
                active.add(m.mid)
        elif m.kind == "correspondence":
            c = m.obj
            if T.WHAT_BRINGS_ABOUT not in c.carries:
                continue
            into = [y for x, y, mid in edges if mid == m.mid]
            outof = [x for x, y, mid in edges if mid == m.mid]
            if into and all(y == hc for y in into) and hc not in outof:
                continue
            active.add(m.mid)
    start = {(0, ah), hc}
    comp, ids = system.component(start, frozenset(active))
    comp = frozenset(comp | start)
    extras = ((hc, clit.v, clit.pos),)
    # The changed world: every statement of another kind holds in it as in this one, but for those that mention the
    # changed thing, which a change made from outside does not carry. A correspondence that does not carry what brings
    # about what is taken as such a statement: it holds there, and no change is licensed across it. The bearing back
    # below is read on the statements of what brings about what alone; what the others imply about things upstream is
    # inference in the changed world. The answer is that of "is it so" there
    other = {m.mid for m in system.members if hc not in m.things and (
        m.kind == "statement" and m.obj.kind != T.BRINGS_ABOUT
        or m.kind == "correspondence" and T.WHAT_BRINGS_ABOUT not in m.obj.carries)}
    rows_v = system.space(comp, ids, extras=extras)
    if not rows_v:
        _changed_world_wanting(a, system, start, active | other, extras)
        return
    rows_0 = system.space(comp, ids)
    keys = rows_v.row_keys()
    for t in sorted(keys):
        if t == hc or t in down:
            continue
        all_v, best_v = rows_v.values(t)
        all_0, best_0 = rows_0.values(t)
        if set(all_v) != set(all_0) or set(best_v) != set(best_0):
            raise R.Unreached("Through the statements of what brings about what, the change would bear back on "
                              "something it does not produce. The first build does not answer such a case.")
    if other:
        comp, ids = system.component(start, frozenset(active | other))
        comp = frozenset(comp | start)
        rows_v = system.space(comp, ids, extras=extras)
        if not rows_v:
            _changed_world_wanting(a, system, start, active | other, extras)
            return
    test = _test(alit)
    oc = rows_v.outcome(test)
    a.outcome, a.holds = oc
    if R.settled(oc):
        sets, complete, _ = _lines(system, comp, ids, test, oc, start, extras=extras)
        _grounds(a, system, sets)
        _rests_on(a, system, comp, ids, extras)
        a.lines_complete = complete
    a.whatif["used"] = sorted(ids)


CHANGED_WORLD_WANTING = ("The piece and the case stand as given. It is with the change made that the statements that "
                         "hold in the changed world cannot all stand.")


def _changed_world_wanting(a, system, start, active, extras):
    """The piece and the case stand, and the changed world does not: the answer of "is it so" there, PIECE_WANTING
    (CONTRADICTION where a joint or two pieces are among what cannot stand), with the smallest sets of the strict members
    of the changed world that cannot stand with the change made. The search for those sets is the bounded search of
    every other clash: where it stops at CLASH_STEP_LIMIT the verdict stands, the sets found are given and
    `clashes_complete` is false."""
    comp, ids = system.component(start, frozenset(active))
    comp = frozenset(comp | start)
    strict = [i for i in ids if system.by_id[i].strict is not None]
    found, complete = R.clash_search(system, comp, strict, extras=extras)
    a.clashes = [tuple(sorted(s)) for s in _sorted_sets(found)]
    a.clashes_complete = a.clashes_complete and complete
    # the changed world cannot stand whether or not a set was found within the bound: where the list is not complete,
    # what was searched is read for whether a joint or two pieces are among it, as for any other clash
    across = any(any(i[0] == "j" for i in s) or len({i[1] for i in s}) > 1 for s in a.clashes + (
        [] if a.clashes_complete else [strict]))
    a.outcome, a.holds = (T.CONTRADICTION if across else T.PIECE_WANTING), None
    a.explanation = CHANGED_WORLD_WANTING
    a.whatif["used"] = sorted(ids)


# ---------------------------------------------------------------- what could account for it

class Route:
    """The statements an account runs through: a minimal set of "brings about" statements by which, taken alone,
    the account produces the observation."""

    def __init__(self, mids, holds, firmness, unknown):
        self.mids = tuple(sorted(mids))
        self.holds = holds
        self.firmness = firmness
        self.unknown = unknown        # [(statement member id, exception literal)] whose exception is not known


class Account:
    def __init__(self, members, routes, stands, parts, ruled_out_by):
        self.members = tuple(members)         # literals, in the order the things were named
        self.routes = routes
        self.holds = T.ALWAYS if any(r.holds == T.ALWAYS for r in routes) else T.NORMALLY
        self.stands = stands                  # ("so", ALWAYS | NORMALLY) | ("can", None) | ("ruled out", None)
        self.parts = parts                    # [(literal, stands)] for each member
        self.ruled_out_by = ruled_out_by      # [tuple of member ids] where ruled out


def _lit_key(system, lit, pi=0):
    t = system.order[(pi, lit.h)]
    dom = list(system.domains[(pi, lit.h)])
    return (t, dom.index(lit.v) if lit.v in dom else len(dom), 0 if lit.pos else 1)


def _consistent(system, lits):
    """Can the literals all be so together? Each thing takes one value."""
    by = {}
    for l in lits:
        by.setdefault(l.h, []).append(l)
    return all(any(all((v == l.v) == l.pos for l in ls) for v in system.domains[(0, h)]) for h, ls in by.items())


def _produced(system, start, mids):
    """What the literals `start`, made so, produce along the statements `mids`, each in its own direction:
a statement fires when every part of its first side is produced, and produces its second side."""
    have = set(start)
    sts = [system.by_id[i].obj for i in sorted(mids)]
    grew = True
    while grew:
        grew = False
        for st in sts:
            if all(l in have for l in st.this):
                for l in st.that:
                    if l not in have:
                        have.add(l)
                        grew = True
    return have


def _standing(rows, test):
    oc = rows.outcome(test)
    if oc[0] == T.FOLLOWS:
        return ("so", oc[1])
    if rows.exists(test):
        return ("can", None)
    return ("ruled out", None)


def _accounts(a, system, q, across):
    piece = system.pieces[0]
    lit, h = _resolve(piece, q.target)
    if lit is None:
        raise KeyError("Say which value of %r the question is about." % piece.thing_of(h).phrase)
    obs = (0, h)
    a.target, a.target_thing = (0, lit), obs
    a.accounting = {"observation": lit, "complete": True, "must": None, "apart": None,
                    "mentions": [], "off": [], "possibly": []}
    if across:
        raise R.Unreached("In this build, what could account for something is answered within the piece stood in "
                          "only. It is not answered across a joint.")
    _possibly_findings(a, system)
    system.add_observation(lit)
    if _wanting(a, system):
        return
    # no presumption is made for this question
    system.withhold = frozenset(x for m in system.members if m.kind == "statement" for x in m.excs_ids())
    status = {}
    for comp_, ids_ in system.components():
        status.update(system.statuses(comp_, ids_))
    usable = []
    for m in system.members:
        if m.kind != "statement" or m.owner != 0 or m.obj.kind != T.BRINGS_ABOUT:
            continue
        known_so = [e for xid, e, u in m.excs if status.get(xid) == "so"]
        if known_so:
            if lit in m.obj.that:
                a.accounting["off"].append((m.mid, known_so))
            continue
        usable.append(m.mid)
    usable.sort()
    if not any(lit in system.by_id[i].obj.that for i in usable):
        # no licence
        a.outcome, a.holds = T.NOT_LICENSED, None
        a.accounting["mentions"] = [st.number for st in piece.statements
                                    if st.reasoned() and st.holds != T.POSSIBLY and h in st.handles()]
        a.accounting["possibly"] = [st.number for st in piece.statements
                                    if st.kind == T.BRINGS_ABOUT and st.holds == T.POSSIBLY and lit in st.that]
        return
    a.outcome, a.holds = T.ACCOUNTS, None
    comp, ids = system.component({obs})
    rows = system.space(comp, ids)
    strict = sorted(i for i in ids if system.by_id[i].strict is not None)
    cands = sorted({l for i in usable for l in system.by_id[i].obj.this if l.h != h})
    found, complete = R.minimal_sets_by_search(
        cands, lambda s: lit in _produced(system, s, usable), must=lambda s: bool(s) and _consistent(system, s))
    a.accounting["complete"] = complete
    accounts = []
    for s in found:
        members = sorted(s, key=lambda l: _lit_key(system, l))
        rsets, rcomplete = R.minimal_sets_by_search(usable, lambda r: lit in _produced(system, s, r))
        if not rcomplete:
            a.accounting["complete"] = False
        routes = []
        for r in sorted(rsets, key=lambda r: (len(r), sorted(r))):
            sts = [system.by_id[i].obj for i in sorted(r)]
            holds = T.ALWAYS if all(st.holds == T.ALWAYS and not st.exceptions for st in sts) else T.NORMALLY
            unknown = [(i, e) for i in sorted(r) for xid, e, u in system.by_id[i].excs if status.get(xid) != "not so"]
            routes.append(Route(r, holds, T.least_firm(st.held for st in sts), unknown))

        test = R.pred_all(0, members)
        stands = _standing(rows, test)
        parts = [(l, _standing(rows, R.pred_lit(0, l))) for l in members]
        by = []
        if stands[0] == "ruled out":
            got, _ = R.paired_minimal_sets(strict, _ruled_out(system, comp, test))
            by = [tuple(sorted(x)) for x in _sorted_sets(got)]
        accounts.append(Account(members, routes, stands, parts, by))

    def akey(acc):
        return (len(acc.members), [_lit_key(system, l) for l in acc.members])
    live = sorted((x for x in accounts if x.stands[0] != "ruled out"), key=akey)
    out = sorted((x for x in accounts if x.stands[0] == "ruled out"), key=akey)
    a.accounts = live + out

    # does every completion have at least one account wholly so?
    none_wholly = R.Pred([tuple(R.neg_lit(R._L(0, l)) for l in x.members) for x in live])
    a.accounting["must"] = bool(rows) and bool(live) and not rows.exists(none_wholly)
    # what would tell them apart
    if len(live) >= 2:
        apart = []
        for t in _unknown(system, comp):
            if t == obs:
                continue
            per_value, tells = [], False
            for v in system.domains[t]:
                if not rows.exists(R.pred_value(t, v)):
                    continue
                gone = [n for n, x in enumerate(live, 1)
                        if not rows.exists(R.Pred([((t, v, True),)] + [(R._L(0, l),) for l in x.members]))]
                per_value.append((v, gone))
                if 1 <= len(gone) < len(live):
                    tells = True
            if tells:
                apart.append((t, per_value))
        a.accounting["apart"] = apart


# ---------------------------------------------------------------- learning

def conclusions(piece, case):
    """Outcome and qualification for every yes-or-no thing and every value of every listed thing."""
    body = Body([piece])
    sysm = body._system(piece, case, False)
    out = {}
    wanting = any(not sysm.space(c, ids) for c, ids in sysm.components())
    for t in piece.things:
        lits = [Lit(t.handle, True, True)] if not t.values else [Lit(t.handle, v, True) for v in t.values]
        for lit in lits:
            if wanting:
                out[lit] = (T.PIECE_WANTING, None)
                continue
            sysm.withhold, _ = _withhold_for(sysm, t.handle)
            comp, ids = sysm.component({(0, t.handle)})
            out[lit] = sysm.space(comp, ids).outcome(_test(lit))
    return out


def reach(piece, case=None):
    """How large a piece is for the reasoner, and how near it is to a limit.

    Returns a dict: the number of things; for each independent part (things joined by statements), its number of
    things and the number of completions the listing method would have to list; the method in use; the step bound
    of one search; the most steps one search took in finding whether each part can stand; and whether the listing
    method could list the largest part. Plain figures, for the page to put in its own words."""
    from . import search as S
    piece._own_case(case)
    sysm = R.System([piece], {0: case}, [])
    sysm.body = None
    parts = []
    S.MOST_STEPS[0] = 0
    stands = True
    for comp, ids in sysm.components():
        size = 1
        for t in comp:
            size *= len(sysm.domains[t])
        parts.append({"things": len(comp), "completions to list": size})
        try:
            stands = bool(sysm.space(comp, ids)) and stands
        except R.Unreached:
            stands = None
    parts.sort(key=lambda d: -d["things"])
    largest = parts[0]["completions to list"] if parts else 1
    listing = largest <= R.ROW_LIMIT
    if R.METHOD == "listing":
        exact = listing
        stops = None if listing else R.listing_sentence(parts[0]["things"])
    else:
        exact = stands is not None
        stops = None if exact else R.not_reached_sentence(parts[0]["things"])
    return {"things": len(piece.things), "parts": parts, "method": R.METHOD, "step bound": S.STEP_LIMIT,
            "most steps to stand": S.MOST_STEPS[0], "can stand": stands,
            "listing could run": listing,
            # what the library as a whole can do with this piece now: whether a question about it can be worked out
            # exactly (the searches it took to find whether the piece can stand all finished within their bound), and
            # if not, the plain sentence of what stops it. A question may still stop at the bound on its own.
            "answerable": exact, "what stops it": stops,
            "share of step bound used": S.MOST_STEPS[0] / float(S.STEP_LIMIT)}


def learn(case, x, on, held):
    before = conclusions(case.piece, case)
    c2 = case.copy()
    c2.given(x, on=on, held=held)
    after = conclusions(case.piece, c2)
    withdrawn = []
    for lit, oc in before.items():
        if R.settled(oc) and after[lit] != oc:
            withdrawn.append({"thing": case.piece.thing_of(lit.h).phrase, "value": lit.v,
                              "before": oc, "after": after[lit]})
    return c2, withdrawn
