# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The audit of a group of joined pieces, against the questions asked across the group.

Each seed gives a body of three to five pieces joined as a chain, a star or a ring, with a case for each piece;
every fourth seed, from the second, gives instead two pieces joined by two or three joints. The audit is asked for its
verdict on the group. Where it says the group can stand, no question asked across the group may find that it cannot
(CONTRADICTION, or PIECE_WANTING where one piece cannot stand with its case); where it says the group cannot stand,
some question must. Questions are not reasoned through a loop of joints, so a ring, and a pair with several joints
(itself a loop), is judged against an enumeration written here instead: a search for one way every thing of the group
can fall that meets the statements held always, the facts of the cases and the correspondences. The same enumeration
is checked against the questions on every chain and star, so that it is itself tested.

A group of more than one piece and one joint must be reported by the audit: a pair with several joints that the
audit leaves unsaid is a failure, and so is one it calls able to stand where the enumeration finds no way of falling.
Of a pair, "not examined" is allowed: it is a group a question refuses.

A second, smaller pass runs in a new process with the bound of the search for clashes set low, where a group may
be reported as not examined; such a group is counted and not judged, and is never to be said able to stand.

CHECK_SEEDS gives a smaller count for a trial; CHECK_OUT the folder for the progress file and the failures.
"""
import json
import os
import random
import sys
import unittest
from collections import Counter

import ergoforge as ef
import generated_checks as G

FIRST_SEED = 119000
SEEDS = 200
LOW_STEPS = int(os.environ.get("CHECK_LOW_STEPS", "20"))
LOW_SEEDS = 20

PAIRS_EVERY = 4       # every fourth seed, from the second, is a pair with several joints: 50 of the 200


def is_pair(seed):
    return (seed - FIRST_SEED) % PAIRS_EVERY == 1


CAN, CANNOT, NOT_EXAMINED, NOT_REPORTED = "can stand", "cannot stand", "not examined", "not reported"
FINDS_FAULT = (ef.CONTRADICTION, ef.PIECE_WANTING)

KINDS = [ef.FOLLOWS_FROM, ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR, ef.REQUIRED_FOR, ef.KIND_OF, ef.DEFINED_AS,
         ef.GOES_WITH, ef.BRINGS_ABOUT, ef.CANNOT_BOTH, ef.ONE_OF, ef.AT_LEAST_ONE]
HOWS = [ef.EACH_EXACTLY, ef.EACH_EXACTLY, ef.EACH_EXACTLY, ef.A_GIVES_B, ef.B_GIVES_A, ef.NOT_BOTH, ef.LOOK_ALIKE_ONLY]


def audit_verdict_of_group(audit, group):
    """The audit's verdict on one connected group of more than one piece and one joint: three or more pieces, or two
    pieces joined by two or more joints.

    This is the one place where the verdict of a group is read from what the audit returns. `audit` is what
    Body.audit(cases) returned; `group` is the list of the group's pieces, in the order the body holds them (each has
    `about`, `identifier` and `revision`). Return exactly one of:
      "can stand"     the audit says the group, with its cases and the joints among its pieces, can stand;
      "cannot stand"  the audit says it cannot;
      "not examined"  the audit says the group was not examined as a whole (for instance at the bound of the search);
      "not reported"  the audit says nothing of this group.
    The audit's record lists each group under "groups", with the names of its pieces and its verdict."""
    names = sorted(p.about for p in group)
    for g in audit.record().get("groups", ()):
        if sorted(g["pieces"]) == names:
            return g["verdict"]
    return NOT_REPORTED


# ---------------------------------------------------------------- the bodies

class Spec:
    """A body as plain data: pieces (label, things, statements, facts), the shape, and the joints
    (index of a, index of b, [(literal of a, literal of b, how, held)])."""

    def __init__(self, seed):
        rng = random.Random(seed)
        self.seed = seed
        if is_pair(seed):
            self._pair(rng)
            return
        n = rng.randint(3, 5)
        self.shape = rng.choice(("chain", "star", "ring"))
        self.pieces = []
        for i in range(n):
            label = "abcde"[i]
            things = ["%s%d" % (label, k) for k in (1, 2, 3)]
            sts = [G.random_statement(rng, things, KINDS) for _ in range(rng.randint(1, 3))]
            facts = []
            if rng.random() < 0.6:
                for x in rng.sample(things, rng.randint(1, 2)):
                    facts.append(((x, rng.random() < 0.6), rng.choice(ef.FIRMNESS)))
            self.pieces.append((label, things, sts, facts))
        if self.shape == "star":
            edges = [(0, i) for i in range(1, n)]
        else:
            edges = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if self.shape == "ring" else [])
        self.joints = []
        for i, j in edges:
            pairs = [(x, y) for x in self.pieces[i][1] for y in self.pieces[j][1]]
            spine = (self.pieces[i][1][0], self.pieces[j][1][0])
            chosen = rng.sample(pairs, rng.choice((1, 1, 2)))
            if rng.random() < 0.6 and spine not in chosen:
                chosen[0] = spine          # the first thing of each piece is often the one joined, so that a
                #                            fact can travel along the whole group
            cs = []
            for x, y in chosen:
                cs.append(((x, rng.random() < 0.8), (y, rng.random() < 0.8), rng.choice(HOWS),
                           rng.choice(ef.FIRMNESS)))
            self.joints.append((i, j, cs))
        joined = {frozenset(e) for e in edges}
        apart = [(i, j) for i in range(n) for j in range(i + 1, n) if frozenset((i, j)) not in joined]
        if apart and rng.random() < 0.4:
            # Facts only on two pieces that no joint joins directly, on the things most often joined, so that
            # what cannot stand shows only when the group is taken as a whole.
            far = set(rng.choice(apart))
            self.pieces = [(lab, th, sts, [((th[0], rng.random() < 0.5), rng.choice(ef.FIRMNESS))] if k in far else [])
                           for k, (lab, th, sts, _) in enumerate(self.pieces)]

    def _pair(self, rng):
        """Two pieces and two or three joints between them. Often two of the joints pull the first things of the two
        pieces different ways (each exactly with the first, and a second correspondence that cannot hold with it under
        some or every fact), so that each joint alone can stand and the two together cannot; the other joints are
        drawn as the joints of the other shapes are."""
        self.shape = "pair"
        self.pieces = []
        for label in "ab":
            things = ["%s%d" % (label, k) for k in (1, 2, 3)]
            sts = [G.random_statement(rng, things, KINDS) for _ in range(rng.randint(1, 3))]
            self.pieces.append((label, things, sts, []))
        x, y = self.pieces[0][1][0], self.pieces[1][1][0]
        count = rng.choice((2, 2, 3))
        pulled = rng.random() < 0.65
        self.joints = []
        for k in range(count):
            if pulled and k == 0:
                cs = [((x, True), (y, True), ef.EACH_EXACTLY, rng.choice(ef.FIRMNESS))]
            elif pulled and k == 1:
                cs = [rng.choice((((x, True), (y, True), ef.NOT_BOTH),
                                  ((x, True), (y, False), ef.EACH_EXACTLY),
                                  ((x, False), (y, True), ef.A_GIVES_B),
                                  ((x, True), (y, False), ef.B_GIVES_A))) + (rng.choice(ef.FIRMNESS),)]
            else:
                pairs = [(p, q) for p in self.pieces[0][1] for q in self.pieces[1][1]]
                cs = [((p, rng.random() < 0.8), (q, rng.random() < 0.8), rng.choice(HOWS), rng.choice(ef.FIRMNESS))
                      for p, q in rng.sample(pairs, rng.choice((1, 1, 2)))]
            self.joints.append((0, 1, cs))
        rng.shuffle(self.joints)
        facts = [[], []]
        if rng.random() < 0.75:
            facts[0].append(((x, rng.random() < 0.6), rng.choice(ef.FIRMNESS)))
        for i in (0, 1):
            if rng.random() < 0.35:
                z = rng.choice(self.pieces[i][1][1:])
                facts[i].append(((z, rng.random() < 0.6), rng.choice(ef.FIRMNESS)))
        self.pieces = [(lab, th, sts, facts[i]) for i, (lab, th, sts, _) in enumerate(self.pieces)]

    def constraints(self, piece_ids, joint_ids):
        out = []
        for i in piece_ids:
            _, things, sts, facts = self.pieces[i]
            for st in sts:
                t = G.strict_test(st)
                if t is not None:
                    out.append((set(st.phrases()), t))
            for l, _ in facts:
                out.append(({l[0]}, (lambda a, l=l: G.holds_lit(a, l))))
        for k in joint_ids:
            for la, lb, how, _ in self.joints[k][2]:
                A = lambda a, l=la: G.holds_lit(a, l)
                B = lambda a, l=lb: G.holds_lit(a, l)
                f = {ef.A_GIVES_B: lambda a, A=A, B=B: (not A(a)) or B(a),
                     ef.B_GIVES_A: lambda a, A=A, B=B: (not B(a)) or A(a),
                     ef.EACH_EXACTLY: lambda a, A=A, B=B: A(a) == B(a),
                     ef.NOT_BOTH: lambda a, A=A, B=B: not (A(a) and B(a))}.get(how)
                if f is not None:
                    out.append(({la[0], lb[0]}, f))
        return out

    def stands(self, piece_ids, joint_ids):
        things = [x for i in piece_ids for x in self.pieces[i][1]]
        return G.can_stand(things, self.constraints(piece_ids, joint_ids))

    def words(self):
        def lit(l):
            return l[0] if l[1] else "not " + l[0]
        return {"shape": self.shape,
                "pieces": {lab: {"statements": [s.words() for s in sts],
                                 "facts": ["%s (%s)" % (lit(l), h) for l, h in facts]}
                           for lab, _, sts, facts in self.pieces},
                "joints": ["%s-%s: %s" % (self.pieces[i][0], self.pieces[j][0],
                                          "; ".join("%s %s %s" % (lit(a), how, lit(b)) for a, b, how, _ in cs))
                           for i, j, cs in self.joints]}


def build(spec):
    """(pieces, joints, cases, body), built through the library's public calls."""
    pieces = []
    for label, things, sts, _ in spec.pieces:
        p = ef.Piece.begin(about="piece %s" % label.upper(), by="generated")
        srcs = [p.source("source %s1" % label), p.source("source %s2" % label)]
        for x in things:
            p.thing(x)
        for st in sts:
            G.state(p, srcs, st)
        p.confirm(by="generated")
        pieces.append(p)
    joints = []
    for k, (i, j, cs) in enumerate(spec.joints):
        by = "the joiner of %s and %s" % (spec.pieces[i][0], spec.pieces[j][0])
        if spec.shape == "pair":
            by += ", joint %d" % (k + 1)
        J = ef.Joint.begin(pieces[i], pieces[j], by=by)
        for la, lb, how, held in cs:
            J.correspond(a=G.as_lit(la), b=G.as_lit(lb), how=how, why="generated", held=held,
                         carries=[ef.WHAT_FOLLOWS])
        J.confirm(by="the joiner")
        joints.append(J)
    cases = []
    for p, (label, _, _, facts) in zip(pieces, spec.pieces):
        c = ef.Case.begin(p, about="the case of %s" % label)
        src = c.source("observed")
        for l, held in facts:
            c.given(G.as_lit(l), on=[src], held=held)
        cases.append(c)
    return pieces, joints, cases, ef.Body(pieces, joints)


# ---------------------------------------------------------------- one body

PAIR_ORACLE = ("pair, by the enumeration: able", "pair, by the enumeration: unable though each joint alone is able",
               "pair, by the enumeration: unable with a joint alone unable")


def judge_pair(spec, log, ask_questions=True):
    """Two pieces with several joints between them: the audit's verdict on the pair against the enumeration."""
    S = Counter()
    pieces, joints, cases, body = build(spec)
    every_joint = list(range(len(spec.joints)))
    truth = spec.stands([0, 1], every_joint)
    each_alone = all(spec.stands([0, 1], [k]) for k in every_joint)
    S["shape pair"] += 1
    S["pair with %d joints" % len(spec.joints)] += 1
    S[PAIR_ORACLE[0] if truth else PAIR_ORACLE[1] if each_alone else PAIR_ORACLE[2]] += 1
    carrying = sum(1 for _, _, cs in spec.joints if any(how != ef.LOOK_ALIKE_ONLY for _, _, how, _ in cs))
    if carrying < 2:
        S["pair in which at most one joint says more than that things look alike"] += 1

    audit = body.audit(cases)
    verdict = audit_verdict_of_group(audit, pieces)
    if verdict not in (CAN, CANNOT, NOT_EXAMINED, NOT_REPORTED):
        raise AssertionError("the reader of the audit gave %r" % (verdict,))
    S["pair, by the audit: " + verdict] += 1
    S["pair: audit %s, enumeration %s" % (verdict, "can stand" if truth else "cannot stand")] += 1

    found, answered = [], []
    if ask_questions:
        for p in pieces:
            for t in p.things:
                a = body.ask(ef.IsItSo(t.phrase), standing_in=p, case=cases, across=True)
                S["pair questions"] += 1
                S["pair question " + a.outcome] += 1
                if a.outcome in FINDS_FAULT:
                    found.append((p.about, t.phrase, a.outcome))
                elif a.outcome != ef.NOT_REACHED:
                    answered.append((p.about, t.phrase, a.outcome, a.holds))

    problems = []
    if verdict == NOT_REPORTED:
        problems.append("two pieces joined by several joints are not reported by the audit")
    if verdict == CAN and not truth:
        problems.append("the audit says the pair can stand; no way of falling meets it")
    if verdict == CAN and found:
        problems.append("the audit says the pair can stand; a question across it finds it cannot")
    if verdict == CANNOT and truth:
        problems.append("the audit says the pair cannot stand; a way of falling meets it")
    if found and truth:
        problems.append("a question across the pair finds it cannot stand; the enumeration finds a way of falling")
    if answered and not truth:
        problems.append("a question across the pair gives an answer; the enumeration finds no way of falling")
    for problem in problems:
        S["failures"] += 1
        S["pair failures"] += 1
        log.failure({"seed": spec.seed, "kind": problem, "the audit's verdict": verdict,
                     "the enumeration": "can stand" if truth else "cannot stand",
                     "each joint alone can stand": each_alone,
                     "joints that say more than that things look alike": carrying,
                     "questions finding it cannot stand": found[:6],
                     "questions answered": answered[:6],
                     "body": spec.words(),
                     "pieces read back": [p.say() for p in pieces],
                     "joints read back": [j.say() for j in joints],
                     "cases read back": [c.say() for c in cases],
                     "the audit": audit.say()})
    return S


def judge(spec, log, ask_questions=True):
    """Counts for one body, and failures written to the log. Returns the counts."""
    if spec.shape == "pair":
        return judge_pair(spec, log, ask_questions)
    S = Counter()
    pieces, joints, cases, body = build(spec)
    n = len(pieces)
    every_piece, every_joint = list(range(n)), list(range(len(spec.joints)))
    truth = spec.stands(every_piece, every_joint)
    pairs_stand = all(spec.stands([i, j], [k]) for k, (i, j, _) in enumerate(spec.joints))
    if truth:
        S["oracle: able to stand"] += 1
    elif pairs_stand:
        S["oracle: unable though every pair is able"] += 1
    else:
        S["oracle: unable with a pair unable"] += 1
    S["shape " + spec.shape] += 1

    audit = body.audit(cases)
    verdict = audit_verdict_of_group(audit, pieces)
    if verdict not in (CAN, CANNOT, NOT_EXAMINED, NOT_REPORTED):
        raise AssertionError("the reader of the audit gave %r" % (verdict,))
    if verdict == CAN:
        S["able to stand"] += 1
    elif verdict == CANNOT:
        S["unable though every pair is able" if pairs_stand else "unable with a pair unable"] += 1
    else:
        S[verdict] += 1

    found = []
    if ask_questions:
        for p in pieces:
            for t in p.things:
                a = body.ask(ef.IsItSo(t.phrase), standing_in=p, case=cases, across=True)
                S["questions"] += 1
                S["question " + a.outcome] += 1
                if a.outcome in FINDS_FAULT:
                    found.append((p.about, t.phrase, a.outcome))

    problems = []
    loop = spec.shape == "ring"
    if ask_questions and not loop and bool(found) == truth:
        problems.append("the questions and the enumeration disagree")
    if verdict == CAN:
        if found:
            problems.append("the audit says the group can stand; a question across it finds it cannot")
        if not truth:
            problems.append("the audit says the group can stand; no way of falling meets it")
    elif verdict == CANNOT:
        if ask_questions and not loop and not found:
            problems.append("the audit says the group cannot stand; no question across it finds that")
        if truth:
            problems.append("the audit says the group cannot stand; a way of falling meets it")
    for problem in problems:
        S["failures"] += 1
        log.failure({"seed": spec.seed, "kind": problem, "the audit's verdict": verdict,
                     "the enumeration": "can stand" if truth else "cannot stand",
                     "every joined pair can stand": pairs_stand,
                     "questions finding it cannot stand": found[:6],
                     "body": spec.words(),
                     "pieces read back": [p.say() for p in pieces],
                     "joints read back": [j.say() for j in joints],
                     "cases read back": [c.say() for c in cases],
                     "the audit": audit.say()})
    return S


def run(seed_range, log, ask_questions=True):
    T = Counter()
    for seed in seed_range:
        S = judge(Spec(seed), log, ask_questions)
        T.update(S)
        log.seed(seed, S)
    return T


SHAPES = ("chain", "star", "ring", "pair")
ORACLE_CLASSES = ("oracle: able to stand", "oracle: unable though every pair is able",
                  "oracle: unable with a pair unable")
AUDIT_CLASSES = ("able to stand", "unable though every pair is able", "unable with a pair unable")


class SelfCheck(unittest.TestCase):
    """The enumeration on three kilns: each piece and each pair can stand, the three together cannot."""

    def test_kilns(self):
        spec = Spec(FIRST_SEED)
        spec.shape = "chain"
        spec.pieces = [("a", ["a1", "a2"], [G.St(ef.FOLLOWS_FROM, ef.NORMALLY, ef.SURE, [("a1", True)], ("a2", True))],
                        [(("a1", True), ef.SURE)]),
                       ("b", ["b1", "b2"], [G.St(ef.FOLLOWS_FROM, ef.NORMALLY, ef.SURE, [("b1", True)], ("b2", True))],
                        []),
                       ("c", ["c1", "c2"], [G.St(ef.FOLLOWS_FROM, ef.NORMALLY, ef.SURE, [("c1", True)], ("c2", True))],
                        [(("c1", False), ef.SURE)])]
        spec.joints = [(0, 1, [(("a1", True), ("b1", True), ef.EACH_EXACTLY, ef.SURE)]),
                       (1, 2, [(("b1", True), ("c1", True), ef.EACH_EXACTLY, ef.SURE)])]
        self.assertFalse(spec.stands([0, 1, 2], [0, 1]))
        self.assertTrue(spec.stands([0, 1], [0]))
        self.assertTrue(spec.stands([1, 2], [1]))
        pieces, joints, cases, body = build(spec)
        a = body.ask(ef.IsItSo("b1"), standing_in=pieces[1], case=cases, across=True)
        self.assertEqual(a.outcome, ef.CONTRADICTION)
        spec.shape = "ring"
        spec.joints.append((2, 0, [(("c2", True), ("a2", True), ef.A_GIVES_B, ef.SURE)]))
        pieces, joints, cases, body = build(spec)
        self.assertFalse(spec.stands([0, 1, 2], [0, 1, 2]))

    def test_two_joints(self):
        """The enumeration on two pieces with two joints: by the first a1 is so exactly when b1 is, by the second not
        both; with a1 given, each joint alone can stand and the two together cannot. A question across is refused as
        a loop, and each joint alone gives an answer."""
        spec = Spec(FIRST_SEED + 1)
        self.assertEqual(spec.shape, "pair")
        spec.pieces = [("a", ["a1", "a2"], [], [(("a1", True), ef.SURE)]), ("b", ["b1", "b2"], [], [])]
        spec.joints = [(0, 1, [(("a1", True), ("b1", True), ef.EACH_EXACTLY, ef.SURE)]),
                       (0, 1, [(("a1", True), ("b1", True), ef.NOT_BOTH, ef.SURE)])]
        self.assertTrue(spec.stands([0, 1], [0]))
        self.assertTrue(spec.stands([0, 1], [1]))
        self.assertFalse(spec.stands([0, 1], [0, 1]))
        pieces, joints, cases, body = build(spec)
        a = body.ask(ef.IsItSo("b1"), standing_in=pieces[1], case=cases, across=True)
        self.assertEqual(a.outcome, ef.NOT_REACHED)
        for k, outcome in ((0, ef.FOLLOWS), (1, ef.DENIAL_FOLLOWS)):
            one = ef.Body(pieces, [joints[k]])
            self.assertEqual(one.ask(ef.IsItSo("b1"), standing_in=pieces[1], case=cases, across=True).outcome,
                             outcome)


class AuditAgainstQuestions(unittest.TestCase):
    def test_groups(self):
        out = G.out_dir("check-audit-")
        log = G.Log(out, "audit")
        T = run(G.seeds(FIRST_SEED, SEEDS), log)
        low = G.second_pass(os.path.abspath(__file__), "--low-pass", LOW_STEPS, min(LOW_SEEDS, len(
            G.seeds(FIRST_SEED, SEEDS))), out)
        verdicts = (CAN, CANNOT, NOT_EXAMINED, NOT_REPORTED)
        table = ["    %-13s %s" % ("audit \\ enum.", "  ".join("%12s" % e for e in ("can stand", "cannot stand")))]
        for v in verdicts:
            table.append("    %-13s %s" % (v, "  ".join("%12d" % T["pair: audit %s, enumeration %s" % (v, e)]
                                                       for e in ("can stand", "cannot stand"))))
        report = ["", "The audit against questions: %d bodies (seeds from %d), written to %s" % (
            sum(T["shape " + s] for s in SHAPES), FIRST_SEED, out),
            "  shapes: chain %d, star %d, ring %d, two pieces with several joints %d (two joints %d, three %d)" % (
                T["shape chain"], T["shape star"], T["shape ring"], T["shape pair"], T["pair with 2 joints"],
                T["pair with 3 joints"]),
            "  pairs with several joints, by the enumeration: able %d, unable though each joint alone is able %d, "
            "unable with a joint alone unable %d" % tuple(T[k] for k in PAIR_ORACLE),
            "  pairs in which at most one joint says more than that things look alike: %d" % T[
                "pair in which at most one joint says more than that things look alike"],
            "  pairs with several joints, the audit's verdict against the enumeration's:"] + table + [
            "  pairs with several joints, questions asked across: %d (%s)" % (T["pair questions"], ", ".join(
                "%s %d" % (k[len("pair question "):], v) for k, v in sorted(T.items())
                if k.startswith("pair question "))),
            "  pairs with several joints, failures: %d" % T["pair failures"],
            "  by the enumeration: able %d, unable though every pair is able %d, unable with a pair unable %d" % tuple(
                T[k] for k in ORACLE_CLASSES),
            "  questions asked across: %d (%s)" % (T["questions"], ", ".join(
                "%s %d" % (k[len("question "):], v) for k, v in sorted(T.items()) if k.startswith("question "))),
            "  by the audit: groups able to stand %d, unable though every pair is able %d, unable with a pair "
            "unable %d, not examined %d, not reported %d" % tuple(T[k] for k in AUDIT_CLASSES + (
                NOT_EXAMINED, NOT_REPORTED)),
            "  with the bound at %d steps, %d bodies: able %d, unable %d, not examined %d, not reported %d, "
            "failures %d" % (LOW_STEPS, low["bodies"], low["able to stand"], low["unable"], low[NOT_EXAMINED],
                             low[NOT_REPORTED], low["failures"]),
            "  with the bound at %d steps, pairs with several joints %d: %s" % (
                LOW_STEPS, low["pairs"], ", ".join("%s %d" % (v, low["pair " + v]) for v in verdicts)),
            "  failures: %d" % (T["failures"] + low["failures"])]
        print("\n".join(report))
        log.line("\n".join(report))
        n = len(G.seeds(FIRST_SEED, SEEDS))
        self.assertGreaterEqual(T["shape pair"], n // 5, "fewer than one body in five is a pair with several joints")
        for k in PAIR_ORACLE:
            self.assertGreater(T[k], 0, "no pair fell in the class '%s': the generator must be widened" % k)
        for k in ORACLE_CLASSES:
            self.assertGreater(T[k], 0, "no group fell in the class '%s': the generator must be widened" % k)
        self.assertEqual(T[NOT_REPORTED] + low[NOT_REPORTED], 0,
                         "the audit gave no verdict for %d groups (see audit_verdict_of_group)" % (
                             T[NOT_REPORTED] + low[NOT_REPORTED]))
        for k in AUDIT_CLASSES:
            self.assertGreater(T[k], 0, "the audit put no group in the class '%s': the generator must be widened" % k)
        self.assertGreater(low[NOT_EXAMINED], 0, "no group was reported as not examined with the bound at %d steps: "
                                                 "set the bound lower (CHECK_LOW_STEPS)" % LOW_STEPS)
        self.assertEqual(T["failures"] + low["failures"], 0, "see %s" % log.failures_path)


def _low_pass():
    """Run in a new process with ERGOFORGE_CLASH_STEPS set low: the verdicts against the enumeration only."""
    out = G.out_dir("check-audit-low-")
    log = G.Log(out, "audit-low-bound")
    T = run(G.seeds(FIRST_SEED, LOW_SEEDS), log, ask_questions=False)
    result = {"bodies": sum(T["shape " + s] for s in SHAPES),
              "able to stand": T["able to stand"],
              "unable": T["unable though every pair is able"] + T["unable with a pair unable"],
              NOT_EXAMINED: T[NOT_EXAMINED], NOT_REPORTED: T[NOT_REPORTED], "failures": T["failures"],
              "pairs": T["shape pair"]}
    for v in (CAN, CANNOT, NOT_EXAMINED, NOT_REPORTED):
        result["pair " + v] = T["pair, by the audit: " + v]
    print(json.dumps(result))


if __name__ == "__main__":
    if sys.argv[1:] == ["--low-pass"]:
        _low_pass()
    else:
        unittest.main()
