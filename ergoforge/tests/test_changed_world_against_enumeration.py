# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The sets of clashes of a changed world that cannot stand, against an enumeration written here, as shipped and
with the bound of the search for clashes at one step.

Each seed gives one "what if" question whose changed world cannot stand while the piece and the case stand as given.
A seed draws pieces and cases (attempt after attempt, each from its own seeded draw) until one has such a question;
the number of attempts is printed. A question the library declines because the change would bear back on something
it does not produce (a refusal the guide names and does not define closely enough to rebuild) is set aside, counted
and printed, and the seed draws again. The changed world is rebuilt here from the guide's account of "what if" (the table
of outcomes and "Questions about change"): the change is made so; every statement of what brings about what whose
effect is the changed thing is set aside, and so is every statement of another kind that mentions the changed thing
(either side, the possibilities, an exception); every other statement holds as it holds here; the facts of the case
are kept except those about the changed thing or about a thing it reaches along statements of what brings about what
(a statement held possibly reaches nothing). The question is licensed where such a chain leads from the changed thing
to the thing asked.

The enumeration lists every smallest set of the statements held always and the facts kept that cannot stand with the
change made, by trying the sets in order of size. Nothing here reads the library's reasoning: whether the case as
given stands, whether the question is licensed and whether the changed world stands are all worked out here.

As shipped, the answer must be PIECE_WANTING with exactly the enumeration's sets and clashes_complete true. In a new
process with ERGOFORGE_CLASH_STEPS at 1, the outcome must be the same, clashes_complete false, every set given one of
the enumeration's, and the limit said in the answer's sentences.

CHECK_SEEDS gives a smaller count for a trial; CHECK_OUT the folder for the progress file and the failures.
"""
import itertools
import json
import os
import random
import sys
import unittest
from collections import Counter

import ergoforge as ef
import generated_checks as G

FIRST_SEED = 125000
SEEDS = 100
MAX_ATTEMPTS = 2000
ONE_STEP = 1

BA = ef.BRINGS_ABOUT
OTHER_KINDS = [ef.FOLLOWS_FROM, ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR, ef.REQUIRED_FOR, ef.KIND_OF, ef.DEFINED_AS,
               ef.GOES_WITH, ef.CANNOT_BOTH, ef.CANNOT_BOTH, ef.ONE_OF, ef.AT_LEAST_ONE]
THINGS = ["the %s valve is open" % c for c in ("red", "green", "blue", "white", "black")]


def member_key(member):
    """The key of one member of a set of clashes, as the record gives it: what it is and its number (a statement by
    its number in the piece, a fact by its number in the case). Anything else is kept whole, so that it is seen."""
    if member.get("member") in ("statement", "particular"):
        return (member["member"], member["number"])
    return ("other", json.dumps(member, sort_keys=True, ensure_ascii=False))


def says_the_limit(answer, steps):
    """Whether the answer's sentences say that the search for clashes stopped at its limit of `steps` steps."""
    return ("limit of %d step" % steps) in answer.say()


# ---------------------------------------------------------------- the piece, the case and the question as plain data

class Draw:
    """One attempt: statements (G.St, numbered from 1 in this order), facts ((phrase, so), held), and the questions
    of it whose changed world cannot stand."""

    def __init__(self, seed, attempt):
        rng = random.Random(seed * 1000 + attempt)
        self.seed, self.attempt = seed, attempt
        n = rng.choice((4, 5, 5))
        self.things = THINGS[:n]
        order = self.things[:]
        rng.shuffle(order)
        self.statements = []
        for _ in range(rng.randint(2, 4)):
            e = rng.randrange(1, n)
            pool = [t for t in self.things if t != order[e]] if rng.random() < 0.15 else order[:e]
            causes = rng.sample(pool, min(len(pool), rng.choice((1, 1, 2))))
            st = G.St(BA, rng.choice((ef.ALWAYS, ef.ALWAYS, ef.ALWAYS, ef.NORMALLY, ef.NORMALLY, ef.POSSIBLY)),
                      rng.choice(ef.FIRMNESS), this=[(c, rng.random() >= 0.2) for c in causes],
                      that=(order[e], rng.random() >= 0.2), src=rng.randrange(2))
            free = [t for t in self.things if t not in st.phrases()]
            if free and rng.random() < 0.1:
                st.exc = (rng.choice(free), rng.random() >= 0.3, rng.choice(ef.IF_UNKNOWN))
            self.statements.append(st)
        for _ in range(rng.randint(2, 4)):
            self.statements.append(G.random_statement(
                rng, self.things, OTHER_KINDS, holds=(ef.ALWAYS, ef.ALWAYS, ef.ALWAYS, ef.NORMALLY, ef.POSSIBLY),
                exception=0.15))
        rng.shuffle(self.statements)
        self.facts = [((t, rng.random() >= 0.35), rng.choice(ef.FIRMNESS))
                      for t in rng.sample(self.things, rng.randint(1, 3))]
        self.rng = rng

    # the reading of the statements, apart from the library

    def downstream(self, change):
        edges = {}
        for st in self.statements:
            if st.kind == BA and st.holds != ef.POSSIBLY:
                for c, _ in st.this:
                    edges.setdefault(c, set()).add(st.that[0])
        seen, todo = set(), [change]
        while todo:
            for y in edges.get(todo.pop(), ()):
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen

    def kept_statements(self, change):
        """(number, statement) of each statement that holds in the changed world."""
        out = []
        for i, st in enumerate(self.statements):
            if st.kind == BA:
                if st.that[0] == change:
                    continue
            elif change in st.phrases():
                continue
            out.append((i + 1, st))
        return out

    def kept_facts(self, change):
        """(number, fact) of each fact of the case kept in the changed world."""
        down = self.downstream(change)
        return [(j + 1, f) for j, f in enumerate(self.facts) if f[0][0] != change and f[0][0] not in down]

    def members(self, change=None):
        """The members that can make a world unable to stand, each (key, (things read, test)): the statements held
        always and the facts, of the changed world where a change is given, of the case as given otherwise."""
        sts = self.kept_statements(change) if change else [(i + 1, s) for i, s in enumerate(self.statements)]
        facts = self.kept_facts(change) if change else [(j + 1, f) for j, f in enumerate(self.facts)]
        out = []
        for number, st in sts:
            t = G.strict_test(st)
            if t is not None:
                out.append((("statement", number), (set(st.phrases()), t)))
        for number, (lit, _) in facts:
            out.append((("particular", number), ({lit[0]}, (lambda a, l=lit: G.holds_lit(a, l)))))
        return out

    def stands(self, constraints):
        return G.can_stand(self.things, constraints)

    def smallest_sets(self, change):
        """Every smallest set of the changed world's members that cannot stand with the change made."""
        members = self.members(change)
        made = ({change}, lambda a: a[change])
        found = []
        for size in range(1, len(members) + 1):
            for combo in itertools.combinations(members, size):
                keys = frozenset(k for k, _ in combo)
                if any(f <= keys for f in found):
                    continue
                if not self.stands([c for _, c in combo] + [made]):
                    found.append(keys)
        return found

    def question(self):
        """(change, asked, the enumeration's sets) for one question of this draw whose changed world cannot stand, the
        case as given standing; or None."""
        if not self.stands([c for _, c in self.members()]):
            return None
        found = []
        for change in self.things:
            down = self.downstream(change)
            for x in self.things:
                if x == change or x not in down:
                    continue
                made = ({change}, lambda a, c=change: a[c])
                if not self.stands([c for _, c in self.members(change)] + [made]):
                    found.append((change, x))
        if not found:
            return None
        change, x = self.rng.choice(found)
        return change, x, self.smallest_sets(change)

    def words(self):
        def lit(l):
            return l[0] if l[1] else "not " + l[0]
        return {"statements": ["%d. %s" % (i + 1, s.words()) for i, s in enumerate(self.statements)],
                "facts": ["%d. %s (%s)" % (j + 1, lit(l), h) for j, (l, h) in enumerate(self.facts)]}


def build(d):
    p = ef.Piece.begin(about="a generated set of valves", by="generated")
    srcs = [p.source("the valve manual"), p.source("the fitter")]
    for x in d.things:
        p.thing(x)
    for st in d.statements:
        G.state(p, srcs, st)
    p.confirm(by="generated")
    c = ef.Case.begin(p, about="the case")
    src = c.source("the log")
    for (x, so), held in d.facts:
        c.given(x if so else ef.Not(x), on=[src], held=held)
    return p, c


def declined_for_bearing_back(answer):
    """Whether the library declined the question because the change would bear back on something it does not
    produce ("Questions about change" in the guide). The guide names this refusal and does not define it closely
    enough to rebuild, so a question it declines is set aside, counted and not judged."""
    return answer.outcome == ef.NOT_REACHED and "bear back" in (answer.record().get("explanation") or "")


def ask(seed):
    """(draw, change, asked, the enumeration's sets, the answer, questions set aside as declined for bearing back)
    for the first attempt of a seed whose question's changed world cannot stand, or None after MAX_ATTEMPTS."""
    set_aside = 0
    for attempt in range(MAX_ATTEMPTS):
        d = Draw(seed, attempt)
        q = d.question()
        if q is None:
            continue
        change, x, sets = q
        p, c = build(d)
        a = ef.Body([p]).ask(ef.WhatIf(change, about=x), standing_in=p, case=c)
        if declined_for_bearing_back(a):
            set_aside += 1
            continue
        return d, change, x, sets, a, set_aside
    return None


def library_sets(answer):
    return [frozenset(member_key(m) for m in s) for s in (answer.record().get("clashes") or [])]


def words_of(sets):
    return sorted(sorted("%s %s" % k for k in s) for s in sets)


# ---------------------------------------------------------------- the two passes

def judge(seed, log, steps=None):
    """Counts for one seed. `steps` is None as shipped, or the bound the process was started with."""
    S = Counter()
    got = ask(seed)
    if got is None:
        S["seeds with no question"] += 1
        S["failures"] += 1
        log.failure({"seed": seed, "kind": "no question whose changed world cannot stand in %d attempts" %
                     MAX_ATTEMPTS})
        return S, None
    d, change, x, sets, a, set_aside = got
    S["questions set aside as declined for bearing back"] += set_aside
    r = a.record()
    lib = library_sets(a)
    S["questions"] += 1
    S["attempts"] += d.attempt + 1
    S["outcome " + a.outcome] += 1
    S["the enumeration: one set" if len(sets) == 1 else "the enumeration: several sets"] += 1
    with_fact = any(k[0] == "particular" for s in sets for k in s)
    S["a fact of the case in a set" if with_fact else "no fact of the case in any set"] += 1
    problems = []
    if a.outcome != ef.PIECE_WANTING:
        problems.append("the outcome is not PIECE_WANTING")
    if steps is None:
        if set(lib) != set(sets) or len(lib) != len(set(lib)):
            problems.append("the sets are not those of the enumeration")
        if r.get("clashes_complete") is not True:
            problems.append("clashes_complete is not true as shipped")
    else:
        if r.get("clashes_complete") is not False:
            problems.append("clashes_complete is not false at the bound")
        if any(s not in sets for s in lib):
            problems.append("a set given at the bound is not one of the enumeration's")
        if not says_the_limit(a, steps):
            problems.append("the limit is not said at the bound")
        S["sets given at the bound: %s" % ("none" if not lib else "all" if set(lib) == set(sets) else "some")] += 1
    for problem in problems:
        S["failures"] += 1
        S["failure: " + problem] += 1
        log.failure({"seed": seed, "attempt": d.attempt, "kind": problem, "bound": steps or "as shipped",
                     "what if": change, "about": x, "outcome": a.outcome, "holds": a.holds,
                     "clashes_complete": r.get("clashes_complete"), "explanation": r.get("explanation"),
                     "the library's sets": words_of(lib), "the enumeration's sets": words_of(sets),
                     "piece": d.words(), "sentences": a.say()})
    return S, a.outcome


def run(log, steps=None):
    T = Counter()
    outcomes = {}
    for seed in G.seeds(FIRST_SEED, SEEDS):
        S, outcome = judge(seed, log, steps)
        T.update(S)
        outcomes[seed] = outcome
        log.seed(seed, S)
    return T, outcomes


CLASSES = ("the enumeration: one set", "the enumeration: several sets", "a fact of the case in a set",
           "no fact of the case in any set")


class SelfCheck(unittest.TestCase):
    def test_fountain(self):
        """The enumeration on a fountain: the pump brings about that the fountain runs, the fountain running brings
        about that the basin is full, an empty tank rules out both, always; the tank is empty. Made so, the pump gives
        two smallest sets, and the case as given stands."""
        d = Draw(FIRST_SEED, 0)
        pump, runs, tank, basin = THINGS[:4]
        d.things = THINGS[:4]
        d.statements = [G.St(BA, ef.ALWAYS, ef.SURE, this=[(pump, True)], that=(runs, True)),
                        G.St(ef.FOLLOWS_FROM, ef.ALWAYS, ef.SURE, this=[(tank, True)], that=(runs, False)),
                        G.St(ef.FOLLOWS_FROM, ef.ALWAYS, ef.SURE, this=[(tank, True)], that=(basin, False)),
                        G.St(BA, ef.ALWAYS, ef.SURE, this=[(runs, True)], that=(basin, True))]
        d.facts = [((tank, True), ef.SURE)]
        self.assertTrue(d.stands([c for _, c in d.members()]))
        self.assertEqual(set(d.smallest_sets(pump)), {
            frozenset({("particular", 1), ("statement", 1), ("statement", 2)}),
            frozenset({("particular", 1), ("statement", 1), ("statement", 3), ("statement", 4)})})
        self.assertEqual(d.downstream(pump), {runs, basin})


class ChangedWorldBound(unittest.TestCase):
    def test_changed_world(self):
        out = G.out_dir("check-changed-world-")
        log = G.Log(out, "changed-world")
        T, shipped = run(log)
        low = G.second_pass(os.path.abspath(__file__), "--one-step", ONE_STEP, len(G.seeds(FIRST_SEED, SEEDS)),
                            out)
        differ = sorted(int(s) for s, o in low["outcomes"].items() if o != shipped.get(int(s)))
        attempts = Counter()
        with open(log.progress_path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("seed "):
                    counts = json.loads(line.split(": ", 1)[1].rsplit(";", 1)[0])
                    attempts[counts.get("attempts", 0)] += 1
        report = ["", "The changed world under the bound: %d questions (seeds from %d), written to %s" % (
            T["questions"], FIRST_SEED, out),
            "  attempts a seed took to give a question: %s (in all %d)" % (
                ", ".join("%d attempts: %d seeds" % kv for kv in sorted(attempts.items())), T["attempts"]),
            "  questions set aside, declined by the library for bearing back: %d" % T[
                "questions set aside as declined for bearing back"],
            "  as shipped, outcomes: %s" % ", ".join("%s %d" % (k[8:], v) for k, v in sorted(T.items())
                                                       if k.startswith("outcome ")),
            "  the enumeration: one set %d, several sets %d; a fact of the case in a set %d, none %d" % tuple(
                T[k] for k in CLASSES),
            "  as shipped, failures %d: %s" % (T["failures"], {k[9:]: v for k, v in T.items()
                                                                if k.startswith("failure: ")}),
            "  with the bound at %d step: %d questions, outcomes %s, sets given %s" % (
                ONE_STEP, low["questions"], low["outcome counts"], low["sets given"]),
            "  with the bound at %d step, failures %d: %s" % (ONE_STEP, low["failures"], low["by kind"]),
            "  outcomes differing between the two bounds: %d %s" % (len(differ), differ[:10]),
            "  failures: %d" % (T["failures"] + low["failures"] + len(differ))]
        print("\n".join(report))
        log.line("\n".join(report))
        for k in CLASSES:
            self.assertGreater(T[k], 0, "no question fell in the class '%s': the generator must be widened" % k)
        self.assertEqual(T["seeds with no question"], 0, "a seed gave no question; see %s" % log.failures_path)
        self.assertEqual(T["failures"] + low["failures"] + len(differ), 0, "see %s and %s" % (
            log.failures_path, os.path.join(out, "changed-world-at-the-bound-failures.jsonl")))


def _one_step():
    """Run in a new process with ERGOFORGE_CLASH_STEPS at the bound: the same seeds, judged at the bound."""
    out = G.out_dir("check-changed-world-bound-")
    log = G.Log(out, "changed-world-at-the-bound")
    steps = int(os.environ["ERGOFORGE_CLASH_STEPS"])
    T, outcomes = run(log, steps)
    print(json.dumps({"questions": T["questions"], "failures": T["failures"],
                      "outcomes": {str(s): o for s, o in outcomes.items()},
                      "outcome counts": {k[8:]: v for k, v in T.items() if k.startswith("outcome ")},
                      "sets given": {k[len("sets given at the bound: "):]: v for k, v in T.items()
                                     if k.startswith("sets given at the bound: ")},
                      "by kind": {k[9:]: v for k, v in T.items() if k.startswith("failure: ")}}))


if __name__ == "__main__":
    if sys.argv[1:] == ["--one-step"]:
        _one_step()
    else:
        unittest.main()
