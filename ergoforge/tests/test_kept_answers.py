# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An answer keeps its own copy of everything its record
and its sentences say; whether a thing is worked out from amounts is read from the piece; the record names the
identifier and revision of each piece."""
import os
import tempfile
import unittest

import ergoforge as ef


def approvals():
    """An order approved because it is paid."""
    p = ef.Piece.begin(about="approvals", by="the author")
    s = p.source("a note")
    p.thing("the order is paid")
    p.thing("the order is approved")
    p.state(kind=ef.FOLLOWS_FROM, when=["the order is paid"], then="the order is approved", holds=ef.NORMALLY,
            on=[s], held=ef.SURE).confirm()
    p.confirm(by="the author")
    return p


def paid_case(p, wording="receipt"):
    case = ef.Case.begin(p, about="order 7")
    source = case.source(wording)
    case.given("the order is paid", on=[source], held=ef.SURE)
    return case, source


def motor():
    """A motor: a temperature over 50 degrees is high, and switching the motor on always makes it high."""
    m = ef.Piece.begin(about="a motor", by="the author")
    manual = m.source("the manual")
    m.amount("the temperature", "degree")
    m.thing("the motor is switched on")
    m.limit("the temperature is high", "{the temperature}", ef.OVER, "50 degree")
    m.state(kind=ef.BRINGS_ABOUT, when=["the motor is switched on"], then="the temperature is high", holds=ef.ALWAYS,
            on=[manual], held=ef.SURE).confirm()
    m.state(kind=ef.BRINGS_ABOUT, when=["the fan is switched on"], then="the air moves", holds=ef.ALWAYS,
            on=[manual], held=ef.SURE).confirm()
    m.confirm(by="the author")
    return m


def kept(answer):
    return answer.record(), answer.say()


class SourcesOfACase(unittest.TestCase):
    """The source of a case cannot be changed, and the answer is as it was."""

    def test_the_wording_of_a_source(self):
        p = approvals()
        case, source = paid_case(p)
        answer = ef.Body([p]).ask(ef.IsItSo("the order is approved"), standing_in=p, case=case)
        before = kept(answer)
        self.assertIn("receipt", before[1])
        with self.assertRaises(ef.Confirmed):
            source.phrase = "not a receipt"
        with self.assertRaises(ef.Confirmed):
            source.key = "c9"
        with self.assertRaises(ef.Confirmed):
            del source.phrase
        self.assertEqual(source.phrase, "receipt")
        self.assertEqual(kept(answer), before)

    def test_the_source_a_case_was_made_with(self):
        p = approvals()
        case, source = paid_case(p)
        answer = ef.Body([p]).ask(ef.Why("the order is approved", so=True), standing_in=p, case=case)
        before = kept(answer)
        with self.assertRaises(ef.Confirmed):
            case.sources[0].phrase = "not a receipt"
        self.assertEqual(kept(answer), before)

    def test_sources_sealed_however_the_case_is_made(self):
        p = approvals()
        case, _ = paid_case(p)
        copied = case.copy()
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "order.txt")
        case.save(path)
        read = ef.Case.read(path, p)
        carried, left = case.carried_to(p)
        self.assertEqual(left, [])
        for c in (case, copied, read, carried):
            for s in c.sources:
                with self.assertRaises(ef.Confirmed):
                    s.phrase = "another"

    def test_the_case_is_still_added_to(self):
        """Sealing its sources leaves a case open to new sources and facts, through its own calls."""
        p = approvals()
        case, source = paid_case(p)
        answer = ef.Body([p]).ask(ef.IsItSo("the order is approved"), standing_in=p, case=case)
        before = kept(answer)
        second = case.source("the bank statement")
        self.assertIsNot(second, source)
        self.assertIs(case.source("receipt"), source)
        case.about = "order 8"
        case.sources = ()
        self.assertEqual(kept(answer), before)


class TheQuestion(unittest.TestCase):
    """A question cannot be changed once made, and the answer keeps its own copy of it."""

    def test_a_question_changed_after_the_answer(self):
        p = approvals()
        case, _ = paid_case(p)
        question = ef.Why("the order is approved", so=True)
        answer = ef.Body([p]).ask(question, standing_in=p, case=case)
        before = kept(answer)
        with self.assertRaises(ef.Confirmed):
            question.so = False
        with self.assertRaises(ef.Confirmed):
            question.target = "the order is paid"
        self.assertTrue(question.so)
        self.assertEqual(kept(answer), before)

    def test_every_form_is_sealed_and_copied(self):
        p = motor()
        body = ef.Body([p])
        questions = [ef.IsItSo("the air moves"), ef.CouldItBe("the air moves"), ef.Why("the air moves", so=False),
                     ef.WhatWouldSettle("the air moves"), ef.WhatIf("the fan is switched on", about="the air moves"),
                     ef.WhatCouldAccountFor("the air moves")]
        for q in questions:
            with self.subTest(form=q.form):
                answer = body.ask(q, standing_in=p)
                self.assertIsNot(answer.question, q)
                self.assertEqual(type(answer.question), type(q))
                for name in [k for k in vars(q) if not k.startswith("_")]:
                    with self.assertRaises(ef.Confirmed):
                        setattr(q, name, "the motor is switched on")
                    with self.assertRaises(ef.Confirmed):
                        setattr(answer.question, name, "the motor is switched on")

    def test_a_target_object_changed_afterwards(self):
        """The answer's copy is deep: a Not or Is object given as the target is copied too."""
        p = approvals()
        case, _ = paid_case(p)
        target = ef.Not("the order is approved")
        answer = ef.Body([p]).ask(ef.IsItSo(target), standing_in=p, case=case)
        before = kept(answer)
        target.x = "the order is paid"
        self.assertEqual(kept(answer), before)
        self.assertEqual(answer.question.target.x, "the order is approved")

    def test_an_answer_can_be_asked_again(self):
        """The answer's copy of the question can itself be asked, and gives the same answer."""
        p = approvals()
        case, _ = paid_case(p)
        body = ef.Body([p])
        answer = body.ask(ef.Why("the order is approved", so=False), standing_in=p, case=case)
        again = body.ask(answer.question, standing_in=p, case=case)
        self.assertEqual(again.record()["sentences"], answer.record()["sentences"])


class TheBody(unittest.TestCase):
    """A body cannot be changed once made, and what the record says of it is as it stood when the question was
    asked."""

    def test_the_body_changed_afterwards(self):
        a, b, j = joined()
        draft = ef.Piece.begin(about="a draft", by="the author")
        pieces, joints = [a, b, draft], [j]
        body = ef.Body(pieces, joints)
        case, _ = paid_case(a)
        cases = [case]
        answers = [(body.ask(ef.IsItSo("the order is approved"), standing_in=a, case=cases, across=across), across)
                   for across in (False, True)]
        before = [kept(x) for x, _ in answers]
        with self.assertRaises(ef.Confirmed):
            body.joints = ()
        with self.assertRaises(ef.Confirmed):
            body.pieces = (a,)
        with self.assertRaises(ef.Confirmed):
            body._ends = ()
        draft.about = "something else"
        draft.source("a source")
        pieces.clear()
        joints.clear()
        cases.clear()
        self.assertEqual([kept(x) for x, _ in answers], before)
        self.assertEqual(len(body.joints), 1)

    def test_every_form_across_a_joint(self):
        a, b, j = joined()
        body = ef.Body([a, b], [j])
        case, _ = paid_case(a)
        questions = [ef.IsItSo("the order is approved"), ef.CouldItBe("the order is approved"),
                     ef.Why("the order is approved", so=True), ef.WhatWouldSettle("the order is approved"),
                     ef.WhatIf("the order is paid", about="the order is approved"),
                     ef.WhatCouldAccountFor("the order is approved")]
        for q in questions:
            with self.subTest(form=q.form):
                answer = body.ask(q, standing_in=a, case=case, across=True)
                before = kept(answer)
                with self.assertRaises(ef.Confirmed):
                    body.joints = ()
                self.assertEqual(kept(answer), before)
                self.assertEqual(answer.record()["examined"]["joints"], ["the author"])


def joined():
    a = approvals()
    b = ef.Piece.begin(about="dispatch", by="the warehouse")
    s = b.source("the dispatch rules")
    b.state(kind=ef.FOLLOWS_FROM, when=["the order is cleared"], then="the order is sent", holds=ef.ALWAYS, on=[s],
            held=ef.SURE).confirm()
    b.confirm(by="the warehouse")
    j = ef.Joint.begin(a, b, by="the author")
    j.correspond(a="the order is approved", b="the order is cleared", how=ef.EACH_EXACTLY, why="the same step",
                 held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
    j.confirm(by="the author")
    return a, b, j


class WorkedOutFromAmounts(unittest.TestCase):
    """The motor: a "what if" whose change reaches a limit on an amount is refused whether or not the case gives the
    amount; a case that cannot stand is wanting first."""

    def test_refused_on_both_days(self):
        m = motor()
        q = ef.WhatIf("the motor is switched on", about="the temperature is high")
        unknown = ef.Case.begin(m, about="temperature unknown")
        known = ef.Case.begin(m, about="temperature known")
        known.amount("the temperature", "20 degree", on=[known.source("the gauge")], held=ef.SURE)
        for day in (None, unknown, known):
            with self.subTest(day=None if day is None else day.about):
                w = ef.Body([m]).ask(q, standing_in=m, case=day)
                self.assertEqual((w.outcome, w.holds), (ef.NOT_REACHED, None))
                self.assertTrue(w.record()["explanation"].startswith(
                    "The change would be to something worked out from amounts."))
                self.assertEqual(w.record()["grounds"], [])

    def test_a_change_made_to_the_limit_itself(self):
        m = motor()
        q = ef.WhatIf("the temperature is high", about="the temperature is high")
        w = ef.Body([m]).ask(q, standing_in=m)
        self.assertIn(w.outcome, (ef.NOT_REACHED, ef.NOT_LICENSED))

    def test_the_case_must_stand_first(self):
        m = motor()
        bad = ef.Case.begin(m, about="cannot stand")
        gauge = bad.source("the gauge")
        bad.amount("the temperature", "20 degree", on=[gauge], held=ef.SURE)
        bad.given("the temperature is high", on=[gauge], held=ef.SURE)
        w = ef.Body([m]).ask(ef.WhatIf("the motor is switched on", about="the temperature is high"), standing_in=m,
                             case=bad)
        self.assertEqual(w.outcome, ef.PIECE_WANTING)

    def test_a_change_that_reaches_no_limit_is_answered(self):
        m = motor()
        known = ef.Case.begin(m, about="temperature known")
        known.amount("the temperature", "20 degree", on=[known.source("the gauge")], held=ef.SURE)
        for day in (None, known):
            w = ef.Body([m]).ask(ef.WhatIf("the fan is switched on", about="the air moves"), standing_in=m, case=day)
            self.assertEqual((w.outcome, w.holds), (ef.FOLLOWS, ef.ALWAYS))


class RecordNamesRevisions(unittest.TestCase):
    """The record gives the identifier and revision of each piece it names; the sentences do not change."""

    def test_one_piece(self):
        p = approvals()
        case, _ = paid_case(p)
        r = ef.Body([p]).ask(ef.IsItSo("the order is approved"), standing_in=p, case=case).record()
        self.assertEqual((r["identifier"], r["revision"]), (p.identifier, p.revision))
        self.assertEqual(r["pieces_named"], [{"piece": "approvals", "by": "the author", "identifier": p.identifier,
                                              "revision": p.revision, "consulted": True}])
        self.assertNotIn(p.identifier, r["sentences"])
        self.assertNotIn(p.revision, r["sentences"])

    def test_across_a_joint_with_a_piece_not_consulted(self):
        a, b, j = joined()
        draft = ef.Piece.begin(about="a draft", by="the author")
        other = approvals()
        body = ef.Body([draft, b, other, a], [j])
        case, _ = paid_case(a)
        r = body.ask(ef.IsItSo("the order is sent"), standing_in=b, case=case, across=True).record()
        self.assertEqual(r["examined"]["pieces"], ["dispatch", "approvals"])
        self.assertEqual(r["examined"]["not consulted"], ["a draft", "approvals"])
        self.assertEqual((r["identifier"], r["revision"]), (b.identifier, b.revision))
        self.assertEqual([(x["piece"], x["identifier"], x["revision"], x["consulted"]) for x in r["pieces_named"]], [
            ("dispatch", b.identifier, b.revision, True), ("approvals", a.identifier, a.revision, True),
            ("a draft", draft.identifier, None, False), ("approvals", other.identifier, other.revision, False)])
        self.assertEqual(r["outcome"], ef.FOLLOWS)

    def test_a_piece_read_back(self):
        """A piece saved and read back keeps its identifier and revision, so the record is the same."""
        p = approvals()
        case, _ = paid_case(p)
        path = os.path.join(tempfile.mkdtemp(), "approvals.txt")
        p.save(path)
        again = ef.Piece.read(path)
        q = ef.IsItSo("the order is approved")
        first = ef.Body([p]).ask(q, standing_in=p, case=case).record()
        second = ef.Body([again]).ask(q, standing_in=again, case=case).record()
        self.assertEqual(first, second)

    def test_an_amended_piece_has_another_revision(self):
        p = approvals()
        q = ef.IsItSo("the order is approved")
        amended = p.amend(1, holds=ef.ALWAYS)
        amended.statement(1).confirm()
        amended.confirm(by="the author")
        r1 = ef.Body([p]).ask(q, standing_in=p).record()
        r2 = ef.Body([amended]).ask(q, standing_in=amended).record()
        self.assertEqual(r1["identifier"], r2["identifier"])
        self.assertNotEqual(r1["revision"], r2["revision"])


if __name__ == "__main__":
    unittest.main()
