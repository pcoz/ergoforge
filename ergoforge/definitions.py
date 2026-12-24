# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Amounts worked out from other amounts.

A definition says that one amount of a piece is a sum of others: "the total is worked out as the goods value plus the
delivery charge". It is taken down as a statement is: numbered with the piece's statements, on sources, with a
firmness, read back, confirmed, changed or removed. The sum is written as a side of a limit is (amounts.read_side), with
percentages as well, and its units are checked as a limit's are (amounts.row).

For a question, a definition is an equality that holds whether or not the case gives the amount it defines: the limits
are worked out with every definition and every amount the case gives at once.
So a total given as a range is narrowed by its parts,
a part is worked back from the total and the other parts, and where the amounts given and the definitions cannot all
hold, that is a set of things that cannot stand together.

What a limit waits on is read here: each limit written for the case, with every defined amount the case does not give
replaced by its definition, down to the amounts the case gives (limits_for). That is what an open answer names as
wanted.
"""
import re
from fractions import Fraction

from . import amounts as A
from . import terms as T

_PERCENT = re.compile(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*%\s*(?:\*|of\b)\s*")
_REFUSED = [
    (re.compile(r"\}\s*[*/]\s*(?:[0-9][0-9,.]*%?\s*\*\s*)?\{|\}\s*\{"),
     "One amount is not multiplied or divided by another. An amount is worked out as a sum of amounts, each "
     "multiplied by a written figure or a percentage, and figures with their units."),
    (re.compile(r"/"), "An amount is not worked out by dividing. Write a share as a figure or a percentage: "
                       "\"0.5 * {the deposit}\" or \"50% of {the deposit}\"."),
    (re.compile(r"[()\[\]^]"), "An amount is worked out as a plain sum, without brackets or powers: write each term "
                               "out, as in \"2 * {the monthly rent} + 50 pound\"."),
]


class Definition(T.Sealed):
    """One amount worked out from others. Numbered, sourced, held and confirmed as a statement is."""

    def __init__(self, piece, number):
        self.piece, self.number = piece, number
        self.handle = None          # the amount defined
        self.terms = ()             # [(figure, amount handle or None, unit or None)], as a side of a limit
        self.on = ()
        self.held = None
        self.said = None
        self.confirmed = False

    @property
    def amount(self):
        """The phrase of the amount defined."""
        return self.piece.amount_of(self.handle).phrase

    def inputs(self):
        return tuple(sorted({h for _, h, _ in self.terms if h}))

    def row(self):
        """(coefficients, figure): the amount defined equals sum(coefficient * amount) + figure, each amount in its own
        unit and the result in the defined amount's unit."""
        units = {a.handle: a.unit for a in self.piece.amounts}
        c, k = A.row(A.Limit([(Fraction(1), self.handle, None)], A.EQUAL, self.terms), units)
        own = c.pop(self.handle)
        return {h: -q / own for h, q in c.items()}, -k / own

    def say(self):
        from . import sentences as S
        return "You are %s, on %s, that %s is worked out as %s." % (
            self.held, S.sources_and(self.piece, self.on), self.amount, S.side_text(self.piece, self.terms))

    def confirm(self):
        self.piece._mutable()
        circles(self.piece)
        self.confirmed = True
        return self

    def revise(self, **changes):
        """Change what was said before the piece is confirmed. The definition must be confirmed again."""
        self.piece._mutable()
        args = {"amount": self.amount, "as_": None, "on": list(self.on), "held": self.held, "said": self.said}
        args.update(changes)
        fresh = build(self.piece, self.number, args["amount"], args["as_"] if args["as_"] is not None else self.terms,
                      args["on"], args["held"], args["said"], replacing=self)
        self.handle, self.terms, self.on, self.held, self.said = fresh.handle, fresh.terms, fresh.on, fresh.held, fresh.said
        self.confirmed = False
        return self

    def to_data(self):
        return {"number": self.number, "amount": self.handle, "as": [[str(q), h, u] for q, h, u in self.terms],
                "on": list(self.on), "held": self.held, "said": self.said, "confirmed": self.confirmed}


def read_sum(piece, text):
    """The terms of a sum written for a definition, or a sentence saying why it cannot be taken."""
    if not isinstance(text, str) or not text.strip():
        raise T.Incomplete("Say what the amount is worked out as, such as \"{the goods value} + {the delivery charge}\".")
    for pattern, why in _REFUSED:
        if pattern.search(text):
            raise ValueError(why)

    def percent(m):
        q = A.read_figure(m.group(1)) / 100
        return "%s * " % A.show_figure(q).replace(",", "")
    text = _PERCENT.sub(percent, text)

    def find(phrase):
        a = piece.find_amount(phrase)
        if a is None:
            raise KeyError("%r is not an amount of this piece. Name it with piece.amount(...) first." % phrase)
        return a.handle
    return A.read_side(text, find)


def build(piece, number, amount, as_, on, held, said=None, replacing=None):
    """A checked Definition, not yet added to the piece."""
    missing = []
    if not amount:
        missing.append("which amount is worked out")
    if not as_:
        missing.append("what it is worked out as")
    ons = list(on) if isinstance(on, (list, tuple)) else ([on] if on else [])
    if not ons:
        missing.append("what it rests on (a source)")
    if held is None:
        missing.append("how firmly you hold it (sure, fairly sure or unsure)")
    elif held not in T.FIRMNESS:
        raise ValueError("Firmness must be sure, fairly sure or unsure, not %r" % (held,))
    if missing:
        raise T.Incomplete("This cannot be taken down yet. Still to be said: " + "; ".join(missing) + ".")
    a = piece.find_amount(amount)
    if a is None:
        raise KeyError("%r is not an amount of this piece. Name it with piece.amount(...) first." % amount)
    if any(d.handle == a.handle for d in getattr(piece, "definitions", []) if d is not replacing):
        raise ValueError("%s is already worked out by statement %d. Change that one, or remove it first." % (
            a.phrase, [d for d in piece.definitions if d.handle == a.handle][0].number))
    d = Definition(piece, number)
    d.handle = a.handle
    d.terms = tuple(read_sum(piece, as_) if isinstance(as_, str) else as_)
    keys = []
    for o in ons:
        match = [s for s in piece.sources if s is o or s.key == o or (isinstance(o, str) and
                                                                      s.phrase.strip().lower() == o.strip().lower())]
        if not match:
            raise ValueError("%r is not a source of this piece. Name it with piece.source(...) first." % (o,))
        keys.append(match[0].key)
    d.on, d.held, d.said = tuple(dict.fromkeys(keys)), held, said
    others = [x for x in getattr(piece, "definitions", []) if x is not replacing] + [d]
    circles(piece, others, d.handle)
    d.row()                                     # the units, checked as a limit's are
    return d


def circles(piece, defs=None, start=None):
    """Raise ValueError, naming the amounts, where an amount is worked out from itself, directly or through others."""
    defs = list(getattr(piece, "definitions", [])) if defs is None else defs
    by = {d.handle: d for d in defs}

    def visit(h, path):
        if h in path:
            ring = path[path.index(h):] + [h]
            raise ValueError("An amount cannot be worked out from itself: %s." % ", which is worked out from ".join(
                piece.amount_of(x).phrase for x in ring))
        if h in by:
            for x in by[h].inputs():
                visit(x, path + [h])
    for h in ([start] if start in by else []) + sorted(by):
        visit(h, [])


# ---------------------------------------------------------------- the limits of a piece, for a case

def expand(piece, row, given):
    """(row, definitions used) with every defined amount that `given` lacks replaced by its definition, down."""
    by = {d.handle: d for d in getattr(piece, "definitions", [])}
    c, k = dict(row[0]), row[1]
    used = []
    while True:
        todo = [h for h in sorted(c) if h in by and h not in given]
        if not todo:
            break
        h = todo[0]
        q = c.pop(h)
        dc, dk = by[h].row()
        for x, r in dc.items():
            c[x] = c.get(x, Fraction(0)) + q * r
        k += q * dk
        if by[h] not in used:
            used.append(by[h])
    return ({h: q for h, q in c.items() if q != 0}, k), used


def limits_for(piece, given):
    """({thing: (how, row)}, {thing: [Definition]}) for a case giving the amounts `given` (handles)."""
    rows, used = {}, {}
    for h, (how, r) in piece.raw_limits().items():
        rows[h] = (how, None)
        new, defs = expand(piece, r, given)
        rows[h] = (how, new)
        if defs:
            used[h] = defs
    return rows, used
