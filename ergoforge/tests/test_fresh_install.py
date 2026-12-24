# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""A fresh install runs every example.

ErgoForge's wheel is built from a copy of the repository with the setuptools of the Python running the test and no
network. A new virtual environment is made and the wheel installed with one command, the requirements coming from the
package index. The seven examples and their kept outputs are copied to a folder that holds no copy of the library and
run there with the environment's Python.

Skipped, with the reason, when the package index cannot be reached. The scratch folder is the one named by
ERGOFORGE_FI_SCRATCH where it is set, and otherwise a temporary folder; it is removed after.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EXAMPLES = os.path.join(ROOT, "ergoforge", "examples")
_spec = importlib.util.spec_from_file_location("ergoforge_examples_run_all_fi", os.path.join(EXAMPLES, "run_all.py"))
run_all = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_all)

# Runs one example as a script, as `python example.py` does, then says which ergoforge it used.
RUN = r"""
import runpy, sys
runpy.run_path(sys.argv[1], run_name="__main__")
import ergoforge
sys.stdout.flush()
sys.stderr.write("ERGOFORGE\t%s\n" % ergoforge.__file__)
"""


def _run(args, **kw):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PIP_DISABLE_PIP_VERSION_CHECK="1")
    for name in ("PYTHONPATH", "HOLE_FORM_HOME", "CERTIFIED_MATHS_HOME"):
        env.pop(name, None)
    return subprocess.run(args, capture_output=True, env=env, **kw)


def _text(b):
    return b.decode("utf-8", errors="replace")


def _lf(b):
    return b.replace(b"\r\n", b"\n")


class FreshInstall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = os.environ.get("ERGOFORGE_FI_SCRATCH")
        if base:
            os.makedirs(base, exist_ok=True)
        cls.scratch = tempfile.mkdtemp(prefix="fi-", dir=base or None)
        wheels = os.path.join(cls.scratch, "wheels")
        src = os.path.join(cls.scratch, "src")
        shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "build", "dist", "*.egg-info", "ergoforge-work", "logs-*", "baseline-*",
            "docs"))
        got = _run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--no-index",
                    "-w", wheels, src], timeout=600)
        if got.returncode != 0:
            raise AssertionError(_text(got.stdout + got.stderr))
        cls.wheel = [os.path.join(wheels, n) for n in os.listdir(wheels) if n.endswith(".whl")]
        assert len(cls.wheel) == 1, cls.wheel
        cls.env = os.path.join(cls.scratch, "env")
        got = _run([sys.executable, "-m", "venv", cls.env], timeout=600)
        if got.returncode != 0:
            raise AssertionError(_text(got.stdout + got.stderr))
        cls.python = os.path.join(cls.env, "Scripts" if os.name == "nt" else "bin",
                                  "python.exe" if os.name == "nt" else "python")
        cls.before = cls._listed()
        cls.install = _run([cls.python, "-m", "pip", "install", cls.wheel[0]], timeout=900)
        if cls.install.returncode != 0:
            text = _text(cls.install.stdout + cls.install.stderr)
            if "No matching distribution" in text or "Could not fetch" in text or "connection" in text.lower():
                raise unittest.SkipTest("the requirements could not be fetched from the index: %s" % text[-300:])
            raise AssertionError(text)
        got = _run([cls.python, "-I", "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"])
        cls.site = _text(got.stdout).strip()
        # the examples and their kept outputs, in a folder that holds no copy of the library
        cls.where = os.path.join(cls.scratch, "elsewhere")
        shutil.copytree(EXAMPLES, os.path.join(cls.where, "a", "examples"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        cls.examples = os.path.join(cls.where, "a", "examples")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(getattr(cls, "scratch", ""), ignore_errors=True)

    @classmethod
    def _listed(cls):
        got = _run([cls.python, "-m", "pip", "list", "--format=json"])
        return {d["name"].lower().replace("_", "-"): d["version"] for d in json.loads(_text(got.stdout))}

    def test_one_command(self):
        after = self._listed()
        added = {k: v for k, v in after.items() if k not in self.before}
        self.assertEqual(added.pop("ergoforge", None), "1.0.0")
        self.assertEqual(added.pop("hole-form", None), "1.6.1")
        self.assertEqual(added.pop("certified-maths", None), "2.0")
        self.assertIsNotNone(added.pop("numpy", None))
        self.assertEqual(added, {})
        print("\ncounts added to the new environment: %s" % ", ".join(
            "%s %s" % (k, after[k]) for k in sorted(set(after) - set(self.before))))

    def test_every_example(self):
        self.assertFalse(os.path.exists(os.path.join(self.where, "ergoforge")))
        self.assertFalse(os.path.exists(os.path.join(self.where, "a", "ergoforge")))
        for name in run_all.NAMES:
            with self.subTest(example=name):
                got = _run([self.python, "-c", RUN, os.path.join(self.examples, name + ".py")], cwd=self.where,
                           timeout=600)
                self.assertEqual(got.returncode, 0, _text(got.stderr))
                with open(os.path.join(self.examples, "output", name + ".txt"), "rb") as f:
                    kept = f.read()
                self.assertEqual(_lf(got.stdout), _lf(kept))
                used = [l.split("\t", 1)[1] for l in _text(got.stderr).splitlines() if l.startswith("ERGOFORGE\t")]
                self.assertEqual(len(used), 1, _text(got.stderr))
                self.assertTrue(os.path.normcase(used[0]).startswith(os.path.normcase(self.site)), used[0])

    def test_the_runner(self):
        out = os.path.join(self.examples, "output")
        kept = {}
        for name in run_all.NAMES:
            with open(os.path.join(out, name + ".txt"), "rb") as f:
                kept[name] = f.read()
            os.remove(os.path.join(out, name + ".txt"))
        try:
            got = _run([self.python, os.path.join(self.examples, "run_all.py")], cwd=self.where, timeout=600)
            self.assertEqual(got.returncode, 0, _text(got.stderr))
            for name in run_all.NAMES:
                with self.subTest(example=name):
                    with open(os.path.join(out, name + ".txt"), "rb") as f:
                        self.assertEqual(f.read(), kept[name])
        finally:
            for name, data in kept.items():
                with open(os.path.join(out, name + ".txt"), "wb") as f:
                    f.write(data)


if __name__ == "__main__":
    unittest.main()
