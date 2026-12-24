# 2. Statements

The first chapter ended with the rules of a letting agency kept as sentences. This chapter describes what such a sentence has to say before a program can reason with it and how its author is shown what it has been taken to mean.

## The parts of a statement

A property manager who explains the rule about carpets to a new colleague might say: *"Normally a carpet that is worn after a long tenancy is fair wear and tear, unless it was already near the end of its life. That is in the firm's inventory guide, and I am sure of it."*

The table sets out what the manager said.

| Part | In the manager's words | Tells a reader |
|---|---|---|
| **The relationship** | A carpet worn after a long tenancy is fair wear and tear | What follows from what |
| **How it holds** | Normally, unless the carpet was near the end of its life | That the rule can give way and in which circumstances it does not apply |
| **The source** | The firm's inventory guide | Where the rule can be checked |
| **The firmness** | I am sure of it | How much weight its author puts on it |

In this book a rule written down with these four parts is called a **statement**, and one person's statements about one subject are called a **piece**. A piece says what holds and leaves the working out of answers to the library; in the usual term it is a declarative representation of its author's knowledge.

**How a statement holds and how firmly it is held are separate matters.** The first belongs to the rule, which holds *always*, *normally* or only *possibly*. The second belongs to the person, who is *sure*, *fairly sure* or *unsure* of it. A manager can be sure that one thing is normally so and unsure whether another is always so.

## Kinds of relationship

"If this, then that" is one of several kinds of relationship that people state when they describe a subject. Each kind supports different conclusions, so a statement says which kind it is.

| Kind | Example | Supports |
|---|---|---|
| **What follows from what** | A carpet worn after a long tenancy is fair wear and tear | The second where the first is so |
| **What is required** | A deduction is lawful only if the deposit was protected | That the second is not so where the first is not so |
| **What cannot both be** | Wear cannot be both fair wear and tear and damage | That one is not so where the other is so |
| **What brings about what** | A worn seal makes a hydraulic cylinder slow | What a change would do and what could account for something observed |
| **What goes together** | Burn marks on a moulding go with a blocked vent | What a finding indicates |

A statement is read in the direction in which it was made. The rule about carpets says that a carpet worn after a long tenancy is fair wear and tear. It leaves open whether wear that is fair wear and tear shows that the tenancy was long. In the same way, a statement that a signature is required for a payment leaves open whether the signature is enough for the payment. An author who holds both directions says both, as two statements.

## Exceptions that are not known

An exception raises a matter that the function of the first chapter settled without saying so. The rule about carpets does not apply to a carpet that was near the end of its life, and for many flats nobody has recorded how old the carpet was. The author of the statement says which of these is to be done in such a case:

- **the exception is taken as not so.** The rule is applied, and every answer that relied on this says that it did;
- **the conclusion is held back** until it is known whether the exception is so.

Either course can be right for a given rule. The author makes the choice when the statement is written, and it is kept as part of the statement.

## The read-back

A statement is used only after its author has confirmed it. Before that it is read back in a full sentence, followed by what it will be taken to mean and what it will not be taken to mean.

In ErgoForge, the library this book describes, the manager's rule is written as below. The blocks of code in this book run in the order in which they appear, and each continues from the ones before.

```python
import ergoforge as ef

lease = ef.Piece.begin(about="deductions from deposits", by="a property manager")
guide = lease.source("the firm's inventory guide")
worn = lease.state(kind=ef.FOLLOWS_FROM, when="the carpet is worn after a long tenancy",
                   then="the wear is fair wear and tear", holds=ef.NORMALLY,
                   except_when="the carpet was near the end of its life", if_unknown=ef.TAKE_AS_NOT,
                   on=[guide], held=ef.SURE)
print(worn.say())
print(worn.means())
worn.confirm()
```

It prints:

```text
You are sure, on the firm's inventory guide, that normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.
This means: where the carpet is worn after a long tenancy, I will conclude that the wear is fair wear and tear, unless something in the case goes against it. Where the carpet was near the end of its life, the statement does not apply. Where I do not know whether the carpet was near the end of its life, I will take it that it is not so, and I will say that I did.
It does not mean that, where the wear is fair wear and tear, the carpet is worn after a long tenancy. And it does not mean that, where it is not so that the carpet is worn after a long tenancy, it is not so that the wear is fair wear and tear.
```

The last paragraph says what the statement leaves open. An author who meant the rule to run in both directions learns at this point that it runs in one, while the wording can still be changed.

## Missing parts

A statement that lacks one of its parts is refused, and the refusal names what is still to be said. No qualification, source or firmness is supplied on the author's behalf because a supplied "always" or "sure" would make the statement stronger than its author made it.

```python
try:
    lease.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
                then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS)
except ef.Incomplete as refusal:
    print(refusal)
```

It prints:

```text
This cannot be taken down yet. Still to be said: what it rests on (a source); how firmly you hold it (sure, fairly sure or unsure).  In a call: on=, held=.
```

## The whole piece

Statements that are each sound can still point different ways in a particular case. The manager's piece also holds these statements:

- no deduction can be supported for fair wear and tear;
- wear cannot be both fair wear and tear and damage;
- a deduction can normally be supported for a damaged carpet.

Before the piece is confirmed it is read back as a whole. The read-back names the statements that can point different ways and says which of them will prevail.

```python
experience = lease.source("my own experience")
lease.state(kind=ef.FOLLOWS_FROM, when="the wear is fair wear and tear",
            then=ef.Not("a deduction can be supported"), holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
lease.state(kind=ef.CANNOT_BOTH, this="the wear is fair wear and tear", that="the carpet is damaged",
            holds=ef.ALWAYS, on=[guide], held=ef.SURE).confirm()
lease.state(kind=ef.FOLLOWS_FROM, when="the carpet is damaged", then="a deduction can be supported",
            holds=ef.NORMALLY, on=[experience], held=ef.FAIRLY_SURE).confirm()
for line in lease.check().say().splitlines():
    if "prevail" in line:
        print(line)
lease.confirm(by="the property manager")
```

It prints:

```text
Statements 1 and 3 can point different ways.  Statement 1 holds normally and statement 3 always, so where both apply, statement 3 will prevail.  Is that what you intend?
```

A carpet that is worn after a long tenancy and is also damaged meets both statements. The first would call the wear fair wear and tear, and the third rules that out. The manager is asked whether the stricter statement should prevail before any such flat has come up.

Only a confirmed piece can be asked a question. The next chapter puts questions to this one.

---

Previous: [The problem](01_the_problem.md) | [Contents](../index.md) | Next: [Questions](03_questions.md)
