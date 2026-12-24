# 8. The library

The earlier chapters described an idea. This chapter describes the library that implements it: its parts, a complete program, the points at which it stops and where to read further.

## Parts

ErgoForge is a Python library, imported as `ergoforge`. The table lists the classes that a program uses.

| Part | Classes | Purpose |
|---|---|---|
| **Knowledge** | `Piece`, `Joint` | One person's statements about one subject and a third person's correspondences between two pieces |
| **Facts** | `Case` | What is known of one situation, in the things of one piece |
| **Asking** | `Body`, with `IsItSo`, `CouldItBe`, `Why`, `WhatWouldSettle`, `WhatIf` and `WhatCouldAccountFor` | The pieces and joints a question may draw on and the six forms of question |
| **Answers** | `Answer` | The outcome, how it holds and how firmly, in sentences with `say()` and as plain data with `record()` |

Ten kinds of statement are reasoned with: what follows from what, what is enough for what, what is required for what, what is a kind of what, definitions, what goes with what, what brings about what, what cannot both be, exactly one of several and at least one of several. A piece, a case and a joint are each saved as a text file and read back as they were saved.

Amounts and dates are handled through two companion libraries. A piece names an amount and sets a limit on it. The limit is worked out for each case by [certified-maths](https://github.com/pcoz/certified-maths), which decides it or reports that the figures given do not decide it. An amount that an answer is waiting for is reported in the form of [hole-form](https://github.com/pcoz/hole-form) and comes with the question to put to whoever holds the case.

The library contains no language model, and working out an answer sends nothing over a network.

## A complete example

An insurer sends a loss adjuster to every claim over 5,000 pounds and normally to no other. The program routes four claims. The amount of the third is known only as a range, and the amount of the fourth has not been given.

```python
import ergoforge as ef

claims = ef.Piece.begin(about="claims", by="an insurer")
manual = claims.source("the claims manual")
claims.amount("the amount claimed", "pound")
claims.limit("the claim is over 5,000", "{the amount claimed}", ef.OVER, "5000 pound")
claims.state(kind=ef.FOLLOWS_FROM, when="the claim is over 5,000", then="a loss adjuster must visit",
             holds=ef.ALWAYS, on=[manual], held=ef.SURE).confirm()
claims.state(kind=ef.FOLLOWS_FROM, when=ef.Not("the claim is over 5,000"), then=ef.Not("a loss adjuster must visit"),
             holds=ef.NORMALLY, on=[manual], held=ef.SURE).confirm()
claims.confirm(by="the insurer")
desk = ef.Body([claims])


def route(about, value=None, between=None):
    claim = ef.Case.begin(claims, about=about)
    if value or between:
        claim.amount("the amount claimed", value, between, on=[claim.source("the claim form")], held=ef.SURE)
    answer = desk.ask(ef.IsItSo("a loss adjuster must visit"), standing_in=claims, case=claim)
    if answer.outcome == ef.OPEN:
        return "hold, and ask for " + ", ".join(hole["thing"] for hole in answer.missing_amounts())
    return ("visit" if answer.outcome == ef.FOLLOWS else "no visit") + ", " + answer.holds


print(route("claim 1", "6200 pound"))
print(route("claim 2", "4100 pound"))
print(route("claim 3", between=("4000 pound", "6000 pound")))
print(route("claim 4"))
```

It prints:

```text
visit, always
no visit, normally
hold, and ask for the amount claimed
hold, and ask for the amount claimed
```

The function has three branches where a comparison in code has two. The third branch holds the claim and names the amount that would settle it.

## Limitations

The [guide](../../docs/guide.md#limitations) sets out each point at which the library stops and quotes the words the library uses when it reaches that point. The main ones are these.

- **An answer is what the statements hold.** The library reasons only with what it has been told. Whether the statements describe their subject rightly is for the people who know the subject.
- **Questions are objects.** A question given as free text is refused. The library never decides that two different phrases name the same thing and leaves that ruling to the author.
- **Seven kinds of statement are kept and not reasoned with:** what something consists of, more than, less than, what comes before what, what something is like, what is required or allowed and what is not by itself enough. Every answer lists them as not taken into account. A list that an author declares complete is kept in the same way, and whatever the piece does not say is treated as not known.
- **Firmness is never combined.** Two lines of reasoning that are each held fairly sure remain two lines held fairly sure.
- **"What if?" follows statements of what brings about what** and no others. A change that would bear back on something it does not itself produce is not answered.
- **"What could account for it?" is answered within one piece.** It is not answered across a joint.
- **Joints may form a chain.** A question is not reasoned through a loop of joints.
- **A limit on amounts is a sum.** Each amount may be multiplied by a written figure, and one amount is never multiplied by another. Dates are subtracted and give days. A limit in months or years is refused.
- **The read-back of a whole piece looks for statements that point different ways** in sets of up to three and only in pieces that mention at most 14 things.
- **Size.** The library works by search. Pieces of 200 things are answered where each statement joins a few of them. A densely tangled piece may exhaust the steps that one search may take. The outcome is then reported as not reached, which is a different outcome from "does not follow".

## Further reading

The library is installed from a copy of its repository with `pip install .`, and the [README](../../README.md) has a first example that runs.

| Document | Contents |
|---|---|
| **[Quickstart](../../docs/quickstart.md)** | From installation to a first answer |
| **[Guide](../../docs/guide.md)** | Every public call, each with code that runs, and the limits of the library |
| **[Use cases](../../docs/use-cases.md)** | The situations in which the library is used |
| **[Examples](../../ergoforge/examples)** | Seven complete programs and their output |

---

Previous: [Architectures](07_architectures.md) | [Contents](../index.md)
