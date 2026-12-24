# 7. Architectures

Statements that can be questioned can be put to work at several points in an organisation. This chapter describes seven arrangements. In each of them the people who know a subject state it, and the people and programs that need answers put questions to what was stated.

![ErgoForge stands between the people who state what they know and the people and programs that need answers](../../docs/images/architecture.svg)

## Policy drafting

An error in the wording of a policy is usually found when a case arrives that the wording decides in a way nobody intended. A reviewer who reads a draft has to imagine such cases, and an interaction between two clauses is noticed only by somebody who happens to hold both in mind.

An author who writes the policy as statements is shown, as each one is taken down, what it means and what it leaves open. A rule that says a signature is required is read back as one that does not make the signature sufficient. When the draft is complete the whole of it is read back, and the read-back names the statements that can point different ways and says which will prevail. The author sees these interactions while the policy can still be changed.

## Case decisions

Staff apply a policy to individual cases: whether a claim is covered, whether a deduction can be supported, whether an applicant is eligible. The decision can be programmed. The explanation is usually written afterwards by the member of staff, from their own reading of the policy.

A case system that holds the policy as statements builds a case from the fields of its record and asks its question. It shows the handler the outcome with its lines of reasoning and stores the answer's record beside the decision. Where the answer is open, the facts that would settle it become the handler's next tasks. When a new fact arrives the system learns it and is told which earlier conclusions have been withdrawn.

When the policy changes, its owner changes the statement, reads it back and confirms it. The case system is not altered.

## A specialist's knowledge

A specialist who is about to leave, or whose time is taken up with colleagues' questions, holds knowledge that others need. An interview by somebody else commonly produces either a document that cannot be questioned or a program that the specialist cannot read.

Written as statements, the knowledge stays in sentences that the specialist reads and confirms one at a time. Each sentence keeps its source and how firmly it is held, so a colleague who asks later is told whether an answer rests on the maker's manual or on one person's experience. A remark that fits none of the kinds of statement is kept in the specialist's own words, and every later answer lists it as not taken into account. The piece is stored as a text file that a person can read.

## Two departments

A question about a payment may depend on what purchasing knows about the order and on what finance knows about the invoice. Each department has its own terms, and a shared model would need both to agree on one vocabulary and to maintain it together.

With a piece for each department and a joint between them, each department keeps its own terms and its own rules. A named person writes the correspondences, each with a reason and a firmness. A question asked in finance draws on purchasing through the joint, and the answer shows which department and which correspondence each step came from. Pieces can also be joined in a chain. A question in the first then draws on the third through the second.

## Enquiries

An application form, a triage script or an intake interview asks a series of questions, and the question that comes next depends on the replies so far. A developer writes that branching by hand and rewrites it when the policy behind the form changes.

The loop of the fifth chapter takes the place of the branching. At each step the program asks the statements whether the matter is settled, and while it is open the program puts to the person one of the facts that would settle it. The order of the questions is worked out for each person from the statements and the replies so far. A reply of "I do not know" is accepted, and the enquiry goes on with the other facts. At the end the person receives the outcome with its grounds or, where the matter is still open, the fact it turns on.

## Language models

A language model can turn a document into candidate rules and a person's request into a question. Its output cannot be relied on as it stands. The library contains no model and can be placed behind one. The model then proposes, and the library works out the answers.

1. **The model drafts statements.** It reads a policy document or a specialist's notes and proposes statements. Each draft is taken down like any other statement. A draft that lacks a part is refused. The rest are read back to a named person with what they mean and what they leave open, and a statement is used only after that person has confirmed it.
2. **The model turns a request into a question.** It chooses one of the six forms and a thing of the piece. A phrase that is not a thing of the piece is refused, and the answer repeats the question in words so that the user can see what was asked.
3. **The library works out the answer.** The outcome, its grounds and what would settle an open question come from the confirmed statements and the facts of the case. The model may put them into the user's language, and the record of the answer remains the authority for what was concluded.

A person's judgement is needed where a statement is confirmed and where the user checks that the question asked was the one intended.

## Audit

A decision may be examined months after it was made. The usual materials are notes, emails and the memory of whoever decided.

The record of an answer is plain data that can be stored with the decision. It names the question, the outcome, the facts and statements used with their sources, what was taken for granted and which pieces were examined. The pieces and cases are text files. An auditor can therefore see what the rules concluded, what they left open and where a person decided. The same question can be put again to the stored piece and case.

---

Previous: [Pieces and joints](06_pieces_and_joints.md) | [Contents](../index.md) | Next: [The library](08_the_library.md)
