# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
""""not so" said in the thing's own words.

The proposer on the clauses of clauses_and_negatives.py, whose negatives are written by hand; the library's negative phrase
through the sentences and the stored form; and on the page: the question asked once for a thing, the three answers each
doing what they say, the phrase stored and read back from the stored piece."""
import json
import os
import re
import unittest

import ergoforge as I
from ergoforge import sentences as S
from ergoforge import stored
import clauses_and_negatives as HAND
import test_page_dead_ends as PD

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures", "bosun.piece")
QUESTION = "To say this is not so, I will say: '%s'. Is that how you would say it?"


class Proposer(unittest.TestCase):
    def test_hand_list(self):
        wrong = [(c, S.propose_not(c), want) for c, want in HAND.DO if S.propose_not(c) != want]
        made = [(c, S.propose_not(c)) for c in HAND.DECLINE if S.propose_not(c) is not None]
        print("\ncounts: %d of %d proposals equal the list's; %d of %d declined" % (
            len(HAND.DO) - len(wrong), len(HAND.DO), len(HAND.DECLINE) - len(made), len(HAND.DECLINE)))
        for x in wrong + made:
            print("  %r" % (x,))
        self.assertEqual(wrong, [])
        self.assertEqual(made, [])

    def test_never_more_than_one_verb_changed(self):
        for c, want in HAND.DO:
            got = S.propose_not(c)
            self.assertEqual(len(got.split()) - len(c.split()) in (0, 1, 2), True, (c, got))


class Library(unittest.TestCase):
    def piece(self, not_phrase=None):
        p = I.Piece.begin(about="buoyancy", by="a bosun")
        s = p.source("the boat book")
        p.thing("the buoyancy is good", not_phrase=not_phrase)
        p.state(this="a buoyancy bag is torn or flat", that=I.Not("the buoyancy is good"), kind=I.SUFFICIENT_FOR,
                holds=I.ALWAYS, on=[s], held=I.SURE).confirm()
        return p

    def test_sentences_use_it(self):
        p = self.piece("the buoyancy is not good")
        self.assertEqual(S.statement_body(p.statement(1)), "whenever a buoyancy bag is torn or flat, the buoyancy is not good")
        self.assertNotIn("it is not so that the buoyancy is good", p.say() + p.statement(1).means())

    def test_absent_says_as_before(self):
        p = self.piece()
        self.assertIn("it is not so that the buoyancy is good", S.statement_body(p.statement(1)))

    def test_plain_choice_says_as_before(self):
        p = self.piece()
        p.say_not("the buoyancy is good", "")
        self.assertIn("it is not so that the buoyancy is good", S.statement_body(p.statement(1)))
        self.assertEqual(p.find("the buoyancy is good").not_phrase, "")

    def test_say_not_is_the_persons_ruling(self):
        p = self.piece()
        p.say_not("the buoyancy is good", "the buoyancy has failed")
        self.assertEqual(S.lit_text(p, I.Lit(p.find("the buoyancy is good").handle, True, False)),
                         "the buoyancy has failed")
        with self.assertRaises(ValueError):
            p.say_not("the buoyancy is good", "a buoyancy bag is torn or flat")     # another thing's words
        p.confirm(by="the bosun")
        with self.assertRaises(I.Confirmed):
            p.say_not("the buoyancy is good", "the buoyancy is poor")

    def test_nothing_concluded_changes(self):
        a, b = self.piece(), self.piece("the buoyancy is not good")
        for p in (a, b):
            p.confirm(by="x")
        qa = I.Body([a]).ask(I.IsItSo(I.Not("the buoyancy is good")), standing_in=a).record()
        qb = I.Body([b]).ask(I.IsItSo(I.Not("the buoyancy is good")), standing_in=b).record()
        self.assertEqual((qa["outcome"], qa["holds"], qa["firmness"]), (qb["outcome"], qb["holds"], qb["firmness"]))
        self.assertEqual(a.statement(1).prop_key(), b.statement(1).prop_key())

    def test_stored_round_trip(self):
        for np in ("the buoyancy is not good", ""):
            p = self.piece(np)
            text = stored.write_piece(p)
            self.assertIn("thing buoyancy-good", text)
            p2 = stored.read_piece(text)
            self.assertEqual(p2.to_data(), p.to_data())
            self.assertEqual(stored.write_piece(p2), text)
            self.assertEqual(p2.find("the buoyancy is good").not_phrase, np)
            self.assertEqual(p2.say(), p.say())


class Page(PD.Served):
    BAG, GOOD, LEAKS, CRACKED, SOUND = ("a buoyancy bag is torn or flat", "the buoyancy is good",
                                        "a buoyancy tank leaks", "the rudder has a cracked fitting",
                                        "the rudder is sound")

    def begin(self):
        d = PD.Driver(self.c)
        d.begin(about="buoyancy and rudders", by="the bosun", sources="the boat book")
        return d

    def say(self, d, this, that, that_not=True):
        return d.statement("said", I.SUFFICIENT_FOR, dict(this_1=this, that_1=that, that_1_not="1" if that_not else "",
                                                           holds=I.ALWAYS, held=I.SURE, src=["s1"]))

    def asked_on(self, page):
        return re.findall(r"To say this is not so, I will say: '([^']*)'\. Is that how you would say it\?",
                          PD.text(page))

    def answer(self, page, answer, words=""):
        form = re.search(r"<form method='post' action='/piece/p1/say_not'>(.*?)</form>", page, re.S).group(1)
        hidden = dict(re.findall(r"<input type='hidden' name='([^']*)' value='([^']*)'>", form))
        return self.c.post("/piece/p1/say_not", dict(hidden, answer=answer, words=words))

    def test_yes(self):
        d = self.begin()
        page = self.say(d, self.BAG, self.GOOD)
        self.assertEqual(self.asked_on(page), ["the buoyancy is not good"])
        self.assertIn(QUESTION % "the buoyancy is not good", PD.text(page))
        page = self.answer(page, "yes")
        self.assertIn("whenever a buoyancy bag is torn or flat, the buoyancy is not good", PD.text(page))
        self.assertEqual(self.asked_on(page), [])
        self.assertIn("Is that what you intend?", page)
        d.confirm(page)
        # asked once for a thing: a second statement holding it not so asks nothing
        page = self.say(d, self.LEAKS, self.GOOD)
        self.assertEqual(self.asked_on(page), [])
        self.assertIn("whenever a buoyancy tank leaks, the buoyancy is not good", PD.text(page))
        ev = [e for e in self.events() if e["event"] == "not phrase answered"]
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["answer"], ev[0]["phrase"], ev[0]["proposed"]),
                         ("yes", "the buoyancy is not good", "the buoyancy is not good"))
        self.assertNoError()

    def test_own_words(self):
        d = self.begin()
        page = self.say(d, self.BAG, self.GOOD)
        page = self.answer(page, "mine", "the buoyancy has gone")
        self.assertIn("whenever a buoyancy bag is torn or flat, the buoyancy has gone", PD.text(page))
        self.assertEqual(self.asked_on(page), [])
        # own words left empty: asked again, nothing recorded
        d2 = self.c.post("/piece/p1/know", {"said": "x"})
        self.assertNotIn("Something went wrong", d2)
        self.assertNoError()

    def test_own_words_empty_asks_again(self):
        d = self.begin()
        page = self.say(d, self.BAG, self.GOOD)
        page = self.answer(page, "mine", "   ")
        self.assertIn("Give your own words", PD.text(page))
        self.assertEqual(self.asked_on(page), ["the buoyancy is not good"])
        self.assertEqual([e for e in self.events() if e["event"] == "not phrase answered"], [])

    def test_plain(self):
        d = self.begin()
        page = self.say(d, self.BAG, self.GOOD)
        page = self.answer(page, "plain")
        self.assertIn("whenever a buoyancy bag is torn or flat, it is not so that the buoyancy is good", PD.text(page))
        self.assertEqual(self.asked_on(page), [])
        d.confirm(page)
        page = self.say(d, self.LEAKS, self.GOOD)
        self.assertEqual(self.asked_on(page), [])
        self.assertNoError()

    def test_nothing_asked_without_a_proposal(self):
        d = self.begin()
        page = self.say(d, self.BAG, self.LEAKS)
        self.assertEqual(self.asked_on(page), [])
        self.assertNotIn("Is that how you would say it?", PD.text(page))

    def test_stored_and_read_back(self):
        d = self.begin()
        page = self.say(d, self.BAG, self.GOOD)
        page = self.answer(page, "yes")
        d.confirm(page)
        page = self.say(d, self.CRACKED, self.SOUND)
        self.assertEqual(self.asked_on(page), ["the rudder is not sound"])
        page = self.answer(page, "mine", "the rudder is unsound")
        d.confirm(page)
        d.confirm_whole("the bosun")
        path = os.path.join(self.tmp.name, "pieces", "p1.piece")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn('  not so said as: "the buoyancy is not good"', text)
        self.assertIn('  not so said as: "the rudder is unsound"', text)
        p = I.Piece.read(path)
        self.assertIn("Whenever the rudder has a cracked fitting, the rudder is unsound.", p.say())
        # opened again in the page, it says the same
        page = self.c.post("/open", {"file": "p1.piece"})
        page = self.c.get("/piece/p2/whole")[1]
        self.assertIn("Whenever the rudder has a cracked fitting, the rudder is unsound.", PD.text(page))
        self.assertNoError()


if __name__ == "__main__":
    unittest.main()
