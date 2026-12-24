# 6. Pieces and joints

The earlier chapters dealt with one person's statements. This chapter turns to a question that depends on what two people know, each of whom describes their own side of the matter in their own terms.

## Two vocabularies

The property manager speaks of a deduction that *can be supported*, meaning that the evidence in the reports is enough to justify it. A housing lawyer who advises the same agency speaks of a deduction that *is lawful*. The two notions are related, and each belongs to a different body of knowledge with a different author.

When a program needs both, the usual course is to build one model with one agreed vocabulary and to rewrite both people's rules in it. Both authors have to agree on the vocabulary first. Each then reads their own rules in words they did not choose, and each later change to one person's rules has to be settled with the other.

## Correspondences

The alternative described here leaves each person's statements as a piece of their own. A third person who understands both subjects states how a thing of one piece corresponds to a thing of the other. A statement of this kind is a **correspondence**. It gives:

- **the direction.** Whenever the first is so the second is so; whenever the second is so the first is so; each is so when and only when the other is; or the two cannot both be so. Two things that look alike and do not correspond can be recorded as such;
- **the reason** for it;
- **how firmly** the third person holds it;
- **what it may carry across**: what follows from what and, if the third person allows it, what brings about what.

The correspondences between two pieces form a **joint**. A joint has a named author, is read back like a statement and has to be confirmed before it is used.

![Two pieces, each in its author's own words, are joined by a third person's statement of how two of their terms correspond](../../docs/images/joint.svg)

## A question across a joint

The lawyer's piece here has one statement: a deduction is lawful only if the deposit was protected in a scheme. The agency's compliance officer writes the joint. It says that whenever a deduction is lawful it can be supported, and it gives as the reason that a lawful deduction has to be supportable on the evidence. The officer holds this fairly sure and leaves the other direction open.

The question whether a deduction is lawful for flat 3 is asked twice of the lawyer's piece, first alone and then across the joint:

```python
lawyer = ef.Piece.begin(about="the law on deposits", by="a housing lawyer")
regulations = lawyer.source("the deposit regulations")
lawyer.state(kind=ef.REQUIRED_FOR, this="the deposit was protected in a scheme", that="a deduction is lawful",
             holds=ef.ALWAYS, on=[regulations], held=ef.SURE).confirm()
lawyer.confirm(by="the housing lawyer")

joint = ef.Joint.begin(lawyer, lease, by="a compliance officer")
joint.correspond(a="a deduction is lawful", b="a deduction can be supported", how=ef.A_GIVES_B,
                 why="a lawful deduction has to be supportable on the evidence", held=ef.FAIRLY_SURE,
                 carries=[ef.WHAT_FOLLOWS])
joint.confirm(by="the compliance officer")

agency = ef.Body([lawyer, lease], [joint])
lawful = ef.IsItSo("a deduction is lawful")
alone = agency.ask(lawful, standing_in=lawyer, case=[flat3])
across = agency.ask(lawful, standing_in=lawyer, case=[flat3], across=True)
print(alone.outcome, "|", across.outcome, across.holds, across.firmness)
for member in across.record()["grounds"][0]["members"]:
    print(member["text"], " (" + member["from"] + ")")
```

It prints:

```text
OPEN | DENIAL_FOLLOWS normally ['fairly sure']
Whenever a deduction is lawful (the law on deposits), a deduction can be supported (deductions from deposits).  (the joint by a compliance officer; fairly sure)
The carpet is worn after a long tenancy.  (the case in "deductions from deposits"; the check-out report; sure)
Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.  (statement 1 of "deductions from deposits"; the firm's inventory guide; sure)
If the wear is fair wear and tear, then it is not so that a deduction can be supported.  (statement 2 of "deductions from deposits"; the firm's inventory guide; sure)
```

Asked alone, the lawyer's piece leaves the question open, since it knows nothing about carpets. Asked across the joint, it draws on the manager's piece. No deduction can be supported for flat 3, a lawful deduction would have to be supportable, and so a deduction is not lawful in the normal course.

The line of reasoning shows where each step came from: the joint and its author, the fact of the manager's case and two statements of the manager's piece, each under the name of its piece.

## Properties of a joint

The example shows properties that every joint has.

- **Neither piece is changed.** The manager's piece still speaks of support and the lawyer's of lawfulness, and each can be read and amended by its own author.
- **A correspondence is used in the direction in which it was stated.** The officer said that lawfulness gives support. Nothing is concluded here from support to lawfulness.
- **Nothing becomes firmer by crossing.** Every statement in both pieces is held sure. The answer is held fairly sure because the correspondence is.
- **The joint is among the grounds.** It appears in the line of reasoning with its author, so a reader can question the correspondence as they would question a rule.

Whether two pieces and their joint can all stand together is a separate question from any one answer. A program asks it of the whole body when it wants to know, and no single question raises it.

---

Previous: [Open questions](05_open_questions.md) | [Contents](../index.md) | Next: [Architectures](07_architectures.md)
