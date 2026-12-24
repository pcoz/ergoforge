# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Amounts, dates and the limits a piece sets on them.

A limit is a yes-or-no thing worked out from amounts: "the claim is over 5,000". One limit is decided by certified-maths,
whose core checks the evidence for every answer. Limits that share an amount are not independent: a claim over 10,000 is
over 5,000. The sets of limits that cannot fall together are found here, and each is believed only when the same core
accepts the evidence that no amounts bring it about.

certified-maths is read through a pin, and only when a piece has a limit. Nothing here guesses: what cannot be worked
out raises NotWorkedOut, and the question is then said to be not reached.
"""
import datetime
import itertools
import pathlib
import re
from fractions import Fraction

from . import terms as T

PIN = pathlib.Path(__file__).resolve().parent / "certified_maths_pin.json"
OVER, AT_LEAST, UNDER, AT_MOST, EQUAL = "more than", "at least", "less than", "at most", "equal to"
SIGNS = {OVER: ">", AT_LEAST: ">=", UNDER: "<", AT_MOST: "<=", EQUAL: "="}
SETS_TRIED = 20000          # the most sets of limits tried for one group; above it the question is not reached
LIMITS_TOGETHER = 12        # the most limits joined by shared amounts that are worked out together
DATE = "date"
_EPOCH = datetime.date(1, 1, 1).toordinal()
_LOADED = None


class NotWorkedOut(Exception):
    """The arithmetic could not be completed or its evidence was refused. Never read as an answer."""


def maths():
    """certified_maths at the pinned release, checked once in a process."""
    global _LOADED
    if _LOADED is None:
        from . import certified_maths_check_pin as check
        _LOADED = check.load(PIN)
        import certified_maths.certify      # noqa: F401  the checking core
        import certified_maths.servant_lp   # noqa: F401  the finder, which is not trusted
    return _LOADED


# ---------------------------------------------------------------- amounts and limits as a piece holds them

class Amount(T.Sealed):
    def __init__(self, handle, phrase, unit):
        self.handle, self.phrase, self.unit = handle, phrase, unit      # unit: a word, None for a plain number, or DATE

    def to_data(self):
        return {"handle": self.handle, "phrase": self.phrase, "unit": self.unit}


class Limit(T.Sealed):
    """left `how` right, each side a sum [(figure, amount handle or None, unit or None)]."""

    def __init__(self, left, how, right):
        self.left, self.how, self.right = tuple(left), how, tuple(right)

    def handles(self):
        return tuple(sorted({h for _, h, _ in self.left + self.right if h}))

    def to_data(self):
        return {"left": [[str(q), h, u] for q, h, u in self.left], "how": self.how,
                "right": [[str(q), h, u] for q, h, u in self.right]}


_TERM = re.compile(r"\s*([+-]?)\s*(?:([0-9][0-9,]*(?:\.[0-9]+)?)\s*(?:\*\s*\{([^{}]+)\}|([^\W\d_]+))?|\{([^{}]+)\})\s*")


def read_figure(text):
    """An exact figure: a whole number or a decimal, with commas between thousands allowed. Never a float."""
    if isinstance(text, bool) or isinstance(text, float):
        raise TypeError("Write the figure %r as text, such as \"%s\": a floating-point number may not be the figure "
                        "that was meant." % (text, text))
    if isinstance(text, (int, Fraction)):
        return Fraction(text)
    t = str(text).strip()
    if not re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?", t):
        raise ValueError("%r is not a figure this can read. Write a whole number or a decimal, such as 5,000 or 12.50." % t)
    return Fraction(t.replace(",", ""))


def read_side(text, find):
    """A sum such as "2 * {the monthly rent} + 50 pound". `find` gives the handle of an amount for its phrase."""
    if not isinstance(text, str):
        text = str(read_figure(text))
    pos, out = 0, []
    while pos < len(text):
        m = _TERM.match(text, pos)
        if not m or m.end() == pos or (out and not m.group(1)) or (not out and m.group(1) == "+"):
            raise ValueError("%r cannot be read as a sum of amounts and figures. An amount is written in braces, and may "
                             "be multiplied by a figure: \"2 * {the monthly rent} + 50 pound\"." % text)
        sign = -1 if m.group(1) == "-" else 1
        phrase = m.group(3) or m.group(5)
        q = read_figure(m.group(2)) if m.group(2) else Fraction(1)
        out.append((sign * q, find(phrase) if phrase else None, m.group(4)))
        pos = m.end()
    if not out:
        raise T.Incomplete("A side of the limit is empty.")
    return out


def read_date(text):
    if isinstance(text, datetime.date) and not isinstance(text, datetime.datetime):
        return Fraction(text.toordinal() - _EPOCH)
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text.strip()):
        raise ValueError("Write the date %r as year, month and day, such as 2024-03-01." % (text,))
    try:
        return Fraction(datetime.date.fromisoformat(text.strip()).toordinal() - _EPOCH)
    except ValueError:
        raise ValueError("There is no such date as %s." % text.strip())


def show_date(q):
    return datetime.date.fromordinal(int(q) + _EPOCH).isoformat()


def show_figure(q):
    """The figure in words a person reads: exact, with commas, as a decimal where it ends and a fraction where not."""
    d, two, five = q.denominator, 0, 0
    while d % 2 == 0:
        d, two = d // 2, two + 1
    while d % 5 == 0:
        d, five = d // 5, five + 1
    if d != 1:
        return "%d/%d" % (q.numerator, q.denominator)
    places = max(two, five)
    n = abs(q.numerator) * 10 ** places // q.denominator
    whole, part = divmod(n, 10 ** places)
    return ("-" if q < 0 else "") + format(whole, ",") + (".%0*d" % (places, part) if places else "")


_CALENDAR = {"month", "months", "year", "years"}


def factor(unit, into):
    """How many of `into` one `unit` is, worked out by the package. Raises ValueError where they are unlike."""
    if unit == into:
        return Fraction(1)
    if unit is None or into is None:
        raise ValueError("One amount has the unit %s and the other has none, so they cannot be set against each other."
                         % (unit or into))
    r = maths().evaluate("x", {"x": "1 %s" % unit}, unit=into)
    if r.known != "exactly":
        raise ValueError("An amount in %s cannot be set against one in %s." % (unit, into))
    return Fraction(r.answer)


def row(limit, units):
    """The limit as one sum over its amounts, each in its own declared unit: ({handle: figure}, figure) compared with 0.

    Raises ValueError, in a sentence, where the units do not agree."""
    terms = [(q, h, u) for q, h, u in limit.left] + [(-q, h, u) for q, h, u in limit.right]
    for _, _, u in terms:
        if u and u.lower() in _CALENDAR:
            raise ValueError("A limit in %s is not worked out here, because their length depends on the calendar. Say "
                             "how many days are meant." % u)
    dates = sum((q for q, h, _ in terms if h and units[h] == DATE), Fraction(0))
    has_dates = any(h and units[h] == DATE for _, h, _ in terms)
    if has_dates:
        if dates != 0:
            raise ValueError("Dates can only be subtracted one from another, which gives the days between them.")
        for _, h, u in terms:
            if (h and units[h] not in (DATE, "day", "days")) or (not h and u not in (None, "day", "days")):
                raise ValueError("The time between two dates is in days, and can only be set against days.")
        for q, h, u in terms:
            if not h and u is None and q != 0:
                raise ValueError("Say that the figure is in days.")
    base, coef, const = None, {}, Fraction(0)
    for q, h, u in terms:
        unit = ("day" if units[h] in (DATE, "days") else units[h]) if h else ("day" if u == "days" else u)
        if not h and q == 0:
            continue
        if base is None:
            base = (unit,)
        k = q * factor(unit, base[0])
        if h:
            coef[h] = coef.get(h, Fraction(0)) + k
        else:
            const += k
    return {h: k for h, k in coef.items() if k != 0}, const


# ---------------------------------------------------------------- whether some amounts bring a set of limits about

def possible(rows):
    """Whether some figures meet every row ({name: figure}, figure, "<=" | "<" | "="), each read as: sum (op) 0.

    A yes is believed on figures that meet every row when they are put in. A no is believed on evidence the package's
    core accepts. Anything else raises NotWorkedOut."""
    rows = [(c, k, op) for c, k, op in rows]
    for c, k, op in rows:
        if not c and not (k <= 0 if op == "<=" else k < 0 if op == "<" else k == 0):
            return False
    rows = [r for r in rows if r[0]]
    if not rows:
        return True
    maths()
    from certified_maths import certify, servant_lp
    names = sorted({n for c, _, _ in rows for n in c})
    strict = any(op == "<" for _, _, op in rows)
    A, b = [], []
    for c, k, op in rows:
        line = [c.get(n, Fraction(0)) for n in names]
        A.append(line + ([Fraction(1 if op == "<" else 0)] if strict else []))
        b.append(-k)
        if op == "=":
            A.append([-x for x in line] + ([Fraction(0)] if strict else []))
            b.append(k)
    goal = [Fraction(0)] * len(names)
    if strict:                                  # the margin by which every "less than" is met, held to at most 1
        A.append([Fraction(0)] * len(names) + [Fraction(1)])
        b.append(Fraction(1))
        goal = goal + [Fraction(1)]
    got = servant_lp.solve([list(r) for r in A], list(b), list(goal))

    def accepted(v):
        return isinstance(v, dict) and v.get("verdict") == "accepted" and v.get("standing") == "EXACT"
    if got[0] == "infeasible":
        if accepted(certify.check_farkas(A, b, got[1])):
            return False
        raise NotWorkedOut("the evidence that some limits cannot be met together was refused")
    if got[0] != "optimal":
        raise NotWorkedOut("the limits could not be worked out together")
    point, dual = got[1], got[2]
    if strict and point[-1] <= 0:
        if accepted(certify.check_lp_optimum(A, b, goal, point, dual)):
            return False
        raise NotWorkedOut("the evidence that some limits cannot be met together was refused")
    at = dict(zip(names, point))
    for c, k, op in rows:
        v = sum((q * at[n] for n, q in c.items()), k)
        if not (v <= 0 if op == "<=" else v < 0 if op == "<" else v == 0):
            raise NotWorkedOut("the figures offered do not meet the limits")
    return True


_SETTLED = {}


def settle(rows):
    """Whether some figures meet every row, as `possible` says, with an exact step on fractions first.

    Every row on one amount is folded into that amount's bounds, and every amount fixed to one figure is put into the
    other rows, until nothing changes. Bounds on one amount that cross are a no, seen by arithmetic as a row with no
    amounts is; where no row on two or more amounts is left, the bounds met are a yes. Anything else goes to `possible`
    with the rows as reduced, which is the same set of figures."""
    key = tuple(sorted((tuple(sorted(c.items())), k, op) for c, k, op in rows))
    if key in _SETTLED:
        return _SETTLED[key]
    low, high, fixed, many = {}, {}, {}, []           # low/high: name -> (figure, strict)
    work = [(dict(c), k, op) for c, k, op in rows]
    answer = None
    while answer is None:
        changed = False
        rest = []
        for c, k, op in work:
            c = {n: q for n, q in c.items() if q != 0}
            if any(n in fixed for n in c):
                k = k + sum((q * fixed[n] for n, q in c.items() if n in fixed), Fraction(0))
                c = {n: q for n, q in c.items() if n not in fixed}
            if not c:
                if not (k <= 0 if op == "<=" else k < 0 if op == "<" else k == 0):
                    answer = False
                    break
                continue
            if len(c) > 1:
                rest.append((c, k, op))
                continue
            (n, q), = c.items()
            at = -k / q                                   # q * x + k (op) 0
            strict = op == "<"
            if op == "=" or q > 0:
                if n not in high or at < high[n][0] or (at == high[n][0] and strict and not high[n][1]):
                    high[n] = (at, strict)
            if op == "=" or q < 0:
                if n not in low or at > low[n][0] or (at == low[n][0] and strict and not low[n][1]):
                    low[n] = (at, strict)
        if answer is not None:
            break
        for n in set(low) & set(high):
            (lo, ls), (hi, hs) = low[n], high[n]
            if lo > hi or (lo == hi and (ls or hs)):
                answer = False
                break
            if lo == hi and n not in fixed:
                fixed[n] = lo
                changed = True
        if answer is not None:
            break
        work = rest
        if not changed:
            many = rest
            answer = True if not many else None
            break
    if answer is None:
        names = {n for c, _, _ in many for n in c}
        bounds = [({n: Fraction(1)}, -high[n][0], "<" if high[n][1] else "<=")
                  for n in sorted(names & set(high))]
        bounds += [({n: Fraction(-1)}, low[n][0], "<" if low[n][1] else "<=") for n in sorted(names & set(low))]
        answer = possible(many + bounds)
    if len(_SETTLED) > 100000:                    # kept for the questions of one run, not for ever
        _SETTLED.clear()
    _SETTLED[key] = answer
    return answer


def _neg(c, k):
    return {n: -q for n, q in c.items()}, -k


def _ways(how, r):
    """For a limit and whether it is so: the row that says it, or for "not equal" the two that share it."""
    c, k = r
    n = _neg(c, k)
    return {OVER: ((n + ("<",)), (c, k, "<=")), AT_LEAST: ((n + ("<=",)), (c, k, "<")),
            UNDER: ((c, k, "<"), (n + ("<=",))), AT_MOST: ((c, k, "<="), (n + ("<",))),
            EQUAL: ((c, k, "="), None)}[how]


_CORES = {}


def cannot_together(limits, known):
    """The smallest sets of {(limit, so or not)} that no amounts bring about.

    `limits`: {name: (how, (coefficients, figure))}. `known`: rows that hold whatever the limits do. Every such set is
    found. With d amounts at large, a smallest set of ranges that do not meet has at most d + 1 members (Helly), and
    one that holds a "not equal" is two such sets joined, one for each side of it."""
    key = (tuple(sorted((n, how, tuple(sorted(c.items())), k) for n, (how, (c, k)) in limits.items())),
           tuple(sorted((tuple(sorted(c.items())), k, op) for c, k, op in known)))
    if key in _CORES:
        return _CORES[key]
    if len(limits) > LIMITS_TOGETHER and len({a for _, (c, _) in limits.values() for a in c}) > 1:
        raise NotWorkedOut("%d limits share amounts, and at most %d are worked out together" % (
            len(limits), LIMITS_TOGETHER))
    items, apart = {}, []
    for n, (how, r) in limits.items():
        so, not_so = _ways(how, r)
        items[(n, True)] = so
        if not_so is not None:
            items[(n, False)] = not_so
        else:
            c, k = r
            items[(n, "above")], items[(n, "below")] = _neg(c, k) + ("<",), (c, k, "<")
            apart.append(n)
    d = len({a for _, (c, _) in limits.values() for a in c})
    names, found, tried = sorted(items, key=repr), [], 0
    for size in range(1, min(d + 1, len(limits)) + 1):
        for s in itertools.combinations(names, size):
            if len({n for n, _ in s}) < size or any(f <= set(s) for f in found):
                continue
            tried += 1
            if tried > SETS_TRIED:
                raise NotWorkedOut("too many ways the limits could fall together")
            if not possible(list(known) + [items[x] for x in s]):
                found.append(frozenset(s))
    real = {f for f in found if all(v in (True, False) for _, v in f)}
    for n in apart:
        sides = [[f - {(n, side)} for f in found if (n, side) in f and all(v in (True, False) for m, v in f if m != n)]
                 for side in ("above", "below")]
        for a in sides[0]:
            for b in sides[1]:
                u = a | b | {(n, False)}
                if len({m for m, _ in u}) == len(u):
                    real.add(u)
    out = sorted((s for s in real if not any(o < s for o in real)), key=lambda s: (len(s), sorted(s, key=repr)))
    _CORES[key] = out
    return out


# ---------------------------------------------------------------- what a case's amounts make of a piece's limits

def decide(r, how, given):
    """True, False or None (not known) for one limit, by certified-maths. `given`: {amount: (low, high)}."""
    c, k = r
    if any(h not in given for h in c):
        return None
    names = {h: "a%d" % i for i, h in enumerate(sorted(c), 1)}

    def fig(q):
        return "%d" % q.numerator if q.denominator == 1 else "%d/%d" % (q.numerator, q.denominator)
    left = " + ".join("(%s)*%s" % (fig(q), names[h]) for h, q in sorted(c.items())) or "0"
    values = {names[h]: (fig(given[h][0]) if given[h][0] == given[h][1] else (fig(given[h][0]), fig(given[h][1])))
              for h in c}
    got = maths().compare(left, SIGNS[how], "(%s)" % fig(-k), values)
    if got.known == "exactly" and isinstance(got.answer, bool):
        return got.answer
    if got.known == "not known":
        return None
    raise NotWorkedOut("a limit could not be worked out from the amounts given (%s)" % got.why)


def _bring_about(core, limits, given):
    """Whether some amounts, within `given`, bring every (limit, so or not) of `core` about."""
    known = []
    for h, (lo, hi) in given.items():
        if lo == hi:
            known.append(({h: Fraction(1)}, -lo, "="))
        else:
            known += [({h: Fraction(1)}, -hi, "<="), ({h: Fraction(-1)}, lo, "<=")]
    ways = []
    for n, v in core:
        how, r = limits[n]
        w = _ways(how, r)[0 if v else 1]
        ways.append([w] if w is not None else [_neg(*r) + ("<",), r + ("<",)])
    return any(possible(known + list(x)) for x in itertools.product(*ways))


def work_out(limits, given):
    """(what is decided, the sets that cannot fall together, the groups not worked out).

    `limits`: {thing: (how, row)}. Decided: {thing: (True or False, the amounts used)}. Sets: [(set, amounts used)],
    those with no amount used holding in every case. Not worked out: [(things, why)]."""
    maths()             # a piece with limits is answered only where the pin holds, whether or not anything is worked out
    decided, sets, not_done = {}, [], []
    for n, (how, r) in limits.items():
        v = decide(r, how, given)
        if v is not None:
            decided[n] = (v, tuple(sorted(r[0])))
    for scope in ("every case", "this case"):
        inside = {} if scope == "every case" else given
        if scope == "this case" and not given:
            break
        left = {n: x for n, x in limits.items() if scope == "every case" or n not in decided}
        fixed = {h: v[0] for h, v in inside.items() if v[0] == v[1]}
        rows = {}
        for n, (how, (c, k)) in left.items():
            rows[n] = (how, ({h: q for h, q in c.items() if h not in fixed},
                             k + sum((q * fixed[h] for h, q in c.items() if h in fixed), Fraction(0))))
        todo = sorted(rows)
        while todo:                             # limits joined by shared amounts
            group, amounts = [todo.pop(0)], set()
            grew = True
            while grew:
                grew = False
                amounts |= {h for n in group for h in rows[n][1][0]}
                for n in list(todo):
                    if amounts & set(rows[n][1][0]):
                        group.append(n)
                        todo.remove(n)
                        grew = True
            if len(group) < 2:
                continue
            known = []
            for h in sorted(amounts & set(inside)):
                lo, hi = inside[h]
                known += [({h: Fraction(1)}, -hi, "<="), ({h: Fraction(-1)}, lo, "<=")]
            try:
                for core in cannot_together({n: rows[n] for n in group}, known):
                    used = {h for n, _ in core for h in limits[n][1][0] if h in inside}
                    for h in sorted(used):
                        if not _bring_about(core, limits, {x: inside[x] for x in used - {h}}):
                            used = used - {h}
                    if (core, ()) not in sets:
                        sets.append((core, tuple(sorted(used))))
            except NotWorkedOut as e:
                not_done.append((frozenset(group), str(e)))
    return decided, sets, not_done


# ---------------------------------------------------------------- limits worked out with equalities among the amounts

class _Classes:
    """The amounts joined to one another by equalities, as classes."""

    def __init__(self, equalities):
        self.up = {}
        for c, _ in equalities.values():
            names = sorted(c)
            for n in names[1:]:
                self.join(names[0], n)

    def top(self, n):
        while self.up.get(n, n) != n:
            n = self.up[n]
        return n

    def join(self, a, b):
        a, b = self.top(a), self.top(b)
        if a != b:
            self.up[max(a, b)] = min(a, b)


def _fact_rows(lo, hi, h):
    if lo == hi:
        return [({h: Fraction(1)}, -lo, "=")]
    return [({h: Fraction(1)}, -hi, "<="), ({h: Fraction(-1)}, lo, "<=")]


GROUND_SETS_TRIED = 2000    # the most sets of grounds tried for one outcome: under two seconds on a laptop


def work_out_linked(limits, equalities, facts, order, firm=None, every_clash=None):
    """(decided, sets, groups not worked out, clashes) for limits on amounts that equalities join.

    `limits`: {thing: (how, row)} over the amounts as named, none replaced. `equalities`: {key: (coefficients, figure)},
    each a sum equal to 0, that hold in every case (a definition: the amount less what it is worked out from). `facts`:
    {amount: (low, high)}, the ranges the case gives. `order`: every ground, ("fact", amount) or ("equality", key), the
    most preferred first, which settles a choice between sets of grounds alike in every other way. `firm`: {ground: how
    firmly it is held, a larger number firmer}.

    Every equality and every range is held at once: a limit is decided where one way of it is impossible with them all.
    Decided: {thing: (True or False, grounds)}; sets: [(set, grounds)]. The grounds of each are a set it needs, chosen as
    `smallest` says, and in `order`'s order.

    Clashes: [(grounds, amounts, complete)], with the amounts joined to them: for each group of amounts joined by
    equalities whose ranges and equalities cannot all hold, every smallest set of its grounds that cannot hold together.
`every_clash(grounds, cannot)`, where given, finds them: it returns (the sets, whether every one was
    found), and `complete` is that flag. Where it finds none before it stops, the one set `smallest` chooses is given,
    not complete. Without it, the one set `smallest` chooses is given, as complete."""
    maths()
    classes = _Classes(equalities)
    rows = {("fact", h): _fact_rows(lo, hi, h) for h, (lo, hi) in facts.items()}
    rows.update({("equality", e): [(c, k, "=")] for e, (c, k) in equalities.items()})
    rank = {g: i for i, g in enumerate(order)}

    def joined(names):
        tops = {classes.top(n) for n in names}
        return [g for g in order if g in rows and any(classes.top(n) in tops for n in _amounts_of(g))]

    def _amounts_of(g):
        return [h for c, _, _ in rows[g] for h in c]

    def together(gs):
        return [r for g in gs for r in rows[g]]

    firm = firm or {}

    def smallest(gs, holds):
        """A set of the grounds `gs` that `holds` needs: held as firmly as any set that holds; of those, the fewest; of
        those, the first in `order`. Where more than GROUND_SETS_TRIED sets would be tried, the set kept is the one
        found by setting aside each ground not needed, the least preferred first."""
        gs = sorted(gs, key=rank.get)
        levels = sorted({firm.get(g, 0) for g in gs}, reverse=True)
        pool = gs
        for level in levels:                # the firmest level at which the grounds held at least so firmly hold
            pool = [g for g in gs if firm.get(g, 0) >= level]
            if holds(together(pool)):
                break
        kept = list(pool)
        for g in reversed(pool):            # the least preferred set aside first
            trial = [x for x in kept if x != g]
            if holds(together(trial)):
                kept = trial
        tried = 0
        for size in range(len(kept)):
            for trial in itertools.combinations(pool, size):
                tried += 1
                if tried > GROUND_SETS_TRIED:
                    return tuple(kept)
                if holds(together(trial)):
                    return tuple(trial)
        return tuple(kept)

    # the ranges and equalities that cannot all hold
    clashes, clashing = [], set()
    tops_with_facts = sorted({classes.top(h) for h in facts})
    for t in tops_with_facts:
        gs = joined([t])
        if not settle(together(gs)):
            names = sorted({n for n in set(_all_names(equalities, facts)) if classes.top(n) == t})
            every, complete = ([], False) if every_clash is None else every_clash(
                list(gs), lambda sub: not settle(together(sub)))
            if not every:
                every = [smallest(gs, lambda rs: not settle(rs))]
                complete = every_clash is None
            for got in sorted((tuple(sorted(s, key=rank.get)) for s in every),
                              key=lambda s: (len(s), [rank[g] for g in s])):
                clashes.append((got, tuple(names), complete))
            clashing.add(t)

    def clashes_with(c):
        return any(classes.top(n) in clashing for n in c)

    decided, sets, not_done = {}, [], []
    for n, (how, r) in limits.items():
        c, k = r
        if clashes_with(c):
            continue
        gs = joined(c)
        so, not_so = _ways(how, r)
        nots = [not_so] if not_so is not None else [_neg(c, k) + ("<",), (c, k, "<")]
        base = together(gs)
        can_be = settle(base + [so])
        can_not = any(settle(base + [w]) for w in nots)
        if can_be and not can_not:
            decided[n] = (True, smallest(gs, lambda rs: not any(settle(rs + [w]) for w in nots)))
        elif can_not and not can_be:
            decided[n] = (False, smallest(gs, lambda rs, so=so: not settle(rs + [so])))
    fixed = {h: lo for h, (lo, hi) in facts.items() if lo == hi}
    for scope in ("every case", "this case"):
        if scope == "this case" and not facts:
            break
        # a limit the case decides is entailed by its amounts, and whatever a set for every case says of the other
        # limits, given it, is entailed too and found among the limits left with the case's amounts
        left = {n: x for n, x in limits.items() if not clashes_with(x[1][0]) and n not in decided}
        put = fixed if scope == "this case" else {}

        def reduced(c, k):
            return ({h: q for h, q in c.items() if h not in put},
                    k + sum((q * put[h] for h, q in c.items() if h in put), Fraction(0)))
        mine_all = {n: (left[n][0], reduced(*left[n][1])) for n in left}
        ranged = {h for h in facts if h not in put} if scope == "this case" else set()
        live = {}
        for e, (c, k) in equalities.items():
            if not clashes_with(c):
                rc, rk = reduced(c, k)
                if rc:
                    live[e] = (rc, rk)
        while True:             # a definition with an amount found nowhere else puts no condition on the rest
            count = {}
            for rc, _ in list(live.values()) + [r for _, r in mine_all.values()]:
                for h in rc:
                    count[h] = count.get(h, 0) + 1
            drop = [e for e, (rc, _) in live.items() if any(count[h] == 1 and h not in ranged for h in rc)]
            if not drop:
                break
            for e in drop:
                del live[e]
        local = _Classes(live)
        todo = sorted(n for n in left if mine_all[n][1][0])
        while todo:                             # limits joined by shared amounts, or through definitions left
            group = [todo.pop(0)]
            tops = {local.top(h) for h in mine_all[group[0]][1][0]}
            grew = True
            while grew:
                grew = False
                for n in list(todo):
                    if tops & {local.top(h) for h in mine_all[n][1][0]}:
                        group.append(n)
                        todo.remove(n)
                        tops |= {local.top(h) for h in mine_all[n][1][0]}
                        grew = True
            if len(group) < 2:
                continue
            gs = [g for g in joined([h for n in group for h in left[n][1][0]])
                  if scope == "this case" or g[0] == "equality"]
            known = [(rc, rk, "=") for e, (rc, rk) in sorted(live.items()) if any(local.top(h) in tops for h in rc)]
            for h in sorted(ranged):
                if local.top(h) in tops:
                    known += rows[("fact", h)]
            mine = {n: mine_all[n] for n in group}
            try:
                for core in cannot_together(mine, known):
                    if any(s == core for s, _ in sets):
                        continue
                    ways = []
                    for n, v in core:
                        how, r = limits[n]
                        w = _ways(how, r)[0 if v else 1]
                        ways.append([w] if w is not None else [_neg(*r) + ("<",), r + ("<",)])

                    def never(rs, ways=ways):
                        return not any(settle(rs + list(x)) for x in itertools.product(*ways))
                    sets.append((core, smallest(gs, never)))
            except NotWorkedOut as e:
                not_done.append((frozenset(group), str(e)))
    return decided, sets, not_done, clashes


def _all_names(equalities, facts):
    return {h for c, _ in equalities.values() for h in c} | set(facts)
