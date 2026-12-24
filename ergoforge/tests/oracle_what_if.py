# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An oracle for "what if", written apart from the library's own `_what_if`.

The rule: `WhatIf(change, about=x)` on a case is the
answer of `IsItSo(x)` in the changed world. The oracle builds that changed world itself, as a new piece and a new
case, from the rules as written, and asks the library's ordinary `IsItSo` of it.

  1. If the piece and the case as given cannot all stand (IsItSo(x) of them is PIECE_WANTING), PIECE_WANTING.
  2. If no chain of brings-about statements (none held possibly) leads from the changed thing to x, NOT_LICENSED.
  3. The changed piece: every brings-about statement whose effect is the changed thing is dropped; every statement of
     another kind that mentions the changed thing anywhere (either side, the possibilities, an exception) is dropped;
     every other statement, of every kind, is kept.
  4. The changed case: every fact not about the changed thing and not about a thing downstream of it is kept; the
     change itself is added as a fact held sure.
  5. IsItSo(x) of the changed piece and case; its outcome and how it holds are the oracle's answer.
  6. The bearing-back guard is not rebuilt: where the library declines for bearing back, the answer is not judged, and
     the library must decline on the full piece exactly when it declines on the piece cut to its brings-about
     statements alone.

Pieces are held here as specifications (plain data) and built through the library's public calls, so that the same
specification gives the piece the library is asked of and the oracle's changed piece.
"""
import random

import ergoforge as ef

BA = ef.BRINGS_ABOUT
OTHER_KINDS = [ef.FOLLOWS_FROM, ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR, ef.REQUIRED_FOR, ef.KIND_OF, ef.DEFINED_AS,
               ef.GOES_WITH, ef.CANNOT_BOTH, ef.ONE_OF, ef.AT_LEAST_ONE]
MANY = (ef.ONE_OF, ef.AT_LEAST_ONE)
BEAR_BACK = "bear back"


# ---------------------------------------------------------------- specifications

class St:
    """One statement as plain data. Sides are lists of (phrase, so); an exception is (phrase, so, if_unknown)."""

    def __init__(self, kind, holds, held, src, this=None, that=None, among=None, exc=None):
        self.kind, self.holds, self.held, self.src = kind, holds, held, src
        self.this, self.that, self.among, self.exc = this or [], that, among or [], exc

    def mentions(self):
        out = {x for x, _ in self.this} | {x for x, _ in self.among}
        if self.that:
            out.add(self.that[0])
        if self.exc:
            out.add(self.exc[0])
        return out

    def causes(self):
        return {x for x, _ in self.this}

    def effect(self):
        return self.that[0]

    def words(self):
        def lit(l):
            return l[0] if l[1] else "not " + l[0]
        if self.kind in MANY:
            body = "%s of [%s]" % (self.kind, ", ".join(lit(l) for l in self.among))
        else:
            body = "[%s] %s %s" % (" and ".join(lit(l) for l in self.this), self.kind, lit(self.that))
        if self.exc:
            body += ", unless %s (%s)" % (lit(self.exc[:2]), self.exc[2])
        return "%s, %s" % (self.holds, body)


class Spec:
    def __init__(self, things, statements, about="a generated piece"):
        self.things, self.statements, self.about = list(things), list(statements), about

    def words(self):
        return ["%d. %s" % (i + 1, s.words()) for i, s in enumerate(self.statements)]


def _lit(l):
    return l[0] if l[1] else ef.Not(l[0])


def build(spec, by="the oracle"):
    """The piece of a specification, built through the library's calls and confirmed. Every thing is named first,
    so that a thing no statement keeps is still a thing of the piece and a fact about it is covered."""
    p = ef.Piece.begin(about=spec.about, by=by)
    srcs = [p.source("source 1"), p.source("source 2")]
    for x in spec.things:
        p.thing(x)
    for s in spec.statements:
        kw = {"kind": s.kind, "holds": s.holds, "held": s.held, "on": [srcs[s.src]]}
        if s.kind in MANY:
            kw["among"] = [_lit(l) for l in s.among]
        else:
            kw["this"] = [_lit(l) for l in s.this]
            kw["that"] = _lit(s.that)
        if s.exc:
            kw["except_when"] = _lit(s.exc[:2])
            kw["if_unknown"] = s.exc[2]
        p.state(**kw).confirm()
    p.confirm(by=by)
    return p


def build_case(piece, facts, about="a case"):
    """facts: list of ((phrase, so), held, source words)."""
    c = ef.Case.begin(piece, about=about)
    srcs = {}
    for (x, so), held, src in facts:
        if src not in srcs:
            srcs[src] = c.source(src)
        c.given(x if so else ef.Not(x), on=[srcs[src]], held=held)
    return c


# ---------------------------------------------------------------- the oracle's own reading of the statements

def downstream(spec, change, with_possibly=False):
    """The things reachable from `change` along brings-about statements: from each thing of a statement's condition to
    the thing it brings about. Exceptions make no edge. `change` itself is not in the set unless a cycle leads back.
    A statement held possibly is no link (it gives no licence and puts nothing downstream); `with_possibly`
    counts it, and is used only to count the questions whose chain runs through such a statement, never to answer."""
    edges = {}
    for s in spec.statements:
        if s.kind == BA and (with_possibly or s.holds != ef.POSSIBLY):
            for c in s.causes():
                edges.setdefault(c, set()).add(s.effect())
    seen, todo = set(), [change]
    while todo:
        for y in edges.get(todo.pop(), ()):
            if y not in seen:
                seen.add(y)
                todo.append(y)
    return seen


def licensed(spec, change, x):
    return x in downstream(spec, change)


def changed_statements(spec, change):
    """Rule 3 and rule 5: (kept statements, dropped brings-about, dropped of another kind)."""
    kept, cut_ba, cut_other = [], [], []
    for s in spec.statements:
        if s.kind == BA:
            (cut_ba if s.effect() == change else kept).append(s)
        elif change in s.mentions():
            cut_other.append(s)
        else:
            kept.append(s)
    return kept, cut_ba, cut_other


def changed_facts(spec, change, facts):
    """Rule 4: the facts kept, and the change added, held sure."""
    down = downstream(spec, change)
    kept = [f for f in facts if f[0][0] != change and f[0][0] not in down]
    return kept + [((change, True), ef.SURE, "the change")]


def only_ba(spec, about=None):
    return Spec(spec.things, [s for s in spec.statements if s.kind == BA], about or spec.about + ", brings-about only")


def _oa(a):
    return (a.outcome, a.holds)


def is_declined(a):
    return a.outcome == ef.NOT_REACHED and BEAR_BACK in (getattr(a, "explanation", None) or "")


class World:
    """The changed worlds of one specification, built lazily and kept: for each change, the changed piece (rule 3),
    the changed piece with every statement of another kind removed (to read whether rule 5 bore on an answer), and
    the changed piece with rule 3's other-kind cut undone (to read whether rule 3 bore on an answer)."""

    def __init__(self, spec):
        self.spec = spec
        self._pieces = {}
        self._cases = {}

    def piece(self, change, variant):
        key = (change, variant)
        if key not in self._pieces:
            kept, cut_ba, cut_other = changed_statements(self.spec, change)
            if variant == "full":
                sts = kept
            elif variant == "ba":
                sts = [s for s in kept if s.kind == BA]
            elif variant == "uncut":
                sts = [s for s in self.spec.statements if s not in cut_ba]
            else:
                raise ValueError(variant)
            self._pieces[key] = build(Spec(self.spec.things, sts, "%s, %s made so (%s)" % (
                self.spec.about, change, variant)))
        return self._pieces[key]

    def case(self, change, facts, variant="full", day=None):
        key = (change, variant, day)
        if day is None or key not in self._cases:
            p = self.piece(change, variant)
            c = build_case(p, changed_facts(self.spec, change, facts or []), about="the changed world")
            if day is None:
                return c
            self._cases[key] = c
        return self._cases[key]

    def ask(self, change, x, facts, variant="full", day=None):
        p = self.piece(change, variant)
        c = self.case(change, facts, variant, day)
        return _oa(ef.Body([p]).ask(ef.IsItSo(x), standing_in=p, case=c))


def oracle(world, piece, case, facts, change, x, day=None, stands=None):
    """The oracle's answer and which rule decided: ((outcome, holds), rule). `stands` may give the outcome of
    IsItSo(x) of the unchanged piece and case, where the caller has it already."""
    if stands is None:
        stands = ef.Body([piece]).ask(ef.IsItSo(x), standing_in=piece, case=case).outcome
    if stands == ef.PIECE_WANTING:
        return (ef.PIECE_WANTING, None), 1
    if not licensed(world.spec, change, x):
        return (ef.NOT_LICENSED, None), 2
    return world.ask(change, x, facts, "full", day), 5


# ---------------------------------------------------------------- the generator

HOLDS = [ef.ALWAYS] * 3 + [ef.NORMALLY] * 6 + [ef.POSSIBLY]


def _sign(rng, p=0.25):
    return rng.random() >= p


def generate(seed):
    """A small piece for one seed: 4 or 5 things, 2 to 4 statements of what brings about what (mostly along one
    order of the things, sometimes against it, so that loops arise), and 2 to 4 statements of other kinds on any
    things, the first held always and the second normally."""
    rng = random.Random(seed)
    n = rng.choice((4, 4, 5, 5, 5))
    things = ["t%d" % i for i in range(1, n + 1)]
    order = things[:]
    rng.shuffle(order)
    sts = []

    def exc(used):
        free = [t for t in things if t not in used]
        if free and rng.random() < 0.15:
            return (rng.choice(free), _sign(rng), rng.choice(ef.IF_UNKNOWN))
        return None

    for _ in range(rng.randint(2, 4)):
        e = rng.randrange(1, n)
        if rng.random() < 0.15:
            pool = [t for t in things if t != order[e]]
        else:
            pool = order[:e]
        causes = rng.sample(pool, min(len(pool), rng.choice((1, 1, 1, 2))))
        effect = order[e]
        s = St(BA, rng.choice(HOLDS), rng.choice(ef.FIRMNESS), rng.randrange(2),
               this=[(c, _sign(rng, 0.2)) for c in causes], that=(effect, _sign(rng, 0.2)))
        s.exc = exc(set(causes) | {effect})
        sts.append(s)
    for i in range(rng.randint(2, 4)):
        k = rng.choice(OTHER_KINDS)
        holds = ef.ALWAYS if i == 0 else ef.NORMALLY if i == 1 else rng.choice(HOLDS)
        if k in MANY:
            among = [(t, _sign(rng, 0.3)) for t in rng.sample(things, rng.choice((2, 3)))]
            s = St(k, holds, rng.choice(ef.FIRMNESS), rng.randrange(2), among=among)
        else:
            this = rng.sample(things, rng.choice((1, 1, 2)))
            that = rng.choice([t for t in things if t not in this])
            s = St(k, holds, rng.choice(ef.FIRMNESS), rng.randrange(2),
                   this=[(t, _sign(rng, 0.3)) for t in this], that=(that, _sign(rng, 0.3)))
            s.exc = exc(set(this) | {that})
        sts.append(s)
    rng.shuffle(sts)
    return Spec(things, sts, "generated piece %d" % seed), rng


def _random_facts(rng, spec, k):
    return [((t, _sign(rng, 0.35)), rng.choice(ef.FIRMNESS), "observed") for t in rng.sample(spec.things, k)]


def standing_case(rng, spec, piece, tries=20):
    probe = spec.things[0]
    for _ in range(tries):
        facts = _random_facts(rng, spec, rng.randint(1, 3))
        c = build_case(piece, facts)
        if ef.Body([piece]).ask(ef.IsItSo(probe), standing_in=piece, case=c).outcome not in (
                ef.PIECE_WANTING, ef.NOT_REACHED):
            return facts
    return None


def wanting_case(rng, spec, piece, tries=30):
    """A case that cannot stand with the piece: the condition of a statement held always, with no exception, of a kind
    that carries its condition to its conclusion, and the denial of its conclusion; failing that, random facts."""
    probe = spec.things[0]
    cands = [s for s in spec.statements if s.holds == ef.ALWAYS and not s.exc
             and s.kind in (ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR, ef.KIND_OF, ef.DEFINED_AS, ef.GOES_WITH, BA)]
    rng.shuffle(cands)
    attempts = []
    for s in cands:
        facts = [(l, rng.choice(ef.FIRMNESS), "observed") for l in s.this]
        facts.append(((s.that[0], not s.that[1]), rng.choice(ef.FIRMNESS), "observed"))
        attempts.append(facts)
    for _ in range(tries):
        attempts.append(_random_facts(rng, spec, rng.randint(2, min(4, len(spec.things)))))
    for facts in attempts:
        c = build_case(piece, facts)
        if ef.Body([piece]).ask(ef.IsItSo(probe), standing_in=piece, case=c).outcome == ef.PIECE_WANTING:
            return facts
    return None
