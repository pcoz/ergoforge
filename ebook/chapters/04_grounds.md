# 4. Grounds

The first chapter listed what the result of a function leaves out: the rules it came from, whether it holds always, what was taken for granted and which fact would change it. This chapter describes an answer that brings the first three with it. The fourth is the subject of the next chapter.

## The parts of an answer

The **grounds** of an answer are the facts and statements it rests on. An answer that is worked out from statements can name them, since each statement is still held as its author wrote it. An answer to "is it so?" has these parts:

- **The outcome.** The thing follows, its denial follows or the question is open.
- **The lines of reasoning.** A line is a set of facts and statements that is enough for the outcome and holds nothing that could be left out. Each member of a line is given with its source. An answer may have several lines.
- **How it holds.** An answer holds *always* where no fact that could still be learned would change it. It holds *normally* where it used a statement that holds only in the normal course. Something unexpected could then change it. Reasoning in which a conclusion can be withdrawn when more is learned is called non-monotonic, or defeasible.
- **How firmly it is held.** A line is as firm as the least firm fact or statement in it.
- **What was taken for granted.** Each exception that was taken as not so because the author of its statement allowed that.
- **What gave way.** Each normal statement that was left unapplied because a stricter one applied.
- **What was examined.** The pieces that were consulted.

![An answer says what it concludes and names the facts and statements it rests on, what it took for granted and what gave way](../../docs/images/answer.svg)

## An answer for flat 3

The first question of the last chapter was whether a deduction can be supported for flat 3, whose carpet is worn after a long tenancy. The parts of its answer are printed here from the answer's record, which holds them as plain data:

```python
answer = firm.ask(ef.IsItSo(deduction), standing_in=lease, case=flat3)
record = answer.record()
print(answer.outcome, answer.holds, answer.firmness)
for member in record["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
print("Taken as not so:", [taken["exception"] for taken in record["presumed"]])
```

It prints:

```text
DENIAL_FOLLOWS normally ['sure']
The carpet is worn after a long tenancy.  (this case; the check-out report; sure)
Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.  (statement 1; the firm's inventory guide; sure)
If the wear is fair wear and tear, then it is not so that a deduction can be supported.  (statement 2; the firm's inventory guide; sure)
Taken as not so: ['the carpet was near the end of its life']
```

The outcome is that no deduction can be supported. One line of reasoning leads to it, made of the fact from the check-out report and the manager's first two statements. Each is printed with where it came from.

The answer holds normally because the first statement does, and the answer in sentences gives that reason:

> How it holds:    Normally.  Statement 1 holds only normally, so the conclusion does.

It is held sure because the report and both statements are held sure. The age of the carpet was not recorded, so the exception was taken as not so, as the manager allowed when the statement was written, and the answer says that this was done.

The clerk of the first chapter now has what the landlord will ask for: the rules, where they are written, the fact they were applied to and the assumption that was made.

## A statement that gives way

The carpet of flat 5 is worn after a long tenancy and is also damaged. Two of the manager's statements apply to it and lead in opposite directions.

```python
flat5 = ef.Case.begin(lease, about="flat 5")
photographs = flat5.source("the inspector's photographs")
flat5.given("the carpet is worn after a long tenancy", on=[photographs], held=ef.SURE)
flat5.given("the carpet is damaged", on=[photographs], held=ef.SURE)

answer = firm.ask(ef.IsItSo(deduction), standing_in=lease, case=flat5)
print(answer.outcome, answer.holds, answer.firmness)
for member in answer.record()["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
```

It prints:

```text
FOLLOWS normally ['fairly sure']
The carpet is damaged.  (this case; the inspector's photographs; sure)
Normally, if the carpet is damaged, then a deduction can be supported.  (statement 4; my own experience; fairly sure)
```

A deduction can be supported. The line of reasoning has one fact and one statement. It is held fairly sure because the manager holds the fourth statement fairly sure, on experience alone.

The statement about worn carpets applied to this flat as well. It would have made the wear fair wear and tear, and the damage rules that out by a statement that holds always. The normal statement therefore gave way, and the answer records that it did:

> Note:  in this case something held normally gives way.  That is how the piece is meant to work, and it is not a fault.

The manager was shown this interaction when the whole piece was read back, and the answer repeats the sentence that was shown then.

## Several lines

Two different lines of reasoning can lead to the same outcome. They are then shown apart, and each keeps its own firmness.

The program `claim_decision.py` among the library's examples has such a case. An insurance claim is covered by one rule about water that escapes from a pipe and by a second rule about accidental damage. When the claims handler learns a fact that takes the first line away, the claim is still covered by the second.

## Sources

Every member of a line is printed with its source: the check-out report, the firm's inventory guide or the manager's own experience. A reader who doubts an answer can therefore see which rule or fact to question and whether a step rests on a written policy or on one person's judgement.

The answer as a whole is given as what a named person's statements hold. In sentences it begins by naming the piece and its author, as the answer printed in the last chapter did.

---

Previous: [Questions](03_questions.md) | [Contents](../index.md) | Next: [Open questions](05_open_questions.md)
