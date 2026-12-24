# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""A claim decided under a policy. Run:  python ergoforge/examples/claim_decision.py

A claims specialist states three things about household contents cover. A handler enters a claim and asks
whether the loss is covered. Then the handler learns something more, and asks again.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import ergoforge as ef          # noqa: E402


ESCAPE = "water escaped from a pipe"
DAMAGED = "the contents are damaged"
EXTENSION = "the policy carries the accidental damage extension"
UNOCCUPIED = "the home had been unoccupied for more than thirty days"
DELIBERATE = "the policyholder caused the damage deliberately"
COVERED = "the loss is covered"


def piece():
    p = ef.Piece.begin(about="household contents cover", by="a claims specialist")
    wording = p.source("the policy wording, 2026 edition")
    p.state(kind=ef.FOLLOWS_FROM, when=[ESCAPE, DAMAGED], then=COVERED, holds=ef.NORMALLY,
            except_when=UNOCCUPIED, if_unknown=ef.TAKE_AS_NOT, on=[wording], held=ef.SURE).confirm()
    p.state(kind=ef.FOLLOWS_FROM, when=[EXTENSION, DAMAGED], then=COVERED, holds=ef.NORMALLY,
            on=[wording], held=ef.SURE).confirm()
    p.state(kind=ef.FOLLOWS_FROM, when=DELIBERATE, then=ef.Not(COVERED), holds=ef.ALWAYS,
            on=[wording], held=ef.SURE).confirm()
    return p


def main():
    p = piece()
    print("===== The first statement, read back as it is said =====\n")
    print(p.statement(1).say())
    print()
    print(p.statement(1).means())
    p.confirm(by="the claims specialist")

    case = ef.Case.begin(p, about="claim HC-20417")
    form = case.source("the claim form")
    for phrase in (ESCAPE, DAMAGED, EXTENSION):
        case.given(phrase, on=[form], held=ef.SURE)

    body = ef.Body([p])
    print("\n===== Is the loss covered? =====\n")
    print(body.ask(ef.IsItSo(COVERED), standing_in=p, case=case).say())

    print("\n===== The handler learns that the home had been unoccupied =====\n")
    case2, withdrawn = case.learn(UNOCCUPIED, on=[form], held=ef.SURE)
    print("Conclusions withdrawn by learning it:  %s." % (len(withdrawn) or "none"))
    print()
    print(body.ask(ef.IsItSo(COVERED), standing_in=p, case=case2).say())

    print("\n===== The handler learns instead that the damage was deliberate =====\n")
    case3, withdrawn = case.learn(DELIBERATE, on=[form], held=ef.SURE)
    for w in withdrawn:
        print("Withdrawn: the earlier conclusion about whether %s." % w["thing"])
    print()
    print(body.ask(ef.IsItSo(COVERED), standing_in=p, case=case3).say())


if __name__ == "__main__":
    main()
