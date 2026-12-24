# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Two things that differ between Windows and Linux for pure Python: the case of a file name, which Windows ignores
and Linux does not, and a path written with backslashes, which only Windows reads as a path.

Every Python file of the package, its examples and its tests is read (with `ast`, not run). Each module of the
package or of the tests that is imported, and each file name written as a string, must name a file whose name has
the same case; and no string may be a path written with backslashes.
"""
import ast
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)
FOLDERS = (PACKAGE, os.path.join(PACKAGE, "examples"), HERE)
FILE = re.compile(r"^[\w.-]+\.(?:py|json|jsonl|txt|md|piece|toml)$")
# two names of at least two letters joined by a backslash, the second a file with its extension or a folder
BACKSLASHED = re.compile(r"(?<![\\\w])[A-Za-z][\w-]+\\[A-Za-z][\w-]+(?:\.(?:py|json|jsonl|txt|md|piece|toml)\b|\\[A-Za-z])")


def _sources():
    for folder in FOLDERS:
        for n in sorted(os.listdir(folder)):
            if n.endswith(".py") and n != os.path.basename(__file__):     # this file plants faults
                path = os.path.join(folder, n)
                with open(path, encoding="utf-8") as f:
                    yield path, ast.parse(f.read())


def _names():
    """Every file name of the three folders and of the folders below the tests, as written on the disk."""
    out = set()
    for folder in FOLDERS:
        for base, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(("baseline-", "logs-"))]
            out.update(files)
            out.update(dirs)
    return out


def case_faults(names, trees):
    """[(file, line, name)] where a name differs from a name on the disk only in case."""
    lower = {}
    for n in names:
        lower.setdefault(n.lower(), set()).add(n)
    modules = {n[:-3] for n in names if n.endswith(".py")}
    lower_modules = {m.lower(): m for m in modules}
    out = []
    for path, tree in trees:
        for node in ast.walk(tree):
            wanted = []
            if isinstance(node, ast.Import):
                wanted = [a.name.split(".")[-1] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                # from . import x and from ergoforge import x name modules; from m import x names m
                wanted = ([a.name for a in node.names] if node.module in (None, "ergoforge")
                          else [node.module.split(".")[-1]])
            for m in wanted:
                if m not in modules and m.lower() in lower_modules:
                    out.append((os.path.basename(path), node.lineno, m))
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and FILE.match(node.value):
                if node.value not in names and node.value.lower() in lower:
                    out.append((os.path.basename(path), node.lineno, node.value))
    return out


def backslash_faults(trees):
    """[(file, line, text)] where a string is a path written with backslashes."""
    out = []
    for path, tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and BACKSLASHED.search(node.value):
                out.append((os.path.basename(path), node.lineno, node.value[:80]))
    return out


class Portable(unittest.TestCase):
    def test_names_have_the_case_of_the_files(self):
        self.assertEqual(case_faults(_names(), list(_sources())), [])

    def test_no_path_is_written_with_backslashes(self):
        self.assertEqual(backslash_faults(list(_sources())), [])

    def test_each_check_finds_a_planted_fault(self):
        trees = [("planted.py", ast.parse('import Named_Fixtures\nopen("Hole_Form_Pin.json")\np = "tests\\\\fixtures\\\\a.piece"\n'))]
        found = case_faults({"named_fixtures.py", "hole_form_pin.json"}, trees)
        self.assertEqual([n for _, _, n in found], ["Named_Fixtures", "Hole_Form_Pin.json"])
        self.assertEqual(len(backslash_faults(trees)), 1)


if __name__ == "__main__":
    unittest.main()
