# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The guide for a developer.

Every Python block of GUIDE.md is run in order, in one namespace, as a reader who types them in would run them. Where
a block is followed by a `text` block, what it prints must be that text; where it is not, it must print nothing.

    python ergoforge/tests/test_documents.py --write

writes what each block prints into the text block after it, for a guide whose code has changed. Read the result
before keeping it.
"""
import contextlib
import io
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)
ROOT = os.path.dirname(PACKAGE)
GUIDE = os.path.join(os.path.dirname(PACKAGE), "docs", "guide.md")
# The documents whose code is run: the guide, and the quickstart and README of the public tree.
DOCUMENTS = (GUIDE, os.path.join(os.path.dirname(PACKAGE), "docs", "quickstart.md"), os.path.join(os.path.dirname(PACKAGE), "README.md"))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import ergoforge as ef                  # noqa: E402
from ergoforge import _public           # noqa: E402

FENCE = re.compile(r"^```(\w*)\n(.*?)^```\n", re.S | re.M)
# Keys of Answer.record() that the guide does not yet describe, and why.
OWED = {}


def _blocks(text):
    """[(kind, code, start, end)] for every fenced block, in order."""
    return [(m.group(1), m.group(2), m.start(2), m.end(2)) for m in FENCE.finditer(text)]


def run_guide(text):
    """[(python code, what it printed, the text block after it or None, (start, end) of that text block)]."""
    blocks = _blocks(text)
    space = {"__name__": "guide"}
    out = []
    for i, (kind, code, _, _) in enumerate(blocks):
        if kind != "python":
            continue
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            exec(compile(code, "GUIDE.md block %d" % i, "exec"), space)
        after = blocks[i + 1] if i + 1 < len(blocks) and blocks[i + 1][0] == "text" else None
        out.append((code, printed.getvalue(), None if after is None else after[1],
                    None if after is None else (after[2], after[3])))
    return out, space


def _guide(path=GUIDE):
    with open(path, encoding="utf-8") as f:
        return f.read()


class EveryBlockRuns(unittest.TestCase):

    def test_every_block_prints_what_the_guide_shows(self):
        for path in DOCUMENTS:
            ran, _ = run_guide(_guide(path))
            self.assertGreater(len(ran), 10 if path == GUIDE else 0)
            for n, (code, printed, shown, _) in enumerate(ran, 1):
                with self.subTest(document=os.path.basename(path), block=n, first_line=code.splitlines()[0]):
                    self.assertEqual(printed, shown if shown is not None else "")


class EveryCallDescribed(unittest.TestCase):
    """Every public member, and every question form, is named in the guide outside its table of names."""

    def test_every_public_member_is_named(self):
        text = _guide()
        body = text.split("\n## Public names\n", 1)[0]
        for cls, names in _public.MEMBERS.items():
            for name in names:
                with self.subTest(member="%s.%s" % (cls, name)):
                    self.assertTrue(re.search(r"`%s`|`%s\.%s|\.%s\(|\b%s=" % (name, cls, name, name, name), body),
                                    "%s.%s" % (cls, name))
        for q in ("IsItSo", "CouldItBe", "Why", "WhatWouldSettle", "WhatIf", "WhatCouldAccountFor"):
            self.assertIn("`%s(" % q, body)


class EveryFieldDescribed(unittest.TestCase):
    """Every key of the records of the answers the guide shows is in its table of fields."""

    def test_every_key_is_described(self):
        text = _guide()
        answers, ask = [], ef.Body.ask

        def kept(body, *args, **kwargs):
            answers.append(ask(body, *args, **kwargs))
            return answers[-1]
        ef.Body.ask = kept
        try:
            run_guide(text)
        finally:
            ef.Body.ask = ask
        after = text.split("`Answer.record()` returns a dictionary", 1)[1]
        table = after[after.index("| Key | What it holds |"):].split("\n\n", 1)[0]
        described = set()
        for row in table.splitlines()[2:]:
            described.update(re.findall(r"`([a-z_ ]+)`", row.split("|")[1]))
        keys = set()
        for answer in answers:
            keys.update(answer.record())
        self.assertTrue(keys)
        self.assertEqual(sorted(keys - described - set(OWED)), [])
        self.assertEqual(sorted(described - keys), [])


class HouseWriting(unittest.TestCase):
    """The headings of the guide are plain."""


    def test_headings_are_plain(self):
        for line in "\n".join(_guide(path) for path in DOCUMENTS).splitlines():
            if line.startswith("#"):
                with self.subTest(heading=line):
                    self.assertNotRegex(line, r"^#+ (What|How|Why) ")
                    self.assertNotIn(",", line.split(":", 1)[-1] if line.startswith("# ") else line)


def write():
    """Put what each Python block prints into the text block after it, in each document."""
    for path in DOCUMENTS:
        text = _guide(path)
        ran, _ = run_guide(text)
        for _, printed, _, where in reversed(ran):
            if where is not None:
                text = text[:where[0]] + printed + text[where[1]:]
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    else:
        unittest.main()
