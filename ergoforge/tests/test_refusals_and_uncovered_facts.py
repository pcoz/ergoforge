# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""A refusal names the arguments still to be given,
a phrase that is not a thing of the piece is refused with where to find the things, and a case marks the facts no
thing of its piece covers."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

import ergoforge as ef                                   # noqa: E402


def lending():
    p = ef.Piece.begin(about="lending", by="a librarian")
    rules = p.source("the lending rules")
    p.state(kind=ef.FOLLOWS_FROM, when="the member has an overdue item", then=ef.Not("the member may borrow"),
            holds=ef.ALWAYS, on=[rules], held=ef.SURE).confirm()
    return p, rules


class Arguments(unittest.TestCase):
    """A refusal names the arguments still to be given."""

    def refused(self, **kw):
        p, rules = lending()
        kw.setdefault("on", [rules])
        with self.assertRaises(ef.Incomplete) as cm:
            p.state(**kw)
        return cm.exception

    def test_then(self):
        e = self.refused(kind=ef.FOLLOWS_FROM, when="the member is staff", holds=ef.ALWAYS, held=ef.SURE)
        self.assertEqual(e.arguments, ("then",))
        self.assertEqual(e.sentence, "This cannot be taken down yet. Still to be said: what is said of it (its second "
                                     "part).")
        self.assertEqual(str(e), e.sentence + "  In a call: then=.")

    def test_that_and_this(self):
        e = self.refused(kind=ef.CANNOT_BOTH, this="the member is staff", holds=ef.ALWAYS, held=ef.SURE)
        self.assertEqual(e.arguments, ("that",))
        e = self.refused(kind=ef.CANNOT_BOTH, holds=ef.ALWAYS, held=ef.SURE)
        self.assertEqual(e.arguments, ("this", "that"))
        e = self.refused(kind=ef.SUFFICIENT_FOR, holds=ef.ALWAYS, held=ef.SURE)
        self.assertEqual(e.arguments, ("when", "then"))

    def test_source_and_firmness(self):
        p, _ = lending()
        with self.assertRaises(ef.Incomplete) as cm:
            p.state(kind=ef.FOLLOWS_FROM, when="the member is staff", then="the member may borrow", holds=ef.ALWAYS)
        self.assertEqual(cm.exception.arguments, ("on", "held"))
        self.assertTrue(str(cm.exception).endswith("  In a call: on=, held=."))

    def test_every_part(self):
        p, _ = lending()
        with self.assertRaises(ef.Incomplete) as cm:
            p.state()
        self.assertEqual(cm.exception.arguments, ("kind", "holds", "on", "held"))
        with self.assertRaises(ef.Incomplete) as cm:
            p.state(kind=ef.ONE_OF, among=["the member is staff"], holds=ef.ALWAYS, on=[p.source("x")], held=ef.SURE)
        self.assertEqual(cm.exception.arguments, ("among",))

    def test_a_fact_an_amount_and_a_correspondence(self):
        p, _ = lending()
        p.amount("the fines owed", "pound")
        p.confirm(by="the librarian")
        c = ef.Case.begin(p, about="member 12")
        with self.assertRaises(ef.Incomplete) as cm:
            c.given("the member has an overdue item")
        self.assertEqual(cm.exception.arguments, ("on", "held"))
        with self.assertRaises(ef.Incomplete) as cm:
            c.amount("the fines owed", "5 pound", on=[c.source("the desk")])
        self.assertEqual(cm.exception.arguments, ("held",))
        q, _ = lending()
        q.confirm(by="another librarian")
        with self.assertRaises(ef.Incomplete) as cm:
            ef.Joint.begin(p, q, by="a third").correspond(a="the member may borrow", b="the member may borrow")
        self.assertEqual(cm.exception.arguments, ("how", "why", "held", "carries"))

    def test_a_refusal_with_no_arguments_prints_as_its_sentence(self):
        e = ef.Incomplete("Give one figure, or a range with between=(low, high).")
        self.assertEqual((str(e), e.arguments), ("Give one figure, or a range with between=(low, high).", ()))


class Things(unittest.TestCase):
    """A phrase that names no thing of the piece is refused, with where to find the things."""

    def test_a_question_and_a_statement(self):
        p, rules = lending()
        p.confirm(by="the librarian")
        with self.assertRaises(KeyError) as cm:
            ef.Body([p]).ask(ef.IsItSo("the memer may borrow"), standing_in=p)
        self.assertEqual(str(cm.exception), "'the memer may borrow' is not a thing of this piece. A question is put "
                                            "in the piece's own notions. Piece.things lists the things of the piece.")
        self.assertIn("the member may borrow", [t.phrase for t in p.things])
        draft, _ = lending()
        with self.assertRaises(KeyError) as cm:
            draft.say_not("the memer may borrow", "the member may not borrow")
        self.assertTrue(str(cm.exception).endswith("is not a thing of this piece. Piece.things lists the things of "
                                                   "the piece."))


class Covered(unittest.TestCase):
    """The facts of a case that no thing of its piece covers are marked."""

    def test_marked_listed_and_kept_when_saved(self):
        p, _ = lending()
        p.confirm(by="the librarian")
        c = ef.Case.begin(p, about="member 12")
        desk = c.source("the desk")
        self.assertEqual(c.not_covered(), [])
        a = c.given("the member has an overdue item", on=[desk], held=ef.SURE)
        b = c.given("the member has an overdue itme", on=[desk], held=ef.SURE)
        d = c.given(ef.Not("the member is a visitor"), on=[desk], held=ef.FAIRLY_SURE)
        self.assertEqual((a.covered, b.covered, d.covered), (True, False, False))
        self.assertEqual(c.not_covered(), ["the member has an overdue itme", "not: the member is a visitor"])
        self.assertEqual(c.copy().not_covered(), c.not_covered())
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "case.txt")
            c.save(path)
            self.assertEqual(ef.Case.read(path, p).not_covered(), c.not_covered())
        answer = ef.Body([p]).ask(ef.IsItSo("the member may borrow"), standing_in=p, case=c)
        self.assertEqual(answer.outcome, ef.DENIAL_FOLLOWS)
        self.assertTrue(any("the member has an overdue itme" in f for f in answer.record()["findings"]))


class OldHeadings(unittest.TestCase):
    """Only the library's own headings of an earlier form are read."""

    def test_only_the_library_s_own_headings_are_read(self):
        p, _ = lending()
        p.confirm(by="the librarian")
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "piece.txt")
            p.save(path)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            head = text.split("\n", 1)[0]
            self.assertEqual(head, "ergoforge piece, stored form 3")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text.replace(head, "ergoforge piece, stored form 1", 1))
            # an earlier form under the library's name is read only when asked for
            with self.assertRaises(ef.EarlierForm):
                ef.Piece.read(path)
            self.assertEqual(ef.Piece.read(path, earlier=True).say(), p.say())
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text.replace(head, head.replace("ergoforge", "another"), 1))
            with self.assertRaises(ValueError) as cm:
                ef.Piece.read(path)
            self.assertEqual(str(cm.exception), "Not a stored piece.")


if __name__ == "__main__":
    unittest.main()
