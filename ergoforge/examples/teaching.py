# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Teaching. Run:  python ergoforge/examples/teaching.py

A student sets down what they believe and what the textbook says, then enters the textbook's example.
The library knows no physics. It reports that the student's statements cannot all stand.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import ergoforge as ef          # noqa: E402


HEAVIER = "the hammer is heavier than the feather"
VACUUM = "they are dropped together in a vacuum"
FIRST = "the hammer lands first"


def main():
    p = ef.Piece.begin(about="falling objects", by="a student")
    me = p.source("what I believe")
    book = p.source("the textbook, chapter 3")
    p.state(kind=ef.FOLLOWS_FROM, when=HEAVIER, then=FIRST, holds=ef.ALWAYS, on=[me], held=ef.SURE).confirm()
    p.state(kind=ef.FOLLOWS_FROM, when=VACUUM, then=ef.Not(FIRST), holds=ef.ALWAYS, on=[book], held=ef.SURE).confirm()
    p.confirm(by="the student")

    case = ef.Case.begin(p, about="the textbook's example")
    b = case.source("the textbook, chapter 3")
    case.given(HEAVIER, on=[b], held=ef.SURE)
    case.given(VACUUM, on=[b], held=ef.SURE)

    print("===== Does the hammer land first? =====\n")
    print(ef.Body([p]).ask(ef.IsItSo(FIRST), standing_in=p, case=case).say())

    print("\n===== The student qualifies the first statement, and asks again =====\n")
    p2 = ef.Piece.begin(about="falling objects", by="a student")
    me = p2.source("what I believe")
    book = p2.source("the textbook, chapter 3")
    p2.state(kind=ef.FOLLOWS_FROM, when=HEAVIER, then=FIRST, holds=ef.NORMALLY, except_when=VACUUM,
             if_unknown=ef.HOLD_BACK, on=[me], held=ef.FAIRLY_SURE).confirm()
    p2.state(kind=ef.FOLLOWS_FROM, when=VACUUM, then=ef.Not(FIRST), holds=ef.ALWAYS, on=[book], held=ef.SURE).confirm()
    p2.confirm(by="the student")
    case2 = ef.Case.begin(p2, about="the textbook's example")
    b = case2.source("the textbook, chapter 3")
    case2.given(HEAVIER, on=[b], held=ef.SURE)
    case2.given(VACUUM, on=[b], held=ef.SURE)
    print(ef.Body([p2]).ask(ef.IsItSo(FIRST), standing_in=p2, case=case2).say())


if __name__ == "__main__":
    main()
