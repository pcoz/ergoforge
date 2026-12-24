<!-- Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE. -->
# Code that resists elision

## Introduction

A coding model that writes or rewrites a function sometimes leaves part of it out: a branch, an exception to a rule, a condition. The function still runs. Nothing in what it returns says that a rule is missing. This is elision, and it is hard to find because the result looks like any other result.

The classical construct for a decision, IF-THEN-ELSE, makes elision easy and makes it silent, for three reasons:

- **Every rule is in one function.** A change to one rule has the model rewriting the text that holds all the others.
- **The `else` covers for a lost branch.** A case the lost branch used to catch falls through to the default, which returns something.
- **A result carries no reasons.** Nothing in `False` says which rule gave it.

ErgoForge holds each rule as a statement of its own, and an answer names the statements it rests on. A lost statement then leaves a question open or changes what an answer rests on, and both can be checked. This use case shows the losses that can happen and seven methods of design that make each of them show. The code is `elision.py`, which runs as it stands.

It covers the decisions of a program. The last method reaches the classical code that remains.

## Example

Three rules of a letting agency's inventory guide, on deductions from a tenant's deposit:

- **Normally**, a carpet that is worn after a long tenancy is fair wear and tear, **unless** the carpet was near the end of its life.
- Fair wear and tear **never** supports a deduction.
- Burn marks on the carpet **always** support a deduction.

In classical code:

```python
def decide(worn, old, burnt):
    if burnt:
        return True
    elif worn and not old:
        return False
    else:
        return False
```

And after a rewrite in which the branch for burn marks was lost:

```python
def decide_after_a_rewrite(worn, old, burnt):
    if worn and not old:
        return False
    else:
        return False
```

In ErgoForge the three rules are three statements. A fourth states the first rule's exception a second time, for the reason given under method 4.

```python
rules.state(kind=ef.FOLLOWS_FROM, when=WORN, then=FAIR, holds=ef.NORMALLY,
            except_when=OLD, if_unknown=ef.TAKE_AS_NOT, on=[guide], held=ef.SURE).confirm()
rules.state(kind=ef.FOLLOWS_FROM, when=FAIR, then=ef.Not(ASKED_ABOUT), holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
rules.state(kind=ef.FOLLOWS_FROM, when=BURNT, then=ASKED_ABOUT, holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
rules.state(kind=ef.FOLLOWS_FROM, when=OLD, then=ef.Not(FAIR), holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
```

## Run

From a copy of this repository, which holds the program:

```
pip install ergoforge
python use-cases/against-elision/elision.py
```

It prints five parts, which the sections below take one at a time.

## Methods

### 1. One statement for each rule

Write each rule as one statement and have its author confirm it. A change to one rule is then a change to one statement, made with `Piece.amend`, and the others are not written again. There is less for a model to drop, because it is not asked to reproduce what it is not changing.

### 2. No default for an answer

Where the program acts on an answer, give it a branch for each outcome it knows and none for the rest.

```python
def route(answer):
    if answer.outcome == ef.FOLLOWS:
        return "deduct"
    if answer.outcome == ef.DENIAL_FOLLOWS:
        return "return the deposit"
    if answer.outcome == ef.OPEN:
        return "ask for: " + "; ".join(fact["value"] for fact in answer.record()["open"]["in this case"])
    raise RuntimeError("no rule for the outcome " + str(answer.outcome))
```

A lost rule then cannot turn into a decision by default.

**Question:** Flat 7 has burn marks and no long-tenancy wear. What does each form do with the rule for burn marks lost?

```text
1. A rule is lost: flat 7 has burn marks and no long-tenancy wear
   the function, whole:         True
   the function, branch lost:   False
   the statements, whole:       FOLLOWS -> deduct
   the statements, one lost:    OPEN -> ask for: the wear is fair wear and tear; it is not so that a deduction can be supported; a deduction can be supported
   facts no statement covers:   ['there are burn marks on the carpet']
```

**Answer:** The function returns `False`, a definite and wrong decision. The statements answer `OPEN`, and the program asks for what would settle it.

### 3. Facts that no statement covers

`Case.not_covered()` lists the facts of a case that no statement of the piece speaks of. When a rule is lost, the facts only that rule used are left with nothing that covers them. In the output above, the report's line on burn marks is named. Check this list for every case before acting on its answer.

### 4. An exception stated twice, in opposite senses

An exception is the part of a rule most easily lost, and its loss is the dangerous kind: the rule then applies where it should not, and the answer is definite.

State the exception inside its rule, with `except_when`. Then state it again as a statement of its own, in the opposite sense: where the exception holds, the rule's conclusion is not so. The two cross. If either is lost, the other still stands.

**Question:** Flat 5 has a carpet that is worn after a long tenancy and was near the end of its life. Is the wear fair wear and tear?

```text
2. An exception is lost: flat 5 has a carpet worn after a long tenancy and near the end of its life
   Is the wear fair wear and tear?
   both forms of the exception kept:  DENIAL_FOLLOWS  always    not covered: []
   the exception lost from its rule:  DENIAL_FOLLOWS  always    not covered: []
   the crossing statement lost:       OPEN            None      not covered: []
   both lost:                         FOLLOWS         normally  not covered: ['the carpet was near the end of its life']
```

**Answer:** No, with the exception in both forms, and still no when the exception is lost from its rule, because the crossing statement prevails. With the crossing statement lost, the rule's own exception holds the question open. The answer is wrong only when both are lost, and even then the case's line on the carpet's age is listed as covered by nothing.

The crossing statement says more than the exception does. The exception only stops the rule from applying. The crossing statement says the opposite follows. State it only where the author means that, and give it the strength the author means (`ALWAYS`, `NORMALLY` or `POSSIBLY`). When the piece is read back, ErgoForge points out that the two statements can point different ways and asks whether that is intended.

### 5. An edit read back as sentences

Compare the statements of the piece before and after an edit, as the sentences ErgoForge reads back. The person who asked for the change can then see what the edit did.

```python
def statements_changed(before, after):
    was = [statement.say() for statement in before.statements]
    now = [statement.say() for statement in after.statements]
    return [s for s in was if s not in now], [s for s in now if s not in was]
```

```text
3. What an edit changed, read as sentences
   lost:  You are sure, on the firm's inventory guide, that if there are burn marks on the carpet, then a deduction can be supported.
```

An edit that was asked to change one rule and reports another as lost is refused. A piece also has a `revision`, a digest of what it holds, so a program can tell that the piece it is given is the one it was tested with.

### 6. Kept answers

Keep, for a set of cases, the outcome of each, how it holds, the sentences it rests on and what it took for granted. Check them after every edit. An answer can stay the same while its grounds change, and the grounds are what show a lost exception.

**Question:** What changes in three kept answers after an edit that lost the exception in both its forms?

```text
4. Kept answers, checked after an edit that lost the exception in both its forms
   flat 3 no longer rests on: Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.
   flat 3 now rests on:       Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear.
   flat 3, taken as not so: ['the carpet was near the end of its life'] -> []
   flat 5, outcome: OPEN -> DENIAL_FOLLOWS
   flat 5, holds: None -> normally
   flat 5 now rests on:       If the wear is fair wear and tear, then it is not so that a deduction can be supported.
   flat 5 now rests on:       Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear.
   flat 5 now rests on:       The carpet is worn after a long tenancy.
```

**Answer:** Flat 5 changes from open to a definite answer. Flat 3 keeps its outcome, and the check still reports it, because the sentence it rests on has lost its "unless" and the exception is no longer among the things taken as not so.

### 7. Classical code checked against the statements

The code that stays classical can be checked the same way. State what the function is meant to decide as statements, run the function on every combination of what its inputs can say, and set its result beside the statements' answer.

**Question:** On which of the eight possible reports do the two functions differ from the statements?

```text
5. The function checked against the statements, on every report there can be
   the function, whole: differs on 3 of 8 reports
      worn, old, not burnt;          function: False statements: OPEN
      not worn, old, not burnt;      function: False statements: OPEN
      not worn, not old, not burnt;  function: False statements: OPEN
      the statements' answer rests on: []
   the function, after the rewrite: differs on 7 of 8 reports
      worn, old, burnt;              function: False statements: FOLLOWS
      worn, old, not burnt;          function: False statements: OPEN
      worn, not old, burnt;          function: False statements: FOLLOWS
      not worn, old, burnt;          function: False statements: FOLLOWS
      not worn, old, not burnt;      function: False statements: OPEN
      not worn, not old, burnt;      function: False statements: FOLLOWS
      not worn, not old, not burnt;  function: False statements: OPEN
      the statements' answer rests on: ['If there are burn marks on the carpet, then a deduction can be supported.', 'There are burn marks on the carpet.']
```

**Answer:** The function after the rewrite differs on seven, and on four of them the statements' answer rests on the rule for burn marks, which names what the function has lost.

The whole function differs too, on three reports. On those the rules do not settle the question, and the function returns `False` because its `else` has to return something. That is a decision the rules never stated, which the check brings into view. Whether it is what the firm intends is for the firm to say, and if it is, it becomes a statement.

## Limits

- **A rule never stated cannot be missed by these checks.** If a model leaves a rule out when the statements are first drafted, the read-back shows what is there. The loss shows only when a question that needs the rule is asked, or a case gives a fact that nothing covers.
- **The checks are as good as the cases kept.** A kept answer catches a change in the cases it holds.
- **Method 7 lists every combination,** so it serves a function with a handful of two-valued inputs. Amounts need cases chosen on each side of each threshold.
- **A crossing statement is a second claim.** It must be true of the subject, and it is the author who says so.
- **The code around the decisions is still classical code.** Method 7 checks what it decides. It does not check what it does with a decision.
- **The example is three rules made for this page.** It shows the mechanisms. It is not a count of how often a coding model loses a rule in either form.

## Files

| File | Contents |
|---|---|
| `elision.py` | The piece, the five checks (`route`, `statements_changed`, `keep` with `kept_changed`, `not_covered`, `against_function`), the two functions and the demonstration |
