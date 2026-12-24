# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Examining a claim. Run:  python ergoforge/examples/examine_a_claim.py

An analyst claims that a new checkout page caused a fall in sales. First they set down only what they
know apart from the claim, and the facts of the two weeks, and ask what could account for the fall. Then
they add the claim itself, marked as their own judgement and held unsure, to see what it would explain.
The claim is never used as a ground for itself: in the second answer it appears as one account, with its
source and its firmness shown.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import ergoforge as ef          # noqa: E402


PAGE = "the new checkout page was launched"
PRICES = "prices were raised"
FELL = "sales fell"


def piece(with_the_claim):
    p = ef.Piece.begin(about="last month's fall in sales", by="an analyst")
    data = p.source("three years of sales reports")
    p.state(kind=ef.BRINGS_ABOUT, this=PRICES, that=FELL, holds=ef.NORMALLY, on=[data], held=ef.SURE).confirm()
    if with_the_claim:
        view = p.source("my own judgement: the claim under examination")
        p.state(kind=ef.BRINGS_ABOUT, this=PAGE, that=FELL, holds=ef.NORMALLY, on=[view], held=ef.UNSURE).confirm()
    else:
        p.thing(PAGE)                           # named, so that the case can record it; nothing is stated of it
    p.confirm(by="the analyst")
    return p


def weeks(p):
    case = ef.Case.begin(p, about="weeks 12 and 13")
    report = case.source("the weekly sales report")
    for phrase in (PAGE, PRICES, FELL):
        case.given(phrase, on=[report], held=ef.SURE)
    return case


def main():
    p = piece(with_the_claim=False)
    print("===== From what the analyst knows apart from the claim: what could account for the fall? =====\n")
    print(ef.Body([p]).ask(ef.WhatCouldAccountFor(FELL), standing_in=p, case=weeks(p)).say())

    q = piece(with_the_claim=True)
    print("\n===== With the claim added as a hypothesis, held unsure =====\n")
    print(ef.Body([q]).ask(ef.WhatCouldAccountFor(FELL), standing_in=q, case=weeks(q)).say())

    print("\n===== Could sales have fallen in a week with the price rise and without the new page? =====\n")
    other = ef.Case.begin(q, about="a week with the price rise and without the new page")
    r = other.source("a supposition")
    other.given(PRICES, on=[r], held=ef.SURE)
    other.given(ef.Not(PAGE), on=[r], held=ef.SURE)
    print(ef.Body([q]).ask(ef.CouldItBe(FELL), standing_in=q, case=other).say())


if __name__ == "__main__":
    main()
