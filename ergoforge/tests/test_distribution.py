# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""ErgoForge installed with hole-form.

ErgoForge's wheel is built from a copy of this repository as it stands, with the setuptools of the Python running the
test and no network. Its three requirements (hole-form and certified-maths at the releases their pins name, and NumPy)
are fetched as wheels from the package index into the same folder. A new virtual environment is made, and
`pip install --no-index` installs ErgoForge from that folder. Every search then runs in that environment, with -I, from
a folder that holds no copy of the repository. Faults are planted in copies of the installed files, never in the
environment itself.

Skipped, with the reason, when the requirements cannot be fetched from the package index. The scratch
folder is the one named by ERGOFORGE_DI_SCRATCH where it is set, and otherwise a temporary folder; it is removed after.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
with open(os.path.join(ROOT, "ergoforge", "hole_form_pin.json"), encoding="utf-8") as _f:
    PIN = json.load(_f)
with open(os.path.join(ROOT, "ergoforge", "certified_maths_pin.json"), encoding="utf-8") as _f:
    MATHS = json.load(_f)

SEARCH = r"""
import sys
for extra in %(first)r:
    sys.path.insert(0, extra)
before = list(sys.path)
import ergoforge
from ergoforge import reason as R
try:
    got = R.minimal_sets_by_search([1, 2, 3], lambda s: len(s) == 2 and 2 in s)
except Exception as e:
    print("RAISED\t%%s\t%%s" %% (type(e).__name__, e))
else:
    print("ANSWERED\t%%r" %% (got,))
m = sys.modules.get("holeform.search")
print("SEARCH MODULE\t%%s" %% (m.__file__ if m is not None else None))
print("ERGOFORGE\t%%s" %% ergoforge.__file__)
print("FAKE USED\t%%s" %% bool(getattr(sys.modules.get("holeform"), "FAKE", False)))
print("PATH SAME\t%%s" %% (sys.path == before))
"""


def _run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


class Installed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = os.environ.get("ERGOFORGE_DI_SCRATCH")
        if base:
            os.makedirs(base, exist_ok=True)
        cls.scratch = tempfile.mkdtemp(prefix="di-", dir=base or None)
        cls.wheels = os.path.join(cls.scratch, "wheels")
        for repo in (ROOT,):
            # The repository is built from a copy, so that no build folder is left in it.
            src = os.path.join(cls.scratch, "src-" + os.path.basename(repo))
            shutil.copytree(repo, src, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "build", "dist", "*.egg-info", "ergoforge-work", "logs-*", "baseline-*",
                "docs"))
            got = _run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--no-index",
                        "-w", cls.wheels, src], timeout=600)
            if got.returncode != 0:
                raise AssertionError(got.stdout + got.stderr)
        # the requirements come from the package index, as they do for a person
        got = _run([sys.executable, "-m", "pip", "download", "--no-deps", "--only-binary=:all:", "-d", cls.wheels,
                    "hole-form==%s" % PIN["release"].rsplit("-", 1)[1], "certified-maths==%s" % MATHS["release"].rsplit("-", 1)[1], "numpy>=1.24"], timeout=600)
        if got.returncode != 0:
            raise unittest.SkipTest("the requirements could not be fetched from the index: %s" % got.stderr[-300:])
        cls.env = os.path.join(cls.scratch, "env")
        got = _run([sys.executable, "-m", "venv", cls.env], timeout=600)
        if got.returncode != 0:
            raise AssertionError(got.stdout + got.stderr)
        cls.python = os.path.join(cls.env, "Scripts" if os.name == "nt" else "bin",
                                  "python.exe" if os.name == "nt" else "python")
        cls.before = cls._listed()
        cls.install = _run([cls.python, "-m", "pip", "install", "--no-index", "--find-links", cls.wheels,
                            "ergoforge"], timeout=600)
        if cls.install.returncode != 0:
            raise AssertionError(cls.install.stdout + cls.install.stderr)
        got = _run([cls.python, "-I", "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"])
        cls.site = got.stdout.strip()
        cls.cwd = os.path.join(cls.scratch, "elsewhere")
        os.makedirs(cls.cwd)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(getattr(cls, "scratch", ""), ignore_errors=True)

    @classmethod
    def _listed(cls):
        got = _run([cls.python, "-m", "pip", "list", "--format=json", "--disable-pip-version-check"])
        return {d["name"].lower().replace("_", "-"): d["version"] for d in json.loads(got.stdout)}

    def _search(self, first=(), python_args=("-I",)):
        env = {k: v for k, v in os.environ.items() if k not in ("HOLE_FORM_HOME", "PYTHONPATH")}
        got = _run([self.python, *python_args, "-B", "-c", SEARCH % {"first": list(first)}], env=env, cwd=self.cwd,
                   timeout=300)
        self.assertEqual(got.returncode, 0, got.stderr)
        return dict(line.split("\t", 1) for line in got.stdout.strip().splitlines())

    def _copy_of_installed(self, name):
        """A folder holding copies of the installed ergoforge, holeform and holeform_releases, to plant a fault in."""
        dst = os.path.join(self.scratch, name)
        for package in ("ergoforge", "holeform", "holeform_releases"):
            shutil.copytree(os.path.join(self.site, package), os.path.join(dst, package),
                            ignore=shutil.ignore_patterns("__pycache__"))
        return dst

    def _refused(self, out, *words):
        self.assertIn("RAISED", out, out)
        kind, sentence = out["RAISED"].split("\t", 1)
        self.assertEqual(kind, "PinError", sentence)
        for w in words:
            self.assertIn(w, sentence)
        self.assertTrue(sentence.endswith("."), sentence)
        self.assertNotIn("ANSWERED", out)
        return sentence

    def test_one_install_command(self):
        added = {k: v for k, v in self._listed().items() if k not in self.before}
        self.assertIsNotNone(added.pop("numpy", None))
        self.assertEqual(added, {"ergoforge": "1.0.0", "hole-form": PIN["release"].rsplit("-", 1)[1],
                                 "certified-maths": MATHS["release"].rsplit("-", 1)[1]}, added)
        out = self._search()
        self.assertEqual(out.get("ANSWERED"), "([frozenset({1, 2}), frozenset({2, 3})], True)", out)
        inside = os.path.normcase(os.path.realpath(self.site))
        for key in ("SEARCH MODULE", "ERGOFORGE"):
            self.assertTrue(os.path.normcase(os.path.realpath(out[key])).startswith(inside), out)
        print("\ncounts installed: %s; the search module was read from %s" % (added, out["SEARCH MODULE"]))

    def test_file_changed(self):
        copy = self._copy_of_installed("changed")
        with open(os.path.join(copy, "holeform", "find.py"), "a", encoding="utf-8") as f:
            f.write("\n# one line more\n")
        s = self._refused(self._search(first=[copy]), "holeform/find.py", "bytes differ")
        print("\ncounts file changed: " + s)

    def test_file_missing(self):
        copy = self._copy_of_installed("missing")
        os.remove(os.path.join(copy, "holeform", "search.py"))
        s = self._refused(self._search(first=[copy]), "holeform/search.py", "missing")
        print("\ncounts file missing: " + s)

    def test_manifest_changed(self):
        copy = self._copy_of_installed("manifest")
        with open(os.path.join(copy, "holeform_releases", PIN["release"] + ".json"), "a", encoding="utf-8") as f:
            f.write(" ")
        s = self._refused(self._search(first=[copy]), "manifest", PIN["release"], PIN["release_sha256"])
        print("\ncounts manifest changed: " + s)

    def test_nothing_answered_from_elsewhere(self):
        fake = os.path.join(self.scratch, "fake")
        os.makedirs(os.path.join(fake, "holeform"), exist_ok=True)
        with open(os.path.join(fake, "holeform", "__init__.py"), "w", encoding="utf-8") as f:
            f.write("FAKE = True\nRELEASE = %r\n" % PIN["release"])
        with open(os.path.join(fake, "holeform", "search.py"), "w", encoding="utf-8") as f:
            f.write("def minimal_sets_by_search(*a, **k):\n    return ['fake'], True\n")
        with open(os.path.join(fake, "holeform", "find.py"), "w", encoding="utf-8") as f:
            f.write("def ways(*a, **k):\n    return {}\n")
        out = self._search(first=[fake])
        s = self._refused(out, "carries no release manifests beside it")
        self.assertEqual(out["FAKE USED"], "False")
        print("\ncounts a wrong package first on the path: " + s)

    def test_a_limit_is_worked_out_there(self):
        code = ("import ergoforge as E\np = E.Piece.begin('x', 'y')\np.amount('the total', 'pound')\n"
                "p.limit('it is over', '{the total}', E.OVER, '5,000 pound')\np.confirm('y')\nc = E.Case.begin(p, 'c')\n"
                "c.amount('the total', '5,000.01 pound', on=c.source('s'), held=E.SURE)\n"
                "print(E.Body([p]).ask(E.IsItSo('it is over'), p, c).outcome)\nimport certified_maths\nprint(certified_maths.__file__)")
        env = {k: v for k, v in os.environ.items() if k not in ("CERTIFIED_MATHS_HOME", "PYTHONPATH")}
        got = _run([self.python, "-I", "-B", "-c", code], env=env, cwd=self.cwd)
        self.assertEqual(got.returncode, 0, got.stderr)
        answer, where = got.stdout.strip().splitlines()
        self.assertEqual(answer, "FOLLOWS")
        self.assertTrue(os.path.normcase(os.path.realpath(where)).startswith(os.path.normcase(os.path.realpath(self.site))))

    def test_path_left_alone(self):
        out = self._search()
        self.assertIn("ANSWERED", out, out)
        self.assertEqual(out["PATH SAME"], "True")

    def test_contents_of_the_package(self):
        wheel = [w for w in os.listdir(self.wheels) if w.startswith("ergoforge-")]
        self.assertEqual(len(wheel), 1, wheel)
        with zipfile.ZipFile(os.path.join(self.wheels, wheel[0])) as z:
            names = z.namelist()
            meta = z.read([n for n in names if n.endswith(".dist-info/METADATA")][0]).decode("utf-8")
            licence = z.read([n for n in names if n.endswith(".dist-info/licenses/LICENSE")][0]).decode("utf-8")
        code = [n for n in names if ".dist-info/" not in n]
        other = [n for n in code if not (n.startswith("ergoforge/") and n.count("/") == 1
                                         and (n.endswith(".py") or n in ("ergoforge/hole_form_pin.json",
                                                                         "ergoforge/certified_maths_pin.json")))]
        self.assertEqual(other, [])
        self.assertIn("ergoforge/hole_form_pin.json", code)
        self.assertIn("ergoforge/certified_maths_pin.json", code)
        self.assertEqual([l for l in meta.splitlines() if l.startswith("Requires-Dist:")],
                         ["Requires-Dist: hole-form==%s" % PIN["release"].rsplit("-", 1)[1],
                          "Requires-Dist: certified-maths==%s" % MATHS["release"].rsplit("-", 1)[1],
                          "Requires-Dist: numpy>=1.24"])
        self.assertIn("License-Expression: LicenseRef-MIT-with-attribution", meta)
        self.assertTrue(licence.startswith("ErgoForge\n"))
        self.assertIn("2. Attribution.", licence)
        print("\ncounts the wheel holds %d files of code and the pin" % len(code))


if __name__ == "__main__":
    unittest.main()
