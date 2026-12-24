# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Every example in examples/ runs, and its kept output is what it prints."""
import importlib.util
import os
import re
import unittest

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
_spec = importlib.util.spec_from_file_location("ergoforge_examples_run_all", os.path.join(EXAMPLES, "run_all.py"))
run_all = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_all)


class Examples(unittest.TestCase):
    def test_each_kept_output_is_what_the_example_prints(self):
        for name in run_all.NAMES:
            with self.subTest(example=name):
                with open(os.path.join(EXAMPLES, "output", name + ".txt"), encoding="utf-8", newline="") as f:
                    kept = f.read()
                self.assertEqual(kept, run_all.printed(name))

    def test_every_example_file_is_listed(self):
        found = sorted(n[:-3] for n in os.listdir(EXAMPLES) if n.endswith(".py") and n != "run_all.py")
        self.assertEqual(found, sorted(run_all.NAMES))


NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
           "ten": 10, "eleven": 11, "twelve": 12}
COUNT = re.compile(r"\b(%s)\s+(?:complete\s+|runnable\s+)?(?:example programs|examples|programs)\b" % "|".join(NUMBERS),
                   re.I)


class TheCount(unittest.TestCase):
    """Every document that says how many examples there are says the number there are."""

    def test_every_stated_count_agrees(self):
        package = os.path.dirname(EXAMPLES)
        root = os.path.dirname(package)
        places = ["GUIDE.md", "README-PUBLIC.md", "EXAMPLES-RUNNABLE.md", os.path.join("ebook", "index.md"),
                  os.path.join("ebook", "chapters", "08_the_library.md"),
                  os.path.join("tests", "test_fresh_install.py"), os.path.join("tests", "test_fresh_install.py")]
        paths = [os.path.join(package, p) for p in places]
        # where the guide is kept apart from the package it is in a folder of documents, under its name in lower case
        paths += [os.path.join(root, p) for p in ("README.md", os.path.join("docs", "GUIDE.md".lower()),
                                                  os.path.join("ebook", "index.md"),
                                                  os.path.join("ebook", "chapters", "08_the_library.md"))]
        found = []
        for path in paths:
            if not os.path.exists(path):
                continue
            with open(path, encoding="utf-8") as f:
                for line_no, line in enumerate(f, 1):
                    for m in COUNT.finditer(line):
                        found.append((os.path.relpath(path, root), line_no, m.group(0)))
        self.assertGreaterEqual(len({f for f, _, _ in found}), 4, found)
        for where, line_no, said in found:
            with self.subTest(where="%s:%d" % (where, line_no), said=said):
                self.assertEqual(NUMBERS[said.split()[0].lower()], len(run_all.NAMES))


if __name__ == "__main__":
    unittest.main()
