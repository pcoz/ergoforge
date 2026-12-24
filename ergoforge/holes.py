# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The amounts an open answer waits on, given out as holes in the form of hole-form.

Only missing amounts are given out. A missing fact that is so or not so, a missing rule and a clash are not."""
from fractions import Fraction

from . import amounts as A
from . import terms as T


def _question(a):
    from . import sentences
    return sentences._question_text(a)


def _with(case, piece, handle, value):
    """The case with the amount at one figure, for seeing what that figure would settle."""
    from .model import Case, GivenAmount
    c = case.copy() if case is not None else Case.begin(piece, "as if")
    old = [g for g in c.amounts if g.handle == handle]
    c.amounts = [g for g in c.amounts if g.handle != handle]
    c.amounts.append(GivenAmount(old[0].number if old else len(c.amounts) + 1, handle, value, value,
                                 old[0].on if old else (), T.SURE))
    return c


def _ranges(a, pi, handle):
    """[(the range in words, a figure in it)] between which no limit changes sides, or None where a limit also waits on
    another amount, so that no figure of this one settles it by itself."""
    from .sentences import figure_text
    piece, case = a.system.pieces[pi], a.system.cases.get(pi)
    given = {g.handle: g for g in getattr(case, "amounts", [])} if case is not None else {}
    unit, points = piece.amount_of(handle).unit, set()
    for how, (c, k) in piece.limits(case).values():
        if handle not in c:
            continue
        if any(h not in given or given[h].low != given[h].high for h in c if h != handle):
            return None
        points.add(-(k + sum((q * given[h].low for h, q in c.items() if h != handle), Fraction(0))) / c[handle])
    if unit == A.DATE and any(p.denominator != 1 for p in points):
        return None
    points, g = sorted(points), given.get(handle)
    step = Fraction(1)
    out = [("below " + figure_text(points[0], unit), points[0] - step)]
    for p, q in zip(points, points[1:] + [None]):
        out.append(("exactly " + figure_text(p, unit), p))
        if q is None:
            out.append(("above " + figure_text(p, unit), p + step))
        elif unit != A.DATE or q - p > 1:
            out.append(("above %s and below %s" % (figure_text(p, unit), figure_text(q, unit)),
                        (p + q) / 2 if unit != A.DATE else p + 1))
    if g is not None:                           # given, but too widely: only figures inside what is given
        cut, ends = [], [None] + points + [None]
        spans = []
        for i, p in enumerate(points):
            spans += [(ends[i], p, False), (p, p, True)]
        spans.append((points[-1], None, False))
        for (words, _), (lo, hi, exact) in zip([x for x in _all_spans(points, unit)], spans):
            low, high = g.low if lo is None else max(g.low, lo), g.high if hi is None else min(g.high, hi)
            if exact:
                if g.low <= lo <= g.high:
                    cut.append((words, lo))
            elif low < high:
                if unit != A.DATE:
                    cut.append((words, (low + high) / 2))
                else:
                    day = low + (1 if lo is not None and low == lo else 0)
                    if day < high or (day == high and (hi is None or high < hi)):
                        cut.append((words, day))
        return cut
    return out


def _all_spans(points, unit):
    from .sentences import figure_text
    out = [("below " + figure_text(points[0], unit), None)]
    for p, q in zip(points, points[1:] + [None]):
        out.append(("exactly " + figure_text(p, unit), None))
        out.append(("above " + figure_text(p, unit) if q is None else
                    "above %s and below %s" % (figure_text(p, unit), figure_text(q, unit)), None))
    return out


def missing_amounts(a):
    """The holes of an open answer that are amounts, finished by hole-form and in its order."""
    from . import hole_form_pin
    from .questions import amounts_wanted
    hf = hole_form_pin.holeform()
    import holeform.form as form
    assert hf
    found = {}
    for t, need in amounts_wanted(a):
        for h, why in need:
            found.setdefault((t[0], h), []).append(t)
    out, q = [], _question(a)
    for n, ((pi, h), limits) in enumerate(sorted(found.items(), key=lambda x: (x[0][0], x[0][1])), 1):
        piece, case = a.system.pieces[pi], a.system.cases.get(pi)
        amount = piece.amount_of(h)
        used = [st for st in piece.statements if any((pi, x) in limits for x in st.handles())]
        ranges = _ranges(a, pi, h)
        if ranges is None:
            each = {"not worked out": "another amount is wanted as well, so no figure of this one settles it alone"}
        else:
            each = []
            for words, value in ranges:
                cases = [c if i != pi else None for i, c in a.system.cases.items()]
                cases = [c for c in cases if c is not None] + [_with(case, piece, h, value)]
                b = a.system.body.ask(a.question, a.system.pieces[0], cases, a.examined["across"])
                if b.outcome in (T.FOLLOWS, T.DENIAL_FOLLOWS):
                    each.append({"range": words, "question": q, "outcome": "yes" if b.outcome == T.FOLLOWS else "no",
                                 "holds": b.holds})
        unit = "day" if amount.unit == A.DATE else amount.unit
        out.append(form.finish({
            "form": "hole/1", "kind": "missing fact", "about": [amount.phrase],
            "in": [{"piece": piece.about, "version": None, "fingerprint": form.fingerprint(piece.to_data())}],
            "case": None if case is None else {"name": case.about, "fingerprint": form.fingerprint(case.to_data())},
            "blocks": [{"question": q, "stands": "open"}], "for_whom": "holder of the case", "owner": None,
            "position": [n], "thing": amount.phrase, "takes": "an amount", "values": [],
            "unit": None if amount.unit == A.DATE else unit,
            "needed_by": [{"piece": piece.about, "number": st.number, "text": st.say()} for st in used],
            "each_value": each, "may_be_unknown": True, "standing_wanted": ["source", "firmness"]}))
    return form.sort_holes(out)
