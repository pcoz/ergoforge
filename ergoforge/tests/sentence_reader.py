# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""A small reader: a statement's sentence read back into its
kind, sides, way of holding and exceptions.

Written apart from sentences.py: it imports nothing of the library. It is given the piece's literal texts
(each thing said so, and said not so, as the model holds them), as a reader who knows the piece's notions would be,
and finds every way the sentence can be read. A sentence read back more than one way, or not at all, is a fault.

A parse is a tuple: (kind, holds, this, that, exceptions), where this and that are tuples of literal texts (for "one
of" and "at least one of", this is the possibilities and that is empty; for the kinds not reasoned with, each is the
text as given), exceptions a tuple of (literal text, how the exception holds or None), and kind "pair" for a required
and sufficient pair said as one sentence.
"""
import re

ALWAYS, NORMALLY, POSSIBLY = "always", "normally", "possibly"
HOLDS_WORD = {"normally, ": NORMALLY, "possibly, ": POSSIBLY, "always, ": ALWAYS}

FOLLOWS, SUFFICIENT, REQUIRED, DEFINED, KIND, GOES, BRINGS, CANNOT = (
    "follows from", "is sufficient for", "is required for", "is defined as", "is a kind of", "goes with",
    "brings about", "cannot both be")
ONE_OF, AT_LEAST, NOT_ENOUGH, PAIR = "one of", "at least one of", "is not by itself enough for", "pair"
TEXT_KINDS = {"consists of": "consists of", "is more than": "is more than", "is less than": "is less than",
              "comes before": "comes before", "is like": "is like"}
# the kinds that keep "always, "
KEEP_ALWAYS = {KIND, ONE_OF, AT_LEAST, "must or may"} | set(TEXT_KINDS)

REF_ONE = "all of these are so"
OWN = re.compile(r"^(.*) \(an exception that holds (always|normally)\)$")


def _join_and(items):
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _splits(text, sep):
    """Every way to cut text in two at an occurrence of sep."""
    out, i = [], text.find(sep)
    while i >= 0:
        out.append((text[:i], text[i + len(sep):]))
        i = text.find(sep, i + 1)
    return out


class Reader:
    def __init__(self, lexicon):
        self.lex = sorted(set(lexicon), key=len, reverse=True)
        self.lexset = set(lexicon)

    # ------------------------------------------------ sides
    def conj(self, text):
        """Every list of literal texts that join with ", " and " and " to give text."""
        out = []

        def go(rest, got):
            for x in self.lex:
                if rest == x:
                    cand = got + [x]
                    if _join_and(cand) == text_:
                        out.append(tuple(cand))
                elif rest.startswith(x + ", ") or rest.startswith(x + " and "):
                    sep = ", " if rest.startswith(x + ", ") else " and "
                    go(rest[len(x) + len(sep):], got + [x])
        text_ = text
        go(text, [])
        return sorted(set(out))

    def semis(self, text):
        """Every list of literal texts joined by "; " that gives text."""
        out = []

        def go(rest, got):
            for x in self.lex:
                if rest == x:
                    out.append(tuple(got + [x]))
                elif rest.startswith(x + "; "):
                    go(rest[len(x) + 2:], got + [x])
        go(text, [])
        return sorted(set(out))

    def side(self, text, lists, allow_ref=True):
        """Readings of one side: inline literals; a list said where it stands ("all of these are so: x; y;"); or a
        reference to the list at the end of the sentence."""
        if allow_ref and text == REF_ONE and "one" in lists:
            return [("ref", "one")]
        if text.startswith(REF_ONE + ": ") and text.endswith(";"):
            return [("lits", x) for x in self.semis(text[len(REF_ONE) + 2:-1]) if len(x) >= 2]
        return [("lits", x) for x in self.conj(text)]

    def exceptions(self, text):
        """Readings of "E1, or E2, ..." with each exception's own way of holding."""
        out = []

        def one(t):
            m = OWN.match(t)
            got = []
            if m and m.group(1) in self.lexset:
                got.append((m.group(1), m.group(2)))
            if t in self.lexset:
                got.append((t, None))
            return got

        def go(rest, got):
            for a in one(rest):
                out.append(tuple(got + [a]))
            for left, right in _splits(rest, ", or "):
                for a in one(left):
                    go(right, got + [a])
        go(text, [])
        return sorted(set(out))

    # ------------------------------------------------ tails
    def tails(self, text):
        """(head, lists) for every way of cutting a list off the end: lists is {} or {"one": items}."""
        out = [(text, {})]
        for head, tail in _splits(text, ": "):
            for li in self.semis(tail):
                if len(li) >= 2:
                    out.append((head, {"one": li}))
        return out

    def read(self, sentence):
        results = set()
        holds, rest = ALWAYS, sentence
        said_always = False
        for w, h in HOLDS_WORD.items():
            if sentence.startswith(w):
                holds, rest, said_always = h, sentence[len(w):], (h == ALWAYS)
        self._many(rest, holds, said_always, results)
        self._texts(rest, holds, said_always, results)
        for head, lists in self.tails(rest):
            for main, exc in [(head, ())] + [(a, e) for a, b in _splits(head, ", unless ") for e in self.exceptions(b)]:
                self._two(main, exc, holds, said_always, lists, results)
        return sorted(results)

    def _many(self, rest, holds, said_always, results):
        for lead, kind in (("exactly one of these is so: ", ONE_OF), ("at least one of these is so: ", AT_LEAST)):
            if rest.startswith(lead) and (holds != ALWAYS or said_always):
                for items in self.semis(rest[len(lead):]):
                    if len(items) >= 2:
                        results.add((kind, holds, items, (), ()))

    def _texts(self, rest, holds, said_always, results):
        if holds == ALWAYS and not said_always:
            return
        if rest.startswith("as what is required or allowed: "):
            t = rest[len("as what is required or allowed: "):]
            results.add(("must or may", holds, (t,), (), ()))
        for verb in TEXT_KINDS:
            for a, b in _splits(rest, " %s " % verb):
                results.add((verb, holds, (a,), (b,), ()))

    def _two(self, main, exc, holds, said_always, lists, results):
        def add(kind, A, B, ok_holds=True):
            if not ok_holds:
                return
            if (kind in KEEP_ALWAYS) != said_always and holds == ALWAYS:
                return
            if kind not in KEEP_ALWAYS and said_always:
                return
            for ra in A:
                for rb in B:
                    refs = [x[1] for x in (ra, rb) if x[0] == "ref"]
                    if sorted(refs) != sorted(lists):
                        continue
                    a = lists[ra[1]] if ra[0] == "ref" else ra[1]
                    b = lists[rb[1]] if rb[0] == "ref" else rb[1]
                    results.add((kind, holds, tuple(a), tuple(b), tuple(exc)))
        # follows from: "if A, then B"; sufficient for: "whenever A, B"; a long A said at once and followed by
        # "; then"
        if main.startswith("if "):
            for a, b in _splits(main[len("if "):], ", then ") + _splits(main[len("if "):], " then "):
                add(FOLLOWS, self.side(a, lists), self.side(b, lists))
                # required for, with a negative conclusion: "if <not A>, then b" is A required for not b
                if b in self.plain_pos:
                    nb = (self.neg[b],)
                    A = [("lits", (self.neg[a],))] if a in self.neg else []
                    if a.startswith("not " + REF_ONE + ": ") and a.endswith(";"):
                        A = [("lits", x) for x in self.semis(a[len("not " + REF_ONE) + 2:-1]) if len(x) >= 2]
                    add(REQUIRED, A, [("lits", nb)])
        if main.startswith("whenever "):
            for a, b in _splits(main[len("whenever "):], ", "):
                if not a.endswith(";"):
                    add(SUFFICIENT, self.side(a, lists), self.side(b, lists))
            for a, b in _splits(main[len("whenever "):], " then "):
                if a.endswith(";"):
                    add(SUFFICIENT, self.side(a, lists), self.side(b, lists))
        # the pair: "B if, and only if, A"; with a negative conclusion "A if, and only if, <not b>"
        for b, a in _splits(main, " if, and only if, "):
            add(PAIR, self.side(a, lists), self.side(b, lists), holds != POSSIBLY)
            if a in self.neg and a not in self.plain_pos and not lists:
                for x in self.conj(b):
                    if all(t in self.plain_pos or t not in self.neg for t in x):
                        add(PAIR, [("lits", x)], [("lits", (a,))], holds != POSSIBLY)
        # required for: "B only if A", or with B long "all of these are so: B1; B2; and that only if A"
        for b, a in _splits(main, " only if "):
            if b.endswith(" if, and"):
                continue
            if b.endswith("; and that"):
                add(REQUIRED, self.side(a, lists), self.side(b[:-len(" and that")], lists))
            else:
                add(REQUIRED, self.side(a, lists), self.side(b, lists))
        # defined as: "'A' means that B", or with A long "the term defined is that all of these are so: ...; and it
        # means that B"
        if main.startswith("'"):
            for a, b in _splits(main[1:], "' means that "):
                add(DEFINED, self.side(a, lists, allow_ref=False), self.side(b, lists))
        if main.startswith("the term defined is that "):
            for a, b in _splits(main[len("the term defined is that "):], " and it means that "):
                if a.endswith(";"):
                    add(DEFINED, self.side(a, lists, allow_ref=False), self.side(b, lists))
        # goes with and brings about: "where A, ..."; with A long "where all of these are so: ...; ..."
        if main.startswith("where "):
            for sep, kind in ((" it is found too that ", GOES), (" that brings it about that ", BRINGS)):
                for a, b in _splits(main[len("where "):], sep):
                    if a.endswith(",") and not a.endswith(";,"):
                        add(kind, self.side(a[:-1], lists), self.side(b, lists))
                    elif a.endswith(";"):
                        add(kind, self.side(a, lists), self.side(b, lists))
        # cannot both: "it cannot be so both that A and that B", else the list form
        if main.startswith("it cannot be so both that "):
            for a, b in _splits(main[len("it cannot be so both that "):], " and that "):
                if a in self.lexset and b in self.lexset:
                    add(CANNOT, [("lits", (a,))], [("lits", (b,))])
        if main.startswith("these cannot both be so: ") and not lists:
            for a, b in _splits(main[len("these cannot both be so: "):], "; "):
                A, B = self.conj(a), self.conj(b)
                if A and B and not (len(A[0]) == 1 and len(B[0]) == 1):
                    add(CANNOT, [("lits", x) for x in A], [("lits", x) for x in B])
        # not by itself enough: "that A is not, by itself, enough to conclude that B"
        if main.startswith("that "):
            for a, b in _splits(main[len("that "):], " is not, by itself, enough to conclude that "):
                add(NOT_ENOUGH, self.side(a, lists), self.side(b, lists))
        # a kind of: each side a plain phrase or "the case where ..."
        for a, b in _splits(main, " is a kind of "):
            add(KIND, self._noun(a), self._noun(b))

    def _noun(self, text):
        out = []
        if text.startswith("the case where "):
            out += [("lits", x) for x in self.conj(text[len("the case where "):]) if not self._plain_one(x)]
        if text in self.lexset and self.plain_pos is not None and text in self.plain_pos:
            out.append(("lits", (text,)))
        return out

    plain_pos = None

    def _plain_one(self, lits):
        return len(lits) == 1 and self.plain_pos is not None and lits[0] in self.plain_pos


def reader_for(things):
    """A reader for a piece: `things` is a list of (phrase, values or None, not phrase or None) as the model holds
    them. The literal texts are made here by rule: a thing said not so uses its negative
    phrase where it has one, else "it is not so that ..."."""
    lex, plain = [], []
    for phrase, values, not_phrase in things:
        if values:
            for v in values:
                lex += ["%s is %s" % (phrase, v), "%s is not %s" % (phrase, v)]
        else:
            lex.append(phrase)
            plain.append(phrase)
            lex.append(not_phrase if not_phrase else "it is not so that %s" % phrase)
    r = Reader(lex)
    r.plain_pos = set(plain)
    r.neg = {}
    for phrase, values, not_phrase in things:
        if not values:
            n = not_phrase if not_phrase else "it is not so that %s" % phrase
            r.neg[phrase], r.neg[n] = n, phrase
    return r
