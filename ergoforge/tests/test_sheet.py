# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The experiment sheet, from a session scripted over HTTP with every count written out beforehand.

The expected figures and event numbers below are worked out by hand, not taken from a run.
"""
import ast
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request

import ergoforge as I
from ergoforge import sheet as SH
from ergoforge.web import make_server

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PKG = os.path.join(ROOT, "ergoforge")

VALVE, AIR, PUMP, COLD = "a blocked valve", "air in the system", "a broken pump", "a cold radiator"
COMPLETE = "every cause of a cold radiator is listed here"
NOT_UNDERSTOOD = "a radiator that is cold only at the top has air in it, mostly"
REVIEW_WORDS = "air is only sometimes the cause"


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
            return r.read().decode("utf-8")


def first_pre(page):
    m = re.search(r"<pre>(.*?)</pre>", page, re.S)
    return html.unescape(m.group(1)) if m else None


def option_value(page, text):
    for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page):
        if html.unescape(t) == text:
            return html.unescape(v)
    raise AssertionError("no option %r" % text)


def snapshot(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            st = os.stat(p)
            out[os.path.relpath(p, folder)] = (st.st_size, st.st_mtime_ns)
    return out


def run_cli(args, cwd):
    env = dict(os.environ, PYTHONPATH=ROOT, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, "-m", "ergoforge"] + args, cwd=cwd, env=env, capture_output=True,
                          text=True, encoding="utf-8", timeout=300)


class Scripted(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = make_server(self.tmp.name, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.c = Client("http://127.0.0.1:%d" % self.server.server_address[1])

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def statement(self, pid, said, kind, parts, revise=None, same=0):
        """`same` is the number of "is this the same thing?" questions the page is to put; the practitioner
        answers each that it is a new thing."""
        c = self.c
        if not revise:
            c.post("/piece/%s/know" % pid, {"said": said})
            c.post("/piece/%s/kind" % pid, {"said": said, "kind": kind})
        page = c.post("/piece/%s/parts" % pid, dict(parts, kind=kind, said=said, revise=revise or ""))
        self.assertEqual(len(set(re.findall(r'name="same_(\d+)"', page))), same)
        if same:
            page = c.post("/piece/%s/same" % pid, {"same_%d" % i: "new" for i in range(same)})
        self.assertIn("Is that what you intend?", page)

    def confirm(self, pid, n, answer="yes"):
        return self.c.post("/piece/%s/confirm_statement" % pid, {"n": str(n), "answer": answer})

    def ask(self, form, target, own=None, words="", change=""):
        st, page = self.c.get("/ask")
        data = {"piece": "p1", "form": form, "target": option_value(page, "the heating: " + target)}
        if change:
            data["change"] = option_value(page, "the heating: " + change)
        if own is not None:
            data["own_answer"] = own
        if words:
            data["own_words"] = words
        return first_pre(self.c.post("/ask", data))

    def script(self):
        """The full session. Event numbers, worked out by hand, are in the comments."""
        c = self.c                                                       # 1 session begun
        c.post("/piece/begin", {"about": "the heating", "by": "a plumber", "leaving_out": "", "complete": COMPLETE,
                                "sources": "the manual"})                # 2 about the knowledge, 3 asked back
        base = {"holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]}
        self.statement("p1", "a blocked valve makes it cold", I.BRINGS_ABOUT,
                       dict(base, this_1=VALVE, that_1=COLD), same=2)   # 4-5 know, 6-7 kind, 8-9 asked same (two
                                                                         # new phrases), 10-11 answered, 12 taken down, 13
        self.confirm("p1", 1)                                            # 14 confirmed, 15
        self.statement("p1", "air makes it cold", I.BRINGS_ABOUT,
                       dict(base, this_1=AIR, that_1=COLD), same=1)     # 16-19, 20 asked same, 21 answered, 22 taken, 23
        self.assertIn("Change what is not right.", self.confirm("p1", 2, "not quite"))   # 24 not quite
        self.statement("p1", "air makes it cold", I.BRINGS_ABOUT,
                       dict(base, this_1=AIR, that_1=COLD, held=I.FAIRLY_SURE), revise="2")  # 25 correction, 26
        self.confirm("p1", 2, "not quite")                               # 27 not quite
        self.statement("p1", "air makes it cold", I.BRINGS_ABOUT,
                       dict(base, this_1=AIR, that_1=COLD, held=I.UNSURE), revise="2")       # 28 correction, 29
        self.confirm("p1", 2)                                            # 30 confirmed, 31
        self.statement("p1", "bleed before you refill", I.COMES_BEFORE,
                       dict(base, this_text="bleeding the radiator", that_text="refilling the system"))  # 32-35, 36, 37
        self.confirm("p1", 3)                                            # 38 confirmed, 39
        c.post("/piece/p1/know", {"said": NOT_UNDERSTOOD})               # 40 said, 41
        c.post("/piece/p1/kind", {"said": NOT_UNDERSTOOD, "kind": "none"})   # 42 none of these, 43
        c.post("/piece/p1/none", {"text": NOT_UNDERSTOOD, "about": "", "what": "kinds of thing"})  # 44 not understood
        self.statement("p1", "a broken pump makes it cold", I.BRINGS_ABOUT,
                       dict(base, this_1=PUMP, that_1=COLD), same=1)    # 45-48, 49, 50, 51 taken down (no. 4), 52
        self.confirm("p1", 4)                                            # 53 confirmed, 54
        st, page = c.get("/piece/p1/case")
        c.post("/piece/p1/given", {"case_about": "the hall radiator", "thing": option_value(page, VALVE), "so": "yes",
                                   "src": "", "new_source": "what I saw", "held": I.SURE})  # 55 case begun, 56 particular
        page = c.post("/piece/p1/confirm", {"by": "the plumber"})       # 57 piece confirmed
        self.assertIn("Review the finished piece", page)
        st, page = c.get("/piece/p1/review")
        self.assertEqual(st, 200)
        self.assertIn("This is not quite what I meant", page)
        page = c.post("/piece/p1/review", {"meant_1": "yes", "meant_2": "no", "words_2": REVIEW_WORDS,
                                           "meant_3": "yes", "words_1": "", "words_3": "", "words_4": ""})  # 58, 59, 60
        self.assertIn("Your review of 3 statements is recorded.", page)
        self.answers = [
            self.ask("isitso", COLD, own=I.FOLLOWS, words="the valve is blocked"),   # 61 own, 62 asked: FOLLOWS
            self.ask("isitso", AIR, own=I.FOLLOWS),                                  # 63 own, 64 asked: OPEN
            self.ask("whatif", VALVE, change=COLD),                                  # 65 asked: NOT_LICENSED
            self.ask("could", PUMP, own="", words="I think so"),                     # 66 own, 67 asked: FOLLOWS
            self.ask("isitso", COLD),                                                # 68 asked: FOLLOWS
        ]

    EXPECTED = {
        "coverage.reasoned": (3, [12, 22, 51]),
        "coverage.not reasoned": (1, [36]),
        "coverage.none of these": (1, [42]),
        "coverage.share": ((3, 5), [12, 22, 36, 42, 51]),
        "coverage.complete": (1, [2]),
        "fidelity.first": (3, [14, 38, 53]),
        "fidelity.revised": ((1, 2), [24, 25, 27, 28, 30]),
        "fidelity.not confirmed": (0, []),
        "fidelity.review meant": (2, [58, 60]),
        "fidelity.review not quite": (1, [59]),
        "fidelity.review left": (1, [57]),
        "reasoning.asked": (5, [62, 64, 65, 67, 68]),
        "reasoning.outcome FOLLOWS": (3, [62, 67, 68]),
        "reasoning.outcome OPEN": (1, [64]),
        "reasoning.outcome NOT_LICENSED": (1, [65]),
        "reasoning.refusals": (1, [65]),
        "reasoning.again same": (5, [62, 64, 65, 67, 68]),
        "reasoning.again different": (0, []),
        "reasoning.again not asked": (0, []),
        "practice.agree": (1, [61, 62]),
        "practice.differ": (1, [63, 64]),
        "practice.words only": (1, [66, 67]),
        "practice.not written": (2, [65, 68]),
    }

    def test_scripted_session(self):
        self.script()
        evs = self.server.studio.session.events()
        kinds = [e["event"] for e in evs]
        self.assertNotIn("error", kinds)
        self.assertEqual(len(evs), 68)
        # the questioner's own answer is recorded before the answer it is set against
        own = [e for e in evs if e["event"] == "questioner's own answer"]
        self.assertEqual([e["n"] for e in own], [61, 63, 66])
        for e in own:
            self.assertEqual(evs[e["n"]]["event"], "question asked")
            self.assertEqual(evs[e["n"]]["own_answer"], e["n"])
        path = self.server.studio.session.path
        sh = SH.make(path)
        self.assertEqual(sh.not_done, [])
        self.assertEqual(sh.figures, self.EXPECTED)
        text = sh.say()
        for line in ("Statements taken in and reasoned with: 3. Counted from events 12, 22 and 51.",
                     "Statements taken down and not reasoned with: 1. Counted from event 36.",
                     'Uses of "none of these says what I mean": 1. Counted from event 42.',
                     "The statements taken in and reasoned with are 3 of these 5 together, or 60 per cent. "
                     "Counted from events 12, 22, 36, 42 and 51.",
                     "Statements revised before being confirmed: 1, with 2 revisions in all. "
                     "Counted from events 24, 25, 27, 28 and 30.",
                     "Statements taken down and never confirmed: 0. Counted from no event.",
                     'in the practitioner\'s words, "%s".' % REVIEW_WORDS,
                     "Refusals, where the piece does not license an answer: 1. Counted from event 65.",
                     "Answers that came out byte for byte the same: 5 of 5. Counted from events 62, 64, 65, 67 and 68.",
                     "Questions where the questioner wrote no answer of their own: 2. Counted from events 65 and 68."):
            self.assertIn(line, text)
        self.assertNotIn("not done", text)
        # no handle appears in the sheet
        for t in self.server.studio.pieces["p1"].things:
            self.assertNotIn(t.handle + " ", text.replace(t.phrase, ""))
        # the page's sheet is the same text as the command's, and the home page links to it
        self.assertIn('href="/sheet"', self.c.get("/")[1])
        st, page = self.c.get("/sheet")
        self.assertEqual(st, 200)
        self.assertEqual(first_pre(page), text)
        r = run_cli(["sheet", path], cwd=self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, text)
        # a record whose answer differs from what the stored pieces give now is counted as different
        recs = SH.read_record(path)
        recs[63]["answer"]["sentences"] += " (altered)"
        self.assertEqual(recs[63]["n"], 64)
        altered = os.path.join(self.tmp.name, "altered.jsonl")
        with open(altered, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in recs))
        sh3 = SH.make(altered)
        self.assertEqual(sh3.figures["reasoning.again same"], (4, [62, 65, 67, 68]))
        self.assertEqual(sh3.figures["reasoning.again different"], (1, [64]))
        # with the case stored no longer as it stood, the questions are not asked again, and the sheet says why
        casefile = os.path.join(self.tmp.name, "pieces", "p1.case")
        with open(casefile, encoding="utf-8") as f:
            keep = f.read()
        with open(casefile, "w", encoding="utf-8", newline="\n") as f:
            f.write(keep.replace("the hall radiator", "the kitchen radiator"))
        sh4 = SH.make(path)
        self.assertEqual(sh4.figures["reasoning.again not asked"], (5, [62, 64, 65, 67, 68]))
        self.assertIn('because the case of the piece about "the heating" is stored, but not as it stood when the '
                      "question was asked.", sh4.say())
        with open(casefile, "w", encoding="utf-8", newline="\n") as f:
            f.write(keep)
        # with the stored piece gone, the questions are not asked again, and the sheet says why
        os.remove(os.path.join(self.tmp.name, "pieces", "p1.piece"))
        sh2 = SH.make(path)
        self.assertEqual(sh2.figures["reasoning.again same"], (0, []))
        self.assertEqual(sh2.figures["reasoning.again not asked"], (5, [62, 64, 65, 67, 68]))
        self.assertIn('The question of event 62 was not asked again, because the piece about "the heating" is not stored.',
                      sh2.say())

    def test_nothing_leaves_unless_asked(self):
        self.script()
        path = self.server.studio.session.path
        folder = self.tmp.name
        before = snapshot(folder)
        st, page = self.c.get("/sheet")
        self.assertEqual(st, 200)
        SH.make(path).say()
        r = run_cli(["sheet", path], cwd=folder)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(snapshot(folder), before, "producing the sheet wrote or changed a file")
        want = SH.make(path).not_taken_in_say()
        for part in ('Statement 3, taken down and not reasoned with: ',
                     '"%s"' % NOT_UNDERSTOOD, 'That this is complete: "%s"' % COMPLETE):
            self.assertIn(part, want)
        # --export PATH writes that one file and no other
        out = os.path.join(folder, "chosen.txt")
        r = run_cli(["sheet", path, "--export", out], cwd=folder)
        self.assertEqual(r.returncode, 0, r.stderr)
        after = snapshot(folder)
        self.assertEqual(sorted(set(after) - set(before)), ["chosen.txt"])
        self.assertEqual({k: v for k, v in after.items() if k != "chosen.txt"}, before)
        with open(out, encoding="utf-8") as f:
            self.assertEqual(f.read(), want)
        # the button writes the list under the working folder, and says where
        os.remove(out)
        before = snapshot(folder)
        page = self.c.post("/sheet/export", {})
        after = snapshot(folder)
        new = sorted(set(after) - set(before))
        self.assertEqual(len(new), 1)
        self.assertTrue(new[0].startswith("exports" + os.sep) and new[0].endswith("-not-taken-in.txt"), new)
        with open(os.path.join(folder, new[0]), encoding="utf-8") as f:
            self.assertEqual(f.read(), want)
        self.assertIn("The list of things not taken in is written to", html.unescape(page))

    def test_not_done(self):
        c = self.c
        c.post("/piece/begin", {"about": "the lawn", "by": "a gardener", "leaving_out": "", "complete": "",
                                "sources": "the almanac"})               # 2, 3
        base = {"holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]}
        self.statement("p1", "rain wets the lawn", I.FOLLOWS_FROM, dict(base, this_1="rain", that_1="the lawn is wet"),
                       same=2)                                           # 4-7, 8-9 asked same, 10-11 answered,
        self.confirm("p1", 1)                                            # 12 taken down, 13; 14 confirmed, 15
        c.post("/piece/p1/confirm", {"by": "the gardener"})             # 16 piece confirmed
        c.post("/piece/begin", {"about": "the hedge", "by": "a gardener", "leaving_out": "", "complete": "",
                                "sources": "the almanac"})               # 17, 18
        self.statement("p2", "frost browns the hedge", I.FOLLOWS_FROM,
                       dict(base, this_1="frost", that_1="the hedge is brown"), same=2)  # 19-22, 23-24 asked same,
                                                                         # 25-26 answered, 27 taken down, 28
        st, page = c.get("/ask")
        c.post("/ask", {"piece": "p1", "form": "isitso", "target": option_value(page, "the lawn: the lawn is wet")})  # 29
        path = self.server.studio.session.path
        sh = SH.make(path)
        self.assertEqual(sh.not_done, ["fidelity.review", "practice"])
        self.assertEqual(sh.figures, {
            "coverage.reasoned": (2, [12, 27]),
            "coverage.not reasoned": (0, []),
            "coverage.none of these": (0, []),
            "coverage.share": ((2, 2), [12, 27]),
            "coverage.complete": (0, []),
            "fidelity.first": (1, [14]),
            "fidelity.revised": ((0, 0), []),
            "fidelity.not confirmed": (1, [27]),
            "reasoning.asked": (1, [29]),
            "reasoning.outcome OPEN": (1, [29]),
            "reasoning.refusals": (0, []),
            "reasoning.again same": (1, [29]),
            "reasoning.again different": (0, []),
            "reasoning.again not asked": (0, []),
        })
        text = sh.say()
        self.assertIn("The practitioner's review of the finished piece, statement by statement: not done. "
                      "There is no figure for it.", text)
        self.assertIn("The questioner's own answers, written before the machine's was shown: not done. "
                      "There is no figure for it.", text)


class Source(unittest.TestCase):
    NETWORK = ("urllib", "http.client", "socket", "ftplib", "smtplib", "requests")

    def test_no_network_client_import_outside_server_and_tests(self):
        found = []
        for d, dirs, fs in os.walk(PKG):
            # the worked use cases are not part of the library: one of them talks to a model server on this machine
            dirs[:] = [x for x in dirs if x not in ("tests", "__pycache__", "use-cases")]
            for f in fs:
                if not f.endswith(".py") or (d == PKG and f in ("web.py", "textpage.py")):   # these two may
                    continue
                p = os.path.join(d, f)
                with open(p, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read(), p)
                for node in ast.walk(tree):
                    names = []
                    if isinstance(node, ast.Import):
                        names = [a.name for a in node.names]
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        names = [node.module] + [node.module + "." + a.name for a in node.names]
                    for n in names:
                        if any(n == m or n.startswith(m + ".") for m in self.NETWORK):
                            found.append((os.path.relpath(p, PKG), n))
        self.assertEqual(found, [])

    def test_client_refuses_every_other_address(self):
        """The text client, the one module beside the page's that may open a connection, refuses every address
        that is not this machine (another host, another port, a private address, https), and opens nothing for it."""
        import socket
        from ergoforge.textpage import TextPage, Page
        seen = []
        real = socket.create_connection

        def spy(address, *a, **k):
            seen.append(tuple(address[:2]))
            return real(address, *a, **k)
        socket.create_connection = spy
        try:
            for bad in ("http://example.org/", "http://10.0.0.1:8765/", "http://192.168.1.1/",
                        "https://127.0.0.1:8765/", "ftp://127.0.0.1/"):
                with self.assertRaises(ValueError, msg=bad):
                    TextPage(bad)
            with tempfile.TemporaryDirectory() as d:
                server = make_server(d, 0)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    port = server.server_address[1]
                    tp = TextPage("http://127.0.0.1:%d/" % port)
                    tp.show_first()
                    self.assertEqual(set(seen), {("127.0.0.1", port)})
                    n = len(seen)
                    tp.page = Page(tp.page.url, '<html><body><a href="http://example.org/">a</a>'
                                   '<a href="http://127.0.0.1:%d/">b</a><a href="http://10.0.0.1/">c</a>'
                                   '<a href="https://127.0.0.1:%d/">d</a>'
                                   '<form method="post" action="http://192.168.1.1/x"><button>e</button></form>'
                                   '</body></html>' % (port + 1, port))
                    for cmd in ("go 1", "go 2", "go 3", "go 4", "1"):
                        shown, _ = tp.typed(cmd)
                        self.assertTrue("Only a page on this machine can be opened" in shown or "leads away" in shown,
                                        (cmd, shown))
                    self.assertEqual(len(seen), n)
                finally:
                    server.shutdown()
                    server.server_close()
        finally:
            socket.create_connection = real

    CONNECTING = ("socket", "ssl", "http.client", "http.server", "urllib.request", "urllib3", "ftplib", "smtplib",
                  "requests")

    def test_sheet_loads_no_network_module(self):
        """The sheet loads no module that can open a connection. urllib.parse is left out because it only takes
        addresses apart, and on Python 3.12 and earlier the standard library's own path handling loads it."""
        code = ("import sys, json, ergoforge.sheet, ergoforge.sheet_command; "
                "print(json.dumps(sorted(m for m in sys.modules "
                "if any(m == c or m.startswith(c + '.') for c in %r))))" % (self.CONNECTING,))
        env = dict(os.environ, PYTHONPATH=ROOT)
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "[]")

    def test_help(self):
        r = run_cli(["--help"], cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("sheet", r.stdout)
        r = run_cli(["sheet", "--help"], cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--export", r.stdout)
        self.assertEqual(I.__version__, "1.0.2")


if __name__ == "__main__":
    unittest.main()
