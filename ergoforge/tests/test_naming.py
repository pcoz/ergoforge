# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Naming from what is typed, through the library and through the page.

The fixture below (twenty typed statements, the things they name, the handles, which phrases are put to the
practitioner, the order of what is offered, and the practitioner's answers) is written out by hand.
"""
import html
import os
import re
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request

import ergoforge as I
from ergoforge.model import norm_phrase
from ergoforge.web import make_server


class N:
    """A phrase typed with "it is NOT so" ticked."""

    def __init__(self, phrase):
        self.phrase = phrase


def S(said, kind, holds, this=(), that=(), among=()):
    return {"said": said, "kind": kind, "holds": holds, "this": list(this), "that": list(that), "among": list(among)}


# ---------------------------------------------------------------- the fixture

SOURCE = "the operator's manual"

STATEMENTS = [
    S("When the reservoir is low, the float switch trips", I.FOLLOWS_FROM, I.ALWAYS,
      ["the reservoir is low"], ["the float switch trips"]),
    S("When the float switch trips, the main pump does not run", I.FOLLOWS_FROM, I.ALWAYS,
      ["The Float Switch trips."], [N("the main pump runs")]),
    S("The inlet valve open and the main pump running bring about the field sprinklers spraying", I.BRINGS_ABOUT, I.ALWAYS,
      ["the inlet valve is open", "the main pump  runs"], ["the field sprinklers spray"]),
    S("The inlet valve cannot be both open and closed", I.CANNOT_BOTH, I.ALWAYS,
      ["the inlet valve is open."], ["the inlet valve is closed"]),
    S("A blocked filter brings about a high reading on the pressure gauge", I.BRINGS_ABOUT, I.NORMALLY,
      ["the filter is blocked"], ["the pressure gauge reads high"]),
    S("When the pressure gauge reads high, the warning lamp is lit", I.FOLLOWS_FROM, I.ALWAYS,
      ["THE PRESSURE GAUGE READS HIGH"], ["the warning lamp is lit"]),
    S("When the mains power fails, the backup generator starts", I.FOLLOWS_FROM, I.NORMALLY,
      ["the mains power fails"], ["the backup generator starts"]),
    S("When the mains power fails and the backup generator does not start, the main pump does not run",
      I.FOLLOWS_FROM, I.ALWAYS, ["the mains power fails", N("the backup generator starts.")], [N("the main pump runs")]),
    S("Overheating motor bearings bring about the warning lamp being lit", I.BRINGS_ABOUT, I.ALWAYS,
      ["the motor bearings overheat"], ["the warning lamp is lit"]),
    S("When a motor bearing overheats, the main pump does not run", I.FOLLOWS_FROM, I.NORMALLY,
      ["a motor bearing overheats"], [N("The main pump runs")]),
    S("When the tank level is high in the morning, the inlet valve is closed", I.FOLLOWS_FROM, I.NORMALLY,
      ["the tank level is high in the morning"], ["the inlet valve is closed"]),
    S("When the tank level is high at night, the inlet valve is closed", I.FOLLOWS_FROM, I.ALWAYS,
      ["the tank level is high at night"], ["the inlet valve is closed"]),
    S("When a filter is blocked, the field sprinklers do not spray", I.FOLLOWS_FROM, I.NORMALLY,
      ["a filter is blocked"], [N("the field sprinklers spray")]),
    S("When the reservoir is low, the inlet valve is open", I.FOLLOWS_FROM, I.NORMALLY,
      ["the reservoir is low"], ["the inlet valve is open"]),
    S("At least one of: the main pump runs, the mains power fails, the reservoir is low", I.AT_LEAST_ONE, I.NORMALLY,
      among=["the main pump runs", "the mains power fails", "the reservoir is low"]),
    S("The backup generator starting brings about the warning lamp being lit", I.BRINGS_ABOUT, I.ALWAYS,
      ["the backup generator starts"], ["the warning lamp is lit"]),
    S("When the float switch trips, the inlet valve is open", I.FOLLOWS_FROM, I.NORMALLY,
      ["the float switch trips"], ["the inlet valve is open"]),
    S("A blocked filter can bring about overheating motor bearings", I.BRINGS_ABOUT, I.POSSIBLY,
      ["the filter is blocked"], ["The motor bearings overheat."]),
    S("When the tank level is high at night, the main pump does not run", I.FOLLOWS_FROM, I.NORMALLY,
      ["the tank level is high at night"], [N("the main pump runs")]),
    S("A mains power failure brings about the inlet valve closing", I.BRINGS_ABOUT, I.ALWAYS,
      ["the mains power fails"], ["the inlet valve is closed"]),
]

# The fourteen things, in the order they are named, with the handle worked out by hand from propose_handle's rule.
PHRASE = {
    "A": "the reservoir is low", "B": "the float switch trips", "C": "the main pump runs",
    "D": "the inlet valve is open", "K": "the field sprinklers spray", "E": "the inlet valve is closed",
    "F": "the filter is blocked", "G": "the pressure gauge reads high", "H": "the warning lamp is lit",
    "I": "the mains power fails", "J": "the backup generator starts", "L": "the motor bearings overheat",
    "M": "the tank level is high in the morning", "N": "the tank level is high at night",
}
NAMING_ORDER = ["A", "B", "C", "D", "K", "E", "F", "G", "H", "I", "J", "L", "M", "N"]
HANDLE = {
    "A": "reservoir-low", "B": "float-switch-trips", "C": "main-pump-runs", "D": "inlet-valve-open",
    "K": "field-sprinklers-spray", "E": "inlet-valve-closed", "F": "filter-blocked", "G": "pressure-gauge-reads",
    "H": "warning-lamp-lit", "I": "mains-power-fails", "J": "backup-generator-starts", "L": "motor-bearings-overheat",
    "M": "tank-level-high", "N": "tank-level-high-2",       # M and N: the proposed handles collide
}
ALSO = {"L": ["a motor bearing overheats"], "F": ["a filter is blocked"]}

# Every phrase as typed, and the thing it names.
THING_OF = {
    "the reservoir is low": "A", "the float switch trips": "B", "The Float Switch trips.": "B",
    "the main pump runs": "C", "the main pump  runs": "C", "The main pump runs": "C",
    "the inlet valve is open": "D", "the inlet valve is open.": "D", "the field sprinklers spray": "K",
    "the inlet valve is closed": "E", "the filter is blocked": "F", "a filter is blocked": "F",
    "the pressure gauge reads high": "G", "THE PRESSURE GAUGE READS HIGH": "G", "the warning lamp is lit": "H",
    "the mains power fails": "I", "the backup generator starts": "J", "the backup generator starts.": "J",
    "the motor bearings overheat": "L", "The motor bearings overheat.": "L", "a motor bearing overheats": "L",
    "the tank level is high in the morning": "M", "the tank level is high at night": "N",
}

# The phrases put to the practitioner, in order: (statement number, phrase, the practitioner's answer, what is offered
# nearest first after "No, it is a new thing"). The answer is "new" or the thing it is the same as.
ASKED = [
    (1, "the reservoir is low", "new", []),
    (1, "the float switch trips", "new", ["A"]),
    (2, "the main pump runs", "new", ["A", "B"]),
    (3, "the inlet valve is open", "new", ["A", "B", "C"]),
    (3, "the field sprinklers spray", "new", ["A", "B", "C", "D"]),
    (4, "the inlet valve is closed", "new", ["D", "A", "B", "C", "K"]),         # one word different: a new thing
    (5, "the filter is blocked", "new", ["A", "D", "E", "B", "C", "K"]),
    (5, "the pressure gauge reads high", "new", ["A", "B", "C", "D", "K", "E", "F"]),
    (6, "the warning lamp is lit", "new", ["A", "D", "E", "F", "B", "C", "K", "G"]),
    (7, "the mains power fails", "new", ["C", "A", "B", "D", "K", "E", "F", "G", "H"]),
    (7, "the backup generator starts", "new", ["A", "B", "C", "D", "K", "E", "F", "G", "H", "I"]),
    (9, "the motor bearings overheat", "new", ["A", "B", "C", "D", "K", "E", "F", "G", "H", "I", "J"]),
    (10, "a motor bearing overheats", "L", ["L", "A", "B", "C", "D", "K", "E", "F", "G", "H", "I", "J"]),
    (11, "the tank level is high in the morning", "new", ["A", "D", "E", "F", "G", "H", "B", "C", "K", "I", "J", "L"]),
    (12, "the tank level is high at night", "new", ["M", "A", "D", "E", "F", "G", "H", "B", "C", "K", "I", "J", "L"]),
    (13, "a filter is blocked", "F", ["F", "A", "D", "E", "H", "M", "N", "B", "C", "K", "G", "I", "J", "L"]),
]

NEW_LABEL = "No, it is a new thing"
SAME_QUESTION = "Is this the same thing as one already named?"


def label(letter):
    return "Yes, the same as: " + PHRASE[letter]


def typed_phrases(s):
    out = []
    for key in ("this", "that", "among"):
        for x in s[key]:
            out.append(x.phrase if isinstance(x, N) else x)
    return out


def lib_arg(x):
    return I.Not(x.phrase) if isinstance(x, N) else x


# ---------------------------------------------------------------- the fixture's own conditions

class Fixture(unittest.TestCase):
    def test_conditions(self):
        self.assertEqual(len(STATEMENTS), 20)
        self.assertEqual(len(PHRASE), 14)
        mentions = [ph for s in STATEMENTS for ph in typed_phrases(s)]
        self.assertGreaterEqual(len(mentions), 30)
        self.assertEqual(set(THING_OF), set(mentions))
        self.assertEqual(set(THING_OF.values()), set(PHRASE))
        # the same words in another case, spacing, and with a final full stop
        self.assertIn("THE PRESSURE GAUGE READS HIGH", mentions)
        self.assertIn("the main pump  runs", mentions)
        self.assertIn("the inlet valve is open.", mentions)
        # one word different, a different thing
        self.assertEqual(len(set(PHRASE["D"].split()) ^ set(PHRASE["E"].split())), 2)
        # an article and a plural variant, said to be the same
        self.assertEqual([a for _, _, a, _ in ASKED if a != "new"], ["L", "F"])
        # two phrases whose proposed handles collide
        self.assertEqual(I.model.propose_handle(PHRASE["M"], set()), I.model.propose_handle(PHRASE["N"], set()))
        # every handle has a mark that ordinary words do not, so that a handle shown would be seen
        self.assertTrue(all("-" in h for h in HANDLE.values()))
        self.assertFalse(any("-" in s["said"] for s in STATEMENTS))


# ---------------------------------------------------------------- through the library

class Library(unittest.TestCase):
    def build(self):
        p = I.Piece.begin(about="the pumping station", by="the station operator")
        src = p.source(SOURCE)
        asked = []
        for n, s in enumerate(STATEMENTS, 1):
            for ph in typed_phrases(s):
                if p.find(ph) is not None:
                    continue
                offered = [t.phrase for t in p.offered(ph)]
                asked.append((n, ph, offered))
                ans = [a for (m, q, a, _) in ASKED if (m, q) == (n, ph)]
                self.assertEqual(len(ans), 1, (n, ph))
                if ans[0] == "new":
                    p.thing(ph)
                else:
                    self.assertIsNone(p.find(ph))        # the library has not decided it
                    p.same(ph, as_=PHRASE[ans[0]])
            p.state(kind=s["kind"], holds=s["holds"], on=[src], held=I.SURE, said=s["said"],
                    this=[lib_arg(x) for x in s["this"]] or None, that=[lib_arg(x) for x in s["that"]] or None,
                    among=[lib_arg(x) for x in s["among"]] or None).confirm()
        return p, asked

    def test_i_ii_iii_iv(self):
        p, asked = self.build()
        # (iii) exactly the phrases not the same words as one already named were put, and (iv) in the order written
        # above
        self.assertEqual([(n, ph) for n, ph, _ in asked], [(n, ph) for n, ph, _, _ in ASKED])
        for (n, ph, offered), (_, _, _, want) in zip(asked, ASKED):
            self.assertEqual(offered, [PHRASE[x] for x in want], (n, ph))
        # (i) no two things share a handle; (ii) one handle for each thing
        self.assertEqual([t.handle for t in p.things], [HANDLE[x] for x in NAMING_ORDER])
        self.assertEqual([t.phrase for t in p.things], [PHRASE[x] for x in NAMING_ORDER])
        self.assertEqual(len({t.handle for t in p.things}), 14)
        for t, x in zip(p.things, NAMING_ORDER):
            self.assertEqual(list(t.also), ALSO.get(x, []))
        for s, fs in zip(p.statements, STATEMENTS):
            got = [l.h for l in list(s.this) + list(s.that) + list(s.among)]
            self.assertEqual(got, [HANDLE[THING_OF[ph]] for ph in typed_phrases(fs)], s.number)
        # the library never decides that two phrases name one thing
        q = I.Piece.begin(about="x", by="y")
        q.thing("the motor bearings overheat")
        self.assertIsNone(q.find("a motor bearing overheats"))
        self.assertIsNot(q.thing("a motor bearing overheats"), q.find("the motor bearings overheat"))

    def test_iv_order_decides_nothing(self):
        p, _ = self.build()
        before = p.to_data()
        p.offered("a filter is blocked")
        p.offered("something else entirely")
        self.assertEqual(p.to_data(), before)
        self.assertEqual([t.phrase for t in p.offered("something else entirely")], [PHRASE[x] for x in NAMING_ORDER])

    def test_v_no_handle_in_sentences(self):
        p, _ = self.build()
        p.confirm(by="the station operator")
        c = I.Case.begin(p, about="this morning")
        c.given("the reservoir is low", on=[c.source("the morning round")], held=I.SURE)
        texts = [p.say(), p.say(c), c.say()] + [s.say() for s in p.statements] + [s.means() for s in p.statements]
        texts += [x.text for x in p.check(c).items]
        body = I.Body([p])
        for ph in ("the main pump runs", "the float switch trips"):        # two that are answered quickly
            texts.append(body.ask(I.IsItSo(ph), standing_in=p, case=c).say())
        for t in texts:
            for h in HANDLE.values():
                self.assertNotIn(h, t)


# ---------------------------------------------------------------- through the page

class Client:
    def __init__(self, base):
        self.base = base
        self.pages = []

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            page = r.read().decode("utf-8")
            self.pages.append(page)
            return r.status, page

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
            page = r.read().decode("utf-8")
            self.pages.append(page)
            return page


def visible(page):
    """What a person reads on the page: the text, without tags and so without the values of form fields."""
    return html.unescape(re.sub(r"<[^>]*>", " ", page))


def same_blocks(page):
    """For each phrase on a "same thing?" page: (phrase, [(value, text, checked)], the proposed name's value)."""
    out = []
    for part in page.split('<div class="part">')[1:]:
        m = re.search(r"<p>Is <i>(.*?)</i> the same thing as one already named\?</p>", part)
        if not m:
            continue
        radios = [(html.unescape(v), html.unescape(t).strip(), bool(c)) for v, c, t in re.findall(
            r'<input type="radio" name="same_\d+" value="([^"]*)"( checked)?> ([^<]*)</label>', part)]
        short = re.search(r'name="short_\d+" value="([^"]*)"', part)
        out.append((html.unescape(m.group(1)), radios, html.unescape(short.group(1)) if short else ""))
    return out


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
        self.c = Client("http://127.0.0.1:%d" % self.server.server_address[1])

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def parts(self, s):
        d = {"kind": s["kind"], "said": s["said"], "revise": "", "holds": s["holds"], "held": I.SURE, "src": ["s1"]}
        for key in ("this", "that", "among"):
            for i, x in enumerate(s[key], 1):
                name = "%s_%d" % (key, i)
                d[name] = x.phrase if isinstance(x, N) else x
                if isinstance(x, N):
                    d[name + "_not"] = "1"
        return d

    def run_fixture(self):
        c = self.c
        c.post("/piece/begin", {"about": "the pumping station", "by": "the station operator", "leaving_out": "",
                                "complete": "", "sources": SOURCE})
        seen = []           # (statement number, phrase, [offered texts], all radios unchecked)
        for n, s in enumerate(STATEMENTS, 1):
            c.post("/piece/p1/know", {"said": s["said"]})
            c.post("/piece/p1/kind", {"said": s["said"], "kind": s["kind"]})
            page = c.post("/piece/p1/parts", self.parts(s))
            if "Is this the same thing?" in page:
                answers = {}
                for i, (ph, radios, short) in enumerate(same_blocks(page)):
                    seen.append((n, ph, [t for _, t, _ in radios], not any(ch for _, _, ch in radios)))
                    want = [a for (m, q, a, _) in ASKED if (m, q) == (n, ph)]
                    self.assertEqual(len(want), 1, (n, ph))
                    texts = {t: v for v, t, _ in radios}
                    answers["same_%d" % i] = texts[NEW_LABEL] if want[0] == "new" else texts[label(want[0])]
                    answers["short_%d" % i] = short
                page = c.post("/piece/p1/same", answers)
            self.assertIn("Is that what you intend?", page, page[:3000])
            c.post("/piece/p1/confirm_statement", {"n": str(n), "answer": "yes"})
        return seen

    def test_page(self):
        c = self.c
        seen = self.run_fixture()
        st = self.server.studio
        p = st.pieces["p1"]
        # (iii) and (iv): the phrases put, and what was offered, nearest first, "new" first, nothing chosen
        self.assertEqual([(n, ph) for n, ph, _, _ in seen], [(n, ph) for n, ph, _, _ in ASKED])
        for (n, ph, offered, unchecked), (_, _, _, want) in zip(seen, ASKED):
            self.assertEqual(offered, [NEW_LABEL] + [label(x) for x in want], (n, ph))
            self.assertTrue(unchecked, (n, ph))
        # (i) and (ii)
        self.assertEqual([t.handle for t in p.things], [HANDLE[x] for x in NAMING_ORDER])
        self.assertEqual([t.phrase for t in p.things], [PHRASE[x] for x in NAMING_ORDER])
        for t, x in zip(p.things, NAMING_ORDER):
            self.assertEqual(list(t.also), ALSO.get(x, []))
        for s, fs in zip(p.statements, STATEMENTS):
            got = [l.h for l in list(s.this) + list(s.that) + list(s.among)]
            self.assertEqual(got, [HANDLE[THING_OF[ph]] for ph in typed_phrases(fs)], s.number)
        # the same things as through the library
        lib, _ = Library.build(self)
        self.assertEqual([t.to_data() for t in p.things], [t.to_data() for t in lib.things])
        # (iii) from the session record alone
        evs = st.session.events()
        kinds = [e["event"] for e in evs]
        self.assertNotIn("error", kinds)
        asked = [e for e in evs if e["event"] == "asked back" and e.get("question") == SAME_QUESTION]
        self.assertEqual([e["phrase"] for e in asked], [ph for _, ph, _, _ in ASKED])
        for e, (_, _, _, want) in zip(asked, ASKED):
            self.assertEqual(e["offered"], [PHRASE[x] for x in want])
        answered = [e for e in evs if e["event"] == "same thing answered"]
        self.assertEqual([(e["phrase"], e["same_as"]) for e in answered],
                         [(ph, None if a == "new" else PHRASE[a]) for _, ph, a, _ in ASKED])
        for e in answered:              # every answer follows its question
            q = [a for a in asked if a["phrase"] == e["phrase"]]
            self.assertTrue(q and q[0]["n"] < e["n"], e)
        # nothing is the same without an answer: from the record, rebuild which typed phrase names which thing
        named = {}                      # normalised phrase -> phrase of the thing, as the record has it
        said_same = {e["phrase"]: e["same_as"] for e in answered}
        for n, s in enumerate(STATEMENTS, 1):
            for ph in typed_phrases(s):
                k = norm_phrase(ph)
                if k in named:
                    continue
                self.assertIn(ph, said_same, "phrase %r was never put to the practitioner" % ph)
                named[k] = said_same[ph] or ph
        for t in p.things:
            for a in t.also:
                self.assertEqual(said_same.get(a), t.phrase)
        # (v) no page shows a handle in its text
        st_, page = c.get("/piece/p1/whole")
        c.post("/piece/p1/given", {"case_about": "this morning", "thing": option_value(c.get("/piece/p1/case")[1],
                                   PHRASE["A"]), "so": "yes", "src": "", "new_source": "the morning round",
                                   "held": I.SURE})
        c.post("/piece/p1/confirm", {"by": "the station operator"})
        st_, page = c.get("/ask")
        target = option_value(page, "the pumping station: " + PHRASE["C"])
        c.post("/ask", {"piece": "p1", "form": "isitso", "target": target})
        for path in ("/", "/piece/p1/know", "/piece/p1/case", "/piece/p1/whole", "/ask"):
            c.get(path)
        for pg in c.pages:
            text = visible(pg)
            for h in HANDLE.values():
                self.assertNotIn(h, text)
        self.assertNotIn("error", [e["event"] for e in st.session.events()])

    def test_case_phrase_ordered(self):
        """A phrase typed for the case is put the same way: nearest first, the "no" first, nothing chosen."""
        c = self.c
        self.run_fixture()
        page = c.post("/piece/p1/given", {"case_about": "this morning", "thing": "", "other": "the warning lamps are lit",
                                          "so": "yes", "src": "", "new_source": "the morning round", "held": I.SURE})
        radios = re.findall(r'<input type="radio" name="same" value="([^"]*)"( checked)?> ([^<]*)</label>', page)
        texts = [html.unescape(t).strip() for _, _, t in radios]
        self.assertEqual(texts[0], "No, none of these")
        order = ["H"] + [x for x in NAMING_ORDER if x != "H"]
        self.assertEqual(texts[1:], [label(x) for x in order])
        self.assertFalse(any(ch for _, ch, _ in radios))
        evs = self.server.studio.session.events()
        q = [e for e in evs if e["event"] == "asked back" and e.get("in_case")][-1]
        self.assertEqual(q["offered"], [PHRASE[x] for x in order])
        h = [v for v, _, t in radios if html.unescape(t).strip() == label("H")][0]
        form = {"same": h, "other": "the warning lamps are lit", "thing": "", "so": "yes", "src": "",
                "new_source": "the morning round", "held": I.SURE, "case_about": "this morning"}
        page = c.post("/piece/p1/given_same", form)
        case = self.server.studio.cases["p1"]
        self.assertEqual([pt.lit.h for pt in case.particulars], [HANDLE["H"]])
        for h_ in HANDLE.values():
            self.assertNotIn(h_, visible(page))


class Wanting(unittest.TestCase):
    """Beyond the fixture: an answer left out, and a new name that is the words of a thing already named."""

    def setUp(self):
        Page.setUp(self)

    def tearDown(self):
        Page.tearDown(self)

    def test_answer_left_out_and_name_taken(self):
        c = self.c
        c.post("/piece/begin", {"about": "the pumping station", "by": "the station operator", "leaving_out": "",
                                "complete": "", "sources": SOURCE})
        s1 = {"kind": I.FOLLOWS_FROM, "said": "one", "revise": "", "holds": I.ALWAYS, "held": I.SURE, "src": ["s1"],
              "this_1": "the reservoir is low", "that_1": "the float switch trips"}
        page = c.post("/piece/p1/parts", s1)
        page = c.post("/piece/p1/same", {"same_0": "new", "same_1": "new"})
        self.assertIn("Is that what you intend?", page)
        c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "yes"})
        s2 = dict(s1, said="two", this_1="a reservoir is low", that_1="the main pump runs")
        page = c.post("/piece/p1/parts", s2)
        self.assertIn("Is this the same thing?", page)
        p = self.server.studio.pieces["p1"]
        # nothing chosen: asked again, nothing named
        page = c.post("/piece/p1/same", {"same_1": "new"})
        self.assertIn("Is this the same thing?", page)
        self.assertEqual(len(p.things), 2)
        # "new", with a proposed name that is the words of a thing already named: asked again, nothing named
        page = c.post("/piece/p1/same", {"same_0": "new", "short_0": "The reservoir is low.", "same_1": "new"})
        self.assertIn("Is this the same thing?", page)
        self.assertEqual(len(p.things), 2)
        self.assertEqual(p.things[0].also, ())
        page = c.post("/piece/p1/same", {"same_0": "new", "short_0": "a reservoir is low", "same_1": "new"})
        self.assertIn("Is that what you intend?", page)
        self.assertEqual(len(p.things), 4)
        for pg in c.pages:
            for t in p.things:
                self.assertNotIn(t.handle, visible(pg))
        self.assertNotIn("error", [e["event"] for e in self.server.studio.session.events()])


if __name__ == "__main__":
    unittest.main()
