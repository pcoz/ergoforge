# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The plain-text client shows what a person sees of the page and does
what a person can do, and nothing more.

The scripted sessions of test_page.py and test_sheet.py are run twice: as they are, over HTTP directly, and
with their HTTP client replaced by `ThroughClient`, which does every get and post as a person would, by typed commands
to the text client, from the page in front of it. The reading of a page's visible text here is this file's own
(regular expressions over the HTML) and shares no code with the client.
"""
import ast
import datetime
import difflib
import html
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse

from ergoforge import sheet as SH
from ergoforge import textpage as TPM
from ergoforge.textpage import TextPage, Page as TPage
from ergoforge.web import make_server
import test_page as IN7
import test_sheet as XS

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PKG = os.path.join(ROOT, "ergoforge")


class Cannot(AssertionError):
    """The test asked for something a person could not do from the page in front of them."""


def esc(text):
    return str(text).replace("\\", "\\\\").replace("\r\n", "\n").replace("\n", "\\n")


ROUTES = [(r"^/piece/(p\d+)/confirm$", r"/piece/\1/whole"), (r"^/piece/(p\d+)/given$", r"/piece/\1/case"),
          (r"^/piece/(p\d+)/(know|valued)$", r"/piece/\1/know"), (r"^/piece/(p\d+)/review$", r"/piece/\1/review"),
          (r"^/joint/begin$", "/joint"), (r"^/ask$", "/ask"), (r"^/(audit|open|helper)$", "/"),
          (r"^/piece/begin$", "/"), (r"^/sheet/export$", "/sheet")]


class ThroughClient:
    """Stands in for the tests' HTTP client. Each get and post is done through the text client, by typed commands,
    from the page in front of it, going there by its links where needed. It never sends what the page does not hold."""

    def __init__(self, base, transcript=None):
        self.base = base.rstrip("/")
        self.tp = TextPage(self.base + "/", transcript)
        self.typed = []
        self.arrivals = []          # (url, html, the screen shown)
        shown = self.tp.show_first()
        self.arrivals.append((self.tp.page.url, self.tp.page.html, shown))

    # doing
    def cmd(self, line):
        before = self.tp.page
        self.typed.append(line)
        shown, _ = self.tp.typed(line)
        for bad in ("That is not a command", "There is no field", "There is no link", "takes the number of",
                    "Type the number of the button", "leads away"):
            if shown.startswith(bad):
                raise AssertionError("the client refused %r: %s" % (line, shown))
        if self.tp.page is not before:
            self.arrivals.append((self.tp.page.url, self.tp.page.html, shown))
        return shown

    def path(self):
        return urllib.parse.urlsplit(self.tp.page.url).path

    def link_to(self, path):
        for k, href in enumerate(self.tp.page.links, 1):
            if urllib.parse.urlsplit(urllib.parse.urljoin(self.tp.page.url, href)).path == path:
                return k
        return None

    def forms_for(self, path):
        return [f for f in self.tp.page.forms
                if urllib.parse.urlsplit(urllib.parse.urljoin(self.tp.page.url, f.action or "")).path == path]

    # the tests' calls
    def get(self, path):
        if self.path() == path and path in ("/", "/ask", "/joint", "/sheet"):
            return 200, self.tp.page.html            # already there; these pages record nothing when opened
        if re.match(r"^/joint/j\d+$", path) and self.forms_for(path + "/correspond"):
            return 200, self.tp.page.html            # the joint's own page is the page in front
        k = self.link_to(path)
        if k is None and self.path() != "/":
            home = self.link_to("/")
            if home is not None:
                self.cmd("go %d" % home)
                if path == "/":
                    return self.tp.status, self.tp.page.html
                k = self.link_to(path)
        if k is None:
            raise Cannot("no way by links to %s from %s" % (path, self.tp.page.url))
        self.cmd("go %d" % k)
        return self.tp.status, self.tp.page.html

    def post(self, path, data):
        forms = self.forms_for(path)
        if not forms:
            for pat, to in ROUTES:
                if re.match(pat, path):
                    self.get(re.sub(pat, to, path))
                    break
            forms = self.forms_for(path)
        if not forms:
            raise Cannot("no form sending to %s on %s" % (path, self.tp.page.url))
        form = self.choose_form(forms, data)
        button = self.fill(form, data)
        if button is None:
            buttons = [f for f in self.tp.page.fields if f.kind == "button" and f.form == form.index]
            if len(buttons) != 1:
                raise Cannot("which button?")
            if self.tp.last_form == form.index:
                self.cmd("send")
            else:
                self.cmd(str(buttons[0].number))
        else:
            self.cmd(str(button))
        self.last = self.tp.page.html
        return self.tp.page.html

    def choose_form(self, forms, data):
        for f in forms:
            if all(str(data.get(c.name, c.value)) == c.value for c in f.controls if c.kind == "hidden"):
                return f
        raise Cannot("no form on the page holds the hidden values %r" % data)

    def fill(self, form, data):
        page, button = self.tp.page, None
        for name, val in data.items():
            controls = [c for c in form.controls if c.name == name]
            if not controls:
                raise Cannot("the form has no field %r" % name)
            kind = controls[0].kind
            if kind == "hidden":
                if controls[0].value != str(val):
                    raise Cannot("hidden %r is %r on the page, not %r" % (name, controls[0].value, val))
            elif kind == "button":
                hit = [c for c in controls if c.value == str(val)]
                if not hit:
                    raise Cannot("no button %s=%s" % (name, val))
                button = hit[0].field
            elif kind in ("line", "lines"):
                n = controls[0].field
                if self.tp.values.get(n, "") != str(val):
                    self.cmd("%d %s" % (n, esc(val)) if str(val) else str(n))
            elif kind == "tick":
                want = val if isinstance(val, list) else [val]
                for c in controls:
                    on = c.value in [str(x) for x in want]
                    if bool(self.tp.values.get(c.field)) != on:
                        self.cmd(str(c.field))
            elif kind == "choice":
                f = page.field(controls[0].field)
                ks = [k for k, c in enumerate(f.controls) if c.value == str(val)]
                if not ks:
                    raise Cannot("no choice %s=%s" % (name, val))
                self.cmd("%d %d" % (f.number, ks[0] + 1))
            elif kind == "list":
                c = controls[0]
                ks = [k for k, o in enumerate(c.options) if o[0] == str(val)]
                if not ks:
                    raise Cannot("no entry %s=%s in the list" % (name, val))
                self.cmd("%d %d" % (c.field, ks[0] + 1))
        return button

    def back(self):
        return self.cmd("back")


# ---------------------------------------------------------------- the visible text, read independently of the client

def visible_sentences(page):
    """The sentences of a page's visible text, in order: the title, then the body's text between tags, with the values
    shown in one-line boxes, the text in boxes of several lines, the entries of lists and the words on buttons."""
    t = re.search(r"(?is)<title>(.*?)</title>", page)
    body = re.sub(r"(?is)<head>.*?</head>", " ", page)
    body = re.sub(r"(?is)<input\b[^>]*type=[\"']hidden[\"'][^>]*>", "\x00", body)
    body = re.sub(r"(?is)<input\b[^>]*type=[\"']text[\"'][^>]*?value=\"([^\"]*)\"[^>]*>", "\x00\\1\x00", body)
    body = re.sub(r"<[^>]*>", "\x00", body)
    segs = ([t.group(1)] if t else []) + body.split("\x00")
    out = []
    for s in segs:
        s = " ".join(html.unescape(s).split())
        if s:
            out += [x for x in re.split(r"(?<=[.?!])\s+", s) if x]
    return out


def unseen_strings(page):
    """Field names, hidden values, values of choices, link and form targets (and the parts of the targets): every one
    that is not itself part of the visible text."""
    raw = set(re.findall(r"\bname=[\"']([^\"']*)[\"']", page))
    for tag in re.findall(r"(?is)<input\b[^>]*>|<option\b[^>]*>|<button\b[^>]*>", page):
        if re.search(r"type=[\"']text[\"']", tag):
            continue
        raw |= set(re.findall(r"\bvalue=[\"']([^\"']*)[\"']", tag))
    for target in re.findall(r"\b(?:href|action)=[\"']([^\"']*)[\"']", page):
        raw.add(target)
        raw |= set(x for x in target.split("/") if x)
    stream = " ".join(visible_sentences(page))
    out = set()
    for s in raw:
        s = html.unescape(s)
        if not s.strip() or s.isdigit():
            continue
        if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(s), stream):
            continue
        out.add(s)
    return out


def faithfulness_faults(page, shown):
    faults = []
    flat = " ".join(shown.split())
    pos = 0
    for s in visible_sentences(page):
        i = flat.find(s, pos)
        if i < 0:
            faults.append("not shown, or out of order: %r" % s)
            continue
        pos = i + len(s)
    for s in unseen_strings(page):
        if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(s), shown):
            faults.append("shown, though not visible on the page: %r" % s)
    return faults


# ---------------------------------------------------------------- comparing session records

def _norm(e, folders):
    e = dict(e)
    e.pop("at", None)
    e.pop("n", None)
    s = json.dumps(e, sort_keys=True, ensure_ascii=False)
    for f in folders:
        s = s.replace(json.dumps(f)[1:-1], "<folder>").replace(f, "<folder>")
    # a stored file holds its piece's identifier, which is made afresh in each run, so the digest of a
    # stored file differs from run to run; the rest of the event is compared as before
    s = re.sub(r'"form": "[0-9a-f]{64}"', '"form": "<stored form>"', s)
    # the record of an answer names the identifier of each piece, made afresh in each run likewise
    s = re.sub(r'"identifier": "[0-9a-f]{32}"', '"identifier": "<identifier>"', s)
    return re.sub(r"session-\d{4}-\d\d-\d\d-\d{6}-\d+", "<session>", s)


def compare(direct, through, folders):
    """(differences, events the person's path added, map of event numbers). Only "own_answer" holds an event number."""
    def key(e):
        return _norm(dict(e, own_answer=None) if "own_answer" in e else e, folders)
    a, b = [key(e) for e in direct], [key(e) for e in through]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    diffs, added, nmap = [], [], {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                nmap[direct[i]["n"]] = through[j]["n"]
        elif tag == "insert":
            added += through[j1:j2]
        else:
            diffs.append((tag, a[i1:i2], b[j1:j2]))
    for e in direct:
        if e.get("own_answer") is not None:
            got = [x for x in through if x["n"] == nmap.get(e["n"])]
            if not got or got[0].get("own_answer") != nmap.get(e["own_answer"]):
                diffs.append(("own answer", e["n"], got[0].get("own_answer") if got else None))
    return diffs, added, nmap


def added_are_whole_before_confirm(added, through):
    """Every added event is "whole read back" for a piece, and the next event confirms that piece."""
    by_n = {e["n"]: e for e in through}
    for e in added:
        nxt = by_n.get(e["n"] + 1, {})
        if e["event"] != "whole read back" or nxt.get("event") != "piece confirmed" or nxt.get("piece") != e["piece"]:
            return False
    return True


def run_case(cls, method, through, call=None):
    """Run one scripted session of an existing test, directly or through the client. Returns what was recorded."""
    t = cls(method)
    t.setUp()
    try:
        tc = None
        if through:
            tc = ThroughClient(t.c.base)
            t.c = tc
        failure = None
        try:
            (call or getattr(t, method))(t)
        except AssertionError as e:
            if isinstance(e, Cannot):
                raise
            failure = e
        evs = t.server.studio.session.events()
        extra = call.extra(t) if call is not None and hasattr(call, "extra") else None
        return {"events": evs, "folder": t.tmp.name, "client": tc, "failure": failure, "extra": extra,
                "path": t.server.studio.session.path}
    finally:
        t.tearDown()


def _xs_script(t):
    t.script()
    t.c.get("/sheet")
    t.c.post("/sheet/export", {})


_xs_script.extra = lambda t: {"sheet": SH.make(t.server.studio.session.path), "pieces": t.server.studio.pieces}


def _method(name):
    return lambda t: getattr(t, name)()


SCRIPTS = [(IN7.Page, "test_session", None), (IN7.Page, "test_goes_with_other_direction", None),
           (IN7.Page, "test_joiner", None), (XS.Scripted, "test_scripted_session", _xs_script),
           (XS.Scripted, "test_not_done", None)]


class Shared:
    """Each scripted session is run once directly and once through the client, and kept for the tests below."""
    runs = None

    @classmethod
    def get(cls):
        if cls.runs is None:
            cls.runs = {}
            for klass, method, call in SCRIPTS:
                c = call or _method(method)
                cls.runs[method] = (run_case(klass, method, False, c), run_case(klass, method, True, c))
        return cls.runs


# ---------------------------------------------------------------- the tests

class Faithful(unittest.TestCase):
    def test_every_page_of_the_scripts(self):
        n = 0
        for method, (_, thr) in Shared.get().items():
            for url, page, shown in thr["client"].arrivals:
                faults = faithfulness_faults(page, shown)
                self.assertEqual(faults, [], "%s, %s" % (method, url))
                n += 1
        self.assertGreater(n, 100)

    def test_the_added_flow(self):
        """The "is this the same thing?" page of a case, and that page asked again; the stale forms (StaleForms)."""
        with tempfile.TemporaryDirectory() as d:
            server = make_server(d, 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                c = ThroughClient("http://127.0.0.1:%d" % server.server_address[1])
                c.post("/piece/begin", {"about": "the garden", "by": "a gardener", "sources": "the manual"})
                c.post("/piece/p1/know", {"said": "rain wets the lawn"})
                c.post("/piece/p1/kind", {"kind": "follows from"})
                c.post("/piece/p1/parts", {"this_1": "it rains", "that_1": "the lawn is wet", "holds": "always",
                                           "held": "sure", "src": ["s1"]})
                c.post("/piece/p1/same", {"same_0": "new", "same_1": "new"})
                c.post("/piece/p1/confirm_statement", {"answer": "yes"})
                c.get("/piece/p1/case")
                page = c.post("/piece/p1/given", {"case_about": "this morning", "other": "the grass is wet",
                                                  "so": "yes", "new_source": "I looked", "held": "sure"})
                self.assertIn("Is this the same thing?", page)
                page = c.post("/piece/p1/given_same", {})
                self.assertIn("Say whether it is the same thing as one already named", html.unescape(page))
                c.post("/piece/p1/given_same", {"same": [v for v, t in re.findall(
                    r'value="([^"]*)"> ([^<]*)</label>', page) if "the lawn is wet" in t][0]})
                for url, pg, shown in c.arrivals:
                    self.assertEqual(faithfulness_faults(pg, shown), [], url)
                self.assertNotIn("error", [e["event"] for e in server.studio.session.events()])
            finally:
                server.shutdown()
                server.server_close()

    def test_the_check_can_fail(self):
        """The check finds a sentence left out and a field name shown."""
        page = ('<html><head><title>T</title></head><body><h1>T</h1><p>One. Two?</p><form method="post" action="/x">'
                '<input type="hidden" name="secret" value="hid-den"><label>Name<input type="text" name="nm"></label>'
                '<button>Go</button></form></body></html>')
        good = TPM.render(TPage("http://127.0.0.1:1/", page), TPage("http://127.0.0.1:1/", page).defaults())
        self.assertEqual(faithfulness_faults(page, good), [])
        self.assertTrue(faithfulness_faults(page, good.replace("Two?", "")))
        self.assertTrue(faithfulness_faults(page, good + " hid-den"))
        self.assertTrue(faithfulness_faults(page, good + " nm"))
        self.assertTrue(faithfulness_faults(page, good + " /x"))


def run_flow(flow, through):
    """A flow of test_page_dead_ends.py, over HTTP directly or through the client, on a page of its own."""
    import test_page_dead_ends as PD
    with tempfile.TemporaryDirectory() as d:
        server = make_server(d, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = "http://127.0.0.1:%d" % server.server_address[1]
            c = ThroughClient(base) if through else PD.Client(base)
            flow(c)
            return {"events": server.studio.session.events(), "folder": d, "client": c}
        finally:
            server.shutdown()
            server.server_close()


class DeadEndsThroughTheClient(unittest.TestCase):
    """The flows of test_page_dead_ends.py through the client: every page received is shown faithfully, and the record is
    the same, event for event, against the same flow over HTTP directly."""

    def check_flows(self, flows):
        n = 0
        for name, flow in flows:
            direct, through = run_flow(flow, False), run_flow(flow, True)
            for url, pg, shown in through["client"].arrivals:
                self.assertEqual(faithfulness_faults(pg, shown), [], "%s, %s" % (name, url))
                n += 1
            diffs, added, _ = compare(direct["events"], through["events"], [direct["folder"], through["folder"]])
            self.assertEqual(diffs, [], name)
            self.assertTrue(added_are_whole_before_confirm(added, through["events"]), (name, added))
            self.assertNotIn("error", [e["event"] for e in through["events"]], name)
        return n

    def test_the_way_back(self):
        import test_page_dead_ends as PD
        self.assertGreater(self.check_flows(PD.FLOWS_PD1), 30)

    def test_conditions(self):
        import test_page_dead_ends as PD
        flows = [("a first statement", lambda c: PD.flow_a_first_statement(c, lists={PD.RUDDER3: "several"})),
                 ("seven", PD.flow_seven)]
        self.assertGreater(self.check_flows(flows), 20)

    def test_directions(self):
        import test_page_dead_ends as PD
        self.assertGreater(self.check_flows([("directions", PD.flow_directions)]), 10)

    def test_values(self):
        import test_page_dead_ends as PD
        self.assertGreater(self.check_flows([("values", PD.flow_values)]), 10)

    def test_a_large_piece(self):
        import test_page_dead_ends as PD
        self.assertGreater(self.check_flows([("b limit", PD.flow_b_limit)]), 30)


class SameRecord(unittest.TestCase):
    def test_same_record(self):
        for method, (d, t) in Shared.get().items():
            diffs, added, _ = compare(d["events"], t["events"], [d["folder"], t["folder"]])
            self.assertEqual(diffs, [], method)
            self.assertTrue(added_are_whole_before_confirm(added, t["events"]), (method, added))
            confirms = [e for e in d["events"] if e["event"] == "piece confirmed"]
            wholes_before = [e for e in confirms if [x for x in d["events"] if x["n"] == e["n"] - 1][0]["event"]
                             != "whole read back"]
            self.assertEqual(len(added), len(wholes_before), method)
            self.assertNotIn("error", [e["event"] for e in t["events"]])
            if d["failure"] is not None:
                raise d["failure"]

    def test_stale_forms(self):
        """StaleForms through the client, with back. The two forms no page carried are not sent; the rest
        give the same pages and the same events. The order of one event differs: a person
        must confirm statement 1 before going back to answer the "same thing?" questions a second time."""
        t = IN7.StaleForms("test_stale_forms")
        t.setUp()
        try:
            t.test_stale_forms()
            direct = t.server.studio.session.events()
            folder_d = t.tmp.name
        finally:
            t.tearDown()
        with tempfile.TemporaryDirectory() as d:
            server = make_server(d, 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                c = ThroughClient("http://127.0.0.1:%d" % server.server_address[1])
                c.post("/piece/begin", {"about": "the garden", "by": "a gardener", "leaving_out": "", "complete": "",
                                        "sources": "the manual"})
                c.post("/piece/p1/know", {"said": "rain wets the lawn"})
                c.post("/piece/p1/kind", {"said": "rain wets the lawn", "kind": "brings about"})
                parts = {"kind": "brings about", "said": "rain wets the lawn", "revise": "", "this_1": "it rains",
                         "that_1": "the lawn is wet", "holds": "always", "held": "sure", "src": ["s1"]}
                page = c.post("/piece/p1/parts", parts)
                self.assertIn('name="same_1"', page)
                page = c.post("/piece/p1/same", {"same_0": "new", "same_1": "new"})
                self.assertIn("Is that what you intend?", page)
                c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "yes"})
                c.post("/piece/p1/confirm", {"by": "the gardener"})
                self.assertTrue(server.studio.pieces["p1"].confirmed)
                while not c.forms_for("/piece/p1/confirm_statement"):     # back to the read-back of statement 1
                    c.back()
                page = c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "yes"})
                self.assertIn("This piece is confirmed.", page)
                while not c.forms_for("/piece/p1/same"):                  # back to the "same thing?" page
                    c.back()
                page = c.post("/piece/p1/same", {"same_0": "new", "same_1": "new"})
                self.assertIn("There is no statement waiting for these answers.", html.unescape(page))
                while not c.forms_for("/piece/p1/parts"):                 # back to the parts page
                    c.back()
                page = c.post("/piece/p1/parts", dict(parts, holds="normally"))
                self.assertIn("This piece is confirmed.", page)
                self.assertEqual(server.studio.pieces["p1"].statement(1).holds, "always")
                through = server.studio.session.events()
                for url, pg, shown in c.arrivals:
                    self.assertEqual(faithfulness_faults(pg, shown), [], url)
                folder_t = d
            finally:
                server.shutdown()
                server.server_close()
        crafted = [e for e in direct if e["event"] == "asked back" and (
            e.get("question", "").startswith("Statement 1 is not taken down yet") or "statement 7" in e.get("question", ""))]
        self.assertEqual(len(crafted), 2)
        want = sorted(_norm(e, [folder_d]) for e in direct if e not in crafted)
        got = [e for e in through if not (e["event"] == "whole read back")]
        self.assertEqual(len(through) - len(got), 1)
        # the revision sent from the old parts page: StaleForms sends revise "1", which only a "not quite" page
        # carries; the person's old parts page carries revise "" (a new statement). Both are refused the same way.
        self.assertEqual(sorted(_norm(e, [folder_t]) for e in got), want)
        self.assertNotIn("error", [e["event"] for e in through])


class SameSheet(unittest.TestCase):
    def test_same_sheet(self):
        d, t = Shared.get()["test_scripted_session"]
        sd, st = d["extra"]["sheet"], t["extra"]["sheet"]
        text_d = sd.say().replace(d["path"], "<record>")
        text_t = st.say().replace(t["path"], "<record>")
        _, _, nmap = compare(d["events"], t["events"], [d["folder"], t["folder"]])
        # every figure equal, with every event number from 57 on one more
        self.assertEqual({n: m for n, m in nmap.items()}, {n: n + (1 if n >= 57 else 0) for n in nmap})
        mapped = {k: (v, [nmap[x] for x in ns]) for k, (v, ns) in sd.figures.items()}
        self.assertEqual(st.figures, mapped)
        self.assertEqual(st.not_done, sd.not_done)

        def renumber(text):
            return re.sub(r"(?i)(events? )(\d+(?:(?:, | and )\d+)*)",
                          lambda m: m.group(1) + re.sub(r"\d+", lambda x: str(nmap[int(x.group(0))]), m.group(2)), text)
        self.assertEqual(text_t, renumber(text_d))
        self.assertEqual(sd.figures, XS.Scripted.EXPECTED)

    @unittest.expectedFailure
    def test_strict_as_written(self):
        """An expected failure: the two sheets are not the same text, because a person must read the whole back before
        confirming it, which adds an event. test_same_sheet compares them with the event numbers matched."""
        d, t = Shared.get()["test_scripted_session"]
        self.assertEqual(d["extra"]["sheet"].say().replace(d["path"], "<record>"),
                            t["extra"]["sheet"].say().replace(t["path"], "<record>"))


def transcript_blocks(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    parts = re.split(r"^--- (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d) (typed|shown) ---\n", text, flags=re.M)
    out = []
    for i in range(1, len(parts), 3):
        out.append((parts[i], parts[i + 1], parts[i + 2].rstrip("\n")))
    return out


class Transcript(unittest.TestCase):
    def test_everything_shown_and_typed(self):
        with tempfile.TemporaryDirectory() as d:
            server = make_server(os.path.join(d, "work"), 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                tr = os.path.join(d, "t.txt")
                t = XS.Scripted("test_scripted_session")
                t.server, t.tmp = server, None
                t.c = ThroughClient("http://127.0.0.1:%d" % server.server_address[1], tr)
                t.script()
                blocks = transcript_blocks(tr)
                self.assertEqual([b[2] for b in blocks if b[1] == "typed"], t.c.typed)
                shown = [b[2] for b in blocks if b[1] == "shown"]
                self.assertEqual(len(shown), len(t.c.typed) + 1)
                screens = [s.rstrip("\n") for _, _, s in t.c.arrivals]
                pos = 0
                for s in screens:
                    pos = shown.index(s, pos) + 1
                for when, _, _ in blocks:
                    datetime.datetime.fromisoformat(when)
                self.assertEqual(blocks[0][1], "shown")
            finally:
                server.shutdown()
                server.server_close()


def _commands_of_the_script():
    d, t = Shared.get()["test_scripted_session"]
    return t["client"].typed


class TurnByTurn(unittest.TestCase):
    def _serve(self, d):
        server = make_server(os.path.join(d, "work"), 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server, "http://127.0.0.1:%d/" % server.server_address[1]

    def test_same_session(self):
        cmds = _commands_of_the_script()
        env = dict(os.environ, PYTHONPATH=ROOT, PYTHONIOENCODING="utf-8")
        results = {}
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            # at the terminal: the commands fed to standard input
            server, url = self._serve(d1)
            try:
                r = subprocess.run([sys.executable, "-B", "-m", "ergoforge.textpage", "--url", url, "--transcript",
                                    os.path.join(d1, "t.txt")], input="\n".join(cmds + ["quit"]) + "\n",
                                   cwd=d1, env=env, capture_output=True, text=True, encoding="utf-8", timeout=600)
                self.assertEqual(r.returncode, 0, r.stderr)
                results["terminal"] = (server.studio.session.events(), d1, transcript_blocks(os.path.join(d1, "t.txt")))
            finally:
                server.shutdown()
                server.server_close()
            # one command per call
            server, url = self._serve(d2)
            try:
                state = os.path.join(d2, "state.json")
                r = subprocess.run([sys.executable, "-B", "-m", "ergoforge.textpage", "--state", state, "--url", url,
                                    "--begin"], cwd=d2, env=env, capture_output=True, text=True, encoding="utf-8",
                                   timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr)
                outs = [r.stdout]
                for cmd in cmds + ["quit"]:
                    r = subprocess.run([sys.executable, "-B", "-m", "ergoforge.textpage", "--state", state, "--do", cmd],
                                       cwd=d2, env=env, capture_output=True, text=True, encoding="utf-8", timeout=600)
                    self.assertEqual(r.returncode, 0, r.stderr)
                    outs.append(r.stdout)
                results["turn"] = (server.studio.session.events(), d2, transcript_blocks(state + ".transcript.txt"))
            finally:
                server.shutdown()
                server.server_close()
            ref = Shared.get()["test_scripted_session"][1]
            for mode in ("terminal", "turn"):
                evs, folder, blocks = results[mode]
                diffs, added, _ = compare(ref["events"], evs, [ref["folder"], os.path.join(folder, "work")])
                self.assertEqual((diffs, added), ([], []), mode)
                self.assertEqual([b[2] for b in blocks if b[1] == "typed"], cmds + ["quit"], mode)

            def screens(blocks, folder):
                return [re.sub(r"session-\d{4}-\d\d-\d\d-\d{6}-\d+", "<s>", b[2].replace(folder, "<f>"))
                        for b in blocks if b[1] == "shown"]
            self.assertEqual(screens(results["terminal"][2], d1), screens(results["turn"][2], d2))
            # what each call printed is what its transcript holds
            turn_shown = [b[2] for b in results["turn"][2] if b[1] == "shown"]
            self.assertEqual([o.rstrip("\n") for o in outs], turn_shown)

    def test_serve_turn_by_turn(self):
        """--serve with --begin starts the page as a process of its own; quit stops it."""
        env = dict(os.environ, PYTHONPATH=ROOT, PYTHONIOENCODING="utf-8")
        with tempfile.TemporaryDirectory() as d:
            state = os.path.join(d, "s.json")
            run = lambda *a: subprocess.run([sys.executable, "-B", "-m", "ergoforge.textpage", "--state", state] + list(a),
                                            cwd=d, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
            r = run("--serve", "--folder", os.path.join(d, "work"), "--begin")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("A practitioner", r.stdout)
            with open(state, encoding="utf-8") as f:
                pid = json.load(f)["served"]
            self.assertTrue(pid)
            r = run("--do", "1 the lawn")
            self.assertIn('[1] What is this about? [box for one line: "the lawn"]', r.stdout)
            r = run("--do", "quit")
            self.assertIn("Ended.", r.stdout)
            with open(state, encoding="utf-8") as f:
                self.assertIsNone(json.load(f)["served"])
            import time
            with open(state, encoding="utf-8") as f:
                url = json.load(f)["start"]
            for _ in range(50):
                try:
                    TPM.page_fetch(url, TPM.page_origin(url))
                except OSError:
                    break
                time.sleep(0.1)
            else:
                self.fail("the page was still served after quit")

    def test_serve_at_the_terminal(self):
        env = dict(os.environ, PYTHONPATH=ROOT, PYTHONIOENCODING="utf-8")
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, "-B", "-m", "ergoforge.textpage", "--serve", "--folder",
                                os.path.join(d, "work"), "--transcript", os.path.join(d, "t.txt")],
                               input="1 the lawn\n2 a gardener\n5 the almanac\nsend\nquit\n", cwd=d, env=env,
                               capture_output=True, text=True, encoding="utf-8", timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("the lawn: one thing known, at a time", r.stdout)
            sessions = os.listdir(os.path.join(d, "work", "sessions"))
            self.assertEqual(len(sessions), 1)


class NothingElse(unittest.TestCase):
    def test_imports(self):
        with open(os.path.join(PKG, "textpage.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found += [(a.name, 0) for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                found.append((node.module or "", node.level, tuple(a.name for a in node.names)))
        for item in found:
            name, level = item[0], item[1]
            if level == 0:
                self.assertIn(name.split(".")[0], sys.stdlib_module_names, name)
                # the client's connection is made in its own module, so its network
                # imports are allowed; test_sheet.Source allows exactly web.py and textpage.py
            else:
                self.assertEqual(name, "web", item)
                self.assertTrue(set(item[2]) <= {"make_server"}, item)

    def test_connections(self):
        seen = []
        real = socket.create_connection

        def spy(address, *a, **k):
            seen.append(tuple(address[:2]))
            return real(address, *a, **k)
        socket.create_connection = spy
        try:
            with tempfile.TemporaryDirectory() as d:
                server = make_server(d, 0)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    port = server.server_address[1]
                    t = XS.Scripted("test_scripted_session")
                    t.server = server
                    t.c = ThroughClient("http://127.0.0.1:%d" % port)
                    t.script()
                    self.assertTrue(seen)
                    self.assertEqual(set(seen), {("127.0.0.1", port)})
                    # a link to another place is not followed, and nothing is opened
                    n = len(seen)
                    tp = t.c.tp
                    tp.page = TPage(tp.page.url, '<html><body><a href="http://example.org/">away</a>'
                                    '<a href="http://127.0.0.1:%d/">other port</a></body></html>' % (port + 1))
                    self.assertIn("Only a page on this machine can be opened", tp.typed("go 1")[0])
                    self.assertIn("leads away", tp.typed("go 2")[0])
                    self.assertEqual(len(seen), n)
                finally:
                    server.shutdown()
                    server.server_close()
        finally:
            socket.create_connection = real
        for bad in ("http://example.org/", "https://127.0.0.1:8765/", "http://10.0.0.1:8765/"):
            with self.assertRaises(ValueError):
                TextPage(bad)


if __name__ == "__main__":
    unittest.main()
