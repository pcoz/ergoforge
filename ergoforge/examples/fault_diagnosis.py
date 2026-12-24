# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Fault diagnosis. Run:  python ergoforge/examples/fault_diagnosis.py

A hydraulics engineer states what brings about what. A technician reports a slow cylinder and asks what
could account for it, and then what a change would do.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import ergoforge as ef          # noqa: E402


SEAL = "the rod seal is leaking"
PUMP = "the pump is worn"
LOW = "the system pressure is low"
SLOW = "the cylinder is slow"


def piece(only_goes_with=False):
    p = ef.Piece.begin(about="the press's hydraulic circuit", by="a hydraulics engineer")
    maker = p.source("the maker's service manual")
    own = p.source("my own experience")
    if only_goes_with:
        p.state(kind=ef.GOES_WITH, this=SLOW, that=LOW, holds=ef.ALWAYS, on=[maker], held=ef.SURE).confirm()
        return p
    p.state(kind=ef.BRINGS_ABOUT, this=SEAL, that=LOW, holds=ef.ALWAYS, on=[maker], held=ef.SURE).confirm()
    p.state(kind=ef.BRINGS_ABOUT, this=PUMP, that=LOW, holds=ef.NORMALLY, on=[own], held=ef.FAIRLY_SURE).confirm()
    p.state(kind=ef.BRINGS_ABOUT, this=LOW, that=SLOW, holds=ef.ALWAYS, on=[maker], held=ef.SURE).confirm()
    return p


def main():
    p = piece()
    p.confirm(by="the hydraulics engineer")
    case = ef.Case.begin(p, about="press 4, when the fault was seen")
    log = case.source("the technician's log")
    case.given(SLOW, on=[log], held=ef.SURE)
    case.given(ef.Not(SEAL), on=[log], held=ef.SURE)
    body = ef.Body([p])

    print("===== What could account for the slow cylinder? =====\n")
    print(body.ask(ef.WhatCouldAccountFor(SLOW), standing_in=p, case=case).say())

    print("\n===== What if the pump were worn: would the cylinder be slow? =====\n")
    fresh = ef.Case.begin(p, about="press 4, a supposition")
    print(body.ask(ef.WhatIf(PUMP, about=SLOW), standing_in=p, case=fresh).say())

    print("\n===== The same question to a piece that says only what goes together =====\n")
    q = piece(only_goes_with=True)
    q.confirm(by="the hydraulics engineer")
    c = ef.Case.begin(q, about="press 4")
    c.given(SLOW, on=[c.source("the technician's log")], held=ef.SURE)
    print(ef.Body([q]).ask(ef.WhatCouldAccountFor(SLOW), standing_in=q, case=c).say())


if __name__ == "__main__":
    main()
