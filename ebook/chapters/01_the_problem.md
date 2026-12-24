# 1. The problem

This chapter describes the difficulty that the library addresses. It arises wherever a program applies an organisation's rules to people's cases.

## Rules written as code

A letting agency decides at the end of each tenancy whether money can be kept back from the tenant's deposit. Its inventory guide has rules for this, and two of them concern carpets:

- a carpet that is worn after a long tenancy is normally fair wear and tear, unless it was already near the end of its life;
- no deduction can be made for fair wear and tear.

The usual way to put such rules into a program is a few lines of `if` and `else`:

```python
def deduction_supported(flat):
    if flat.get("worn after a long tenancy") and not flat.get("near the end of its life"):
        return False        # fair wear and tear
    return bool(flat.get("damaged"))


print(deduction_supported({"worn after a long tenancy": True, "near the end of its life": False}))
print(deduction_supported({"worn after a long tenancy": True}))
```

It prints:

```text
False
False
```

The report on the first flat says that the carpet was not near the end of its life. The report on the second flat says nothing about the carpet's age. The function returns the same result for both.

## Answers without their reasons

A clerk who receives `False` from the function has to tell a landlord that nothing can be kept back for the carpet. The landlord will ask why. A colleague who had reached the same decision by reading the guide could say several things that the result of the function leaves out:

- **which rules the decision came from** and where they are written;
- **whether it holds always or only in the normal course.** The rule about worn carpets has an exception, and a decision that uses it is no stronger than the rule;
- **what was taken for granted.** For the second flat the function read a missing age as "not near the end of its life";
- **which fact would change it**, such as a report that the carpet had been laid twelve years earlier.

The programmer who wrote the function knew all of this. It went into the order of the tests, the comment and the choice to read a missing value as "no", and the program that calls the function has no access to any of it.

## Questions that were not planned

The function answers the question whether a deduction can be supported on the facts supplied. The same two rules bear on other questions that the agency's staff ask in the ordinary course of their work:

- which facts are worth finding out about a flat of which nothing is yet known;
- whether a deduction could be supported at all for a carpet that is worn after a long tenancy;
- which earlier conclusions about a flat still stand after an inspector has reported that its carpet was near the end of its life.

Each of these needs a further function. A programmer reads the rules again and works out how they answer that form of question. When a rule changes, every function that holds a part of it has to be found and changed.

## The approach of this book

The agency's rules began as sentences, in its inventory guide and in what its staff tell one another. Each sentence holds more than the code kept: a qualification such as "normally", an exception, a source and the confidence of the person who stated it.

The approach described in this book keeps the rules in that form. Each rule is written down as a statement with those parts. The facts of a case are given separately. A program then puts questions to the two together, and every answer is worked out from the statements and comes with the statements and facts it used.

The rules in the examples of this book are invented for illustration and state no real law, policy or contract. The next chapter describes what a statement holds.

---

[Contents](../index.md) | Next: [Statements](02_statements.md)
