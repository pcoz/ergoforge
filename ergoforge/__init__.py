# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""ErgoForge: an answer holds as far as its grounds, its circumstances and its piece warrant, and no further.

It uses hole-form and certified-maths at pinned releases, and NumPy. See README.md and docs/guide.md.

The public names are those in `__all__`, and of their classes the members listed in docs/guide.md (kept for the tests in
`_public.py`). The version follows semantic versioning (semver.org; PEP 440 for its form) and speaks of these names:
a change that breaks a public name needs a new major version, a new public name a new minor version, and a fix a
new patch version. Every other name is internal and may change in any release: every submodule
(`ergoforge.reason`, `ergoforge.search` and the rest), every name of this package not listed below, and the settings
read from the environment that docs/guide.md describes under "Settings kept for testing".
"""
from .terms import *          # noqa: F401,F403  the fixed words
from .terms import Incomplete, Confirmed, NotConfirmed, PinError, NotItsPiece, EarlierForm
from .model import Piece, Source, Statement, Case, Joint, Not, Is, Lit, Thing, Particular, Correspondence
from .amounts import OVER, AT_LEAST, UNDER, AT_MOST, EQUAL
from .questions import Body, Answer, IsItSo, CouldItBe, Why, WhatWouldSettle, WhatIf, WhatCouldAccountFor, conclusions
from .readback import Audit
from .definitions import Definition
from .session import Session

__version__ = "1.0.1"

__all__ = [
    # what a developer builds with
    "Piece", "Case", "Joint", "Body", "Not", "Is",
    # the questions
    "IsItSo", "CouldItBe", "Why", "WhatWouldSettle", "WhatIf", "WhatCouldAccountFor",
    # what a developer is handed back
    "Answer", "Audit", "Statement", "Definition", "Thing", "Source", "Particular", "Correspondence",
    # the errors
    "Incomplete", "Confirmed", "NotConfirmed", "PinError", "NotItsPiece", "EarlierForm",
    # kinds of statement: reasoned with
    "FOLLOWS_FROM", "SUFFICIENT_FOR", "KIND_OF", "REQUIRED_FOR", "DEFINED_AS", "GOES_WITH", "BRINGS_ABOUT",
    "CANNOT_BOTH", "ONE_OF", "AT_LEAST_ONE",
    # kinds of statement: taken down, read back and kept, not reasoned with
    "CONSISTS_OF", "MORE_THAN", "LESS_THAN", "COMES_BEFORE", "IS_LIKE", "MUST_OR_MAY", "NOT_ENOUGH",
    "KINDS", "REASONED", "NOT_REASONED",
    # how a statement holds, and what to do when an exception is not known
    "ALWAYS", "NORMALLY", "POSSIBLY", "QUALIFICATIONS", "TAKE_AS_NOT", "HOLD_BACK", "IF_UNKNOWN",
    # firmness
    "SURE", "FAIRLY_SURE", "UNSURE", "FIRMNESS",
    # outcomes
    "FOLLOWS", "DENIAL_FOLLOWS", "OPEN", "CONTRADICTION", "NOT_LICENSED", "NOT_REACHED", "PIECE_WANTING", "ACCOUNTS",
    # how two things of two pieces correspond, and what a correspondence carries
    "A_GIVES_B", "B_GIVES_A", "EACH_EXACTLY", "NOT_BOTH", "LOOK_ALIKE_ONLY", "HOWS",
    "WHAT_FOLLOWS", "WHAT_BRINGS_ABOUT", "CARRIES",
    # the signs of a limit on amounts
    "OVER", "AT_LEAST", "UNDER", "AT_MOST", "EQUAL",
    "__version__",
]
