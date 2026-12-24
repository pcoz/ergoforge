# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Sixty clauses with the negative a person would write, for the test of `sentences.propose_not`.

Forty it should do, and twenty it should decline. Drawn from the fixtures (the carpet piece, Tweety, the accounts
piece, the bosun's piece) and from ordinary policy language, with the hard ones put in on purpose: a clause
with two verbs, "there is ...", plural subjects, "has" as possession against "has been", a clause already negative.

The rule: the first finite verb must be one of is, are, was, were, has, have,
can, will, must, may, does, do, and the negative is made by the plain rule for that word. Where it is not
sure what a rule would do, the clause is to be declined: the proposer never guesses.
"""

DO = [
    # the fixtures
    ("the carpet is worn", "the carpet is not worn"),
    ("the carpet was already near the end of its life", "the carpet was not already near the end of its life"),
    ("a deduction for the carpet can be supported", "a deduction for the carpet cannot be supported"),
    ("the wear is damage", "the wear is not damage"),
    ("the carpet was new at check-in", "the carpet was not new at check-in"),
    ("it is a penguin", "it is not a penguin"),
    ("the boat is passed", "the boat is not passed"),
    ("the boat is chalked up on the board", "the boat is not chalked up on the board"),
    ("the buoyancy is good", "the buoyancy is not good"),
    ("the bung is in", "the bung is not in"),
    ("the ropes are sound", "the ropes are not sound"),                                   # plural subject
    ("a buoyancy bag is torn or flat", "a buoyancy bag is not torn or flat"),
    ("there is water in a buoyancy tank", "there is no water in a buoyancy tank"),        # "there is"
    ("the rudder has a cracked fitting", "the rudder does not have a cracked fitting"),   # "has": possession
    ("the spare rudder has been fitted in its place", "the spare rudder has not been fitted in its place"),  # has been
    ("the boat was left uncovered in rain overnight", "the boat was not left uncovered in rain overnight"),
    ("there is rainwater in the hull", "there is no rainwater in the hull"),
    ("the bosun has passed the boat at the morning check that day",
     "the bosun has not passed the boat at the morning check that day"),                  # "has" before a participle
    ("the account is flagged", "the account is not flagged"),
    ("the hull is sound", "the hull is not sound"),
    # ordinary policy language
    ("the claimant has a valid policy", "the claimant does not have a valid policy"),
    ("the applicants have two references", "the applicants do not have two references"),  # plural, possession
    ("the claim was made within thirty days", "the claim was not made within thirty days"),
    ("the premiums were paid on time", "the premiums were not paid on time"),
    ("the tenant can sublet the flat", "the tenant cannot sublet the flat"),
    ("the insurer will pay the excess", "the insurer will not pay the excess"),
    ("the employee must give notice", "the employee need not give notice"),
    ("the visitor may park here", "the visitor may not park here"),
    ("the applicant does live in the borough", "the applicant does not live in the borough"),
    ("the members do pay a fee", "the members do not pay a fee"),
    ("there are arrears on the account", "there are no arrears on the account"),
    ("there is a dispute about the deposit", "there is no dispute about the deposit"),
    ("there were two witnesses", "there were not two witnesses"),
    ("there was an accident", "there was no accident"),
    ("the loan has been repaid", "the loan has not been repaid"),
    ("the parties have agreed the terms", "the parties have not agreed the terms"),
    ("the claimant's car is insured", "the claimant's car is not insured"),
    ("the debt is always paid in full", "the debt is not always paid in full"),
    ("the vehicle has an MOT certificate", "the vehicle does not have an MOT certificate"),
    ("the members are able to vote", "the members are not able to vote"),
]

DECLINE = [
    "the tenancy ran two years or more",            # first verb not in the list
    "the wear is fair wear and tear",               # "and" after the verb: it cannot tell a phrase from a clause
    "with a pet in the property we expect a bit more wear",
    "it flies",
    "the boat goes out",
    "a buoyancy tank leaks",
    "the boat is Wayfarer 1 or Wayfarer 2 and the tank holds no more than about a cupful",   # two verbs
    "the claim is not valid",                       # already negative
    "the boat cannot go out",                       # already negative
    "there is no damage",                           # already negative
    "the bung isn't in",                            # already negative
    "the tenant has to give notice",                # "has to": neither possession nor a participle
    "the rudder has cracked fittings",              # "has" + a word in -ed + a noun: possession or not, unsure
    "the boat is fit and the rudder is sound",      # two verbs
    "the hull is sound when the boat is dry",       # two verbs, a clause inside
    "the claim should be paid",                     # first verb not in the list
    "the boat that is chalked up is passed",        # the first "is" is inside the subject
    "the account is open or the payment is due",    # two verbs
    "is fit",                                       # no subject
    "the goods are damaged, but repairable",        # a comma after the verb
]

assert len(DO) == 40 and len(DECLINE) == 20
