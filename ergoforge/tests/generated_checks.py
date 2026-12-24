# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Shared helpers of the oracles written apart from the library: pieces held as plain data and built through the
library's public calls, a reading of the statements held always as constraints on things that are so or not so, and
the files each run writes as it goes.

Nothing here reads the library's own reasoning. The meaning given to each kind of statement is the one the guide
gives ("Building a piece"): if this then that for the kinds that lead one way, that only if this for "required for",
each exactly when the other for "defined as", not both, exactly one, at least one. A statement held always with an
exception holds wherever the exception is so or the statement's condition is met. Statements held normally or
possibly never make a piece unable to stand.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import ergoforge as ef

ONE_WAY = (ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR, ef.KIND_OF, ef.GOES_WITH, ef.BRINGS_ABOUT)
TWO_SIDED = ONE_WAY + (ef.REQUIRED_FOR, ef.DEFINED_AS, ef.CANNOT_BOTH)
MANY = (ef.ONE_OF, ef.AT_LEAST_ONE)
WHEN_THEN = (ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR)


# ---------------------------------------------------------------- the runs

def seeds(first, count):
    """The seeds of a run: the test's own count, or CHECK_SEEDS for a trial."""
    return range(first, first + int(os.environ.get("CHECK_SEEDS", str(count))))


def out_dir(prefix):
    """The folder CHECK_OUT names, or a new temporary folder; never one inside the repository."""
    d = os.environ.get("CHECK_OUT")
    if not d:
        return tempfile.mkdtemp(prefix=prefix)
    os.makedirs(d, exist_ok=True)
    return d


class Log:
    """A progress file with one line per seed, and a file of failures with one JSON line each."""

    def __init__(self, folder, name, fresh=True):
        self.folder = folder
        self.progress_path = os.path.join(folder, name + "-progress.txt")
        self.failures_path = os.path.join(folder, name + "-failures.jsonl")
        if fresh:
            open(self.progress_path, "w").close()
            open(self.failures_path, "w").close()
        self.t0 = time.time()

    def seed(self, seed, counts):
        with open(self.progress_path, "a", encoding="utf-8") as f:
            f.write("seed %d: %s; %.1fs in all\n" % (seed, json.dumps(dict(sorted(counts.items()))),
                                                     time.time() - self.t0))

    def line(self, text):
        with open(self.progress_path, "a", encoding="utf-8") as f:
            f.write(text + "\n")

    def failure(self, row):
        with open(self.failures_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def second_pass(test_file, flag, steps, count, out):
    """Run `test_file` again in a new process, with ERGOFORGE_CLASH_STEPS set to `steps` (the library reads it when
    it is imported), and return the JSON its last line of output gives."""
    env = dict(os.environ, ERGOFORGE_CLASH_STEPS=str(steps), CHECK_SEEDS=str(count), CHECK_OUT=out)
    got = subprocess.run([sys.executable, "-B", test_file, flag], env=env, capture_output=True, text=True,
                         cwd=os.path.dirname(os.path.abspath(test_file)))
    if got.returncode != 0:
        raise AssertionError("the second pass failed to run:\n" + got.stdout[-3000:] + got.stderr[-3000:])
    return json.loads(got.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- pieces as plain data

class St:
    """One statement as plain data. A literal is (phrase, so). `this` is a list of literals that must all be so,
    `that` one literal, `among` a list for "one of" and "at least one"; `exc` is (phrase, so, if_unknown)."""

    def __init__(self, kind, holds, held, this=None, that=None, among=None, exc=None, src=0):
        self.kind, self.holds, self.held, self.src = kind, holds, held, src
        self.this, self.that, self.among, self.exc = list(this or []), that, list(among or []), exc

    def phrases(self):
        out = [x for x, _ in self.this] + [x for x, _ in self.among]
        if self.that:
            out.append(self.that[0])
        if self.exc:
            out.append(self.exc[0])
        return out

    def words(self):
        def lit(l):
            return l[0] if l[1] else "not " + l[0]
        if self.kind in MANY:
            text = "%s of [%s]" % (self.kind, ", ".join(lit(l) for l in self.among))
        else:
            text = "[%s] %s %s" % (" and ".join(lit(l) for l in self.this), self.kind, lit(self.that))
        if self.exc:
            text += ", unless %s (%s)" % (lit(self.exc[:2]), self.exc[2])
        return "%s, %s" % (self.holds, text)


def as_lit(l):
    return l[0] if l[1] else ef.Not(l[0])


def state(piece, sources, st):
    """Take a statement down through Piece.state and confirm it."""
    kw = {"kind": st.kind, "holds": st.holds, "held": st.held, "on": [sources[st.src % len(sources)]]}
    if st.kind in MANY:
        kw["among"] = [as_lit(l) for l in st.among]
    elif st.kind in WHEN_THEN:
        kw["when"] = [as_lit(l) for l in st.this]
        kw["then"] = as_lit(st.that)
    else:
        kw["this"] = [as_lit(l) for l in st.this]
        kw["that"] = as_lit(st.that)
    if st.exc:
        kw["except_when"] = as_lit(st.exc[:2])
        kw["if_unknown"] = st.exc[2]
    s = piece.state(**kw)
    s.confirm()
    return s


def random_statement(rng, things, kinds, holds=(ef.ALWAYS, ef.ALWAYS, ef.NORMALLY, ef.NORMALLY, ef.POSSIBLY),
                     negate=0.3, exception=0.2):
    def lit(x):
        return (x, rng.random() >= negate)
    k = rng.choice(kinds)
    h = rng.choice(holds)
    held = rng.choice(ef.FIRMNESS)
    if k in MANY:
        st = St(k, h, held, among=[lit(x) for x in rng.sample(things, min(len(things), rng.choice((2, 3))))])
    else:
        this = rng.sample(things, rng.choice((1, 1, 2)) if len(things) > 2 else 1)
        rest = [x for x in things if x not in this]
        st = St(k, h, held, this=[lit(x) for x in this], that=lit(rng.choice(rest)))
    free = [x for x in things if x not in st.phrases()]
    if free and rng.random() < exception:
        st.exc = (rng.choice(free), rng.random() >= negate, rng.choice(ef.IF_UNKNOWN))
    st.src = rng.randrange(2)
    return st


# ---------------------------------------------------------------- statements held always as constraints

def holds_lit(a, l):
    return a[l[0]] == l[1]


def strict_test(st):
    """The test a way of falling must pass for a statement held always, or None for one that never makes a piece
    unable to stand (held normally or possibly)."""
    if st.holds != ef.ALWAYS:
        return None
    k = st.kind
    if k in MANY:
        if k == ef.ONE_OF:
            plain = lambda a: sum(holds_lit(a, l) for l in st.among) == 1
        else:
            plain = lambda a: any(holds_lit(a, l) for l in st.among)
    else:
        A = lambda a: all(holds_lit(a, l) for l in st.this)
        B = lambda a: holds_lit(a, st.that)
        if k == ef.REQUIRED_FOR:
            plain = lambda a: (not B(a)) or A(a)
        elif k == ef.DEFINED_AS:
            plain = lambda a: A(a) == B(a)
        elif k == ef.CANNOT_BOTH:
            plain = lambda a: not (A(a) and B(a))
        else:
            plain = lambda a: (not A(a)) or B(a)
    if st.exc:
        e = st.exc[:2]
        return lambda a: holds_lit(a, e) or plain(a)
    return plain


def can_stand(things, constraints):
    """Whether some way the things (each so or not so) can fall meets every constraint. constraints: [(the things
    it reads, test)]. A backtracking search that tests each constraint as soon as its things are all given."""
    order = list(things)
    pos = {x: i for i, x in enumerate(order)}
    at = [[] for _ in order]
    for reads, test in constraints:
        if not reads:
            if not test({}):
                return False
            continue
        at[max(pos[x] for x in reads)].append(test)
    a = {}

    def go(i):
        if i == len(order):
            return True
        for v in (True, False):
            a[order[i]] = v
            if all(t(a) for t in at[i]) and go(i + 1):
                return True
        del a[order[i]]
        return False
    return go(0)
