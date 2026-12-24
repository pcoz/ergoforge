# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Each ground of an answer's record names its own piece exactly, where two pieces share name, author and words.

Each seed gives a body of two or three pieces. Two of them, the twins, are built from one specification: the same
name, the same author, the same sources and the same statements, so that they have different identifiers and the
same revision. A third piece, where there is one, has words of its own. A joint joins the twins and another joins
the third piece to one of them, so the pieces form a chain. Each piece has a case, every case with the same name and
the same source, and the facts are given apart: no thing has a fact in both twins' cases, so the words of a fact say
which piece's case it came from.

Questions are asked across the joints, standing in each piece, of every thing of it. In each answer's record, every
ground that names a piece (a dictionary with `member` and `piece`, wherever it is in the record) must give the
identifier and revision of its piece. For a fact of a case, that is the piece whose case gave it. For a statement of
the third piece, that piece. A statement of a twin has the words of both twins, which cannot tell
which twin it came from; there the identifier must be one of the twins' and the revision that twin's.

A ground that is a correspondence names no one piece: it gives who made its joint, in `by`, and in `joins` the two
pieces the joint joins, each with its name, identifier and revision. These must be the two pieces of that joint.

CHECK_SEEDS gives a smaller count for a trial; CHECK_OUT the folder for the progress file and the failures.
"""
import json
import random
import unittest
from collections import Counter

import ergoforge as ef
import generated_checks as G

FIRST_SEED = 126000
SEEDS = 100

TWIN_THINGS = ["the %s lamp is lit" % c for c in ("red", "green", "blue", "white")]
THIRD_THINGS = ["the %s fuse is sound" % c for c in ("main", "spare", "test")]
KINDS = [ef.FOLLOWS_FROM, ef.FOLLOWS_FROM, ef.FOLLOWS_FROM, ef.SUFFICIENT_FOR, ef.REQUIRED_FOR, ef.KIND_OF,
         ef.DEFINED_AS, ef.GOES_WITH, ef.CANNOT_BOTH, ef.ONE_OF, ef.AT_LEAST_ONE]
HOLDS = (ef.ALWAYS, ef.ALWAYS, ef.NORMALLY)


def piece_identity_of_ground(ground):
    """The identity of the piece a ground names, as the record gives it beside the piece's name.

    This is the one place where a ground's piece identity is read. `ground` is one dictionary of the record that has
    `member` (what it is: a statement, a fact of a case, and so on) and `piece` (the name of its piece). Return
    (identifier, revision): the identifier of the piece and its revision as the ground gives them, each None where the
    ground does not give it."""
    return ground.get("identifier"), ground.get("revision")


def joint_of_correspondence(ground):
    """What a correspondence among the grounds says of its joint: (who made it, [(name, identifier, revision) of each
    piece it joins]), each None where the ground does not give it."""
    return ground.get("by"), [(j.get("piece"),) + piece_identity_of_ground(j) for j in ground.get("joins") or []]


def grounds_naming_a_piece(record):
    """Every dictionary in the record, at any depth, with both `member` and `piece`, with the path to it."""
    out = []

    def walk(x, path):
        if isinstance(x, dict):
            if "member" in x and "piece" in x:
                out.append((path, x))
            for k, v in x.items():
                walk(v, path + "/" + str(k))
        elif isinstance(x, (list, tuple)):
            for i, v in enumerate(x):
                walk(v, path + "/" + str(i))
    walk(record, "")
    return out


def other_grounds(record):
    """Every dictionary with `member` and no `piece`: the members of other kinds, such as a correspondence."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if "member" in x and "piece" not in x:
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
    walk(record)
    return out


def phrase_of_fact(text):
    t = text.strip().rstrip(".").lower()
    if t.startswith("it is not so that "):
        t = t[len("it is not so that "):]
    return t


# ---------------------------------------------------------------- the bodies

class Spec:
    def __init__(self, seed):
        rng = random.Random(seed)
        self.seed = seed
        self.twin_statements = [G.random_statement(rng, TWIN_THINGS, KINDS, holds=HOLDS, exception=0.1)
                                for _ in range(rng.randint(2, 4))]
        self.third = rng.random() < 0.5
        self.third_statements = [G.random_statement(rng, THIRD_THINGS, KINDS, holds=HOLDS, exception=0.1)
                                 for _ in range(rng.randint(1, 3))] if self.third else []
        self.twin_joint = []
        for _ in range(rng.choice((1, 2, 2))):
            x = rng.choice(TWIN_THINGS)
            y = x if rng.random() < 0.6 else rng.choice(TWIN_THINGS)
            self.twin_joint.append(((x, True), (y, rng.random() < 0.85),
                                    rng.choice((ef.EACH_EXACTLY, ef.EACH_EXACTLY, ef.A_GIVES_B, ef.B_GIVES_A))))
        self.third_to = rng.randrange(2)
        self.third_joint = [((rng.choice(TWIN_THINGS), True), (rng.choice(THIRD_THINGS), rng.random() < 0.85),
                             rng.choice((ef.EACH_EXACTLY, ef.A_GIVES_B, ef.B_GIVES_A)))] if self.third else []
        order = TWIN_THINGS[:]
        rng.shuffle(order)
        k1, k2 = rng.randint(1, 2), rng.randint(1, 2)
        self.facts = [[(x, rng.random() < 0.7) for x in order[:k1]],
                      [(x, rng.random() < 0.7) for x in order[k1:k1 + k2]],
                      [(x, rng.random() < 0.7) for x in rng.sample(THIRD_THINGS, rng.randint(0, 1))]
                      if self.third else []]

    def words(self):
        def lit(l):
            return l[0] if l[1] else "not " + l[0]
        return {"twin statements": [s.words() for s in self.twin_statements],
                "third statements": [s.words() for s in self.third_statements],
                "twin joint": ["%s %s %s" % (lit(a), how, lit(b)) for a, b, how in self.twin_joint],
                "third joint": ["twin %d: %s %s %s" % (self.third_to + 1, lit(a), how, lit(b))
                                for a, b, how in self.third_joint],
                "facts": [[lit(f) for f in fs] for fs in self.facts]}


def make_piece(about, things, statements):
    p = ef.Piece.begin(about=about, by="generated")
    srcs = [p.source("the panel manual"), p.source("the electrician")]
    for x in things:
        p.thing(x)
    for st in statements:
        G.state(p, srcs, st)
    p.confirm(by="generated")
    return p


def join(a, b, correspondences, by):
    j = ef.Joint.begin(a, b, by=by)
    for la, lb, how in correspondences:
        j.correspond(a=G.as_lit(la), b=G.as_lit(lb), how=how, why="generated", held=ef.SURE,
                     carries=[ef.WHAT_FOLLOWS])
    j.confirm(by=by)
    return j


def build(spec):
    """(pieces, cases, body, which piece gave each fact's phrase)."""
    pieces = [make_piece("a lamp panel", TWIN_THINGS, spec.twin_statements),
              make_piece("a lamp panel", TWIN_THINGS, spec.twin_statements)]
    if spec.third:
        pieces.append(make_piece("a fuse box", THIRD_THINGS, spec.third_statements))
    joints = [join(pieces[0], pieces[1], spec.twin_joint, "the first joiner")]
    if spec.third:
        joints.append(join(pieces[spec.third_to], pieces[2], spec.third_joint, "the second joiner"))
    cases, gave = [], {}
    for i, p in enumerate(pieces):
        c = ef.Case.begin(p, about="today")
        src = c.source("the log")
        for x, so in spec.facts[i]:
            c.given(x if so else ef.Not(x), on=[src], held=ef.SURE)
            gave[x] = i
        cases.append(c)
    return pieces, cases, ef.Body(pieces, joints), gave


# ---------------------------------------------------------------- one body

def judge(spec, log):
    S = Counter()
    pieces, cases, body, gave = build(spec)
    S["bodies of %d pieces" % len(pieces)] += 1
    if pieces[0].identifier == pieces[1].identifier or pieces[0].revision != pieces[1].revision:
        S["failures"] += 1
        log.failure({"seed": spec.seed, "kind": "the twins are not two pieces of one revision",
                     "identifiers": [p.identifier for p in pieces], "revisions": [p.revision for p in pieces]})
    who = {0: "the first twin", 1: "the second twin", 2: "the third piece"}
    for i, p in enumerate(pieces):
        for t in p.things:
            a = body.ask(ef.IsItSo(t.phrase), standing_in=p, case=cases, across=True)
            S["questions"] += 1
            S["outcome " + a.outcome] += 1
            record = a.record()
            for kind in {str(g.get("member")) for g in other_grounds(record)}:
                S["grounds naming no piece: " + kind] += 1
            for g in other_grounds(record):
                if g.get("member") != "correspondence":
                    continue
                by, joined = joint_of_correspondence(g)
                ends = {"the first joiner": pieces[:2],
                        "the second joiner": [pieces[spec.third_to], pieces[-1]]}.get(by, [])
                S["grounds: a correspondence"] += 1
                if not ends or sorted(joined, key=str) != sorted(
                        ((q.about, q.identifier, q.revision) for q in ends), key=str):
                    problem = "the correspondence does not name the two pieces of its joint exactly"
                    S["failures"] += 1
                    S["failure: " + problem] += 1
                    log.failure({"seed": spec.seed, "kind": problem, "ground": g, "standing in": who[i],
                                 "question": record["question"], "outcome": a.outcome,
                                 "the pieces": [{"who": who[n], "identifier": q.identifier, "revision": q.revision}
                                                for n, q in enumerate(pieces)], "body": spec.words()})
            for path, g in grounds_naming_a_piece(record):
                identifier, revision = piece_identity_of_ground(g)
                member = g.get("member")
                if member == "particular" and phrase_of_fact(g.get("text", "")) in gave:
                    k = gave[phrase_of_fact(g["text"])]
                    allowed = [pieces[k]]
                    label = "a fact of the case of %s" % who[k]
                elif member == "statement" and g.get("piece") == pieces[0].about:
                    allowed = pieces[:2]
                    label = "a statement of a twin"
                elif member == "statement" and len(pieces) > 2 and g.get("piece") == pieces[2].about:
                    allowed = [pieces[2]]
                    label = "a statement of the third piece"
                else:
                    allowed = [q for q in pieces if q.about == g.get("piece")]
                    label = "another ground (%s)" % member
                S["grounds: " + label] += 1
                problem = None
                if identifier is None or revision is None:
                    problem = "the ground does not give its piece's identifier and revision"
                else:
                    match = [q for q in allowed if q.identifier == identifier]
                    if not match:
                        problem = "the identifier is not that of the piece the ground came from"
                    elif match[0].revision != revision:
                        problem = "the revision is not that of the piece the ground came from"
                if problem:
                    S["failures"] += 1
                    S["failure: " + problem] += 1
                    log.failure({"seed": spec.seed, "kind": problem, "ground": g, "where in the record": path,
                                 "what the ground is": label, "standing in": who[i], "question": record["question"],
                                 "outcome": a.outcome,
                                 "the pieces": [{"who": who[n], "identifier": q.identifier, "revision": q.revision}
                                                for n, q in enumerate(pieces)],
                                 "pieces_named": record.get("pieces_named"), "body": spec.words()})
    return S


CLASSES = ("bodies of 2 pieces", "bodies of 3 pieces", "grounds: a fact of the case of the first twin",
           "grounds: a fact of the case of the second twin", "grounds: a fact of the case of the third piece",
           "grounds: a statement of a twin", "grounds: a statement of the third piece", "grounds: a correspondence")


class SelfCheck(unittest.TestCase):
    def test_reader(self):
        """The reader of a ground's piece, and the walk, on a record made by hand."""
        record = {"grounds": [{"members": [{"member": "particular", "piece": "p", "text": "It is not so that x.",
                                            "identifier": "i", "revision": "r"},
                                           {"member": "correspondence", "text": "x; y", "by": "z", "joins": [
                                               {"piece": "p", "identifier": "i", "revision": "r"},
                                               {"piece": "q", "identifier": "k", "revision": "s"}]}]}],
                  "pieces_named": [{"piece": "p", "identifier": "i", "revision": "r"}]}
        found = grounds_naming_a_piece(record)
        self.assertEqual(len(found), 1)
        self.assertEqual(piece_identity_of_ground(found[0][1]), ("i", "r"))
        self.assertEqual(phrase_of_fact(found[0][1]["text"]), "x")
        self.assertEqual([g["member"] for g in other_grounds(record)], ["correspondence"])
        self.assertEqual(joint_of_correspondence(other_grounds(record)[0]), ("z", [("p", "i", "r"), ("q", "k", "s")]))

    def test_twins(self):
        """The twins have different identifiers and one revision."""
        pieces, _, _, _ = build(Spec(FIRST_SEED))
        self.assertNotEqual(pieces[0].identifier, pieces[1].identifier)
        self.assertEqual(pieces[0].revision, pieces[1].revision)
        self.assertEqual((pieces[0].about, pieces[0].by), (pieces[1].about, pieces[1].by))


class GroundsNameTheirPiece(unittest.TestCase):
    def test_grounds(self):
        out = G.out_dir("check-grounds-")
        log = G.Log(out, "grounds")
        T = Counter()
        for seed in G.seeds(FIRST_SEED, SEEDS):
            S = judge(Spec(seed), log)
            T.update(S)
            log.seed(seed, S)
        report = ["", "Grounds that name their piece: %d bodies (seeds from %d), %d questions, written to %s" % (
            T["bodies of 2 pieces"] + T["bodies of 3 pieces"], FIRST_SEED, T["questions"], out),
            "  bodies of two pieces %d, of three %d" % (T["bodies of 2 pieces"], T["bodies of 3 pieces"]),
            "  outcomes: " + ", ".join("%s %d" % (k[8:], v) for k, v in sorted(T.items()) if k.startswith("outcome ")),
            "  grounds naming a piece: " + ", ".join("%s %d" % (k[9:], v) for k, v in sorted(T.items())
                                                       if k.startswith("grounds: ")),
            "  answers with grounds naming no piece, by kind: " + ", ".join(
                "%s %d" % (k[len("grounds naming no piece: "):], v) for k, v in sorted(T.items())
                if k.startswith("grounds naming no piece: ")),
            "  failures %d: %s" % (T["failures"], json.dumps({k[9:]: v for k, v in sorted(T.items())
                                                             if k.startswith("failure: ")}))]
        print("\n".join(report))
        log.line("\n".join(report))
        for k in CLASSES:
            self.assertGreater(T[k], 0, "nothing fell in the class '%s': the generator must be widened" % k)
        self.assertEqual(T["failures"], 0, "see %s" % log.failures_path)


if __name__ == "__main__":
    unittest.main()
