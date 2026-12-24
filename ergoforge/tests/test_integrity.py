# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Confirmed knowledge cannot change, an answer keeps
what it rested on, a piece keeps its identity through saving, and a case is refused against any piece but its own."""
import copy
import os
import tempfile
import unittest

import ergoforge as ef
from ergoforge import stored


def as_form_2(text):
    """A file of form 3 written as form 2 was: no identifier, no revision, no wording, no piece's sources."""
    drop = ("identifier: ", "revision: ", "piece identifier: ", "piece revision: ", "piece a identifier: ",
            "piece a revision: ", "piece b identifier: ", "piece b revision: ", "piece source ", "  wording: ")
    lines = [l for l in text.split("\n") if not l.startswith(drop)]
    lines[0] = lines[0].replace("stored form 3", "stored form 2")
    return "\n".join(lines)


def piece(about="orders", by="a clerk"):
    p = ef.Piece.begin(about=about, by=by)
    s = p.source("the order rules")
    p.state(kind=ef.FOLLOWS_FROM, when="the order is paid", then="the order is sent", holds=ef.ALWAYS, on=[s],
            held=ef.SURE).confirm()
    p.confirm(by=by)
    return p


def case(p):
    c = ef.Case.begin(p, about="order 7")
    c.given("the order is paid", on=[c.source("the till roll")], held=ef.SURE)
    return c


def parcels(when):
    p = ef.Piece.begin(about="parcels", by="a clerk")
    s = p.source("the parcel rules")
    p.state(kind=ef.FOLLOWS_FROM, when="The package has arrived safely %s." % when, then="the order is complete",
            holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    p.confirm(by="a clerk")
    return p


class ConfirmedCannotChange(unittest.TestCase):
    """A confirmed piece cannot be changed."""

    def test_a_direct_change_is_refused_and_nothing_moves(self):
        p = piece()
        c = case(p)
        body = ef.Body([p])
        a = body.ask(ef.IsItSo("the order is sent"), standing_in=p, case=c)
        self.assertEqual((a.outcome, a.holds), (ef.FOLLOWS, ef.ALWAYS))
        before, said = a.record(), a.say()
        revision = p.revision
        st = p.statements[0]
        for name, value in (("holds", ef.POSSIBLY), ("held", ef.UNSURE), ("kind", ef.GOES_WITH), ("this", ()),
                            ("confirmed", False)):
            with self.assertRaises(ef.Confirmed) as cm:
                setattr(st, name, value)
            self.assertIn("Piece.amend", str(cm.exception))
        with self.assertRaises(ef.Confirmed):
            del st.holds
        with self.assertRaises(ef.Confirmed):
            p.confirmed_by = None
        with self.assertRaises(ef.Confirmed):
            p.about = "something else"
        with self.assertRaises(ef.Confirmed):
            p.statements = ()
        with self.assertRaises(ef.Confirmed):
            p.things[0].phrase = "the order is unpaid"
        with self.assertRaises(ef.Confirmed):
            p.sources[0].phrase = "hearsay"
        for name in ("statements", "things", "sources", "definitions", "amounts"):
            self.assertIsInstance(getattr(p, name), tuple, name)
        with self.assertRaises(AttributeError):
            p.statements.append(st)
        with self.assertRaises(AttributeError):
            p.things[0].also.append("x")
        self.assertTrue(p.confirmed)
        self.assertEqual(p.revision, revision)
        self.assertEqual(st.holds, ef.ALWAYS)
        again = body.ask(ef.IsItSo("the order is sent"), standing_in=p, case=c)
        self.assertEqual((again.outcome, again.holds), (ef.FOLLOWS, ef.ALWAYS))
        self.assertEqual(a.record(), before)
        self.assertEqual(a.say(), said)

    def test_a_draft_is_changed_through_its_methods_and_its_collections_are_tuples(self):
        p = ef.Piece.begin(about="orders", by="a clerk")
        s = p.source("the order rules")
        st = p.state(kind=ef.FOLLOWS_FROM, when="a", then="b", holds=ef.NORMALLY, on=[s], held=ef.SURE)
        self.assertIsInstance(p.statements, tuple)
        st.revise(holds=ef.ALWAYS)
        self.assertEqual(st.holds, ef.ALWAYS)
        st.confirm()
        self.assertIsNone(p.revision)
        p.confirm(by="a clerk")
        self.assertIsNotNone(p.revision)

    def test_amend_is_the_one_way_and_keeps_the_identifier(self):
        p = piece()
        q = p.amend(p.statements[0], holds=ef.NORMALLY)
        self.assertEqual(q.identifier, p.identifier)
        self.assertIsNone(q.revision)
        self.assertFalse(q.confirmed)
        self.assertNotEqual(q, p)
        q.statements[0].confirm()
        q.confirm(by="a clerk")
        self.assertNotEqual(q.revision, p.revision)
        self.assertNotEqual(q, p)
        self.assertEqual(p.statements[0].holds, ef.ALWAYS)

    def test_a_confirmed_joint_is_sealed(self):
        a, b = piece("orders", "a clerk"), piece("dispatch", "a packer")
        j = ef.Joint.begin(a, b, by="an auditor")
        j.correspond(a="the order is sent", b="the order is paid", how=ef.A_GIVES_B, why="w", held=ef.SURE,
                     carries=[ef.WHAT_FOLLOWS])
        j.confirm(by="the auditor")
        with self.assertRaises(ef.Confirmed):
            j.correspondences[0].how = ef.NOT_BOTH
        with self.assertRaises(ef.Confirmed):
            j.confirmed_by = None
        self.assertIsInstance(j.correspondences, tuple)

    def test_an_answer_keeps_the_case_as_it_was(self):
        p = ef.Piece.begin(about="orders", by="a clerk")
        s = p.source("the order rules")
        p.state(kind=ef.FOLLOWS_FROM, when="the order is paid", then="the order is sent", holds=ef.NORMALLY,
                except_when="the order is held", if_unknown=ef.TAKE_AS_NOT, on=[s], held=ef.SURE).confirm()
        p.confirm(by="a clerk")
        c = case(p)
        a = ef.Body([p]).ask(ef.IsItSo("the order is sent"), standing_in=p, case=c)
        before, said = a.record(), a.say()
        c.given("the order is held", on=["the till roll"], held=ef.SURE)
        self.assertEqual(a.record(), before)
        self.assertEqual(a.say(), said)
        b = ef.Body([p]).ask(ef.IsItSo("the order is sent"), standing_in=p, case=c)
        self.assertEqual(b.outcome, ef.OPEN)

    def test_the_facts_of_a_case_are_sealed(self):
        p = piece()
        c = case(p)
        with self.assertRaises(ef.Confirmed):
            c.particulars[0].lit = c.particulars[0].lit._replace(pos=False)
        with self.assertRaises(AttributeError):
            c.piece = piece()


class IdentityKept(unittest.TestCase):
    """A piece keeps its identity through saving and reading."""

    def test_a_piece_read_back_is_the_same_piece_and_takes_the_original_case(self):
        p = piece()
        c = case(p)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "orders.piece")
            p.save(path)
            q = ef.Piece.read(path)
        self.assertIsNot(q, p)
        self.assertEqual(q, p)
        self.assertEqual(hash(q), hash(p))
        self.assertEqual((q.identifier, q.revision), (p.identifier, p.revision))
        self.assertEqual(len({p, q}), 1)
        a = ef.Body([p]).ask(ef.IsItSo("the order is sent"), standing_in=p, case=c)
        b = ef.Body([q]).ask(ef.IsItSo("the order is sent"), standing_in=q, case=c)
        self.assertEqual((b.outcome, b.holds), (ef.FOLLOWS, ef.ALWAYS))
        self.assertEqual(b.record(), a.record())

    def test_two_pieces_begun_alike_are_two_pieces(self):
        p, q = piece(), piece()
        self.assertNotEqual(p.identifier, q.identifier)
        self.assertNotEqual(p, q)
        c = case(p)
        with self.assertRaises(ef.NotItsPiece) as cm:
            ef.Body([q]).ask(ef.IsItSo("the order is sent"), standing_in=q, case=c)
        words = str(cm.exception)
        self.assertIn('"order 7"', words)
        self.assertIn('"orders"', words)
        self.assertIn(p.revision, words)

    def test_a_copy_is_equal_and_a_draft_equal_only_in_content(self):
        p = piece()
        self.assertEqual(copy.deepcopy(p), p)
        d = ef.Piece.begin(about="x", by="y")
        e = copy.deepcopy(d)
        self.assertEqual(d, e)
        d.source("a source")
        self.assertNotEqual(d, e)
        self.assertEqual(hash(d), hash(e))

    def test_every_place_a_case_meets_a_piece_refuses_another(self):
        p, q = piece(), piece()
        c = case(p)
        for call in (lambda: q.check(c), lambda: q.say(c), lambda: q.learn("the order is paid", on=["x"],
                                                                         held=ef.SURE, case=c),
                     lambda: ef.Body([q]).audit([c]), lambda: ef.Body([p, q]).ask(
                         ef.IsItSo("the order is sent"), standing_in=p, case=[c, copy.copy(c)])):
            with self.assertRaises(ef.NotItsPiece):
                call()


class CaseBoundToItsPiece(unittest.TestCase):
    """A stored case belongs to its piece."""

    def test_a_stored_case_is_refused_against_another_piece(self):
        p1, p2 = parcels("yesterday"), parcels("tomorrow")
        self.assertEqual(p1.things[0].handle, p2.things[0].handle)
        c = ef.Case.begin(p1, about="parcel 9")
        c.given("The package has arrived safely yesterday.", on=[c.source("the receipt")], held=ef.SURE)
        text = stored.write_case(c)
        with self.assertRaises(ef.NotItsPiece) as cm:
            stored.read_case(text, p2)
        self.assertIn('"parcel 9"', str(cm.exception))
        self.assertEqual(stored.read_case(text, p1).to_data(), c.to_data())

    def test_a_case_of_another_revision_is_refused_and_carried_by_name(self):
        p = piece()
        q = p.amend(p.statements[0], holds=ef.NORMALLY)
        q.statements[0].confirm()
        q.confirm(by="a clerk")
        c = case(p)
        c.given("the parcel is lost", on=["the till roll"], held=ef.UNSURE)
        text = stored.write_case(c)
        with self.assertRaises(ef.NotItsPiece) as cm:
            stored.read_case(text, q)
        self.assertIn("Case.carried_to", str(cm.exception))
        moved, left = c.carried_to(q)
        self.assertEqual(left, [])
        self.assertIs(moved.piece, q)
        self.assertEqual(moved.say(), c.say())
        self.assertEqual(ef.Body([q]).ask(ef.IsItSo("the order is sent"), standing_in=q, case=moved).outcome,
                         ef.FOLLOWS)
        moved2, left2 = stored.read_case_carried(text, q)
        self.assertEqual(moved2.to_data(), moved.to_data())
        self.assertEqual(left2, [])

    def test_a_fact_whose_thing_is_worded_otherwise_is_left_and_named(self):
        p1, p2 = parcels("yesterday"), parcels("tomorrow")
        c = ef.Case.begin(p1, about="parcel 9")
        c.given("The package has arrived safely yesterday.", on=[c.source("the receipt")], held=ef.SURE)
        c.given(ef.Not("the order is complete"), on=["the receipt"], held=ef.FAIRLY_SURE)
        moved, left = c.carried_to(p2)
        self.assertEqual(left, ["The package has arrived safely yesterday."])
        self.assertEqual(len(moved.particulars), 1)
        self.assertEqual(moved.particulars[0].lit, ef.model.Lit(p2.find("the order is complete").handle, True, False))

    def test_earlier_forms_are_refused_with_the_way_across(self):
        p = piece()
        c = case(p)
        b = piece("dispatch", "a packer")
        j = ef.Joint.begin(p, b, by="an auditor")
        j.correspond(a="the order is sent", b="the order is paid", how=ef.A_GIVES_B, why="w", held=ef.SURE,
                     carries=[ef.WHAT_FOLLOWS])
        j.confirm(by="the auditor")
        with tempfile.TemporaryDirectory() as folder:
            for kind, obj, read in (
                    ("piece", p, lambda path, **k: ef.Piece.read(path, **k)),
                    ("case", c, lambda path, **k: ef.Case.read(path, p, **k)),
                    ("joint", j, lambda path, **k: ef.Joint.read(path, p, b, **k))):
                path = os.path.join(folder, kind)
                obj.save(path)
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                old = as_form_2(text)
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(old)
                with self.assertRaises(ef.EarlierForm) as cm:
                    read(path)
                self.assertIn("earlier=True", str(cm.exception))
                back = read(path, earlier=True)
                if kind == "piece":
                    self.assertNotEqual(back.identifier, p.identifier)
                    self.assertEqual({k: v for k, v in back.to_data().items()}, p.to_data())
                    self.assertTrue(back.confirmed)
                else:
                    self.assertEqual(back.to_data(), obj.to_data())

    def test_a_piece_file_changed_by_hand_is_refused(self):
        p = piece()
        text = stored.write_piece(p).replace("holds: always", "holds: possibly")
        with self.assertRaises(ValueError) as cm:
            stored.read_piece(text)
        self.assertIn("changed since it was confirmed", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
