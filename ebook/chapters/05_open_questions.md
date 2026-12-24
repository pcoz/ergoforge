# 5. Open questions

The function of the first chapter read a missing fact as "no" and returned a result. This chapter describes an answer that says a question is not settled and what a program can do with such an answer.

## Outcomes

A report that does not mention damage has not said that the carpet is undamaged. In a description kept as statements, whatever the statements and the case leave unsaid is treated as **not known**, and an answer to "is it so?" is one of the following:

- the thing **follows** from the statements and the facts;
- its **denial follows**;
- the question is **open** because neither follows.

An exception that is not known is handled as its author chose in the second chapter. It is either taken as not so, with a note in the answer, or it leaves the conclusion open.

## Facts that would settle a question

An open answer comes with the facts that would settle it. Each is a single fact that would decide the question if it were learned, given with the outcome it would lead to. Nothing has yet been recorded about flat 4:

```python
flat4 = ef.Case.begin(lease, about="flat 4")
answer = firm.ask(ef.WhatWouldSettle(deduction), standing_in=lease, case=flat4)
print(answer.say())
```

It prints:

```text
ASKED, standing in "deductions from deposits" (a property manager):   What would settle whether a deduction can be supported?
This case:   flat 4: nothing given.

As this piece holds:   NOT SETTLED.

It turns on:
  if the carpet is worn after a long tenancy:   NO, in the normal course.
  if the wear is fair wear and tear:   NO.
  if it is not so that a deduction can be supported:   NO.
  if a deduction can be supported:   YES.
  if the carpet is damaged:   YES, in the normal course.
Sure to settle it, however they fall:  a deduction can be supported.

Not taken into account:   nothing you told me was left out.
Examined:   this piece only.  Whether the pieces agree was not checked; the whole was not audited.
```

A clerk who reads this knows which entries of the check-out report bear on the question and what each would decide. The thing asked about is itself in the list, since learning the answer settles the question.

![An open question names the facts that would settle it, a fact is learned and the question is asked again until it is settled](../../docs/images/open-question.svg)

## Learning a fact

The facts of a case usually arrive over time. A new fact can take away a conclusion that held only in the normal course, and the conclusions that are withdrawn are listed when the fact is learned. A conclusion that held always stays, provided the new fact is consistent with the case.

An inspector now reports that the carpet of flat 3 was near the end of its life:

```python
later, withdrawn = flat3.learn("the carpet was near the end of its life", on=[report], held=ef.SURE)
for change in withdrawn:
    print(change["thing"], change["before"], "->", change["after"])
```

It prints:

```text
the wear is fair wear and tear ('FOLLOWS', 'normally') -> ('OPEN', None)
a deduction can be supported ('DENIAL_FOLLOWS', 'normally') -> ('OPEN', None)
the carpet is damaged ('DENIAL_FOLLOWS', 'normally') -> ('OPEN', None)
```

The exception to the rule about worn carpets is now known to be so. The rule no longer applies to flat 3, and each conclusion that rested on it is open again. The case that was learned from is unchanged, and the new fact is in a new case.

## Enquiries

A program that asks a person for facts can be built on the two steps just described. It asks the statements whether the question is settled. While the question is open it takes one of the facts that would settle it, puts that fact to the person and adds the reply to the case.

A grants officer states what is enough for an application to be eligible and what is required for it:

```python
INCOME = "the applicant's income is verified"
DEBT = "the applicant has a debt to the scheme"
START = "the project starts within twelve months"
ELIGIBLE = "the application is eligible"

scheme = ef.Piece.begin(about="eligibility for a grant", by="a grants officer")
rules = scheme.source("the scheme rules")
for parts in (dict(kind=ef.FOLLOWS_FROM, when=[INCOME, ef.Not(DEBT), START], then=ELIGIBLE),
              dict(kind=ef.REQUIRED_FOR, this=INCOME, that=ELIGIBLE),
              dict(kind=ef.REQUIRED_FOR, this=START, that=ELIGIBLE),
              dict(kind=ef.FOLLOWS_FROM, when=DEBT, then=ef.Not(ELIGIBLE))):
    scheme.state(holds=ef.ALWAYS, on=[rules], held=ef.SURE, **parts).confirm()
scheme.confirm(by="the grants officer")
office = ef.Body([scheme])


def interview(replies):
    """Ask the applicant about facts that would settle the question until it is settled or none is left."""
    case = ef.Case.begin(scheme, about="one application")
    applicant = case.source("the applicant")
    asked = []
    while True:
        answer = office.ask(ef.IsItSo(ELIGIBLE), standing_in=scheme, case=case)
        if answer.outcome != ef.OPEN:
            return answer.outcome, len(asked)
        would_settle = [fact["thing"] for fact in answer.record()["open"]["in this case"]]
        to_ask = [thing for thing in would_settle if thing != ELIGIBLE and thing not in asked]
        if not to_ask:
            return answer.outcome, len(asked)
        asked.append(to_ask[0])
        reply = replies.get(to_ask[0])              # True, False, or None for "I do not know"
        if reply is not None:
            case.given(to_ask[0] if reply else ef.Not(to_ask[0]), on=[applicant], held=ef.SURE)


print(interview({INCOME: True, DEBT: False, START: True}))
print(interview({INCOME: False, DEBT: False, START: True}))
print(interview({INCOME: None, DEBT: True, START: True}))
print(interview({INCOME: None, DEBT: False, START: True}))
```

It prints:

```text
('FOLLOWS', 3)
('DENIAL_FOLLOWS', 1)
('DENIAL_FOLLOWS', 2)
('OPEN', 3)
```

Each line gives the outcome for one applicant and the number of questions that were put.

- The first applicant was asked three questions and is eligible.
- The second was asked one. An income that is not verified settles the matter, and the questions about the debt and the starting date were never put.
- The third did not know whether the income was verified. A debt to the scheme settled the matter at the second question.
- The fourth did not know about the income either, and the other two replies were in order. The question stays open because eligibility turns on the income.

The function holds no list of questions and no order for them. Both come from the officer's four statements. If the scheme adds a condition, the officer adds it to the statements, and the same function asks about it. The program `interview.py` among the library's examples shows that change.

## Statements that cannot stand together

The facts of a case can contradict the statements of a piece. A clerk's notes on flat 7 call the wear fair wear and tear and also record the carpet as damaged, and the manager's third statement says that the two cannot both be so.

```python
flat7 = ef.Case.begin(lease, about="flat 7")
notes = flat7.source("the clerk's notes")
flat7.given("the wear is fair wear and tear", on=[notes], held=ef.SURE)
flat7.given("the carpet is damaged", on=[notes], held=ef.SURE)

answer = firm.ask(ef.IsItSo(deduction), standing_in=lease, case=flat7)
print(answer.outcome)
for member in answer.record()["clashes"][0]:
    print(member["text"], " (" + member["from"] + ")")
```

It prints:

```text
PIECE_WANTING
The wear is fair wear and tear.  (this case; the clerk's notes; sure)
The carpet is damaged.  (this case; the clerk's notes; sure)
It cannot be so both that the wear is fair wear and tear and that the carpet is damaged.  (statement 3; the firm's inventory guide; sure)
```

No conclusion is drawn from a contradiction, and the answer in sentences says so:

> No answer is given.  This is a finding about the piece and the case.

The record names the smallest set of facts and statements that cannot all stand (a minimal unsatisfiable set), so that the clerk or the manager can decide which of them is wrong.

---

Previous: [Grounds](04_grounds.md) | [Contents](../index.md) | Next: [Pieces and joints](06_pieces_and_joints.md)
