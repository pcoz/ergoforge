# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The public members of the public classes, as docs/guide.md lists them. Internal: read by the tests.

A member not listed here is internal, even where it has no leading underscore. The detail of an answer that a developer
may rely on is `Answer.record()`; the raw fields of an answer hold internal numbers and handles.
"""

MEMBERS = {
    "Piece": ("begin", "about", "by", "identifier", "revision", "source", "thing", "amount", "date", "limit", "say_not", "same", "find",
              "thing_of", "things", "leaves_out", "complete", "state", "statement", "statements", "define", "definitions", "remove",
              "not_understood", "say", "check", "confirm", "confirmed", "amend", "save", "read"),
    "Case": ("begin", "piece", "about", "source", "given", "not_covered", "amount", "learn", "copy", "carried_to", "say", "save", "read"),
    "Joint": ("begin", "piece_a", "piece_b", "by", "correspond", "confirm", "confirmed", "say", "save", "read"),
    "Body": ("pieces", "joints", "ask", "audit"),
    "Statement": ("number", "kind", "holds", "held", "said", "confirmed", "say", "means", "confirm", "revise"),
    "Definition": ("number", "amount", "held", "said", "confirmed", "say", "confirm", "revise"),
    "Thing": ("handle", "phrase", "values"),
    "Source": ("key", "phrase"),
    "Particular": ("number", "held", "covered"),
    "Correspondence": (),
    "Answer": ("form", "outcome", "holds", "firmness", "open", "say", "record", "missing_amounts"),
    "Open": ("surely", "in_this_case", "complete"),
    "Audit": ("say", "record"),
    "Not": (),
    "Is": ("phrase", "value"),
    "Incomplete": ("sentence", "arguments"),
}

# The settings read from the environment, kept for testing (docs/guide.md, "Settings kept for testing"), with the
# values each takes; the first is the default.
SETTINGS = {
    "ERGOFORGE_METHOD": ("search", "listing"),
    "ERGOFORGE_SETTLE": ("evidence", "bound", "proofs", "size"),
    "ERGOFORGE_LINES": ("above", "size"),
    "ERGOFORGE_KEPT": ("on", "off"),
    "ERGOFORGE_CROSSINGS": ("auto", "off"),
    "ERGOFORGE_CLASH_STEPS": (),
    "HOLE_FORM_HOME": (),
    "CERTIFIED_MATHS_HOME": (),
}
