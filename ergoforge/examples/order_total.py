# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An order's total, worked out from its parts. Run:  python ergoforge/examples/order_total.py

A shop's policy says that an order whose total is over 5,000 pounds needs a manager's approval, and that the total is
the goods value plus the delivery charge. The limit is written once, on the total. It applies whether an order form
gives the total or its parts, and an order form whose total does not agree with its parts is reported, not settled.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import ergoforge as ef          # noqa: E402

ASK = "a manager must approve the order"


def main():
    policy = ef.Piece.begin(about="orders", by="a shop's manager")
    rules = policy.source("the order policy")
    for amount in ("the goods value", "the delivery charge", "the total"):
        policy.amount(amount, "pound")
    total = policy.define("the total", "{the goods value} + {the delivery charge}", on=[rules], held=ef.SURE)
    print(total.say())
    total.confirm()
    policy.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
    policy.state(kind=ef.FOLLOWS_FROM, when="the order is large", then=ASK, holds=ef.ALWAYS, on=[rules],
                 held=ef.SURE).confirm()
    policy.confirm(by="the shop's manager")
    body = ef.Body([policy])

    forms = [("order 1: the parts", {"the goods value": "4800 pound", "the delivery charge": "300 pound"}),
             ("order 2: the total", {"the total": "5100 pound"}),
             ("order 3: the goods value only", {"the goods value": "4800 pound"}),
             ("order 4: a total that does not agree with its parts",
              {"the total": "5100 pound", "the goods value": "100 pound", "the delivery charge": "100 pound"})]
    for about, amounts in forms:
        case = ef.Case.begin(policy, about=about)
        form = case.source("the order form")
        for amount, figure in amounts.items():
            case.amount(amount, figure, on=[form], held=ef.SURE)
        print()
        print("=====", about, "=====")
        print(body.ask(ef.IsItSo(ASK), standing_in=policy, case=case).say())


if __name__ == "__main__":
    main()
