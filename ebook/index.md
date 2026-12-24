# Executable Rules in Plain Language

### A short book on ErgoForge: the idea, what it makes possible and how to build with it

This book is about a way of deciding on rules in a program that takes the place of the **IF-THEN-ELSE** construct. In the classical method a programmer writes each rule into the program as a condition and a branch, and the code returns a decision. If the program must also say which rule the decision came from, what it took for granted or which fact would change it, each of those has to be written separately. Here the **rules are kept as statements**, each written down once with how it holds, what it rests on and how firmly it is held, and the **answers come with their grounds**.

The first idea of the book is that *a rule can stay a statement*. A person who knows a subject says each thing they know in a sentence. They enter it in four named parts: what follows from what, how it holds, where it comes from and how sure they are of it. The library reads the whole back to them as one plain sentence and keeps it as they confirmed it. They write no procedure for any particular question, and the same statements can then be asked several forms of question, among them questions that nobody had in mind when the statements were written.

The second idea is that *an answer comes with its grounds*. It names the statements and the facts it rests on. It says whether it holds always or only in the normal course, how firmly it is held and what it took for granted. Where the facts do not settle a question the answer says so and names the facts that would settle it.

The third idea is that *each person's knowledge stays in their own words*. Two people can each describe their side of a matter, and a third person can say how their terms correspond. A question can then draw on both descriptions while each stays as its author wrote it.

The book has eight short chapters. The first six are about the idea and can be read without any knowledge of the library. The last two are about what is built with it.

## Contents

| | Chapter | Subject |
|---|---|---|
| 1 | [The problem](chapters/01_the_problem.md) | Rules written as code, answers without their reasons and questions that were not planned |
| 2 | [Statements](chapters/02_statements.md) | The parts of a statement, the kinds of relationship and the read-back to its author |
| 3 | [Questions](chapters/03_questions.md) | The six forms of question that one set of statements answers |
| 4 | [Grounds](chapters/04_grounds.md) | The facts and statements an answer rests on, how it holds and what it took for granted |
| 5 | [Open questions](chapters/05_open_questions.md) | Questions that are not settled, the facts that would settle them and an enquiry built on those facts |
| 6 | [Pieces and joints](chapters/06_pieces_and_joints.md) | Two people's knowledge in their own words and a third person's account of how the two correspond |
| 7 | [Architectures](chapters/07_architectures.md) | Policy drafting, case decisions, a specialist's knowledge, two departments, enquiries, language models and audit |
| 8 | [The library](chapters/08_the_library.md) | The parts of the library, a complete example, its limitations and where to read further |

## Reference

The book explains the idea. The reference documents describe the library call by call.

| Document | Contents |
|---|---|
| **[Quickstart](../docs/quickstart.md)** | From installation to a first answer |
| **[Guide](../docs/guide.md)** | Every public call, each with code that runs, and the limits of the library |
| **[Use cases](../docs/use-cases.md)** | The situations in which the library is used |
| **[Examples](../ergoforge/examples)** | Seven complete programs and their output |
