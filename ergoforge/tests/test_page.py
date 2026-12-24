# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The page starts, serves each stage, and a scripted session over HTTP gives the library's answer."""
import html
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

import ergoforge as I
from ergoforge.web import make_server
import named_fixtures as F

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Client:
    def __init__(self, base):
        self.base = base

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.status, r.read().decode("utf-8")

    def secret(self):
        """The page's secret, read from its start page as a browser finds it in every form."""
        if getattr(self, "_secret", None) is None:
            with urllib.request.urlopen(self.base + "/") as r:
                self._secret = re.search(r'name="page_secret" value="([^"]*)"', r.read().decode("utf-8")).group(1)
        return self._secret

    def request(self, path, data):
        """A form sent as the page's own form is: from its origin, with its secret."""
        body = urllib.parse.urlencode(data, doseq=True) + "&" + urllib.parse.urlencode({"page_secret": self.secret()})
        return urllib.request.Request(self.base + path, data=body.encode("utf-8"), headers={"Origin": self.base})

    def post(self, path, data):
        with urllib.request.urlopen(self.request(path, data)) as r:
            self.last = r.read().decode("utf-8")
            return self.last


def first_pre(page):
    m = re.search(r"<pre>(.*?)</pre>", page, re.S)
    return html.unescape(m.group(1)) if m else None


def option_value(page, text):
    for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page):
        if html.unescape(t) == text:
            return html.unescape(v)
    raise AssertionError("no option %r" % text)


class Page(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = make_server(self.tmp.name, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address[:2]
        self.assertEqual(host, "127.0.0.1")
        self.c = Client("http://127.0.0.1:%d" % port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def statement(self, pid, said, kind, parts, revise=None):
        c = self.c
        if not revise:
            self.assertIn("What kind of thing is that?", c.post("/piece/%s/know" % pid, {"said": said}))
            self.assertIn("The parts of what you know", c.post("/piece/%s/kind" % pid, {"said": said, "kind": kind}))
        data = dict(parts, kind=kind, said=said, revise=revise or "")
        page = c.post("/piece/%s/parts" % pid, data)
        if 'name="same_0"' in page:
            k = len(set(re.findall(r'name="same_(\d+)"', page)))
            page = c.post("/piece/%s/same" % pid, {"same_%d" % i: "new" for i in range(k)})
        self.assertIn("Is that what you intend?", page, page[:2000])
        return page

    def confirm_statement(self, pid, n, answer="yes"):
        return self.c.post("/piece/%s/confirm_statement" % pid, {"n": str(n), "answer": answer})

    def test_session(self):
        c = self.c
        st, home = c.get("/")
        self.assertEqual(st, 200)
        self.assertIn("A practitioner", home)
        page = c.post("/piece/begin", {"about": "check-out and deductions", "by": "a property manager",
                                       "leaving_out": "the law of deposits", "complete": "",
                                       "sources": "the firm's inventory guide\nmy own experience"})
        self.assertIn("What do you know about this?", page)
        pid = "p1"
        self.statement(pid, "Wear cannot be both fair wear and tear and damage", I.CANNOT_BOTH,
                       {"this_1": F.F, "that_1": F.D, "holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]})
        self.confirm_statement(pid, 1)
        page = self.statement(pid, "A worn carpet after two years or more of tenancy is fair wear and tear", I.FOLLOWS_FROM,
                              {"this_1": F.W, "this_2": F.TEN, "that_1": F.F, "except_1": F.N,
                               "if_unknown_1": I.TAKE_AS_NOT, "holds": I.NORMALLY, "held": I.SURE, "src": ["s1", "s2"]})
        self.assertIn("unless something in the case goes against it", html.unescape(page))
        self.confirm_statement(pid, 2)
        self.statement(pid, "A deduction can never be supported for fair wear and tear", I.FOLLOWS_FROM,
                       {"this_1": F.F, "that_1": F.S, "that_1_not": "1", "holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]})
        self.confirm_statement(pid, 3)
        # first said as sure; read back; "not quite"; corrected to fairly sure
        self.statement(pid, "A carpet new at check-in goes with wear that is not fair wear and tear", I.GOES_WITH,
                       {"this_1": F.K, "that_1": F.F, "that_1_not": "1", "holds": I.NORMALLY, "held": I.SURE, "src": ["s2"],
                        "other_way": "no"})
        page = self.confirm_statement(pid, 4, "not quite")
        self.assertIn("Change what is not right.", page)
        self.statement(pid, "A carpet new at check-in goes with wear that is not fair wear and tear", I.GOES_WITH,
                       {"this_1": F.K, "that_1": F.F, "that_1_not": "1", "holds": I.NORMALLY, "held": I.FAIRLY_SURE,
                        "src": ["s2"]}, revise="4")
        self.confirm_statement(pid, 4)
        self.statement(pid, "A deduction can always be supported for damage", I.FOLLOWS_FROM,
                       {"this_1": F.D, "that_1": F.S, "holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]})
        self.confirm_statement(pid, 5)
        # none of these says what I mean
        c.post("/piece/%s/know" % pid, {"said": F.PET})
        self.assertIn("In your own words", c.post("/piece/%s/kind" % pid, {"said": F.PET, "kind": "none"}))
        c.post("/piece/%s/none" % pid, {"text": F.PET, "about": "2", "what": "kinds of thing"})
        # an incomplete statement is asked back, not completed
        c.post("/piece/%s/know" % pid, {"said": "something half said"})
        c.post("/piece/%s/kind" % pid, {"said": "something half said", "kind": I.FOLLOWS_FROM})
        page = c.post("/piece/%s/parts" % pid, {"kind": I.FOLLOWS_FROM, "said": "something half said", "revise": "",
                                                "this_1": "x", "that_1": "y", "held": I.SURE, "src": ["s1"]})
        self.assertIn("Still to be said: how it holds", html.unescape(page))
        # this case
        st, page = c.get("/piece/%s/case" % pid)
        self.assertEqual(st, 200)
        w = option_value(page, F.W)
        t = option_value(page, F.TEN)
        c.post("/piece/%s/given" % pid, {"case_about": "this check-out", "thing": w, "so": "yes", "src": "",
                                         "new_source": "the two reports for this property", "held": I.SURE})
        c.post("/piece/%s/given" % pid, {"thing": t, "so": "yes", "src": "c1", "new_source": "", "held": I.SURE})
        st, page = c.get("/piece/%s/whole" % pid)
        self.assertEqual(st, 200)
        self.assertIn("You have told me 5 things about check-out and deductions, and 2 about this case.", html.unescape(page))
        page = c.post("/piece/%s/confirm" % pid, {"by": "the practitioner"})
        self.assertIn("Confirmed by the practitioner", page)
        # the questioner
        st, page = c.get("/ask")
        self.assertEqual(st, 200)
        target = option_value(page, "check-out and deductions: " + F.S)
        page = c.post("/ask", {"piece": pid, "form": "isitso", "target": target})
        got = first_pre(page)
        p = F.carpet()      # statement 4 is held fairly sure there, as corrected here
        p.confirm(by="the practitioner")
        want = I.Body([p]).ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p)).say()
        self.assertEqual(got, want)
        # a helper intervention, marked
        c.post("/helper", {"what": "the helper explained what 'normally' offers", "touched": "p1:2"})
        # every stage page is served
        for path in ("/", "/piece/p1/know", "/piece/p1/case", "/piece/p1/whole", "/joint", "/ask"):
            self.assertEqual(c.get(path)[0], 200, path)
        page = c.post("/audit", {})
        self.assertIn("THE AUDIT", html.unescape(page))
        # the session record
        evs = self.server.studio.session.events()
        kinds = [e["event"] for e in evs]
        self.assertEqual(kinds.count("said"), 7)
        self.assertEqual(kinds.count("statement taken down"), 5)
        self.assertEqual(kinds.count("correction"), 1)
        self.assertEqual(kinds.count("statement confirmed"), 5)
        self.assertEqual(kinds.count("none of these"), 1)
        self.assertEqual(kinds.count("not understood taken down"), 1)
        self.assertEqual(kinds.count("helper intervention"), 1)
        self.assertEqual(kinds.count("particular taken down"), 2)
        self.assertEqual(kinds.count("piece confirmed"), 1)
        self.assertEqual(kinds.count("audit"), 1)
        self.assertEqual([e["answer"] for e in evs if e["event"] == "other direction answered"], ["no"])
        self.assertGreaterEqual(kinds.count("asked back"), 20)
        self.assertNotIn("error", kinds)
        said = [e["words"] for e in evs if e["event"] == "said"]
        self.assertIn("Wear cannot be both fair wear and tear and damage", said)
        corr = [e for e in evs if e["event"] == "correction"][0]
        self.assertEqual((corr["before"]["held"], corr["after"]["held"]), (I.SURE, I.FAIRLY_SURE))
        asked = [e for e in evs if e["event"] == "question asked"]
        self.assertEqual(len(asked), 1)
        self.assertEqual(asked[0]["answer"]["sentences"], want)
        self.assertEqual(asked[0]["answer"]["outcome"], I.DENIAL_FOLLOWS)
        same_q = [e for e in evs if e["event"] == "asked back" and e.get("question") == "Is this the same thing as one already named?"]
        self.assertEqual(len(same_q), 7)
        helper = [e for e in evs if e["event"] == "helper intervention"][0]
        self.assertEqual(helper["touched"], "p1:2")
        # the stored piece equals the piece reasoned on
        stored = I.Piece.read(os.path.join(self.tmp.name, "pieces", "p1.piece"))
        self.assertEqual(stored, self.server.studio.pieces["p1"])

    def test_goes_with_other_direction(self):
        c = self.c
        c.post("/piece/begin", {"about": "symptoms", "by": "a clinician", "leaving_out": "", "complete": "",
                                "sources": "practice"})
        base = {"this_1": "fever", "that_1": "flu", "holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]}
        c.post("/piece/p1/know", {"said": "fever goes with flu"})
        page = c.post("/piece/p1/kind", {"said": "fever goes with flu", "kind": I.GOES_WITH})
        self.assertIn("And where the second is found, is the first found?", page)
        page = c.post("/piece/p1/parts", dict(base, kind=I.GOES_WITH, said="fever goes with flu", revise=""))
        self.assertIn("Still to be said: whether, where the second is found, the first is found.", html.unescape(page))
        page = c.post("/piece/p1/parts", dict(base, kind=I.GOES_WITH, said="fever goes with flu", revise="",
                                              other_way="yes"))
        if 'name="same_0"' in page:
            page = c.post("/piece/p1/same", {"same_0": "new", "same_1": "new"})
        self.assertIn("value='1,2'", page)
        c.post("/piece/p1/confirm_statement", {"n": "1,2", "answer": "yes"})
        p = self.server.studio.pieces["p1"]
        self.assertEqual(len(p.statements), 2)
        self.assertTrue(all(s.confirmed for s in p.statements))
        self.assertEqual(p.thing_of(p.statements[1].this[0].h).phrase, "flu")
        c.post("/piece/p1/know", {"said": "cough goes with flu"})
        c.post("/piece/p1/kind", {"said": "cough goes with flu", "kind": I.GOES_WITH})
        page = c.post("/piece/p1/parts", dict(base, this_1="cough", kind=I.GOES_WITH, said="cough goes with flu",
                                              revise="", other_way="unknown"))
        if 'name="same_0"' in page:
            page = c.post("/piece/p1/same", {"same_0": "new"})
        self.assertEqual(len(p.statements), 3)
        kinds = [e["event"] for e in self.server.studio.session.events()]
        self.assertEqual(kinds.count("other direction answered"), 2)
        self.assertNotIn("error", kinds)

    def test_joiner(self):
        c = self.c
        for pid, about, phrase in (("p1", "the manager's", "a deduction can be supported"), ("p2", "the lawyer's", "a deduction is lawful")):
            c.post("/piece/begin", {"about": about, "by": "someone", "leaving_out": "", "complete": "", "sources": "a source"})
            self.statement(pid, "x", I.FOLLOWS_FROM, {"this_1": "there is evidence", "that_1": phrase,
                                                       "holds": I.NORMALLY, "held": I.SURE, "src": ["s1"]})
            self.confirm_statement(pid, 1)
            c.post("/piece/%s/confirm" % pid, {"by": "someone"})
        c.post("/joint/begin", {"a": "p1", "b": "p2", "by": "a third person"})
        st, page = c.get("/joint/j1")
        self.assertEqual(st, 200)
        a = option_value(page, "a deduction can be supported")
        b = option_value(page, "a deduction is lawful")
        page = c.post("/joint/j1/correspond", {"a": a, "b": b, "how": I.B_GIVES_A, "why": "lawful also needs the scheme",
                                               "held": I.FAIRLY_SURE, "carries": "follows", "ow_a": "", "ow_b": ""})
        self.assertIn("I will leave that open.", html.unescape(page))
        c.post("/joint/j1/confirm", {"by": "a third person"})
        st, page = c.get("/ask")
        target = option_value(page, "the lawyer's: a deduction is lawful")
        page = c.post("/ask", {"piece": "p2", "form": "isitso", "target": target, "across": "1"})
        self.assertIn("taking the other pieces into account", html.unescape(page))
        kinds = [e["event"] for e in self.server.studio.session.events()]
        self.assertIn("correspondence taken down", kinds)
        self.assertIn("joint confirmed", kinds)
        self.assertNotIn("error", kinds)


class StaleForms(unittest.TestCase):
    """Forms a person can send from a page that no longer stands (the Back button, a second press, an old tab) are
    answered with a page saying what is missing, never with an internal error."""
    setUp = Page.setUp
    tearDown = Page.tearDown

    def post_code(self, path, data):
        try:
            with urllib.request.urlopen(self.c.request(path, data)) as r:
                return r.status, html.unescape(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, html.unescape(e.read().decode("utf-8"))

    def test_stale_forms(self):
        c = self.c
        c.post("/piece/begin", {"about": "the garden", "by": "a gardener", "leaving_out": "", "complete": "",
                                "sources": "the manual"})
        c.post("/piece/p1/know", {"said": "rain wets the lawn"})
        c.post("/piece/p1/kind", {"said": "rain wets the lawn", "kind": I.BRINGS_ABOUT})
        page = c.post("/piece/p1/parts", {"kind": I.BRINGS_ABOUT, "said": "rain wets the lawn", "revise": "",
                                          "this_1": "it rains", "that_1": "the lawn is wet", "holds": I.ALWAYS,
                                          "held": I.SURE, "src": ["s1"]})
        self.assertIn('name="same_1"', page)
        # confirming statement 1 while its "same thing?" questions are unanswered: asked again, nothing taken down
        code, page = self.post_code("/piece/p1/confirm_statement", {"n": "1", "answer": "yes"})
        self.assertEqual(code, 200)
        self.assertIn("Statement 1 is not taken down yet.", page)
        self.assertIn('name="same_0"', page)
        self.assertEqual(self.server.studio.pieces["p1"].statements, ())
        # answered; then the same answers sent a second time: there is nothing waiting for them
        page = c.post("/piece/p1/same", {"same_0": "new", "same_1": "new"})
        self.assertIn("Is that what you intend?", page)
        code, page = self.post_code("/piece/p1/same", {"same_0": "new", "same_1": "new"})
        self.assertEqual(code, 200)
        self.assertIn("There is no statement waiting for these answers.", page)
        self.assertEqual(len(self.server.studio.pieces["p1"].statements), 1)
        # a statement number that is not in the piece
        code, page = self.post_code("/piece/p1/confirm_statement", {"n": "7", "answer": "yes"})
        self.assertEqual(code, 200)
        self.assertIn("There is no statement 7 in this piece to confirm.", page)
        # the read-back answered after the piece is confirmed
        c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "yes"})
        c.post("/piece/p1/confirm", {"by": "the gardener"})
        self.assertTrue(self.server.studio.pieces["p1"].confirmed)
        code, page = self.post_code("/piece/p1/confirm_statement", {"n": "1", "answer": "yes"})
        self.assertEqual(code, 200)
        self.assertIn("This piece is confirmed.", page)
        # and a revision sent from a parts page that stood before the confirmation
        code, page = self.post_code("/piece/p1/parts", {"kind": I.BRINGS_ABOUT, "said": "rain wets the lawn",
                                                        "revise": "1", "this_1": "it rains", "that_1": "the lawn is wet",
                                                        "holds": I.NORMALLY, "held": I.SURE, "src": ["s1"]})
        self.assertEqual(code, 200)
        self.assertIn("This piece is confirmed.", page)
        self.assertEqual(self.server.studio.pieces["p1"].statement(1).holds, I.ALWAYS)
        kinds = [e["event"] for e in self.server.studio.session.events()]
        self.assertNotIn("error", kinds)


class Starts(unittest.TestCase):
    def test_python_m_ergoforge(self):
        with tempfile.TemporaryDirectory() as d:
            pr = subprocess.Popen([sys.executable, "-B", "-m", "ergoforge", "--port", "0", "--folder", d], cwd=ROOT,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                line = pr.stdout.readline()
                m = re.search(r"(http://127\.0\.0\.1:\d+/)", line)
                self.assertIsNotNone(m, line)
                with urllib.request.urlopen(m.group(1)) as r:
                    self.assertEqual(r.status, 200)
                    self.assertIn("A practitioner", r.read().decode("utf-8"))
            finally:
                pr.terminate()
                pr.wait(10)
                pr.stdout.close()
                pr.stderr.close()


if __name__ == "__main__":
    unittest.main()
