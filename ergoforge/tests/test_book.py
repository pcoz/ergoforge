# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The book and the page of use cases: their code, their quotations, their links and the book's diagrams.

Every Python block of the book is run, in the order of the chapters and in one namespace, as a reader who types
them in would run them; the blocks of the page of use cases are run in the same way, in a namespace of their own. Where a block is followed by a `text` block, what it prints must be that text; where it is
not, it must print nothing. Every line quoted from the library (a line that begins with ">") must be among the
sentences of the answers given while the blocks ran. Every link and image must lead to a file, and every diagram
must be an SVG image with a title that the pages use as its alternative text. Every use case of the page is in its
table, and has its situation, its use and an example that runs.

    python ergoforge/tests/test_book.py --write

writes what each block prints into the text block after it, for a book or a page whose code has changed. Read the result
before keeping it.
"""
import contextlib
import io
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)
ROOT = os.path.dirname(PACKAGE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import ergoforge as ef                           # noqa: E402
from test_public_names import _internal_uses        # noqa: E402

# The book sits beside the package's files, or at the root of the repository; its diagrams are in docs/images.
HOME = ROOT if os.path.isdir(os.path.join(ROOT, "ebook")) else PACKAGE
BOOK = os.path.join(HOME, "ebook")
IMAGES = os.path.join(HOME, "docs", "images")
README = os.path.join(os.path.dirname(PACKAGE), "README.md")
USES = os.path.join(os.path.dirname(PACKAGE), "docs", "use-cases.md")

FENCE = re.compile(r"^```(\w*)\n(.*?)^```\n", re.S | re.M)
LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)")
SVG = "{http://www.w3.org/2000/svg}"


def pages():
    """The pages of the book in reading order: the index, then the chapters by number."""
    chapters = os.path.join(BOOK, "chapters")
    return [os.path.join(BOOK, "index.md")] + [os.path.join(chapters, n) for n in sorted(os.listdir(chapters))
                                               if n.endswith(".md")]


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _flat(text):
    return " ".join(text.split())


def run_book(paths=None):
    """([(page, python code, what it printed, the text block after it or None, (start, end) of that block)],
    the sentences of every answer given while the blocks ran). The pages of the book, unless others are given."""
    space, out, said, ask = {"__name__": "book"}, [], [], ef.Body.ask

    def kept(body, *args, **kwargs):
        answer = ask(body, *args, **kwargs)
        said.append(answer.say())
        return answer
    ef.Body.ask = kept
    try:
        for page in paths or pages():
            blocks = [(m.group(1), m.group(2), m.start(2), m.end(2)) for m in FENCE.finditer(_read(page))]
            for i, (kind, code, _, _) in enumerate(blocks):
                if kind != "python":
                    continue
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    exec(compile(code, "%s block %d" % (os.path.basename(page), i), "exec"), space)
                after = blocks[i + 1] if i + 1 < len(blocks) and blocks[i + 1][0] == "text" else None
                out.append((page, code, printed.getvalue(), None if after is None else after[1],
                            None if after is None else (after[2], after[3])))
    finally:
        ef.Body.ask = ask
    return out, said


class EveryBlockRuns(unittest.TestCase):
    def test_every_block_prints_what_the_book_shows(self):
        ran, _ = run_book()
        self.assertGreater(len(ran), 10)
        for n, (page, code, printed, shown, _) in enumerate(ran, 1):
            with self.subTest(page=os.path.basename(page), block=n, first_line=code.splitlines()[0]):
                self.assertEqual(printed, shown if shown is not None else "")

    def test_every_fenced_block_is_code_or_what_it_prints(self):
        for page in pages():
            for m in FENCE.finditer(_read(page)):
                with self.subTest(page=os.path.basename(page), block=m.group(2).splitlines()[0]):
                    self.assertIn(m.group(1), ("python", "text"))

    def test_the_code_uses_public_names_only(self):
        ran, _ = run_book()
        self.assertEqual(_internal_uses("\n".join(code for _, code, _, _, _ in ran)), [])


class EveryQuotation(unittest.TestCase):
    def test_every_quoted_line_is_the_library_s(self):
        _, said = run_book()
        sentences = _flat("\n".join(said))
        quoted = 0
        for page in pages():
            for line in re.findall(r"^> (.+)$", _read(page), re.M):
                quoted += 1
                with self.subTest(page=os.path.basename(page), quoted=line):
                    self.assertIn(_flat(line), sentences)
        self.assertGreater(quoted, 0)


class LinksAndDiagrams(unittest.TestCase):
    def _targets(self, page):
        for image, text, target in LINK.findall(FENCE.sub("", _read(page))):
            if not re.match(r"[a-z]+://", target):
                yield bool(image), text, os.path.normpath(os.path.join(os.path.dirname(page), target.split("#")[0]))

    def test_every_link_leads_to_a_file(self):
        for page in pages():
            for image, _, path in self._targets(page):
                # Where the book sits beside the package's files, only its own pages and diagrams are beside it.
                inside = path.startswith((BOOK + os.sep, IMAGES + os.sep))
                if HOME == ROOT or inside:
                    with self.subTest(page=os.path.basename(page), target=os.path.relpath(path, HOME)):
                        self.assertTrue(os.path.exists(path))

    def test_every_chapter_leads_to_its_neighbours(self):
        chapters = pages()[1:]
        index = _read(pages()[0])
        for n, page in enumerate(chapters):
            last = _read(page).rstrip().splitlines()[-1]
            with self.subTest(page=os.path.basename(page)):
                self.assertIn("(chapters/%s)" % os.path.basename(page), index)
                self.assertIn("[Contents](../index.md)", last)
                self.assertEqual("Previous: [" in last, n > 0)
                self.assertEqual("Next: [" in last, n < len(chapters) - 1)
                if n > 0:
                    self.assertIn("(%s)" % os.path.basename(chapters[n - 1]), last)
                if n < len(chapters) - 1:
                    self.assertIn("(%s)" % os.path.basename(chapters[n + 1]), last)
                self.assertRegex(_read(page), r"\A# %d\. " % (n + 1))

    def test_every_diagram_is_an_image_with_its_title(self):
        names = sorted(n for n in os.listdir(IMAGES) if n.endswith(".svg"))
        self.assertGreaterEqual(len(names), 4)
        for name in names:
            with self.subTest(diagram=name):
                root = ET.parse(os.path.join(IMAGES, name)).getroot()
                self.assertEqual(root.tag, SVG + "svg")
                self.assertEqual(root.get("role"), "img")
                self.assertTrue(root.get("aria-label"))
                self.assertEqual(root.find(SVG + "title").text, root.get("aria-label"))
                self.assertEqual(len(root.findall(".//" + SVG + "marker")), 1)

    def test_every_diagram_is_shown_with_its_title_as_alternative_text(self):
        shown = {}
        for page in pages():
            for image, text, path in self._targets(page):
                if image:
                    shown.setdefault(os.path.basename(path), []).append(text)
        for text, name in re.findall(r"!\[([^\]]*)\]\(https://raw\.githubusercontent\.com/[^)]*/docs/images/([^)/]+)\)",
                                     _read(README)):
            shown.setdefault(name, []).append(text)
        names = sorted(n for n in os.listdir(IMAGES) if n.endswith(".svg"))
        self.assertEqual(sorted(shown), names)
        for name in names:
            label = ET.parse(os.path.join(IMAGES, name)).getroot().get("aria-label")
            for text in shown[name]:
                with self.subTest(diagram=name):
                    self.assertEqual(text, label)


class HouseWriting(unittest.TestCase):
    def test_headings_are_plain(self):
        for page in pages():
            for line in FENCE.sub("", _read(page)).splitlines():
                # The line under the title of the index says what the book is, and is not a heading of a section.
                if line.startswith("#") and not line.startswith("### A short book on "):
                    with self.subTest(page=os.path.basename(page), heading=line):
                        self.assertNotRegex(line, r"^#+ (\d+\. )?(What|How|Why) ")
                        self.assertNotIn(",", line)
                        self.assertNotIn(":", line)


class UseCases(unittest.TestCase):
    """The page of use cases."""

    def test_every_block_prints_what_the_page_shows(self):
        ran, _ = run_book([USES])
        self.assertGreater(len(ran), 5)
        for n, (_, code, printed, shown, _) in enumerate(ran, 1):
            with self.subTest(block=n, first_line=code.splitlines()[0]):
                self.assertEqual(printed, shown if shown is not None else "")
        self.assertEqual(_internal_uses("\n".join(code for _, code, _, _, _ in ran)), [])
        for m in FENCE.finditer(_read(USES)):
            self.assertIn(m.group(1), ("python", "text"))

    def test_every_quoted_line_is_the_library_s(self):
        _, said = run_book([USES])
        sentences = _flat("\n".join(said))
        quoted = re.findall(r"^> (.+)$", _read(USES), re.M)
        self.assertTrue(quoted)
        for line in quoted:
            with self.subTest(quoted=line):
                self.assertIn(_flat(line), sentences)

    def test_every_use_case_is_in_the_table_and_has_its_parts(self):
        text = _read(USES)
        table = text.split("\n## Summary\n", 1)[1].split("\n## ", 1)[0]
        listed = [row.split("|")[2].strip() for row in table.splitlines() if row.startswith("|")][2:]
        sections = re.split(r"^### ", text.split("\n## Unsuitable uses\n", 1)[0], flags=re.M)[1:]
        self.assertEqual(listed, [s.split("\n", 1)[0].strip() for s in sections])
        groups = [row.split("|")[1].strip() for row in table.splitlines() if row.startswith("|")][2:]
        headings = re.findall(r"^## (.+)$", text, re.M)
        self.assertEqual([g for g in groups if g], [h for h in headings
                                                    if h not in ("Introduction", "Summary", "Unsuitable uses")])
        for section in sections:
            name = section.split("\n", 1)[0].strip()
            body = re.split(r"^## ", section, flags=re.M)[0]
            with self.subTest(use_case=name):
                self.assertIn("\n**Situation.** ", body)
                self.assertIn("\n**Use.** ", body)
                self.assertLess(body.index("**Situation.**"), body.index("**Use.**"))
                self.assertLess(body.index("**Use.**"), body.index("```python\n"))
                self.assertIn("```text\n", body)

    def test_links_and_headings(self):
        text = FENCE.sub("", _read(USES))
        for line in text.splitlines():
            if line.startswith("#"):
                with self.subTest(heading=line):
                    self.assertNotRegex(line, r"^#+ (What|How|Why) ")
                    self.assertNotIn(",", line)
                    self.assertNotIn(":", line)
        if HOME == ROOT:                 # the page is beside the guide, and its links are written from there
            for _, _, target in LINK.findall(text):
                if not re.match(r"[a-z]+://", target):
                    with self.subTest(target=target):
                        self.assertTrue(os.path.exists(os.path.normpath(
                            os.path.join(os.path.dirname(USES), target.split("#")[0]))))


def write():
    """Put what each Python block prints into the text block after it, on each page."""
    ran, _ = run_book()
    ran += run_book([USES])[0]
    for page in pages() + [USES]:
        text = _read(page)
        for where_page, _, printed, _, where in reversed(ran):
            if where_page == page and where is not None:
                text = text[:where[0]] + printed + text[where[1]:]
        with open(page, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    else:
        unittest.main()
