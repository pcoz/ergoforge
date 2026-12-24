# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An interview derived from a policy. Run:  python ergoforge/examples/interview.py

Nobody wrote the order of the questions or the branching. At each step the piece is asked whether the
application is eligible. While that is not settled, the library says which unknown things could settle it,
and the first of them not yet asked is put to the applicant. "I do not know" is accepted.

The loop is written here with the library's public calls. It is not a function of the library.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import ergoforge as ef          # noqa: E402

INCOME = "the applicant's income is verified"
DEBT = "the applicant has an outstanding debt to the scheme"
START = "the project starts within twelve months"
REGION = "the applicant is resident in the region"
ELIGIBLE = "the application is eligible"


def scheme(with_region=False, restated=True):
    """The grant scheme, as its officer states it. With `with_region`, residence is added as a requirement.
    With `restated`, the statement of what is enough is restated to include it, as it must be."""
    p = ef.Piece.begin(about="eligibility for the grant", by="a grants officer")
    rules = p.source("the scheme rules")
    enough = [INCOME, ef.Not(DEBT), START] + ([REGION] if with_region and restated else [])
    p.state(kind=ef.FOLLOWS_FROM, when=enough, then=ELIGIBLE, holds=ef.ALWAYS, on=[rules], held=ef.SURE).confirm()
    p.state(kind=ef.REQUIRED_FOR, this=INCOME, that=ELIGIBLE, holds=ef.ALWAYS, on=[rules], held=ef.SURE).confirm()
    p.state(kind=ef.FOLLOWS_FROM, when=DEBT, then=ef.Not(ELIGIBLE), holds=ef.ALWAYS, on=[rules], held=ef.SURE).confirm()
    p.state(kind=ef.REQUIRED_FOR, this=START, that=ELIGIBLE, holds=ef.ALWAYS, on=[rules], held=ef.SURE).confirm()
    if with_region:
        p.state(kind=ef.REQUIRED_FOR, this=REGION, that=ELIGIBLE, holds=ef.ALWAYS, on=[rules], held=ef.SURE).confirm()
    p.confirm(by="the grants officer")
    return p


def interview(p, replies):
    """Conduct one interview. `replies` maps a thing's phrase to "yes", "no" or "I do not know"."""
    body = ef.Body([p])
    case = ef.Case.begin(p, about="one application")
    applicant = case.source("the applicant")
    target = p.find(ELIGIBLE).handle
    put = []                                    # the things already asked about
    while True:
        a = body.ask(ef.IsItSo(ELIGIBLE), standing_in=p, case=case)
        if a.outcome != ef.OPEN:
            break
        could_settle = []
        for (_, handle), _value, _outcome, _holds in a.open.in_this_case:
            if handle != target and handle not in put and handle not in could_settle:
                could_settle.append(handle)
        if not could_settle:
            break                               # nothing left to ask that could settle it
        handle = could_settle[0]
        put.append(handle)
        phrase = p.thing_of(handle).phrase
        reply = replies[phrase]
        print("  Asked:  Is it so that %s?    Reply:  %s" % (phrase, reply))
        if reply == "yes":
            case.given(phrase, on=[applicant], held=ef.SURE)
        elif reply == "no":
            case.given(ef.Not(phrase), on=[applicant], held=ef.SURE)
    never = [t.phrase for t in p.things if t.handle != target and t.handle not in put]
    print("  Never asked:  %s" % ("; ".join(never) if never else "nothing"))
    print()
    print(a.say())


def main():
    p = scheme()
    print("===== Applicant 1: income verified, no debt, project starts in time =====\n")
    interview(p, {INCOME: "yes", DEBT: "no", START: "yes"})
    print("\n===== Applicant 2: income not verified =====\n")
    interview(p, {INCOME: "no", DEBT: "no", START: "yes"})
    print("\n===== Applicant 3: does not know whether the income is verified; the rest is in order =====\n")
    interview(p, {INCOME: "I do not know", DEBT: "no", START: "yes"})
    print("\n===== Applicant 4: does not know about the income, and has a debt to the scheme =====\n")
    interview(p, {INCOME: "I do not know", DEBT: "yes", START: "yes"})

    print("\n===== The scheme adds residence in the region.  No line of the interview's code is changed =====\n")
    p2 = scheme(with_region=True)
    interview(p2, {INCOME: "yes", DEBT: "no", START: "yes", REGION: "no"})

    print("\n===== Had the officer added the requirement and left the statement of what is enough as it was =====\n")
    p3 = scheme(with_region=True, restated=False)
    case = ef.Case.begin(p3, about="an applicant who meets the first three conditions and lives elsewhere")
    applicant = case.source("the applicant")
    for x in (INCOME, ef.Not(DEBT), START, ef.Not(REGION)):
        case.given(x, on=[applicant], held=ef.SURE)
    print(ef.Body([p3]).ask(ef.IsItSo(ELIGIBLE), standing_in=p3, case=case).say())


if __name__ == "__main__":
    main()
