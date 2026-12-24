# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Named pieces for the tests, built through the library's own calls."""
import ergoforge as I

W = "the carpet is worn"
TEN = "the tenancy ran two years or more"
F = "the wear is fair wear and tear"
N = "the carpet was already near the end of its life"
S = "a deduction for the carpet can be supported"
D = "the wear is damage"
K = "the carpet was new at check-in"
PET = "with a pet in the property we expect a bit more wear"


def carpet(if_unknown=I.TAKE_AS_NOT):
    p = I.Piece.begin(about="check-out and deductions", by="a property manager")
    p.leaves_out("the law of deposits")
    g = p.source("the firm's inventory guide")
    e = p.source("my own experience")
    p.state(this=F, that=D, kind=I.CANNOT_BOTH, holds=I.ALWAYS, on=[g], held=I.SURE,
            said="Wear cannot be both fair wear and tear and damage").confirm()
    s2 = p.state(when=[W, TEN], then=F, kind=I.FOLLOWS_FROM, holds=I.NORMALLY, except_when=N, if_unknown=if_unknown,
                 on=[g, e], held=I.SURE,
                 said="A worn carpet after two years or more of tenancy is fair wear and tear")
    s2.confirm()
    p.state(when=F, then=I.Not(S), kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[g], held=I.SURE,
            said="A deduction can never be supported for fair wear and tear").confirm()
    p.state(this=K, that=I.Not(F), kind=I.GOES_WITH, holds=I.NORMALLY, on=[e], held=I.FAIRLY_SURE,
            said="A carpet new at check-in goes with wear that is not fair wear and tear").confirm()
    p.state(when=D, then=S, kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[g], held=I.SURE,
            said="A deduction can always be supported for damage").confirm()
    p.not_understood(PET, about=s2)
    return p


def carpet_case(piece, extra=()):
    c = I.Case.begin(piece, about="this check-out")
    r = c.source("the two reports for this property")
    c.given(W, on=[r], held=I.SURE)
    c.given(TEN, on=[r], held=I.SURE)
    for x in extra:
        c.given(x, on=[r], held=I.SURE)
    return c


def tweety():
    p = I.Piece.begin(about="birds", by="a naturalist")
    b = p.source("the field guide")
    p.state(this="it is a penguin", that="it is a bird", kind=I.KIND_OF, holds=I.ALWAYS, on=[b], held=I.SURE).confirm()
    p.state(when="it is a penguin", then=I.Not("it flies"), kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[b], held=I.SURE).confirm()
    p.state(when="it is a bird", then="it flies", kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[b], held=I.SURE).confirm()
    p.confirm(by="the naturalist")
    c = I.Case.begin(p, about="Tweety")
    o = c.source("an observer")
    c.given("it is a bird", on=[o], held=I.SURE)
    return p, c, o


def a_or_b():
    p = I.Piece.begin(about="a or b", by="a tester")
    s = p.source("the definition")
    p.state(when="A", then="Q", kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
    p.state(when="B", then="Q", kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
    p.state(among=[I.Not("Q"), "A", "B"], kind=I.AT_LEAST_ONE, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
    p.confirm(by="the tester")
    return p


def x_equals_y(with_bringing=False):
    p = I.Piece.begin(about="x and y", by="a tester")
    s = p.source("the rule")
    p.state(this="X", that="Y", kind=I.DEFINED_AS, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
    if with_bringing:
        p.state(this="Y", that="X", kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
    p.confirm(by="the tester")
    return p


def twice(extra_copies=()):
    p = I.Piece.begin(about="a reason both ways", by="a tester")
    s1 = p.source("s1")
    s2 = p.source("s2")
    p.state(when="R", then="P", kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[s1], held=I.SURE).confirm()
    p.state(when="R", then=I.Not("P"), kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[s2], held=I.SURE).confirm()
    for src in extra_copies:
        p.state(when="R", then="P", kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[p.source(src)], held=I.SURE).confirm()
    p.confirm(by="the tester")
    c = I.Case.begin(p, about="the case")
    c.given("R", on=[c.source("seen")], held=I.SURE)
    return p, c


def source_case():
    """A sender that can admit what is joined in two ways, and its receiver.

    Sender: the joint thing s is so; normally a (proposition X); normally, when s, not a (proposition Y);
    normally a and s cannot both be (proposition Z). So the sender admits s either by breaking X (a not so)
    or by breaking Y and Z (a so). Receiver: t corresponds exactly to s; its own normal propositions about b.
    """
    A = I.Piece.begin(about="the sender", by="one hand")
    g = A.source("g")
    A.state(when="s", then="a", kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[g], held=I.SURE).confirm()
    A.state(when="s", then=I.Not("a"), kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[g], held=I.FAIRLY_SURE).confirm()
    A.state(this="a", that="s", kind=I.CANNOT_BOTH, holds=I.NORMALLY, on=[g], held=I.SURE).confirm()
    A.confirm(by="one hand")
    ca = I.Case.begin(A, about="the case")
    ca.given("s", on=[ca.source("seen")], held=I.SURE)
    B = I.Piece.begin(about="the receiver", by="another hand")
    h = B.source("h")
    B.state(when="t", then="b", kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[h], held=I.SURE).confirm()
    B.state(when="t", then=I.Not("b"), kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[h], held=I.SURE).confirm()
    B.state(this="b", that="u", kind=I.GOES_WITH, holds=I.NORMALLY, on=[h], held=I.UNSURE).confirm()
    B.confirm(by="another hand")
    J = I.Joint.begin(A, B, by="a joiner")
    J.correspond(a="s", b="t", how=I.EACH_EXACTLY, why="the same event", held=I.FAIRLY_SURE, carries=[I.WHAT_FOLLOWS])
    J.confirm(by="a joiner")
    return A, ca, B, J


def accounts():
    p = I.Piece.begin(about="accounts", by="a clerk")
    s = p.source("the ledger rules")
    p.thing("the account's state", values=["open", "suspended", "closed"])
    p.state(when="a payment is due", then=I.Not(I.Is("the account's state", "closed")), kind=I.FOLLOWS_FROM,
            holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
    p.state(when="the account is flagged", then=I.Is("the account's state", "suspended"), kind=I.FOLLOWS_FROM,
            holds=I.NORMALLY, on=[s], held=I.FAIRLY_SURE).confirm()
    p.state(this="the motor", that="three assemblies", kind=I.CONSISTS_OF, holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
    p.confirm(by="the clerk")
    return p
