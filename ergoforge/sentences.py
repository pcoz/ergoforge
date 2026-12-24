# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Fixed templates. The same input gives the same words. No symbols and no data structures are shown to a person."""
from . import terms as T
from . import reason as R


# ---------------------------------------------------------------- small pieces of wording

def cap(s):
    return s[:1].upper() + s[1:] if s else s


def join_and(items):
    items = list(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def join_or(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " or " + items[-1]


def not_text(t):
    """A plain thing said as not so: in the thing's own negative phrase where the person gave or accepted one,
    else "it is not so that ...". An empty phrase is the person's choice of the plain way."""
    np = getattr(t, "not_phrase", None)
    return np if np else "it is not so that %s" % t.phrase


def lit_text(piece, lit):
    t = piece.thing_of(lit.h)
    if t.values:
        return "%s is %s%s" % (t.phrase, "" if lit.pos else "not ", lit.v)
    return t.phrase if lit.pos else not_text(t)


def value_text(piece, h, v):
    t = piece.thing_of(h)
    if t.values:
        return "%s is %s" % (t.phrase, v)
    return t.phrase if v else not_text(t)


# ---------------------------------------------------------------- a negative proposed by rule

_FINITE = ("is", "are", "was", "were", "has", "have", "can", "will", "must", "may", "does", "do")
_OTHER_FINITE = {"had", "did", "should", "would", "could", "might", "shall", "need", "ought", "am"}
_NEGATIVE = {"not", "no", "never", "nothing", "none", "nobody", "neither", "nor", "cannot", "nowhere", "noone"}
_JOINING = {"and", "but"}
_INSIDE = {"if", "when", "whenever", "unless", "because", "although", "though", "whether", "until", "while", "since",
           "where", "wherever", "which", "who", "whom", "whose", "than"}
_DETERMINERS = {"a", "an", "the", "any", "some", "its", "their", "his", "her", "my", "our", "your", "this", "that",
                "these", "those", "every", "each", "enough", "much", "many", "several", "few", "more", "less", "one",
                "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "twelve", "no"}
_PRONOUNS = {"it", "he", "she", "they", "we", "i", "you", "there"}
_PREPOSITIONS = {"in", "on", "at", "by", "for", "from", "to", "with", "within", "into", "onto", "of", "over", "under",
                 "before", "after", "since", "during", "without", "through", "across", "up", "down", "out", "off",
                 "again", "already", "yet", "today", "here"}
_PARTICIPLES = {"been", "done", "gone", "seen", "given", "taken", "made", "paid", "sent", "left", "kept", "held",
                "found", "told", "said", "brought", "bought", "built", "got", "gotten", "written", "broken", "chosen",
                "known", "shown", "begun", "put", "set", "let", "cut", "read", "lost", "won", "met", "sold", "spent",
                "taught", "thought", "understood", "worn", "torn", "run", "come", "become", "fallen", "grown"}
_QUANTITY = {"the", "this", "that", "these", "those", "one", "two", "three", "four", "five", "six", "seven", "eight",
             "nine", "ten", "twelve", "more", "less", "fewer", "enough", "much", "many", "several", "few", "little",
             "at", "only", "just", "exactly", "over", "under", "about", "around", "plenty"}


def _word(w):
    return w.lower().strip(".,;:!?\"()")


def propose_not(phrase):
    """A negative for a clause, by the plain rule for its first finite verb, or None.
    It proposes only; the person says whether it is how they would say it. It never guesses: a clause it
    cannot do by rule is declined.

    The first finite verb must be one of is, are, was, were, has, have, can, will, must, may, does, do, with a
    subject before it. Declined: a clause already negative; a clause with a comma, a semicolon or a colon; "and" or
    "but" after the verb, or a second finite verb, or a word that opens a clause inside it (if, when, unless,
    because, which, ...); a subject holding "and", "or", "that", "which" or such; "or" after the verb followed by a
    new subject. The rules: is, are, was, were, will, may, does, do take "not" after them; can becomes cannot; must
    becomes need not; "there is a/an/any/some X" becomes "there is no X", "there is X" with a bare noun "there is no
    X", and "there is" before a number or a word of quantity "there is not"; has and have before a determiner or a
    number become "does not have" and "do not have" (possession); before "been", or before a participle followed by
    nothing, a determiner or a preposition, they take "not" (has not been); anything else after has or have is
    declined."""
    words = " ".join(str(phrase or "").split()).split(" ")
    if not words or not words[0]:
        return None
    low = [_word(w) for w in words]
    if any(w in _NEGATIVE or w.endswith("n't") for w in low):
        return None
    if any(ch in w for w in words for ch in ",;:"):
        return None
    verbs = [i for i, w in enumerate(low) if w in _FINITE]
    if not verbs or verbs[0] == 0:
        return None
    i = verbs[0]
    before, after = low[:i], low[i + 1:]
    if set(before) & (_JOINING | _INSIDE | {"or", "that"} | _OTHER_FINITE):
        return None
    if set(after) & (set(_FINITE) | _OTHER_FINITE | _JOINING | _INSIDE):
        return None
    for j, w in enumerate(after):
        if w == "or" and j + 1 < len(after) and (after[j + 1] in _DETERMINERS or after[j + 1] in _PRONOUNS):
            return None
    v = low[i]
    nxt = after[0] if after else None
    out = list(words)
    if before == ["there"] and v in ("is", "are", "was", "were"):
        if nxt is None:
            return None
        if nxt in ("a", "an", "any", "some"):
            out[i + 1] = "no"
        elif nxt in _QUANTITY or nxt.isdigit():
            out.insert(i + 1, "not")
        else:
            out.insert(i + 1, "no")
        return " ".join(out)
    if v in ("is", "are", "was", "were", "will", "may", "does", "do"):
        if nxt is None:
            return None
        out.insert(i + 1, "not")
    elif v == "can":
        out[i] = words[i][:0] + "cannot"
    elif v == "must":
        out[i:i + 1] = ["need", "not"]
    else:                                   # has, have
        if nxt is None:
            return None
        if nxt in _DETERMINERS or nxt.isdigit():
            out[i:i + 1] = ["does" if v == "has" else "do", "not", "have"]
        elif nxt == "been" or nxt.endswith("ed") or nxt in _PARTICIPLES:
            rest = after[1:]
            if nxt != "been" and rest and not (rest[0] in _DETERMINERS or rest[0] in _PREPOSITIONS):
                return None
            out.insert(i + 1, "not")
        else:
            return None
    return " ".join(out)


def side(piece, lits):
    return join_and([lit_text(piece, l) for l in lits])


def side_noun(piece, lits):
    """A side used where the kind is said as a noun phrase. A side that is not one plain phrase is marked as a case."""
    if len(lits) == 1 and lits[0].pos and not piece.thing_of(lits[0].h).values:
        return piece.thing_of(lits[0].h).phrase
    return "the case where %s" % side(piece, lits)


def side_not(piece, lits):
    if len(lits) == 1:
        return lit_text(piece, lits[0]._replace(pos=not lits[0].pos))
    return "not all of these is so: %s" % "; ".join(lit_text(piece, l) for l in lits)


def firm_phrase(g):
    return {T.SURE: "You are sure", T.FAIRLY_SURE: "You are fairly sure", T.UNSURE: "You offer, tentatively,"}[g]


def firm_sentence(g):
    return {T.SURE: "You are sure.", T.FAIRLY_SURE: "You are fairly sure.", T.UNSURE: "You offer it tentatively."}[g]


def sources_text(owner, keys):
    return "; ".join(owner.source_phrase(k) for k in keys)


def sources_and(owner, keys):
    return join_and([owner.source_phrase(k) for k in keys])


# ---------------------------------------------------------------- statements

# A statement is said with its clauses joined as English joins them.
LONG_CONDITIONS = 2         # more than this many conditions on either side sets the sentence out with a list
LONG_CHARACTERS = 160       # or more than this many characters in the two sides together
_KEEPS_ALWAYS = (T.KIND_OF, T.ONE_OF, T.AT_LEAST_ONE) + tuple(k for k in T.NOT_REASONED if k != T.NOT_ENOUGH)


def _prefix(kind, holds):
    """How it holds, said first. "always" is left unsaid where the pattern already carries it."""
    if holds == T.ALWAYS:
        return "always, " if kind in _KEEPS_ALWAYS else ""
    return {T.NORMALLY: "normally, ", T.POSSIBLY: "possibly, "}[holds]


def _long(p, A, B):
    """Whether either side is to be set out as a list: (A listed, B listed). Where the sides are long (more than two
    conditions on either side, or more than 160 characters in the two together), each side of two or more conditions
    is listed; a side of one condition is always said in place."""
    long_ = (len(A) > LONG_CONDITIONS or len(B) > LONG_CONDITIONS
             or len(side(p, A)) + len(side(p, B)) > LONG_CHARACTERS)
    return len(A) >= 2 and long_, len(B) >= 2 and long_


def _items(p, X):
    return "; ".join(lit_text(p, l) for l in X)


def _sides(p, A, B):
    """(a, b, tail) for the definition's read-back: a listed side becomes "all of these are so", its list in tail."""
    la, lb = _long(p, A, B)
    a, b = side(p, A), side(p, B)
    if la and lb:
        return "all of these are so", "all of those are so", ": %s; and those: %s" % (_items(p, A), _items(p, B))
    if la:
        return "all of these are so", b, ": " + _items(p, A)
    if lb:
        return a, "all of these are so", ": " + _items(p, B)
    return a, b, ""


def _negative_conclusion(p, B):
    """B said with a leading "it is not so that" or a negative phrase: one plain thing held not so."""
    return len(B) == 1 and not B[0].pos and not p.thing_of(B[0].h).values


def _exceptions_text(st):
    """", unless E" or ", unless E1, or E2", each with its own way of holding where it has one."""
    if not st.exceptions:
        return ""
    return ", unless " + ", or ".join(lit_text(st.piece, e) + (" (an exception that holds %s)" % h if h else "")
                                      for (e, _), (h, _f) in zip(st.exceptions, _own(st)))


def _two_sided(kind, holds, p, A, B):
    """(the sentence before its exceptions, what comes after them) for a statement with two sides.

    The condition comes first for "follows from" and "is sufficient for". A list follows
    the words that introduce it: a long first side is set out at once, after its lead-in and before the rest
    ("if all of these are so: A1; A2; A3; then B"); a long last side stays at the end, after any exception ("then all
    of these are so, unless E: B1; B2")."""
    q = _prefix(kind, holds)
    la, lb = _long(p, A, B)
    a, b = side(p, A), side(p, B)
    A_ = "all of these are so: %s;" % _items(p, A) if la else None          # a list said where it stands
    b_end, tail = (("all of these are so", ": " + _items(p, B)) if lb else (b, ""))
    a_end, a_tail = (("all of these are so", ": " + _items(p, A)) if la else (a, ""))
    if kind in (T.FOLLOWS_FROM, T.SUFFICIENT_FOR):
        lead = "if" if kind == T.FOLLOWS_FROM else "whenever"
        if la:
            return "%s%s %s then %s" % (q, lead, A_, b_end), tail
        if kind == T.FOLLOWS_FROM:
            return "%sif %s, then %s" % (q, a, b_end), tail
        return "%swhenever %s, %s" % (q, a, b_end), tail
    if kind == T.REQUIRED_FOR:
        if _negative_conclusion(p, B):                              # the library's own rule
            bplus = lit_text(p, B[0]._replace(pos=True))
            if len(A) == 1:
                return "%sif %s, then %s" % (q, side_not(p, A), bplus), ""
            return "%sif not all of these are so: %s; then %s" % (q, _items(p, A), bplus), ""
        if lb:
            return "%sall of these are so: %s; and that only if %s" % (q, _items(p, B), a_end), a_tail
        return "%s%s only if %s" % (q, b, a_end), a_tail
    if kind == "pair":
        if _negative_conclusion(p, B):                              # the negative last
            return "%s%s if, and only if, %s" % (q, a, b), ""
        return "%s%s if, and only if, %s" % (q, b, a_end), a_tail
    if kind == T.DEFINED_AS:
        if la:
            return "%sthe term defined is that %s and it means that %s" % (q, A_, b_end), tail
        return "%s'%s' means that %s" % (q, a, b_end), tail
    if kind == T.GOES_WITH:
        if la:
            return "%swhere %s it is found too that %s" % (q, A_, b_end), tail
        return "%swhere %s, it is found too that %s" % (q, a, b_end), tail
    if kind == T.BRINGS_ABOUT:
        if la:
            return "%swhere %s that brings it about that %s" % (q, A_, b_end), tail
        return "%swhere %s, that brings it about that %s" % (q, a, b_end), tail
    if kind == T.CANNOT_BOTH:
        if len(A) == 1 and len(B) == 1:
            return "%sit cannot be so both that %s and that %s" % (q, a, b), ""
        return "%sthese cannot both be so: %s; %s" % (q, a, b), ""
    if kind == T.NOT_ENOUGH:
        if la:
            return "%sthat %s is not, by itself, enough to conclude that %s" % (q, A_, b_end), tail
        return "%sthat %s is not, by itself, enough to conclude that %s" % (q, a, b_end), tail
    if kind == T.KIND_OF:
        return "%s%s is a kind of %s" % (q, side_noun(p, A), side_noun(p, B)), ""
    raise ValueError(kind)


def pair_said(r, s):
    """Whether a pair is said as one sentence: not where both sides are negative, nor, with a negative
    conclusion, where either side is long; nor where the side said first is a long list."""
    p = r.piece
    la, lb = _long(p, r.this, r.that)
    if _negative_conclusion(p, r.that):
        return not (any(not l.pos for l in r.this) or la or lb or len(side(p, r.this)) + len(side(p, r.that)) >
                    LONG_CHARACTERS)
    return not lb


def statement_body(st):
    """What the statement says, without who holds it: lower case, no full stop."""
    p = st.piece
    k = st.kind
    if k in T.LIT_SIDED:
        head, tail = _two_sided(k, st.holds, p, st.this, st.that)
        return head + _exceptions_text(st) + tail
    q = _prefix(k, st.holds)
    if k == T.ONE_OF:
        body = "exactly one of these is so: %s" % "; ".join(lit_text(p, l) for l in st.among)
    elif k == T.AT_LEAST_ONE:
        body = "at least one of these is so: %s" % "; ".join(lit_text(p, l) for l in st.among)
    elif k == T.MUST_OR_MAY:
        body = "as what is required or allowed: %s%s" % (st.this, (" " + st.that) if st.that else "")
    else:
        verb = {T.CONSISTS_OF: "consists of", T.MORE_THAN: "is more than", T.LESS_THAN: "is less than",
                T.COMES_BEFORE: "comes before", T.IS_LIKE: "is like"}[k]
        body = "%s %s %s" % (st.this, verb, st.that)
    return q + body + _exceptions_text(st)


# ---------------------------------------------------------------- one thought, one sentence

def _pairable(st):
    return st.kind in (T.REQUIRED_FOR, T.SUFFICIENT_FOR) and st.holds in (T.ALWAYS, T.NORMALLY)


def _exc_key(st):
    return tuple(sorted((e, u, h, f) for (e, u), (h, f) in zip(st.exceptions, _own(st))))


def same_four(r, s):
    """Whether a required-for and a sufficient-for are one thought: the same sides (and the same exceptions), held the
    same way, on the same sources, equally firmly."""
    return (_pairable(r) and _pairable(s) and {r.kind, s.kind} == {T.REQUIRED_FOR, T.SUFFICIENT_FOR}
            and sorted(r.this) == sorted(s.this) and sorted(r.that) == sorted(s.that) and r.holds == s.holds
            and set(r.on) == set(s.on) and r.held == s.held and _exc_key(r) == _exc_key(s))


def pairs(piece):
    """The pairs said as one sentence: [(the required-for, the sufficient-for)], in the order of the first member.
    Each statement is in at most one pair, with the first later statement that matches it. Found when sentences are
    made; nothing in the model changes."""
    out, used = [], set()
    sts = list(piece.statements)
    for i, a in enumerate(sts):
        if a.number in used or not _pairable(a):
            continue
        for b in sts[i + 1:]:
            if b.number not in used and same_four(a, b):
                pr = (a, b) if a.kind == T.REQUIRED_FOR else (b, a)
                if not pair_said(*pr):
                    continue
                used |= {a.number, b.number}
                out.append(pr)
                break
    return out


def partner(st):
    """The other member of the pair a statement is in, or None."""
    for r, s in pairs(st.piece):
        if st is r:
            return s
        if st is s:
            return r
    return None


def _pair_numbers(r, s):
    return tuple(sorted((r.number, s.number)))


def pair_body(r, s):
    """The pair said as one sentence: "B if, and only if, A". Lower case, no full stop."""
    head, tail = _two_sided("pair", r.holds, r.piece, r.this, r.that)
    return head + _exceptions_text(r) + tail


def pair_say(r, s):
    a, b = _pair_numbers(r, s)
    out = "Statements %d and %d: %s, on %s, that %s." % (a, b, firm_phrase(r.held), sources_and(r.piece, r.on),
                                                       pair_body(r, s))
    for (e, _), (_h, f) in zip(r.exceptions, _own(r)):
        if f:
            out += " " + _EXC_FIRM[f] % lit_text(r.piece, e)
    return out


def pair_means(r, s):
    """What the pair means, said once; nothing in it denies what either member says."""
    p = r.piece
    a, b, na, nb = side(p, r.this), side(p, r.that), side_not(p, r.this), side_not(p, r.that)
    if r.holds == T.ALWAYS:
        m = "whenever %s, %s; and whenever %s, %s. I will conclude each every time." % (a, b, na, nb)
    else:
        m = ("where %s, I will conclude that %s; and where %s, I will conclude that %s; each unless something in "
             "the case goes against it." % (a, b, na, nb))
    text = "This means: " + m
    extra = _exception_lines(r)
    if extra:
        text += " " + " ".join(extra)
    return text + "\nIt does not mean that either brings the other about."


def _own(st):
    """For each exception, (how it holds, how firmly) said of it alone, or None for each."""
    own = tuple(getattr(st, "exception_own", ()) or ())
    return own if len(own) == len(st.exceptions) else ((None, None),) * len(st.exceptions)


_EXC_FIRM = {T.SURE: "You are sure of the exception where %s.", T.FAIRLY_SURE: "You are fairly sure of the exception "
             "where %s.", T.UNSURE: "You offer the exception where %s tentatively."}


def statement_say(st):
    body = statement_body(st)
    if body.startswith("that "):                    # never "that that ..."
        out = "%s, on %s, of this: %s." % (firm_phrase(st.held), sources_and(st.piece, st.on), body)
    else:
        out = "%s, on %s, that %s." % (firm_phrase(st.held), sources_and(st.piece, st.on), body)
    for (e, _), (_h, f) in zip(st.exceptions, _own(st)):
        if f:
            out += " " + _EXC_FIRM[f] % lit_text(st.piece, e)
    return out


def _means_pair(st):
    p = st.piece
    k, h = st.kind, st.holds
    if k == T.NOT_ENOUGH:
        a, b, nb = side(p, st.this), side(p, st.that), side_not(p, st.that)
        return ("that %s, by itself, does not settle that %s: where %s, and nothing else is known, I will not "
                "conclude from it that %s. It puts no condition on what is so. I take it down and keep it, and I check "
                "it against your other statements; I do not otherwise reason with it in this first build, and every "
                "answer will list it among what I did not take into account." % (a, b, a, b),
                "that, where %s, %s; or that it has no bearing on whether %s." % (a, nb, b))
    if k not in T.REASONED:
        return ("I have taken this down and will keep it. In this first build I do not reason with statements of this "
                "kind, and every answer will list it among what I did not take into account.",
                "that I have understood what follows from it.")
    if h == T.POSSIBLY:
        if k in T.TWO_SIDED and k != T.CANNOT_BOTH:
            w = "%s, together with %s" % (side(p, st.this), side(p, st.that))
        else:
            w = statement_body(st)[len("possibly, "):]
        return ("that this can be so: %s. I will not conclude anything from it, and I will tell you if the rest of "
                "what you have said rules it out." % w,
                "that it is so, or that anything follows from it.")
    unless = ", unless something in the case goes against it" if h == T.NORMALLY else ""
    if k in T.TWO_SIDED:
        A, B = st.this, st.that
        a, b, na, nb = side(p, A), side(p, B), side_not(p, A), side_not(p, B)
    if k in (T.FOLLOWS_FROM, T.SUFFICIENT_FOR, T.KIND_OF):
        if h == T.ALWAYS:
            m = "whenever %s, %s. I will conclude it every time." % (a, b)
        else:
            m = "where %s, I will conclude that %s%s." % (a, b, unless)
        n = "that, where %s, %s. And it does not mean that, where %s, %s." % (b, a, na, nb)
    elif k == T.REQUIRED_FOR:
        if h == T.ALWAYS:
            m = "where %s, %s. So where %s, %s." % (b, a, na, nb)
        else:
            m = "where %s, I will conclude that %s%s." % (na, nb, unless)
        n = "that, where %s, %s: it says only that the one is needed for the other." % (a, b)
    elif k == T.DEFINED_AS:
        m = _definition_means(st, unless)
        n = "that either brings the other about."
    elif k == T.GOES_WITH:
        if h == T.ALWAYS:
            m = "where %s, %s." % (a, b)
        else:
            m = "where %s, I will conclude that %s%s." % (a, b, unless)
        n = ("that, where %s, %s; or that either produces the other. Nothing follows from it about what would "
             "happen if either were changed." % (b, a))
    elif k == T.BRINGS_ABOUT:
        m = ("where %s, %s%s; and making it so that %s, or preventing it, bears on whether %s."
             % (a, b, unless, a, b))
        n = "that, where %s, %s." % (b, a)
    elif k == T.CANNOT_BOTH:
        m = "if one is so, the other is not%s: where %s, %s; and where %s, %s." % (unless, a, nb, b, na)
        n = "that one of the two must be so."
    elif k == T.ONE_OF:
        m = ("exactly one of them is so%s. Where one is so, the others are not; where all but one are ruled out, "
             "the last is so." % unless)
        n = "which one it is."
    else:
        m = "one or more of them is so%s. Where all but one are ruled out, the last is so." % unless
        n = "that only one of them is so."
    return m, n


def _definition_means(st, unless):
    """A definition read back: the term defined in the first sentence, then each direction once, in a sentence of its
    own, and never the full list of conditions twice in one sentence."""
    p = st.piece
    A, B = st.this, st.that
    a, b, tail = _sides(p, A, B)
    na, nb = side_not(p, A), side_not(p, B)
    if not tail:
        return ("the term defined is '%s'; what defines it is that %s. Where %s, %s%s. And where %s, %s%s. Where "
                "either is not so, neither is the other: where %s, %s; and where %s, %s." % (
                    a, b, b, a, unless, a, b, unless, na, nb, nb, na))
    if a == "all of these are so":
        return ("the term defined is that all of these are so%s. What defines it is that %s. Where %s, all of them "
                "are so%s. And where all of them are so, %s%s. Where any one of them is not so, %s; and where %s, not "
                "all of them are so." % (tail, b, b, unless, b, unless, nb, nb))
    if b == "all of these are so":
        return ("the term defined is '%s'; what defines it is that all of these are so%s. Where all of them are so, "
                "%s%s. And where %s, all of them are so%s. Where any one of them is not so, %s; and where %s, not all "
                "of them are so." % (a, tail, a, unless, a, unless, na, na))
    return ("the term defined is that everything in the first list is so, and what defines it is that everything in "
            "the second list is so%s. Where everything in the second list is so, everything in the first is so%s. And "
            "where everything in the first list is so, everything in the second is so%s. Where not everything in "
            "either list is so, not everything in the other is so either." % (tail, unless, unless))


def definition_directions(st):
    """For a definition held always or normally: which side is the term defined, its two directions
    as two sentences, and the reversal in words. None for any other statement."""
    if st.kind != T.DEFINED_AS or st.holds == T.POSSIBLY:
        return None
    p = st.piece
    a, b = side(p, st.this), side(p, st.that)
    unless = ", unless something in the case goes against it" if st.holds == T.NORMALLY else ""
    return {
        "term": "The term defined is the first part: %s. What defines it is the second: %s." % (a, b),
        "directions": ["Where %s, %s%s." % (b, a, unless), "Where %s, %s%s." % (a, b, unless)],
        "reverse": ("If you meant it the other way round, that %s is defined as %s, choose Not quite and put each part "
                    "in the other's place." % (side_noun(p, st.that), side_noun(p, st.this))),
    }


def statement_means(st):
    m, n = _means_pair(st)
    extra = _exception_lines(st)
    text = "This means: " + m
    if extra:
        text += " " + " ".join(extra)
    other = partner(st) if st.piece is not None else None
    if other is not None:
        # a member of a pair read back alone: nothing in it denies what the other member says
        r, s = (st, other) if st.kind == T.REQUIRED_FOR else (other, st)
        return text + "\nWith statement %d, it says: %s." % (other.number, cap(pair_body(r, s)))
    text += "\nIt does not mean " + n
    return text


def _exception_lines(st):
    p = st.piece
    extra = []
    for (e, u), (oh, of) in zip(st.exceptions, _own(st)):
        et = lit_text(p, e)
        extra.append("Where %s, the statement does not apply." % et)
        if oh or of:
            how = ("You hold that exception %s" % oh) if oh else "That exception holds as the statement does"
            firm = {T.SURE: "you are sure of it", T.FAIRLY_SURE: "you are fairly sure of it",
                    T.UNSURE: "you offer it tentatively"}.get(of, "you hold it as firmly as the statement")
            parts = (["is held no more firmly than you hold the exception"] if of else []) + (
                ["holds at most normally"] if oh == T.NORMALLY else [])
            extra.append("%s, and %s, apart from the statement itself. Wherever the exception is so, I set the statement "
                         "aside.%s" % (how, firm, (" An answer that rests on the exception %s." % ", and ".join(parts))
                                       if parts else ""))
        if u == T.TAKE_AS_NOT:
            extra.append("Where I do not know whether %s, I will take it that it is not so, and I will say that I did." % et)
        else:
            extra.append("Where I do not know whether %s, I will hold the conclusion back until I know." % et)
    return extra


# ---------------------------------------------------------------- a case

def particular_body(case, p):
    return cap(lit_text(case.piece, p.lit)) + "."


def case_say(case):
    lines = ["For this case (%s):" % case.about]
    for p in case.particulars:
        lines.append("  %s   (%s)   %s" % (particular_body(case, p), sources_text(case, p.on), firm_sentence(p.held)))
    for g in getattr(case, "amounts", []):
        lines.append("  %s: %s.   (%s)   %s" % (cap(case.piece.amount_of(g.handle).phrase), given_text(case.piece, g),
                                                sources_text(case, g.on), firm_sentence(g.held)))
    for u in case.unfitting:
        lines.append('  "%s"   (%s)   %s   No notion of the piece covers this.' % (u.text, sources_text(case, u.on), firm_sentence(u.held)))
    if len(lines) == 1:
        lines.append("  Nothing yet.")
    return "\n".join(lines)


# ---------------------------------------------------------------- the whole piece read back

def _count(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


def statement_lines(piece):
    """The piece's statements as listed: two lines for each, and one entry for a pair said as one sentence, at the
    place of its first member, numbered with both numbers."""
    out = []
    joint = {}
    for r, s in pairs(piece):
        a, b = _pair_numbers(r, s)
        joint[a], joint[b] = (r, s), None
    for st in piece.statements:
        if st.number in joint:
            if joint[st.number] is None:
                continue
            r, s = joint[st.number]
            out.append("  %d and %d. %s." % (_pair_numbers(r, s) + (cap(pair_body(r, s)),)))
        else:
            out.append("  %d. %s." % (st.number, cap(statement_body(st))))
        tail = "" if st.reasoned() else "   (Taken down and kept. I do not reason with this kind in this first build.)"
        out.append("        (%s)   %s%s" % (sources_text(piece, st.on), firm_sentence(st.held), tail))
    return out


def piece_say(piece, case=None, notes=True):
    """The whole piece read back. With notes=False, without the read-back's notes at the end."""
    out = []
    head = "You have told me %s about %s" % (_count(len(piece.statements), "thing", "things"), piece.about)
    if case is not None:
        head += ", and %d about this case" % (len(case.particulars) + len(case.unfitting) + len(getattr(case, "amounts", [])))
    out.append(head + ".")
    out.append("")
    out += statement_lines(piece)
    worked = [t for t in piece.things if getattr(t, "limit", None) is not None]
    if worked:
        out.append("")
        out.append("Worked out from amounts, and never by me alone: each is checked by certified-maths.")
        out += ["  %s." % cap(limit_text(piece, t)) for t in worked]
    if getattr(piece, "definitions", None):
        out.append("")
        out.append("Amounts worked out from other amounts:")
        out += ["  %d. %s" % (d.number, d.say()) for d in piece.definitions]
    if piece.not_understood_items:
        out.append("")
        out.append("You told me %s that I could not take in. I have kept %s in your words:" % (
            _count(len(piece.not_understood_items), "thing", "things"),
            "it" if len(piece.not_understood_items) == 1 else "them"))
        have = {s.number for s in piece.statements}
        for n in piece.not_understood_items:
            about = "   (about statement %d)" % n.about if n.about else ""
            if n.about and n.about not in have:
                about = "   (about statement %d, which you removed)" % n.about
            out.append('  "%s"%s' % (n.text, about))
    if piece.leaving_out:
        out.append("")
        out.append("You are deliberately leaving out: %s." % "; ".join(piece.leaving_out))
    if case is not None:
        out.append("")
        out.append(case_say(case))
    if not notes:
        return "\n".join(out)
    notes = piece.check(case)
    if notes.items:
        out.append("")
        out.append(notes.say())
    return "\n".join(out)


# ---------------------------------------------------------------- joints

def correspondence_body(joint, c):
    pa, pb = joint.piece_a, joint.piece_b
    a = "%s (%s)" % (lit_text(pa, c.a), pa.about)
    b = "%s (%s)" % (lit_text(pb, c.b), pb.about)
    if c.how == T.A_GIVES_B:
        body, open_ = "whenever %s, %s" % (a, b), "whether, where %s, %s" % (b, a)
    elif c.how == T.B_GIVES_A:
        body, open_ = "whenever %s, %s" % (b, a), "whether, where %s, %s" % (a, b)
    elif c.how == T.EACH_EXACTLY:
        body, open_ = "each is so exactly when the other is: %s; %s" % (a, b), None
    elif c.how == T.NOT_BOTH:
        body, open_ = "these cannot both be so: %s; %s" % (a, b), "that one of them must be so"
    else:
        body, open_ = "these look alike and do not correspond: %s; %s" % (a, b), None
    if c.only_when is not None:
        side_, lit = c.only_when
        pw = pa if side_ == "a" else pb
        body = "where %s (%s), %s" % (lit_text(pw, lit), pw.about, body)
    return body, open_


def correspondence_say(joint, c):
    body, open_ = correspondence_body(joint, c)
    out = ["%s that %s." % (firm_phrase(c.held), body)]
    if c.how == T.LOOK_ALIKE_ONLY:
        out.append("I will carry nothing between them.")
    elif open_ is not None:
        out.append("This does not say %s. I will leave that open." % open_)
    out.append("Why: %s." % c.why.rstrip("."))
    out.append("What may be carried across: %s." % "; and ".join(c.carries))
    return " ".join(out)


def joint_say(joint):
    out = ['The joint by %s between "%s" and "%s":' % (joint.by, joint.piece_a.about, joint.piece_b.about)]
    for c in joint.correspondences:
        out.append("  %d. %s" % (c.number, correspondence_say(joint, c)))
    if not joint.correspondences:
        out.append("  Nothing corresponds yet.")
    return "\n".join(out)


# ---------------------------------------------------------------- answers

def figure_text(q, unit):
    from . import amounts as A
    if unit == A.DATE:
        return A.show_date(q)
    return A.show_figure(q) + (" " + unit if unit else "")


def given_text(piece, g):
    unit = piece.amount_of(g.handle).unit
    if g.low == g.high:
        return figure_text(g.low, unit)
    return "between %s and %s" % (figure_text(g.low, unit), figure_text(g.high, unit))


def side_text(piece, terms):
    from . import amounts as A
    out = ""
    for q, h, u in terms:
        size = abs(q)
        if h is None:
            what = A.show_figure(size) + (" " + u if u else "")
        elif size == 1:
            what = piece.amount_of(h).phrase
        elif size < 1 and "/" not in A.show_figure(100 * size):
            # a part of an amount is read back as a percentage of it ("20% of the price"), where the percentage
            # can be written out in full; a multiple of one or more, and a part such as a third, as "times"
            what = A.show_figure(100 * size) + "% of " + piece.amount_of(h).phrase
        else:
            what = A.show_figure(size) + " times " + piece.amount_of(h).phrase
        out += (" less " if q < 0 else " plus ") + what if out else ("minus " if q < 0 else "") + what
    return out


def limit_text(piece, t):
    """How a limit is read back: the thing, and the comparison it stands for."""
    return "%s: worked out, and so exactly when %s is %s %s" % (
        t.phrase, side_text(piece, t.limit.left), t.limit.how, side_text(piece, t.limit.right))


def definition_text(piece, d):
    """A definition as it reads inside a sentence."""
    return "%s is worked out as %s" % (d.amount, side_text(piece, d.terms))


def worked_out_body(system, m):
    p = system.pieces[m.owner]
    if m.kind == "worked out":
        return lit_text(p, m.obj.lits[0])
    if getattr(m.obj, "disagrees", None) is not None:
        return "the amounts given do not agree with how %s is worked out" % p.amount_of(m.obj.disagrees).phrase
    return "these cannot all be: " + "; ".join(lit_text(p, l) for l in m.obj.lits)


def worked_out_from(system, m):
    p, case = system.pieces[m.owner], system.cases.get(m.owner)
    used = "; ".join("%s, %s (%s; %s)" % (p.amount_of(g.handle).phrase, given_text(p, g), sources_text(case, g.on),
                                          g.held) for g in m.obj.used)
    defined = getattr(m.obj, "defined", ())
    if defined:
        used += ("; " if used else "") + "; ".join("%s (statement %d; %s; %s)" % (
            definition_text(p, d), d.number, sources_text(p, d.on), d.held) for d in defined)
    if m.kind == "worked out":
        t = p.thing_of(m.obj.lits[0].h)
        return "worked out, from %s; the limit is %s %s" % (used or "the figures alone", t.limit.how,
                                                            side_text(p, t.limit.right))
    return "by the arithmetic of the amounts" + ("; from " + used if used else "; whatever they are")


def _member(system, mid, many):
    """(what it says, where it comes from) for a member of a line of reasoning."""
    m = system.by_id[mid]
    if m.kind == "statement":
        st = m.obj
        p = system.pieces[m.owner]
        where = 'statement %d%s' % (st.number, ' of "%s"' % p.about if many else "")
        return cap(statement_body(st)) + ".", "%s; %s; %s" % (where, sources_text(p, st.on), st.held)
    if m.kind == "particular":
        case = system.cases[m.owner]
        where = "this case" if not many else 'the case in "%s"' % system.pieces[m.owner].about
        return particular_body(case, m.obj), "%s; %s; %s" % (where, sources_text(case, m.obj.on), m.obj.held)
    if m.kind in ("worked out", "arithmetic"):
        return cap(worked_out_body(system, m)) + ".", worked_out_from(system, m)
    if m.kind == "observation":
        return cap(lit_text(system.pieces[m.owner], m.obj)) + ".", "what was observed, taken as so for this question"
    ji = m.owner[1]
    joint = [j for i, j, _, _ in system.joints if i == ji][0]
    body, _ = correspondence_body(joint, m.obj)
    return cap(body) + ".", "the joint by %s; %s" % (joint.by, m.obj.held)


def _inline(system, mid):
    """A member as it reads inside a sentence: no capital, no full stop."""
    m = system.by_id[mid]
    if m.kind == "statement":
        return statement_body(m.obj)
    if m.kind == "particular":
        return lit_text(system.pieces[m.owner], m.obj.lit) + " (this case)"
    if m.kind in ("worked out", "arithmetic"):
        return worked_out_body(system, m) + (" (worked out)" if m.kind == "worked out" else " (by the arithmetic)")
    if m.kind == "observation":
        return lit_text(system.pieces[m.owner], m.obj) + " (what was observed)"
    ji = m.owner[1]
    joint = [j for i, j, _, _ in system.joints if i == ji][0]
    return correspondence_body(joint, m.obj)[0] + " (the joint)"


def _thing_text(system, t, v):
    pi, h = t
    return value_text(system.pieces[pi], h, v)


def _key_text(system, key, holders, many):
    pi, k = key
    p = system.pieces[pi]
    if k[0] == "presumed not so":
        t = p.thing_of(k[1].h)
        if k[1].pos and not t.values and getattr(t, "not_phrase", None):
            return "the presumption that %s" % t.not_phrase
        return "the presumption that it is not so that %s" % lit_text(p, k[1])
    nums = sorted(i[2] for i in holders.get(key, []))
    st = p.statement(nums[0])
    where = join_and(["statement %d" % n for n in nums]) + (' of "%s"' % p.about if many else "")
    if k[0] == "presumed":
        return "%s (%s), as applied with its exception taken as not so" % (where, statement_body(st))
    return "%s (%s)" % (where, statement_body(st))


def _outcome_words(a):
    o, h = a.outcome, a.holds
    if o == T.FOLLOWS:
        return "YES." if h == T.ALWAYS else "YES, in the normal course."
    if o == T.DENIAL_FOLLOWS:
        return "NO." if h == T.ALWAYS else "NO, in the normal course."
    if o == T.OPEN:
        return "NOT SETTLED."
    return o


def _question_text(a):
    q, sysm = a.question, a.system
    p = sysm.pieces[0]
    if a.form == "what if":
        cpi, clit = a.whatif["change"] if a.whatif else (0, None)
        ch = lit_text(sysm.pieces[cpi], clit) if clit is not None else str(q.change)
        return "What if %s: would it be so that %s?" % (ch, lit_text(p, a.target[1]))
    if a.form == "what could account for it":
        return "What could account for this: %s?" % lit_text(p, a.target[1])
    if a.target is None or (a.values is not None and a.form == "is it so"):
        return "Which of its values does %s take?" % p.thing_of(a.target_thing[1]).phrase
    t = lit_text(p, a.target[1])
    if a.form == "is it so":
        return "Is it so that %s?" % t
    if a.form == "could it be":
        return "Could it be so that %s?" % t
    if a.form == "why":
        return ("Why is it so that %s?" if q.so else "Why is it not so that %s?") % t
    return "What would settle whether %s?" % t


# said where the search for the sets that cannot stand stopped at its bound, in the world as given or a changed one
_CLASHES_STOPPED = ("  I stopped before finding every set that cannot stand: the search reached its limit of %s.  "
                    "There may be others.")


def answer_say(a):
    sysm = a.system
    many = len(sysm.pieces) > 1
    p = sysm.pieces[0]
    out = []
    where = 'standing in "%s" (%s)' % (p.about, p.by)
    if a.examined.get("across"):
        where += ", and taking the other pieces into account through the joints"
    out.append("ASKED, %s:   %s" % (where, _question_text(a)))
    for pi in sorted(sysm.cases):
        c = sysm.cases[pi]
        if c is None:
            continue
        parts = [lit_text(c.piece, x.lit) for x in c.particulars] + ['"%s"' % u.text for u in c.unfitting]
        label = "This case" if pi == 0 else 'The case in "%s"' % sysm.pieces[pi].about
        parts += ["%s, %s" % (c.piece.amount_of(g.handle).phrase, given_text(c.piece, g))
                  for g in getattr(c, "amounts", [])]
        out.append("%s:   %s: %s." % (label, c.about, "; ".join(parts) if parts else "nothing given"))
    out.append("")
    holder = "As these pieces hold, through the joints:" if many else "As this piece holds:"
    o = a.outcome
    if o in (T.PIECE_WANTING, T.CONTRADICTION) and a.form == "what if" and a.explanation:
        # the piece and the case stand as given; the changed world does not
        cpi, clit = a.whatif["change"]
        out.append("No answer is given.  %s" % a.explanation.replace("  ", " ").replace(". ", ".  "))
        for s in a.clashes:
            out.append("  These cannot all stand with it made so that %s:" % lit_text(sysm.pieces[cpi], clit))
            for mid in sorted(s):
                body, prov = _member(sysm, mid, many)
                out.append("    %s   (%s)" % (body, prov))
        out.append("  This is a finding about the %s, not about the case as given." % (
            "pieces and the joints" if o == T.CONTRADICTION else "piece"))
        if not a.clashes_complete:
            out.append(_CLASHES_STOPPED % R.steps_words(R.CLASH_STEP_LIMIT))
    elif o in (T.PIECE_WANTING, T.CONTRADICTION):
        owners = sorted({sysm.by_id[m].owner for s in a.clashes for m in s if isinstance(sysm.by_id[m].owner, int)})
        if o == T.PIECE_WANTING and owners and owners != [0]:
            # the sets at fault lie, wholly or partly, in pieces other than the one stood in: name those
            cased = any(sysm.cases.get(pi) is not None for pi in owners)
            out.append("No answer is given.  This is a finding about %s%s." % (
                ("the piece " if len(owners) == 1 else "the pieces ") + join_and(
                    ['"%s"' % sysm.pieces[pi].about for pi in owners]),
                "" if not cased else " and its case" if len(owners) == 1 else " and their cases"))
        elif o == T.PIECE_WANTING:
            out.append("No answer is given.  This is a finding about the piece and the case.")
        else:
            out.append("No answer is given.  The pieces and the joints cannot all stand together.  "
                       "This is a finding about the joints and the pieces, not about either piece alone.")
        for s in a.clashes:
            out.append("  These cannot all stand:")
            for mid in sorted(s):
                body, prov = _member(sysm, mid, many)
                out.append("    %s   (%s)" % (body, prov))
        out.append("  One of these, or a particular of the case, needs to change.")
        if not a.clashes_complete:
            out.append(_CLASHES_STOPPED % R.steps_words(R.CLASH_STEP_LIMIT))
    elif a.form == "what could account for it" and o == T.NOT_LICENSED:
        _accounts_refused(a, out)
    elif o == T.ACCOUNTS:
        _accounts_body(a, out)
    elif o == T.NOT_LICENSED:
        out.append("This piece cannot say.")
        cpi, clit = a.whatif["change"]
        ch = sysm.pieces[cpi].thing_of(clit.h).phrase
        kinds = []
        for owner, num in a.whatif["mentions"]:
            st = sysm.pieces[owner].statement(num)
            kinds.append((num, T.KIND_PLAIN.get(st.kind, st.kind)))
        if kinds:
            ks = sorted({k for _, k in kinds})
            out.append("  Its statements that mention \"%s\" (%s) say %s.  None says what brings it about." % (
                ch, join_and(["statement %d" % n for n, _ in kinds]), join_and(ks)))
        else:
            out.append("  Nothing in it mentions \"%s\"." % ch)
        if a.whatif.get("blocked by joint"):
            out.append("  A joint links them, but it is not declared to carry what brings about what.")
        out.append("  A question about what would be different needs a statement of that kind.")
    elif o == T.NOT_REACHED:
        out.append("Not reached.  %s" % a.explanation)
        out.append("  This is not the same as \"does not follow\".")
    else:
        out.append("%s   %s" % (holder, _answer_head(a)))
        _answer_body(a, out, many)
    out.append("")
    _not_taken_in(a, out)
    _examined(a, out)
    _findings(a, out)
    if o in (T.FOLLOWS, T.DENIAL_FOLLOWS) and a.presumed and a.form != "could it be":
        for pr in a.presumed:
            e = lit_text(sysm.pieces[pr["key"][0]], pr["key"][1][1])
            out.append("")
            out.append('Had you chosen "hold the conclusion back" for that exception, the answer would have been:')
            alt = pr["if held back"]
            fake = type("X", (), {"outcome": alt[0], "holds": alt[1]})
            words = _outcome_words(fake)
            if alt[0] == T.OPEN:
                words += "  It would turn on whether %s, which is not recorded." % e
            out.append("  " + words)
    return "\n".join(out)


def _accounts_refused(a, out):
    """NOT_LICENSED for "what could account for it?"."""
    sysm = a.system
    p = sysm.pieces[0]
    info = a.accounting
    obs = info["observation"]
    out.append("This piece cannot say.")
    out.append("  It holds nothing about what brings it about that %s." % lit_text(p, obs))
    off = sorted(sysm.by_id[i].obj.number for i, _ in info["off"])
    nums = [n for n in info["mentions"] if n not in off]
    if nums:
        kinds = sorted({T.KIND_PLAIN.get(p.statement(n).kind, p.statement(n).kind) for n in nums})
        out.append('  Its statements that mention "%s" (%s) say %s.' % (
            p.thing_of(obs.h).phrase, join_and(["statement %d" % n for n in nums]), join_and(kinds)))
    for i, excs in info["off"]:
        out.append("  Statement %d says what brings it about, but it does not apply in this case, because %s." % (
            sysm.by_id[i].obj.number, join_and([lit_text(p, e) for e in excs])))
    for n in info["possibly"]:
        out.append("  Statement %d says only that it can be brought about so; that supplies no account." % n)
    out.append("  An account needs a statement of what brings it about, held always or normally.")


def _stands_words(st):
    word, h = st
    if word == "so":
        return "it is so, always" if h == T.ALWAYS else "it is so, in the normal course"
    if word == "can":
        return "it can be so"
    return "it is ruled out"


def _route_lines(a, r, out, indent):
    sysm = a.system
    p = sysm.pieces[0]
    for mid in r.mids:
        body, prov = _member(sysm, mid, False)
        out.append("%s%s   (%s)" % (indent, body, prov))
    if r.holds == T.ALWAYS:
        out.append("%sHow it holds:   Always.  Every statement it runs through holds always, without exception." % indent)
    else:
        sts = [sysm.by_id[m].obj for m in r.mids]
        normal = [st.number for st in sts if st.holds == T.NORMALLY]
        excs = [st.number for st in sts if st.exceptions]
        why = []
        if normal:
            why.append(("statement %d holds" % normal[0]) if len(normal) == 1 else
                       "statements %s hold" % join_and([str(n) for n in normal]))
            why[-1] += " only normally"
        if excs:
            why.append(("statement %d has an exception" % excs[0]) if len(excs) == 1 else
                       "statements %s have exceptions" % join_and([str(n) for n in excs]))
        out.append("%sHow it holds:   Normally.  %s." % (indent, cap(";  ".join(why))))
    for mid, e in r.unknown:
        out.append("%sIt stands only if %s.  That is not known." % (indent, lit_text(p, e._replace(pos=not e.pos))))
    out.append("%sHow firmly:   %s." % (indent, cap(r.firmness)))


def _account_block(a, n, acc, out):
    sysm = a.system
    p = sysm.pieces[0]
    out.append("  Account %d:   %s." % (n, join_and([lit_text(p, l) for l in acc.members])))
    if len(acc.routes) == 1:
        out.append("    Through:")
        _route_lines(a, acc.routes[0], out, "      ")
    else:
        out.append("    It runs through %d sets of statements.  They are shown apart and not combined." % len(acc.routes))
        for k, r in enumerate(acc.routes, 1):
            out.append("    Route %d:" % k)
            _route_lines(a, r, out, "      ")
    out.append("    In this case:   %s." % cap(_stands_words(acc.stands)))
    if len(acc.members) > 1:
        out.append("    Of its parts, in this case:   %s." % ";  ".join(
            "%s: %s" % (lit_text(p, l), _stands_words(s)) for l, s in acc.parts))
    if acc.ruled_out_by:
        out.append("    What rules it out:   %s." % ";  or  ".join(
            ";  ".join(_inline(sysm, m) for m in s) for s in acc.ruled_out_by))


def _accounts_body(a, out):
    """ACCOUNTS: the answer to "what could account for it?"."""
    sysm = a.system
    p = sysm.pieces[0]
    info = a.accounting
    live = [x for x in a.accounts if x.stands[0] != "ruled out"]
    out.append("Taken as observed, for this question:   %s." % lit_text(p, info["observation"]))
    out.append("")
    if a.accounts:
        out.append("As this piece holds:   These could account for it, through what the piece says brings about what.")
    else:
        out.append("As this piece holds:   Nothing in the piece accounts for it, through what it says brings about what.")
    if not info["complete"]:
        out.append("  The method did not reach every account.  Those shown are the ones it found; this is not "
                   "\"there are no others\".")
    n = 0
    for acc in live:
        n += 1
        out.append("")
        _account_block(a, n, acc, out)
    if len(live) < len(a.accounts):
        out.append("")
        out.append("Ruled out in this case:")
        for acc in a.accounts[len(live):]:
            n += 1
            out.append("")
            _account_block(a, n, acc, out)
    out.append("")
    if info["must"]:
        out.append("As this piece holds it, one of these must be so.")
    else:
        out.append("The piece does not say that nothing else brings this about; it may be so for a reason the piece "
                   "does not hold.")
    if info["apart"] is not None:
        out.append("")
        if not info["apart"]:
            out.append("What would tell them apart:   no single thing that is not known.")
        else:
            out.append("What would tell them apart:")
            for t, per_value in info["apart"]:
                parts = []
                for v, gone in per_value:
                    if not gone:
                        what = "none of them"
                    elif len(gone) == 1:
                        what = "account %d" % gone[0]
                    else:
                        what = "accounts %s" % join_and([str(g) for g in gone])
                    parts.append("if %s, that rules out %s" % (_thing_text(sysm, t, v), what))
                out.append("  %s:   %s." % (cap(_thing_phrase(sysm, t)), ";  ".join(parts)))


def _answer_head(a):
    if a.form == "could it be":
        if a.outcome == T.FOLLOWS:
            tail = ("  It can be so in the normal course." if a.could_normally
                    else "  It can be so only where something held normally gives way.")
            return "YES, it can be so." + tail
        return "NO, it cannot be so."
    if a.values is not None and a.form == "is it so":
        p = a.system.pieces[0]
        t = p.thing_of(a.target_thing[1])
        if a.outcome == T.FOLLOWS:
            return "%s is %s%s" % (cap(t.phrase), a.values[1][0], "." if a.holds == T.ALWAYS else ", in the normal course.")
        return "NOT SETTLED.  It can take: %s.  In the normal course: %s." % ("; ".join(map(str, a.values[0])),
                                                                          "; ".join(map(str, a.values[1])))
    head = _outcome_words(a)
    if a.form == "why":
        wanted = T.FOLLOWS if a.question.so else T.DENIAL_FOLLOWS
        if a.outcome != wanted:
            head += "  So it does not follow that it is %sso." % ("" if a.question.so else "not ")
    return head


def _answer_body(a, out, many):
    sysm = a.system
    if a.form == "what if":
        cpi, clit = a.whatif["change"]
        out.append("")
        out.append("Supposed:   that %s.  Only what that brings about is changed.  The statements that would bring it "
                   "about are set aside, and so is any statement of another kind that mentions it; every other "
                   "statement holds as before." % lit_text(sysm.pieces[cpi], clit))
    if a.grounds and a.form != "could it be":
        out.append("")
        if len(a.grounds) == 1:
            out.append("Why:")
            for mid in a.grounds[0].mids:
                body, prov = _member(sysm, mid, many)
                out.append("  %s   (%s)" % (body, prov))
        else:
            out.append("Why:   %d lines of reasoning.  They are shown apart and not combined." % len(a.grounds))
            for n, l in enumerate(a.grounds, 1):
                out.append("  Line %d:" % n)
                for mid in l.mids:
                    body, prov = _member(sysm, mid, many)
                    out.append("    %s   (%s)" % (body, prov))
                if l.defeated_by:
                    out.append("    This line would be defeated by learning:  %s." % ";  or ".join(
                        "that %s" % _thing_text(sysm, t, v) for t, v in l.defeated_by))
        if a.form == "why" and len(a.grounds) > 1:
            if a.needed:
                out.append("  Needed in every line:  %s." % ";  ".join(_inline(sysm, m) for m in a.needed))
            else:
                out.append("  No one of these is needed: each line is enough without the others.")
        if not a.lines_complete:
            out.append("  The method did not reach every line of reasoning.  Those shown are the ones it found; "
                       "this is not \"there are no others\".")
    if a.overturned_by:
        out.append("  This would be overturned by learning:  %s." % ";  or ".join(
            "that %s" % _thing_text(sysm, t, v) for t, v in a.overturned_by))
        if a.reversed_by:
            out.append("  Of these, the opposite would follow from learning:  %s." % ";  or ".join(
                "that %s, %s" % (_thing_text(sysm, t, v), "always" if h == T.ALWAYS else "in the normal course")
                for t, v, h in a.reversed_by))
        out.append("  None of these is recorded for this case.")
    if a.presumed:
        out.append("")
        for pr in a.presumed:
            e = lit_text(sysm.pieces[pr["key"][0]], pr["key"][1][1])
            out.append("Taken as not so, because you allowed it:   that %s.  It is not recorded either way." % e)
    if a.outcome in (T.FOLLOWS, T.DENIAL_FOLLOWS) and a.grounds and a.form != "could it be":
        out.append("")
        if a.holds == T.ALWAYS:
            out.append("How it holds:    Always.  Every statement used holds always.")
        else:
            normal = sorted({mid for l in a.grounds for mid in l.mids
                             if sysm.by_id[mid].kind == "statement" and sysm.by_id[mid].obj.holds == T.NORMALLY})
            rests = sorted({sysm.by_id[i].obj.number for l in a.grounds for i, _, h, _ in l.rests_on
                            if h == T.NORMALLY})
            on = (("statement %d's exception, which holds" % rests[0]) if len(rests) == 1 else
                  "the exceptions of statements %s, which hold" % join_and([str(n) for n in rests]))
            if normal:
                nums = [sysm.by_id[m].obj.number for m in normal]
                out.append("How it holds:    Normally.  %s only normally, so the conclusion does." % (
                    ("Statement %d holds" % nums[0]) if len(nums) == 1 else
                    ("Statements %s hold" % join_and([str(n) for n in nums]))) + (
                    "  It also rests on %s only normally." % on if rests else ""))
            elif rests:
                out.append("How it holds:    Normally.  It rests on %s only normally, so the conclusion does." % on)
            else:
                out.append("How it holds:    Normally.  It rests on taking an exception as not so, which holds only "
                           "normally, so the conclusion does.")
        fs = a.firmness
        if len(fs) == 1:
            g = fs[0]
            out.append("How firmly:      %s.  %s" % (cap(g), {
                T.SURE: "Every holding used is one the author is sure of.",
                T.FAIRLY_SURE: "The least firm holding used is held fairly sure.",
                T.UNSURE: "The least firm holding used is offered tentatively."}[g]))
        else:
            out.append("How firmly:      each line separately, not combined:  %s." % ";  ".join(
                "line %d %s" % (n, g) for n, g in enumerate(fs, 1)))
    if a.gave_way:
        gw = a.gave_way
        out.append("")
        out.append("Note:  in this case something held normally gives way.  That is how the piece is meant to work, "
                   "and it is not a fault.")
        alts = [join_and([_key_text(sysm, k, gw["holders"], many) for k in alt]) for alt in gw["alternatives"]]
        if len(alts) == 1:
            out.append("  What gives way:  %s." % alts[0])
        else:
            out.append("  One of these gives way:  %s." % ";  or ".join(alts))
        for s in gw["to what"]:
            out.append("  It gives way to:  %s." % ";  ".join(_inline(sysm, m) for m in s))
        if a.confirmed_shown:
            for t in a.confirmed_shown:
                out.append("  At read-back you were shown: \"%s\"  You confirmed the piece." % t)
        else:
            out.append("  This was not among what you were shown at read-back.")
    if a.presumed_about and a.outcome == T.OPEN:
        out.append("")
        nums = a.presumed_about
        out.append("Not known.  Where %s needed it, it was taken as not so, because you allowed that.  That is "
                   "not knowledge about it." % (("statement %d" % nums[0]) if len(nums) == 1 else
                                                "statements %s" % join_and([str(n) for n in nums])))
    if a.open is not None and a.outcome == T.OPEN:
        out.append("")
        op = a.open
        if op.in_this_case:
            out.append("It turns on:")
            for t, v, oc, h in op.in_this_case:
                fake = type("X", (), {"outcome": oc, "holds": h})
                out.append("  if %s:   %s" % (_thing_text(sysm, t, v), _outcome_words(fake)))
        if op.surely:
            out.append("Sure to settle it, however they fall:  %s." % ";  or ".join(
                join_and([_thing_phrase(sysm, t) for t in s]) for s in op.surely))
        from .questions import amounts_wanted, figures_say_more
        for t, need in amounts_wanted(a):
            p = sysm.pieces[t[0]]
            out.append("  Whether %s is worked out from amounts.  Wanted:  %s." % (_thing_phrase(sysm, t), join_and([
                p.amount_of(h).phrase + (" (not given)" if why == "missing" else " (given too widely to tell)")
                for h, why in need])))
        if figures_say_more(a):
            out.append("  A figure says more than whether one limit is met, and some of this is held only normally, so a "
                       "figure may still leave it open.")
        if not op.complete and getattr(op, "looked_at", None) is None:
            out.append("  The method did not reach every set that would settle it.")
        elif not op.complete:
            size = op.looked_at
            out.append("  The search stopped before it was done.  %s" % (
                "Every set of up to %s has been looked at, and a larger one may settle it too." % _count(
                    size, "thing", "things") if size else "A set of one or more things may settle it too."))
            out.append("  Why it stopped:  %s" % ("it had tried as many sets as one search may." if op.why == "bound"
                                                  else op.why))
        if a.pointing:
            nums = [sysm.by_id[m].obj.number for m in a.pointing]
            out.append("Statements %s point different ways here, and neither prevails." % join_and([str(n) for n in nums])
                       if len(nums) > 1 else "Statement %d gives way in some of the most normal completions and not in others." % nums[0])
    if a.form == "what would settle" and a.outcome in (T.FOLLOWS, T.DENIAL_FOLLOWS):
        out.append("")
        out.append("It is already settled, as above.")
    if a.form == "could it be" and a.witness is not None:
        out.append("")
        out.append("For example, where:  %s." % ";  ".join(
            _thing_text(sysm, t, a.witness[t]) for t in sorted(a.witness, key=lambda t: sysm.order[t])))
    if a.form == "could it be" and a.grounds:
        out.append("")
        out.append("What rules it out:")
        for n, l in enumerate(a.grounds, 1):
            out.append("  Line %d (held %s):  %s." % (n, l.firmness, ";  ".join(_inline(sysm, m) for m in l.mids)))


def _thing_phrase(sysm, t):
    pi, h = t
    return sysm.pieces[pi].thing_of(h).phrase


def _not_taken_in(a, out):
    sysm = a.system
    items = []
    for kind, pi, n in a.not_taken_in:
        p = sysm.pieces[pi]
        if kind == "statement":
            items.append('statement %d: "%s"   (taken down; I do not reason with this kind)' % (n, cap(statement_body(p.statement(n)))))
        elif kind == "not understood":
            items.append('"%s"' % p.not_understood_items[n - 1].text)
        else:
            items.append('that this is complete: "%s"' % p.complete_texts[n])
    if not items:
        out.append("Not taken into account:   nothing you told me was left out.")
        return
    out.append("Not taken into account:   %s you told me that I could not take in:" % _count(len(items), "thing", "things"))
    for it in items:
        out.append("      %s   I cannot say whether it bears on this." % it)


def _examined(a, out):
    sysm = a.system
    ex = a.examined
    if len(sysm.pieces) == 1:
        s = "Examined:   this piece only."
    else:
        s = "Examined:   the pieces %s, and %s." % (join_and(['"%s"' % p.about for p in sysm.pieces]), join_and(
            ["the joint by %s" % j.by for _, j, _, _ in sysm.joints]))
    others = [_body_piece(sysm, i)["piece"] for i in ex["not consulted"]]
    if others:
        s += "  %s %s not consulted." % (join_and(['"%s"' % p for p in others]), "was" if len(others) == 1 else "were")
    s += "  Whether the pieces agree was not checked; the whole was not audited."
    out.append(s)


def _findings(a, out):
    sysm = a.system
    fs = []
    for kind, pi, x in a.findings:
        p = sysm.pieces[pi]
        if kind == "case fits no notion":
            u = sysm.cases[pi].unfitting[x - 1]
            fs.append('The case records "%s", which no notion of the piece covers.' % u.text)
        elif kind == "nothing bears":
            fs.append("Nothing in the piece bears on this question.")
        elif kind == "possibly ruled out":
            fs.append("Statement %d says that something can be so, and the rest of what you have said rules it out." % x)
    if fs:
        out.append("Findings about the piece:")
        for f in fs:
            out.append("  " + f)


# ---------------------------------------------------------------- the plain record of an answer

def _piece_exactly(system, pi):
    """A piece consulted, named for a machine to read: what it is about, its identifier and its revision. Read
    from the pieces the answer consulted, which are confirmed and cannot be changed, as `pieces_named` is."""
    p = system.pieces[pi]
    return {"piece": p.about, "identifier": p.identifier, "revision": p.revision}


def _mid_record(system, mid):
    m = system.by_id[mid]
    many = len(system.pieces) > 1
    body, prov = _member(system, mid, many)
    d = {"member": m.kind, "text": body, "from": prov, "firmness": m.firm}
    if m.kind == "statement":
        d.update(_piece_exactly(system, m.owner), number=m.obj.number)
    elif m.kind == "particular":
        d.update(_piece_exactly(system, m.owner), case=system.cases[m.owner].about, number=m.obj.number)
    elif m.kind in ("worked out", "arithmetic"):
        p = system.pieces[m.owner]
        d.update(_piece_exactly(system, m.owner),
                 amounts=[{"amount": p.amount_of(g.handle).phrase, "given": given_text(p, g),
                           "from": sources_text(system.cases[m.owner], g.on), "firmness": g.held}
                          for g in m.obj.used])
        if getattr(m.obj, "defined", ()):
            d["definitions"] = [{"number": x.number, "text": cap(definition_text(p, x)) + ".",
                                 "from": sources_text(p, x.on), "firmness": x.held} for x in m.obj.defined]
    elif m.kind == "observation":
        d.update(_piece_exactly(system, m.owner))
    else:
        # a correspondence: its joint by its place among the body's joints and by who made it, and the two pieces the
        # joint joins, each named exactly
        _, joint, pa, pb = [x for x in system.joints if x[0] == m.owner[1]][0]
        d.update(joint=m.owner[1], by=joint.by, joins=[_piece_exactly(system, pa), _piece_exactly(system, pb)],
                 number=m.obj.number)
    return d


def _accounting_record(a):
    sysm = a.system
    p = sysm.pieces[0]
    info = a.accounting
    if info is None:
        return None
    live = [x for x in a.accounts if x.stands[0] != "ruled out"]

    def stands(s):
        return {"stands": {"so": "is so", "can": "can be so", "ruled out": "ruled out"}[s[0]], "stands_holds": s[1]}
    accs = []
    for n, acc in enumerate(a.accounts, 1):
        accs.append(dict(
            number=n, members=[lit_text(p, l) for l in acc.members], holds=acc.holds,
            routes=[{"statements": [_mid_record(sysm, m) for m in r.mids], "holds": r.holds, "firmness": r.firmness,
                     "stands only if not": [lit_text(p, e) for _, e in r.unknown]} for r in acc.routes],
            parts=[dict(stands(s), member=lit_text(p, l)) for l, s in acc.parts],
            ruled_out_by=[[_mid_record(sysm, m) for m in s] for s in acc.ruled_out_by],
            **stands(acc.stands)))
    return {
        "observation": lit_text(p, info["observation"]),
        "accounts": accs, "not ruled out": len(live), "complete": info["complete"],
        "one must be so": info["must"],
        "tell apart": None if info["apart"] is None else [
            {**_piece_exactly(sysm, t[0]), "thing": _thing_phrase(sysm, t),
             "values": [{"value": _thing_text(sysm, t, v), "rules out": list(gone)} for v, gone in per_value]}
            for t, per_value in info["apart"]],
        "not applying": [{**_piece_exactly(sysm, sysm.by_id[i].owner), "statement": sysm.by_id[i].obj.number,
                          "because": [lit_text(p, e) for e in excs]}
                         for i, excs in info["off"]],
    }


def _body_piece(sysm, i):
    """A piece of the body as it stood when the question was asked: what it is about, by whom, its identifier and its
    revision (None for a piece not confirmed)."""
    about, by, identifier, revision = sysm.body_pieces[i]
    return {"piece": about, "by": by, "identifier": identifier, "revision": revision}


def _pieces_named(a):
    """Every piece the record names, in the order of `examined`: the pieces consulted, the piece stood in first, then
    those not consulted; each with its identifier and revision."""
    sysm = a.system
    out = [{"piece": p.about, "by": p.by, "identifier": p.identifier, "revision": p.revision, "consulted": True}
           for p in sysm.pieces]
    out += [dict(_body_piece(sysm, i), consulted=False) for i in a.examined["not consulted"]]
    return out


def answer_record(a):
    sysm = a.system

    def thing(t):
        return dict(_piece_exactly(sysm, t[0]), thing=_thing_phrase(sysm, t))
    rec = {
        "form": a.form, "question": _question_text(a), "piece": sysm.pieces[0].about,
        "identifier": sysm.pieces[0].identifier, "revision": sysm.pieces[0].revision, "pieces_named": _pieces_named(a),
        "outcome": a.outcome, "holds": a.holds, "firmness": a.firmness,
        "values": None if a.values is None else [list(map(str, a.values[0])), list(map(str, a.values[1]))],
        "grounds": [{"firmness": l.firmness, "members": [_mid_record(sysm, m) for m in l.mids],
                     "defeated_by": [dict(thing(t), value=_thing_text(sysm, t, v)) for t, v in l.defeated_by],
                     "rests_on": [{**_piece_exactly(sysm, sysm.by_id[i].owner),
                                   "statement": sysm.by_id[i].obj.number, "holds": h, "firmness": f,
                                   "exception": lit_text(sysm.pieces[sysm.by_id[i].owner],
                                                         sysm.by_id[i].obj.exceptions[k][0])}
                                  for i, k, h, f in l.rests_on]}
                    for l in a.grounds],
        "lines_complete": a.lines_complete,
        "needed": [_mid_record(sysm, m) for m in a.needed],
        "overturned_by": [dict(thing(t), value=_thing_text(sysm, t, v)) for t, v in a.overturned_by],
        "reversed_by": [dict(thing(t), value=_thing_text(sysm, t, v), holds=h) for t, v, h in a.reversed_by],
        "presumed": [{**_piece_exactly(sysm, p["key"][0]),
                      "exception": lit_text(sysm.pieces[p["key"][0]], p["key"][1][1]),
                      "statements": [_mid_record(sysm, m) for m in p["statements"]],
                      "if held back": list(p["if held back"])} for p in a.presumed],
        "gave_way": None if not a.gave_way else {
            "alternatives": [[dict(_piece_exactly(sysm, k[0]),
                                   text=_key_text(sysm, k, a.gave_way["holders"], len(sysm.pieces) > 1)) for k in alt]
                             for alt in a.gave_way["alternatives"]],
            "to what": [[_mid_record(sysm, m) for m in s] for s in a.gave_way["to what"]],
            "shown at read-back": list(a.confirmed_shown)},
        "pointing": [_mid_record(sysm, m) for m in a.pointing],
        "open": None if a.open is None else {
            "surely": [[thing(t) for t in s] for s in a.open.surely],
            "in this case": [dict(thing(t), value=_thing_text(sysm, t, v), outcome=oc, holds=h)
                             for t, v, oc, h in a.open.in_this_case],
            "complete": a.open.complete, **({} if getattr(a.open, "looked_at", None) is None else
                                            {"looked at up to": a.open.looked_at, "why it stopped": a.open.why})},
        "not_taken_in": [],
        "examined": {"pieces": [sysm.pieces[i].about for i in a.examined["pieces"]],
                     "joints": [j.by for _, j, _, _ in sysm.joints],
                     "not consulted": [_body_piece(sysm, i)["piece"] for i in a.examined["not consulted"]],
                     "audited": a.examined["audited"]},
        "findings": [], "clashes": [[_mid_record(sysm, m) for m in sorted(s)] for s in a.clashes],
        "clashes_complete": a.clashes_complete,
        "could_normally": a.could_normally,
        "witness": None if a.witness is None else [dict(thing(t), value=_thing_text(sysm, t, a.witness[t]))
                                                   for t in sorted(a.witness, key=lambda t: sysm.order[t])],
        "explanation": a.explanation,
        "sentences": answer_say(a),
    }
    if a.form == "what could account for it":
        rec["accounting"] = _accounting_record(a)
    tmp = []
    _not_taken_in(a, tmp)
    rec["not_taken_in"] = tmp
    tmp = []
    _findings(a, tmp)
    rec["findings"] = tmp
    return rec
