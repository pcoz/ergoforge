# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The pin of hole-form.

With the pin holding, a search runs and its module was read from the pinned home. With the home absent, the manifest
changed, a file missing, or a file's bytes changed, each planted in a scratch copy of the library (never in the library
itself), the first search raises an error in a plain sentence that names the cause, and nothing is answered from a
`holeform` found anywhere else. `import ergoforge` succeeds without the library, and a piece can be built, said and
stored.

Each case runs in a process of its own, because a process reads the library once. The scratch copies are made in the
folder named by ERGOFORGE_HS1_SCRATCH where it is set, and otherwise in a temporary folder; they are removed after.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PIN = os.path.join(ROOT, "ergoforge", "hole_form_pin.json")


def _home():
    with open(PIN, encoding="utf-8") as f:
        pin = json.load(f)
    from ergoforge import hole_form_pin                 # the installed package: found, and not imported
    return pin, str(hole_form_pin.verify())


SEARCH = r"""
import sys
sys.path.insert(0, %(root)r)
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
print("FAKE USED\t%%s" %% bool(getattr(sys.modules.get("holeform"), "FAKE", False)))
"""

WITHOUT = r"""
import sys, os
sys.path.insert(0, %(root)r)
sys.path.insert(0, %(tests)r)
import ergoforge as I
from ergoforge import stored
import named_fixtures as F
p = F.carpet()
text = p.say()
w = stored.write_piece(p)
back = stored.read_piece(w)
print("SAID\t%%d" %% len(text))
print("STORED\t%%s" %% (stored.write_piece(back) == w))
print("HOLEFORM READ\t%%s" %% ("holeform" in sys.modules))
"""

FAKE_FIRST = r"""
import sys
sys.path.insert(0, %(fake)r)
import holeform
sys.path.insert(0, %(root)r)
""" + SEARCH.split("\n", 2)[2]


class Pin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = os.environ.get("ERGOFORGE_HS1_SCRATCH")
        if base:
            os.makedirs(base, exist_ok=True)
        cls.scratch = tempfile.mkdtemp(prefix="hs1-", dir=base or None)
        cls.pin, cls.home = _home()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)

    def _copy(self, name):
        """A scratch copy of the library's package and its release manifests."""
        dst = os.path.join(self.scratch, name)
        shutil.copytree(os.path.join(self.home, "holeform"), os.path.join(dst, "holeform"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(os.path.join(self.home, "holeform_releases"), os.path.join(dst, "releases"))
        return dst

    def _fake(self):
        """A package named holeform that answers every search wrongly, and says that it is a fake."""
        dst = os.path.join(self.scratch, "fake")
        os.makedirs(os.path.join(dst, "holeform"), exist_ok=True)
        with open(os.path.join(dst, "holeform", "__init__.py"), "w", encoding="utf-8") as f:
            f.write("FAKE = True\nRELEASE = %r\n" % self.pin["release"])
        with open(os.path.join(dst, "holeform", "search.py"), "w", encoding="utf-8") as f:
            f.write("def minimal_sets_by_search(*a, **k):\n    return ['fake'], True\n"
                    "minimal_hitting_sets = paired_minimal_sets = minimal_connected_sets = minimal_sets_by_search\n")
        with open(os.path.join(dst, "holeform", "find.py"), "w", encoding="utf-8") as f:
            f.write("def ways(*a, **k):\n    return {}\n")
        return dst

    def _run(self, script, home=None, pythonpath=None, **fill):
        env = dict(os.environ)
        env.pop("HOLE_FORM_HOME", None)
        env.pop("PYTHONPATH", None)
        if home is not None:
            env["HOLE_FORM_HOME"] = home
        if pythonpath is not None:
            env["PYTHONPATH"] = pythonpath
        fill.update(root=ROOT, tests=HERE)
        got = subprocess.run([sys.executable, "-B", "-c", script % fill], capture_output=True, text=True,
                             encoding="utf-8", env=env, cwd=self.scratch, timeout=300)
        self.assertEqual(got.returncode, 0, got.stderr)
        return dict(line.split("\t", 1) for line in got.stdout.strip().splitlines())

    def _refused(self, out, *words):
        self.assertIn("RAISED", out, out)
        kind, sentence = out["RAISED"].split("\t", 1)
        self.assertEqual(kind, "PinError", sentence)
        for w in words:
            self.assertIn(w, sentence)
        self.assertNotIn("Traceback", sentence)
        self.assertTrue(sentence.endswith("."), sentence)
        self.assertNotIn("ANSWERED", out)
        return sentence

    def _refused_unread(self, out, *words):
        """Refused, and the package named holeform that stood first on the path was never read."""
        s = self._refused(out, *words)
        self.assertEqual(out["FAKE USED"], "False")
        return s

    def test_pin_holds(self):
        out = self._run(SEARCH)
        self.assertEqual(out.get("ANSWERED"), "([frozenset({1, 2}), frozenset({2, 3})], True)", out)
        self.assertTrue(os.path.normcase(out["SEARCH MODULE"]).startswith(
            os.path.normcase(os.path.join(self.home, "holeform"))), out)

    def test_pin_holds_from_a_copy_named_by_the_environment(self):
        home = self._copy("good")
        out = self._run(SEARCH, home=home)
        self.assertIn("ANSWERED", out, out)
        self.assertTrue(os.path.normcase(out["SEARCH MODULE"]).startswith(os.path.normcase(home)), out)

    def test_home_absent(self):
        absent = os.path.join(self.scratch, "no-such-home")
        s = self._refused_unread(self._run(SEARCH, home=absent, pythonpath=self._fake()), "is not there",
                                    os.path.normpath(absent))
        print("\ncounts home absent: " + s)

    def test_manifest_changed(self):
        home = self._copy("manifest")
        man = os.path.join(home, "releases", self.pin["release"] + ".json")
        with open(man, "a", encoding="utf-8") as f:
            f.write(" ")
        s = self._refused_unread(self._run(SEARCH, home=home, pythonpath=self._fake()), "manifest", self.pin["release"],
                          self.pin["release_sha256"])
        print("\ncounts manifest changed: " + s)

    def test_file_missing(self):
        home = self._copy("missing")
        os.remove(os.path.join(home, "holeform", "search.py"))
        s = self._refused_unread(self._run(SEARCH, home=home, pythonpath=self._fake()), "holeform/search.py", "missing")
        print("\ncounts file missing: " + s)

    def test_file_changed(self):
        home = self._copy("changed")
        with open(os.path.join(home, "holeform", "find.py"), "a", encoding="utf-8") as f:
            f.write("\n# one line more\n")
        s = self._refused_unread(self._run(SEARCH, home=home, pythonpath=self._fake()), "holeform/find.py", "bytes differ")
        print("\ncounts file changed: " + s)

    def test_holeform_read_elsewhere_first(self):
        self._refused(self._run(FAKE_FIRST, fake=self._fake()), "carries no release manifests beside it")
        s = self._refused(self._run(FAKE_FIRST, home=self._copy("named"), fake=self._fake()), "outside the pinned home")
        print("\ncounts read elsewhere first: " + s)

    def test_without_the_library_a_piece_is_built_said_and_stored(self):
        out = self._run(WITHOUT, home=os.path.join(self.scratch, "no-such-home"))
        self.assertGreater(int(out["SAID"]), 0)
        self.assertEqual(out["STORED"], "True")
        self.assertEqual(out["HOLEFORM READ"], "False")


if __name__ == "__main__":
    unittest.main()
