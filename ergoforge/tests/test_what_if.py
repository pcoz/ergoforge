# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""What if, answered in the changed world.

A "what if" question is answered as "is it so" would be answered in the changed world. The case must stand first. The
change is licensed only by a chain of statements of what brings about what. The statements that would bring the changed
thing about are set aside, and so is every statement of another kind that mentions the changed thing. Every other
statement holds in the changed world as in this one.
"""
import unittest

import ergoforge as ef

RUNS = "the fountain runs"
PUMP = "the pump is switched on"
TANK = "the tank is empty"


def fountain():
    p = ef.Piece.begin(about="a garden fountain", by="a gardener")
    notes = p.source("my notes")
    p.state(kind=ef.BRINGS_ABOUT, this=PUMP, that=RUNS, holds=ef.NORMALLY, on=[notes], held=ef.SURE).confirm()
    p.state(kind=ef.FOLLOWS_FROM, when=TANK, then=ef.Not(RUNS), holds=ef.ALWAYS, on=[notes], held=ef.SURE).confirm()
    return p.confirm(by="the gardener")


def day(p, about, *facts):
    case = ef.Case.begin(p, about=about)
    seen = case.source("what I saw")
    for fact in facts:
        case.given(fact, on=[seen], held=ef.SURE)
    return case


def outcome(a):
    return (a.outcome, a.holds)


class TheFountain(unittest.TestCase):
    """The fountain on four days, every cell of the table."""

    @classmethod
    def setUpClass(cls):
        cls.p = fountain()
        cls.body = ef.Body([cls.p])
        cls.days = [day(cls.p, "Monday"), day(cls.p, "Tuesday", PUMP), day(cls.p, "Wednesday", TANK),
                    day(cls.p, "Thursday", TANK, RUNS)]

    def row(self, question):
        return [outcome(self.body.ask(question, standing_in=self.p, case=d)) for d in self.days]

    def test_is_it_so(self):
        self.assertEqual(self.row(ef.IsItSo(RUNS)), [
            (ef.OPEN, None), (ef.FOLLOWS, ef.NORMALLY), (ef.DENIAL_FOLLOWS, ef.ALWAYS), (ef.PIECE_WANTING, None)])

    def test_what_if_the_pump(self):
        self.assertEqual(self.row(ef.WhatIf(PUMP, about=RUNS)), [
            (ef.FOLLOWS, ef.NORMALLY), (ef.FOLLOWS, ef.NORMALLY), (ef.DENIAL_FOLLOWS, ef.ALWAYS),
            (ef.PIECE_WANTING, None)])

    def test_what_if_the_tank(self):
        self.assertEqual(self.row(ef.WhatIf(TANK, about=RUNS)), [
            (ef.NOT_LICENSED, None), (ef.NOT_LICENSED, None), (ef.NOT_LICENSED, None), (ef.PIECE_WANTING, None)])

    def test_the_statement_of_another_kind_is_named_in_the_grounds(self):
        a = self.body.ask(ef.WhatIf(PUMP, about=RUNS), standing_in=self.p, case=self.days[2])
        self.assertEqual(len(a.grounds), 1)
        self.assertEqual(a.grounds[0].mids, (("p", 0, 1), ("s", 0, 2)))
        self.assertIn(("s", 0, 2), a.whatif["used"])
        said = a.say()
        self.assertIn("If the tank is empty, then it is not so that the fountain runs.", said)
        self.assertIn("NO.", said)

    def test_a_case_that_cannot_stand_names_the_clash(self):
        a = self.body.ask(ef.WhatIf(PUMP, about=RUNS), standing_in=self.p, case=self.days[3])
        self.assertEqual(a.clashes, [(("p", 0, 1), ("p", 0, 2), ("s", 0, 2))])
        self.assertIn("No answer is given.  This is a finding about the piece and the case.", a.say())


class AmountsThatCannotStand(unittest.TestCase):
    """The case must stand before the refusal of a change to something worked out from amounts is read."""

    def piece(self):
        p = ef.Piece.begin(about="a shop fountain", by="a shop")
        s = p.source("the policy")
        p.thing(RUNS)
        for x in ("the goods value", "the delivery charge", "the total"):
            p.amount(x, "pound")
        p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE).confirm()
        p.state(kind=ef.BRINGS_ABOUT, this=PUMP, that=RUNS, holds=ef.NORMALLY, on=[s], held=ef.SURE).confirm()
        return p.confirm(by="the shop")

    def case(self, p, total):
        c = ef.Case.begin(p, about="an order")
        f = c.source("the order form")
        for x, v in (("the goods value", "75 pound"), ("the delivery charge", "10 pound"), ("the total", total)):
            c.amount(x, v, on=[f], held=ef.SURE)
        return c

    def test_amounts_that_cannot_stand_with_their_definition(self):
        p = self.piece()
        self.assertEqual(p.things[0].phrase, RUNS)
        body, c = ef.Body([p]), self.case(p, "90 pound")
        self.assertEqual(body.ask(ef.IsItSo(RUNS), standing_in=p, case=c).outcome, ef.PIECE_WANTING)
        a = body.ask(ef.WhatIf(PUMP, about=RUNS), standing_in=p, case=c)
        self.assertEqual(outcome(a), (ef.PIECE_WANTING, None))
        self.assertEqual(a.explanation, None)

    def test_a_change_to_a_limit(self):
        """Where the case stands, a change that would reach a limit worked out from amounts is still refused; where it
        cannot stand, the case is reported first."""
        large = "the order is large"
        p = ef.Piece.begin(about="orders", by="a shop")
        s = p.source("the order policy")
        for x in ("the goods value", "the delivery charge", "the total"):
            p.amount(x, "pound")
        p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE).confirm()
        p.limit(large, "{the total}", ef.OVER, "50 pound")
        p.state(kind=ef.BRINGS_ABOUT, this="a bulk discount is offered", that=large, holds=ef.NORMALLY, on=[s],
                held=ef.SURE).confirm()
        p.confirm(by="the shop")
        body, question = ef.Body([p]), ef.WhatIf("a bulk discount is offered", about=large)
        a = body.ask(question, standing_in=p, case=self.case(p, "85 pound"))
        self.assertEqual(a.outcome, ef.NOT_REACHED)
        self.assertEqual(a.explanation, "The change would be to something worked out from amounts. Ask with the amount "
                                        "changed in the case.")
        a = body.ask(question, standing_in=p, case=self.case(p, "90 pound"))
        self.assertEqual(outcome(a), (ef.PIECE_WANTING, None))


class AcrossAJoint(unittest.TestCase):
    """A correspondence that does not carry what brings about what holds in the changed world, and no change is
    licensed across it."""

    def body(self, carries):
        p = fountain()
        w = ef.Piece.begin(about="the well", by="a plumber")
        w.state(kind=ef.FOLLOWS_FROM, when="the well is dry", then="the tank is dry", holds=ef.ALWAYS,
                on=[w.source("the survey")], held=ef.SURE).confirm()
        w.state(kind=ef.BRINGS_ABOUT, this="the well is pumped", that="the tank is dry", holds=ef.ALWAYS,
                on=[w.source("the survey")], held=ef.SURE).confirm()
        w.confirm(by="the plumber")
        j = ef.Joint.begin(w, p, by="a surveyor")
        j.correspond(a="the tank is dry", b=TANK, how=ef.EACH_EXACTLY, why="they are the same tank", held=ef.SURE,
                     carries=carries)
        j.confirm(by="the surveyor")
        return p, w, ef.Body([p, w], [j])

    def test_the_tank_holds_in_the_changed_world(self):
        p, w, body = self.body([ef.WHAT_FOLLOWS])
        august = day(w, "August", "the well is dry")
        a = body.ask(ef.WhatIf(PUMP, about=RUNS), standing_in=p, case=[day(p, "Tuesday", PUMP), august], across=True)
        self.assertEqual(outcome(a), (ef.DENIAL_FOLLOWS, ef.ALWAYS))
        self.assertEqual(a.grounds[0].mids, (("j", 0, 1), ("p", 1, 1), ("s", 0, 2), ("s", 1, 1)))
        a = body.ask(ef.WhatIf(PUMP, about=RUNS), standing_in=p, case=[day(p, "Tuesday", PUMP)], across=True)
        self.assertEqual(outcome(a), (ef.FOLLOWS, ef.NORMALLY))
        a = body.ask(ef.WhatIf(PUMP, about=RUNS), standing_in=p,
                     case=[day(p, "Thursday", RUNS), august], across=True)
        self.assertEqual(a.outcome, ef.CONTRADICTION)

    def test_a_change_is_licensed_only_across_what_brings_about_what(self):
        for carries, got in (([ef.WHAT_FOLLOWS], (ef.NOT_LICENSED, None)),
                             ([ef.WHAT_FOLLOWS, ef.WHAT_BRINGS_ABOUT], (ef.FOLLOWS, ef.ALWAYS))):
            p, w, body = self.body(carries)
            a = body.ask(ef.WhatIf("the well is pumped", about=TANK), standing_in=p, across=True)
            self.assertEqual(outcome(a), got)
            # no statement of what brings about what leads on from the tank to the fountain
            a = body.ask(ef.WhatIf("the well is pumped", about=RUNS), standing_in=p, across=True)
            self.assertEqual(a.outcome, ef.NOT_LICENSED)


class TheChangedWorld(unittest.TestCase):
    """A case that stands, and a change that makes a world which cannot stand; a statement held possibly."""

    def test_a_changed_world_that_cannot_stand(self):
        p = ef.Piece.begin(about="three switches", by="an electrician")
        s = p.source("the wiring diagram")
        p.state(kind=ef.BRINGS_ABOUT, this=["A", "B"], that=ef.Not("C"), holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
        p.state(kind=ef.BRINGS_ABOUT, this="B", that="C", holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
        p.confirm(by="the electrician")
        body, c = ef.Body([p]), day(p, "a test", "B", "C")
        self.assertEqual(body.ask(ef.IsItSo("C"), standing_in=p, case=c).outcome, ef.FOLLOWS)
        a = body.ask(ef.WhatIf("A", about="C"), standing_in=p, case=c)
        self.assertEqual(outcome(a), (ef.PIECE_WANTING, None))
        self.assertEqual(a.clashes, [(("p", 0, 1), ("s", 0, 1), ("s", 0, 2))])
        self.assertEqual(a.explanation, "The piece and the case stand as given. It is with the change made that the "
                                        "statements that hold in the changed world cannot all stand.")
        said = a.say()
        self.assertIn("No answer is given.  The piece and the case stand as given.", said)
        self.assertIn("This is a finding about the piece, not about the case as given.", said)
        self.assertNotIn("a particular of the case", said)

    def test_a_statement_held_possibly_gives_no_licence(self):
        p = ef.Piece.begin(about="a door", by="a joiner")
        p.state(kind=ef.BRINGS_ABOUT, this="the door is painted", that="the door sticks", holds=ef.POSSIBLY,
                on=[p.source("experience")], held=ef.SURE).confirm()
        p.confirm(by="the joiner")
        a = ef.Body([p]).ask(ef.WhatIf("the door is painted", about="the door sticks"), standing_in=p)
        self.assertEqual(a.outcome, ef.NOT_LICENSED)


ALARM = "the alarm sounds"
SMOKE = "there is smoke"
LIFT = "the lift runs"


def alarm(further=False):
    p = ef.Piece.begin(about="a fire alarm", by="a warden")
    s = p.source("the fire plan")
    p.state(kind=ef.GOES_WITH, this=ALARM, that=SMOKE, holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    if further:
        p.state(kind=ef.BRINGS_ABOUT, this=ALARM, that=LIFT, holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
        p.state(kind=ef.CANNOT_BOTH, this=SMOKE, that=LIFT, holds=ef.ALWAYS, on=[s], held=ef.SURE).confirm()
    return p.confirm(by="the warden")


class TheAlarmAndTheSmoke(unittest.TestCase):
    """A statement that one thing goes with another is evidence, and is not carried by making the first so."""

    def test_sounding_the_alarm_makes_no_smoke(self):
        p = alarm()
        body = ef.Body([p])
        self.assertEqual(body.ask(ef.IsItSo(SMOKE), standing_in=p, case=day(p, "a test", ALARM)).outcome, ef.FOLLOWS)
        a = body.ask(ef.WhatIf(ALARM, about=SMOKE), standing_in=p)
        self.assertEqual(a.outcome, ef.NOT_LICENSED)
        self.assertEqual(a.whatif["mentions"], [(0, 1)])

    def test_the_smoke_statement_does_not_enter_the_answer(self):
        """Carried, the statement on smoke would leave no way for the lift to run. It is left out, and what the other
        statement then implies about smoke, which the change does not bring about, is no ground for refusal."""
        p = alarm(further=True)
        body = ef.Body([p])
        for case in (None, day(p, "a test")):
            a = body.ask(ef.WhatIf(ALARM, about=LIFT), standing_in=p, case=case)
            self.assertEqual(outcome(a), (ef.FOLLOWS, ef.ALWAYS))
            self.assertNotIn(("s", 0, 1), a.whatif["used"])
            self.assertIn(("s", 0, 3), a.whatif["used"])
            self.assertEqual([l.mids for l in a.grounds], [(("s", 0, 2),)])
        self.assertEqual(body.ask(ef.WhatIf(ALARM, about=SMOKE), standing_in=p).outcome, ef.NOT_LICENSED)
        a = body.ask(ef.IsItSo(LIFT), standing_in=p, case=day(p, "a fire", ALARM))
        self.assertEqual(a.outcome, ef.PIECE_WANTING)


if __name__ == "__main__":
    unittest.main()
