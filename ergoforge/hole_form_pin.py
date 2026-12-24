# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""hole_form_pin: where the library hole-form is read from, and the check that it is the release pinned.

ErgoForge's searches over sets, its "what would settle it" and its finder of clashing statements are those of the
library hole-form (MIT licence). ErgoForge holds no copy of them. `hole_form_pin.json`, beside this file, names the
release and the sha256 of the release's manifest; the manifest names every file of the release with its sha256.

The library is read from one of three places, in this order:

    1. the folder named by the environment variable HOLE_FORM_HOME, and no other when it is set;
    2. the folder named by "home" in the pin, when the pin has one and the folder is there. The pin kept here names
       none, so that what is tested is what a user installs;
    3. the installed package hole-form, which `pip install ergoforge` brings at the exact release, with the
       manifests in holeform_releases/ beside holeform/. It is found without being imported.

The check is the same in each: the manifest must have the sha256 pinned, and every file it names must have the bytes
it names.

    verify()    -> the verified home as a path. Raises PinError, in a plain sentence naming what failed, when the pin
                   cannot be read, the library is in none of the places, the manifest is absent or is not the one
                   pinned, a file is missing, or a file's bytes differ.
    holeform()  -> the modules ErgoForge uses (search, find), read from the verified home and from nowhere else. A
                   folder is put first on sys.path; for an installed package sys.path is left as it is. A `holeform`
                   already read from anywhere else is refused, and so is a package that does not say it is the release
                   pinned. Checked once in a process.

Nothing here is read when ErgoForge is imported: `import ergoforge` works without the library, and the first search
makes the check. Standard library only.

    python -B ergoforge/hole_form_pin.py      -> says whether the pin holds
"""
import hashlib
import importlib
import importlib.util
import json
import os
import pathlib
import sys
import types

PIN = pathlib.Path(__file__).resolve().parent / "hole_form_pin.json"
ENVIRONMENT = "HOLE_FORM_HOME"
PACKAGE = "holeform"
MANIFESTS_FOLDER = "releases"             # in the library's repository
MANIFESTS_INSTALLED = "holeform_releases"  # in the installed package, beside holeform/
_LOADED = None


if __package__:
    from .terms import PinError                 # one class for both pins, public as ergoforge.PinError
else:                                           # run as a script: the package is read from the folder above
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    from ergoforge.terms import PinError        # noqa: E402


def _read(pin_path):
    pin_path = pathlib.Path(pin_path)
    try:
        pin = json.loads(pin_path.read_text(encoding="utf-8"))
        return pin_path, pin.get("home"), pin["release"], pin["release_sha256"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise PinError("The pin of hole-form, %s, cannot be read: %s." % (pin_path, e))


def _installed():
    """The folder that holds an installed hole-form (holeform/ with holeform_releases/ beside it), or None. The
    package is looked for and not imported, so nothing of it runs before its files are checked."""
    try:
        spec = importlib.util.find_spec(PACKAGE)
    except (ImportError, ValueError):
        return None
    if spec is None or not spec.origin:
        return None
    try:
        home = pathlib.Path(spec.origin).resolve().parents[1]
    except (OSError, IndexError):
        return None
    return home if (home / MANIFESTS_INSTALLED).is_dir() else None


def _locate(pin_path):
    """(home, the folder of its manifests, whether it is an installed package)."""
    named = os.environ.get(ENVIRONMENT)
    home = named or _read(pin_path)[1]
    if home is not None:
        home = pathlib.Path(home)
        if not home.is_absolute():
            home = (pathlib.Path(pin_path).parent / home).resolve()
        if home.is_dir():
            return home, home / MANIFESTS_FOLDER, False
    if named:
        raise PinError("The home of hole-form, %s, named by the environment variable %s, is not there." % (
            home, ENVIRONMENT))
    installed = _installed()
    if installed is None:
        try:
            spec = importlib.util.find_spec(PACKAGE)
        except (ImportError, ValueError):
            spec = None
        found = ("the package named %s at %s carries no release manifests beside it" % (PACKAGE, spec.origin)
                 if spec is not None and spec.origin else "no installed package hole-form was found")
        raise PinError("The home of hole-form, %s, named by %s, is not there, and %s." % (home, pin_path, found)
                       if home is not None else "The pin %s names no home, and %s." % (pin_path, found))
    return installed, installed / MANIFESTS_INSTALLED, True


def verify(pin_path=PIN):
    pin_path, _, release, want = _read(pin_path)
    home, manifests, _ = _locate(pin_path)
    man = manifests / (release + ".json")
    if not man.is_file():
        raise PinError("The manifest of release %s is not in %s." % (release, manifests))
    raw = man.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != want:
        raise PinError("The manifest of release %s in %s has sha256 %s. The pin %s names %s." % (
            release, home, got, pin_path, want))
    try:
        files = json.loads(raw.decode("utf-8"))["files"]
    except (ValueError, KeyError, TypeError) as e:
        raise PinError("The manifest of release %s cannot be read: %s." % (release, e))
    for rel, sha in sorted(files.items()):
        f = home / rel
        if not f.is_file():
            raise PinError("The file %s of release %s is missing from %s." % (rel, release, home))
        if hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            raise PinError("The file %s in %s is not the file of release %s, because its bytes differ." % (
                rel, home, release))
    return home


def _inside(path, folder):
    try:
        pathlib.Path(path).resolve().relative_to(pathlib.Path(folder).resolve())
        return True
    except (ValueError, TypeError, OSError):
        return False


def _came_from(module, home):
    where = getattr(module, "__file__", None)
    if not (where and _inside(where, home / PACKAGE)):
        raise PinError("The module %s was read from %s, which is outside the pinned home %s." % (
            module.__name__, where, home))


def holeform(pin_path=PIN):
    """The modules of the pinned release that ErgoForge uses, as a namespace: search, find, home, release."""
    global _LOADED
    if _LOADED is not None:
        return _LOADED
    home = verify(pin_path)
    release = _read(pin_path)[2]
    for name in sorted(n for n in sys.modules if n == PACKAGE or n.startswith(PACKAGE + ".")):
        if sys.modules[name] is not None:
            _came_from(sys.modules[name], home)
    if not _locate(pin_path)[2]:
        h = str(home)
        sys.path[:] = [h] + [p for p in sys.path if p != h]
    package = importlib.import_module(PACKAGE)
    search = importlib.import_module(PACKAGE + ".search")
    find = importlib.import_module(PACKAGE + ".find")
    for m in (package, search, find):
        _came_from(m, home)
    if getattr(package, "RELEASE", None) != release:
        raise PinError("The package in %s says that it is release %s. The pin names %s." % (
            home, getattr(package, "RELEASE", None), release))
    _LOADED = types.SimpleNamespace(search=search, find=find, home=home, release=release)
    return _LOADED


if __name__ == "__main__":
    try:
        print("The pin holds: release %s, read from %s." % (holeform().release, holeform().home))
    except PinError as e:
        sys.exit(str(e))
