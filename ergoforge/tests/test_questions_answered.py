# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""No question without an answer.

Every screen the page sends during the page tests' own flows is collected (the page's one way of sending a screen,
`web.Handler._send`, is watched while those tests run, in this process), and every sentence on it that ends in "?"
must be inside a form, or directly followed by a form, a link or a field that answers it.

What is not a question the page puts: the person's own words quoted back (in italics on the
screen), and a question the questioner asked, quoted back in the answer or the sheet (it begins with one of the
question forms the page offers). A question in the screen's title or heading is answered if the screen has a form
after it.

The walk runs the page test modules named in WALK (all of them by default; ERGOFORGE_RB6_WALK=name,name to choose).
"""
import html
import io
import os
import re
import unittest
from html.parser import HTMLParser

import ergoforge  # noqa: F401
from ergoforge import web, xs_pages, readback, sentences, sheet, textpage  # noqa: F401  (all loaded before the walk)

WALK = ["test_page", "test_page_second_round", "test_sheet", "test_naming", "test_accounts",
        "test_page_dead_ends", "test_text_page", "test_not_phrase", "test_read_back_pairs"]

ASKED_FORMS = ("Is it so that", "Could it be so that", "Why is it so that", "Why is it not so that",
               "What would settle whether", "What if ", "What could account for this", "Which of its values does")

ANSWERING = {"form", "a", "button", "input", "select", "textarea", "label"}
INLINE = {"b", "i", "em", "strong", "span", "code"}


class _Scan(HTMLParser):
    """The screen as a run of items in order: ("text", words, in a form?, in italics?, in a heading?) and
    ("tag", name)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.forms = 0
        self.italic = 0
        self.head = 0
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.skip += 1
        if tag == "form":
            self.forms += 1
        if tag == "i":
            self.italic += 1
        if tag in ("title", "h1", "h2", "h3"):
            self.head += 1
        if tag == "option":
            self.skip += 1
        self.items.append(("tag", tag))

    def handle_endtag(self, tag):
        if tag in ("style", "script", "option"):
            self.skip -= 1
        if tag == "form":
            self.forms -= 1
        if tag == "i":
            self.italic -= 1
        if tag in ("title", "h1", "h2", "h3"):
            self.head -= 1
        self.items.append(("end", tag))

    def handle_data(self, data):
        if self.skip:
            return
        self.items.append(("text", data, self.forms > 0, self.italic > 0, self.head > 0))


def _sentences(text):
    """The sentences of a run of words, each with whether it is the last thing in the run."""
    parts = [p for p in re.split(r"(?<=[.?!])\s+|\n", text) if p.strip()]
    return [(p.strip(), i == len(parts) - 1) for i, p in enumerate(parts)]


def unanswered(page_html):
    """The sentences ending in "?" that are neither in a form nor directly followed by a way to answer them."""
    sc = _Scan()
    sc.feed(page_html)
    items = sc.items
    out = []
    for k, it in enumerate(items):
        if it[0] != "text":
            continue
        _, data, in_form, italic, head = it
        if in_form or italic:
            continue
        for sent, last in _sentences(data):
            if not sent.endswith("?"):
                continue
            if any(sent.startswith(f) or re.search(r":\s+" + re.escape(f), sent) for f in ASKED_FORMS):
                continue
            if head:
                if any(x[0] == "tag" and x[1] == "form" for x in items[k + 1:]):
                    continue
                out.append(sent)
                continue
            ok = False
            if last:
                for x in items[k + 1:]:
                    if x[0] == "text":
                        if x[1].strip():
                            break
                        continue
                    if x[0] == "end" or x[1] in INLINE or x[1] in ("br", "p", "div"):
                        continue
                    ok = x[1] in ANSWERING
                    break
            if not ok:
                out.append(sent)
    return out


class Unit(unittest.TestCase):
    """The check itself, on small screens."""

    def test_checker(self):
        self.assertEqual(unanswered("<p>Is that right?</p><form><button>Yes</button></form>"), [])
        self.assertEqual(unanswered("<form><b>Is that right?</b><button>Yes</button></form>"), [])
        self.assertEqual(unanswered("<pre>This means: x. Is that right?\nIt does not mean y.</pre>"), ["Is that right?"])
        self.assertEqual(unanswered("<p>Do you want it? It goes.</p><form></form>"), ["Do you want it?"])
        self.assertEqual(unanswered("<p>You said: <i>is it?</i></p>"), [])
        self.assertEqual(unanswered("<pre>ASKED, standing in \"x\" (y):   Is it so that z?\n</pre>"), [])
        self.assertEqual(unanswered("<h1>What kind of thing is that?</h1><p>x</p><form></form>"), [])
        self.assertEqual(unanswered("<h1>What kind of thing is that?</h1><p>x</p>"), ["What kind of thing is that?"])
        self.assertEqual(unanswered("<p>Is that what you intend?</p> <p><a href='/x'>Not quite</a></p>"), [])


class Walk(unittest.TestCase):
    def test_every_screen_of_the_page_tests(self):
        names = [x for x in os.environ.get("ERGOFORGE_RB6_WALK", "").split(",") if x] or WALK
        screens = []
        real = web.Handler._send

        def watch(handler, html_text, code=200):
            screens.append((handler.path, html_text))
            return real(handler, html_text, code)
        loader = unittest.TestLoader()
        suites = []
        for n in names:
            try:
                suites.append(loader.loadTestsFromName(n))
            except (ImportError, AttributeError):
                pass
        web.Handler._send = watch
        try:
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(unittest.TestSuite(suites))
        finally:
            web.Handler._send = real
        bad = {}
        for path, text in screens:
            for sent in unanswered(text):
                bad.setdefault(sent, set()).add(path)
        print("\ncounts: %d screens from %d tests run (%d failed or errored while walking); %d distinct unanswered "
              "questions" % (len(screens), result.testsRun, len(result.failures) + len(result.errors), len(bad)))
        for sent, paths in sorted(bad.items())[:40]:
            print("  UNANSWERED %r  on %s" % (html.unescape(sent)[:200], ", ".join(sorted(paths)[:3])))
        self.assertGreater(len(screens), 100)
        self.assertEqual(bad, {})


if __name__ == "__main__":
    unittest.main()
