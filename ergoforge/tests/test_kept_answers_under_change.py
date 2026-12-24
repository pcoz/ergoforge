# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An answer keeps what it says: changing what the caller still holds afterwards changes nothing in it.

Each seed gives a piece (sometimes with amounts, and sometimes with a second piece and a joint), a case and a
question of every form. After each answer its record and its sentences are taken. Then every attribute of every
object the caller still holds (the body, the pieces and their sources, statements and definitions, the joint, the
case, each of its sources and facts, the question and the phrases wrapped in it, and the lists the caller passed)
is set to another value, one at a time, and set back. A refusal is fine. Afterwards, and after each change, the
record and the sentences must be as before, byte for byte.

CHECK_SEEDS gives a smaller count for a trial; CHECK_OUT the folder for the progress file and the failures.
"""
import json
import random
import unittest
from collections import Counter
from fractions import Fraction

import ergoforge as ef
import generated_checks as G
from ergoforge import _public

FIRST_SEED = 122000
SEEDS = 200

KINDS = [ef.FOLLOWS_FROM, ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR, ef.REQUIRED_FOR, ef.KIND_OF, ef.DEFINED_AS,
         ef.GOES_WITH, ef.BRINGS_ABOUT, ef.BRINGS_ABOUT, ef.BRINGS_ABOUT, ef.CANNOT_BOTH, ef.ONE_OF, ef.AT_LEAST_ONE]
CHANGED = "changed by the caller"


# ---------------------------------------------------------------- what the caller holds

class Held:
    """The objects a caller holds after building a body, a case and a question, each with a label."""

    def __init__(self):
        self.objects = []
        self.lists = []

    def add(self, label, obj):
        if obj is not None and not any(o is obj for _, o in self.objects):
            self.objects.append((label, obj))
        return obj

    def passed(self, label, value):
        """A list the caller passed to the library and still holds."""
        self.lists.append((label, value))
        return value


def build(seed):
    """(body, the piece stood in, the case or cases, questions, across, what the caller holds, words)."""
    rng = random.Random(seed)
    held = Held()
    words = {}
    things = ["the %s light is on" % c for c in ("red", "green", "blue", "white")]
    p = held.add("piece", ef.Piece.begin(about="a panel", by="generated"))
    srcs = [held.add("piece source", p.source("the panel manual")), held.add("piece source", p.source("experience"))]
    for x in things:
        p.thing(x)
    valued = rng.random() < 0.35
    if valued:
        p.thing("the dial", values=["low", "middle", "high"])
    sts = [G.random_statement(rng, things, KINDS, exception=0.3) for _ in range(rng.randint(2, 5))]
    if not any(s.kind == ef.BRINGS_ABOUT and s.holds != ef.POSSIBLY for s in sts):
        sts.append(G.St(ef.BRINGS_ABOUT, ef.NORMALLY, ef.SURE, this=[(things[0], True)], that=(things[1], True)))
    for st in sts:
        held.add("statement", G.state(p, srcs, st))
    words["statements"] = [s.words() for s in sts]
    amounts = rng.random() < 0.35
    if amounts:
        for a in ("the voltage", "the current draw", "the total load"):
            p.amount(a, "volt")
        p.limit("the load is high", "{the total load}", ef.OVER, "100 volt")
        d = held.add("definition", p.define("the total load", "{the voltage} + {the current draw}",
                                            on=held.passed("the sources of the definition", [srcs[0]]),
                                            held=ef.SURE))
        d.confirm()
        s = held.add("statement", p.state(kind=ef.FOLLOWS_FROM, when="the load is high", then=things[2],
                                          holds=ef.NORMALLY, on=[srcs[1]], held=ef.FAIRLY_SURE))
        s.confirm()
    p.confirm(by="generated")

    case = held.add("case", ef.Case.begin(p, about="the case of seed %d" % seed))
    cs = [held.add("case source", case.source("the log")), held.add("case source", case.source("a witness"))]
    for x in rng.sample(things, rng.randint(0, 2)):
        lit = held.add("phrase given", ef.Not(x)) if rng.random() < 0.3 else x
        held.add("fact", case.given(lit, on=held.passed("the sources of a fact", [rng.choice(cs)]),
                                    held=rng.choice(ef.FIRMNESS), said="said %s" % x))
    if valued and rng.random() < 0.6:
        held.add("fact", case.given(held.add("value given", ef.Is("the dial", rng.choice(["low", "high"]))),
                                    on=[cs[0]], held=ef.SURE))
    if rng.random() < 0.4:
        held.add("fact", case.given("the curtains are faded", on=[cs[1]], held=ef.UNSURE))
    if amounts:
        held.add("fact", case.amount("the voltage", "%d volt" % rng.randint(40, 80), on=[cs[0]], held=ef.SURE))
        if rng.random() < 0.5:
            held.add("fact", case.amount("the current draw", between=("%d volt" % rng.randint(0, 20), "60 volt"),
                                         on=held.passed("the sources of an amount", [cs[1]]), held=ef.FAIRLY_SURE))

    cases, across, pieces, joints = case, False, [p], []
    if rng.random() < 0.25:
        q2 = held.add("second piece", ef.Piece.begin(about="a meter", by="generated"))
        s2 = held.add("piece source", q2.source("the meter manual"))
        other = ["the needle moves", "the meter hums"]
        for x in other:
            q2.thing(x)
        held.add("statement", q2.state(kind=ef.FOLLOWS_FROM, when=other[0], then=other[1], holds=ef.ALWAYS,
                                       on=[s2], held=ef.SURE)).confirm()
        q2.confirm(by="generated")
        j = held.add("joint", ef.Joint.begin(p, q2, by="an electrician"))
        j.correspond(a=rng.choice(things), b=other[0], how=rng.choice([ef.EACH_EXACTLY, ef.A_GIVES_B, ef.B_GIVES_A]),
                     why="wired together", held=ef.FAIRLY_SURE,
                     carries=held.passed("what the correspondence carries", [ef.WHAT_FOLLOWS]))
        j.confirm(by="an electrician")
        c2 = held.add("case", ef.Case.begin(q2, about="the meter's case"))
        held.add("fact", c2.given(other[0], on=[held.add("case source", c2.source("the reading"))], held=ef.SURE))
        cases = held.passed("the cases of the question", [case, c2])
        across, pieces, joints = True, [p, q2], [j]
        words["joint"] = j.say()
    body = held.add("body", ef.Body(held.passed("the pieces of the body", pieces),
                                    held.passed("the joints of the body", joints)))

    def phrase(x):
        return held.add("phrase asked", ef.Not(x)) if rng.random() < 0.3 else x
    t = rng.choice(things)
    change = rng.choice([x for x in things if x != t])
    questions = [ef.IsItSo(phrase(t)), ef.CouldItBe(phrase(t)), ef.Why(t, so=True), ef.Why(t, so=False),
                 ef.WhatWouldSettle(phrase(t)), ef.WhatIf(change, about=t), ef.WhatCouldAccountFor(t)]
    if valued:
        questions.append(ef.IsItSo(held.add("value asked", ef.Is("the dial", "middle"))))
    if amounts:
        questions.append(ef.IsItSo("the load is high"))
    return body, p, cases, questions, across, held, words


# ---------------------------------------------------------------- changing what is held

def attribute_names(obj):
    """Every attribute of the object that holds data: those in its __dict__ and its slots, and the public members
    the guide lists for its class that are not methods."""
    names = set(getattr(obj, "__dict__", {})) - {"_sealed"}
    for klass in type(obj).__mro__:
        names |= set(getattr(klass, "__slots__", ()))
    for name in _public.MEMBERS.get(type(obj).__name__, ()):
        try:
            value = getattr(obj, name)
        except Exception:
            continue
        if not callable(value):
            names.add(name)
    return sorted(names)


def another(value):
    """Another value of the same kind where there is one."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float, Fraction)):
        return value + 1
    if isinstance(value, str):
        return value + " (" + CHANGED + ")"
    if isinstance(value, tuple):
        return value[:-1] if value else (CHANGED,)
    if isinstance(value, list):
        return value[:-1] if value else [CHANGED]
    if isinstance(value, dict):
        return {} if value else {CHANGED: CHANGED}
    return None if value is not None else CHANGED


def snapshot(answer):
    try:
        return json.dumps(answer.record(), sort_keys=True, ensure_ascii=False, default=repr), answer.say()
    except Exception as e:          # an answer that cannot be read is an answer changed
        return "raised %s: %s" % (type(e).__name__, e), None


def sweep(answer, held, before, S, failures):
    """Set each attribute of each held object to another value and back, and each list passed to the library to
    another content and back; record whether each change was refused, made no difference, or changed the answer."""
    def check(where, what):
        now = snapshot(answer)
        if now != before:
            S["changed with effect"] += 1
            failures.append({"changed": where, "class and attribute": what, "record before": before[0][:4000], "record after": now[0][:4000],
                             "sentences before": before[1], "sentences after": now[1]})
            return True
        S["changed without effect"] += 1
        return False

    for label, obj in held.objects:
        for name in attribute_names(obj):
            try:
                old = getattr(obj, name)
            except Exception:
                continue
            where = "%s (%s).%s" % (type(obj).__name__, label, name)
            try:
                setattr(obj, name, another(old))
            except Exception:
                S["refused"] += 1
                continue
            what = "%s.%s" % (type(obj).__name__, name)
            check(where, what)
            try:
                setattr(obj, name, old)
            except Exception as e:
                failures.append({"changed": where, "class and attribute": what, "could not be set back": "%s: %s" % (type(e).__name__, e)})
            if isinstance(old, list) and not isinstance(obj, (ef.Answer,)):
                old.append(CHANGED)
                check(where + " (its list added to in place)", what + " (in place)")
                old.pop()
            if isinstance(old, dict):
                old[CHANGED] = CHANGED
                check(where + " (its dictionary added to in place)", what + " (in place)")
                old.pop(CHANGED)
    for label, value in held.lists:
        saved = list(value)
        value.clear()
        check("the list of %s, emptied in place" % label, "list passed: " + label)
        value.extend(saved)
        value.append(CHANGED)
        check("the list of %s, added to in place" % label, "list passed: " + label)
        value.pop()


def judge(seed, log):
    S = Counter()
    body, p, cases, questions, across, held, words = build(seed)
    for q in questions:
        held_q = Held()
        held_q.objects, held_q.lists = list(held.objects), list(held.lists)
        held_q.add("question", q)
        for name in attribute_names(q):
            inner = getattr(q, name, None)
            if isinstance(inner, (ef.Not, ef.Is)):
                held_q.add("phrase in the question", inner)
        try:
            a = body.ask(q, standing_in=p, case=cases, across=across)
        except Exception as e:
            S["question refused: %s" % type(e).__name__] += 1
            continue
        S["answers"] += 1
        S["form %s" % type(q).__name__] += 1
        S["outcome %s" % a.outcome] += 1
        before = snapshot(a)
        if snapshot(a) != before:
            S["failures"] += 1
            log.failure({"seed": seed, "kind": "the record differs between two readings with nothing changed",
                         "question": before[0][:300]})
            continue
        failures = []
        sweep(a, held_q, before, S, failures)
        if snapshot(a) != before:
            failures.append({"changed": "everything set back", "class and attribute": "everything set back",
                             "record after": snapshot(a)[0][:4000]})
        for f in failures:
            S["failures"] += 1
            log.failure(dict({"seed": seed, "kind": "the answer changed after the caller changed what it holds",
                              "question form": type(q).__name__, "question": json.loads(before[0]).get("question"),
                              "outcome": a.outcome, "piece read back": p.say(),
                              "case read back": [c.say() for c in (cases if isinstance(cases, list) else [cases])],
                              "statements": words["statements"]}, **f))
    return S


class SelfCheck(unittest.TestCase):
    def test_sweep_sees_a_change(self):
        """The sweep sees a change in an answer that reads what the caller holds, and none in one that keeps its
        own copy: two made-up answers over an object with a phrase and a list."""
        class Box:
            pass
        box = Box()
        box.phrase, box.parts = "receipt", ["one"]

        class Reading:
            def record(self):
                return {"from": box.phrase, "parts": list(box.parts)}

            def say(self):
                return box.phrase

        class Keeping:
            def __init__(self):
                self.kept = {"from": box.phrase, "parts": list(box.parts)}

            def record(self):
                return dict(self.kept)

            def say(self):
                return self.kept["from"]
        held = Held()
        held.add("a box", box)
        for answer, effects in ((Reading(), {"Box.phrase", "Box.parts", "Box.parts (in place)"}), (Keeping(), set())):
            S, failures = Counter(), []
            sweep(answer, held, snapshot(answer), S, failures)
            self.assertEqual({f["class and attribute"] for f in failures}, effects)
            self.assertEqual((box.phrase, box.parts), ("receipt", ["one"]))


class KeptAnswers(unittest.TestCase):
    def test_kept(self):
        out = G.out_dir("check-kept-")
        log = G.Log(out, "kept")
        T = Counter()
        n = 0
        for seed in G.seeds(FIRST_SEED, SEEDS):
            S = judge(seed, log)
            T.update(S)
            log.seed(seed, S)
            n += 1
        where = Counter()
        with open(log.failures_path, encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                where[row.get("class and attribute", row["kind"])] += 1
        report = ["", "Kept answers: %d pieces (seeds from %d), %d answers, written to %s" % (
            n, FIRST_SEED, T["answers"], out),
            "  forms: " + ", ".join("%s %d" % (k[5:], v) for k, v in sorted(T.items()) if k.startswith("form ")),
            "  outcomes: " + ", ".join("%s %d" % (k[8:], v) for k, v in sorted(T.items()) if k.startswith("outcome ")),
            "  refused questions: %d" % sum(v for k, v in T.items() if k.startswith("question refused")),
            "  attributes whose change was refused %d, changed without effect %d, changed with effect %d" % (
                T["refused"], T["changed without effect"], T["changed with effect"]),
            "  changed with effect, by class and attribute: %s" % dict(where.most_common()),
            "  failures: %d" % T["failures"]]
        print("\n".join(report))
        log.line("\n".join(report))
        for k in ("refused", "changed without effect"):
            self.assertGreater(T[k], 0, "no attribute fell in the class '%s': the generator must be widened" % k)
        for form in ("IsItSo", "CouldItBe", "Why", "WhatWouldSettle", "WhatIf", "WhatCouldAccountFor"):
            self.assertGreater(T["form " + form], 0, "no question of the form %s was answered" % form)
        self.assertEqual(T["failures"], 0, "see %s" % log.failures_path)


if __name__ == "__main__":
    unittest.main()
