<!-- Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE. -->
# ErgoForge: a guide for developers

## Introduction

Suppose you write the software a letting agency uses at the end of a tenancy. The firm's inventory guide says that a carpet worn after a long tenancy is normally fair wear and tear, unless it was already near the end of its life, and that no deduction from the deposit can be made for fair wear and tear. The usual way to put this into a program is a few lines of `if` and `else`. They give an answer, and they give it with the same confidence whether the carpet's age was recorded or guessed. If the program must also say which rule the answer came from, that it holds only in the normal course, or which fact, if learned, would change it, each of those has to be written separately and kept in step with the rules.

ErgoForge is a Python library for programs that have to give such answers and stand behind them. You write the rules down as statements, each with how it holds (always, normally or possibly), what it rests on and how firmly it is held. You give the facts of one case. You then ask questions, and every answer comes with the statements and facts it rests on, how it holds, how firmly, what it took for granted and, where the question is not settled, which facts would settle it.

The rules stay as statements of what holds (in the usual term, a declarative representation). Inside the library each statement is turned into logical clauses ("Method of reasoning"), and every part of an answer, its grounds, its assumptions and what would settle it included, is derived from those same statements. The person who knows the subject writes the knowledge once and writes no separate procedure for each question that may later be asked, so the same statements answer questions nobody planned for, and every answer can be traced back to the words it came from. ErgoForge contains no language model and sends nothing over a network.

## Installation

ErgoForge needs Python 3.10 or later.

```
pip install ergoforge
```

pip brings the three packages it requires: `hole-form` 1.7 and `certified-maths` 2.0, each at that exact release, and NumPy. The first two are small libraries in pure Python that ErgoForge checks file by file against the releases it names before it first uses them.

To work with the source, take a copy of ErgoForge's repository and run this in its folder:

```
pip install .
```

The seven example programs described under "Examples" are in the repository's folder `ergoforge/examples`. They are not part of the installed package.

## First answer

The letting agency's two rules, one case and one question:

```python
import ergoforge as ef

rules = ef.Piece.begin(about="deposits", by="a property manager")
guide = rules.source("the firm's inventory guide")
rules.state(kind=ef.FOLLOWS_FROM, when="the carpet is worn after a long tenancy",
            then="the wear is fair wear and tear", holds=ef.NORMALLY, on=[guide], held=ef.SURE).confirm()
rules.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
            then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
rules.confirm(by="the property manager")

flat = ef.Case.begin(rules, about="flat 3")
flat.given("the carpet is worn after a long tenancy", on=[flat.source("the check-out report")], held=ef.SURE)

answer = ef.Body([rules]).ask(ef.IsItSo("a deduction can be supported"), standing_in=rules, case=flat)
print(answer.outcome, answer.holds, answer.firmness)
for member in answer.record()["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
```

```text
DENIAL_FOLLOWS normally ['sure']
The carpet is worn after a long tenancy.  (this case; the check-out report; sure)
Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear.  (statement 1; the firm's inventory guide; sure)
If the wear is fair wear and tear, then it is not so that a deduction can be supported.  (statement 2; the firm's inventory guide; sure)
```

The answer is that a deduction cannot be supported (`DENIAL_FOLLOWS`). It holds only in the normal course, because the first rule does, and it is held sure, because every statement and fact it uses is. The fact and the two rules it rests on are printed, each with where it came from.

## Terms

The parts of the first answer have names in the library, and most are classes.

- A **piece** (`Piece`) is one person's account of one subject: the rules they hold, in their own words. The agency's two rules above are a piece.
- A **thing** is a phrase that a piece's statements use and that can be so or not so, such as "the wear is fair wear and tear". A thing may instead take one of a list of values (`Is`). The same words, ignoring case, spacing and a final full stop, are the same thing; different words are different things.
- A **statement** is one rule of a piece. It has a kind (what follows from what, what brings about what, what cannot both be and others), how it holds, its sources and how firmly it is held.
- A **case** (`Case`) is what is known of one situation, said in the things of one piece, each fact with its source and firmness.
- A **body** (`Body`) is the pieces a question may draw on. Questions are asked of a body, standing in one of its pieces.
- A **joint** (`Joint`) is a third person's account of how the things of two pieces correspond. It lets a question draw on two pieces without merging them.
- A question is **settled** in a case when what follows from the piece and the case is the answer or its denial, and **open** (`OPEN`) when neither follows. **What would settle it** is the facts that, if learned, would leave it no longer open. "Settle" has this ordinary sense throughout ErgoForge, including the setting `ERGOFORGE_SETTLE` and the module `settling.py`; no numerical procedure goes by that name here.

Nothing is filled in for you. A statement without its kind, how it holds, a source or a firmness is refused, and so is an exception without a choice of what to do when it is not known.

## Building a piece

A piece is begun with what it is about and who gives it. Each source is named once and then passed to the statements that rest on it.

```python
lease = ef.Piece.begin(about="check-out deductions", by="a property manager")
inventory = lease.source("the firm's inventory guide")
experience = lease.source("my own experience")
worn = lease.state(kind=ef.FOLLOWS_FROM, when="the carpet is worn after a long tenancy",
                   then="the wear is fair wear and tear", holds=ef.NORMALLY,
                   except_when="the carpet was near the end of its life", if_unknown=ef.TAKE_AS_NOT,
                   on=[inventory, experience], held=ef.SURE)
print(worn.say())
print(worn.means())
worn.confirm()
```

```text
You are sure, on the firm's inventory guide and my own experience, that normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.
This means: where the carpet is worn after a long tenancy, I will conclude that the wear is fair wear and tear, unless something in the case goes against it. Where the carpet was near the end of its life, the statement does not apply. Where I do not know whether the carpet was near the end of its life, I will take it that it is not so, and I will say that I did.
It does not mean that, where the wear is fair wear and tear, the carpet is worn after a long tenancy. And it does not mean that, where it is not so that the carpet is worn after a long tenancy, it is not so that the wear is fair wear and tear.
```

`Piece.state` takes the statement down and returns it unconfirmed. Statements are numbered in the order they are taken down, and an amount worked out from others (see "Amounts and dates") takes a number in the same order. `Statement.say` reads it back, and `Statement.means` says what it commits its author to and what it does not. `Statement.confirm` marks it as meant; a piece can be confirmed only when every statement is. Before that, `Statement.revise` changes a statement, which must then be confirmed again, and `Piece.remove` takes one out by its number.

The arguments of `Piece.state` are these.

| Argument | What it takes |
|---|---|
| `kind` | One of the kinds below |
| `when`, `then` | The two sides of `FOLLOWS_FROM` and `SUFFICIENT_FOR`: a phrase, `Not(phrase)`, `Is(phrase, value)`, or a list of these, all of which must be so |
| `this`, `that` | The two sides of every other kind with two sides. For the kinds that are kept and not reasoned with, two texts |
| `among` | The possibilities of `ONE_OF` (exactly one is so) and `AT_LEAST_ONE`, two or more |
| `holds` | `ALWAYS`, `NORMALLY` or `POSSIBLY` |
| `except_when` | An exception, or a list of them: where it is so, the statement does not apply |
| `if_unknown` | For each exception, what to do when the case does not say: `TAKE_AS_NOT` applies the statement and says so in the answer; `HOLD_BACK` leaves the conclusion open |
| `except_holds` | For each exception, how the exception itself holds where that differs from the statement: `ALWAYS` or `NORMALLY`, or `None` for an exception that holds as the statement does |
| `except_held` | For each exception, how firmly the exception itself is held where that differs from the statement: `SURE`, `FAIRLY_SURE` or `UNSURE`, or `None` |
| `on` | The sources it rests on, as returned by `Piece.source` |
| `held` | `SURE`, `FAIRLY_SURE` or `UNSURE` |
| `said` | The author's own words, kept beside the statement |

An author may be sure of a rule and less sure of its exception. `except_holds` and `except_held` say how the exception stands apart from the statement it belongs to, with one entry for each exception. An answer that relies on the exception being so or not so is then held no more firmly than the exception, and holds at most normally where the exception does ("Reading an answer" shows one).

The kinds reasoned with are `FOLLOWS_FROM` (if this, then that), `SUFFICIENT_FOR` (this is enough for that), `REQUIRED_FOR` (that only if this), `KIND_OF` (this is a kind of that), `DEFINED_AS` (each is so exactly when the other is), `GOES_WITH` (where the first is found the second is found), `BRINGS_ABOUT` (this produces that), `CANNOT_BOTH`, `ONE_OF` and `AT_LEAST_ONE`. The kinds taken down and kept are listed under "Limitations".

A statement missing a part is refused with `Incomplete`, whose sentence says what is still to be said:

```python
try:
    lease.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
                then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS)
except ef.Incomplete as refusal:
    print(refusal)
```

```text
This cannot be taken down yet. Still to be said: what it rests on (a source); how firmly you hold it (sure, fairly sure or unsure).  In a call: on=, held=.
```

Three more statements finish the piece. `Piece.check` reads the whole piece back before it is confirmed: what a case will need, which statements can point different ways and which will prevail, and which cannot stand together.

```python
lease.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
            then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS, on=[inventory], held=ef.SURE).confirm()
lease.state(kind=ef.CANNOT_BOTH, this="the wear is fair wear and tear", that="the carpet is damaged",
            holds=ef.ALWAYS, on=[inventory], held=ef.SURE).confirm()
lease.state(kind=ef.FOLLOWS_FROM, when="the carpet is damaged", then="a deduction can be supported",
            holds=ef.NORMALLY, on=[inventory], held=ef.FAIRLY_SURE).confirm()
print(lease.check().say())
lease.confirm(by="the property manager")
```

```text
No case has been given yet.
You have listed nothing as complete, so anything you have not said I will treat as not known.
Statement 1 is the only one that mentions the carpet is worn after a long tenancy.
Statement 1 is the only one that mentions the carpet was near the end of its life.
Statements 1 and 3 can point different ways.  Statement 1 holds normally and statement 3 always, so where both apply, statement 3 will prevail.  Is that what you intend?
The statements below do not disagree as written.  Read back from a case where its conclusion is not so, a statement can deny what another concludes.  Each place where that can happen is said below, so that you can check it is what you intend.
Statement 2 holds always.  So if a case says that a deduction can be supported, statement 2 means that it is not so that the wear is fair wear and tear, and statement 1's normal conclusion that the wear is fair wear and tear will give way to it.  Is that what you intend?
```

`Piece.say` gives the same reading with every statement in full. Once confirmed, a piece cannot be changed: `Piece.amend` returns a new, unconfirmed piece with one statement changed, to be read back and confirmed again. A change made by setting an attribute is refused with `Confirmed`, for the piece and for every part of it an answer rests on:

```python
try:
    lease.statements[0].holds = ef.POSSIBLY
except ef.Confirmed as refusal:
    print(refusal)
print(lease.statements[0].holds, lease.confirmed)
```

```text
This piece is confirmed, and statement 1 cannot be changed. Piece.amend makes a new piece with the change, which must be read back and confirmed again.
normally True
```

The collections a piece gives, such as `Piece.statements` and `Piece.things`, are tuples before and after confirmation, so a piece is changed only through its own calls. Every piece has an `identifier`, made when it is begun and kept when it is saved, read back or amended, and a `revision`: `None` until the piece is confirmed, and then a digest of what it holds, so that any change to what it holds gives another revision. Two piece objects are equal when they have the same identifier and the same revision, whichever way each was obtained.

Other calls on a piece:

- `Piece.thing(phrase, values=[...])` names a thing that takes one of a list of values; a statement or a case then uses `Is(phrase, value)`.
- `Piece.same(phrase, as_=other)` records the author's ruling that two phrases name one thing. ErgoForge never makes that ruling itself.
- `Piece.say_not(phrase, words)` gives the author's own words for a thing when it is not so ("the tenancy was short" for "the tenancy was long"). It changes only how answers are worded.
- `Piece.leaves_out(text)` records what the piece deliberately leaves out, and `Piece.complete(text)` a list said to be complete. Both are read back and kept.
- `Piece.not_understood(text)` keeps, in the author's words, something none of the kinds can say. Every answer lists it as not taken into account.
- `Piece.find(phrase)` and `Piece.thing_of(handle)` give the `Thing` for a phrase or for the short handle the library gave it, and `Piece.things` and `Piece.statements` list them. A `Thing` has a `handle`, a `phrase` and its `values`. The handle is a short name the library makes from the phrase when the thing is first named, such as `lawn-wet` for "the lawn is wet". The phrases a case or a question may use are `[thing.phrase for thing in piece.things]`.
- `Piece.statement(number)` gives a statement by its number.

A piece's `about` and `by`, and its `confirmed`, which is true once it is confirmed, are attributes, and none can be set once the piece is confirmed. A statement has its `number`, `kind`, `holds`, `held`, `said` and `confirmed`. A source returned by `Piece.source` has the `phrase` it was named with and a short `key`, and `Is(phrase, value)` keeps its `phrase` and `value`.

## Cases

A case belongs to one piece and is written in that piece's things. Each fact is given with its source and how firmly it is held.

```python
flat3 = ef.Case.begin(lease, about="flat 3")
report = flat3.source("the check-out report")
flat3.given("the carpet is worn after a long tenancy", on=[report], held=ef.SURE)
flat3.given("the curtains are faded", on=[report], held=ef.SURE)
print(flat3.say())
```

```text
For this case (flat 3):
  The carpet is worn after a long tenancy.   (the check-out report)   You are sure.
  "the curtains are faded"   (the check-out report)   You are sure.   No notion of the piece covers this.
```

`Case.given` takes a phrase, `Not(phrase)` or `Is(phrase, value)`, and returns the fact as it was taken down, a `Particular`. A phrase that no thing of the piece covers, like the curtains here, is accepted, kept apart and never reasoned with. The fact returned then has `covered` false, and `Case.not_covered()` lists the words of every such fact, so a misspelt phrase can be caught before a question is asked. `Case.amount` gives an amount or a date (see "Amounts and dates"), and `Case.copy` a copy to add to.

A case belongs to the piece it was begun on, and so to that piece's identifier and revision. A body, `Piece.check`, `Piece.say` and every other call that takes a case accept it with a piece equal to its own, however that piece was obtained, and refuse it with any other piece, or another revision of its own, with `NotItsPiece`; a case is never set aside without a word. `Case.carried_to(piece)` carries a case to another revision of its piece ("Saving and reading" shows one). A case may be added to after a question has been asked of it: an answer keeps the case as it was when the answer was made, and its `say()` and `record()` do not change. A fact given for a case cannot be changed, and neither can a source named for it: a source worded wrongly is put right by giving the case again with the source worded as it should be.

## Asking

A question is an object of one of six classes. `Body.ask` takes the question, the piece to stand in, and the case, and returns an `Answer`. The piece to stand in is the one whose author's account the answer is given by. It is named even for a body of one piece, because every answer is given as some piece holds it.

| Question | What it asks |
|---|---|
| `IsItSo(phrase)` | Whether it follows, its denial follows, or neither |
| `CouldItBe(phrase)` | Whether there is any way for it to be so, with one such way |
| `Why(phrase, so=True)` | Every line of reasoning enough for it, and what it cannot do without. With `so=False` the question is why it is not so |
| `WhatWouldSettle(phrase)` | Which facts, if learned, would settle it |
| `WhatIf(change, about=phrase)` | How it would stand if something were made so, where statements of what brings about what lead from the change to it |
| `WhatCouldAccountFor(phrase)` | Which possibilities would have brought about what is observed, and how each stands in the case |

Asked of flat 3, the question of the first answer now also shows what was taken for granted, since the rule about worn carpets has an exception that the case does not mention:

```python
body = ef.Body([lease])
answer = body.ask(ef.IsItSo("a deduction can be supported"), standing_in=lease, case=flat3)
print(answer.outcome, answer.holds, answer.firmness)
print([taken["exception"] for taken in answer.record()["presumed"]])
```

```text
DENIAL_FOLLOWS normally ['sure']
['the carpet was near the end of its life']
```

Where a question is not settled, the answer says what would settle it. It is worked out when `Answer.open` or `Answer.record()` is first read, so a program that wants only the outcome does not pay for it. For a flat of which nothing is known yet:

```python
flat4 = ef.Case.begin(lease, about="flat 4")
answer = body.ask(ef.WhatWouldSettle("a deduction can be supported"), standing_in=lease, case=flat4)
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
the carpet is damaged -> FOLLOWS normally
```

Each line is one fact that would settle the question alone, and what the answer would then be. The question's own thing is among them, since learning the answer settles it. `Answer.open` holds the same in the library's handles of things: `surely` lists the sets of things that would settle it whichever way they fell, `in_this_case` the single facts, and `complete` says whether the search for them finished. `Piece.thing_of(handle)` gives the thing for a handle.

"What could account for it?" and "what if?" need statements of what brings about what. A second piece, about a slow hydraulic press, has two:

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

```text
['the seal is worn'] can be so
['the oil is cold'] ruled out
FOLLOWS normally
```

A worn seal can account for the slow cylinder. Cold oil is ruled out by the hour the press has run. Made cold, the oil would make the cylinder slow in the normal course.

## Reading an answer

An answer gives its outcome, how it holds and how firmly as plain values, the whole of it in sentences with `Answer.say()`, and every part of it as plain data with `Answer.record()`.

| Outcome | Meaning |
|---|---|
| `FOLLOWS` | It is so, as the piece holds it |
| `DENIAL_FOLLOWS` | It is not so, as the piece holds it |
| `OPEN` | Neither follows. What would settle it is in `open` |
| `CONTRADICTION` | Asked across a joint: the pieces consulted, with their cases and the joints, cannot stand together. No answer is given, and each smallest set at fault is named in `clashes` |
| `PIECE_WANTING` | The statements and the case cannot stand together. No answer is given, and each smallest set at fault is named in `clashes` |
| `NOT_LICENSED` | The piece has no statement of the kind the question needs, such as "brings about" for "what if" |
| `NOT_REACHED` | The search stopped before finding out, and `explanation` says why. This is not "does not follow" |
| `ACCOUNTS` | "What could account for it" was answered, in `accounting` |

An answer that is not settled has no line of reasoning: for `OPEN` the list `grounds` is empty, so a program reads `outcome` before it reads a line.

`Answer.holds` is `ALWAYS` where no fact that could be learned would change the answer, and `NORMALLY` where something unexpected could. `Answer.firmness` is a list with one grade for each line of reasoning, the least firm of what that line uses. Lines are never combined, so two lines held fairly sure are not one line held sure.

`Answer.record()` returns a dictionary with these keys. Each statement or fact an answer uses is given as a dictionary with its `text`, where it is `from`, its `firmness`, the `piece` and its `number`. Beside the name of its piece it gives that piece's `identifier` and `revision`, so that two pieces of the same name, even by the same author and in the same words, are told apart; so does every other place in the record that names a statement by its number, or a thing, a fact or an exception by its words, since a number or a phrase is unique only within its piece: `defeated_by`, `rests_on`, `overturned_by`, `reversed_by`, `presumed`, each of the `alternatives` of `gave_way`, `open`, `witness`, and in `accounting` the things of `tell apart` and the statements `not applying`. A correspondence of a joint names its joint by its place among the body's joints, in `joint`, and by who made it, in `by`, and gives in `joins` the two pieces the joint joins, each with its `piece`, `identifier` and `revision`.

| Key | What it holds |
|---|---|
| `form`, `question`, `piece` | The question's form, the question in words, and the piece stood in |
| `identifier`, `revision`, `pieces_named` | The identifier and revision of the piece stood in; and every piece the record names, in the order of `examined`, the pieces consulted first and the piece stood in first among them, each with its `piece`, `by`, `identifier`, `revision`, and whether it was `consulted`. A piece not confirmed has no revision |
| `outcome`, `holds`, `firmness` | As above |
| `values` | For a thing with a list of values: the values it takes in every way things could fall, and in the most normal ways |
| `grounds` | The lines of reasoning, each with its `firmness` and its `members`, each member naming its piece with the piece's `identifier` and `revision`; each also has `defeated_by`, the facts whose learning would leave that line, taken alone, no longer giving the answer, and `rests_on`, the exceptions with a standing of their own that the line relies on, each with the `statement` by its number and its piece named exactly |
| `lines_complete` | Whether the search for lines finished |
| `needed` | What every line uses: the answer cannot do without any of it |
| `overturned_by` | The facts whose learning would leave the answer no longer following, by any line |
| `reversed_by` | Those of `overturned_by` whose learning would make the opposite follow, each with how it would hold |
| `presumed` | Each exception taken as not so because its author allowed that, with the statements that relied on it and what the answer would have been had the author chosen to hold back |
| `gave_way` | Normal statements not applied because something stricter or more specific was, and to what they gave way; `None` where none did. Each of its `alternatives` is given in words, as `text`, with its piece named exactly |
| `pointing` | Statements that point different ways in this case, where neither prevails |
| `open` | For an open answer: `surely`, the sets of things that would settle it whichever way they fell; `in this case`, each single fact that would settle it and how; `complete`, whether the search finished |
| `not_taken_in` | The statements kept and not reasoned with, in sentences |
| `examined` | The pieces and joints consulted, those not consulted, and whether the whole was audited. The pieces are listed by name, in the order of `pieces_named`, which gives each with its identifier and revision |
| `findings` | Sentences about the piece found while answering: a fact of the case that no thing covers, a piece with nothing that bears on the question, a statement of what can be so that the rest rules out |
| `clashes` | For `PIECE_WANTING`, each smallest set of statements, facts, amounts given and definitions that cannot stand together |
| `clashes_complete` | True only where every smallest set has been given; false where a search for them stopped at its bound, so that there may be more |
| `could_normally`, `witness` | For `CouldItBe`: whether it could be so in the normal course, and one way it could be so, each thing of it with its piece named exactly, the `thing` and its `value` |
| `explanation` | For `NOT_REACHED` and some refusals, the reason in a sentence. For a "what if" question whose changed world cannot stand, that the piece and the case stand as given |
| `accounting` | For `WhatCouldAccountFor`: each account, how it stands in the case and what rules it out |
| `sentences` | The whole answer as `Answer.say()` gives it |

An answer keeps what it was made from. It keeps the pieces and joints it consulted, which are confirmed and cannot change, a copy of each case as it was when the question was asked, and its own copy of the question. What it says of the pieces it did not consult is kept as they stood. A question and a body cannot be changed once they are made, and the case an answer keeps cannot be added to. Whatever the caller then does with the body, the cases, their facts and sources or the question, `record()` and `say()` give what they gave when the answer was made. The `identifier` and `revision` of each piece name the knowledge the answer rested on, so that a kept answer can be traced to the revision it used.

An answer held in the normal course can be undone by learning more, and it says how, in three kinds kept apart. A fact can defeat one line of reasoning and leave another standing, so that the answer still follows; it is listed under that line. A fact can leave the answer no longer following at all; it is listed as what would overturn the answer. And some of those would make the opposite follow; they are listed again, with how the opposite would hold. In this example a drizzle would defeat the first line only, and a tarpaulin over the lawn would overturn the answer and reverse it.

```python
lawn = ef.Piece.begin(about="a lawn", by="a gardener")
seen = lawn.source("what I have seen")
lawn.state(kind=ef.FOLLOWS_FROM, when="it rained", then="the lawn is wet", holds=ef.NORMALLY,
           except_when="the rain was only a drizzle", if_unknown=ef.TAKE_AS_NOT, on=[seen], held=ef.SURE).confirm()
lawn.state(kind=ef.FOLLOWS_FROM, when="the sprinkler ran", then="the lawn is wet", holds=ef.NORMALLY,
           on=[seen], held=ef.FAIRLY_SURE).confirm()
lawn.state(kind=ef.FOLLOWS_FROM, when="the lawn was under a tarpaulin", then=ef.Not("the lawn is wet"),
           holds=ef.ALWAYS, on=[seen], held=ef.SURE).confirm()
lawn.confirm(by="the gardener")

morning = ef.Case.begin(lawn, about="this morning")
diary = morning.source("the garden diary")
morning.given("it rained", on=[diary], held=ef.SURE)
morning.given("the sprinkler ran", on=[diary], held=ef.SURE)
print(ef.Body([lawn]).ask(ef.IsItSo("the lawn is wet"), standing_in=lawn, case=morning).say())
```

```text
ASKED, standing in "a lawn" (a gardener):   Is it so that the lawn is wet?
This case:   this morning: it rained; the sprinkler ran.

As this piece holds:   YES, in the normal course.

Why:   2 lines of reasoning.  They are shown apart and not combined.
  Line 1:
    It rained.   (this case; the garden diary; sure)
    Normally, if it rained, then the lawn is wet, unless the rain was only a drizzle.   (statement 1; what I have seen; sure)
    This line would be defeated by learning:  that the rain was only a drizzle.
  Line 2:
    The sprinkler ran.   (this case; the garden diary; sure)
    Normally, if the sprinkler ran, then the lawn is wet.   (statement 2; what I have seen; fairly sure)
  This would be overturned by learning:  that the lawn was under a tarpaulin.
  Of these, the opposite would follow from learning:  that the lawn was under a tarpaulin, always.
  None of these is recorded for this case.

How it holds:    Normally.  Statements 1 and 2 hold only normally, so the conclusion does.
How firmly:      each line separately, not combined:  line 1 sure;  line 2 fairly sure.

Not taken into account:   nothing you told me was left out.
Examined:   this piece only.  Whether the pieces agree was not checked; the whole was not audited.
```

The answer holds in the normal course, because both lines do, and each line keeps its own firmness. The drizzle is not listed as overturning the answer, since the sprinkler's line would still give it. In `Answer.record()` the same three lists are each line's `defeated_by`, `overturned_by` and `reversed_by`.

An exception that was given a standing of its own with `except_holds` or `except_held` enters the answer too. A line of reasoning that relies on such an exception being so or not so takes the lesser of its own firmness and the exception's, and an answer every line of which relies on an exception held normally holds normally. In this example the harbour clerk is sure that a booked ferry always sails, and only fairly sure of the exception, which holds normally.

```python
ferry = ef.Piece.begin(about="a ferry", by="a harbour clerk")
harbour_rules = ferry.source("the harbour rules")
ferry.state(kind=ef.FOLLOWS_FROM, when="the ferry is booked", then="the ferry sails", holds=ef.ALWAYS,
            except_when="the harbour is closed", if_unknown=ef.HOLD_BACK, except_holds=ef.NORMALLY,
            except_held=ef.FAIRLY_SURE, on=[harbour_rules], held=ef.SURE).confirm()
ferry.confirm(by="the clerk")

sailing = ef.Case.begin(ferry, about="today")
harbour_log = sailing.source("the harbour log")
sailing.given("the ferry is booked", on=[harbour_log], held=ef.SURE)
sailing.given(ef.Not("the harbour is closed"), on=[harbour_log], held=ef.SURE)
print(ef.Body([ferry]).ask(ef.IsItSo("the ferry sails"), standing_in=ferry, case=sailing).say())
```

```text
ASKED, standing in "a ferry" (a harbour clerk):   Is it so that the ferry sails?
This case:   today: the ferry is booked; it is not so that the harbour is closed.

As this piece holds:   YES, in the normal course.

Why:
  The ferry is booked.   (this case; the harbour log; sure)
  It is not so that the harbour is closed.   (this case; the harbour log; sure)
  If the ferry is booked, then the ferry sails, unless the harbour is closed (an exception that holds normally).   (statement 1; the harbour rules; sure)

How it holds:    Normally.  It rests on statement 1's exception, which holds only normally, so the conclusion does.
How firmly:      Fairly sure.  The least firm holding used is held fairly sure.

Not taken into account:   nothing you told me was left out.
Examined:   this piece only.  Whether the pieces agree was not checked; the whole was not audited.
```

The statement is held always and sure, and the answer is held normally and fairly sure because it relies on the harbour being open. In `Answer.record()` the line's `rests_on` has one entry for each such exception, with the `statement` by its number and its `piece` named exactly, the `exception` in words, how it `holds` and its `firmness`.

### Outcomes by question

An outcome means something different for each form of question. The table gives, for each form and each outcome it can give, what the outcome establishes and what it does not. Every outcome is relative to the piece stood in and the case: it says how things stand as the piece holds them, and nothing about what the piece leaves out.

| Question | Outcome | Establishes | Does not establish |
|---|---|---|---|
| `IsItSo`, `Why`, `WhatWouldSettle` | `FOLLOWS` | That it is so in every way the things could fall that the statements and the case allow (`holds` is `ALWAYS`), or in every such way that breaks the fewest normal statements (`NORMALLY`) | That it is so beyond what the piece and the case say. Held normally, that nothing still to be learned could undo it: `overturned_by` lists what would |
| `IsItSo`, `Why`, `WhatWouldSettle` | `DENIAL_FOLLOWS` | The same, of its denial | The same |
| `IsItSo`, `Why`, `WhatWouldSettle` | `OPEN` | That it can be so and can be not so, in the normal course as well | That it is not so, or that either is the likelier |
| `Why(phrase, so=False)` | `FOLLOWS` | That it is so. `Why` gives the outcome `IsItSo` gives for the same phrase, whichever way it asks, and `say()` adds that it does not follow that it is not so | A reason why it is not so |
| `CouldItBe` | `FOLLOWS`, always | That at least one way the things could fall, allowed by the statements and the case, has it so. `witness` gives one such way, and `could_normally` says whether there is one in the normal course | That it is so, or that it is so in the normal course |
| `CouldItBe` | `DENIAL_FOLLOWS`, always | That no way allowed by the statements held always and the facts of the case has it so, so that its denial follows always. The grounds name what rules it out | `CouldItBe` never gives `OPEN`, nor any outcome held normally |
| `WhatIf(change, about=phrase)` | `FOLLOWS`, `DENIAL_FOLLOWS` or `OPEN` | How the phrase would stand if the change were made from outside. It is the answer `IsItSo` would give in the changed world: there the change is made, the statements that would bring the changed thing about are set aside, and so are the statements of other kinds that mention it. Every other statement holds there as it holds here, and the facts of the case that the change does not reach are kept | How it stands now, or that the change can be made |
| `WhatIf` | `NOT_LICENSED` | That no chain of statements of what brings about what leads from the change to the phrase | That the change would make no difference |
| `WhatCouldAccountFor` | `ACCOUNTS` | The smallest sets of possibilities that would bring the observation about along statements of what brings about what, each with how it stands in the case (`accounting`) | Which account is the right one. Where `accounting["complete"]` is false, that there is no other |
| `WhatCouldAccountFor` | `NOT_LICENSED` | That no statement of what brings about what produces the observation | That nothing could account for it |
| Every form | `PIECE_WANTING` | That the statements and the case cannot all stand, the observation included for `WhatCouldAccountFor`. `clashes` names each smallest set at fault | Anything about the phrase asked |
| `WhatIf` | `PIECE_WANTING` | Also given where the piece and the case stand as given and the changed world cannot stand. `explanation` says so, and `clashes` names each smallest set that cannot stand with the change made | That anything in the case as given is at fault |
| `IsItSo`, `Why`, `WhatWouldSettle`, `CouldItBe`, `WhatIf`, asked across a joint | `CONTRADICTION` | The same, where the pieces, their cases and the joints together cannot stand | Anything about the phrase asked |
| Every form | `NOT_REACHED` | That the question was not answered: a search stopped at its bound, or the question is of a kind this release does not answer. `explanation` says which | Either outcome. It is not "does not follow" |

`WhatWouldSettle` gives the outcome `IsItSo` gives; where that is settled, `open` lists nothing.

In this example a gardener holds that switching the pump on normally brings it about that the fountain runs, and that the fountain never runs when the tank is empty. Each form of question is asked of four days: nothing known on Monday, the pump switched on on Tuesday, the tank empty on Wednesday, and on Thursday the tank empty and the fountain running, which the piece says cannot be.

```python
fountain = ef.Piece.begin(about="a garden fountain", by="a gardener")
notes = fountain.source("my notes")
fountain.state(kind=ef.BRINGS_ABOUT, this="the pump is switched on", that="the fountain runs", holds=ef.NORMALLY,
               on=[notes], held=ef.SURE).confirm()
fountain.state(kind=ef.FOLLOWS_FROM, when="the tank is empty", then=ef.Not("the fountain runs"), holds=ef.ALWAYS,
               on=[notes], held=ef.SURE).confirm()
fountain.confirm(by="the gardener")
garden = ef.Body([fountain])


def day(about, *facts):
    case = ef.Case.begin(fountain, about=about)
    seen = case.source("what I saw")
    for fact in facts:
        case.given(fact, on=[seen], held=ef.SURE)
    return case


days = [day("Monday"), day("Tuesday", "the pump is switched on"), day("Wednesday", "the tank is empty"),
        day("Thursday", "the tank is empty", "the fountain runs")]
runs = "the fountain runs"
questions = [("IsItSo", ef.IsItSo(runs)), ("Why, so=False", ef.Why(runs, so=False)),
             ("WhatWouldSettle", ef.WhatWouldSettle(runs)), ("CouldItBe", ef.CouldItBe(runs)),
             ("CouldItBe, its denial", ef.CouldItBe(ef.Not(runs))),
             ("WhatIf, the pump", ef.WhatIf("the pump is switched on", about=runs)),
             ("WhatIf, the tank", ef.WhatIf("the tank is empty", about=runs)),
             ("WhatCouldAccountFor", ef.WhatCouldAccountFor(runs))]
for name, question in questions:
    answers = [garden.ask(question, standing_in=fountain, case=d) for d in days]
    print("%-22s" % name, " | ".join(" ".join(filter(None, (a.outcome, a.holds))) for a in answers))
```

```text
IsItSo                 OPEN | FOLLOWS normally | DENIAL_FOLLOWS always | PIECE_WANTING
Why, so=False          OPEN | FOLLOWS normally | DENIAL_FOLLOWS always | PIECE_WANTING
WhatWouldSettle        OPEN | FOLLOWS normally | DENIAL_FOLLOWS always | PIECE_WANTING
CouldItBe              FOLLOWS always | FOLLOWS always | DENIAL_FOLLOWS always | PIECE_WANTING
CouldItBe, its denial  FOLLOWS always | FOLLOWS always | FOLLOWS always | PIECE_WANTING
WhatIf, the pump       FOLLOWS normally | FOLLOWS normally | DENIAL_FOLLOWS always | PIECE_WANTING
WhatIf, the tank       NOT_LICENSED | NOT_LICENSED | NOT_LICENSED | PIECE_WANTING
WhatCouldAccountFor    ACCOUNTS | ACCOUNTS | PIECE_WANTING | PIECE_WANTING
```

On Monday the fountain could run and could not, so `IsItSo` is `OPEN` while `CouldItBe` is `FOLLOWS`. On Tuesday it runs in the normal course, and `Why(runs, so=False)` is `FOLLOWS` too. On Wednesday the fountain cannot run, and "what if the pump were switched on?" answers that it would not run: the statement about the empty tank holds always, and it holds in the changed world as it holds here. "What if the tank were empty?" is not licensed on any day that can stand, since no statement of what brings about what leads from the tank to the fountain. On Thursday every form finds the piece wanting. Asked on Tuesday, the fountain's not running is possible only outside the normal course, the question "why is it not so" says that it is so, and nothing is left to settle:

```python
tuesday = days[1]
print(garden.ask(ef.CouldItBe(ef.Not(runs)), standing_in=fountain, case=tuesday).record()["could_normally"])
print(garden.ask(ef.Why(runs, so=False), standing_in=fountain, case=tuesday).say().splitlines()[3])
print(garden.ask(ef.WhatWouldSettle(runs), standing_in=fountain, case=tuesday).record()["open"])
```

```text
False
As this piece holds:   YES, in the normal course.  So it does not follow that it is not so.
{'surely': [], 'in this case': [], 'complete': True}
```

Asked across a joint (see "Several pieces"), a plumber's piece holds that a dry well leaves the tank dry, and a surveyor says that the two pieces' tanks are the same tank. In August the well is dry. With Thursday's running fountain the pieces cannot stand together. On Tuesday the fountain does not run, and it would not run if the pump were switched on, since the empty tank holds in the changed world too. "What could account for it" is not answered across a joint:

```python
well = ef.Piece.begin(about="the well", by="a plumber")
survey = well.source("the survey")
well.state(kind=ef.FOLLOWS_FROM, when="the well is dry", then="the tank is dry", holds=ef.ALWAYS, on=[survey],
           held=ef.SURE).confirm()
well.confirm(by="the plumber")
tanks = ef.Joint.begin(well, fountain, by="a surveyor")
tanks.correspond(a="the tank is dry", b="the tank is empty", how=ef.EACH_EXACTLY, why="they are the same tank",
                 held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
tanks.confirm(by="the surveyor")
august = ef.Case.begin(well, about="August")
august.given("the well is dry", on=[august.source("the survey")], held=ef.SURE)
both = ef.Body([fountain, well], [tanks])
thursday = ef.Case.begin(fountain, about="Thursday")
thursday.given("the fountain runs", on=[thursday.source("what I saw")], held=ef.SURE)
print(both.ask(ef.IsItSo(runs), standing_in=fountain, case=[thursday, august], across=True).outcome)
print(both.ask(ef.IsItSo(runs), standing_in=fountain, case=[tuesday, august], across=True).outcome)
change = both.ask(ef.WhatIf("the pump is switched on", about=runs), standing_in=fountain, case=[tuesday, august],
                  across=True)
print(change.outcome, change.holds)
accounts = both.ask(ef.WhatCouldAccountFor(runs), standing_in=fountain, case=[tuesday, august], across=True)
print(accounts.outcome, "|", accounts.record()["explanation"])
```

```text
CONTRADICTION
DENIAL_FOLLOWS
DENIAL_FOLLOWS always
NOT_REACHED | In this build, what could account for something is answered within the piece stood in only. It is not answered across a joint.
```

## Several pieces

Two people can each describe their own side of a matter, and a third say how the two correspond. In this example finance releases a payment only for an invoice that matches an approved order, purchasing approves an order only when a manager has signed it, and an auditor says that the two kinds of approval are one. A body takes a case for each of its pieces, so `case` is given as a list here.

```python
finance = ef.Piece.begin(about="payments", by="an accounts clerk")
ledger = finance.source("the finance manual")
finance.state(kind=ef.REQUIRED_FOR, this="the invoice matches an approved order", that="the payment is released",
              holds=ef.ALWAYS, on=[ledger], held=ef.SURE).confirm()
finance.confirm(by="the accounts clerk")

purchasing = ef.Piece.begin(about="purchasing", by="a buyer")
policy = purchasing.source("the purchasing policy")
purchasing.state(kind=ef.REQUIRED_FOR, this="a manager signed the order", that="the order is approved",
                 holds=ef.ALWAYS, on=[policy], held=ef.SURE).confirm()
purchasing.confirm(by="the buyer")

joint = ef.Joint.begin(purchasing, finance, by="an auditor")
joint.correspond(a="the order is approved", b="the invoice matches an approved order", how=ef.EACH_EXACTLY,
                 why="finance's approved orders are purchasing's", held=ef.FAIRLY_SURE, carries=[ef.WHAT_FOLLOWS])
joint.confirm(by="the auditor")

order = ef.Case.begin(purchasing, about="order 88")
order.given(ef.Not("a manager signed the order"), on=[order.source("the order file")], held=ef.SURE)

company = ef.Body([finance, purchasing], [joint])
alone = company.ask(ef.IsItSo("the payment is released"), standing_in=finance, case=[order])
across = company.ask(ef.IsItSo("the payment is released"), standing_in=finance, case=[order], across=True)
print(alone.outcome, "|", across.outcome, across.holds, across.firmness)
for member in across.record()["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
```

```text
OPEN | DENIAL_FOLLOWS always ['fairly sure']
Each is so exactly when the other is: the order is approved (purchasing); the invoice matches an approved order (payments).  (the joint by an auditor; fairly sure)
It is not so that a manager signed the order.  (the case in "purchasing"; the order file; sure)
The payment is released only if the invoice matches an approved order.  (statement 1 of "payments"; the finance manual; sure)
The order is approved only if a manager signed the order.  (statement 1 of "purchasing"; the purchasing policy; sure)
```

Standing in finance alone, the question is open, since finance knows nothing of signatures. With `across=True` it draws on purchasing through the joint and the payment is not released. The answer is held only fairly sure, because the auditor holds the correspondence fairly sure. Neither piece was changed, and each kept its own words.

`Joint.correspond` takes the two things (`a` of the first piece, `b` of the second), how they correspond (`A_GIVES_B`, where `a` is so `b` is so; `B_GIVES_A`, the other way; `EACH_EXACTLY`, each is so exactly when the other is; `NOT_BOTH`; or `LOOK_ALIKE_ONLY` for things that look alike and do not correspond), the joiner's reason, a firmness and what may be carried across. What is carried is the kind of reasoning that may pass from one piece to the other through the correspondence: `WHAT_FOLLOWS` lets what follows in one piece be used in the other, and `WHAT_BRINGS_ABOUT` lets a "what if" question carry a change from one piece to the other. A correspondence that does not carry what brings about what still holds in the changed world of a "what if" question, but no change is carried across it. A body may hold a case for each of its pieces, given as a list. A body's `pieces` and `joints` are tuples, and a body cannot be changed once it is made; a joint's `piece_a`, `piece_b`, `by` and `confirmed` are attributes; a joint's pieces cannot be set, and nothing of a joint once it is confirmed. A body matches a joint's pieces, as it does a case's, to its own by identifier and revision.

## Amounts and dates

A piece names its amounts and dates, and sets limits on them; each limit is a thing that is so or not so. A case gives each amount as a figure or as a range. Limits are worked out by `certified-maths`, and an amount that is missing or whose range straddles a limit leaves the question open.

```python
claims = ef.Piece.begin(about="claims", by="an insurer")
wording = claims.source("the policy wording")
claims.amount("the amount claimed", "pound")
claims.limit("the claim is over 5,000", "{the amount claimed}", ef.OVER, "5000 pound")
claims.state(kind=ef.FOLLOWS_FROM, when="the claim is over 5,000", then="a loss adjuster must visit",
             holds=ef.ALWAYS, on=[wording], held=ef.SURE).confirm()
claims.confirm(by="the insurer")

claim = ef.Case.begin(claims, about="claim 17")
claim.amount("the amount claimed", between=("4000 pound", "6000 pound"), on=[claim.source("the claim form")],
             held=ef.SURE)
answer = ef.Body([claims]).ask(ef.IsItSo("a loss adjuster must visit"), standing_in=claims, case=claim)
print(answer.outcome)
for hole in answer.missing_amounts():
    print(hole["thing"], hole["unit"], hole["each_value"])
```

```text
OPEN
the amount claimed pound [{'range': 'above 5,000 pound', 'question': 'Is it so that a loss adjuster must visit?', 'outcome': 'yes', 'holds': 'always'}]
```

A side of a limit is a sum of amounts in braces, each multiplied by a written figure, and figures with their units. `Piece.date` names a date; dates are subtracted one from another and give days. `Answer.missing_amounts()` gives each amount the answer waits on as a hole in the form of `hole-form`. A hole is a short report of something an answer needs and does not have. Here it is a dictionary that says what is wanted, in what unit, by which statements, what each range of figures would settle, and the question to put to whoever holds the case.

One amount may be worked out from others, as an order's total is from its goods value and its delivery charge. `Piece.define` takes this down as a statement of its own, with its sources and its firmness. It returns a `Definition`, which is numbered with the statements, read back with `Definition.say`, confirmed with `Definition.confirm`, changed with `Definition.revise` or removed with `Piece.remove`, and saved with the piece. `Piece.definitions` lists them, and each has its `number`, the `amount` it works out, its `held` and `said`, and `confirmed`. A limit is then written once, on the total, and it applies whether a case gives the total or its parts.

```python
order = ef.Piece.begin(about="orders", by="a shop's manager")
policy = order.source("the order policy")
for amount in ("the goods value", "the delivery charge", "the total"):
    order.amount(amount, "pound")
total = order.define("the total", "{the goods value} + {the delivery charge}", on=[policy], held=ef.SURE)
print(total.say())
total.confirm()
order.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
order.limit("the delivery is dear", "{the delivery charge}", ef.OVER, "200 pound")
order.confirm(by="the shop's manager")

shop = ef.Body([order])
for amounts in ({"the goods value": "4800 pound", "the delivery charge": "300 pound"},
                {"the total": "4900 pound"},
                {"the goods value": "4800 pound"}):
    form = ef.Case.begin(order, about="an order")
    source = form.source("the order form")
    for amount, figure in amounts.items():
        form.amount(amount, figure, on=[source], held=ef.SURE)
    answer = shop.ask(ef.IsItSo("the order is large"), standing_in=order, case=form)
    print(answer.outcome, [hole["thing"] for hole in answer.missing_amounts()])
```

```text
You are sure, on the order policy, that the total is worked out as the goods value plus the delivery charge.
FOLLOWS []
DENIAL_FOLLOWS []
OPEN ['the delivery charge']
```

The parts of the first order settle it, and so does the total of the second. For the third, the answer waits on the delivery charge, the part that is missing, and not on the total.

A definition holds whether or not a case also gives the amount it defines. Every definition and every amount a case gives are worked out together, so a total given as a range is narrowed to what its parts make it, and a missing part is worked back from the total and the other parts. Where they cannot all hold, the answer is that the piece is wanting.

```python
for amounts in ({"the goods value": "4800 pound", "the delivery charge": "300 pound",
                 "the total": ("0 pound", "10000 pound")},
                {"the total": "5100 pound", "the goods value": "4800 pound"},
                {"the total": ("0 pound", "4000 pound"), "the goods value": "4800 pound",
                 "the delivery charge": "300 pound"}):
    form = ef.Case.begin(order, about="an order")
    source = form.source("the order form")
    for amount, figure in amounts.items():
        if isinstance(figure, tuple):
            form.amount(amount, between=figure, on=[source], held=ef.SURE)
        else:
            form.amount(amount, figure, on=[source], held=ef.SURE)
    print(shop.ask(ef.IsItSo("the order is large"), standing_in=order, case=form).outcome,
          shop.ask(ef.IsItSo("the delivery is dear"), standing_in=order, case=form).outcome)
```

```text
FOLLOWS FOLLOWS
FOLLOWS FOLLOWS
PIECE_WANTING PIECE_WANTING
```

The first order's total, given only as between 0 and 10,000 pound, is 5,100 pound by its parts, so the order is large. The second gives the total and the goods value, and the delivery charge is worked back as 300 pound. The third gives a total that its parts cannot make.

The sum is written as a side of a limit is, and may also take a percentage of an amount, such as `"20% of {the price}"`. One amount multiplied or divided by another, brackets and a definition that leads back to its own amount, directly or through others, are refused, each with a sentence that says why. Where the amounts a case gives and the definitions cannot all hold, the answer is that the piece is wanting, and every smallest set of amounts given and definitions that cannot stand together is named, up to the bound of the search for clashes. This is a finding about the piece and the case whether or not the piece has a thing: the read-back and the audit report it, and so does every question that consults the piece. An answer that rests on a definition names it among its grounds, with the amounts given that it rests on, and holds no more firmly than the least firm of them. An amount given that adds nothing to what the others settle is not named. In `Answer.record()` the entry of such a ground has a key `definitions`.

## Learning

`Case.learn` returns a new case with one more fact, and the conclusions that the fact withdrew. The case it was called on is unchanged.

```python
flat3_later, withdrawn = flat3.learn("the carpet was near the end of its life", on=[report], held=ef.SURE)
for change in withdrawn:
    print(change["thing"], change["before"], "->", change["after"])
answer = body.ask(ef.IsItSo("a deduction can be supported"), standing_in=lease, case=flat3_later)
print(answer.outcome)
```

```text
the wear is fair wear and tear ('FOLLOWS', 'normally') -> ('OPEN', None)
a deduction can be supported ('DENIAL_FOLLOWS', 'normally') -> ('OPEN', None)
the carpet is damaged ('DENIAL_FOLLOWS', 'normally') -> ('OPEN', None)
OPEN
```

The carpet's age took away the rule about worn carpets, and with it every conclusion that rested on that rule. Nothing that held always can be withdrawn by learning a fact consistent with the case.

## Saving and reading

A piece, a case and a joint each have `save(path)` and a `read` that gives back what was saved. The stored form is a plain text file that a person can read. Its first line names what is stored and the number of the stored form, which is 3 in this release. A stored piece gives its identifier and revision, and a stored case or joint the identifier and revision of each piece it belongs to, so that it is read only with that piece. A piece read back is equal to the piece saved.

```python
import os
import tempfile

folder = tempfile.mkdtemp()
press.save(os.path.join(folder, "press.txt"))
again = ef.Piece.read(os.path.join(folder, "press.txt"))
print(again == press, again.confirmed)
```

```text
True True
```

`Case.read(path, piece)` takes the piece the case belongs to, and `Joint.read(path, piece_a, piece_b)` its two pieces. A piece read back takes the cases given for the piece it was saved from, as here, where `flat3` was given for `lease`:

```python
lease.save(os.path.join(folder, "lease.txt"))
lease_again = ef.Piece.read(os.path.join(folder, "lease.txt"))
print(lease_again == lease, lease_again.revision == lease.revision)
answer = ef.Body([lease_again]).ask(ef.IsItSo("a deduction can be supported"), standing_in=lease_again, case=flat3)
print(answer.outcome, answer.holds)
```

```text
True True
DENIAL_FOLLOWS normally
```

A case of one revision is refused by a body that holds another. `Case.carried_to(piece)` makes a new case of the other revision, carrying each fact whose thing is worded the same there, and returns with it the words of every fact it could not carry; nothing is left out without being named. A stored case is carried the same way with `Case.read(path, piece, carry=True)`.

```python
kinder = lease.amend(3, holds=ef.POSSIBLY)
kinder.statement(3).confirm()
kinder.confirm(by="the property manager")
try:
    ef.Body([kinder]).ask(ef.IsItSo("a deduction can be supported"), standing_in=kinder, case=flat3)
except ef.NotItsPiece as refusal:
    print(refusal)
carried, left = flat3.carried_to(kinder)
print(carried.say())
print(left)
```

```text
The case "flat 3" belongs to the piece "check-out deductions" by a property manager (revision e4e7909733ce78a304b9), which is not among the pieces of this body. Put it with that piece, or carry it to the piece you mean with Case.carried_to(piece), which says what cannot be carried.
For this case (flat 3):
  The carpet is worn after a long tenancy.   (the check-out report)   You are sure.
  "the curtains are faded"   (the check-out report)   You are sure.   No notion of the piece covers this.
[]
```

A file in an earlier form names no identifier, and is refused with `EarlierForm`. Its sentence names the way across: `Piece.read(path, earlier=True)` reads the piece and gives it a new identifier, and the piece is then saved again; `Case.read(path, piece, earlier=True)` and `Joint.read(path, piece_a, piece_b, earlier=True)` read an earlier case or joint against the pieces given, which the caller vouches are the ones it was saved for.

## The audit

A question checks only the pieces it consults. `Body.audit()` examines the whole body, as a separate task, and returns an `Audit` whose `say()` and `record()` give the result.

```python
print(body.audit().say())
```

```text
THE AUDIT.  Every piece and every joint of the body was examined.  This is the separate task; no question asks for it.
  "check-out deductions" can stand.
```

The audit examines three things. Each piece is judged with its case. Each joint is judged with its two pieces and their cases. Each group of pieces joined to one another by more than one joint is judged as a whole, with the cases of all its pieces and all the joints among them: three or more pieces, and also two pieces joined to each other by two or more joints. Each pair can stand while the three together cannot, and two pieces can stand through each of their joints taken alone while not through all of them, so judging the joints one by one does not settle the group. In this example a potter and a stoker each say that two pieces describe one fire. Each piece can stand, and each pair can stand, but the three cannot.

```python
def kiln(about, when, then):
    piece = ef.Piece.begin(about=about, by="the potter")
    notes = piece.source("the firing notes")
    piece.state(kind=ef.FOLLOWS_FROM, when=[when], then=then, holds=ef.NORMALLY, on=[notes], held=ef.SURE).confirm()
    piece.confirm(by="the potter")
    return piece


def one_fire(a, b, x, y, by):
    j = ef.Joint.begin(a, b, by=by)
    j.correspond(a=x, b=y, how=ef.EACH_EXACTLY, why="it is one fire", held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
    j.confirm(by=by)
    return j


kiln_room = kiln("the kiln room", "the kiln is lit", "the room is warm")
firebox = kiln("the firebox", "the fire is burning", "the chimney smokes")
spyhole = kiln("the spyhole", "there is a flame", "the bricks glow")
works = ef.Body([kiln_room, firebox, spyhole],
                [one_fire(kiln_room, firebox, "the kiln is lit", "the fire is burning", "the potter"),
                 one_fire(firebox, spyhole, "the fire is burning", "there is a flame", "the stoker")])
lit = ef.Case.begin(kiln_room, about="Monday")
lit.given("the kiln is lit", on=[lit.source("the potter's log")], held=ef.SURE)
dark = ef.Case.begin(spyhole, about="Monday")
dark.given(ef.Not("there is a flame"), on=[dark.source("the stoker's log")], held=ef.SURE)
print(works.audit([lit, dark]).say())
```

```text
THE AUDIT.  Every piece and every joint of the body was examined.  The body has a group of three or more pieces joined to one another by joints; it was examined as a whole, with all the cases of its pieces and all the joints among them.  This is the separate task; no question asks for it.
  "the kiln room" can stand with its case.
  "the firebox" can stand.
  "the spyhole" can stand with its case.
  "the kiln room" and "the firebox" can stand together through the joint by the potter.
  "the firebox" and "the spyhole" can stand together through the joint by the stoker.
  "the kiln room", "the firebox" and "the spyhole", with their cases and the joints among them, cannot stand together as a whole.
  Among "the kiln room", "the firebox" and "the spyhole", these cannot all stand together: each is so exactly when the other is: the kiln is lit (the kiln room); the fire is burning (the firebox) (the joint by the potter);  each is so exactly when the other is: the fire is burning (the firebox); there is a flame (the spyhole) (the joint by the stoker);  the kiln is lit (the case in "the kiln room");  it is not so that there is a flame (the case in "the spyhole").
```

Of each group the audit says one of three things: that it can stand; that it cannot, with the smallest sets found that cannot stand together; or that it was not examined as a whole, with the reason. A group that has been shown unable to stand is said to be so even where the search for its sets reaches its bound (see "Clashes in a large piece", under "Limitations"): the sets found are given, and the audit says that the list is not complete and why. A group is not examined as a whole only where nothing about it was established: its joints form a loop, part of it is larger than a search can reach, or limits on its amounts could not be worked out. A group that was not examined as a whole is never said to be able to stand, and the audit says that this is not a finding that it can. Two pieces joined to each other by one joint, and to no other piece, are judged by that joint, and a body with no larger group is audited piece by piece and joint by joint.

Two pieces joined by two or more joints are such a group. Where their joints join the same things, the joints form a loop, which no question reasons through. In this example an auditor says that an order is paid exactly when it is approved, and a treasurer that an approved order is never paid on the same run. Through either joint alone the two pieces can stand with the case; through both they cannot. The audit says that each piece can stand and that the two can stand together through each joint taken alone, which is so; of the two together it says that they were not examined as a whole, with the reason, which is the reason a question across them is not reached. Its first sentence counts them.

```python
def ledger(about, thing):
    piece = ef.Piece.begin(about=about, by="the controller")
    piece.thing(thing)
    piece.confirm(by="the controller")
    return piece


buying = ledger("purchasing", "the order is approved")
paying = ledger("finance", "the order is paid")
on_approval = ef.Joint.begin(buying, paying, by="an auditor")
on_approval.correspond(a="the order is approved", b="the order is paid", how=ef.EACH_EXACTLY,
                       why="paid on approval", held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
on_approval.confirm(by="the auditor")
later_run = ef.Joint.begin(buying, paying, by="a treasurer")
later_run.correspond(a="the order is approved", b="the order is paid", how=ef.NOT_BOTH,
                     why="paid only on a later run", held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
later_run.confirm(by="the treasurer")
order = ef.Case.begin(buying, about="order 17")
order.given("the order is approved", on=[order.source("the order book")], held=ef.SURE)
print(ef.Body([buying, paying], [on_approval, later_run]).audit([order]).say())
```

```text
THE AUDIT.  Every piece and every joint of the body was examined.  The body has a pair of pieces joined to each other by more than one joint; it was not examined as a whole, for the reason said below.  This is the separate task; no question asks for it.
  "purchasing" can stand with its case.
  "finance" can stand.
  "purchasing" and "finance" can stand together through the joint by an auditor.
  "purchasing" and "finance" can stand together through the joint by a treasurer.
  "purchasing" and "finance" were not examined as a whole.  The joints consulted form a loop. The first build does not reason through a loop.  This is not a finding that they can stand together.
```

Where the joints of two pieces join different things of them, there is no loop, and the pair is examined as a whole like any other group. More than one joint between the same two pieces is allowed.

The first sentence of `say()` states what was examined. `record()` gives `audited` and the `items` in the order said. Where the body has such a group, it also gives `examined`, the same statement, and `groups`, one entry for each group with its `pieces`, the same pieces named exactly in `pieces_named` (each with its `piece`, `by`, `identifier` and `revision`), its `joints` (each named by who made it), its `verdict` (`"can stand"`, `"cannot stand"` or `"not examined"`), the `sets` found, in words, and the same sets in `sets_named`, each member given as in an answer's record with its piece named exactly, whether every set was found (`sets_complete`), why not where it is false (`why sets not complete`), and the reason it was not examined (`why not examined`). The items of a group have the kinds `group stands`, `group cannot stand`, `group clash` (one for each set), `group sets not complete` and `group not examined`. Amounts that cannot stand with the definitions of their piece are reported for the piece whether or not it has a thing, naming the amounts given and the definitions.

## Errors

- `Incomplete`: a statement, fact or correspondence lacks a part that must be said. `Incomplete.sentence` names what is missing in words, and `Incomplete.arguments` gives the names of the arguments still to be given. Printed, the refusal shows both.
- `Confirmed`: a confirmed piece or joint cannot be changed, by its calls or by setting an attribute of it or of any part of it. Amend it to make a new one. A fact or a source given for a case cannot be changed either, nor a question or a body once it is made, and the case an answer keeps cannot be added to.
- `NotItsPiece`: a case or a joint put with a piece that is not its own, or with another revision of its own. The sentence names the case or joint, the piece it belongs to and the revision it expects. It is a `ValueError`.
- `EarlierForm`: a file stored in a form before the third. The sentence names the way across. It is a `ValueError`.
- `NotConfirmed`: only a confirmed piece, with confirmed joints, can be asked.
- `PinError`: an installed `hole-form` or `certified-maths` is not the release ErgoForge names, or cannot be read. It is raised by the first question that needs it, and its sentence says which file or release failed; nothing is answered.
- `ValueError` and `KeyError`, with a sentence, for a value that is not one of those offered or a phrase that is not a thing of the piece. For such a phrase the sentence points to `Piece.things`. A question given as text raises `TypeError`.

A refusal is a plain sentence that says what is wrong, as in this case:

```python
try:
    body.ask(ef.IsItSo("the boiler is serviced"), standing_in=lease)
except KeyError as refusal:
    print(refusal.args[0])
```

```text
'the boiler is serviced' is not a thing of this piece. A question is put in the piece's own notions.
```

## Examples

The repository's folder `ergoforge/examples` holds seven complete programs, each with what it prints kept in `examples/output`. Each runs with `python ergoforge/examples/NAME.py` from the repository's root.

| File | What it shows |
|---|---|
| `teaching.py` | A student's two statements and a textbook's example that cannot all stand; the statements at fault are named |
| `claim_decision.py` | An insurance claim covered in the normal course by two lines of reasoning; learning one fact removes a line, and another reverses the answer |
| `fault_diagnosis.py` | Three accounts of a slow hydraulic cylinder, one ruled out, with what would tell the others apart, and a "what if" |
| `examine_a_claim.py` | A claim examined without being used as its own ground, then added as a hypothesis held unsure |
| `across_departments.py` | Two departments' pieces in their own words, one correspondence, and a question asked of one piece and then through the joint |
| `order_total.py` | An order's total worked out from its parts: the limit written once on the total, asked of an order form that gives the parts, one that gives the total, one that lacks a part, and one whose total does not agree with its parts |
| `interview.py` | An interview whose questions nobody wrote: the program asks the applicant whatever the answer says would settle the question |

## The local page

`python -m ergoforge` serves a page on this machine for people who would rather work on a screen than in code. It prints its address, `http://127.0.0.1:8765/` unless `--port` names another port, and keeps pieces, cases, joints and a record of each session in a folder `ergoforge-work` in the folder it was started from, or in the folder that `--folder` names. The page takes a practitioner through stating, reading back and confirming each statement, takes down the facts of a case, joins two confirmed pieces and asks questions, and it makes the same calls a program would. `python -m ergoforge.textpage --url http://127.0.0.1:8765/` shows the same page as plain text at a terminal.

The page is a tool for one person on one machine. It guards against the following.

| Guard | What the page does |
|---|---|
| Its address | It listens on 127.0.0.1 only, and answers a request only where the request names the page's own address as its host (`127.0.0.1` or `localhost`, with the page's port). A page reached through any other name is refused |
| Requests from other sites | A form is taken only from the page's own origin, as the browser gives it in `Origin`, or in `Referer` where `Origin` is absent. A request for a page is refused where the browser marks it as sent from another site |
| A secret in every form | The page makes a secret when it starts and puts it in every form it shows. A form without it, or with another, is refused. After the page is started again, a form still open from before is refused; open the start page again |
| Size | A form longer than 1 MiB (1,048,576 bytes) is refused before it is read |
| Time | A request that sends nothing for 10 seconds is dropped |
| Framing and scripts | Every page tells the browser that no other site may show it inside its own page and that no script may run in it |
| Escaping | Everything typed into the page, and everything read from a stored piece, is escaped where the page shows it |

It leaves the following to the person running it.

- **Other programs of the same user.** The page has no login. A program running on the machine can reach 127.0.0.1, read the secret from the start page and use the page as a person would. The pieces and the session records are plain files that anyone who can read the folder can read.
- **Serving it to others.** It is not to be forwarded to a network or put behind a proxy. Nothing in it is built for several people at once or for a connection from another machine.
- **Long questions.** Questions are answered one at a time, and the page sets no time limit of its own on an answer. A question runs under the library's bounds: 200,000 steps for one search for an answer and `ERGOFORGE_CLASH_STEPS` (2,000,000 by default) for the search for clashes. The six searches named under "Size" have no bound of their own in this release, and a question that runs into one of them holds the page while it runs; other requests wait for it.
- **Requests that carry no mark of where they came from.** A request to show a page that carries none of `Origin`, `Referer` and `Sec-Fetch-Site` is served, since an address typed into the browser carries none of them. Such a request can show a page and add a line to the session record; it changes no piece and no case.

## Public names

A program that calls ErgoForge should use only the names below. They are the names in `ergoforge.__all__`, and of their classes the members in the second table. The version number, which `ergoforge.__version__` gives, follows semantic versioning (major.minor.patch, as set out at semver.org, in the form of PEP 440), and these names are what it speaks of. A change that breaks a public name needs a new major version, a new public name a new minor version, and a fix a new patch version. The changelog says what each release changed.

Four parts of what the library returns are provisional in the 1.x releases and may change in a minor version, with the change named in the changelog:

- **The wording of the read-back**: the sentences of `Statement.say`, `Statement.means` and `Piece.check().say()`, and of `Answer.say()`. A program should read `Answer.record()` and not match on sentences.
- **`Answer.open.surely` and `Answer.open.in_this_case`**, which hold the library's short names for things. `Answer.record()["open"]` gives the same in words and is not provisional.
- **The seven kinds of statement that are kept and not reasoned with** ("Statements kept and not reasoned with", under "Limitations"). A later release may reason with them, and the answers of a piece that uses them would then change.
- **"What could account for it"**: `WhatCouldAccountFor`, the outcome `ACCOUNTS` and the record's `accounting`.

Everything else is internal and may change in any release: every submodule (`ergoforge.reason`, `ergoforge.search` and the rest), any other name of the package even where it has no leading underscore, and the settings of the next section.

| Group | Names |
|---|---|
| What a program builds with | `Piece`, `Case`, `Joint`, `Body`, `Not`, `Is` |
| The questions | `IsItSo`, `CouldItBe`, `Why`, `WhatWouldSettle`, `WhatIf`, `WhatCouldAccountFor` |
| What a program is handed back | `Answer`, `Audit`, `Statement`, `Definition`, `Thing`, `Source`, `Particular`, `Correspondence` |
| The errors | `Incomplete`, `Confirmed`, `NotConfirmed`, `PinError`, `NotItsPiece`, `EarlierForm` |
| Kinds of statement reasoned with | `FOLLOWS_FROM`, `SUFFICIENT_FOR`, `KIND_OF`, `REQUIRED_FOR`, `DEFINED_AS`, `GOES_WITH`, `BRINGS_ABOUT`, `CANNOT_BOTH`, `ONE_OF`, `AT_LEAST_ONE` |
| Kinds taken down and kept, not reasoned with | `CONSISTS_OF`, `MORE_THAN`, `LESS_THAN`, `COMES_BEFORE`, `IS_LIKE`, `MUST_OR_MAY`, `NOT_ENOUGH` |
| The kinds as collections | `KINDS`, `REASONED`, `NOT_REASONED` |
| How a statement holds | `ALWAYS`, `NORMALLY`, `POSSIBLY`, `QUALIFICATIONS` |
| When an exception is not known | `TAKE_AS_NOT`, `HOLD_BACK`, `IF_UNKNOWN` |
| Firmness | `SURE`, `FAIRLY_SURE`, `UNSURE`, `FIRMNESS` |
| Outcomes | `FOLLOWS`, `DENIAL_FOLLOWS`, `OPEN`, `CONTRADICTION`, `NOT_LICENSED`, `NOT_REACHED`, `PIECE_WANTING`, `ACCOUNTS` |
| How things of two pieces correspond | `A_GIVES_B`, `B_GIVES_A`, `EACH_EXACTLY`, `NOT_BOTH`, `LOOK_ALIKE_ONLY`, `HOWS` |
| What a correspondence carries | `WHAT_FOLLOWS`, `WHAT_BRINGS_ABOUT`, `CARRIES` |
| The signs of a limit on amounts | `OVER`, `AT_LEAST`, `UNDER`, `AT_MOST`, `EQUAL` |
| The version | `__version__` |

The public members of the classes are these. An answer's other fields hold the library's own numbers for statements and things; the same detail, in words a program can use, is in `Answer.record()`. `Open` is the class of `Answer.open`, and a program never makes one.

| Class | Public members |
|---|---|
| `Piece` | `begin`, `about`, `by`, `identifier`, `revision`, `source`, `thing`, `amount`, `date`, `limit`, `say_not`, `same`, `find`, `thing_of`, `things`, `leaves_out`, `complete`, `state`, `statement`, `statements`, `define`, `definitions`, `remove`, `not_understood`, `say`, `check`, `confirm`, `confirmed`, `amend`, `save`, `read` |
| `Case` | `begin`, `piece`, `about`, `source`, `given`, `not_covered`, `amount`, `learn`, `copy`, `carried_to`, `say`, `save`, `read` |
| `Joint` | `begin`, `piece_a`, `piece_b`, `by`, `correspond`, `confirm`, `confirmed`, `say`, `save`, `read` |
| `Body` | `pieces`, `joints`, `ask`, `audit` |
| `Statement` | `number`, `kind`, `holds`, `held`, `said`, `confirmed`, `say`, `means`, `confirm`, `revise` |
| `Definition` | `number`, `amount`, `held`, `said`, `confirmed`, `say`, `confirm`, `revise` |
| `Thing` | `handle`, `phrase`, `values` |
| `Source` | `key`, `phrase` |
| `Particular` | `number`, `held`, `covered` |
| `Answer` | `form`, `outcome`, `holds`, `firmness`, `open`, `say`, `record`, `missing_amounts` |
| `Open` | `surely`, `in_this_case`, `complete` |
| `Audit` | `say`, `record` |
| `Is` | `phrase`, `value` |
| `Incomplete` | `sentence`, `arguments` |

## Method of reasoning

Each statement becomes clauses over the things of a piece, each thing being so or not so or taking one of its listed values (propositional constraints). A statement held always gives strict clauses, which every way the things could fall must satisfy. A statement held normally gives clauses that a way the things could fall may break. An answer follows always if it holds in every such way, and normally if it holds in every way that breaks the fewest normal statements. An answer held normally can therefore be withdrawn when more is learned (non-monotonic, or defeasible, reasoning). "What if" makes the change from outside (a counterfactual). It sets aside the statements that would bring about the changed thing and the statements of other kinds that mention it, and asks of the rest, with the change made, whether the thing asked is so. It answers only where a chain of statements of what brings about what leads from the changed thing to the thing asked. A statement held possibly gives no such chain.

The ways are not listed. A depth-first backtracking search gives one thing a value at a time and passes on whatever a strict clause then forces (unit propagation), under a bound on how many normal statements may be broken. Where a part would cost the search more than tables would, it is worked by variable elimination: things are taken out one at a time, each leaving a table of least counts, and where a table would be too large one thing is fixed at each of its values in turn. Lines of reasoning, clashes and what would settle a question are searches for smallest sets, made by `hole-form`; a clash is a smallest set of statements and facts that cannot all be so (a minimal unsatisfiable set).

The search for an answer and the search for clashes stop at a bound in steps and say so; six other searches have no bound of their own yet (see "Size" under Limitations). Nothing is fitted to data, no outside solver is called, and a question takes the same course every time.

## Settings kept for testing

ErgoForge reads eight settings from the environment when it is imported. None is needed to use it. Five of them choose an older method that is kept so that the tests can compare the method in use with it, one bounds the search for statements that cannot stand together, and two read a dependency from a folder in place of the installed package. All eight are internal: their names and values may change in any release, and every answer in this guide was worked out with the defaults.

| Setting | Values, the default first | What it chooses |
|---|---|---|
| `ERGOFORGE_METHOD` | `search`, `listing` | `listing` goes through every way the things of a part could fall. It gives the same answers and stops at about eighteen things joined together |
| `ERGOFORGE_SETTLE` | `evidence`, `bound`, `proofs`, `size` | How the smallest sets that would settle an open question are found. The other three are the earlier methods, slower on large pieces |
| `ERGOFORGE_LINES` | `above`, `size` | How the lines of reasoning of an answer held in the normal course are searched for. `size` tries every connected set |
| `ERGOFORGE_KEPT` | `on`, `off` | Whether what was worked out for one set of statements is used for the others. `off` works each afresh |
| `ERGOFORGE_CROSSINGS` | `auto`, `off` | Whether a part is worked through tables where that costs less than the search. `off` always searches |
| `ERGOFORGE_CLASH_STEPS` | a whole number, 2,000,000 | The steps the search for statements that cannot stand together may take ("Clashes in a large piece", under "Limitations") |
| `HOLE_FORM_HOME` | a folder | Reads `hole-form` from that folder, checked file by file against the pin, in place of the installed package |
| `CERTIFIED_MATHS_HOME` | a folder | The same for `certified-maths` |

For four of the five methods, a value that is not listed is refused with a sentence that names the setting. `ERGOFORGE_METHOD` takes any value other than `listing` as `search`.

## Limitations

ErgoForge reasons only with what it has been told, in the forms listed here, and it says so where it stops. Each limit below is met by a test, and where the library says something when the limit is met, its words are quoted as it says them.

### Statements kept and not reasoned with

Seven kinds of statement are taken down, read back and stored, and take no part in an answer: what something consists of (`CONSISTS_OF`), more than and less than (`MORE_THAN`, `LESS_THAN`), what comes before what (`COMES_BEFORE`), what something is like (`IS_LIKE`), what is required or allowed (`MUST_OR_MAY`) and what is not by itself enough for something (`NOT_ENOUGH`). Every answer lists them under "Not taken into account", each with this note:

> (taken down; I do not reason with this kind)   I cannot say whether it bears on this.

### Lists said to be complete

A piece may record that a list is complete, so that whatever is not on it is not so (`Piece.complete`). The record is read back and kept, and the reasoner does not use it. Whatever the piece does not say is treated as not known, and the read-back says:

> The first build does not reason with that, so anything you have not said I will still treat as not known.

### Questions in words

A question is one of the six question objects. A question given as text is refused with a `TypeError`:

> ask takes a question object; no call takes free text as a question.

ErgoForge also never decides that two different phrases name the same thing. Only the same words do, ignoring case, spacing and a final full stop; anything else is the caller's ruling, given with `Piece.same`.

### Firmness

Where an answer rests on two lines of reasoning, each line keeps its own firmness, the least firm of what it uses. Two lines held fairly sure are not one line held sure, and the answer says so:

> How firmly:      each line separately, not combined:  line 1 fairly sure;  line 2 fairly sure.

### Accounts across joints

"What could account for it?" is answered from the piece the question stands in. Asked across a joint, it is not reached:

> In this build, what could account for something is answered within the piece stood in only. It is not answered across a joint.

### Loops of joints

Pieces joined in a chain are reasoned across. Where the joints consulted form a loop, the question is not reached:

> The joints consulted form a loop. The first build does not reason through a loop.

### Questions about change

A "what if" question is answered only where a chain of statements of what brings about what leads from the changed thing to the thing asked. Statements of other kinds hold in the changed world and may decide the answer, but they never license one, and those that mention the changed thing are set aside. A statement of what brings about what that is held possibly says only that a thing can be, and gives no chain. Where there is no such chain, the piece cannot say:

> A question about what would be different needs a statement of that kind.

Where the change, through those statements, would alter something it does not itself produce, the question is not reached:

> Through the statements of what brings about what, the change would bear back on something it does not produce. The first build does not answer such a case.

A thing that a piece sets as a limit on amounts is worked out from those amounts, whether or not the case gives them. A change that would reach such a thing, or be made to it, is not reached, on every day on which the case can stand:

> The change would be to something worked out from amounts. Ask with the amount changed in the case.

### Amounts and dates

A limit on amounts compares a sum of amounts, each multiplied by a written figure, with another such sum. One amount is never multiplied by another:

> cannot be read as a sum of amounts and figures. An amount is written in braces, and may be multiplied by a figure

Dates are subtracted one from another and give days. A limit in months or years is refused, since their length depends on the calendar:

> A limit in months is not worked out here, because their length depends on the calendar. Say how many days are meant.

### Amounts worked out from others

An amount is worked out from others only as a sum: of amounts, each multiplied by a written figure or a percentage, and of figures with their units. One amount multiplied or divided by another is refused:

> One amount is not multiplied or divided by another.

Definitions and the amounts a case gives are worked out together. The limits a case leaves undecided, where a definition still joins them, are worked out together by search, and at most 12 of them are. An invoice of 20 lines, each with a limit, and a total with a limit of its own, is answered when the case gives every line. A ledger of 13 entries, each with a limit, and a balance worked out as their sum, is not reached for a case that gives the balance and no entry, since the balance joins the 13 limits it leaves undecided:

> This turns on limits that could not be worked out: 13 limits share amounts, and at most 12 are worked out together.

Where two sets of the amounts given each settle a limit, such as the parts and a total given exactly, the answer names one of them: a set held as firmly as any that settles it; of those, the fewest; of those, the first in a fixed order that prefers amounts given that are not worked out, then definitions, then amounts given for amounts that are worked out. Where more than 2,000 sets would be tried, the set named is one from which nothing can be taken away, and not always the fewest.

What an open answer names as wanted reads each limit with only the definitions of amounts the case does not give put in. Where a case gives a total too widely to settle a limit on it and leaves out a part, the total is named for that limit, and the part that would also settle it is not:

> Whether the order is large is worked out from amounts.  Wanted:  the total (given too widely to tell).

`Answer.missing_amounts()` then gives a hole for the total, with the ranges of the total on either side of the limit. Where the part has a limit of its own, it has a hole too, with its ranges cut at that limit, not at the figure that would settle the question.

### The read-back

The read-back looks for statements that can point different ways in sets of up to three, and only where the statements of the piece mention at most 14 things. In a larger piece it says:

> I did not look for statements that can point different ways: the piece has too many things for this first build's read-back.

`Piece.check` reports statements held always that cannot all be so in any case, and sets of up to three statements, at least one held normally, that can point different ways; it does not report statements held always that can all be so but together rule out a case you may expect to meet, which a case put to `Body.ask` shows.

### Clashes in a large piece

Where statements held always cannot all stand together, or the amounts a case gives cannot stand with the definitions of their piece, the read-back, the audit and every answer look for the smallest sets of them that clash. So does a "what if" question whose case stands but whose changed world cannot, when it looks for why. With many statements, several contradicting others, there can be very many such sets. The search stops after 2,000,000 steps and keeps the sets it found. As an indication only, 2,000,000 steps take about ten seconds on a laptop for a piece of some fifty statements, many of them contradicting others; the time varies from piece to piece, since the cost of a step grows with the size of the piece and of the sets being tried. The setting `ERGOFORGE_CLASH_STEPS` raises or lowers the bound. A piece is never taken to be free of clashes because the search stopped; the read-back says:

> the search reached its limit of 2,000,000 steps.  These statements cannot all stand together, so at least one set of them clashes;

> and there may be more.  This is not a finding that the rest can stand: the piece is not confirmed as free of clashes.  The limit is set by ERGOFORGE_CLASH_STEPS.

An answer is then `PIECE_WANTING`, with the sets found in `clashes` and `clashes_complete` false, and its sentences say the limit it reached. A "what if" whose changed world cannot stand keeps that finding in the same way: it gives the sets found with the change made, `clashes_complete` is false, and its sentences say the limit in the same words. The audit says the same of a group of joined pieces whose search stopped: the group cannot stand together, and its list of sets is not complete. `clashes_complete` is true only where every smallest set has been given.

### Size

ErgoForge works by search, and by tables where the search would cost more. Pieces of 200 things are answered where each statement joins a few of them. The test of this section asks a piece of 200 things joined in a chain, whose one line of reasoning runs through all 200, and gets its answer in under five seconds on a laptop.

A densely tangled piece may not be reached: one in which every statement joins three things, with four or more statements to a thing, can need more than the 200,000 steps that one search may take. The answer's outcome is then `NOT_REACHED`, which is not "does not follow", and it says:

> I stopped before finding out.

> joined together could fall, and I reached the limit of 200,000 steps that one search may take.  This is not an answer that it does not follow, nor that it is not settled: I did not find out, and nothing in this answer beyond that point was worked out.  You can ask about something narrower, or take out or split statements that join many things, and ask again.

The first sentence and the second are separated by the number of things joined together in the part where the search stopped.

Six further searches have no bound of their own in this release: the lines of an answer that holds always, what a statement gives way to, what rules out a "could it be", what rules out an account, the read-back's note of what is not by itself enough, and the sets that every line must contain. In a piece with many statements held always that offer alternative ways to the same conclusion, or that clash, one of these can take long. No answer is wrong for it. A later release bounds them as the search for clashes is bounded ("Clashes in a large piece").

### Identity and revisions

A revision is a digest of what a piece holds, as this release writes it. A later release that changed what a piece holds would give the same piece another revision, and its files would be read across with `earlier=True`, as files of an earlier form are now. A piece file of form 1 or 2 is refused, and says:

> This piece is stored in an earlier form (form 2), which gives it no identifier, so its cases and joints cannot be checked against it.

A piece not yet confirmed has no revision, so a stored case of such a piece is read only with a piece of the same identifier that is not confirmed either, and each fact is checked against the wording of its thing. A confirmed piece refuses every change made by setting or removing an attribute; Python lets a caller go round such a guard on purpose (with `object.__setattr__`), and a change made that way is not refused.

### Language models and the network

There is no language model in ErgoForge, and an answer sends nothing over a network. Besides the standard library it uses `hole-form`, `certified-maths` and NumPy, and none of them opens a connection. Two modules do: the page (`python -m ergoforge`), which listens on 127.0.0.1 only ("The local page"), and its text client, which refuses any address but that of a page on the same machine. Neither is loaded by `import ergoforge`.
