# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The stored form: a plain text file a person can read, one statement to a short block.

Texts are written in double quotes (with the usual backslash escapes); things are written by their short handle,
with "not" before a denial and `= "value"` for a value of a thing with a named list. Reading what was written
gives back the same object in every field.

Form 3 gives a piece its identifier and revision, a case and a joint the identifier and revision of each
piece they belong to, and a case the wording of the thing each fact is about. A file of an earlier form is refused,
with the way across in the sentence; it is read only where the caller says so (`earlier=True`).
"""
import json
from fractions import Fraction

from . import amounts
from . import terms as T
from .model import (GivenAmount, Lit, Piece, Statement, NotUnderstood, Thing, Source, Case, Particular, Unfitting, Joint,
                    Correspondence, digest, norm_phrase, piece_words, revision_words)

PIECE_HEAD = "ergoforge piece, stored form 3"
CASE_HEAD = "ergoforge case, stored form 3"
JOINT_HEAD = "ergoforge joint, stored form 3"
# Form 1 read "goes with" both ways; form 2 reads it one way. A form-1 piece is read
# only if it holds no "goes with" statement, since its meaning would otherwise change silently. Forms 1 and 2 give no
# identifier and are read only with earlier=True.
EARLIER_HEADS = {}
for _n in (1, 2):
    for _kind, _head_now in (("piece", PIECE_HEAD), ("case", CASE_HEAD), ("joint", JOINT_HEAD)):
        EARLIER_HEADS["ergoforge %s, stored form %d" % (_kind, _n)] = (_head_now, _n)
UNCONFIRMED = "unconfirmed"


class OldForm(T.EarlierForm):
    """A stored piece of the first form whose meaning would change if it were read as the second."""


def _form(lines, want):
    """The number of the form a file is in: 3, or 2 or 1 for an earlier form. Anything else is refused."""
    first = lines[0].strip() if lines else ""
    if first == want:
        return 3
    if first in EARLIER_HEADS and EARLIER_HEADS[first][0] == want:
        return EARLIER_HEADS[first][1]
    raise ValueError("Not a stored %s." % want.split()[1].rstrip(","))


def _earlier(kind, form):
    if kind == "piece":
        return T.EarlierForm(
            "This piece is stored in an earlier form (form %d), which gives it no identifier, so its cases and joints "
            "cannot be checked against it. Read it with Piece.read(path, earlier=True), which gives it a new "
            "identifier, and save it again at once; then read its cases with Case.read(path, piece, earlier=True) and "
            "its joints with Joint.read(path, piece_a, piece_b, earlier=True), and save them again." % form)
    if kind == "case":
        return T.EarlierForm(
            "This case is stored in an earlier form (form %d), which names its piece only by what it is about and who "
            "gives it, so it cannot be checked against the piece it was saved for. If it was saved for this piece, "
            "read it with Case.read(path, piece, earlier=True) and save it again." % form)
    return T.EarlierForm(
        "This joint is stored in an earlier form (form %d), which names its pieces only by what they are about and "
        "who gives them, so it cannot be checked against the pieces it was saved for. If it was saved for these "
        "pieces, read it with Joint.read(path, piece_a, piece_b, earlier=True) and save it again." % form)


def _revision_r(val):
    val = val.strip()
    return None if val == UNCONFIRMED else val


def q(s):
    return json.dumps(s, ensure_ascii=False)


def _texts(s):
    """Read one or more quoted texts separated by spaces."""
    dec = json.JSONDecoder()
    out, i = [], 0
    s = s.strip()
    while i < len(s):
        while i < len(s) and s[i] == " ":
            i += 1
        if i >= len(s):
            break
        v, j = dec.raw_decode(s, i)
        out.append(v)
        i = j
    return out


def _text(s):
    t = _texts(s)
    if len(t) != 1:
        raise ValueError("Expected one quoted text: %r" % s)
    return t[0]


def _lead(s):
    """The first quoted text of s, and what follows it."""
    s = s.strip()
    v, i = json.JSONDecoder().raw_decode(s, 0)
    return v, s[i:]


def _two(val):
    a, rest = _lead(val)
    if not rest.startswith(" by "):
        raise ValueError("Expected: \"...\" by \"...\"")
    return a, _text(rest[4:])


def lit_w(lit, valued):
    s = ("" if lit.pos else "not ") + lit.h
    if valued:
        s += " = " + q(lit.v)
    return s


def lit_r(s):
    s = s.strip()
    pos = True
    if s.startswith("not "):
        pos, s = False, s[4:].strip()
    if " = " in s:
        h, v = s.split(" = ", 1)
        return Lit(h.strip(), _text(v), pos)
    return Lit(s, True, pos)


def _lits_w(piece, lits):
    return ", ".join(lit_w(l, bool(piece.thing_of(l.h).values)) for l in lits)


def _split_lits(s):
    # a list of literals separated by ", " outside quotes
    parts, cur, inq, esc = [], "", False, False
    for ch in s:
        if inq:
            cur += ch
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                inq = False
            continue
        if ch == '"':
            inq = True
            cur += ch
        elif ch == ",":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return [lit_r(p) for p in parts if p.strip()]




# ---------------------------------------------------------------- pieces

def write_piece(p):
    o = [PIECE_HEAD, "identifier: " + p.identifier, "revision: " + (p.revision or UNCONFIRMED),
         "about: " + q(p.about), "by: " + q(p.by)]
    o.append("confirmed by: " + (q(p.confirmed_by) if p.confirmed_by is not None else "nobody yet"))
    for t in p.leaving_out:
        o.append("leaves out: " + q(t))
    for t in p.complete_texts:
        o.append("complete: " + q(t))
    for s in p.sources:
        o.append("source %s: %s" % (s.key, q(s.phrase)))
    for a in getattr(p, "amounts", []):
        o.append("amount %s: %s" % (a.handle, json.dumps({"phrase": a.phrase, "unit": a.unit}, ensure_ascii=False)))
    for d in getattr(p, "definitions", []):         # amounts worked out from others; absent in a piece without any
        data = d.to_data()
        o.append("definition %d: %s" % (data.pop("number"), json.dumps(data, ensure_ascii=False)))
    for t in p.things:
        line = "thing %s: %s" % (t.handle, q(t.phrase))
        if t.values:
            line += " values " + " ".join(q(v) for v in t.values)
        o.append(line)
        for a in t.also:
            o.append("  also called: " + q(a))
        for ph, v in getattr(t, "value_also", []):
            o.append("  called, for the value %s: %s" % (q(v), q(ph)))
        np = getattr(t, "not_phrase", None)          # absent where nothing was said of it
        if np:
            o.append("  not so said as: " + q(np))
        elif np == "":
            o.append("  not so said plainly")
        if getattr(t, "limit", None) is not None:
            o.append("  worked out: " + json.dumps(t.limit.to_data(), ensure_ascii=False))
    for s in p.statements:
        o.append("")
        o.append("statement %d: %s" % (s.number, s.kind))
        if s.kind in T.LIT_SIDED:
            o.append("  this: " + _lits_w(p, s.this))
            o.append("  that: " + _lits_w(p, s.that))
        elif s.kind in T.MANY_SIDED:
            o.append("  among: " + _lits_w(p, s.among))
        else:
            o.append("  this text: " + q(s.this))
            o.append("  that text: " + q(s.that))
        o.append("  holds: " + s.holds)
        own = tuple(getattr(s, "exception_own", ()) or ()) or ((None, None),) * len(s.exceptions)
        for (e, u), (oh, of) in zip(s.exceptions, own):
            o.append("  except when: %s; if unknown: %s%s%s" % (_lits_w(p, [e]), u, "; holds: " + oh if oh else "",
                                                                 "; held: " + of if of else ""))
        o.append("  on: " + ", ".join(s.on))
        o.append("  held: " + s.held)
        if s.said is not None:
            o.append("  said: " + q(s.said))
        o.append("  confirmed: " + ("yes" if s.confirmed else "no"))
    if p.not_understood_items:
        o.append("")
    for n in p.not_understood_items:
        line = "not understood %d: %s" % (n.number, q(n.text))
        if n.about is not None:
            line += " about statement %d" % n.about
        o.append(line)
    if p.shown_at_confirmation:
        o.append("")
    for t in p.shown_at_confirmation:
        o.append("shown at confirmation: " + q(t))
    return "\n".join(o) + "\n"


def read_limit(text):
    d = json.loads(text)

    def side(xs):
        return [(Fraction(q), h, u) for q, h, u in xs]
    return amounts.Limit(side(d["left"]), d["how"], side(d["right"]))


def read_piece(text, earlier=False):
    lines = text.split("\n")
    form = _form(lines, PIECE_HEAD)
    if form < 3 and not earlier:
        raise _earlier("piece", form)
    identifier, stated = None, None
    p = Piece("?", "?")
    leaving, complete, sources, amts, defs, things, statements, nus, shown = [], [], [], [], [], [], [], [], []
    cur = None
    last_thing = None
    for raw in lines[1:]:
        if not raw.strip():
            continue
        if raw.startswith("  "):
            key, _, val = raw.strip().partition(": ")
            if cur is None:
                if key == "also called" and last_thing is not None:
                    last_thing.also = last_thing.also + (_text(val),)
                    continue
                if raw.strip().startswith("called, for the value ") and last_thing is not None:
                    v, rest = _lead(raw.strip()[len("called, for the value "):])
                    last_thing.value_also = last_thing.value_also + ((_text(rest.lstrip(":").strip()), v),)
                    continue
                if key == "worked out" and last_thing is not None:
                    last_thing.limit = read_limit(val)
                    continue
                if key == "not so said as" and last_thing is not None:
                    last_thing.not_phrase = _text(val)
                    continue
                if raw.strip() == "not so said plainly" and last_thing is not None:
                    last_thing.not_phrase = ""
                    continue
                raise ValueError("Unexpected line: %r" % raw)
            if key == "this":
                cur.this = tuple(_split_lits(val))
            elif key == "that":
                cur.that = tuple(_split_lits(val))
            elif key == "among":
                cur.among = tuple(_split_lits(val))
            elif key == "this text":
                cur.this = _text(val)
            elif key == "that text":
                cur.that = _text(val)
            elif key == "holds":
                cur.holds = val.strip()
            elif key == "except when":
                ltxt, _, u = val.rpartition("; if unknown: ")
                of = oh = None
                if "; held: " in u:
                    u, _, of = u.partition("; held: ")
                if "; holds: " in u:
                    u, _, oh = u.partition("; holds: ")
                prev = tuple(getattr(cur, "exception_own", ()) or ()) or ((None, None),) * len(cur.exceptions)
                cur.exceptions = cur.exceptions + ((_split_lits(ltxt)[0], u.strip()),)
                own = prev + ((oh.strip() if oh else None, of.strip() if of else None),)
                cur.exception_own = own if any(a or b for a, b in own) else ()
            elif key == "on":
                cur.on = tuple(x.strip() for x in val.split(",") if x.strip())
            elif key == "held":
                cur.held = val.strip()
            elif key == "said":
                cur.said = _text(val)
            elif key == "confirmed":
                cur.confirmed = val.strip() == "yes"
            else:
                raise ValueError("Unknown part of a statement: %r" % key)
            continue
        cur = None
        key, _, val = raw.partition(": ")
        if key == "identifier":                 # read in form 3; in an earlier form read with earlier=True, set aside
            identifier = val.strip()
        elif key == "revision":
            stated = _revision_r(val)
        elif key == "about":
            p.about = _text(val)
        elif key == "by":
            p.by = _text(val)
        elif key == "confirmed by":
            p.confirmed_by = None if val.strip() == "nobody yet" else _text(val)
        elif key == "leaves out":
            leaving.append(_text(val))
        elif key == "complete":
            complete.append(_text(val))
        elif key.startswith("source "):
            sources.append(Source(key[len("source "):], _text(val)))
        elif key.startswith("amount "):
            d = json.loads(val)
            amts.append(amounts.Amount(key[len("amount "):], d["phrase"], d["unit"]))
        elif key.startswith("definition "):
            from .definitions import Definition
            d = json.loads(val)
            x = Definition(p, int(key[len("definition "):]))
            x.handle = d["amount"]
            x.terms = tuple((Fraction(q), h, u) for q, h, u in d["as"])
            x.on, x.held, x.said, x.confirmed = tuple(d["on"]), d["held"], d["said"], d["confirmed"]
            defs.append(x)
            p._last_number = max(getattr(p, "_last_number", 0), x.number)
        elif key.startswith("thing "):
            h = key[len("thing "):]
            ph, rest = _lead(val)
            if rest.startswith(" values "):
                t = Thing(h, ph, _texts(rest[len(" values "):]))
            elif rest.strip():
                raise ValueError("Unknown line: %r" % raw)
            else:
                t = Thing(h, ph)
            things.append(t)
            last_thing = t
        elif key.startswith("statement "):
            s = Statement(p, int(key[len("statement "):]))
            s.kind = val.strip()
            statements.append(s)
            cur = s
        elif key.startswith("not understood "):
            num = int(key[len("not understood "):])
            txt, rest = _lead(val)
            if rest.startswith(" about statement "):
                nus.append(NotUnderstood(num, txt, int(rest[len(" about statement "):])))
            else:
                nus.append(NotUnderstood(num, txt))
        elif key == "shown at confirmation":
            shown.append(_text(val))
        else:
            raise ValueError("Unknown line: %r" % raw)
    p.leaving_out, p.complete_texts, p.sources, p.amounts = tuple(leaving), tuple(complete), tuple(sources), tuple(amts)
    p.definitions, p.things, p.statements = tuple(defs), tuple(things), tuple(statements)
    p.not_understood_items, p.shown_at_confirmation = tuple(nus), tuple(shown)
    if form == 1 and any(s.kind == T.GOES_WITH for s in p.statements):
        raise OldForm("This piece was stored in the first form, where \"goes with\" was read both ways. It is now "
                      "read one way, so statements %s would change their meaning. Each needs to be said again, with "
                      "the other direction asked separately." % ", ".join(str(s.number) for s in p.statements
                                                                          if s.kind == T.GOES_WITH))
    if form == 3:
        if not identifier:
            raise ValueError("This stored piece gives no identifier.")
        p.identifier = identifier
        if (stated is None) != (p.confirmed_by is None):
            raise ValueError("This stored piece says it is %s, and %s." % (
                "confirmed" if stated else "unconfirmed",
                "names nobody who confirmed it" if stated else "names who confirmed it"))
    if p.confirmed_by is not None:
        held = digest(p.to_data())
        if form == 3 and held != stated:
            raise ValueError(
                "This stored piece states revision %s, but what it holds is revision %s: it has been changed since it "
                "was confirmed. Read the file as it was saved, or amend the piece and confirm it again." % (stated, held))
        p._revision = held
        p._seal()
    return p


# ---------------------------------------------------------------- cases

def _piece_lines(prefix, p):
    return ["%s: %s by %s" % (prefix, q(p.about), q(p.by)), "%s identifier: %s" % (prefix, p.identifier),
            "%s revision: %s" % (prefix, p.revision or UNCONFIRMED)]


def write_case(c):
    p = c.piece
    o = [CASE_HEAD] + _piece_lines("piece", p) + ["about: " + q(c.about)]
    for s in c.sources:
        o.append("source %s: %s" % (s.key, q(s.phrase)))
    own = {s.key for s in c.sources}
    used = sorted({k for x in tuple(c.particulars) + tuple(c.amounts) + tuple(c.unfitting) for k in x.on
                   if k not in own}, key=lambda k: [s.key for s in p.sources].index(k))
    for k in used:              # the piece's sources a fact rests on, by their words, for carrying
        o.append("piece source %s: %s" % (k, q(p.source_phrase(k))))
    for x in c.particulars:
        o.append("given %d: %s" % (x.number, lit_w(x.lit, bool(p.thing_of(x.lit.h).values))))
        o.append("  wording: " + q(p.thing_of(x.lit.h).phrase))
        o.append("  on: " + ", ".join(x.on))
        o.append("  held: " + x.held)
        if x.said is not None:
            o.append("  said: " + q(x.said))
    for g in getattr(c, "amounts", []):
        a = p.amount_of(g.handle)
        o.append("amount %d: %s from %s to %s" % (g.number, g.handle, g.low, g.high))
        o.append("  wording: " + json.dumps({"phrase": a.phrase, "unit": a.unit}, ensure_ascii=False))
        o.append("  on: " + ", ".join(g.on))
        o.append("  held: " + g.held)
    for u in c.unfitting:
        o.append("fits no notion %d: %s" % (u.number, q(u.text)))
        o.append("  on: " + ", ".join(u.on))
        o.append("  held: " + u.held)
    return "\n".join(o) + "\n"


def case_facts(c):
    """What a case holds, with the wording of each fact's thing and of the piece's sources it rests on: the form in
    which a case is carried to another piece."""
    p = c.piece
    return {
        "form": 3, "about": c.about, "piece": (p.about, p.by, p.identifier, p.revision),
        "sources": [(s.key, s.phrase) for s in c.sources],
        "piece sources": {s.key: s.phrase for s in p.sources},
        "given": [{"number": x.number, "lit": x.lit, "on": x.on, "held": x.held, "said": x.said,
                   "wording": p.thing_of(x.lit.h).phrase} for x in c.particulars],
        "amounts": [{"number": g.number, "handle": g.handle, "low": g.low, "high": g.high, "on": g.on, "held": g.held,
                     "wording": p.amount_of(g.handle).phrase, "unit": p.amount_of(g.handle).unit} for g in c.amounts],
        "unfitting": [{"number": u.number, "text": u.text, "on": u.on, "held": u.held} for u in c.unfitting]}


def parse_case(text):
    """A stored case as case_facts gives it. Wording is None throughout in an earlier form."""
    lines = text.split("\n")
    form = _form(lines, CASE_HEAD)
    f = {"form": form, "about": "?", "piece": [None, None, None, None], "sources": [], "piece sources": {},
         "given": [], "amounts": [], "unfitting": []}
    cur = None
    for raw in lines[1:]:
        if not raw.strip():
            continue
        if raw.startswith("  "):
            key, _, val = raw.strip().partition(": ")
            if key == "on":
                cur["on"] = tuple(x.strip() for x in val.split(",") if x.strip())
            elif key == "held":
                cur["held"] = val.strip()
            elif key == "said":
                cur["said"] = _text(val)
            elif key == "wording" and "lit" in cur:
                cur["wording"] = _text(val)
            elif key == "wording" and "handle" in cur:
                d = json.loads(val)
                cur["wording"], cur["unit"] = d["phrase"], d["unit"]
            else:
                raise ValueError("Unknown line: %r" % raw)
            continue
        key, _, val = raw.partition(": ")
        if key == "piece":
            f["piece"][0], f["piece"][1] = _two(val)
        elif key == "piece identifier":
            f["piece"][2] = val.strip()
        elif key == "piece revision":
            f["piece"][3] = _revision_r(val)
        elif key == "about":
            f["about"] = _text(val)
        elif key.startswith("source "):
            f["sources"].append((key[len("source "):], _text(val)))
        elif key.startswith("piece source "):
            f["piece sources"][key[len("piece source "):]] = _text(val)
        elif key.startswith("given "):
            cur = {"number": int(key[len("given "):]), "lit": lit_r(val), "on": (), "held": None, "said": None,
                   "wording": None}
            f["given"].append(cur)
        elif key.startswith("amount "):
            h, _, rest = val.partition(" from ")
            lo, _, hi = rest.partition(" to ")
            cur = {"number": int(key[len("amount "):]), "handle": h, "low": Fraction(lo), "high": Fraction(hi),
                   "on": (), "held": None, "wording": None, "unit": None}
            f["amounts"].append(cur)
        elif key.startswith("fits no notion "):
            cur = {"number": int(key[len("fits no notion "):]), "text": _text(val), "on": (), "held": None}
            f["unfitting"].append(cur)
        else:
            raise ValueError("Unknown line: %r" % raw)
    f["piece"] = tuple(f["piece"])
    return f


def _stored_not_its(kind, name, f_piece, piece, carry):
    about, by, ident, rev = f_piece
    if ident != piece.identifier:
        return T.NotItsPiece(
            'The stored %s "%s" belongs to another piece: the piece "%s" by %s, identifier %s. It is not %s, '
            'identifier %s.' % (kind, name, about, by, ident, piece_words(piece), piece.identifier))
    return T.NotItsPiece(
        'The stored %s "%s" belongs to the piece "%s" by %s (%s), and the piece given is %s. %s' % (
            kind, name, about, by, "revision %s" % rev if rev else UNCONFIRMED, revision_words(piece), carry))


def read_case(text, piece, earlier=False):
    f = parse_case(text)
    if f["form"] < 3 and not earlier:
        raise _earlier("case", f["form"])
    about, by, ident, rev = f["piece"]
    if f["form"] == 3:
        if (ident, rev) != (piece.identifier, piece.revision):
            raise _stored_not_its("case", f["about"], f["piece"], piece,
                                  "Read it with Case.read(path, piece, carry=True), or with the piece it was saved for "
                                  "and then Case.carried_to(piece), to carry what can be carried.")
    elif about != piece.about or by != piece.by:
        raise T.NotItsPiece('The stored case "%s" names the piece "%s" by %s, which is not %s.' % (
            f["about"], about, by, piece_words(piece)))
    for g in f["given"]:
        t = _thing(piece, g["lit"].h)
        if t is None or (g["wording"] is not None and norm_phrase(t.phrase) != norm_phrase(g["wording"])):
            raise T.NotItsPiece('The stored case "%s" gives a fact about "%s", which is not a thing of %s.' % (
                f["about"], g["wording"] or g["lit"].h, piece_words(piece)))
    for g in f["amounts"]:
        a = _amount(piece, g["handle"])
        if a is None or (g["wording"] is not None and (norm_phrase(a.phrase) != norm_phrase(g["wording"])
                                                        or a.unit != g["unit"])):
            raise T.NotItsPiece('The stored case "%s" gives an amount "%s", which is not an amount of %s.' % (
                f["about"], g["wording"] or g["handle"], piece_words(piece)))
    for k, phrase in f["piece sources"].items():
        if not any(s.key == k and s.phrase == phrase for s in piece.sources):
            raise T.NotItsPiece('The stored case "%s" rests on the source "%s", which is not a source of %s.' % (
                f["about"], phrase, piece_words(piece)))
    c = Case(piece, f["about"])
    c.sources = tuple(Source(k, ph) for k, ph in f["sources"])
    c.particulars = tuple(Particular(g["number"], g["lit"], g["on"], g["held"], g["said"]) for g in f["given"])
    c.amounts = tuple(GivenAmount(g["number"], g["handle"], g["low"], g["high"], g["on"], g["held"])
                      for g in f["amounts"])
    c.unfitting = tuple(Unfitting(u["number"], u["text"], u["on"], u["held"]) for u in f["unfitting"])
    return c


def _thing(piece, h):
    for t in piece.things:
        if t.handle == h:
            return t
    return None


def _amount(piece, h):
    for a in piece.amounts:
        if a.handle == h:
            return a
    return None


def read_case_carried(text, piece):
    f = parse_case(text)
    if f["form"] < 3:
        raise T.EarlierForm("This case is stored in an earlier form (form %d), which does not keep the wording of the "
                            "things its facts are about, so it cannot be carried by their wording. Read it with the "
                            "piece it was saved for, with Case.read(path, piece, earlier=True), and carry it from "
                            "there with Case.carried_to(piece)." % f["form"])
    return carry(f, piece)


def _fact_words(g):
    lit = g["lit"]
    words = g["wording"] if lit.v is True else "%s: %s" % (g["wording"], lit.v)
    return words if lit.pos else "not: %s" % words


def carry(f, piece):
    """(the case carried to `piece`, the words of each fact not carried): see Case.carried_to."""
    c = Case(piece, f["about"])
    sources = [Source(k, ph) for k, ph in f["sources"]]
    keys = {}

    def key(k):
        if k in keys:
            return keys[k]
        if any(s.key == k for s in sources):
            keys[k] = k
            return k
        phrase = f["piece sources"][k]
        match = [s for s in piece.sources if norm_phrase(s.phrase) == norm_phrase(phrase)]
        if match:
            keys[k] = match[0].key
        else:
            new = Source("c%d" % (len(sources) + 1), phrase)
            sources.append(new)
            keys[k] = new.key
        return keys[k]
    left, given, amts = [], [], []
    for g in f["given"]:
        lit = g["lit"]
        t = piece.find(g["wording"])
        fits = t is not None and norm_phrase(t.phrase) == norm_phrase(g["wording"]) and (
            (lit.v is True and not t.values) or (lit.v is not True and t.values and lit.v in t.values))
        if not fits:
            left.append(_fact_words(g))
            continue
        given.append(Particular(len(given) + 1, Lit(t.handle, lit.v, lit.pos), tuple(key(k) for k in g["on"]),
                                g["held"], g["said"]))
    for g in f["amounts"]:
        a = piece.find_amount(g["wording"])
        if a is None or norm_phrase(a.phrase) != norm_phrase(g["wording"]) or a.unit != g["unit"]:
            left.append("%s: %s" % (g["wording"], g["low"] if g["low"] == g["high"] else "from %s to %s" % (
                g["low"], g["high"])))
            continue
        amts.append(GivenAmount(len(amts) + 1, a.handle, g["low"], g["high"], tuple(key(k) for k in g["on"]),
                                g["held"]))
    unfitting = [Unfitting(u["number"], u["text"], tuple(key(k) for k in u["on"]), u["held"]) for u in f["unfitting"]]
    c.sources, c.particulars, c.amounts, c.unfitting = tuple(sources), tuple(given), tuple(amts), tuple(unfitting)
    return c, left


# ---------------------------------------------------------------- joints

def write_joint(j):
    pa, pb = j.piece_a, j.piece_b
    o = [JOINT_HEAD] + _piece_lines("piece a", pa) + _piece_lines("piece b", pb) + [
        "by: " + q(j.by), "confirmed by: " + (q(j.confirmed_by) if j.confirmed_by is not None else "nobody yet")]
    for c in j.correspondences:
        o.append("correspondence %d: %s" % (c.number, c.how))
        o.append("  a: " + lit_w(c.a, bool(pa.thing_of(c.a.h).values)))
        o.append("  b: " + lit_w(c.b, bool(pb.thing_of(c.b.h).values)))
        if c.only_when is not None:
            side, lit = c.only_when
            pw = pa if side == "a" else pb
            o.append("  only when, in %s: %s" % (side, lit_w(lit, bool(pw.thing_of(lit.h).values))))
        o.append("  why: " + q(c.why))
        o.append("  held: " + c.held)
        o.append("  carries: " + "; ".join(c.carries))
    return "\n".join(o) + "\n"


def joint_heads(text):
    """What a stored joint names, read without its pieces: ((about, by) of piece a, (about, by) of piece b, by)."""
    lines = text.split("\n")
    _form(lines, JOINT_HEAD)
    out = {}
    for raw in lines[1:]:
        key, _, val = raw.partition(": ")
        if key in ("piece a", "piece b"):
            out[key] = _two(val)
        elif key == "by":
            out["by"] = _text(val)
    return out["piece a"], out["piece b"], out["by"]


def joint_names(text):
    """The two pieces a stored joint was made for, read without them: (about, by, identifier, revision) of piece a and
    of piece b. A joint stored in an earlier form names its pieces by about and by only; its identifier is None."""
    lines = text.split("\n")
    _form(lines, JOINT_HEAD)
    out = {"piece a": [None, None, None, None], "piece b": [None, None, None, None]}
    for raw in lines[1:]:
        key, _, val = raw.partition(": ")
        if key in out:
            out[key][0], out[key][1] = _two(val)
        elif key in ("piece a identifier", "piece b identifier"):
            out[key[:7]][2] = val.strip()
        elif key in ("piece a revision", "piece b revision"):
            out[key[:7]][3] = _revision_r(val)
    return tuple(out["piece a"]), tuple(out["piece b"])


def read_joint(text, piece_a, piece_b, earlier=False):
    lines = text.split("\n")
    form = _form(lines, JOINT_HEAD)
    if form < 3 and not earlier:
        raise _earlier("joint", form)
    j = Joint(piece_a, piece_b, "?")
    named = {"piece a": [None, None, None, None], "piece b": [None, None, None, None]}
    cors = []
    cur = None
    for raw in lines[1:]:
        if not raw.strip():
            continue
        if raw.startswith("  "):
            key, _, val = raw.strip().partition(": ")
            if key == "a":
                cur.a = lit_r(val)
            elif key == "b":
                cur.b = lit_r(val)
            elif key.startswith("only when, in "):
                cur.only_when = (key[len("only when, in "):], lit_r(val))
            elif key == "why":
                cur.why = _text(val)
            elif key == "held":
                cur.held = val.strip()
            elif key == "carries":
                cur.carries = tuple(x.strip() for x in val.split(";") if x.strip())
            continue
        key, _, val = raw.partition(": ")
        if key in ("piece a", "piece b"):
            named[key][0], named[key][1] = _two(val)
        elif key in ("piece a identifier", "piece b identifier"):
            named[key[:7]][2] = val.strip()
        elif key in ("piece a revision", "piece b revision"):
            named[key[:7]][3] = _revision_r(val)
        elif key == "by":
            j.by = _text(val)
        elif key == "confirmed by":
            j.confirmed_by = None if val.strip() == "nobody yet" else _text(val)
        elif key.startswith("correspondence "):
            cur = Correspondence(int(key[len("correspondence "):]), None, None, val.strip(), None, None, ())
            cors.append(cur)
        else:
            raise ValueError("Unknown line: %r" % raw)
    for side, p in (("piece a", piece_a), ("piece b", piece_b)):
        about, by, ident, rev = named[side]
        if form == 3 and (ident, rev) != (p.identifier, p.revision):
            raise _stored_not_its("joint", "by %s" % j.by, tuple(named[side]), p,
                                  "A joint is between pieces as they were confirmed; make the joint again between the "
                                  "pieces as they are now.")
        if form < 3 and (about != p.about or by != p.by):
            raise T.NotItsPiece('The stored joint by %s names the piece "%s" by %s, which is not %s.' % (
                j.by, about, by, piece_words(p)))
    for c in cors:
        for side, lit in (("a", c.a), ("b", c.b)) + ((c.only_when,) if c.only_when else ()):
            p = piece_a if side == "a" else piece_b
            if _thing(p, lit.h) is None:
                raise T.NotItsPiece("The stored joint by %s names a thing that is not a thing of %s." % (
                    j.by, piece_words(p)))
    j.correspondences = tuple(cors)
    if j.confirmed_by is not None:
        j._seal()
    return j
