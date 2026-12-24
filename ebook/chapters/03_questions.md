# 3. Questions

The function of the first chapter answered the one question it was written for. The manager's statements were written with no particular question in view, and this chapter describes the forms of question that can be put to them.

## Forms of question

A question is put about one of the things that the statements mention, in the words their author used for it. The statements and the facts of a case are then searched for what they settle about that thing. The table lists the six forms of question that ErgoForge has.

| Form | Asks |
|---|---|
| **Is it so?** | Whether the thing follows, its denial follows or neither does |
| **Could it be so?** | Whether there is any way for it to be so. One such way is given |
| **Why?** | Every line of reasoning that is enough for it |
| **What would settle it?** | Which facts would settle it if they were learned |
| **What if?** | What would be different if something were made so |
| **What could account for it?** | Which of the possibilities the statements name would have brought about something that was observed |

![One set of statements, written once and confirmed by its author, answers six forms of question](../../docs/images/statements-and-questions.svg)

## Facts of a case

The statements of a piece are general. The facts of one situation are given separately as a **case**, and each fact has a source and a firmness as a statement has.

The check-out report on flat 3 says that the carpet is worn after a long tenancy. It says nothing else that the manager's piece mentions. Three forms of question are put about this flat:

```python
flat3 = ef.Case.begin(lease, about="flat 3")
report = flat3.source("the check-out report")
flat3.given("the carpet is worn after a long tenancy", on=[report], held=ef.SURE)

firm = ef.Body([lease])
deduction = "a deduction can be supported"
for question in (ef.IsItSo(deduction), ef.CouldItBe(deduction), ef.WhatIf("the carpet is damaged", about=deduction)):
    answer = firm.ask(question, standing_in=lease, case=flat3)
    print(answer.record()["question"], answer.outcome)
```

It prints:

```text
Is it so that a deduction can be supported? DENIAL_FOLLOWS
Could it be so that a deduction can be supported? FOLLOWS
What if the carpet is damaged: would it be so that a deduction can be supported? NOT_LICENSED
```

The same four statements gave a different answer to each form of question.

- **Is it so?** The denial follows, which means that no deduction can be supported for flat 3. The next chapter looks at this answer in full.
- **Could it be so?** The statement that makes the wear fair wear and tear holds only normally, so a deduction could be supported.
- **What if?** The piece declines to say, and the next section gives its reason.

For the second question the answer in sentences says where the possibility lies:

> YES, it can be so.  It can be so only where something held normally gives way.

## Questions about change

"What if the carpet were damaged?" asks what a change would bring about (a counterfactual question). The manager's fourth statement tells a reader what to conclude about a carpet that is damaged. Knowledge of what produces what is of a different kind, and the manager's piece holds none. The answer says so in sentences:

```python
print(answer.say())
```

It prints:

```text
ASKED, standing in "deductions from deposits" (a property manager):   What if the carpet is damaged: would it be so that a deduction can be supported?
This case:   flat 3: the carpet is worn after a long tenancy.

This piece cannot say.
  Its statements that mention "the carpet is damaged" (statement 3 and statement 4) say what cannot both be and what follows from what.  None says what brings it about.
  A question about what would be different needs a statement of that kind.

Not taken into account:   nothing you told me was left out.
Examined:   this piece only.  Whether the pieces agree was not checked; the whole was not audited.
```

A question about change is answered from statements of **what brings about what**. A maintenance engineer's piece about a hydraulic press has two of them and one statement of what follows from what:

```python
press = ef.Piece.begin(about="a hydraulic press", by="a maintenance engineer")
manual = press.source("the maintenance manual")
press.state(kind=ef.BRINGS_ABOUT, this="the seal is worn", that="the cylinder is slow", holds=ef.NORMALLY,
            on=[manual], held=ef.SURE).confirm()
press.state(kind=ef.BRINGS_ABOUT, this="the oil is cold", that="the cylinder is slow", holds=ef.NORMALLY,
            on=[manual], held=ef.SURE).confirm()
press.state(kind=ef.FOLLOWS_FROM, when="the press has run for an hour", then=ef.Not("the oil is cold"),
            holds=ef.ALWAYS, on=[manual], held=ef.SURE).confirm()
press.confirm(by="the maintenance engineer")

shift = ef.Case.begin(press, about="Monday's shift")
log = shift.source("the shift log")
shift.given("the cylinder is slow", on=[log], held=ef.SURE)
shift.given("the press has run for an hour", on=[log], held=ef.SURE)

workshop = ef.Body([press])
answer = workshop.ask(ef.WhatCouldAccountFor("the cylinder is slow"), standing_in=press, case=shift)
for account in answer.record()["accounting"]["accounts"]:
    print(account["members"], account["stands"])
change = workshop.ask(ef.WhatIf("the oil is cold", about="the cylinder is slow"), standing_in=press)
print(change.outcome, change.holds)
```

It prints:

```text
['the seal is worn'] can be so
['the oil is cold'] ruled out
FOLLOWS normally
```

A worn seal can account for the slow cylinder. Cold oil would account for it too, but the shift log rules it out because the press has run for an hour. The last line answers the supposition that the oil is cold: the cylinder would be slow in the normal course.

The first answer lists what the engineer named as possible causes and marks each as possible or ruled out. A possible cause is reported as possible, and the answer says how far the engineer's list reaches:

> The piece does not say that nothing else brings this about; it may be so for a reason the piece does not hold.

## Changed rules

When a rule changes, its statement is changed, read back and confirmed again. Every form of question is then answered from the new statement, and the program that asks is not changed.

---

Previous: [Statements](02_statements.md) | [Contents](../index.md) | Next: [Grounds](04_grounds.md)
