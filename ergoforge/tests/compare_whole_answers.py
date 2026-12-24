# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Compares whole answers of one state of the library with those of another.

The questions are those of compare_answers.py (the named fixtures, the pieces of
tests/generate.py, the six examples, each with every question form put of every thing). For every answer this script
keeps, whole and unmapped:

- the answer's record (sentences.answer_record), the answer's sentences included;
- every field of the Answer object itself, made plain (`raw`): the settling sets of "what would settle it" in their
  order, the single values "in this case", the "complete" flag, the grounds, the removal sets, the accounts and their
  routes, and every other field, so that nothing the record leaves out escapes the comparison.

For every piece stood in it keeps the read-back's notes whole (kind, the numbers named, and the text) and the case's
conclusions; for every body, the audit's findings whole.

    python ergoforge/tests/compare_whole_answers.py write  DIR      the records, one file per unit, written as each lands
    python ergoforge/tests/compare_whole_answers.py compare DIR     the same records made now, compared with DIR's

The method of "what would settle it" is the one in force (ERGOFORGE_SETTLE).
"""
import importlib.util
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def _own_copy():
    """A copy of compare_answers.py under a name of its own. This file replaces four of its functions below, and
    another user of compare_answers.py in the same process must not see them replaced."""
    spec = importlib.util.spec_from_file_location("own_copy", os.path.join(HERE, "compare_answers.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)         # puts the repository root on the path
    return module


BASE = _own_copy()
from ergoforge import questions as Q        # noqa: E402
from ergoforge import readback as RB        # noqa: E402

EXPANDED = ("Line", "Open", "Account", "Route")


def plain(x):
    """x as plain data, every order kept: an object of the answer's own classes as its fields; a set as a sorted list;
    a mapping with its keys in sorted order; anything else as its repr (refused where the repr would name a place in
    memory, so that nothing compared can differ from run to run for that reason alone)."""
    name = type(x).__name__
    if name in EXPANDED:
        return {"class": name, "fields": {k: plain(v) for k, v in sorted(vars(x).items())}}
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    if isinstance(x, tuple) and hasattr(x, "_fields"):
        return repr(x)
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if isinstance(x, (set, frozenset)):
        return sorted((plain(v) for v in x), key=repr)
    if isinstance(x, dict):
        return [[plain(k), plain(v)] for k, v in sorted(x.items(), key=lambda kv: repr(kv[0]))]
    r = repr(x)
    if " at 0x" in r:
        raise TypeError("A field of an answer holds %s, which this comparison cannot make plain." % name)
    return r


def raw(a):
    return {k: plain(v) for k, v in sorted(vars(a).items()) if k not in ("system", "question")}


def full_record(a):
    return {"record": BASE.masked(a.record()), "raw": raw(a)}


def answer_line(body, q, stand, case=None, across=False):
    try:
        a = body.ask(q, standing_in=stand, case=case, across=across)
        rec = full_record(a)
    except (KeyError, ValueError, TypeError) as e:
        rec = {"raised": type(e).__name__, "message": str(e)}
    return BASE._dump({"question": [q.form, repr(getattr(q, "target", None)), repr(getattr(q, "change", None)),
                                   getattr(q, "so", None)], "record": rec})


def piece_lines(piece, case):
    out = []
    try:
        notes = RB.check(piece, case)
        out.append(BASE._dump({"notes": [[n.kind, list(n.data), n.text] for n in notes.items]}))
    except Exception as e:      # noqa: BLE001  (what was raised is itself compared)
        out.append(BASE._dump({"notes raised": type(e).__name__, "message": str(e)}))
    if piece.confirmed:
        try:
            c = Q.conclusions(piece, case)
            out.append(BASE._dump({"conclusions": sorted([repr(k), repr(v)] for k, v in c.items())}))
        except Exception as e:      # noqa: BLE001
            out.append(BASE._dump({"conclusions raised": type(e).__name__}))
    return out


def unit_lines(body, stand, case, across=False, seed=0):
    lines = _rb1_unit_lines(body, stand, case, across, seed)
    cs = case if isinstance(case, list) else ([case] if case is not None else [])
    try:
        lines.append(BASE._dump({"audit": BASE.masked(body.audit(cs).record())}))
    except Exception as e:      # noqa: BLE001
        lines.append(BASE._dump({"audit raised": type(e).__name__, "message": str(e)}))
    return lines


if os.environ.get("HS_UNGATED") == "1":
    # for measuring the search by proofs where the library does not use it
    Q._keeps_answers = lambda system, ids: True

_rb1_unit_lines = BASE.unit_lines
BASE.mapped_record = full_record
BASE.answer_line = answer_line
BASE.piece_lines = piece_lines
BASE.unit_lines = unit_lines


def units():
    return BASE.units()


def write(folder):
    os.makedirs(folder, exist_ok=True)
    total = 0
    for name, fn in units():
        t0 = time.time()
        lines = fn()
        with open(os.path.join(folder, BASE._fname(name)), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        total += len(lines)
        print("%-40s %5d lines  %.1fs" % (name, len(lines), time.time() - t0), flush=True)
    print("total lines:", total)


def compare(folder, log=None, only=None):
    """(units compared, lines compared, [(unit, line number, before, after)]). `only`: names of units to compare."""
    diffs, n_units, n_lines = [], 0, 0
    for name, fn in units():
        if only is not None and name not in only:
            continue
        t0 = time.time()
        with open(os.path.join(folder, BASE._fname(name)), encoding="utf-8") as f:
            before = f.read().rstrip("\n").split("\n")
        after = fn()
        n_units += 1
        n_lines += max(len(before), len(after))
        here = 0
        for i in range(max(len(before), len(after))):
            x = before[i] if i < len(before) else None
            y = after[i] if i < len(after) else None
            if x != y:
                diffs.append((name, i + 1, x, y))
                here += 1
        if log:
            log("%-40s %5d lines  %d differ  %.1fs" % (name, len(after), here, time.time() - t0))
    return n_units, n_lines, diffs


if __name__ == "__main__":
    what, folder = sys.argv[1], sys.argv[2]
    if what == "write":
        write(folder)
    else:
        u, n, d = compare(folder, log=lambda s: print(s, flush=True))
        print("units %d, lines %d, differences %d" % (u, n, len(d)))
        if len(sys.argv) > 3:       # every difference, whole, one JSON line each
            with open(sys.argv[3], "w", encoding="utf-8", newline="\n") as f:
                for name, i, x, y in d:
                    f.write(json.dumps({"unit": name, "line": i, "before": x, "after": y}) + "\n")
        for name, i, x, y in d[:5]:
            print("DIFF %s line %d\n  before %s\n  after  %s" % (name, i, (x or "")[:2000], (y or "")[:2000]))
        sys.exit(1 if d else 0)
