<!-- Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE. -->
# Changelog

The version follows semantic versioning (semver.org), in the form of PEP 440. The public names it speaks of are listed in `docs/guide.md` under "Public names". A change that breaks a public name needs a new major version, a new public name a new minor version, and a fix a new patch version.

## 1.0.2

The documents say to install ErgoForge from the package index, with `pip install ergoforge`. They described only installing from a copy of the repository. The one-line summary shown on the index is rewritten. The library is the same as in 1.0.1.

## 1.0.1

The first release on the package index. Version 1.0.0 was not uploaded, because one test failed on Python 3.10, 3.11 and 3.12, and the suite has to pass on every supported version before an upload.

The test checks that the sheet on a piece loads no module that can open a connection. On Python 3.12 and earlier the standard library loads `urllib.parse` when it handles file paths. That module only takes addresses apart, but the test counted it. The test now names the modules that can open a connection.

`hole-form` is required at release 1.7 in place of 1.6.1. No answer, stored file or public name changes.

## 1.0.0

The first release. It includes amounts worked out from other amounts (`Piece.define`, `Definition`): a limit written once on a total applies whether a case gives the total or its parts. A definition holds together with every amount a case gives, whether or not the case also gives the amount it defines: a total given as a range is narrowed by its parts, a missing part is worked back from the total and the other parts, and amounts that cannot hold with their definitions make the case wanting, whatever is asked. Every smallest set of amounts and definitions that cannot stand together is named, whether or not the piece has a thing, and `clashes_complete` is true only where every such set has been given.

`Body.audit()` judges each piece with its case, each joint with its two pieces, and as a whole each group of three or more joined pieces and each pair of pieces joined by more than one joint, saying of each group that it can stand, that it cannot with the sets at fault, or that it was not examined as a whole and why.

A confirmed piece cannot be altered, nor can its statements and definitions; `Piece.amend` gives a copy to change. A piece has an identifier, which it keeps through saving, reading and amending, and once confirmed a revision, which is a digest of its content (`Piece.identifier`, `Piece.revision`). A case and a joint belong to the piece they were made for and are refused by any other with `NotItsPiece`; `Case.carried_to` carries a case to an amended piece and says what could not be carried. Stored files hold the identifier and revision. A file in a form from before this release is refused with `EarlierForm`, which names the call that reads it. A stored piece whose contents were changed after it was confirmed is refused, and the refusal says so. An answer keeps the case as it stood when the question was asked, and its own copy of the question; the sources and facts of a case, a question and a body cannot be altered once made. The record of an answer gives the identifier and revision of each piece it names, and each statement or fact in it carries the identifier and revision of its own piece, so that pieces of the same name are told apart.

The local page answers only requests that name its own address, takes a form only from its own origin and with a secret made when it starts, and refuses an oversized or stalled request.

A "what if" question is answered in the changed world: the case has to stand first; a change is carried only along statements of what brings about what; every other statement holds as before unless it mentions the changed thing; a change that makes a world which cannot stand is reported as such, with the sets at fault found under the same bound as every other search for clashes; and a change that would reach a limit on amounts is not reached, whether or not the case gives the amounts.

The folder `use-cases` holds uses worked through with instructions and code. Its first, `with-a-language-model`, joins ErgoForge to a language model served on the same machine: the model lists the facts a conversation stated and puts the answer in a sentence, and ErgoForge decides the answer. Its own account is what is shown, every outcome is told apart, and a malformed list of facts is refused. Its second, `against-elision`, is for code written with a coding model, which can drop a rule in a rewrite without anything showing: seven methods of design, with code that runs, by which a lost rule leaves a question open or changes what an answer rests on, an exception stated twice survives the loss of either statement, and a classical function is checked against the statements.
