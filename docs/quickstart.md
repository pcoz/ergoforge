<!-- Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE. -->
# ErgoForge: quickstart

## Installation

ErgoForge needs Python 3.10 or later.

```
pip install ergoforge
```

pip brings the three packages it requires: `hole-form` 1.7 and `certified-maths` 2.0, each at that exact release, and NumPy.

To work with the source, take a copy of ErgoForge's repository and run this in its folder:

```
pip install .
```

## A piece of knowledge

A piece is one person's account of one subject. Here a property manager writes down two rules of a firm's inventory guide. The first holds only in the normal course, and has an exception; the second holds always.

```python
import ergoforge as ef

rules = ef.Piece.begin(about="deposits", by="a property manager")
guide = rules.source("the firm's inventory guide")
worn = rules.state(kind=ef.FOLLOWS_FROM, when="the carpet is worn after a long tenancy",
                   then="the wear is fair wear and tear", holds=ef.NORMALLY,
                   except_when="the carpet was near the end of its life", if_unknown=ef.TAKE_AS_NOT,
                   on=[guide], held=ef.SURE)
print(worn.say())
worn.confirm()
rules.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
            then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
rules.confirm(by="the property manager")
```

```text
You are sure, on the firm's inventory guide, that normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.
```

Each phrase a statement uses, such as "the wear is fair wear and tear", becomes a thing of the piece: something that is so or not so in a given situation. Cases and questions use the same phrases.

Each statement is read back before it is confirmed, and only a confirmed piece can be asked anything. `if_unknown=ef.TAKE_AS_NOT` says that, where a case does not mention the exception, the rule may be applied as though the exception were not so, and the answer will say that it was.

## A first answer

A case gives the facts of one situation, each with its source and how firmly it is held. A question is asked of a body of pieces, standing in one of them.

```python
flat = ef.Case.begin(rules, about="flat 3")
flat.given("the carpet is worn after a long tenancy", on=[flat.source("the check-out report")], held=ef.SURE)

body = ef.Body([rules])
answer = body.ask(ef.IsItSo("a deduction can be supported"), standing_in=rules, case=flat)
print(answer.outcome, answer.holds, answer.firmness)
for member in answer.record()["grounds"][0]["members"]:
    print(member["text"])
print("Taken as not so:", [taken["exception"] for taken in answer.record()["presumed"]])
```

```text
DENIAL_FOLLOWS normally ['sure']
The carpet is worn after a long tenancy.
Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.
If the wear is fair wear and tear, then it is not so that a deduction can be supported.
Taken as not so: ['the carpet was near the end of its life']
```

The outcome `DENIAL_FOLLOWS` means that a deduction cannot be supported. The answer holds only normally, because the first rule does, and its firmness is that of the least sure fact or statement it uses. `Answer.record()` gives the whole answer as plain data. Its `grounds` are the lines of reasoning that give the answer, and the `members` of a line are the facts and statements that line uses. Its `presumed` lists each exception taken as not so because the case did not mention it and the author allowed that.

## An open question

Where the facts do not settle a question, the answer says which facts would. For a flat whose carpet is known not to be worn after a long tenancy, nothing follows:

```python
flat9 = ef.Case.begin(rules, about="flat 9")
flat9.given(ef.Not("the carpet is worn after a long tenancy"), on=[flat9.source("the tenancy agreement")],
            held=ef.SURE)
answer = body.ask(ef.WhatWouldSettle("a deduction can be supported"), standing_in=rules, case=flat9)
print(answer.outcome)
for fact in answer.record()["open"]["in this case"]:
    print(fact["value"], "->", fact["outcome"], fact["holds"])
```

```text
OPEN
the wear is fair wear and tear -> DENIAL_FOLLOWS always
it is not so that a deduction can be supported -> DENIAL_FOLLOWS always
a deduction can be supported -> FOLLOWS always
```

Learning that the wear is fair wear and tear would settle it as no, always. The last two lines are the thing the question asks about, which is listed too since learning the answer settles it.

## The local page

The package includes a page served on this machine, which does the same work on a screen: it takes a person through stating each rule, reading it back and confirming it, takes down the facts of a case and asks questions. Start it with

```
python -m ergoforge
```

and open the address it prints, `http://127.0.0.1:8765/`, in a browser. `--port N` chooses another port, and `--folder PATH` the folder where pieces, cases and the record of each session are kept (by default `ergoforge-work` in the folder it was started from). Press Ctrl+C to stop it. It answers only on this machine and is meant for one person at a time.

## Next steps

`guide.md` describes every public call, the six forms of question, every field of an answer, several pieces joined by a third person's account of how their terms correspond, amounts and dates, the local page and the limits of the library.
