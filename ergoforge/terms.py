# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The fixed words of the library: kinds of relationship, qualifications, firmness, outcomes.

Each constant is a plain string so that the stored form and the session record can carry it as it is.
"""

# Kinds of relationship.
FOLLOWS_FROM = "follows from"
SUFFICIENT_FOR = "is sufficient for"
KIND_OF = "is a kind of"
REQUIRED_FOR = "is required for"
DEFINED_AS = "is defined as"
GOES_WITH = "goes with"
BRINGS_ABOUT = "brings about"
CANNOT_BOTH = "cannot both be"
ONE_OF = "one of"
AT_LEAST_ONE = "at least one of"
# Taken down, read back and kept; not reasoned with.
CONSISTS_OF = "consists of"
MORE_THAN = "is more than"
LESS_THAN = "is less than"
COMES_BEFORE = "comes before"
IS_LIKE = "is like"
MUST_OR_MAY = "must or may"
NOT_ENOUGH = "is not by itself enough for"     # puts no condition; checked against the rest of the piece

TWO_SIDED = (FOLLOWS_FROM, SUFFICIENT_FOR, KIND_OF, REQUIRED_FOR, DEFINED_AS, GOES_WITH, BRINGS_ABOUT, CANNOT_BOTH)
MANY_SIDED = (ONE_OF, AT_LEAST_ONE)
REASONED = TWO_SIDED + MANY_SIDED
NOT_REASONED = (CONSISTS_OF, MORE_THAN, LESS_THAN, COMES_BEFORE, IS_LIKE, MUST_OR_MAY, NOT_ENOUGH)
# Kinds whose two sides are things of the piece (the others taken down only hold texts).
LIT_SIDED = TWO_SIDED + (NOT_ENOUGH,)
KINDS = REASONED + NOT_REASONED

# The menu of the page, in plain terms, mapped to kinds.
KIND_MENU = [
    ("what follows from what", FOLLOWS_FROM),
    ("what is enough for what", SUFFICIENT_FOR),
    ("what is needed for what", REQUIRED_FOR),
    ("what is not, by itself, enough for what", NOT_ENOUGH),
    ("what kind of thing something is", KIND_OF),
    ("what something is by definition", DEFINED_AS),
    ("what brings about what", BRINGS_ABOUT),
    ("what goes together", GOES_WITH),
    ("what cannot both be", CANNOT_BOTH),
    ("one of several possibilities", ONE_OF),
    ("at least one of several", AT_LEAST_ONE),
    ("what something consists of", CONSISTS_OF),
    ("how things compare: more than", MORE_THAN),
    ("how things compare: less than", LESS_THAN),
    ("what comes before what", COMES_BEFORE),
    ("what something is like, and in what", IS_LIKE),
    ("what is required, or allowed", MUST_OR_MAY),
]
KIND_PLAIN = {k: p for p, k in KIND_MENU}

# Qualification: part of the proposition.
ALWAYS = "always"
NORMALLY = "normally"
POSSIBLY = "possibly"
QUALIFICATIONS = (ALWAYS, NORMALLY, POSSIBLY)

# What to do when an exception is not known.
TAKE_AS_NOT = "take as not"
HOLD_BACK = "hold back"
IF_UNKNOWN = (TAKE_AS_NOT, HOLD_BACK)

# Firmness: part of the holding's standing. Never a number; the order is used only to find the least firm.
SURE = "sure"
FAIRLY_SURE = "fairly sure"
UNSURE = "unsure"
FIRMNESS = (SURE, FAIRLY_SURE, UNSURE)
_FIRM_ORDER = {UNSURE: 0, FAIRLY_SURE: 1, SURE: 2}


def least_firm(grades):
    """The least firm of a collection of grades. Nothing is added or averaged."""
    grades = list(grades)
    if not grades:
        return None
    return min(grades, key=lambda g: _FIRM_ORDER[g])


# Outcomes of a question.
FOLLOWS = "FOLLOWS"
DENIAL_FOLLOWS = "DENIAL_FOLLOWS"
OPEN = "OPEN"
CONTRADICTION = "CONTRADICTION"
NOT_LICENSED = "NOT_LICENSED"
NOT_REACHED = "NOT_REACHED"
PIECE_WANTING = "PIECE_WANTING"
ACCOUNTS = "ACCOUNTS"          # "what could account for it?" answered

# How two things of two pieces correspond.
A_GIVES_B = "whenever a is so, b is so"
B_GIVES_A = "whenever b is so, a is so"
EACH_EXACTLY = "each is so exactly when the other is"
NOT_BOTH = "they cannot both be so"
LOOK_ALIKE_ONLY = "they look alike and do not correspond"
HOWS = (A_GIVES_B, B_GIVES_A, EACH_EXACTLY, NOT_BOTH, LOOK_ALIKE_ONLY)

# What a correspondence may carry.
WHAT_FOLLOWS = "what follows from what"
WHAT_BRINGS_ABOUT = "what brings about what"
CARRIES = (WHAT_FOLLOWS, WHAT_BRINGS_ABOUT)


class Incomplete(ValueError):
    """A statement, particular or correspondence lacks a part that must be said. Nothing is filled in.

    `sentence` says in words what is still to be said. `arguments` names the arguments still to be given, in the
    order of the sentence, where the call that refused knows them. Printed, the refusal is the sentence followed by
    the arguments; a page for a person shows the sentence alone."""

    def __init__(self, sentence, arguments=()):
        super().__init__(sentence)
        self.sentence = sentence
        self.arguments = tuple(arguments)

    def __str__(self):
        if not self.arguments:
            return self.sentence
        return "%s  In a call: %s." % (self.sentence, ", ".join("%s=" % a for a in self.arguments))


class UnknownThing(KeyError):
    """A phrase that is not a thing of the piece. A KeyError; `sentence` is the refusal in words, and
    printed it also says where a caller finds the piece's things."""

    def __init__(self, sentence):
        super().__init__(sentence)
        self.sentence = sentence

    def __str__(self):
        return self.sentence + " Piece.things lists the things of the piece."


class Confirmed(RuntimeError):
    """A confirmed piece or joint cannot be changed; amend it to make a new one."""


class NotItsPiece(ValueError):
    """A case or a joint put with a piece that is not its own: another piece, or another revision of its piece.
The sentence names the case or joint, the piece it belongs to and the revision it expects."""


class EarlierForm(ValueError):
    """A stored piece, case or joint in a form before the third, which names no identifier for its piece. The
    sentence says how to read it across."""


class Sealed:
    """An object whose attributes cannot be set or removed once it is sealed. `_sealed` holds the sentence
    of the refusal; an unsealed object behaves as any other."""

    def __setattr__(self, name, value):
        why = self.__dict__.get("_sealed")
        if why:
            raise Confirmed(why)
        object.__setattr__(self, name, value)

    def __delattr__(self, name):
        why = self.__dict__.get("_sealed")
        if why:
            raise Confirmed(why)
        object.__delattr__(self, name)


def seal(obj, why):
    """Seal one object with the sentence of its refusal."""
    obj.__dict__["_sealed"] = why


def unseal(obj):
    obj.__dict__.pop("_sealed", None)


class NotConfirmed(RuntimeError):
    """Only a confirmed piece (and joint) can be asked."""


class PinError(Exception):
    """An installed requirement (hole-form or certified-maths) is not the release its pin names, or cannot be read.
    The sentence says what failed. Raised by both pin modules; nothing is answered."""
