# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Reasoning across departments. Run:  python ergoforge/examples/across_departments.py

Purchasing and finance each describe their own part of paying a supplier, in their own words. A third
person says how two of their things correspond. A clerk asks finance's piece a question that depends on
purchasing's.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import ergoforge as ef          # noqa: E402


# Purchasing's words
OVER = "the purchase is over £5,000"
SIGNED = "a manager has signed the order off"
APPROVED = "the order is approved"
# Finance's words
MATCH = "the invoice matches a PO"
STATUS = "the PO is in approved status"
RELEASED = "the payment is released"


def main():
    purchasing = ef.Piece.begin(about="purchasing", by="a buyer")
    pol = purchasing.source("the purchasing policy")
    purchasing.state(kind=ef.REQUIRED_FOR, this=SIGNED, that=APPROVED, holds=ef.ALWAYS, on=[pol], held=ef.SURE).confirm()
    purchasing.confirm(by="the buyer")

    finance = ef.Piece.begin(about="finance", by="an accounts clerk")
    proc = finance.source("the payments procedure")
    finance.state(kind=ef.REQUIRED_FOR, this=STATUS, that=RELEASED, holds=ef.ALWAYS, on=[proc], held=ef.SURE).confirm()
    finance.state(kind=ef.REQUIRED_FOR, this=MATCH, that=RELEASED, holds=ef.ALWAYS, on=[proc], held=ef.SURE).confirm()
    finance.confirm(by="the accounts clerk")

    joint = ef.Joint.begin(purchasing, finance, by="the process owner")
    joint.correspond(a=APPROVED, b=STATUS, how=ef.EACH_EXACTLY,
                     why="finance takes the status from purchasing's approval",
                     held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
    joint.confirm(by="the process owner")
    print("===== The joint, read back =====\n")
    print(joint.say())

    body = ef.Body([purchasing, finance], [joint])
    case = ef.Case.begin(finance, about="invoice 88213")
    ledger = case.source("the purchase ledger")
    case.given(MATCH, on=[ledger], held=ef.SURE)

    print("\n===== Is the payment released?  Asked of finance alone =====\n")
    print(body.ask(ef.IsItSo(RELEASED), standing_in=finance, case=case).say())

    print("\n===== The same, taking purchasing into account =====\n")
    print(body.ask(ef.IsItSo(RELEASED), standing_in=finance, case=case, across=True).say())


if __name__ == "__main__":
    main()
