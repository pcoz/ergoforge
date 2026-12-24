# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Pieces, their things, sources and statements; cases; joints between two pieces.

Nothing here reasons. Everything here refuses to be completed without the parts that must be said:
there are no defaults.
"""
import copy
import hashlib
import json
import re
import uuid
from collections import namedtuple

from . import amounts as A
from . import terms as T

# A literal: a thing (by its handle), a value (True for a yes-or-no thing), and whether it is so (True) or not so (False).
Lit = namedtuple("Lit", "h v pos")


class Not:
    """The denial of a phrase (or of an Is): `Not("a deduction can be supported")`."""

    def __init__(self, x):
        self.x = x

    def __repr__(self):
        return "Not(%r)" % (self.x,)


class Is:
    """A thing with a named list of values taking one of them: `Is("the account", "open")`."""

    def __init__(self, phrase, value):
        self.phrase, self.value = phrase, value

    def __repr__(self):
        return "Is(%r, %r)" % (self.phrase, self.value)


def norm_phrase(p):
    """Two phrases are the same words when they agree ignoring case, spacing and a final full stop."""
    return " ".join(str(p).split()).lower().rstrip(".").strip()


_SMALL = {"the", "a", "an", "is", "was", "are", "were", "be", "been", "of", "for", "to", "in", "on", "at", "and", "or",
          "it", "its", "this", "that", "can", "has", "have", "had", "after", "by", "with"}


def propose_handle(phrase, taken):
    """A short handle proposed for a new phrase. Deterministic. Never shown in a sentence."""
    words = re.findall(r"[a-z0-9]+", str(phrase).lower())
    content = [w for w in words if w not in _SMALL] or words or ["thing"]
    base = "-".join(content[:3])[:32].strip("-") or "thing"
    h, n = base, 2
    while h in taken:
        h = "%s-%d" % (base, n)
        n += 1
    return h


_ARTICLES = ("the", "a", "an")


def _likeness_words(phrase):
    return [w for w in dict.fromkeys(re.findall(r"[a-z0-9]+", str(phrase).lower())) if w not in _ARTICLES]


def _same_word(a, b):
    """The same word, or one with the ending of a plural added (-s, -es, -y to -ies)."""
    if a == b:
        return True
    a, b = sorted((a, b), key=len)
    if len(a) < 3:
        return False
    return b in (a + "s", a + "es") or (a.endswith("y") and b == a[:-1] + "ies")


def likeness(typed, phrase):
    """How many of the words typed are words of `phrase`, ignoring articles and the endings of plurals.

    A help to the eye only: it orders what is offered and decides nothing."""
    other = _likeness_words(phrase)
    return sum(1 for w in _likeness_words(typed) if any(_same_word(w, o) for o in other))


def by_likeness(typed, candidates):
    """`candidates`: (item, its phrases) in the order named. The items, nearest the phrase typed first; ties in the
    order named. An item's likeness is the greatest over its phrases."""
    scored = [(-max([likeness(typed, ph) for ph in phrases] or [0]), i, item)
              for i, (item, phrases) in enumerate(candidates)]
    return [item for _, _, item in sorted(scored, key=lambda x: (x[0], x[1]))]


def list_parts(phrase):
    """The parts a typed phrase would be split into if it is a list, or None if it does not look like one.

    It is split at each comma and at each word "and" (an "and" after a comma is dropped); a list has two or
    more parts, each of at least two words. Decides nothing: the page asks the practitioner."""
    text = " ".join(str(phrase).split()).rstrip(".")
    parts = [x.strip() for x in re.split(r",\s*(?:and\s+)?|\s+and\s+", text, flags=re.I)]
    parts = [x for x in parts if x]
    if len(parts) < 2 or any(len(x.split()) < 2 for x in parts):
        return None
    return parts


class Thing(T.Sealed):
    def __init__(self, handle, phrase, values=None, not_phrase=None):
        self.handle, self.phrase = handle, phrase
        self.values = tuple(values) if values else None
        self.also = ()          # other phrases the practitioner said name this same thing
        self.value_also = ()    # (phrase, value): phrases the practitioner said are one of its values
        # How the thing is said when it is not so: the person's own words, or "" for their choice of
        # "it is not so that ...", or None where nothing has been said. Words only: nothing reasons with it.
        self.not_phrase = not_phrase
        self.limit = None           # an amounts.Limit where the thing is worked out from amounts

    def domain(self):
        return self.values if self.values else (False, True)

    def to_data(self):
        d = {"handle": self.handle, "phrase": self.phrase, "values": list(self.values) if self.values else None,
             "also": list(self.also), "value_also": [list(x) for x in getattr(self, "value_also", [])]}
        if getattr(self, "not_phrase", None) is not None:      # written only where there is one
            d["not_phrase"] = self.not_phrase
        if getattr(self, "limit", None) is not None:
            d["limit"] = self.limit.to_data()
        return d


class Source(T.Sealed):
    def __init__(self, key, phrase):
        self.key, self.phrase = key, phrase

    def __repr__(self):
        return "Source(%r, %r)" % (self.key, self.phrase)


def _as_list(x):
    if x is None:
        return []
    if isinstance(x, (list, tuple)):
        return list(x)
    return [x]


class Statement(T.Sealed):
    """One holding: a proposition (kind, parts, qualification, exceptions) held on sources with a firmness."""

    def __init__(self, piece, number):
        self.piece, self.number = piece, number
        self.kind = None
        self.this = ()          # tuple of Lit (a conjunction), or for kinds not reasoned with, a text
        self.that = ()
        self.among = ()
        self.holds = None
        self.exceptions = ()    # tuple of (Lit, if_unknown)
        self.exception_own = ()  # for each exception, (how it holds, how firmly) said of it alone, or None
        self.on = ()            # tuple of source keys
        self.held = None
        self.said = None        # the practitioner's own words, if given
        self.confirmed = False

    # --- what it is
    def reasoned(self):
        return self.kind in T.REASONED

    def lits(self):
        out = list(self.this if self.kind in T.LIT_SIDED else ()) + list(self.that if self.kind in T.LIT_SIDED else ())
        out += list(self.among) + [e for e, _ in self.exceptions]
        return out

    def handles(self):
        return sorted({l.h for l in self.lits()})

    def prop_key(self):
        """The proposition, apart from who holds it and how firmly."""
        if self.kind in T.LIT_SIDED:
            a, b = tuple(sorted(self.this)), tuple(sorted(self.that))
            if self.kind in (T.DEFINED_AS, T.CANNOT_BOTH):
                a, b = min(a, b), max(a, b)
            parts = (a, b)
        elif self.kind in T.MANY_SIDED:
            parts = (tuple(sorted(self.among)),)
        else:
            parts = (self.this, self.that)
        key = (self.kind, self.holds, parts, tuple(sorted(e for e, _ in self.exceptions)))
        own = getattr(self, "exception_own", ())
        if any(h for h, _ in own):          # how an exception holds is part of the proposition; firmness is not
            key += (tuple(sorted((e, h) for (e, _), (h, _f) in zip(self.exceptions, own) if h)),)
        return key

    # --- sentences
    def say(self):
        from . import sentences
        return sentences.statement_say(self)

    def means(self):
        from . import sentences
        return sentences.statement_means(self)

    # --- the practitioner's acts
    def confirm(self):
        self.piece._mutable()
        self.confirmed = True
        return self

    def revise(self, **changes):
        """Change what was said before the piece is confirmed. The statement must be confirmed again."""
        self.piece._mutable()
        args = self._args()
        args.update(changes)
        fresh = self.piece._build(self.number, **args)
        self.__dict__.update({k: v for k, v in fresh.__dict__.items() if k not in ("piece", "number")})
        self.confirmed = False
        return self

    def _args(self):
        a = {"kind": self.kind, "holds": self.holds, "on": list(self.on), "held": self.held, "said": self.said}
        if self.kind in T.LIT_SIDED:
            a["this"], a["that"] = list(self.this), list(self.that)
        elif self.kind in T.MANY_SIDED:
            a["among"] = list(self.among)
        else:
            a["this"], a["that"] = self.this, self.that
        if self.exceptions:
            a["except_when"] = [e for e, _ in self.exceptions]
            a["if_unknown"] = [u for _, u in self.exceptions]
            own = getattr(self, "exception_own", ())
            if any(h or f for h, f in own):
                a["except_holds"] = [h for h, _ in own]
                a["except_held"] = [f for _, f in own]
        return a

    def to_data(self):
        def lits(ls):
            return [list(l) for l in ls]
        d = {"number": self.number, "kind": self.kind, "holds": self.holds, "on": list(self.on), "held": self.held,
             "said": self.said, "confirmed": self.confirmed,
             "exceptions": [[list(e), u] for e, u in self.exceptions]}
        own = getattr(self, "exception_own", ())
        if any(h or f for h, f in own):
            d["exception_own"] = [list(x) for x in own]
        if self.kind in T.LIT_SIDED:
            d["this"], d["that"] = lits(self.this), lits(self.that)
        elif self.kind in T.MANY_SIDED:
            d["among"] = lits(self.among)
        else:
            d["this"], d["that"] = self.this, self.that
        return d


class NotUnderstood(T.Sealed):
    """Something the practitioner said in their own words because none of the offered forms said what they meant."""

    def __init__(self, number, text, about=None):
        self.number, self.text, self.about = number, text, about     # about: a statement number or None

    def to_data(self):
        return {"number": self.number, "text": self.text, "about": self.about}


_PIECE_SEALED = ("This piece is confirmed, and %s cannot be changed. Piece.amend makes a new piece with the change, "
                 "which must be read back and confirmed again.")


def digest(data):
    """The revision of confirmed content: the first 20 hexadecimal digits of the SHA-256 digest of its data, written as
    JSON with sorted keys."""
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]


def revision_words(piece):
    """How a sentence names the revision of a piece."""
    return "revision %s" % piece.revision if piece.revision else "unconfirmed"


def piece_words(piece):
    return 'the piece "%s" by %s (%s)' % (piece.about, piece.by, revision_words(piece))


class Piece(T.Sealed):
    def __init__(self, about, by, identifier=None):
        self.about, self.by = about, by
        # made when the piece is begun and kept through saving, reading and amending
        self.identifier = identifier or uuid.uuid4().hex
        self.leaving_out = ()
        self.complete_texts = ()
        self.sources = ()
        self.things = ()
        self.statements = ()
        self.not_understood_items = ()
        self.amounts = ()
        self.definitions = ()           # amounts worked out from others (definitions.py)
        self.confirmed_by = None
        self.shown_at_confirmation = ()
        self._revision = None
        self._last_number = 0       # the highest statement number ever given in this piece

    # --- beginning and the knowledge as a whole
    @classmethod
    def begin(cls, about, by):
        if not about or not by:
            raise T.Incomplete("A piece needs what it is about and who gives it.")
        return cls(about, by)

    def _mutable(self):
        if self.confirmed_by is not None:
            raise T.Confirmed("This piece is confirmed. Amend it to make a new piece, which must be read back and confirmed again.")

    def leaves_out(self, text):
        self._mutable()
        self.leaving_out = self.leaving_out + (text,)

    def complete(self, text):
        """'If you have not listed it, it is not so' for something. Kept and read back, and not reasoned with."""
        self._mutable()
        self.complete_texts = self.complete_texts + (text,)

    def source(self, phrase):
        for s in self.sources:
            if norm_phrase(s.phrase) == norm_phrase(phrase):
                return s
        self._mutable()
        s = Source("s%d" % (len(self.sources) + 1), phrase)
        self.sources = self.sources + (s,)
        return s

    def source_phrase(self, key):
        for s in self.sources:
            if s.key == key:
                return s.phrase
        raise KeyError(key)

    # --- things
    def find(self, phrase):
        """The thing a phrase names, if it is the same words as one already named (or said to be the same). Else None."""
        n = norm_phrase(phrase)
        for t in self.things:
            if norm_phrase(t.phrase) == n or any(norm_phrase(a) == n for a in t.also):
                return t
        return None

    def find_value(self, phrase):
        """(the thing, the value) a phrase was said to be, or None."""
        n = norm_phrase(phrase)
        for t in self.things:
            for ph, v in getattr(t, "value_also", []):
                if norm_phrase(ph) == n:
                    return t, v
        return None

    def named(self, phrase):
        """Whether a phrase already names something of the piece: a thing, or a value of one."""
        return self.find(phrase) is not None or self.find_value(phrase) is not None

    def same_value(self, phrase, as_, value):
        """The practitioner's ruling that `phrase` is the thing `as_` taking `value`. Never made by the library."""
        self._mutable()
        t = self.find(as_)
        if t is None or not t.values or value not in t.values:
            raise KeyError("%r is not one of the values of a thing of this piece." % (value,))
        if self.find(phrase) is not None or (self.find_value(phrase) not in (None, (t, value))):
            raise ValueError("%r already names another thing." % phrase)
        if self.find_value(phrase) is None:
            t.value_also = t.value_also + ((phrase, value),)
        return t

    def offered(self, phrase):
        """The things of the piece, nearest the phrase first, for asking whether it names one of them. Decides nothing."""
        return by_likeness(phrase, [(t, [t.phrase] + list(t.also)) for t in self.things])

    def thing_of(self, handle):
        for t in self.things:
            if t.handle == handle:
                return t
        raise KeyError(handle)

    def thing(self, phrase, values=None, not_phrase=None):
        """Name a thing. With `values`, it takes one of a named list. With `not_phrase`, how it is said when it is
        not so, as the person gives it; see say_not."""
        if self.find_value(phrase) is not None:
            raise ValueError("%r is already said to be a value of another thing." % phrase)
        if self.find_amount(phrase) is not None:
            raise ValueError("%r is an amount. A statement is about a limit on it, named with piece.limit(...)." % phrase)
        t = self.find(phrase)
        if t is not None:
            if values and tuple(values) != t.values:
                raise ValueError("%r is already named, with other values." % phrase)
            if not_phrase is not None:
                self.say_not(t.phrase, not_phrase)
            return t
        self._mutable()
        if values is not None and len(values) < 2:
            raise ValueError("A named list needs at least two values.")
        t = Thing(propose_handle(phrase, {x.handle for x in self.things}), phrase, values)
        self.things = self.things + (t,)
        if not_phrase is not None:
            self.say_not(t.phrase, not_phrase)
        return t

    # --- amounts, dates and the limits set on them
    def find_amount(self, phrase):
        n = norm_phrase(phrase)
        for a in getattr(self, "amounts", []):
            if norm_phrase(a.phrase) == n:
                return a
        return None

    def amount_of(self, handle):
        for a in self.amounts:
            if a.handle == handle:
                return a
        raise KeyError(handle)

    def amount(self, phrase, unit=None):
        """Name an amount of the matter, in its unit (a word such as "pound" or "kg", or None for a plain number)."""
        a = self.find_amount(phrase)
        if a is not None:
            if a.unit != unit:
                raise ValueError("%r is already named, in another unit." % phrase)
            return a
        self._mutable()
        if not str(phrase).strip() or "{" in phrase or "}" in phrase:
            raise ValueError("Say the amount in words, without braces.")
        if self.named(phrase):
            raise ValueError("%r already names a thing that is so or not so." % phrase)
        if unit is not None and unit != A.DATE and not re.fullmatch(r"[^\W\d_]+", str(unit)):
            raise ValueError("Give the unit as one word, such as pound or kg; not %r." % (unit,))
        a = A.Amount(propose_handle(phrase, {x.handle for x in self.amounts}), phrase, unit)
        self.amounts = self.amounts + (a,)
        return a

    def date(self, phrase):
        """Name a date of the matter. Dates are subtracted one from another, which gives days."""
        return self.amount(phrase, A.DATE)

    def limit(self, phrase, left, how, right):
        """Name a yes-or-no thing worked out from amounts: limit("the claim is over 5,000", "{the amount claimed}",
        MORE_THAN, "5000 pound"). Its units are checked now; whether it is so is worked out for each case."""
        self._mutable()
        if how not in A.SIGNS:
            raise ValueError("A limit is %s; not %r." % (", ".join(A.SIGNS), how))

        def find(p):
            a = self.find_amount(p)
            if a is None:
                raise KeyError("%r is not an amount of this piece. Name it with piece.amount(...) first." % p)
            return a.handle
        new = A.Limit(A.read_side(left, find), how, A.read_side(right, find))
        if not new.handles():
            raise ValueError("A limit is set on at least one amount.")
        A.row(new, {a.handle: a.unit for a in self.amounts})
        old = self.find(phrase)
        if old is not None and (old.values or old.limit is not None):
            raise ValueError("%r is already named in another way." % phrase)
        t = old or self.thing(phrase)
        t.limit = new
        return t

    def raw_limits(self):
        """{handle of the thing: (how, row)} for every limit of the piece, as written."""
        units = {a.handle: a.unit for a in getattr(self, "amounts", [])}
        return {t.handle: (t.limit.how, A.row(t.limit, units)) for t in self.things
                if getattr(t, "limit", None) is not None}

    def limits(self, case=None):
        """{handle of the thing: (how, row)} for every limit of the piece. Where the piece works some amounts out from
        others, each limit is written for the case: a defined amount the case does not give is replaced by what it is
        worked out from (definitions.py)."""
        if not getattr(self, "definitions", None):
            return self.raw_limits()
        from . import definitions
        return definitions.limits_for(self, self._given(case))[0]

    def definitions_used(self, case=None):
        """{handle of the thing: [Definition]}: the definitions each limit is worked out through, for the case."""
        if not getattr(self, "definitions", None):
            return {}
        from . import definitions
        return definitions.limits_for(self, self._given(case))[1]

    @staticmethod
    def _given(case):
        return {g.handle for g in getattr(case, "amounts", [])} if case is not None else set()

    def define(self, amount, as_=None, on=None, held=None, said=None):
        """Take down that `amount` is worked out from others: define("the total", "{the goods value} + {the delivery
        charge}", on=[source], held=SURE). Numbered with the statements; read back, confirmed, changed or removed as a
        statement is. Raises Incomplete, naming what is still to be said, if a part is missing."""
        self._mutable()
        from . import definitions
        d = definitions.build(self, self.next_number(), amount, as_, on, held, said)
        self.definitions = self.definitions + (d,)
        self._last_number = d.number
        return d

    def say_not(self, phrase, not_phrase):
        """The person's ruling on how a thing is said when it is not so: their own words, or "" for "it
        is not so that ...". Never made by the library: `sentences.propose_not` only proposes. Words only; nothing
        that the piece holds or concludes changes."""
        self._mutable()
        t = self.find(phrase)
        if t is None:
            raise T.UnknownThing("%r is not a thing of this piece." % phrase)
        if t.values:
            raise ValueError("%r takes one of a list of values; each value is said not so as it is." % t.phrase)
        if not isinstance(not_phrase, str):
            raise TypeError("Say it in words, or as \"\" for \"it is not so that ...\".")
        words = " ".join(not_phrase.split())
        if words and (self.named(words) or norm_phrase(words) == norm_phrase(t.phrase) or any(
                norm_phrase(getattr(x, "not_phrase", None) or "") == norm_phrase(words) for x in self.things
                if x is not t)):
            raise ValueError("%r already names something of this piece; say it in other words." % words)
        t.not_phrase = words
        return t

    def same(self, phrase, as_):
        """The practitioner's ruling that `phrase` names the same thing as `as_`. Never made by the library."""
        self._mutable()
        t = self.find(as_)
        if t is None:
            raise T.UnknownThing("%r is not a thing of this piece." % as_)
        if (self.find(phrase) is not None and self.find(phrase) is not t) or self.find_value(phrase) is not None:
            raise ValueError("%r already names another thing." % phrase)
        if self.find(phrase) is None:
            t.also = t.also + (phrase,)
        return t

    def _lit(self, x, create):
        """A phrase, Not(...), Is(...) or Lit into a Lit. New phrases become new things only if `create`."""
        pos = True
        while isinstance(x, Not):
            x, pos = x.x, not pos
        if isinstance(x, Lit):
            self.thing_of(x.h)
            return Lit(x.h, x.v, x.pos == pos)
        if isinstance(x, Is):
            t = self.find(x.phrase)
            if t is None:
                if not create:
                    raise T.UnknownThing("%r is not a thing of this piece." % x.phrase)
                raise ValueError("Name %r with its list of values first." % x.phrase)
            if not t.values or x.value not in t.values:
                raise ValueError("%r is not one of the values of %r." % (x.value, t.phrase))
            return Lit(t.handle, x.value, pos)
        if not isinstance(x, str) or not x.strip():
            raise T.Incomplete("A part of the statement is empty.")
        tv = self.find_value(x)
        if tv is not None:
            return Lit(tv[0].handle, tv[1], pos)
        t = self.find(x)
        if t is None:
            if not create:
                raise T.UnknownThing("%r is not a thing of this piece." % x)
            t = self.thing(x)
        if t.values:
            raise ValueError("%r takes one of a list of values; say which, with Is(...)." % t.phrase)
        return Lit(t.handle, True, pos)

    # --- statements
    def state(self, kind=None, holds=None, on=None, held=None, when=None, then=None, this=None, that=None,
              among=None, except_when=None, if_unknown=None, said=None, except_holds=None, except_held=None):
        """Take down one statement. Raises Incomplete, naming what is still to be said, if any part is missing."""
        self._mutable()
        s = self._build(self.next_number(), kind=kind, holds=holds, on=on, held=held, when=when, then=then,
                        this=this, that=that, among=among, except_when=except_when, if_unknown=if_unknown, said=said,
                        except_holds=except_holds, except_held=except_held)
        self.statements = self.statements + (s,)
        self._last_number = s.number
        return s

    def next_number(self):
        """The number the next statement will get: one more than any number ever given in this piece, so that a
        removed statement's number is never given again."""
        return max([getattr(self, "_last_number", 0)] + [s.number for s in self.statements]
                   + [d.number for d in getattr(self, "definitions", [])]) + 1

    def remove(self, number):
        """Remove a statement before the piece is confirmed. The others keep their numbers."""
        self._mutable()
        gone = [d for d in getattr(self, "definitions", []) if d.number == number]
        if gone:
            self._last_number = max(getattr(self, "_last_number", 0), number)
            self.definitions = tuple(d for d in self.definitions if d is not gone[0])
            return gone[0]
        s = self.statement(number)
        self._last_number = max(getattr(self, "_last_number", 0), s.number)
        self.statements = tuple(x for x in self.statements if x is not s)
        return s

    def _build(self, number, kind=None, holds=None, on=None, held=None, when=None, then=None, this=None, that=None,
               among=None, except_when=None, if_unknown=None, said=None, dry=False, except_holds=None,
               except_held=None):
        """Check every part and make the statement. With dry=True, only check: no thing is named."""
        if when is not None:
            this = when
        if then is not None:
            that = then
        missing, args = [], []
        first, second = (("when", "then") if kind in (T.FOLLOWS_FROM, T.SUFFICIENT_FOR) else ("this", "that"))
        if kind is None:
            missing.append("what kind of thing it is")
            args.append("kind")
        elif kind not in T.KINDS:
            raise ValueError("Not a kind offered: %r" % (kind,))
        if holds is None:
            missing.append("how it holds (always, normally or possibly)")
            args.append("holds")
        elif holds not in T.QUALIFICATIONS:
            raise ValueError("How it holds must be always, normally or possibly, not %r" % (holds,))
        ons = _as_list(on)
        if not ons:
            missing.append("what it rests on (a source)")
            args.append("on")
        if held is None:
            missing.append("how firmly you hold it (sure, fairly sure or unsure)")
            args.append("held")
        elif held not in T.FIRMNESS:
            raise ValueError("Firmness must be sure, fairly sure or unsure, not %r" % (held,))
        if kind in T.TWO_SIDED or kind in T.NOT_REASONED:
            if not _as_list(this):
                missing.append("what the statement is about (its first part)")
                args.append(first)
            if kind != T.MUST_OR_MAY and not _as_list(that):
                missing.append("what is said of it (its second part)")
                args.append(second)
        if kind in T.MANY_SIDED and len(_as_list(among)) < 2:
            missing.append("the possibilities (at least two)")
            args.append("among")
        excs = _as_list(except_when)
        unk = _as_list(if_unknown)
        if excs:
            if kind in T.NOT_REASONED:
                raise ValueError("For this kind, say the exception in the statement's own words.")
            if not unk:
                missing.append("what to do when the exception is not known (take it as not so, or hold back)")
            elif len(unk) != len(excs):
                if len(excs) > 1:
                    missing.append("what to do when each exception is not known (one choice for each)")
                else:
                    raise ValueError("One exception, one choice for when it is not known.")
            for u in unk:
                if u not in T.IF_UNKNOWN:
                    raise ValueError("When an exception is not known: take as not, or hold back; not %r" % (u,))
        elif unk:
            raise ValueError("A choice for an unknown exception was given, but no exception.")
        eh, ef = _as_list(except_holds), _as_list(except_held)
        if (eh or ef) and not excs:
            raise ValueError("How an exception holds, or how firmly, was given, but no exception.")
        for name, xs, allowed in (("how it holds", eh, (T.ALWAYS, T.NORMALLY)), ("how firmly", ef, T.FIRMNESS)):
            if xs and len(xs) != len(excs):
                raise ValueError("Say %s for each exception, or for none (one entry, or None, for each)." % name)
            for x in xs:
                if x is not None and x not in allowed:
                    raise ValueError("An exception holds always or normally, and is held sure, fairly sure or "
                                     "unsure; not %r." % (x,))
        if missing:
            raise T.Incomplete("This cannot be taken down yet. Still to be said: " + "; ".join(missing) + ".", args)
        keys = []
        for o in ons:
            if isinstance(o, Source):
                if o not in self.sources:
                    raise ValueError("%r is not a source of this piece." % o.phrase)
                keys.append(o.key)
            elif isinstance(o, str) and o in [s.key for s in self.sources]:
                keys.append(o)
            else:
                match = [s for s in self.sources if norm_phrase(s.phrase) == norm_phrase(str(o))]
                if not match:
                    raise ValueError("%r is not a source of this piece. Name it with piece.source(...) first." % (o,))
                keys.append(match[0].key)
        if dry:
            return None
        s = Statement(self, number)
        s.kind, s.holds, s.held, s.said = kind, holds, held, said
        s.on = tuple(dict.fromkeys(keys))
        if kind in T.LIT_SIDED:
            s.this = tuple(self._lit(x, True) for x in _as_list(this))
            s.that = tuple(self._lit(x, True) for x in _as_list(that))
        elif kind in T.MANY_SIDED:
            s.among = tuple(self._lit(x, True) for x in _as_list(among))
        else:
            s.this = str(this if not isinstance(this, (list, tuple)) else "; ".join(map(str, this)))
            s.that = "" if that is None else str(that if not isinstance(that, (list, tuple)) else "; ".join(map(str, that)))
        s.exceptions = tuple((self._lit(e, True), u) for e, u in zip(excs, unk))
        if any(x is not None for x in eh + ef):
            s.exception_own = tuple(zip(eh or [None] * len(excs), ef or [None] * len(excs)))
        return s

    def statement(self, number):
        for s in self.statements:
            if s.number == number:
                return s
        raise KeyError(number)

    def not_understood(self, text, about=None):
        """'None of these says what I mean': kept in the practitioner's words, marked not understood, and counted."""
        self._mutable()
        if not text or not str(text).strip():
            raise T.Incomplete("Say it in your own words.")
        n = len(self.not_understood_items) + 1
        a = about.number if isinstance(about, Statement) else about
        item = NotUnderstood(n, text, a)
        self.not_understood_items = self.not_understood_items + (item,)
        return item

    # --- read back, check, confirm
    def say(self, case=None):
        from . import sentences
        self._own_case(case)
        return sentences.piece_say(self, case)

    def check(self, case=None):
        from . import readback
        self._own_case(case)
        return readback.check(self, case)

    def confirm(self, by, case=None):
        self._mutable()
        if not by:
            raise T.Incomplete("Say who confirms the piece.")
        for s in self.statements + tuple(getattr(self, "definitions", ())):
            if not s.confirmed:
                raise T.NotConfirmed("Statement %d has not been read back and confirmed." % s.number)
        if getattr(self, "definitions", None):
            from . import definitions
            definitions.circles(self)
        self.shown_at_confirmation = tuple(n.text for n in self.check(case).items)
        self.confirmed_by = by
        self._revision = digest(self.to_data())
        self._seal()
        return self

    @property
    def confirmed(self):
        return self.confirmed_by is not None

    @property
    def revision(self):
        """None for a piece not yet confirmed; for a confirmed piece, a digest of what it holds."""
        return self.__dict__.get("_revision")

    def _parts(self):
        """Every object of the piece that its answers rest on, with the words naming it in a refusal."""
        yield self, "it"
        for s in self.statements:
            yield s, "statement %d" % s.number
        for d in self.definitions:
            yield d, "statement %d" % d.number
        for t in self.things:
            yield t, 'the thing "%s"' % t.phrase
            if getattr(t, "limit", None) is not None:
                yield t.limit, 'the limit "%s"' % t.phrase
        for s in self.sources:
            yield s, 'the source "%s"' % s.phrase
        for a in self.amounts:
            yield a, 'the amount "%s"' % a.phrase
        for n in self.not_understood_items:
            yield n, "what it records as not understood"

    def _seal(self):
        """Every part sealed: a change by assignment is refused, and Piece.amend is the way to change it."""
        for obj, words in list(self._parts()):
            T.seal(obj, _PIECE_SEALED % words)

    def amend(self, statement, **changes):
        """A new piece with one statement changed. It must be read back and confirmed again."""
        number = statement.number if isinstance(statement, Statement) else statement
        p = self.copy_unconfirmed()
        p.statement(number).revise(**changes)
        return p

    def copy_unconfirmed(self):
        """A copy, not confirmed, with the same identifier and every part open to change through its methods."""
        p = copy.deepcopy(self)
        for obj, _ in list(p._parts()):
            T.unseal(obj)
        p.__dict__.pop("_notes_by_method", None)
        p.confirmed_by = None
        p.shown_at_confirmation = ()
        p._revision = None
        return p

    # --- the stored form
    def save(self, path):
        from . import stored
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(stored.write_piece(self))

    @classmethod
    def read(cls, path, earlier=False):
        """The piece saved at `path`. With earlier=True, a piece stored in a form before the third, which is given a
        new identifier and is to be saved again at once."""
        from . import stored
        with open(path, "r", encoding="utf-8") as f:
            return stored.read_piece(f.read(), earlier=earlier)

    def to_data(self):
        """What the piece holds, without its identifier or revision (the revision is a digest of this)."""
        more = {"amounts": [a.to_data() for a in self.amounts]} if getattr(self, "amounts", None) else {}
        if getattr(self, "definitions", None):
            more["definitions"] = [d.to_data() for d in self.definitions]
        return {**more, "about": self.about, "by": self.by, "leaving_out": list(self.leaving_out),
                "complete": list(self.complete_texts),
                "sources": [[s.key, s.phrase] for s in self.sources],
                "things": [t.to_data() for t in self.things],
                "statements": [s.to_data() for s in self.statements],
                "not_understood": [n.to_data() for n in self.not_understood_items],
                "confirmed_by": self.confirmed_by, "shown_at_confirmation": list(self.shown_at_confirmation)}

    def __eq__(self, other):
        """The same piece: the same identifier and the same revision; for two pieces not yet confirmed, the same
        identifier and the same content."""
        if not isinstance(other, Piece):
            return NotImplemented
        if self is other:
            return True
        if self.identifier != other.identifier:
            return False
        if self.revision is not None or other.revision is not None:
            return self.revision == other.revision
        return self.to_data() == other.to_data()

    def __hash__(self):
        return hash(self.identifier)          # never changes, so a piece keeps its hash when it is confirmed

    def _own_case(self, case):
        """Refuse a case that is not of this piece. None passes."""
        if case is not None and case.piece != self:
            raise T.NotItsPiece(not_its_piece(case, "this piece, which is %s" % piece_words(self)))

    # --- change
    def learn(self, x, on, held, case):
        """Learn a particular for a case. Returns (the new case, the conclusions withdrawn). The piece is unchanged."""
        self._own_case(case)
        return case.learn(x, on=on, held=held)


_FACT_SEALED = ("A fact given for a case cannot be changed. Give the case again with the fact as it should be, or add "
                "to a copy made with Case.copy.")
_CASE_SOURCE_SEALED = ("A source of a case cannot be changed once it is named, as a fact of a case cannot. Give the case "
                       "again with the source worded as it should be.")
_CASE_KEPT = ("This is the case as an answer was made from it, and it cannot be changed. Add to the case you gave, or to "
              "a copy of it made with Case.copy.")


def not_its_piece(case, where):
    """The sentence refusing a case put with a piece that is not its own."""
    return ('The case "%s" belongs to %s, which is not %s. Put it with that piece, or carry it to the piece you mean '
            'with Case.carried_to(piece), which says what cannot be carried.' % (case.about, piece_words(case.piece),
                                                                                  where))


class Particular(T.Sealed):
    covered = True          # a thing of the piece covers it

    def __init__(self, number, lit, on, held, said=None):
        self.number, self.lit, self.on, self.held, self.said = number, lit, tuple(on), held, said
        T.seal(self, _FACT_SEALED)

    def to_data(self):
        return {"number": self.number, "lit": list(self.lit), "on": list(self.on), "held": self.held, "said": self.said}


class GivenAmount(T.Sealed):
    """What a case says of one amount: a figure (low equal to high) or a range, in the amount's own unit."""

    def __init__(self, number, handle, low, high, on, held):
        self.number, self.handle, self.low, self.high, self.on, self.held = number, handle, low, high, tuple(on), held
        T.seal(self, _FACT_SEALED)

    def to_data(self):
        return {"number": self.number, "amount": self.handle, "low": str(self.low), "high": str(self.high),
                "on": list(self.on), "held": self.held}


class Unfitting(T.Sealed):
    """A particular of a case that no notion of the piece covers: a finding about the piece."""

    covered = False

    def __init__(self, number, text, on, held):
        self.number, self.text, self.on, self.held = number, text, tuple(on), held
        T.seal(self, _FACT_SEALED)

    def to_data(self):
        return {"number": self.number, "text": self.text, "on": list(self.on), "held": self.held}


class Case(T.Sealed):
    """What is known about one particular case, in the notions of one piece. It belongs to the piece
    object it was begun on, and so to that piece's identifier and revision."""

    def __init__(self, piece, about):
        self._piece, self.about = piece, about
        self.sources = ()
        self.particulars = ()
        self.unfitting = ()
        self.amounts = ()

    def __setattr__(self, name, value):
        if name == "sources" and not self.__dict__.get("_sealed"):
            # the sources of a case are sealed as they are named, as its facts are: however the
            # collection is made, by Case.source, by reading a stored case or by carrying one, each source in it is
            for s in (value or ()):
                if isinstance(s, Source) and not s.__dict__.get("_sealed"):
                    T.seal(s, _CASE_SOURCE_SEALED)
        T.Sealed.__setattr__(self, name, value)

    @property
    def piece(self):
        return self._piece

    @classmethod
    def begin(cls, piece, about):
        if not about:
            raise T.Incomplete("Say which case this is.")
        return cls(piece, about)

    def source(self, phrase):
        for s in self.sources:
            if norm_phrase(s.phrase) == norm_phrase(phrase):
                return s
        s = Source("c%d" % (len(self.sources) + 1), phrase)
        self.sources = self.sources + (s,)
        return s

    def source_phrase(self, key):
        for s in self.sources:
            if s.key == key:
                return s.phrase
        return self.piece.source_phrase(key)

    def _keys(self, on):
        ons = _as_list(on)
        keys = []
        for o in ons:
            if isinstance(o, Source):
                if not any(s.key == o.key and s.phrase == o.phrase for s in self.sources + self.piece.sources):
                    raise ValueError("%r is not a source of this case or its piece." % o.phrase)
                keys.append(o.key)
            else:
                match = [s for s in self.sources + self.piece.sources if norm_phrase(s.phrase) == norm_phrase(str(o)) or s.key == o]
                if not match:
                    raise ValueError("%r is not a source of this case. Name it with case.source(...) first." % (o,))
                keys.append(match[0].key)
        return tuple(dict.fromkeys(keys))

    def given(self, x, on=None, held=None, said=None):
        """A particular of the case, with its source and firmness. A phrase no notion of the piece covers is kept apart."""
        missing, args = [], []
        if not _as_list(on):
            missing.append("what it rests on (a source)")
            args.append("on")
        if held is None:
            missing.append("how firmly you hold it (sure, fairly sure or unsure)")
            args.append("held")
        elif held not in T.FIRMNESS:
            raise ValueError("Firmness must be sure, fairly sure or unsure, not %r" % (held,))
        if missing:
            raise T.Incomplete("This cannot be taken down yet. Still to be said: " + "; ".join(missing) + ".", args)
        keys = self._keys(on)
        try:
            lit = self.piece._lit(x, False)
        except KeyError:
            text = x.x if isinstance(x, Not) else (x.phrase if isinstance(x, Is) else x)
            u = Unfitting(len(self.unfitting) + 1, str(text) if not isinstance(x, Not) else "not: %s" % text, keys, held)
            self.unfitting = self.unfitting + (u,)
            return u
        p = Particular(len(self.particulars) + 1, lit, keys, held, said)
        self.particulars = self.particulars + (p,)
        return p

    def not_covered(self):
        """The words of each fact given that no thing of the piece covers, in the order given. Such a fact is kept
        apart and never reasoned with; a misspelt phrase shows here."""
        return [u.text for u in self.unfitting]

    def amount(self, phrase, value=None, between=None, on=None, held=None):
        """What is known of an amount: a figure ("5200 pound"), a date, or a range given as between=(low, high)."""
        a = self.piece.find_amount(phrase)
        if a is None:
            raise KeyError("%r is not an amount of this piece." % phrase)
        if (value is None) == (between is None):
            raise T.Incomplete("Give one figure, or a range with between=(low, high).")
        if not _as_list(on) or held is None:
            raise T.Incomplete("Still to be said: what the amount rests on (a source) and how firmly you hold it.",
                               [n for n, lacking in (("on", not _as_list(on)), ("held", held is None)) if lacking])
        if held not in T.FIRMNESS:
            raise ValueError("Firmness must be sure, fairly sure or unsure, not %r" % (held,))
        if any(x.handle == a.handle for x in self.amounts):
            raise ValueError("%s is already given for this case." % phrase)
        ends = [self._figure(a, v) for v in ((value, value) if between is None else tuple(between))]
        if len(ends) != 2 or ends[0] > ends[1]:
            raise ValueError("A range is given as its lower end and its upper end.")
        g = GivenAmount(len(self.amounts) + 1, a.handle, ends[0], ends[1], self._keys(on), held)
        self.amounts = self.amounts + (g,)
        return g

    @staticmethod
    def _figure(a, v):
        if a.unit == A.DATE:
            return A.read_date(v)
        unit = None
        if isinstance(v, str):
            m = re.fullmatch(r"\s*(-?[0-9.,]+)\s*([^\W\d_]+)?\s*", v)
            if not m:
                raise ValueError("%r cannot be read as a figure with its unit, such as 5,200 pound." % v)
            v, unit = m.group(1), m.group(2)
        q = A.read_figure(v)
        if unit is None and a.unit is not None:
            raise ValueError("Say the unit: %s is held in %s." % (a.phrase, a.unit))
        return q * A.factor(unit, a.unit)

    def learn(self, x, on=None, held=None):
        from . import questions
        return questions.learn(self, x, on, held)

    def copy(self):
        """A copy to add to. Its facts are the same facts; the copy belongs to the same piece."""
        return self._copy_for(self.piece)

    def _copy_for(self, piece):
        """A copy belonging to `piece`, which must be equal to this case's piece (the same identifier and revision)."""
        c = Case(piece, self.about)
        c.sources = tuple(self.sources)
        c.particulars = tuple(self.particulars)
        c.unfitting = tuple(self.unfitting)
        c.amounts = tuple(self.amounts)
        return c

    def _kept(self, piece):
        """The copy an answer keeps: it belongs to the body's own piece and cannot be changed."""
        c = self._copy_for(piece)
        c.about = copy.deepcopy(self.about)      # nothing the caller holds, even changed in place, reaches the answer
        T.seal(c, _CASE_KEPT)
        return c

    def carried_to(self, piece):
        """(a new case of `piece`, the words of each fact not carried). A fact is carried where its thing is a thing of
        `piece` worded the same (for a thing with a list of values, with that value among its values); an amount where
        it is an amount of `piece` worded the same, in the same unit; a fact no thing covered stays one that no thing
        covers. A source of the piece a fact rests on is carried by its words. Nothing is left out without its words
        in the list."""
        from . import stored
        return stored.carry(stored.case_facts(self), piece)

    def save(self, path):
        from . import stored
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(stored.write_case(self))

    @classmethod
    def read(cls, path, piece, earlier=False, carry=False):
        """The case saved at `path`, of `piece`. Refused, with NotItsPiece, where it was saved for another piece or
        another revision. With carry=True, (the case carried to `piece`, the words of the facts not carried), as
        Case.carried_to gives. With earlier=True, a case stored in a form before the third, read against `piece`."""
        from . import stored
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        if carry:
            return stored.read_case_carried(text, piece)
        return stored.read_case(text, piece, earlier=earlier)

    def to_data(self):
        more = {"amounts": [g.to_data() for g in self.amounts]} if self.amounts else {}
        return {**more, "piece": [self.piece.about, self.piece.by], "about": self.about,
                "sources": [[s.key, s.phrase] for s in self.sources],
                "particulars": [p.to_data() for p in self.particulars],
                "unfitting": [u.to_data() for u in self.unfitting]}

    def __eq__(self, other):
        """The same piece (by identifier and revision) and the same facts."""
        if not isinstance(other, Case):
            return NotImplemented
        return self.piece == other.piece and self.to_data() == other.to_data()

    def __hash__(self):
        return hash(self.piece.identifier)       # the piece of a case never changes

    def say(self):
        from . import sentences
        return sentences.case_say(self)


class Correspondence(T.Sealed):
    def __init__(self, number, a, b, how, why, held, carries, only_when=None):
        self.number, self.a, self.b, self.how, self.why, self.held = number, a, b, how, why, held
        self.carries = tuple(carries)
        self.only_when = only_when          # None, or ("a" | "b", Lit)

    def to_data(self):
        return {"number": self.number, "a": list(self.a), "b": list(self.b), "how": self.how, "why": self.why,
                "held": self.held, "carries": list(self.carries),
                "only_when": None if self.only_when is None else [self.only_when[0], list(self.only_when[1])]}


_JOINT_SEALED = "This joint is confirmed, and %s cannot be changed. Begin a new joint to say it otherwise."


class Joint(T.Sealed):
    """What a joiner holds about how two pieces' notions correspond. It changes neither piece. It
    belongs to its two piece objects, and so to their identifiers and revisions."""

    def __init__(self, piece_a, piece_b, by):
        self._piece_a, self._piece_b, self.by = piece_a, piece_b, by
        self.correspondences = ()
        self.confirmed_by = None

    @property
    def piece_a(self):
        return self._piece_a

    @property
    def piece_b(self):
        return self._piece_b

    @classmethod
    def begin(cls, piece_a, piece_b, by):
        if piece_a is piece_b or piece_a == piece_b:
            raise ValueError("A joint is between two pieces.")
        if not by:
            raise T.Incomplete("Say who makes the joint.")
        return cls(piece_a, piece_b, by)

    def correspond(self, a=None, b=None, how=None, why=None, held=None, carries=None, only_when=None, only_when_in=None):
        if self.confirmed_by is not None:
            raise T.Confirmed("This joint is confirmed.")
        missing, args = [], []
        if a is None:
            missing.append("the thing in the first piece")
            args.append("a")
        if b is None:
            missing.append("the thing in the second piece")
            args.append("b")
        if how is None:
            missing.append("how they correspond")
            args.append("how")
        elif how not in T.HOWS:
            raise ValueError("Not a way of corresponding offered: %r" % (how,))
        if not why or not str(why).strip():
            missing.append("why")
            args.append("why")
        if held is None:
            missing.append("how firmly you hold it")
            args.append("held")
        elif held not in T.FIRMNESS:
            raise ValueError("Firmness must be sure, fairly sure or unsure, not %r" % (held,))
        cs = _as_list(carries)
        if not cs:
            missing.append("what may be carried across")
            args.append("carries")
        if missing:
            raise T.Incomplete("This cannot be taken down yet. Still to be said: " + "; ".join(missing) + ".", args)
        for c in cs:
            if c not in T.CARRIES:
                raise ValueError("Not something that can be carried: %r" % (c,))
        if T.WHAT_FOLLOWS not in cs:
            raise ValueError("What follows from what is always carried; what brings about what may be carried also.")
        la, lb = self.piece_a._lit(a, False), self.piece_b._lit(b, False)
        ow = None
        if only_when is not None:
            sides = []
            for side, p in (("a", self.piece_a), ("b", self.piece_b)):
                if only_when_in in (None, side):
                    try:
                        sides.append((side, p._lit(only_when, False)))
                    except KeyError:
                        pass
            if not sides:
                raise KeyError("%r is not a thing of either piece." % (only_when,))
            if len(sides) > 1:
                raise ValueError("%r names a thing in both pieces; say which with only_when_in='a' or 'b'." % (only_when,))
            ow = sides[0]
        c = Correspondence(len(self.correspondences) + 1, la, lb, how, why, held,
                           [x for x in T.CARRIES if x in cs], ow)
        self.correspondences = self.correspondences + (c,)
        return c

    def carries_bringing_about(self):
        return any(T.WHAT_BRINGS_ABOUT in c.carries for c in self.correspondences)

    def confirm(self, by):
        if self.confirmed_by is not None:
            raise T.Confirmed("This joint is confirmed.")
        if not by:
            raise T.Incomplete("Say who confirms the joint.")
        self.confirmed_by = by
        self._seal()
        return self

    def _seal(self):
        T.seal(self, _JOINT_SEALED % "it")
        for c in self.correspondences:
            T.seal(c, _JOINT_SEALED % ("correspondence %d" % c.number))

    @property
    def confirmed(self):
        return self.confirmed_by is not None

    def say(self):
        from . import sentences
        return sentences.joint_say(self)

    def save(self, path):
        from . import stored
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(stored.write_joint(self))

    @classmethod
    def read(cls, path, piece_a, piece_b, earlier=False):
        """The joint saved at `path`, between `piece_a` and `piece_b`. Refused, with NotItsPiece, where it was saved
        for other pieces or other revisions. With earlier=True, a joint stored in a form before the third."""
        from . import stored
        with open(path, "r", encoding="utf-8") as f:
            return stored.read_joint(f.read(), piece_a, piece_b, earlier=earlier)

    def to_data(self):
        return {"piece_a": [self.piece_a.about, self.piece_a.by], "piece_b": [self.piece_b.about, self.piece_b.by],
                "by": self.by, "confirmed_by": self.confirmed_by,
                "correspondences": [c.to_data() for c in self.correspondences]}

    def __eq__(self, other):
        """Between the same pieces (by identifier and revision), saying the same."""
        if not isinstance(other, Joint):
            return NotImplemented
        return (self.piece_a == other.piece_a and self.piece_b == other.piece_b
                and self.to_data() == other.to_data())

    def __hash__(self):
        return hash((self.piece_a.identifier, self.piece_b.identifier))      # its pieces never change
