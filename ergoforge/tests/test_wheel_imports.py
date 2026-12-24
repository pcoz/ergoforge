# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Every module the wheel carries imports only the standard library, the
package's declared requirements and the package itself; and the wheel carries no module of the tests.

The wheel is built from a copy of the repository with the setuptools of the Python running the test and no network,
and its modules are read (`ast`), not run.
"""
import ast
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)
ROOT = os.path.dirname(PACKAGE)
# The import names of the declared requirements (pyproject.toml), and the package of hole-form's release manifests.
REQUIRED = {"holeform", "holeform_releases", "certified_maths", "certified_maths_releases", "numpy"}


def strangers(modules, tests):
    """[(module, what it imports)] for each import that is not of the standard library, a requirement or the package
    itself; `modules` is {path in the wheel: source}, `tests` the names of the modules of the tests."""
    allowed = set(sys.stdlib_module_names) | REQUIRED | {"ergoforge"}
    out = []
    for path, src in sorted(modules.items()):
        for node in ast.walk(ast.parse(src)):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for n in names:
                top = n.split(".")[0]
                if top not in allowed or top in tests:
                    out.append((path, n))
    return out


class Wheel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.mkdtemp(prefix="wheel-imports-")
        src = os.path.join(cls.scratch, "src")
        shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "build", "dist", "*.egg-info", "ergoforge-work", "logs-*", "baseline-*"))
        wheels = os.path.join(cls.scratch, "wheels")
        got = subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--no-index",
                              "-w", wheels, src], capture_output=True, text=True, timeout=600)
        if got.returncode != 0:
            raise AssertionError(got.stdout + got.stderr)
        [name] = [n for n in os.listdir(wheels) if n.endswith(".whl")]
        with zipfile.ZipFile(os.path.join(wheels, name)) as z:
            cls.modules = {n: z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".py")}
        cls.tests = {n[:-3] for n in os.listdir(HERE) if n.endswith(".py")}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)

    def test_every_import_is_of_the_library_or_a_requirement(self):
        self.assertTrue(self.modules)
        self.assertEqual(strangers(self.modules, self.tests), [])
        print("\ncounts the wheel carries %d modules, none importing anything else" % len(self.modules))

    def test_no_module_of_the_tests_is_carried(self):
        carried = {os.path.basename(p)[:-3] for p in self.modules}
        self.assertEqual(sorted(carried & self.tests), [])
        self.assertEqual([p for p in self.modules if "/tests/" in p or "/examples/" in p], [])

    def test_the_check_finds_a_planted_import(self):
        planted = {"ergoforge/odd.py": "import named_fixtures\nfrom requests import get\nimport os\n"}
        self.assertEqual(strangers(planted, {"named_fixtures"}),
                         [("ergoforge/odd.py", "named_fixtures"), ("ergoforge/odd.py", "requests")])


if __name__ == "__main__":
    unittest.main()
