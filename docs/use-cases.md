<!-- Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE. -->
# ErgoForge use cases

## Introduction

A shop's returns policy, an insurer's terms of cover and an engineer's knowledge of a machine are held by people as sentences: normally this follows from that, unless something else is so, on the authority of a named document. A program that has to apply them is usually given them as code, which returns a result. Giving the grounds of that result, saying what it assumed or finding which facts would settle it each has to be written as further code, or done by a person who goes back to the policy.

ErgoForge takes the sentences down as statements, reads each one back to its author and answers questions from them. Every answer names the statements and facts it rests on, and all of it is derived from the same statements. Where the facts do not settle a question, the answer names the facts that would.

This document lists the situations in which that is useful. For each one it names the calls that do the work and gives a small example that runs. It ends with the situations that the library does not suit. The [guide](guide.md) describes every call, and the book, [Executable Rules in Plain Language](../ebook/index.md), explains the idea.

The rules in the examples are invented for illustration and state no real law, policy or contract.

## Summary

The table lists the use cases in three groups.

| Group | Use case | Main calls |
|---|---|---|
| Writing rules down | A policy in draft | `Piece.state`, `Statement.means`, `Body.ask` |
| | A specialist's knowledge | `Piece.source`, `Piece.not_understood`, `Piece.save` |
| | Statements drafted by a language model | `Piece.state`, `Statement.say`, `Statement.confirm` |
| Deciding cases | A case decided under a policy | `IsItSo`, `Answer.record`, `Case.learn` |
| | A decision that waits on an amount | `Piece.limit`, `Case.amount`, `Answer.missing_amounts` |
| | A question for two departments | `Joint.correspond`, `Body.ask` with `across=True` |
| | A record for audit | `Answer.record`, `save`, `read` |
| Enquiring | An interview | `Answer.record`, `Case.given` |
| | A fault with several possible causes | `WhatCouldAccountFor`, `WhatIf` |
| | A claim under examination | `WhatCouldAccountFor`, `CouldItBe` |

The examples use three of the library's terms. One person's statements about one subject are a **piece**. The facts of one situation are a **case**. A phrase that a statement uses and that can be so or not so is a **thing** of the piece.

The examples run in the order in which they appear, and each continues from the ones before.

## Writing rules down

The use cases in this group concern the person who knows the subject. Each statement is read back to that person, and only a confirmed statement is used.

### A policy in draft

**Situation.** A policy is being written. An error in its wording is usually found later, when a case arrives that the wording decides in a way nobody intended.

**Use.** Write each rule with `Piece.state`. `Statement.means` says what the rule commits its author to and what it leaves open. The author can then try the draft on a case before the policy is issued. Where two rules cannot both hold for that case, no answer is given and the rules at fault are named.

```python
import ergoforge as ef

expenses = ef.Piece.begin(about="expenses", by="a finance manager")
handbook = expenses.source("the staff handbook")
needed = expenses.state(kind=ef.REQUIRED_FOR, this="a receipt is attached", that="the claim is paid",
                        holds=ef.ALWAYS, on=[handbook], held=ef.SURE)
print(needed.means())
needed.confirm()
expenses.state(kind=ef.FOLLOWS_FROM, when="the claim is for a train fare", then="the claim is paid",
               holds=ef.ALWAYS, on=[handbook], held=ef.SURE).confirm()
expenses.confirm(by="the finance manager")

trial = ef.Case.begin(expenses, about="a train fare with no receipt")
supposed = trial.source("a case made up to try the draft")
trial.given("the claim is for a train fare", on=[supposed], held=ef.SURE)
trial.given(ef.Not("a receipt is attached"), on=[supposed], held=ef.SURE)
answer = ef.Body([expenses]).ask(ef.IsItSo("the claim is paid"), standing_in=expenses, case=trial)
print(answer.outcome)
for member in answer.record()["clashes"][0]:
    if member["member"] == "statement":
        print(member["text"])
```

It prints:

```text
This means: where the claim is paid, a receipt is attached. So where it is not so that a receipt is attached, it is not so that the claim is paid.
It does not mean that, where a receipt is attached, the claim is paid: it says only that the one is needed for the other.
PIECE_WANTING
The claim is paid only if a receipt is attached.
If the claim is for a train fare, then the claim is paid.
```

The read-back shows that a receipt is needed for payment and has not been said to be enough for it. The trial case shows that the two rules cannot both hold always, so one of them needs an exception or should hold only normally.

`Piece.check` reads the whole draft back before it is confirmed. Where one rule holds normally and another always, it names the two and says which will prevail.

**What it does not claim.** A clash between two rules that both hold always is found when a case meets both, as the trial case here does. A draft that has passed the cases tried may still clash on a case that nobody tried.

### A specialist's knowledge

**Situation.** A specialist is about to leave or is asked the same questions so often that little time is left for other work. A written account of what they know cannot be questioned, and a program written from it cannot be read by the specialist.

**Use.** Take the specialist's statements down with the source of each and how firmly it is held. Read each back with `Statement.say` for confirmation. A remark that fits no kind of statement is kept in the specialist's words with `Piece.not_understood`, and every later answer lists it as not taken into account. `Piece.save` stores the piece as a text file that a person can read.

```python
heating = ef.Piece.begin(about="heating systems", by="a heating engineer")
manual = heating.source("the maker's manual")
experience = heating.source("my own experience")
heating.state(kind=ef.FOLLOWS_FROM, when="the gauge reads below one bar", then="the system has lost water",
              holds=ef.NORMALLY, on=[manual], held=ef.SURE).confirm()
heating.state(kind=ef.GOES_WITH, this="the pressure falls overnight", that="a valve is leaking",
              holds=ef.NORMALLY, on=[experience], held=ef.FAIRLY_SURE).confirm()
heating.not_understood("the old boilers knock before they fail")
heating.confirm(by="the heating engineer")

visit = ef.Case.begin(heating, about="a call-out")
visit.given("the pressure falls overnight", on=[visit.source("the householder")], held=ef.SURE)
answer = ef.Body([heating]).ask(ef.IsItSo("a valve is leaking"), standing_in=heating, case=visit)
print(answer.outcome, answer.holds, answer.firmness)
for member in answer.record()["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
for line in answer.record()["not_taken_in"]:
    print(line.strip())
```

It prints:

```text
FOLLOWS normally ['fairly sure']
The pressure falls overnight.  (this case; the householder; sure)
Normally, where the pressure falls overnight, it is found too that a valve is leaking.  (statement 2; my own experience; fairly sure)
Not taken into account:   1 thing you told me that I could not take in:
"the old boilers knock before they fail"   I cannot say whether it bears on this.
```

A colleague who asks after the engineer has left is told that the answer rests on the engineer's own experience and is held fairly sure. The remark about old boilers is shown with every answer, so nobody takes the piece to cover it.

### Statements drafted by a language model

**Situation.** A language model can read a policy document and propose rules from it far faster than a person can write them. A proposed rule may be wrong, and it may be stated more strongly than the document supports.

**Use.** Treat each of the model's drafts as a proposal. `Piece.state` takes a draft down unconfirmed and refuses one that lacks a part. `Statement.say` gives the sentence to read to the person who owns the policy, and `Statement.confirm` is called only when that person agrees. The sentence includes the source and the firmness, so the person confirms those as well. A piece that holds an unconfirmed statement cannot be asked anything.

```python
permits = ef.Piece.begin(about="parking permits", by="a council officer")
scheme = permits.source("the permit scheme")
drafts = [      # as a language model might return them
    dict(kind=ef.REQUIRED_FOR, this="the applicant lives in the zone", that="a permit is issued",
         holds=ef.ALWAYS, held=ef.SURE),
    dict(kind=ef.FOLLOWS_FROM, when="the applicant lives in the zone", then="a permit is issued"),
]
for draft in drafts:
    try:
        proposed = permits.state(on=[scheme], **draft)
    except ef.Incomplete as refusal:
        print("Refused:", refusal)
        continue
    print("Read to the officer:", proposed.say())
try:
    ef.Body([permits]).ask(ef.IsItSo("a permit is issued"), standing_in=permits)
except ef.NotConfirmed as refusal:
    print("Refused:", refusal)
```

It prints:

```text
Read to the officer: You are sure, on the permit scheme, that a permit is issued only if the applicant lives in the zone.
Refused: This cannot be taken down yet. Still to be said: how it holds (always, normally or possibly); how firmly you hold it (sure, fairly sure or unsure).  In a call: holds=, held=.
Refused: Only a confirmed piece can be asked. Read it back and confirm it first.
```

A model can also turn a person's request into one of the six question objects. `Body.ask` refuses a phrase that is not a thing of the piece, and the answer's record gives the question in words to show to the person who asked.

**What it does not claim.** The library checks that a statement is complete and that a person confirmed it. Whether the model read the document rightly is for that person to judge when the statement is read back.

## Deciding cases

The use cases in this group start from a confirmed piece and the facts of one case.

### A case decided under a policy

**Situation.** Staff apply a policy to individual cases, and a decision may be questioned by the person it affects. The decision can be programmed. The explanation is usually written by hand afterwards.

**Use.** Build a `Case` from the facts on file and ask `IsItSo`. The answer gives the outcome, whether it holds always or only in the normal course and how firmly it is held. `Answer.record()` holds the facts and statements that were used, each with its source. It also holds each exception that was taken as not so. `Answer.say()` gives the same in sentences. When a further fact arrives, `Case.learn` returns a new case and lists the conclusions that the fact withdraws.

```python
refunds = ef.Piece.begin(about="refunds", by="a shop manager")
policy = refunds.source("the shop's returns policy")
refunds.state(kind=ef.FOLLOWS_FROM, when="the item was returned within thirty days", then="a refund is due",
              holds=ef.NORMALLY, except_when="the item was made to order", if_unknown=ef.TAKE_AS_NOT,
              on=[policy], held=ef.SURE).confirm()
refunds.confirm(by="the shop manager")

order = ef.Case.begin(refunds, about="order 4417")
receipt = order.source("the till receipt")
order.given("the item was returned within thirty days", on=[receipt], held=ef.SURE)
shop = ef.Body([refunds])
answer = shop.ask(ef.IsItSo("a refund is due"), standing_in=refunds, case=order)
print(answer.outcome, answer.holds, answer.firmness)
for member in answer.record()["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
print("Taken as not so:", [taken["exception"] for taken in answer.record()["presumed"]])

later, withdrawn = order.learn("the item was made to order", on=[receipt], held=ef.SURE)
for change in withdrawn:
    print("Withdrawn:", change["thing"], change["before"], "->", change["after"])
```

It prints:

```text
FOLLOWS normally ['sure']
The item was returned within thirty days.  (this case; the till receipt; sure)
Normally, if the item was returned within thirty days, then a refund is due, unless the item was made to order.  (statement 1; the shop's returns policy; sure)
Taken as not so: ['the item was made to order']
Withdrawn: a refund is due ('FOLLOWS', 'normally') -> ('OPEN', None)
```

A refund is due in the normal course. The receipt does not say whether the item was made to order. The manager allowed that exception to be taken as not so in such a case, and the answer says that this was done. Once the item is known to have been made to order, the conclusion is withdrawn and the question is open.

**What the developer supplies.** The mapping from the fields of a record to the phrases of the piece and a source for each fact.

### A decision that waits on an amount

**Situation.** A rule sets a limit on an amount, and the amount for a case is missing or is known only as a range that crosses the limit.

**Use.** `Piece.amount` names the amount and `Piece.limit` sets the limit, which then counts as a thing that is so or not so. `Case.amount` gives a figure or a range. The limit is worked out by the library [certified-maths](https://github.com/pcoz/certified-maths). Where the figures do not decide it the answer is open, and `Answer.missing_amounts` reports the amount in the form of the library [hole-form](https://github.com/pcoz/hole-form) and says what each range of figures would decide.

```python
parcels = ef.Piece.begin(about="parcels", by="a dispatch manager")
carrier = parcels.source("the carrier's terms")
parcels.amount("the weight of the parcel", "kg")
parcels.limit("the parcel is over 30 kg", "{the weight of the parcel}", ef.OVER, "30 kg")
parcels.state(kind=ef.DEFINED_AS, this="the parcel goes by freight", that="the parcel is over 30 kg",
              holds=ef.ALWAYS, on=[carrier], held=ef.SURE).confirm()
parcels.confirm(by="the dispatch manager")

parcel = ef.Case.begin(parcels, about="parcel 9")
parcel.amount("the weight of the parcel", between=("28 kg", "32 kg"), on=[parcel.source("the warehouse scale")],
              held=ef.SURE)
answer = ef.Body([parcels]).ask(ef.IsItSo("the parcel goes by freight"), standing_in=parcels, case=parcel)
print(answer.outcome)
for hole in answer.missing_amounts():
    print(hole["thing"], "in", hole["unit"])
    for settles in hole["each_value"]:
        print(" ", settles["range"], "->", settles["outcome"])
```

It prints:

```text
OPEN
the weight of the parcel in kg
  below 30 kg -> no
  exactly 30 kg -> no
  above 30 kg -> yes
```

The program can hold the parcel and ask the warehouse for a closer weight. A weight given as `31500 g` would be converted and would settle the question.

An amount can also be worked out from others. `Piece.define` says, for example, that an order's total is its goods value plus its delivery charge, and the limit is then written once, on the total; it applies whether an order form gives the total or its parts. The program `order_total.py` among the [examples](../ergoforge/examples) asks one limit of four order forms: one that gives the parts, one that gives the total, one that lacks a part, where the question stays open, and one whose total does not agree with its parts, which is reported as unable to stand.

### A question for two departments

**Situation.** A question in one department depends on what another department knows. Each has its own terms, and a shared model would need both to agree on one vocabulary and to maintain it together.

**Use.** Each department writes its own piece. A third person writes a `Joint`. With `Joint.correspond` that person states how a term of one piece corresponds to a term of the other and gives a reason and a firmness. `Body.ask` with `across=True` then draws on both pieces. The answer names the joint among its grounds and is held no more firmly than the joint.

```python
accounts = ef.Piece.begin(about="credit control", by="a credit controller")
terms = accounts.source("the credit terms")
accounts.state(kind=ef.FOLLOWS_FROM, when="the customer's account is on stop", then=ef.Not("the order is cleared"),
               holds=ef.ALWAYS, on=[terms], held=ef.SURE).confirm()
accounts.confirm(by="the credit controller")

warehouse = ef.Piece.begin(about="dispatch", by="a warehouse supervisor")
procedure = warehouse.source("the dispatch procedure")
warehouse.state(kind=ef.REQUIRED_FOR, this="accounts have released the order", that="the goods are sent",
                holds=ef.ALWAYS, on=[procedure], held=ef.SURE).confirm()
warehouse.confirm(by="the warehouse supervisor")

joint = ef.Joint.begin(accounts, warehouse, by="an operations manager")
joint.correspond(a="the order is cleared", b="accounts have released the order", how=ef.EACH_EXACTLY,
                 why="the warehouse treats an order as released when accounts clear it", held=ef.FAIRLY_SURE,
                 carries=[ef.WHAT_FOLLOWS])
joint.confirm(by="the operations manager")

stopped = ef.Case.begin(accounts, about="order 310")
stopped.given("the customer's account is on stop", on=[stopped.source("the sales ledger")], held=ef.SURE)
firm = ef.Body([accounts, warehouse], [joint])
sent = ef.IsItSo("the goods are sent")
alone = firm.ask(sent, standing_in=warehouse, case=[stopped])
across = firm.ask(sent, standing_in=warehouse, case=[stopped], across=True)
print(alone.outcome, "|", across.outcome, across.holds, across.firmness)
for member in across.record()["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
```

It prints:

```text
OPEN | DENIAL_FOLLOWS always ['fairly sure']
Each is so exactly when the other is: the order is cleared (credit control); accounts have released the order (dispatch).  (the joint by an operations manager; fairly sure)
The customer's account is on stop.  (the case in "credit control"; the sales ledger; sure)
The goods are sent only if accounts have released the order.  (statement 1 of "dispatch"; the dispatch procedure; sure)
If the customer's account is on stop, then it is not so that the order is cleared.  (statement 1 of "credit control"; the credit terms; sure)
```

Asked of the warehouse alone, the question is open because the warehouse knows nothing of customers' accounts. Asked across the joint, the goods are not sent. Neither piece was changed, and each line of the grounds names the piece or the joint it came from.

### A record for audit

**Situation.** A decision is examined months after it was made. The organisation has to show what its rules were, what it knew of the case and why the rules gave that result.

**Use.** Store `Answer.record()` with the decision and keep the piece and the case with `save`. The record is plain data: the question, the outcome, the facts and statements used with their sources, what was taken for granted and which pieces were examined. Anyone who has the library can read the stored piece and case and put the question again.

```python
import json
import os
import tempfile

answer = shop.ask(ef.IsItSo("a refund is due"), standing_in=refunds, case=order)
kept = json.dumps(answer.record())
folder = tempfile.mkdtemp()
refunds.save(os.path.join(folder, "refunds.txt"))
order.save(os.path.join(folder, "order-4417.txt"))

stored_piece = ef.Piece.read(os.path.join(folder, "refunds.txt"))
stored_case = ef.Case.read(os.path.join(folder, "order-4417.txt"), stored_piece)
again = ef.Body([stored_piece]).ask(ef.IsItSo("a refund is due"), standing_in=stored_piece, case=stored_case)
print(json.dumps(again.record()) == kept)
```

It prints:

```text
True
```

**What it does not claim.** The record shows what followed from the statements and the facts on file. It does not show that the facts were true.

## Enquiring

The use cases in this group use an answer to decide what to find out next.

### An interview

**Situation.** A form or an intake interview asks a series of questions, and the question that comes next depends on the replies so far. A developer writes that branching by hand and rewrites it when the policy behind the form changes.

**Use.** Ask the piece whether the matter is settled. While the answer is open, its record lists each fact that would settle it. Put one of those facts to the person, add the reply with `Case.given` and ask again.

The council officer of the earlier example confirms the model's first draft and adds two statements of their own. The same piece then conducts the interview:

```python
LIVES = "the applicant lives in the zone"
CAR = "the car is registered at the applicant's address"
PERMIT = "a permit is issued"
proposed.confirm()
permits.state(kind=ef.REQUIRED_FOR, this=CAR, that=PERMIT, holds=ef.ALWAYS, on=[scheme], held=ef.SURE).confirm()
permits.state(kind=ef.FOLLOWS_FROM, when=[LIVES, CAR], then=PERMIT, holds=ef.ALWAYS, on=[scheme],
              held=ef.SURE).confirm()
permits.confirm(by="the council officer")
council = ef.Body([permits])


def interview(replies):
    case = ef.Case.begin(permits, about="one application")
    applicant = case.source("the applicant")
    asked = []
    while True:
        answer = council.ask(ef.IsItSo(PERMIT), standing_in=permits, case=case)
        would_settle = [] if answer.outcome != ef.OPEN else [
            fact["thing"] for fact in answer.record()["open"]["in this case"] if fact["thing"] not in asked + [PERMIT]]
        if not would_settle:
            return answer.outcome, asked
        asked.append(would_settle[0])
        case.given(asked[-1] if replies[asked[-1]] else ef.Not(asked[-1]), on=[applicant], held=ef.SURE)


print(interview({LIVES: True, CAR: True}))
print(interview({LIVES: False, CAR: True}))
```

It prints:

```text
('FOLLOWS', ['the applicant lives in the zone', "the car is registered at the applicant's address"])
('DENIAL_FOLLOWS', ['the applicant lives in the zone'])
```

The second applicant was asked one question because an address outside the zone settles the matter. The function holds no list of questions. The program `interview.py` among the [examples](../ergoforge/examples) runs the same loop and runs it again after a condition has been added to the scheme.

**What it does not claim.** The loop asks about a fact only when the answer lists it as one that would settle the question. It does not choose the cheapest order of asking, which depends on what each fact costs to obtain.

### A fault with several possible causes

**Situation.** Something has been observed, such as an engine that does not turn over, and an engineer knows what brings such a thing about. A technician needs the possible causes and needs to know which of them the facts already rule out.

**Use.** The engineer states each cause with the kind `BRINGS_ABOUT`. `WhatCouldAccountFor` lists each possible cause and says whether it is so, can be so or is ruled out in the case. `WhatIf` says what a change would bring about along the same statements.

```python
car = ef.Piece.begin(about="a car that will not start", by="a mechanic")
workshop = car.source("the workshop manual")
car.state(kind=ef.BRINGS_ABOUT, this="the battery is flat", that="the engine does not turn over",
          holds=ef.NORMALLY, on=[workshop], held=ef.SURE).confirm()
car.state(kind=ef.BRINGS_ABOUT, this="the starter motor has failed", that="the engine does not turn over",
          holds=ef.ALWAYS, on=[workshop], held=ef.SURE).confirm()
car.state(kind=ef.FOLLOWS_FROM, when="the headlights are bright", then=ef.Not("the battery is flat"),
          holds=ef.ALWAYS, on=[workshop], held=ef.SURE).confirm()
car.confirm(by="the mechanic")

call = ef.Case.begin(car, about="a roadside call")
driver = call.source("the driver")
call.given("the engine does not turn over", on=[driver], held=ef.SURE)
call.given("the headlights are bright", on=[driver], held=ef.SURE)
garage = ef.Body([car])
answer = garage.ask(ef.WhatCouldAccountFor("the engine does not turn over"), standing_in=car, case=call)
for account in answer.record()["accounting"]["accounts"]:
    print(account["members"], account["stands"])
change = garage.ask(ef.WhatIf("the battery is flat", about="the engine does not turn over"), standing_in=car)
print(change.outcome, change.holds)
```

It prints:

```text
['the starter motor has failed'] can be so
['the battery is flat'] ruled out
FOLLOWS normally
```

A failed starter motor can account for the fault. A flat battery is ruled out by the bright headlights. The last line says that a flat battery would stop the engine turning over in the normal course.

**What it does not claim.** The list holds the causes that the engineer stated, and the answer in sentences says so:

> The piece does not say that nothing else brings this about; it may be so for a reason the piece does not hold.

### A claim under examination

**Situation.** A person believes that one thing caused another and wants to see how well their grounds support the belief before arguing it. The person may be an analyst, a researcher or a student.

**Use.** State what is known apart from the claim, each statement with its source. Add the claim as a statement of its own. Hold it unsure and give it a source that marks it as the claim. `WhatCouldAccountFor` then shows the claim beside the other accounts. `CouldItBe` asks whether the observation could have come about in a case without the claimed cause.

```python
visitors = ef.Piece.begin(about="the fall in visitors", by="a shop owner")
counter = visitors.source("the door counter over three years")
belief = visitors.source("my own judgement, which is the claim under examination")
visitors.state(kind=ef.BRINGS_ABOUT, this="the road outside is closed", that="fewer people come in",
               holds=ef.NORMALLY, on=[counter], held=ef.SURE).confirm()
visitors.state(kind=ef.BRINGS_ABOUT, this="the shop opens an hour later", that="fewer people come in",
               holds=ef.NORMALLY, on=[belief], held=ef.UNSURE).confirm()
visitors.confirm(by="the shop owner")

march = ef.Case.begin(visitors, about="March")
diary = march.source("the shop diary")
for fact in ("the road outside is closed", "the shop opens an hour later", "fewer people come in"):
    march.given(fact, on=[diary], held=ef.SURE)
owner = ef.Body([visitors])
answer = owner.ask(ef.WhatCouldAccountFor("fewer people come in"), standing_in=visitors, case=march)
for account in answer.record()["accounting"]["accounts"]:
    print(account["members"], account["stands"])

other = ef.Case.begin(visitors, about="a month with the road closed and the old hours")
supposition = other.source("a supposition")
other.given("the road outside is closed", on=[supposition], held=ef.SURE)
other.given(ef.Not("the shop opens an hour later"), on=[supposition], held=ef.SURE)
could = owner.ask(ef.CouldItBe("fewer people come in"), standing_in=visitors, case=other)
print(could.outcome, could.record()["could_normally"])
```

It prints:

```text
['the road outside is closed'] is so
['the shop opens an hour later'] is so
FOLLOWS True
```

Both accounts are so in March, so March does not tell them apart. The last line says that fewer people could have come in, in the normal course, in a month with the road closed and the old hours. The first answer in sentences shows what the claim rests on:

> Normally, where the shop opens an hour later, that brings it about that fewer people come in.   (statement 2; my own judgement, which is the claim under examination; unsure)

The program `examine_a_claim.py` among the examples works through a fuller case.

## Unsuitable uses

The library is the wrong tool in the following situations.

- **Questions in free text.** A question is one of six objects, put in a phrase of the piece. The library contains no language model, and it never decides that two different phrases name the same thing. The folder `use-cases/with-a-language-model` shows how a model on your own machine can read a conversation into a case and put the answer in a sentence, with ErgoForge deciding it and its own account shown as the answer.
- **Calculation.** A limit compares sums of amounts, each multiplied by a written figure. One amount is never multiplied by another, and a limit in months or years is refused. A premium, a price or a tax has to be worked out by other code.
- **Statistics and prediction.** Firmness is one of three grades given by a person. Two lines of reasoning are never combined into a firmer one, and nothing is estimated from data.
- **Reasoning about parts, order in time, comparison, likeness or obligation.** Statements of these kinds are taken down, read back and kept. Every answer lists them as not taken into account.
- **Lists that are meant to be complete.** An author can record that a list is complete. The record is kept, and whatever the piece does not say is still treated as not known.
- **Causes traced through several pieces.** `WhatCouldAccountFor` is answered within one piece. Joints may form a chain, and a question is not reasoned through a loop of joints.
- **Large and densely tangled bodies of rules.** Pieces of 200 things are answered where each statement joins a few of them. Where many statements join many things a search may stop at its limit, and the outcome is then `NOT_REACHED`.
- **Judging whether the rules are right.** An answer is what the statements hold. Whether the statements describe their subject rightly is for the people who know the subject.
