# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The public names."""
import ast
import contextlib
import importlib
import io
import os
import pkgutil
import re
import sys
import types
import unittest

import ergoforge
from ergoforge import _public

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)
ROOT = os.path.dirname(PACKAGE)
EXAMPLES = os.path.join(PACKAGE, "examples")
GUIDE = os.path.join(os.path.dirname(PACKAGE), "docs", "guide.md")
README = os.path.join(os.path.dirname(PACKAGE), "README.md")

_spec = importlib.util.spec_from_file_location("ergoforge_examples_run_all_pu", os.path.join(EXAMPLES, "run_all.py"))
run_all = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_all)

# Attributes of Python's own objects that the examples use (str.join and the like): not the library's.
_OWN = set(dir(str)) | set(dir(list)) | set(dir(dict)) | set(dir(tuple)) | set(dir(set)) | set(dir(Exception))
_STDLIB_MODULES = {"os", "sys", "json", "re", "io", "contextlib", "itertools", "collections", "tempfile"}


def _all_members():
    out = set()
    for names in _public.MEMBERS.values():
        out.update(names)
    return out


def _python_blocks(path):
    """The Python code blocks of a Markdown file, each as (line number, code)."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    out = []
    for m in re.finditer(r"^```python\n(.*?)^```", text, re.S | re.M):
        out.append((text[:m.start()].count("\n") + 1, m.group(1)))
    return out


def _internal_uses(code):
    """What a piece of code uses of ergoforge that is not public: a list of sentences, empty when there is none."""
    tree = ast.parse(code)
    aliases, out = set(), []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "ergoforge":
                    aliases.add(a.asname or a.name)
                elif a.name.startswith("ergoforge."):
                    out.append("imports the submodule %s" % a.name)
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "ergoforge":
            if node.module != "ergoforge":
                out.append("imports from the submodule %s" % node.module)
            else:
                for a in node.names:
                    if a.name != "*" and a.name not in ergoforge.__all__:
                        out.append("imports the internal name %s" % a.name)
    members = _all_members()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute):
            continue
        if isinstance(node.value, ast.Name) and node.value.id in aliases:
            if node.attr not in ergoforge.__all__:
                out.append("uses the internal name %s.%s" % (node.value.id, node.attr))
        elif isinstance(node.value, ast.Name) and node.value.id in _STDLIB_MODULES:
            continue
        elif isinstance(node.value, ast.Attribute) and isinstance(node.value.value, ast.Name) \
                and node.value.value.id in _STDLIB_MODULES:
            continue
        elif node.attr not in members and node.attr not in _OWN:
            out.append("uses the member %s, which is not public" % node.attr)
    return out


class PublicNames(unittest.TestCase):

    def test_the_list_is_written_out_and_holds_no_module(self):
        with open(os.path.join(PACKAGE, "__init__.py"), encoding="utf-8") as f:
            self.assertNotIn("dir()", f.read())
        for name in ergoforge.__all__:
            with self.subTest(name=name):
                self.assertTrue(hasattr(ergoforge, name))
                self.assertNotIsInstance(getattr(ergoforge, name), types.ModuleType)
        self.assertEqual(len(ergoforge.__all__), len(set(ergoforge.__all__)))

    def test_star_import_gives_exactly_the_list(self):
        space = {}
        exec("from ergoforge import *", space)
        self.assertEqual(sorted(k for k in space if k != "__builtins__"), sorted(ergoforge.__all__))

    def test_every_listed_member_exists(self):
        import ergoforge as ef
        p = ef.Piece.begin(about="a lawn", by="a gardener")
        src = p.source("what I have seen")
        st = p.state(kind=ef.FOLLOWS_FROM, when="it rained", then="the lawn is wet", holds=ef.NORMALLY, on=[src],
                     held=ef.SURE)
        st.confirm()
        p.confirm(by="the gardener")
        c = ef.Case.begin(p, about="this morning")
        part = c.given("it rained", on=[c.source("the gauge")], held=ef.SURE)
        q = ef.Piece.begin(about="a street", by="a neighbour")
        q.state(kind=ef.FOLLOWS_FROM, when="it rained", then="the street is wet", holds=ef.ALWAYS,
                on=[q.source("seen")], held=ef.SURE).confirm()
        q.confirm(by="the neighbour")
        j = ef.Joint.begin(p, q, by="a third")
        corr = j.correspond(a="it rained", b="it rained", how=ef.EACH_EXACTLY, why="the same rain", held=ef.SURE,
                            carries=[ef.WHAT_FOLLOWS])
        body = ef.Body([p, q], [j])
        a = body.ask(ef.IsItSo("the lawn is wet"), standing_in=p, case=c)
        o = body.ask(ef.IsItSo("the lawn is wet"), standing_in=p).open
        objects = {"Piece": p, "Case": c, "Joint": j, "Body": body, "Statement": st, "Thing": p.things[0],
                   "Source": src, "Particular": part, "Correspondence": corr, "Answer": a, "Open": o,
                   "Audit": body.audit(), "Not": ef.Not("it rained"), "Is": ef.Is("the colour", "green"),
                   "Definition": self._definition(), "Incomplete": ef.Incomplete("Still to be said: a part.")}
        self.assertEqual(sorted(objects), sorted(_public.MEMBERS))
        for cls, names in _public.MEMBERS.items():
            for name in names:
                with self.subTest(member="%s.%s" % (cls, name)):
                    self.assertTrue(hasattr(objects[cls], name))

    @staticmethod
    def _definition():
        import ergoforge as ef
        p = ef.Piece.begin(about="an order", by="a clerk")
        s = p.source("the price list")
        for x in ("the goods value", "the delivery charge", "the total"):
            p.amount(x, "pound")
        return p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE)

    def test_the_guide_lists_the_same_members(self):
        with open(GUIDE, encoding="utf-8") as f:
            text = f.read()
        for cls, names in _public.MEMBERS.items():
            if not names:
                continue
            with self.subTest(cls=cls):
                m = re.search(r"^\| `%s` \| (.*) \|$" % cls, text, re.M)
                self.assertIsNotNone(m, cls)
                self.assertEqual(re.findall(r"`([a-z_]+)`", m.group(1)), list(names))

    def test_the_guide_lists_the_same_names(self):
        with open(GUIDE, encoding="utf-8") as f:
            text = f.read()
        section = text.split("## Public names", 1)[1].split("\n## ", 1)[0]
        table = section.split("| Group | Names |", 1)[1].split("\n\n", 1)[0]
        self.assertEqual(sorted(re.findall(r"`([A-Za-z_]+)`", table)), sorted(ergoforge.__all__))


class ExamplesWithPublicNamesOnly(unittest.TestCase):
    """Each example, with `ergoforge` holding only the public names, prints its kept output."""

    def test_each_example_with_the_public_names_only(self):
        for m in pkgutil.iter_modules(ergoforge.__path__):
            if m.name not in ("__main__", "web", "textpage", "sheet_command"):
                importlib.import_module("ergoforge." + m.name)
        narrow = types.ModuleType("ergoforge")
        for name in ergoforge.__all__:
            setattr(narrow, name, getattr(ergoforge, name))
        real = sys.modules["ergoforge"]
        try:
            sys.modules["ergoforge"] = narrow
            for name in run_all.NAMES:
                with self.subTest(example=name):
                    with open(os.path.join(EXAMPLES, "output", name + ".txt"), encoding="utf-8", newline="") as f:
                        kept = f.read()
                    self.assertEqual(kept, run_all.printed(name))
        finally:
            sys.modules["ergoforge"] = real


class NothingInternal(unittest.TestCase):
    """The examples and the Python blocks of the guide and the README use only public names."""

    def test_the_examples(self):
        for name in run_all.NAMES:
            with self.subTest(example=name):
                with open(os.path.join(EXAMPLES, name + ".py"), encoding="utf-8") as f:
                    self.assertEqual(_internal_uses(f.read()), [])

    def test_the_guide_and_the_readme(self):
        # The blocks of one file are read as one program, since a reader runs them one after another.
        for path in (GUIDE, README, os.path.join(os.path.dirname(PACKAGE), "docs", "quickstart.md"), os.path.join(os.path.dirname(PACKAGE), "README.md")):
            with self.subTest(file=os.path.basename(path)):
                self.assertEqual(_internal_uses("\n".join(code for _, code in _python_blocks(path))), [])

    def test_the_check_finds_an_internal_use(self):
        self.assertTrue(_internal_uses("import ergoforge as ef\nef.reason.METHOD\n"))
        self.assertTrue(_internal_uses("from ergoforge.questions import conclusions\n"))
        self.assertTrue(_internal_uses("import ergoforge as ef\nef.Body([]).ask(1, 2).system\n"))


class Settings(unittest.TestCase):
    """Every setting the package reads from the environment is described in the guide, and no other."""

    def test_every_setting_is_said(self):
        read = set()
        for n in os.listdir(PACKAGE):
            if n.endswith(".py"):
                with open(os.path.join(PACKAGE, n), encoding="utf-8") as f:
                    src = f.read()
                read.update(re.findall(r'environ\.get\("([A-Z_]+)"', src))
                read.update(re.findall(r'^ENVIRONMENT = "([A-Z_]+)"', src, re.M))
        read -= {"PYTHONPATH"}      # passed on by the text client to the page it starts; not a setting of ErgoForge
        self.assertEqual(read, set(_public.SETTINGS))
        with open(GUIDE, encoding="utf-8") as f:
            section = f.read().split("## Settings kept for testing", 1)[1].split("\n## ", 1)[0]
        said = set(re.findall(r"^\| `([A-Z_]+)` \|", section, re.M))
        self.assertEqual(said, read)
        for name, values in _public.SETTINGS.items():
            row = re.search(r"^\| `%s` \| ([^|]*) \|" % name, section, re.M).group(1)
            with self.subTest(setting=name):
                self.assertEqual(re.findall(r"`([a-z]+)`", row), list(values))


class Version(unittest.TestCase):

    def test_the_version_is_the_package_version(self):
        with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as f:
            m = re.search(r'^version = "([^"]+)"', f.read(), re.M)
        self.assertEqual(ergoforge.__version__, m.group(1))


if __name__ == "__main__":
    unittest.main()
