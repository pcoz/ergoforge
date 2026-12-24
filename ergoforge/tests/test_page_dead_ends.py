# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The page used by two people from start to finish, with no point from which they cannot go on.

Two sessions, a bosun's and an officer of the day's, are entered through the page by a driver that answers whatever the
page asks next, as each test says. The driver works with the plain HTTP client below and with the text client's
`ThroughClient` (tests/test_text_page.py), which does every get and post from the page in front of it.
"""
import html
import os
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

import ergoforge as I
from ergoforge.web import make_server


class Client:
    def __init__(self, base):
        self.base = base

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path) as r:
                return r.status, r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8")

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
        try:
            with urllib.request.urlopen(self.request(path, data)) as r:
                self.status = r.status
                return r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            self.status = e.code
            return e.read().decode("utf-8")


def text(page):
    return html.unescape(page)


def links(page):
    """(target, visible text) of every link on a page."""
    return [(html.unescape(h), " ".join(html.unescape(re.sub(r"<[^>]*>", "", t)).split()))
            for h, t in re.findall(r'<a href="([^"]*)">(.*?)</a>', page, re.S)]


def radios(page, name_re):
    """(name, value, visible text) of the round buttons whose name matches."""
    return [(n, html.unescape(v), " ".join(html.unescape(t).split()))
            for n, v, t in re.findall(r'<input type="radio" name="(%s)" value="([^"]*)"[^>]*>([^<]*)</label>' % name_re,
                                      page)]


def pre_texts(page):
    return [html.unescape(x) for x in re.findall(r"<pre>(.*?)</pre>", page, re.S)]


class Driver:
    """Enters statements through the page and answers what it asks next. `c` is a Client or a ThroughClient."""

    def __init__(self, c, pid="p1"):
        self.c, self.pid = c, pid
        self.asked = []             # (what was asked, the phrase or number) in order, for the tests to check

    def begin(self, about, by, leaving_out="", complete="", sources=""):
        return self.c.post("/piece/begin", {"about": about, "by": by, "leaving_out": leaving_out,
                                            "complete": complete, "sources": sources})

    def statement(self, said, kind, parts, lists=None, same=None, other_way="no", list_default="one"):
        """Say a statement and answer until it is read back. `lists`: phrase -> "one", "several" or a list of parts;
        `same`: phrase -> "new" or the text of the thing it is the same as. Returns the read-back page."""
        pid, c = self.pid, self.c
        c.post("/piece/%s/know" % pid, {"said": said})
        page = c.post("/piece/%s/kind" % pid, {"said": said, "kind": kind})
        assert "The parts of what you know" in page, page[:3000]
        return self.parts(said, kind, parts, page, "", lists, same, other_way, list_default)

    def parts(self, said, kind, parts, page, revise, lists=None, same=None, other_way="no", list_default="one"):
        pid, c = self.pid, self.c
        data = dict(parts, kind=kind, said=said, revise=revise)
        if 'name="other_way"' in page and "other_way" not in data:
            data["other_way"] = other_way
        # room for every condition given
        while True:
            wanted = [k for k in data if re.match(r"^(this|that|among|except)_\d+$", k)]
            missing = [k for k in wanted if 'name="%s"' % k not in page]
            if not missing:
                break
            assert 'name="more"' in page, "no room for %s" % missing
            keep = {k: v for k, v in data.items() if 'name="%s"' % k in page}
            page = c.post("/piece/%s/parts" % pid, dict(keep, more="1"))
            self.asked.append(("more room", None))
        page = c.post("/piece/%s/parts" % pid, data)
        return self.answer(page, lists or {}, same or {}, list_default)

    def answer(self, page, lists, same, list_default="one"):
        pid, c = self.pid, self.c
        for _ in range(10):
            if 'name="list_0"' in page:
                data = {}
                for i in sorted({int(n[5:]) for n, _, _ in radios(page, r"list_\d+")}):
                    ph = html.unescape(re.findall(r'<div class="part" id="list-%d"><p>[^<]*<i>([^<]*)</i>' % i, page)[0])
                    ans = lists.get(ph, list_default)
                    self.asked.append(("one or several", ph))
                    if isinstance(ans, list):
                        data["list_%d" % i] = "mine"
                        data["split_%d" % i] = "\n".join(ans)
                    else:
                        data["list_%d" % i] = ans
                page = c.post("/piece/%s/list" % pid, data)
                continue
            if 'name="same_0"' in page:
                data = {}
                for i in sorted({int(n[5:]) for n, _, _ in radios(page, r"same_\d+")}):
                    ph = html.unescape(re.findall(r'<p>Is <i>([^<]*)</i> the same thing as one already named\?</p>',
                                                  page)[i])
                    want = same.get(ph, "new")
                    self.asked.append(("same thing", ph))
                    if want == "new":
                        data["same_%d" % i] = "new"
                    else:
                        hit = [v for n, v, t in radios(page, "same_%d" % i) if t == "Yes, the same as: %s" % want]
                        assert hit, "no offer %r for %r" % (want, ph)
                        data["same_%d" % i] = hit[0]
                page = c.post("/piece/%s/same" % pid, data)
                continue
            break
        assert "Is that what you intend?" in page, page[:3000]
        return page

    def numbers(self, page):
        return re.findall(r"name='n' value='([^']*)'", page)[-1]

    def confirm(self, page, directions="yes"):
        """Answer Yes to the read-back on `page`, saying of each direction of a definition that it is meant."""
        data = {"n": self.numbers(page), "answer": "yes"}
        for n, _, _ in radios(page, r"dir_\d+(?:_\d+)?"):
            data[n] = directions
        return self.c.post("/piece/%s/confirm_statement" % self.pid, data)

    def not_understood(self, said):
        pid, c = self.pid, self.c
        c.post("/piece/%s/know" % pid, {"said": said})
        c.post("/piece/%s/kind" % pid, {"said": said, "kind": "none"})
        return c.post("/piece/%s/none" % pid, {"text": said, "about": "", "what": "kinds of thing"})

    def confirm_whole(self, by):
        """Read back the whole, as a person must before confirming it, and confirm it."""
        self.c.get("/piece/%s/whole" % self.pid)
        return self.c.post("/piece/%s/confirm" % self.pid, {"by": by})

    def remove(self, n, first="yes"):
        """From the read-back of statement n (the page in front), ask to remove it and answer the second question."""
        page = self.c.post("/piece/%s/confirm_statement" % self.pid, {"n": str(n), "answer": "remove"})
        assert "Do you want to remove statement %d?" % n in text(page), page[:2000]
        return self.c.post("/piece/%s/remove_statement" % self.pid, {"n": str(n), "sure": first})


# ---------------------------------------------------------------- the bosun of a sailing club

A_BEGIN = dict(
    about="Whether a club dinghy may go out: whether a boat is fit and has been passed at the morning check",
    by="The bosun of Hallow Creek Sailing Club, who checks the club's dinghies every session morning",
    leaving_out="Whether the session runs at all, and who may sail in what wind (the officer of the day's business)\n"
                "Which boat suits which sailor (Topper 3 is only a preference, not a rule)",
    complete="A boat has been passed only if it is chalked up on the board in the dinghy park; the board is the whole list",
    sources="The club's boat book\nThe makers' handbooks for the Lasers and the Toppers\nMy own twelve years of doing this")

HULL, GOOD, RUDDER3, FIT = ("the hull is sound", "the buoyancy is good",
                            "the rudder is sound, the bung is in, and the ropes are sound", "the boat is fit to go out")
PASSED, GOES = "I have passed the boat at the morning check that day", "the boat goes out"
BAG, LEAKS, WATER = "a buoyancy bag is torn or flat", "a buoyancy tank leaks", "there is water in a buoyancy tank"
WAYFARER = "the boat is Wayfarer 1 or Wayfarer 2 and the water in the tank is no more than about a cupful"
CRACKED, SOUND, SPARE = "the rudder has a cracked fitting", "the rudder is sound", "I have fitted the spare rudder in its place"
UNCOVERED, RAIN, UNSAFE = "the boat is left uncovered in rain overnight", "the hull has rainwater in it", "the boat is unsafe"

_S = {"held": I.SURE, "holds": I.ALWAYS}
A_STATEMENTS = [
    ("A boat is fit to go out when five things are right: the hull is sound, the buoyancy is good, the rudder is sound, "
     "the bung is in, and the ropes are sound. If any one of the five is wrong, the boat is not fit.", I.DEFINED_AS,
     dict(_S, this_1=HULL, this_2=GOOD, this_3=RUDDER3, that_1=FIT, src=["s1", "s3"])),
    ("No club boat goes out unless I have passed it at the morning check that day.", I.REQUIRED_FOR,
     dict(_S, this_1=PASSED, that_1=GOES, src=["s3"])),
    ("I pass every boat that I find fit, and I pass nothing that isn't fit.", I.DEFINED_AS,
     dict(_S, this_1=FIT, that_1=PASSED, src=["s3"])),
    ("A buoyancy bag that is torn or flat means the buoyancy is not good. There is no exception to that.",
     I.SUFFICIENT_FOR, dict(_S, this_1=BAG, that_1=GOOD, that_1_not="1", src=["s3"])),
    ("A buoyancy tank that leaks means the buoyancy is not good. There is no exception to that.", I.SUFFICIENT_FOR,
     dict(_S, this_1=LEAKS, that_1=GOOD, that_1_not="1", src=["s3"])),
    ("Water in a buoyancy tank normally means the tank is leaking. The exception is the two old Wayfarers, Wayfarer 1 "
     "and Wayfarer 2: up to about a cupful in a tank is nothing, not a leak. More than a cupful, and it is treated "
     "like any other boat.", I.SUFFICIENT_FOR,
     dict(this_1=WATER, that_1=LEAKS, except_1=WAYFARER, if_unknown_1=I.TAKE_AS_NOT, holds=I.NORMALLY,
          held=I.FAIRLY_SURE, src=["s3"])),
    ("A rudder with a cracked fitting is not sound. The exception is when I have fitted the spare rudder in its place; "
     "then the rudder is sound. If I cannot tell which rudder is on a boat, I do not take it that the spare is on: I "
     "leave the question until I have looked.", I.SUFFICIENT_FOR,
     dict(_S, this_1=CRACKED, that_1=SOUND, that_1_not="1", except_1=SPARE, if_unknown_1=I.HOLD_BACK, src=["s3"])),
    ("When I have fitted the spare rudder in place of a rudder with a cracked fitting, the rudder is sound.",
     I.SUFFICIENT_FOR, dict(_S, this_1=SPARE, that_1=SOUND, src=["s3"])),
    ("A boat left uncovered in rain overnight fills with rainwater in the hull. That makes it heavy and slow, but it "
     "does not make it unsafe, and I bail it out before I pass it.", I.BRINGS_ABOUT,
     dict(this_1=UNCOVERED, that_1=RAIN, holds=I.NORMALLY, held=I.SURE, src=["s3"])),
    ("Rainwater in the hull makes the boat heavy and slow, but it does not make it unsafe.", I.SUFFICIENT_FOR,
     dict(_S, this_1=RAIN, that_1=UNSAFE, that_1_not="1", src=["s3"])),
]
A_TOPPER = ("Topper 3 is a sulker. There is nothing wrong with it and it passes every check, but it fights you on a "
            "reach, and beginners in it end up in the water. I would rather it went to someone who has sailed it "
            "before. That is not a rule, and I would not stop anyone taking it.")
A_BY = "the bosun"


def replay_a(d, lists=None):
    """The bosun's session to a refusal: statements 1 to 10 (8 read back and left), the remark, 11 (8 again), confirmed;
    then "I confirm the whole". Returns the page that answers it."""
    d.begin(**A_BEGIN)
    for k, (said, kind, parts) in enumerate(A_STATEMENTS, 1):
        page = d.statement(said, kind, parts, lists=lists)
        if k != 8:
            d.confirm(page)
    d.not_understood(A_TOPPER)
    said, kind, parts = A_STATEMENTS[7]
    d.confirm(d.statement(said, kind, parts, lists=lists))
    return d.confirm_whole(A_BY)


class Served(unittest.TestCase):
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

    def events(self):
        return self.server.studio.session.events()

    def assertNoError(self):
        self.assertNotIn("error", [e["event"] for e in self.events()])




def statement_link(page, n):
    """The links of a page that lead to statement n alone, by their visible words."""
    return [h for h, t in links(page) if re.search(r"\bstatement %d\b" % n, t, re.I)]


# ---------------------------------------------------------------- flows, run over HTTP directly and through the client

def flow_a_confirm(c):
    """The whole refused; one step to statement 8; Yes; the whole confirmed."""
    d = Driver(c)
    refusal = replay_a(d)
    hits = statement_link(refusal, 8)
    assert len(hits) == 1, "the refusal page has no single link to statement 8"
    st, alone = c.get(hits[0])
    confirmed = d.confirm(alone)
    done = d.confirm_whole(A_BY)
    return {"refusal": refusal, "alone": alone, "confirmed": confirmed, "done": done}


def flow_a_remove(c):
    """The other way: from the refusal, statement 8 (the duplicate) removed, after a first "No, keep it"."""
    d = Driver(c)
    refusal = replay_a(d)
    c.get(statement_link(refusal, 8)[0])
    kept = d.remove(8, "no")
    removed = d.remove(8)
    done = d.confirm_whole(A_BY)
    return {"refusal": refusal, "kept": kept, "removed": removed, "done": done}


GARDEN = dict(about="the garden", by="a gardener", sources="the manual")
_G = {"holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]}


def flow_sheet(c):
    """A removal and a change after confirmation. The event numbers, worked out by hand, are in the
    comments."""
    d = Driver(c)                                                         # 1 session begun
    d.begin(**GARDEN)                                                     # 2 about the knowledge, 3 asked back
    d.confirm(d.statement("rain wets the lawn", I.FOLLOWS_FROM,
                          dict(_G, this_1="it rains", that_1="the lawn is wet")))
    # 4 said, 5 asked, 6 kind chosen, 7 asked, 8-9 asked same, 10-11 answered, 12 taken down (no. 1), 13 asked;
    # 14 confirmed, 15 asked
    d.confirm(d.statement("frost browns the hedge", I.FOLLOWS_FROM,
                          dict(_G, this_1="it freezes", that_1="the hedge is brown")))
    # 16-19, 20-21 asked same, 22-23 answered, 24 taken down (no. 2), 25; 26 confirmed, 27
    d.statement("rain fills the pond", I.BRINGS_ABOUT, dict(_G, this_1="it rains", that_1="the pond is full"))
    # 28-31, 32 asked same, 33 answered, 34 taken down (no. 3), 35 asked; left unanswered
    c.get("/piece/p1/whole")                                              # 36 whole read back
    st, page = c.get("/piece/p1/statement/1")                             # 37 asked back (read back alone)
    page = c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "not quite"})   # 38 not quite
    page = d.parts("rain wets the lawn", I.FOLLOWS_FROM, dict(_G, this_1="it rains", that_1="the lawn is wet",
                                                              holds=I.NORMALLY), page, "1")
    # 39 correction, 40 asked back
    after_change = page
    d.confirm(page)                                                       # 41 confirmed, 42 asked back
    c.get("/piece/p1/whole")                                              # 43 whole read back
    c.get("/piece/p1/statement/3")                                        # 44 asked back
    removed = d.remove(3)                                                 # 45 asked back, 46 removed, 47 asked back
    done = d.confirm_whole("the gardener")                                # 48 whole read back, 49 piece confirmed
    return {"after_change": after_change, "removed": removed, "done": done}


SHEET_EXPECTED = {
    "coverage.reasoned": (2, [12, 24]),
    "coverage.not reasoned": (0, []),
    "coverage.none of these": (0, []),
    "coverage.share": ((2, 2), [12, 24]),
    "coverage.complete": (0, []),
    "fidelity.first": (1, [26]),
    "fidelity.revised": ((1, 1), [14, 38, 39, 41]),
    "fidelity.not confirmed": (0, []),
    "fidelity.removed": (1, [34, 46]),
    "reasoning.asked": (0, []),
    "reasoning.refusals": (0, []),
}

FLOWS_PD1 = [("a confirm", flow_a_confirm), ("a remove", flow_a_remove), ("sheet", flow_sheet)]


class WayBack(Served):
    """A refusal always leads on: over HTTP directly here, and through the text client in tests/test_text_page.py,
    class DeadEndsThroughTheClient."""

    def test_a_dead_end_confirm(self):
        got = flow_a_confirm(self.c)
        self.assertIn("Statement 8 has not been read back and confirmed.", text(got["refusal"]))
        p = self.server.studio.pieces["p1"]
        alone = got["alone"]
        self.assertIn(p.statement(8).say(), pre_texts(alone))
        self.assertIn(p.statement(8).means(), pre_texts(alone))
        for word in ("Yes", "Not quite", "Remove it"):
            self.assertIn(">%s</button>" % word, alone)
        self.assertIn("Statement 8 is confirmed.", text(got["confirmed"]))
        self.assertIn("Confirmed by the bosun, and stored.", text(got["done"]))
        self.assertTrue(p.confirmed)
        self.assertEqual(I.Piece.read(os.path.join(self.tmp.name, "pieces", "p1.piece")), p)
        self.assertNoError()

    def test_a_dead_end_remove(self):
        got = flow_a_remove(self.c)
        self.assertIn("Nothing is removed.", text(got["kept"]))
        self.assertIn("Statement 8 is removed. The other statements keep their numbers, so there is no statement 8 now.",
                      text(got["removed"]))
        p = self.server.studio.pieces["p1"]
        self.assertEqual([s.number for s in p.statements], [1, 2, 3, 4, 5, 6, 7, 9, 10, 11])
        self.assertIn("Confirmed by the bosun, and stored.", text(got["done"]))
        self.assertEqual(I.Piece.read(os.path.join(self.tmp.name, "pieces", "p1.piece")), p)
        evs = self.events()
        removed = [e for e in evs if e["event"] == "statement removed"]
        self.assertEqual([(e["number"], e["statement"]["number"]) for e in removed], [(8, 8)])
        self.assertEqual([e["number"] for e in evs if e["event"] == "removal declined"], [[8]])
        asked = [e["question"] for e in evs if e["event"] == "asked back"]
        self.assertEqual(asked.count("Do you want to remove statement 8?"), 2)
        self.assertNoError()

    def test_b_whole_links_and_a_confirmed_statement_changed(self):
        c, d = self.c, Driver(self.c)
        d.begin(**GARDEN)
        d.confirm(d.statement("rain wets the lawn", I.FOLLOWS_FROM, dict(_G, this_1="it rains", that_1="the lawn is wet")))
        d.statement("frost browns the hedge", I.FOLLOWS_FROM, dict(_G, this_1="it freezes", that_1="the hedge is brown"))
        st, page = c.get("/piece/p1/whole")
        self.assertEqual([t for h, t in links(page) if "/statement/" in h],
                         ["Statement 1", "Statement 2"])
        self.assertIn("Statement 1, confirmed", text(re.sub(r"<[^>]*>", "", page)))
        self.assertIn("Statement 2, not yet confirmed", text(re.sub(r"<[^>]*>", "", page)))
        st, page = c.get("/piece/p1/statement/1")
        self.assertIn("You confirmed it before.", text(page))
        page = c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "not quite"})
        self.assertIn("Change what is not right.", page)
        self.assertIn('value="it rains"', page)
        page = d.parts("rain wets the lawn", I.FOLLOWS_FROM, dict(_G, this_1="it rains", that_1="the lawn is wet",
                                                                  holds=I.NORMALLY), page, "1")
        p = self.server.studio.pieces["p1"]
        self.assertEqual(p.statement(1).holds, I.NORMALLY)
        self.assertFalse(p.statement(1).confirmed)
        self.assertIn(p.statement(1).say(), pre_texts(page))
        st, page = c.get("/piece/p1/statement/2")
        d.confirm(page)
        page = d.confirm_whole("the gardener")
        self.assertIn("Statement 1 has not been read back and confirmed.", text(page))
        self.assertEqual(len(statement_link(page, 1)), 1)
        self.assertEqual(statement_link(page, 2), [])
        st, page = c.get(statement_link(page, 1)[0])
        d.confirm(page)
        self.assertIn("Confirmed by the gardener, and stored.", text(d.confirm_whole("the gardener")))
        self.assertNoError()

    def test_c_removal_numbers_and_remarks(self):
        c, d = self.c, Driver(self.c)
        d.begin(**GARDEN)
        d.confirm(d.statement("rain wets the lawn", I.FOLLOWS_FROM, dict(_G, this_1="it rains", that_1="the lawn is wet")))
        page = d.statement("frost browns the hedge", I.FOLLOWS_FROM, dict(_G, this_1="it freezes", that_1="the hedge is brown"))
        c.post("/piece/p1/know", {"said": "the hedge sulks"})
        c.post("/piece/p1/kind", {"said": "the hedge sulks", "kind": "none"})
        c.post("/piece/p1/none", {"text": "the hedge sulks", "about": "2", "what": "kinds of thing"})
        st, page = c.get("/piece/p1/statement/2")
        page = d.remove(2)                                  # removed: the last statement taken down
        self.assertIn("Statement 2 is removed.", text(page))
        self.assertIn('"the hedge sulks"   (about statement 2, which you removed)', pre_texts(page)[0])
        page = d.statement("the pond fills with rain", I.BRINGS_ABOUT, dict(_G, this_1="it rains", that_1="the pond is full"))
        p = self.server.studio.pieces["p1"]
        self.assertEqual([s.number for s in p.statements], [1, 3])     # 2 is never given again
        self.assertIn("name='n' value='3'", page)
        # a removal asked from the read-back given at once, and a change sent for a statement since removed
        page = c.post("/piece/p1/confirm_statement", {"n": "3", "answer": "not quite"})
        c.post("/piece/p1/confirm_statement", {"n": "3", "answer": "remove"})
        c.post("/piece/p1/remove_statement", {"n": "3", "sure": "yes"})
        page = c.post("/piece/p1/parts", dict(_G, kind=I.BRINGS_ABOUT, said="the pond fills with rain", revise="3",
                                              this_1="it rains", that_1="the pond is full"))
        self.assertIn("There is no statement 3 in this piece to change, so nothing is changed.", text(page))
        self.assertEqual([s.number for s in p.statements], [1])
        page = c.post("/piece/p1/remove_statement", {"n": "3", "sure": "yes"})
        self.assertIn("There is no statement 3 in this piece to remove.", text(page))
        st, page = c.get("/piece/p1/statement/3")
        self.assertIn("There is no statement 3 in this piece.", text(page))
        self.assertNoError()

    def test_d_nothing_after_confirmation(self):
        c, d = self.c, Driver(self.c)
        d.begin(**GARDEN)
        rb = d.statement("rain wets the lawn", I.FOLLOWS_FROM, dict(_G, this_1="it rains", that_1="the lawn is wet"))
        d.confirm(rb)
        d.confirm_whole("the gardener")
        p = self.server.studio.pieces["p1"]
        before = p.to_data()
        for path, data in (("/piece/p1/confirm_statement", {"n": "1", "answer": "remove"}),
                           ("/piece/p1/remove_statement", {"n": "1", "sure": "yes"}),
                           ("/piece/p1/remove_statement", {"n": "9", "sure": "yes"}),
                           ("/piece/p1/parts", dict(_G, kind=I.FOLLOWS_FROM, said="x", revise="9", this_1="a", that_1="b"))):
            page = c.post(path, data)
            self.assertEqual(c.status, 200)
            self.assertIn("This piece is confirmed.", text(page), path)
        st, page = c.get("/piece/p1/statement/1")
        self.assertEqual(st, 200)
        self.assertIn("This piece is confirmed, so its statements cannot be changed here.", text(page))
        st, page = c.get("/piece/p1/whole")
        self.assertEqual([h for h, t in links(page) if "/statement/" in h], [])
        self.assertEqual(p.to_data(), before)
        self.assertNoError()

    def test_e_sheet(self):
        from ergoforge import sheet as SH
        got = flow_sheet(self.c)
        self.assertIn("Confirmed by the gardener, and stored.", text(got["done"]))
        evs = self.events()
        self.assertEqual(len(evs), 49)
        self.assertEqual([e["event"] for e in evs if e["n"] in (37, 38, 39, 44, 45, 46)],
                         ["asked back", "not quite", "correction", "asked back", "asked back", "statement removed"])
        sh = SH.make(self.server.studio.session.path)
        self.assertEqual(sh.figures, SHEET_EXPECTED)
        self.assertEqual(sh.not_done, ["fidelity.review", "practice"])
        self.assertIn("Statements taken down and then removed by the practitioner: 1. They are counted in no other "
                      "figure. Counted from events 34 and 46.", sh.say())
        self.assertNoError()



# ---------------------------------------------------------------- the officer of the day of the same club

B_BEGIN = dict(
    about="Whether a sailor may launch at Hallow Creek Sailing Club",
    by="An officer of the day at Hallow Creek Sailing Club, nine seasons running the session from the clubhouse",
    leaving_out="Any particular day or any particular sailor\nHow the bosun decides whether a boat is fit to be cleared",
    complete="A boat is cleared only if the bosun has chalked it up on the board; a junior has consent only if the "
             "parent's form is on file in the office",
    sources="The club's sailing instructions\nThe wind meter on the clubhouse roof\nThe tide table\n"
            "My nine seasons of experience as officer of the day")
B_GRADE = ("the sailor's grade on the day sheet", ["beginner", "junior", "club sailor"])
OPEN_, ORDER, WITHIN, LAUNCH = ("the session is open",
                                "the sailor is in order: signed on the day sheet, wearing a buoyancy aid, and their boat cleared",
                                "the wind is within the sailor's limit", "the sailor may launch")
EBB = "the sailor is a beginner, it is a spring tide, the ebb is past half, and no instructor is going out with them"
SIGNED, AID, CLEARED = ("the sailor is signed on the day sheet", "the sailor is wearing a buoyancy aid",
                        "the sailor's boat is cleared")
FLAG, SAFETY, THUNDER = ("the flag is up on the clubhouse mast", "the safety boat is on the water with its driver",
                         "there is thunder or lightning")
BEGINNER, JUNIOR, CLUB = "the sailor is a beginner", "the sailor is a junior", "the sailor is a club sailor"
UNDER16, CONSENT = "the sailor is under sixteen", "a parent's consent form for the sailor is on file in the office"
CHALKED = "the bosun has chalked the sailor's boat up on the board in the dinghy park"
F4, F5 = "the wind as I count it is force 4 or less", "the wind as I count it is force 5"
B_STATEMENTS = [
    ("A sailor may launch when all five of these are in order: the session is open; they are signed on the day sheet; "
     "they are wearing a buoyancy aid; their boat is cleared; and the wind is within their limit. If any one of the "
     "five is not in order, they may not launch. That is the club's sailing instructions.", I.SUFFICIENT_FOR,
     dict(_S, this_1=OPEN_, this_2=ORDER, this_3=WITHIN, that_1=LAUNCH, except_1=EBB, if_unknown_1=I.HOLD_BACK,
          src=["s1"])),
    ("When a sailor is signed on the day sheet, wearing a buoyancy aid, and their boat is cleared, I count them in "
     "order on their own side (my way of grouping three of the five things in the sailing instructions).",
     I.SUFFICIENT_FOR, dict(_S, this_1=SIGNED, this_2=AID, this_3=CLEARED, that_1=ORDER, src=["s1"])),
    ("If any one of the five is not in order (session open, signed on, buoyancy aid, boat cleared, wind within limit), "
     "the sailor may not launch. Each of the five is needed. Club's sailing instructions.", I.REQUIRED_FOR,
     dict(_S, this_1=OPEN_, this_2=WITHIN, this_3=SIGNED, that_1=LAUNCH, src=["s1"])),
    ("The other two of the five: without a buoyancy aid, or without the boat cleared, the sailor may not launch.",
     I.REQUIRED_FOR, dict(_S, this_1=AID, this_2=CLEARED, that_1=LAUNCH, src=["s1"])),
    ("The session is open when the flag is up on the clubhouse mast. I hoist it to open the session and lower it to "
     "close it.", I.DEFINED_AS,
     dict(_S, this_1=FLAG, that_1=OPEN_, new_source="How I run the session: I hoist the flag to open it and lower it "
                                                     "to close it")),
    ("The session is never open without the safety boat on the water with its driver. No exception.", I.REQUIRED_FOR,
     dict(_S, this_1=SAFETY, that_1=OPEN_, src=["s1"])),
    ("If there is thunder or lightning, the session is closed. Always.", I.SUFFICIENT_FOR,
     dict(_S, this_1=THUNDER, that_1=OPEN_, that_1_not="1", src=["s1"])),
    ("Everyone on the day sheet is graded as one of three: beginner, junior or club sailor, and only one.", I.ONE_OF,
     dict(_S, among_1=BEGINNER, among_2=JUNIOR, among_3=CLUB,
          new_source="How the day sheet is kept: each sailor graded as one of three")),
    ("A junior is anyone under sixteen.", I.DEFINED_AS, dict(_S, this_1=UNDER16, that_1=JUNIOR, src=["s6"])),
    ("A junior also needs a parent's consent form on file in the office; without it they may not launch, whatever "
     "else is in order.", I.SUFFICIENT_FOR,
     dict(_S, this_1=JUNIOR, this_2=CONSENT, this_2_not="1", that_1=LAUNCH, that_1_not="1", src=["s1"])),
    ("A boat is cleared when the bosun has chalked it up on the board in the dinghy park. I do not check boats myself; "
     "the board is how I know.", I.DEFINED_AS,
     dict(_S, this_1=CHALKED, that_1=CLEARED,
          new_source="The bosun's board in the dinghy park (checking boats is the bosun's job)")),
    ("Beginners and juniors may sail up to force 4 on the wind meter on the clubhouse roof. Above that, they are not "
     "within their limit. Sailing instructions.", I.SUFFICIENT_FOR,
     dict(_S, this_1=BEGINNER, this_2=F4, that_1=WITHIN, src=["s1", "s2"])),
    ("Juniors may sail up to force 4 (as I count the wind). Sailing instructions.", I.SUFFICIENT_FOR,
     dict(_S, this_1=JUNIOR, this_2=F4, that_1=WITHIN, src=["s1", "s2"])),
    ("Club sailors may sail up to force 5 (as I count the wind); force 4 or less is within their limit. Sailing "
     "instructions.", I.SUFFICIENT_FOR, dict(_S, this_1=CLUB, this_2=F4, that_1=WITHIN, src=["s1", "s2"])),
    ("Club sailors may sail in force 5 (as I count the wind). Sailing instructions.", I.SUFFICIENT_FOR,
     dict(_S, this_1=CLUB, this_2=F5, that_1=WITHIN, src=["s1", "s2"])),
]
B_GUSTY = ("A gusty wind counts as one force more than the meter's average.", I.SUFFICIENT_FOR,
           dict(this_1="the wind is gusty", that_1="the wind as I count it is one force more than the meter's average",
                holds=I.ALWAYS, held=I.SURE, src=["s4"]))


def replay_b(d, upto=15, after=None, lists=None):
    """The officer's session: the opening, the grade with its values, statements 1 to `upto`, each confirmed. `after(k,
    page)` is called with the know page after each confirmation."""
    d.begin(**B_BEGIN)
    d.c.post("/piece/%s/valued" % d.pid, {"phrase": B_GRADE[0], "values": "\n".join(B_GRADE[1])})
    for k, (said, kind, parts) in enumerate(B_STATEMENTS[:upto], 1):
        page = d.confirm(d.statement(said, kind, parts, lists=lists))
        if after is not None:
            after(k, page)


def flow_b_limit(c):
    """The officer's piece at the limit, and every page and act after it."""
    d = Driver(c)
    seen = {}
    replay_b(d, after=lambda k, page: seen.setdefault(k, page))
    out = {"know after": seen}
    out["know"] = c.get("/piece/p1/know")
    out["whole"] = c.get("/piece/p1/whole")
    out["case"] = c.get("/piece/p1/case")
    said, kind, parts = B_GUSTY
    rb = d.statement(said, kind, parts)
    out["readback 16"] = rb
    out["confirmed 16"] = d.confirm(rb)
    c.get("/piece/p1/whole")
    out["saved"] = c.post("/piece/p1/save", {})
    c.get("/")
    out["opened"] = c.post("/open", {"file": "p1.piece"})
    out["done"] = d.confirm_whole("the officer of the day")
    st, page = c.get("/ask")
    target = [v for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page)
              if html.unescape(t).endswith(": " + LAUNCH)][0]
    out["answer"] = c.post("/ask", {"piece": "p1", "form": "isitso", "target": html.unescape(target)})
    st, home = c.get("/")
    out["audit"] = c.post("/audit", {})
    return out


def joined_by_hand(piece):
    """The largest group of things joined through statements reasoned with (held always or normally), worked out
    here apart from the library: (things in it, completions)."""
    parent = {t.handle: t.handle for t in piece.things}

    def root(h):
        while parent[h] != h:
            h = parent[h]
        return h
    for s in piece.statements:
        if s.reasoned() and s.holds != I.POSSIBLY:
            hs = s.handles()
            for h in hs[1:]:
                parent[root(h)] = root(hs[0])
    groups = {}
    for t in piece.things:
        groups.setdefault(root(t.handle), []).append(t)
    used = {h for s in piece.statements if s.reasoned() and s.holds != I.POSSIBLY for h in s.handles()}
    best = (0, 0)
    for g in groups.values():
        if not any(t.handle in used for t in g):
            continue
        n = 1
        for t in g:
            n *= len(t.values) if t.values else 2
        best = max(best, (n, len(g)))
    return best[1], best[0]


class LargePieceUnderSearch(Served):
    """The officer's piece (19 things joined), which the listing method cannot take, on the page with the search in
    use."""

    def test_b_piece_is_reasoned_with(self):
        from ergoforge import reason as R
        self.assertEqual(R.METHOD, "search")
        got = flow_b_limit(self.c)
        for key in ("know", "whole", "case"):
            self.assertEqual(got[key][0], 200, key)
            self.assertNotIn("That is more than this build can reason over.", text(got[key][1]), key)
        self.assertNotIn("I could not check whether", text(got["whole"][1]))
        self.assertIn("Confirmed by the officer of the day, and stored.", text(got["done"]))
        asked = [e for e in self.events() if e["event"] == "question asked"]
        self.assertEqual(len(asked), 1)
        self.assertNotEqual(asked[0]["answer"]["outcome"], I.NOT_REACHED)
        self.assertNotIn("larger than this build can reason over", text(got["audit"]))
        self.assertNoError()


class LargePieceAtTheLimit(Served):
    """The limit these tests name is the listing method's (`reason.ROW_LIMIT`): they run with that method selected.
    What the same piece does under the search, the default, is `LargePieceUnderSearch` below."""

    def setUp(self):
        from ergoforge import reason as R
        self._method = R.METHOD
        R.METHOD = "listing"
        super().setUp()

    def tearDown(self):
        from ergoforge import reason as R
        super().tearDown()
        R.METHOD = self._method

    def test_a_every_page_opens(self):
        got = flow_b_limit(self.c)
        p = self.server.studio.pieces["p1"]
        for key in ("know", "whole", "case"):
            self.assertEqual(got[key][0], 200, key)
        whole = text(got["whole"][1])
        self.assertIn("I could not check whether statements 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14 and 15 can "
                      "all stand together: they join 19 things, more than this build can reason over (at most 18 "
                      "things that are each so or not so).  Nothing you said is lost.", whole)
        self.assertIn("Statement 16 is confirmed.", text(got["confirmed 16"]))
        self.assertIn("The piece is saved as it stands, not confirmed, as p1.piece", text(got["saved"]))
        saved = [e for e in self.events() if e["event"] == "piece saved"]
        self.assertEqual(len(saved), 1)
        self.assertEqual(self.server.studio.pieces["p2"].to_data(), saved[0]["piece_record"])
        self.assertEqual(len(self.server.studio.pieces["p2"].statements), 16)
        self.assertIn("Confirmed by the officer of the day, and stored.", text(got["done"]))
        self.assertEqual(I.Piece.read(os.path.join(self.tmp.name, "pieces", "p1.piece")), p)
        self.assertEqual(len(p.statements), 16)
        asked = [e for e in self.events() if e["event"] == "question asked"]
        self.assertEqual([e["answer"]["outcome"] for e in asked], [I.NOT_REACHED])
        self.assertIn("ASKED,", text(got["answer"]))
        self.assertIn("larger than this build can reason over", text(got["audit"]))
        self.assertNoError()

    def test_c_said_before_it_is_reached(self):
        states = {}

        def after(k, page):
            hand = joined_by_hand(self.server.studio.pieces["p1"])
            states[k] = (hand, page)
        replay_b(Driver(self.c), after=after)
        firsts = []
        for k in sorted(states):
            (joined, n), page = states[k]
            t = text(page)
            things = len(self.server.studio.pieces["p1"].things) if k == 15 else None
            if n <= (1 << 18) // 16:
                self.assertNotIn("The size of your piece.", t, k)
                continue
            firsts.append(k)
            self.assertIn("the largest group of them joined through your statements has %d." % joined, t, k)
            self.assertIn("This build can reason over a group of at most 18 things that are each so or not so", t, k)
            if n <= 1 << 18:
                self.assertIn("Your piece is near that.", t, k)
            else:
                self.assertIn("That is more than this build can reason over.", t, k)
                self.assertIn("Your piece holds %d things, and" % things, t)
        self.assertEqual(firsts, [10, 11, 12, 13, 14, 15])
        self.assertEqual(states[10][0][0], 16)
        self.assertEqual(states[15][0][0], 19)
        # the record: said first on the read-back of statement 10, and again only when what it says changes
        evs = self.events()
        sizes = [e for e in evs if e["event"] == "size said"]
        taken10 = [e["n"] for e in evs if e["event"] == "statement taken down" and e["number"] == 10][0]
        conf10 = [e["n"] for e in evs if e["event"] == "statement confirmed" and e["number"] == 10][0]
        self.assertTrue(taken10 < sizes[0]["n"] < conf10)
        self.assertEqual((sizes[0]["state"], sizes[0]["joined"], sizes[0]["limit"], sizes[0]["can"]),
                         ("near", 16, 1 << 18, 18))
        keys = [(e["state"], e["things"], e["joined"], e["completions"]) for e in sizes]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys[-1], ("beyond", 20, 19, 1 << 19))
        from ergoforge import sheet as SH
        sh = SH.make(self.server.studio.session.path)
        self.assertEqual(sh.figures["coverage.reasoned"][0], 15)
        self.assertNoError()

    def test_d_the_number_is_the_librarys(self):
        from ergoforge import reason as R
        d = Driver(self.c)
        d.begin(**GARDEN)
        d.confirm(d.statement("rain wets the lawn", I.FOLLOWS_FROM, dict(_G, this_1="it rains", that_1="the lawn is wet")))
        st, page = self.c.get("/piece/p1/know")
        self.assertNotIn("The size of your piece.", text(page))
        keep, keep_method = R.ROW_LIMIT, R.METHOD
        try:
            R.METHOD = "listing"                    # the limit patched below is the listing method's
            R.ROW_LIMIT = 1 << 5                    # two things are a sixteenth of it: near
            st, page = self.c.get("/piece/p1/know")
            self.assertIn("at most 5 things that are each so or not so", text(page))
            self.assertIn("Your piece is near that.", text(page))
            R.ROW_LIMIT = 3                         # four completions are more than three: beyond
            st, page = self.c.get("/piece/p1/whole")
            self.assertEqual(st, 200)
            self.assertIn("at most 1 things that are each so or not so", text(page))
            self.assertIn("That is more than this build can reason over.", text(page))
            self.assertIn("I could not check whether statement 1 can all stand together", text(page))
        finally:
            R.ROW_LIMIT, R.METHOD = keep, keep_method
        st, page = self.c.get("/piece/p1/know")
        self.assertNotIn("The size of your piece.", text(page))
        self.assertNoError()



# ---------------------------------------------------------------- as many conditions as the author has

A_BOAT = dict(A_BEGIN, leaving_out="", complete="")
SEVEN = ["the hull is sound", "the buoyancy is good", "the rudder is sound", "the bung is in", "the ropes are sound",
         "the sails are sound", "the mast is sound"]


def ask_isitso(c, target_text, pid="p1"):
    st, page = c.get("/ask")
    target = [v for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page)
              if html.unescape(t).endswith(": " + target_text)][0]
    return c.post("/ask", {"piece": pid, "form": "isitso", "target": html.unescape(target)})


def flow_a_first_statement(c, lists=None):
    """The bosun's first statement (three slots, the third holding three conditions), the bosun's statement 7 about
    the rudder, a case with a cracked fitting and no spare, and the question whether the boat is fit to go out."""
    d = Driver(c)
    d.begin(**A_BOAT)
    said, kind, parts = A_STATEMENTS[0]
    first = d.statement(said, kind, parts, lists=lists)
    d.confirm(first)
    said, kind, parts = A_STATEMENTS[6]
    d.confirm(d.statement(said, kind, parts, lists=lists))
    c.get("/piece/p1/case")
    st, page = c.get("/piece/p1/case")
    opt = dict((html.unescape(t), html.unescape(v)) for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page))
    c.post("/piece/p1/given", {"case_about": "Laser 4 this morning", "thing": opt[CRACKED], "so": "yes", "src": "",
                               "new_source": "what I saw", "held": I.SURE})
    st, page = c.get("/piece/p1/case")
    c.post("/piece/p1/given", {"thing": opt[SPARE], "so": "no", "src": "c1", "new_source": "", "held": I.SURE})
    done = d.confirm_whole(A_BY)
    answer = ask_isitso(c, FIT)
    return {"first": first, "done": done, "answer": answer, "asked": d.asked}


def flow_seven(c):
    """A statement with seven conditions, each needed for the boat to be fit, typed each in a slot of its own, with
    room asked for twice; then a statement about one of them; a case giving a torn sail; the question."""
    d = Driver(c)
    d.begin(**A_BOAT)
    parts = dict(_S, that_1=FIT, src=["s3"])
    for i, cond in enumerate(SEVEN, 1):
        parts["this_%d" % i] = cond
    first = d.statement("A boat is fit only when seven things are right.", I.REQUIRED_FOR, parts)
    d.confirm(first)
    d.confirm(d.statement("A torn sail is not sound.", I.SUFFICIENT_FOR,
                          dict(_S, this_1="a sail is torn", that_1="the sails are sound", that_1_not="1", src=["s3"])))
    st, page = c.get("/piece/p1/case")
    opt = dict((html.unescape(t), html.unescape(v)) for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page))
    c.post("/piece/p1/given", {"case_about": "Laser 4", "thing": opt["a sail is torn"], "so": "yes", "src": "",
                               "new_source": "what I saw", "held": I.SURE})
    d.confirm_whole(A_BY)
    return {"first": first, "answer": ask_isitso(c, FIT), "asked": d.asked}


class Conditions(Served):
    def test_a_first_statement(self):
        got = flow_a_first_statement(self.c, lists={RUDDER3: "several"})
        p = self.server.studio.pieces["p1"]
        s1 = p.statement(1)
        self.assertEqual([p.thing_of(l.h).phrase for l in s1.this],
                         [HULL, GOOD, "the rudder is sound", "the bung is in", "the ropes are sound"])
        self.assertIn(("one or several", RUDDER3), got["asked"])
        asked = [e for e in self.events() if e["event"] == "asked back" and e.get("question") ==
                 "Is this one thing, or several?"]
        self.assertEqual([(e["phrase"], e["proposed"]) for e in asked],
                         [(RUDDER3, ["the rudder is sound", "the bung is in", "the ropes are sound"])])
        answered = [e for e in self.events() if e["event"] == "one or several answered"]
        self.assertEqual([(e["phrase"], e["answer"], e["parts"]) for e in answered],
                         [(RUDDER3, "several", ["the rudder is sound", "the bung is in", "the ropes are sound"])])
        # the rudder statement now bears on whether the boat is fit
        out = [e for e in self.events() if e["event"] == "question asked"][-1]["answer"]
        self.assertEqual(out["outcome"], I.DENIAL_FOLLOWS)
        self.assertNoError()

    def test_b_kept_whole_when_the_author_says_one(self):
        got = flow_a_first_statement(self.c, lists={RUDDER3: "one"})
        p = self.server.studio.pieces["p1"]
        self.assertEqual([p.thing_of(l.h).phrase for l in p.statement(1).this], [HULL, GOOD, RUDDER3])
        out = [e for e in self.events() if e["event"] == "question asked"][-1]["answer"]
        self.assertEqual(out["outcome"], I.OPEN)
        self.assertNoError()

    def test_c_seven_conditions(self):
        got = flow_seven(self.c)
        p = self.server.studio.pieces["p1"]
        self.assertEqual([p.thing_of(l.h).phrase for l in p.statement(1).this], SEVEN)
        self.assertEqual(len({l.h for l in p.statement(1).this}), 7)
        self.assertEqual([a for a, _ in got["asked"]].count("more room"), 2)
        self.assertEqual(len([e for e in self.events() if e["event"] == "more room given"]), 2)
        out = [e for e in self.events() if e["event"] == "question asked"][-1]["answer"]
        self.assertEqual(out["outcome"], I.DENIAL_FOLLOWS)
        self.assertNoError()

    def test_d_the_question_and_its_answers(self):
        """The page asks, shows the split, never chooses; an unanswered question is asked again; the author's own
        split is taken; a phrase with "and" that is not a list of clauses is not asked about."""
        c, d = self.c, Driver(self.c)
        d.begin(**GARDEN)
        c.post("/piece/p1/know", {"said": "x"})
        c.post("/piece/p1/kind", {"said": "x", "kind": I.FOLLOWS_FROM})
        page = c.post("/piece/p1/parts", dict(_G, kind=I.FOLLOWS_FROM, said="x", revise="",
                                              this_1="it rains, the wind blows and the sun is out",
                                              that_1="the wear is fair wear and tear"))
        self.assertIn("Is this one thing, or several?", text(page))
        self.assertEqual([t for n, v, t in radios(page, "list_0")],
                         ["One thing, as you typed it", "Several things, split as shown above",
                          "Several things, split as I write them in the box"])
        self.assertNotIn("checked", re.findall(r'<input type="radio" name="list_0"[^>]*>', page)[0] +
                         "".join(re.findall(r'<input type="radio" name="list_0"[^>]*>', page)))
        self.assertEqual(len(re.findall(r'name="list_\d+"', page)) // 3, 1)       # fair wear and tear: not asked
        self.assertIn("<li>it rains</li><li>the wind blows</li><li>the sun is out</li>", page)
        page = c.post("/piece/p1/list", {})
        self.assertIn("Say, for each, whether it is one thing or several.", text(page))
        page = c.post("/piece/p1/list", {"list_0": "mine", "split_0": "it rains\r\nthe wind blows and the sun is out"})
        if 'name="same_0"' in page:
            page = d.answer(page, {}, {})
        p = self.server.studio.pieces["p1"]
        self.assertEqual([p.thing_of(l.h).phrase for l in p.statement(1).this],
                         ["it rains", "the wind blows and the sun is out"])
        self.assertNoError()



# ---------------------------------------------------------------- direction read back

def flow_directions(c):
    d = Driver(c)
    d.begin(**A_BOAT)
    out = {}
    said, kind, parts = A_STATEMENTS[2]
    out["s3"] = rb = d.statement(said, kind, parts)
    out["no answer"] = c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "yes"})
    data = {"n": "1", "answer": "yes"}
    names = sorted({n for n, _, _ in radios(rb, r"dir_\d+_\d+")})
    out["names"] = names
    out["one no"] = c.post("/piece/p1/confirm_statement", dict(data, **{names[0]: "yes", names[1]: "no"}))
    out["both"] = c.post("/piece/p1/confirm_statement", dict(data, **{names[0]: "yes", names[1]: "yes"}))
    # "is enough for": the other direction asked; refused without an answer; on yes, a second statement
    c.post("/piece/p1/know", {"said": "a leaking tank means the buoyancy is not good"})
    kp = c.post("/piece/p1/kind", {"said": "a leaking tank means the buoyancy is not good", "kind": I.SUFFICIENT_FOR})
    out["kind page"] = kp
    parts = dict(_S, kind=I.SUFFICIENT_FOR, said="a leaking tank means the buoyancy is not good", revise="",
                 this_1=LEAKS, that_1=GOOD, that_1_not="1", src=["s3"])
    out["unanswered"] = c.post("/piece/p1/parts", parts)
    out["pair"] = d.answer(c.post("/piece/p1/parts", dict(parts, other_way="yes")), {}, {})
    d.confirm(out["pair"])
    out["required"] = d.statement("No boat goes out unless I have passed it.", I.REQUIRED_FOR,
                                  dict(_S, this_1=PASSED, that_1=GOES, src=["s3"]), other_way="no")
    d.confirm(out["required"])
    return out


class Directions(Served):
    def test_a_definition_read_back(self):
        got = flow_directions(self.c)
        t = text(got["s3"])
        self.assertIn("The term defined is the first part: the boat is fit to go out. What defines it is the second: "
                      "I have passed the boat at the morning check that day.", t)
        self.assertIn("Where I have passed the boat at the morning check that day, the boat is fit to go out.", t)
        self.assertIn("Where the boat is fit to go out, I have passed the boat at the morning check that day.", t)
        self.assertIn("If you meant it the other way round, that I have passed the boat at the morning check that day "
                      "is defined as the boat is fit to go out, choose Not quite and put each part in the other's "
                      "place.", t)
        self.assertEqual(len(got["names"]), 2)
        for n in got["names"]:
            self.assertEqual([x for _, _, x in radios(got["s3"], n)], ["Yes, I mean that", "No, I do not mean that"])
        self.assertNotIn("checked", "".join(re.findall(r'<input type="radio" name="dir_[^>]*>', got["s3"])))
        self.assertNoError()

    def test_b_answers(self):
        got = flow_directions(self.c)
        p = self.server.studio.pieces["p1"]
        self.assertIn("Say, of each direction of the definition, whether you mean it.", text(got["no answer"]))
        self.assertIn("A definition says both directions. You do not mean: “Where the boat is fit to go out, I "
                      "have passed the boat at the morning check that day.”", text(got["one no"]))
        self.assertIn("Statement 1 is confirmed.", text(got["both"]))
        evs = self.events()
        dirs = [(e["number"], e["answer"]) for e in evs if e["event"] == "definition direction answered"]
        self.assertEqual(dirs, [(1, "yes"), (1, "no"), (1, "yes"), (1, "yes")])
        self.assertEqual([e["number"] for e in evs if e["event"] == "statement confirmed"][0], 1)
        self.assertEqual(len([e for e in evs if e["event"] == "statement confirmed" and e["number"] == 1]), 1)
        self.assertNoError()

    def test_c_other_direction(self):
        got = flow_directions(self.c)
        p = self.server.studio.pieces["p1"]
        self.assertIn("And is the first also needed for the second: where the first is not so, is the second not so?",
                      text(got["kind page"]))
        self.assertIn("Still to be said: whether the first is also needed for the second.", text(got["unanswered"]))
        self.assertEqual([s.kind for s in p.statements],
                         [I.DEFINED_AS, I.SUFFICIENT_FOR, I.REQUIRED_FOR, I.REQUIRED_FOR])
        a, b = p.statement(2), p.statement(3)
        self.assertEqual((a.this, a.that), (b.this, b.that))
        self.assertIn("(the other direction, which you said also holds)", b.said)
        self.assertIn("name='n' value='2,3'", got["pair"])
        self.assertTrue(a.confirmed and b.confirmed)
        evs = self.events()
        self.assertEqual([(e["answer"], e["question"]) for e in evs if e["event"] == "other direction answered"],
                         [("yes", "And is the first also needed for the second: where the first is not so, is the "
                                  "second not so?"),
                          ("no", "And is the first also enough for the second: where the first is so, is the second "
                                 "so?")])
        self.assertNoError()



# ---------------------------------------------------------------- the warning of pointing different ways

def a_piece_1_to_7():
    """The bosun's statements 1 to 7 through the library (13 things)."""
    p = I.Piece.begin(about=A_BEGIN["about"], by=A_BEGIN["by"])
    for src in A_BEGIN["sources"].split("\n"):
        p.source(src)
    for said, kind, parts in A_STATEMENTS[:7]:
        kw = {"kind": kind, "holds": parts["holds"], "held": parts["held"], "said": said,
              "on": [p.sources[int(x[1:]) - 1] for x in parts["src"]]}

        def lit(k):
            return I.Not(parts[k]) if parts.get(k + "_not") == "1" else parts[k]
        kw["this"] = [lit(k) for k in ("this_1", "this_2", "this_3") if k in parts]
        kw["that"] = [lit("that_1")]
        if "except_1" in parts:
            kw["except_when"], kw["if_unknown"] = [parts["except_1"]], [parts["if_unknown_1"]]
        p.state(**kw).confirm()
    return p


class Pointing(unittest.TestCase):
    def test_a_no_warning_for_5_and_6(self):
        """The notes do not say of statements 5 and 6 that they can point different ways."""
        p = a_piece_1_to_7()
        self.assertEqual(len(p.things), 13)
        self.assertNotIn("Statements 5 and 6 can point different ways", p.check().say())

    def test_b_same_form_as_the_carpets_2_and_3(self):
        """The pair is reported, as is the carpet's 2 and 3, and the two are of one form: a statement held
        normally concludes the condition of one held always, whose conclusion particulars can deny."""
        import named_fixtures as F
        from ergoforge import readback as RB
        p = a_piece_1_to_7()
        self.assertEqual([x[0] for x in RB.pointing(p)], [(5, 6)])
        c = F.carpet()
        self.assertEqual([x[0] for x in RB.pointing(c)], [(1, 2), (2, 3), (2, 4)])
        for piece, normal, strict in ((p, 6, 5), (c, 2, 3)):
            n, a = piece.statement(normal), piece.statement(strict)
            self.assertEqual((n.holds, a.holds), (I.NORMALLY, I.ALWAYS))
            self.assertEqual(list(n.that), list(a.this))
            self.assertTrue(all(not l.pos for l in a.that))



# ---------------------------------------------------------------- a thing with named values

GRADE_BEGINNER = "the sailor's grade on the day sheet is beginner"


def flow_values(c):
    d = Driver(c)
    d.begin(**dict(B_BEGIN, complete="", leaving_out=""))
    c.post("/piece/p1/valued", {"phrase": B_GRADE[0], "values": "\n".join(B_GRADE[1])})
    out = {}
    said, kind, parts = B_STATEMENTS[11]
    c.post("/piece/p1/know", {"said": said})
    c.post("/piece/p1/kind", {"said": said, "kind": kind})
    page = c.post("/piece/p1/parts", dict(parts, kind=kind, said=said, revise="", other_way="no"))
    out["same"] = page
    out["read back"] = d.answer(page, {}, {BEGINNER: GRADE_BEGINNER})
    d.confirm(out["read back"])
    # the phrase is that value from now on: no question for it
    out["second"] = d.statement("A beginner never sails alone.", I.SUFFICIENT_FOR,
                                dict(_S, this_1=BEGINNER, that_1="the sailor sails alone", that_1_not="1", src=["s1"]))
    d.confirm(out["second"])
    st, page = c.get("/piece/p1/case")
    opt = dict((html.unescape(t), html.unescape(v)) for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page))
    c.post("/piece/p1/given", {"case_about": "this morning", "thing": opt[GRADE_BEGINNER], "so": "yes", "src": "",
                               "new_source": "the day sheet", "held": I.SURE})
    st, page = c.get("/piece/p1/case")
    c.post("/piece/p1/given", {"thing": opt[F4], "so": "yes", "src": "c1", "new_source": "", "held": I.SURE})
    d.confirm_whole("the officer of the day")
    out["answer"] = ask_isitso(c, WITHIN)
    return out


class Values(Served):
    def test_a_values_offered(self):
        got = flow_values(self.c)
        offers = [t for n, v, t in radios(got["same"], r"same_\d+")]
        for value in B_GRADE[1]:
            self.assertIn("Yes, the same as: the sailor's grade on the day sheet is %s" % value, offers)
        self.assertNotIn("Yes, the same as: the sailor's grade on the day sheet", offers)
        p = self.server.studio.pieces["p1"]
        grade = p.find(B_GRADE[0])
        self.assertIn(I.Lit(grade.handle, "beginner", True), p.statement(1).this)
        self.assertIn(I.Lit(grade.handle, "beginner", True), p.statement(2).this)
        asked = [e.get("phrase") for e in self.events() if e["event"] == "asked back"
                 and e.get("question") == "Is this the same thing as one already named?"]
        self.assertEqual(asked.count(BEGINNER), 1)
        ans = [e for e in self.events() if e["event"] == "same thing answered" and e["phrase"] == BEGINNER]
        self.assertEqual((ans[0]["same_as"], ans[0]["value"]), (B_GRADE[0], "beginner"))
        out = [e for e in self.events() if e["event"] == "question asked"][-1]["answer"]
        self.assertEqual(out["outcome"], I.FOLLOWS)
        stored = I.Piece.read(os.path.join(self.tmp.name, "pieces", "p1.piece"))
        self.assertEqual(stored, p)
        self.assertEqual(stored.find_value(BEGINNER), (stored.find(B_GRADE[0]), "beginner"))
        self.assertNoError()

    def test_b_in_the_case_words(self):
        c, d = self.c, Driver(self.c)
        d.begin(**dict(B_BEGIN, complete="", leaving_out=""))
        c.post("/piece/p1/valued", {"phrase": B_GRADE[0], "values": "\n".join(B_GRADE[1])})
        said, kind, parts = B_STATEMENTS[11]
        d.confirm(d.statement(said, kind, parts, same={BEGINNER: GRADE_BEGINNER}))
        c.get("/piece/p1/case")
        page = c.post("/piece/p1/given", {"case_about": "today", "thing": "", "other": BEGINNER, "so": "yes",
                                          "src": "", "new_source": "the day sheet", "held": I.SURE})
        self.assertNotIn("Is this the same thing?", page)
        case = self.server.studio.cases["p1"]
        grade = self.server.studio.pieces["p1"].find(B_GRADE[0])
        self.assertEqual(case.particulars[0].lit, I.Lit(grade.handle, "beginner", True))
        # a phrase not yet named: the case's "same thing?" question offers the values
        page = c.post("/piece/p1/given", {"thing": "", "other": "the sailor is a junior", "so": "yes", "src": "c1",
                                          "new_source": "", "held": I.SURE})
        offers = [t for n, v, t in radios(page, "same")]
        self.assertIn("Yes, the same as: the sailor's grade on the day sheet is junior", offers)
        v = [v for n, v, t in radios(page, "same") if t.endswith("is junior")][0]
        page = c.post("/piece/p1/given_same", {"same": v, "thing": "", "other": "the sailor is a junior", "so": "yes",
                                               "src": "c1", "new_source": "", "held": I.SURE})
        self.assertEqual(case.particulars[1].lit, I.Lit(grade.handle, "junior", True))
        self.assertNoError()


if __name__ == "__main__":
    unittest.main()
