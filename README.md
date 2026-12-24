<!-- Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE. -->
# ErgoForge

## Introduction

ErgoForge is a Python library for the decisions a program makes on rules. It takes the place of the construct that classical programming uses for those decisions, **IF-THEN-ELSE**.

In the classical method a programmer reads each rule and writes it into the program as a condition and a branch. The program tests the conditions in the order they were written and returns whatever the branch it reaches returns. With ErgoForge **the rules are written down as statements**. Each statement says what follows from what, how it holds (always, normally or possibly), what it rests on and how firmly it is held. The facts of a case are given, a question is asked and ErgoForge works out the answer from the statements.

The change is fundamental, since it reaches every part of the construct:

| | IF-THEN-ELSE | ErgoForge |
|---|---|---|
| **A rule** | Is written into a branch at one place in an order of tests | Is a statement that stands alone. ErgoForge finds the statements that bear on a question in whatever order they were written |
| **The question** | The branches answer the one question they were written for | The same statements answer six forms of question: whether something is so, whether it could be, why, which facts would settle it, how it would stand after a change and what could account for an observation |
| **A condition** | Comes out true or false. A fact that nobody has supplied is an error or a default that somebody chose | May rest on a fact that is not known. The answer is then `OPEN` and names the facts that would settle it |
| **An exception** | Is a further branch, and a change to a rule is a change to the code | Is part of the statement, which can hold normally and name its exceptions. The person who knows the subject changes the statement |
| **The `else`** | Takes every case the conditions did not catch | "It is not so", "the facts do not settle it" and "the rules and the facts cannot all stand" are different outcomes |
| **The result** | Is a value | Is an answer with the statements and facts it rests on, how it holds, how firmly it is held and what it took for granted |

Everything in the right-hand column can be had in classical code by writing it: a function that gives the reasons, another that lists the missing facts, a check before each test. That code is written for each rule and has to be kept in step with it. ErgoForge derives all of it from the statements that govern the decision, so the person who knows the subject writes the knowledge once (in the usual term, a declarative representation) and the same statements answer questions that nobody planned for.

A program that uses ErgoForge still branches on what to do with an answer, and its steps and loops are written as before. ErgoForge is called at the points where the program decides something on rules.

ErgoForge has no language model in it. It sends nothing over a network, and every answer is worked out from what it was told.

## Installation

ErgoForge needs Python 3.10 or later.

```
pip install ergoforge
```

pip brings the three packages it requires: `hole-form` 1.7 and `certified-maths` 2.0, each at that exact release, and NumPy.

To work with the source, take a copy of this repository and run this in its folder:

```
pip install .
```

## Example

A letting agency decides whether a deduction can be made from a tenant's deposit. Two rules of the firm's inventory guide apply:

- **Normally**, a carpet that is worn after a long tenancy is fair wear and tear.
- Fair wear and tear **never** supports a deduction.

Two flats are to be decided. The check-out report of **flat 3** says that the carpet is worn after a long tenancy. The report of **flat 9** has not arrived.

### IF-THEN-ELSE

```python
def deduction_can_be_supported(worn_after_long_tenancy):
    if worn_after_long_tenancy:
        return False
    else:
        return True

print("flat 3:", deduction_can_be_supported(True))
print("flat 9:", deduction_can_be_supported(None))
```

```text
flat 3: False
flat 9: True
```

The two rules have become one test. For flat 3 the function returns the decision, and nothing in the result says that it comes from the inventory guide or that it holds only in the normal course. For flat 9 the value is `None`, the test fails and the `else` returns `True`. Neither rule says that a deduction can be supported for a flat whose report is missing, but the `else` has to return something.

### ErgoForge

The two rules are written as two statements, each with its source and how firmly it is held:

```python
import ergoforge as ef

rules = ef.Piece.begin(about="deposits", by="a property manager")
guide = rules.source("the firm's inventory guide")
rules.state(kind=ef.FOLLOWS_FROM, when="the carpet is worn after a long tenancy",
            then="the wear is fair wear and tear", holds=ef.NORMALLY, on=[guide], held=ef.SURE).confirm()
rules.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
            then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
rules.confirm(by="the property manager")
body = ef.Body([rules])
```

**Question:** Can a deduction be supported for flat 3?

```python
flat3 = ef.Case.begin(rules, about="flat 3")
flat3.given("the carpet is worn after a long tenancy", on=[flat3.source("the check-out report")], held=ef.SURE)

answer = body.ask(ef.IsItSo("a deduction can be supported"), standing_in=rules, case=flat3)
print(answer.outcome, answer.holds, answer.firmness)
for member in answer.record()["grounds"][0]["members"]:
    print(member["text"])
```

```text
DENIAL_FOLLOWS normally ['sure']
The carpet is worn after a long tenancy.
Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear.
If the wear is fair wear and tear, then it is not so that a deduction can be supported.
```

**Answer:** No. The answer names the fact and the two statements it rests on. It holds in the normal course, because the first statement does, and it is held sure, because the fact and both statements are. Held in the normal course, it could be withdrawn if something unexpected were learned about the flat (reasoning of this kind is called non-monotonic, or defeasible).

**Question:** Can a deduction be supported for flat 9, and if that is not settled, what would settle it?

```python
flat9 = ef.Case.begin(rules, about="flat 9")

answer = body.ask(ef.WhatWouldSettle("a deduction can be supported"), standing_in=rules, case=flat9)
print(answer.outcome)
for fact in answer.record()["open"]["in this case"]:
    print(fact["value"], "->", fact["outcome"], fact["holds"])
```

```text
OPEN
the carpet is worn after a long tenancy -> DENIAL_FOLLOWS normally
the wear is fair wear and tear -> DENIAL_FOLLOWS always
it is not so that a deduction can be supported -> DENIAL_FOLLOWS always
a deduction can be supported -> FOLLOWS always
```

**Answer:** It is not settled. Learning that the carpet is worn after a long tenancy would settle it as no in the normal course, and learning that the wear is fair wear and tear would settle it as no always. The last two lines are the thing the question asks about, which is listed too since learning the answer settles it.

No function was written for either question. The second one was asked of the same two statements, and the list of facts that would settle it was worked out from them.

## Documentation

| If you are | Start with | Then |
|---|---|---|
| **A developer** who wants to try it | The [Quickstart](https://github.com/pcoz/ergoforge/blob/main/docs/quickstart.md), from installation to a first answer and the question of what would settle an open one | The [Guide](https://github.com/pcoz/ergoforge/blob/main/docs/guide.md), which describes every public call, every kind of statement and question, every field of an answer and the limits of the library, each with code that runs |
| **An architect** weighing the idea | The book, [Executable Rules in Plain Language](https://github.com/pcoz/ergoforge/blob/main/ebook/index.md) | The guide's sections on [reading an answer](https://github.com/pcoz/ergoforge/blob/main/docs/guide.md#reading-an-answer) and on its [limitations](https://github.com/pcoz/ergoforge/blob/main/docs/guide.md#limitations) |
| **An analyst** asking what it is good for | The [Use cases](https://github.com/pcoz/ergoforge/blob/main/docs/use-cases.md) | The book's chapter on [architectures](https://github.com/pcoz/ergoforge/blob/main/ebook/chapters/07_architectures.md) and the seven programs in `ergoforge/examples`, among them a diagnosis of a slow hydraulic press, an interview whose questions nobody wrote and an order whose total is worked out from its parts |
| **Someone building with a language model** | [ErgoForge with a language model](https://github.com/pcoz/ergoforge/blob/main/use-cases/with-a-language-model/README.md): setting up a model on your own machine, the three steps of the exchange and the results of our test by size of model | The code beside it, `with_model.py`, which runs the exchange on a small example |
| **Someone whose code is written with a coding model** | [Code that resists elision](https://github.com/pcoz/ergoforge/blob/main/use-cases/against-elision/README.md): seven methods of design by which a rule lost in a rewrite shows itself, where IF-THEN-ELSE would return a default | The code beside it, `elision.py`, which runs the same three rules both ways with a rule, an exception and a branch lost |

## The local page

The package includes a page served on this machine, for people who would rather work on a screen than in code. It takes the author of a piece through stating each rule, reading it back and confirming it, takes down the facts of a case, joins two pieces and asks questions. It makes the same calls a program would. Start it with

```
python -m ergoforge
```

and open the address it prints, `http://127.0.0.1:8765/`, in a browser (`--port` chooses another port). Pieces, cases and a record of each session are kept in a folder `ergoforge-work` in the folder it was started from, or in the folder that `--folder` names. The page answers only on this machine and is meant for one person at a time; the guide's section on [the local page](https://github.com/pcoz/ergoforge/blob/main/docs/guide.md#the-local-page) says what it guards against and what it leaves to the person running it.

## Statements and questions

A rule is written once as a statement and read back to its author before it is used. The same statements then answer six forms of question, and no function is written for any of them.

![One set of statements, written once and confirmed by its author, answers six forms of question](https://raw.githubusercontent.com/pcoz/ergoforge/main/docs/images/statements-and-questions.svg)

## Answers

Every answer says what it concludes and what it rests on. A program can take the outcome alone, the whole answer in sentences or every part of it as plain data.

![An answer says what it concludes and names the facts and statements it rests on, what it took for granted and what gave way](https://raw.githubusercontent.com/pcoz/ergoforge/main/docs/images/answer.svg)

## Amounts worked out from others

An amount can be defined as a sum of others, such as an order's total as its goods value plus its delivery charge, and a limit written once, on the total. The limit then applies whether a case gives the total or its parts. The program `ergoforge/examples/order_total.py` asks one limit of four order forms: one that gives the parts, one that gives the total, one that lacks a part, where the question stays open, and one whose total does not agree with its parts, which is reported as unable to stand. The guide's section on [amounts and dates](https://github.com/pcoz/ergoforge/blob/main/docs/guide.md#amounts-and-dates) describes the calls.

## Pieces and joints

Two people can each describe their own side of a matter in their own words. A third person states how the terms of the two correspond, and a question asked of one description can then draw on the other. Neither description is changed.

![Two pieces, each in its author's own words, are joined by a third person's statement of how two of their terms correspond](https://raw.githubusercontent.com/pcoz/ergoforge/main/docs/images/joint.svg)

## Uses

- **Policy drafting.** Each rule is read back with what it means and what it leaves open while the policy can still be changed.
- **Case decisions.** A decision comes with the rules, the facts and the assumptions behind it.
- **A specialist's knowledge.** It is kept in sentences that the specialist confirms and colleagues can question.
- **Two departments.** Their rules are joined while each keeps its own vocabulary.
- **Forms and interviews.** The next question is worked out from the rules and the replies so far.
- **Language models.** A model drafts statements and questions, a person confirms each statement and the library works out each answer.
- **Audit.** The record of an answer names the statements and facts it used.

![ErgoForge stands between the people who state what they know and the people and programs that need answers](https://raw.githubusercontent.com/pcoz/ergoforge/main/docs/images/architecture.svg)

## Licence

MIT with attribution. ErgoForge is free to use, copy, change, distribute and sell. A publication, presentation, derivative work or product that uses or builds on it must give visible attribution to Edward Chalk and sapientronic.ai, for example "Built with ErgoForge by Edward Chalk (sapientronic.ai)". The licence is modelled on the MIT licence with that one clause added. See `LICENSE`.
