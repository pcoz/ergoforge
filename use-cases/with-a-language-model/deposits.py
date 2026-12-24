# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The piece of knowledge this use case asks questions of: three rules of a firm's inventory guide on deposits.

Replace `build`, `ASKED_ABOUT` and `FROM_CONVERSATION` with your own. Nothing else in the use case depends on
what the rules say.
"""
import ergoforge as ef

ASKED_ABOUT = "a deduction can be supported"

# What may be learnt from a conversation: the things a person could have seen or been told. The two things the
# rules conclude ("the wear is fair wear and tear", and the thing asked about) are left out, so that the model
# cannot supply a conclusion as if it were a fact.
FROM_CONVERSATION = ("the carpet is worn after a long tenancy",
                     "the carpet was near the end of its life",
                     "the tenant left a stain that cleaning did not remove")


def build():
    """The confirmed piece, and the body of pieces a question is asked of."""
    rules = ef.Piece.begin(about="deposits", by="a property manager")
    guide = rules.source("the firm's inventory guide")
    rules.state(kind=ef.FOLLOWS_FROM, when="the carpet is worn after a long tenancy",
                then="the wear is fair wear and tear", holds=ef.NORMALLY,
                except_when="the carpet was near the end of its life", if_unknown=ef.TAKE_AS_NOT,
                on=[guide], held=ef.SURE).confirm()
    rules.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
                then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
    rules.state(kind=ef.FOLLOWS_FROM, when="the tenant left a stain that cleaning did not remove",
                then="a deduction can be supported", holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
    rules.confirm(by="the property manager")
    return rules, ef.Body([rules])
