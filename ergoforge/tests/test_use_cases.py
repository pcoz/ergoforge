# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The use case with a language model, run with a stand-in for the model's server.

The stand-in is a small server on this machine that speaks the chat protocol and replies from a script. It shows
that the three steps fit together, that a reply which does not state ErgoForge's answer is not shown, that every
outcome is worded apart, and that a malformed list of facts is refused. It says nothing about how well any model
does the two steps that are the model's.
"""
import http.server
import json
import os
import sys
import threading
import unittest

PACKAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = [os.path.join(PACKAGE, "use-cases", "with-a-language-model"),
           os.path.join(os.path.dirname(PACKAGE), "use-cases", "with-a-language-model")]
FOLDER = next((f for f in FOLDERS if os.path.isdir(f)), None)
if FOLDER:
    sys.path.insert(0, FOLDER)
    import deposits
    import with_model

WORN = "the carpet is worn after a long tenancy"
STAIN = "the tenant left a stain that cleaning did not remove"
FAIR = "the wear is fair wear and tear"


class StandIn(http.server.BaseHTTPRequestHandler):
    """Replies to a request that carries a schema with the scripted list of facts, and to any other with the
    scripted wording. Every request is kept for the test to read."""
    told = ""
    wording = ""
    seen = []
    malformed = False
    not_json = False

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        type(self).seen.append((self.path, body))
        content = type(self).told if "response_format" in body else type(self).wording
        data = json.dumps({"choices": [{"message": {"role": "assistant", "content": content}}]}).encode("utf-8")
        if type(self).malformed:
            data = json.dumps({"choices": []}).encode("utf-8")
        if type(self).not_json:
            data = b"<html>bad gateway</html>"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class Outcome:
    """An answer of a given outcome for the wording alone, where the example's one piece cannot produce it."""

    def __init__(self, outcome, record):
        self.outcome, self.holds, self._record = outcome, None, record

    def record(self):
        return self._record


@unittest.skipIf(FOLDER is None, "the use-cases folder is not beside this copy of the package")
class WithALanguageModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/v1" % cls.server.server_address[1]
        cls.piece, cls.body = deposits.build()
        cls.phrases = list(deposits.FROM_CONVERSATION)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        StandIn.seen = []

    def script(self, told, wording=""):
        StandIn.told = json.dumps({str(n): told.get(phrase, "not told") for n, phrase in enumerate(self.phrases, 1)})
        StandIn.wording = wording

    def answer_on(self, facts):
        return with_model.store_answer(self.piece, self.body, with_model.ABOUT, facts, deposits.ASKED_ABOUT)

    def exchange(self):
        facts = with_model.told_facts(self.url, "stand-in", with_model.TURNS, with_model.ABOUT, self.phrases)
        answer = self.answer_on(facts)
        text = with_model.store_text(answer, deposits.ASKED_ABOUT)
        reply = with_model.worded(self.url, "stand-in", with_model.TURNS, with_model.ABOUT, with_model.QUESTION, text)
        return facts, answer, text, reply

    # ------------------------------------------------------------------------------------- the three steps
    def test_the_three_steps(self):
        self.script({WORN: "yes", STAIN: "no"}, "Answer: no\nReason: The wear is fair wear and tear.")
        facts, answer, text, reply = self.exchange()
        self.assertEqual(facts, with_model.BY_HAND)
        self.assertEqual(answer.outcome, "DENIAL_FOLLOWS")
        self.assertIn("The store's answer: no. It holds in the normal course.", text)
        self.assertIn("It took for granted that this is not so: the carpet was near the end of its life.", text)
        self.assertTrue(with_model.states_the_answer(reply, answer))
        first, second = StandIn.seen
        self.assertEqual(first[0], "/v1/chat/completions")
        schema = first[1]["response_format"]["json_schema"]["schema"]
        self.assertEqual(sorted(schema["properties"], key=int), [str(n) for n in range(1, len(self.phrases) + 1)])
        self.assertEqual(schema["properties"]["1"]["enum"], ["yes", "no", "not told"])
        self.assertNotIn("response_format", second[1])
        self.assertIn(text, second[1]["messages"][-1]["content"])

    def test_a_thing_not_told_is_left_unknown(self):
        self.script({WORN: "no"}, "Answer: not settled\nReason: Nothing decides it.")
        facts, answer, text, reply = self.exchange()
        self.assertEqual(facts, {WORN: False})
        self.assertEqual(answer.outcome, "OPEN")
        self.assertIn("The store's answer: not settled.", text)
        self.assertIn("What would settle it: the wear is fair wear and tear; "
                      "the tenant left a stain that cleaning did not remove.", text)
        self.assertTrue(with_model.states_the_answer(reply, answer))

    # ---------------------------------------------------------------------------- the reply's answer and what is shown
    def test_the_answer_line_is_read_strictly(self):
        field = with_model.answer_field
        self.assertEqual(field("Answer: No.\nReason: because."), "no")
        self.assertEqual(field("answer:  not settled \nReason: open."), "not settled")
        self.assertIsNone(field("Answer: not no"))
        self.assertIsNone(field("Answer: no\nAnswer: yes"))
        self.assertIsNone(field("Answer: yes or no"))
        self.assertIsNone(field("Answer: no. Reason: the carpet is worn."))
        self.assertIsNone(field("Answer: no, it cannot"))
        self.assertIsNone(field("The deduction cannot be supported."))
        self.assertIsNone(field("Answer: not determined"))

    def test_the_account_shown_is_ergoforges_and_the_models_sentence_is_marked(self):
        answer = self.answer_on(with_model.BY_HAND)
        contradicting = "Answer: no\nReason: The landlord can deduct the cost of a new carpet."
        self.assertTrue(with_model.states_the_answer(contradicting, answer))      # the line is right; the reason is not
        text = with_model.shown(answer, contradicting)
        own = with_model.account(answer)
        self.assertTrue(text.startswith(own))
        self.assertIn("If the wear is fair wear and tear, then it is not so that a deduction can be supported.", own)
        after = text[len(own):]
        self.assertIn("In the model's words (a paraphrase, not checked against the above):", after)
        self.assertIn("The landlord can deduct the cost of a new carpet.", after)

    def test_a_reply_that_does_not_state_the_answer_is_not_shown(self):
        answer = self.answer_on(with_model.BY_HAND)
        for reply in ("Answer: yes\nReason: The carpet is worn.", "Answer: not no\nReason: x.",
                      "Answer: no\nAnswer: yes\nReason: x.", "It cannot be supported."):
            self.assertFalse(with_model.states_the_answer(reply, answer), reply)
            self.assertEqual(with_model.shown(answer, reply), with_model.account(answer), reply)
        self.assertEqual(with_model.shown(answer), with_model.account(answer))

    # ------------------------------------------------------------------------------------ every outcome told apart
    def test_facts_that_cannot_stand_with_the_rules_are_not_called_unsettled(self):
        answer = self.answer_on({FAIR: True, STAIN: True})
        self.assertEqual(answer.outcome, "PIECE_WANTING")
        text = with_model.store_text(answer, deposits.ASKED_ABOUT)
        self.assertIn("The store gives no answer: inconsistent. The rules and the facts of this case cannot all "
                      "stand together.", text)
        for member in ("The wear is fair wear and tear.", "The tenant left a stain that cleaning did not remove.",
                       "If the wear is fair wear and tear, then it is not so that a deduction can be supported.",
                       "If the tenant left a stain that cleaning did not remove, then a deduction can be supported."):
            self.assertIn("- " + member, text)
        self.assertNotIn("not settled", text)
        self.assertNotEqual(with_model.WORD[answer.outcome], with_model.WORD["OPEN"])
        self.assertIn("These cannot all stand", with_model.account(answer))

    def test_every_outcome_has_its_own_word_and_first_line(self):
        clash = [[{"text": "One piece says it is so."}, {"text": "The other says it is not."}]]
        answers = {
            "FOLLOWS": self.answer_on({STAIN: True}),
            "DENIAL_FOLLOWS": self.answer_on(with_model.BY_HAND),
            "OPEN": self.answer_on({}),
            "PIECE_WANTING": self.answer_on({FAIR: True, STAIN: True}),
            "CONTRADICTION": Outcome("CONTRADICTION", {"clashes": clash}),
            "NOT_REACHED": Outcome("NOT_REACHED", {"explanation": "The search stopped at its bound of 20 steps."}),
            "NOT_LICENSED": Outcome("NOT_LICENSED", {"explanation": None}),
        }
        self.assertEqual(sorted(answers), sorted(with_model.WORD))
        firsts = {}
        for outcome, answer in answers.items():
            self.assertEqual(answer.outcome, outcome)
            firsts[outcome] = with_model.store_text(answer, deposits.ASKED_ABOUT).split("\n")[0]
            self.assertIn(with_model.WORD[outcome], firsts[outcome])
        self.assertEqual(len(set(firsts.values())), 7)
        self.assertEqual(len(set(with_model.WORD.values())), 7)
        self.assertIn("- One piece says it is so.", with_model.store_text(answers["CONTRADICTION"], "x"))
        self.assertIn("The search stopped at its bound of 20 steps.", with_model.store_text(answers["NOT_REACHED"], "x"))
        self.assertIn("which is not a no", firsts["NOT_REACHED"])
        with self.assertRaises(ValueError):
            with_model.store_text(Outcome("SOMETHING_ELSE", {}), "x")
        for word in with_model.WORD.values():
            self.assertIn(word, with_model.REPLY_FORM)

    # ---------------------------------------------------------------------------------------- the list of facts
    def test_a_malformed_list_of_facts_is_refused(self):
        good = {"1": "yes", "2": "not told", "3": "no"}
        self.assertEqual(with_model.read_told(json.dumps(good), self.phrases), {WORN: True, STAIN: False})
        for bad in ({"1": "yes", "2": "not told"},                               # an entry missing
                    {"1": "yes", "2": "maybe", "3": "no"},                       # a value that is not one of the three
                    {"1": "yes", "2": "not told", "3": "no", "4": "yes"},        # an entry not asked for
                    {"1": True, "2": "not told", "3": "no"},
                    ["yes", "not told", "no"]):
            with self.assertRaises(with_model.ExtractionFailed, msg=bad):
                with_model.read_told(json.dumps(bad), self.phrases)
        for text in ("the carpet is worn", "", None):
            with self.assertRaises(with_model.ExtractionFailed, msg=text):
                with_model.read_told(text, self.phrases)
        StandIn.told = json.dumps({"1": "yes"})
        with self.assertRaises(with_model.ExtractionFailed):
            with_model.told_facts(self.url, "stand-in", with_model.TURNS, with_model.ABOUT, self.phrases)

    def test_an_item_given_twice_is_refused(self):
        text = '{"1": "yes", "1": "no", "2": "not told", "3": "no"}'
        with self.assertRaises(with_model.ExtractionFailed) as raised:
            with_model.read_told(text, self.phrases)
        self.assertIn("item 1 more than once", str(raised.exception))
        self.assertEqual(with_model.read_told('{"1": "yes", "2": "not told", "3": "no"}', self.phrases),
                         {WORN: True, STAIN: False})

    def test_the_answer_is_shown_when_the_sentence_cannot_be_had(self):
        answer = self.answer_on(with_model.BY_HAND)
        text = with_model.store_text(answer, deposits.ASKED_ABOUT)
        own = with_model.account(answer)
        # no server at the address
        reply, reason = with_model.worded_or_nothing("http://127.0.0.1:9/v1", "stand-in", with_model.TURNS,
                                                     with_model.ABOUT, with_model.QUESTION, text)
        self.assertIsNone(reply)
        self.assertIn("could not be reached", reason)
        self.assertEqual(with_model.shown(answer, reply), own)
        # a server that answers with something that is not a reply
        StandIn.malformed = True
        try:
            reply, reason = with_model.worded_or_nothing(self.url, "stand-in", with_model.TURNS, with_model.ABOUT,
                                                         with_model.QUESTION, text)
        finally:
            StandIn.malformed = False
        self.assertIsNone(reply)
        self.assertIn("could not be read", reason)
        self.assertEqual(with_model.shown(answer, reply), own)
        # and a server that answers properly still gives the sentence
        self.script({}, "Answer: no\nReason: The wear is fair wear and tear.")
        reply, reason = with_model.worded_or_nothing(self.url, "stand-in", with_model.TURNS, with_model.ABOUT,
                                                     with_model.QUESTION, text)
        self.assertIsNone(reason)
        self.assertTrue(with_model.states_the_answer(reply, answer))

    def test_run_as_a_program_with_no_server(self):
        import subprocess
        env = dict(os.environ, PYTHONPATH=os.path.dirname(PACKAGE))
        done = subprocess.run([sys.executable, "-B", os.path.join(FOLDER, "with_model.py"), "--url", "http://127.0.0.1:9/v1"],
                              capture_output=True, text=True, env=env, cwd=FOLDER, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Step 1 failed", done.stdout)
        self.assertIn("Nothing was asked.", done.stdout)
        self.assertNotIn("Traceback", done.stdout + done.stderr)

    def test_run_as_a_program_with_a_server_whose_reply_is_not_json(self):
        import subprocess
        env = dict(os.environ, PYTHONPATH=os.path.dirname(PACKAGE))
        StandIn.not_json = True
        try:
            done = subprocess.run([sys.executable, "-B", os.path.join(FOLDER, "with_model.py"), "--url", self.url],
                                  capture_output=True, text=True, env=env, cwd=FOLDER, timeout=120)
        finally:
            StandIn.not_json = False
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Step 1 failed: the model server's reply could not be read", done.stdout)
        self.assertIn("Nothing was asked.", done.stdout)
        self.assertNotIn("Traceback", done.stdout + done.stderr)

    def test_the_conclusion_cannot_come_from_the_conversation(self):
        self.assertNotIn(deposits.ASKED_ABOUT, deposits.FROM_CONVERSATION)
        self.assertNotIn(FAIR, deposits.FROM_CONVERSATION)
        self.script({WORN: "yes"})
        with_model.told_facts(self.url, "stand-in", with_model.TURNS, with_model.ABOUT, self.phrases)
        request = StandIn.seen[0][1]["messages"][-1]["content"]
        self.assertNotIn(deposits.ASKED_ABOUT, request)
        with self.assertRaises(ValueError):
            self.answer_on({WORN: True, deposits.ASKED_ABOUT: True})

    def test_confirmation(self):
        shown = []
        self.assertTrue(with_model.confirmed(with_model.BY_HAND, read=lambda prompt: " Yes ", show=shown.append))
        self.assertIn("  %s: so" % WORN, shown)
        self.assertIn("  %s: not so" % STAIN, shown)
        for reply in ("", "n", "no", "maybe"):
            self.assertFalse(with_model.confirmed(with_model.BY_HAND, read=lambda prompt, r=reply: r, show=shown.append))


ELISION_FOLDERS = [os.path.join(PACKAGE, "use-cases", "against-elision"),
                   os.path.join(os.path.dirname(PACKAGE), "use-cases", "against-elision")]
ELISION_FOLDER = next((f for f in ELISION_FOLDERS if os.path.isdir(f)), None)
if ELISION_FOLDER:
    sys.path.insert(0, ELISION_FOLDER)
    import elision


@unittest.skipUnless(ELISION_FOLDER, "the use case's folder is not in this tree")
class AgainstElision(unittest.TestCase):
    """The use case on rules lost in a rewrite: each check shows the loss it is for."""

    def test_a_lost_rule_leaves_the_question_open(self):
        whole, shorter = elision.build(), elision.build(leave_out=["the burn marks rule"])
        self.assertTrue(elision.decide(worn=False, old=False, burnt=True))
        self.assertFalse(elision.decide_after_a_rewrite(worn=False, old=False, burnt=True))
        self.assertEqual(elision.ask(whole, elision.flat(whole, "flat 7", worn=False, burnt=True)).outcome, "FOLLOWS")
        case = elision.flat(shorter, "flat 7", worn=False, burnt=True)
        answer = elision.ask(shorter, case)
        self.assertEqual(answer.outcome, "OPEN")
        self.assertTrue(elision.route(answer).startswith("ask for: "))
        self.assertEqual(elision.not_covered(case), [elision.BURNT])

    def test_route_has_no_default(self):
        class Other:
            outcome = "NOT_REACHED"
        with self.assertRaises(RuntimeError):
            elision.route(Other())

    def test_an_exception_stated_twice_survives_the_loss_of_either(self):
        got = {}
        for left in ((), ("the exception",), ("the crossing statement",), ("the exception", "the crossing statement")):
            piece = elision.build(leave_out=left)
            case = elision.flat(piece, "flat 5", worn=True, old=True)
            answer = elision.ask(piece, case, elision.FAIR)
            got[left] = (answer.outcome, answer.holds, elision.not_covered(case))
        self.assertEqual(got[()], ("DENIAL_FOLLOWS", "always", []))
        self.assertEqual(got[("the exception",)], ("DENIAL_FOLLOWS", "always", []))
        self.assertEqual(got[("the crossing statement",)], ("OPEN", None, []))
        self.assertEqual(got[("the exception", "the crossing statement")], ("FOLLOWS", "normally", [elision.OLD]))

    def test_an_edit_is_read_back_as_sentences(self):
        lost, added = elision.statements_changed(elision.build(), elision.build(leave_out=["the burn marks rule"]))
        self.assertEqual(len(lost), 1)
        self.assertIn("burn marks", lost[0])
        self.assertEqual(added, [])

    def test_kept_answers_show_a_lost_exception_where_the_outcome_is_unchanged(self):
        cases = {"flat 3": dict(worn=True), "flat 5": dict(worn=True, old=True), "flat 7": dict(worn=False, burnt=True)}
        whole = elision.build()
        kept = elision.keep(whole, {n: elision.flat(whole, n, **f) for n, f in cases.items()})
        self.assertEqual(elision.kept_changed(kept, whole, {n: elision.flat(whole, n, **f) for n, f in cases.items()}), {})
        edited = elision.build(leave_out=["the exception", "the crossing statement"])
        changed = elision.kept_changed(kept, edited, {n: elision.flat(edited, n, **f) for n, f in cases.items()})
        self.assertEqual(sorted(changed), ["flat 3", "flat 5"])
        self.assertNotIn("outcome", changed["flat 3"])
        self.assertIn("taken as not so", changed["flat 3"])
        self.assertEqual(changed["flat 5"]["outcome"], ("OPEN", "DENIAL_FOLLOWS"))

    def test_a_function_is_checked_against_the_statements(self):
        rules = elision.build()
        whole = elision.against_function(elision.decide, rules)
        rewritten = elision.against_function(elision.decide_after_a_rewrite, rules)
        self.assertEqual((len(whole), len(rewritten)), (3, 7))
        self.assertTrue(all(d["the statements"] == "OPEN" for d in whole))
        named = {text for d in rewritten for text in d["rest on"]}
        self.assertIn("If there are burn marks on the carpet, then a deduction can be supported.", named)


if __name__ == "__main__":
    unittest.main()
