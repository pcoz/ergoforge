# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The library's WhatIf against an oracle that builds the changed world by six rules and
asks the library's IsItSo of it (oracle_what_if.py). Seeds 118000 to 118199; WI_SEEDS gives a smaller count for a trial.
Each piece's tally is appended to WI_OUT/wi2-progress.txt as it lands, and each disagreement to
WI_OUT/wi2-disagreements.jsonl, with the piece and the case as the library reads them back."""
import json
import os
import tempfile
import time
import unittest
from collections import Counter

import ergoforge as ef
import oracle_what_if as W

FIRST_SEED = 118000
N_SEEDS = int(os.environ.get("WI_SEEDS", "200"))


def _out_dir():
    d = os.environ.get("WI_OUT")
    if not d:
        return tempfile.mkdtemp(prefix="wi2-")
    os.makedirs(d, exist_ok=True)
    return d


class SelfCheck(unittest.TestCase):
    """The oracle's own answers on a table of the fountain's days and on the case of the alarm and the smoke."""

    PUMP, RUNS, TANK = "the pump is switched on", "the fountain runs", "the tank is empty"

    def fountain(self):
        return W.Spec([self.PUMP, self.RUNS, self.TANK], [
            W.St(ef.BRINGS_ABOUT, ef.NORMALLY, ef.SURE, 0, this=[(self.PUMP, True)], that=(self.RUNS, True)),
            W.St(ef.FOLLOWS_FROM, ef.ALWAYS, ef.SURE, 0, this=[(self.TANK, True)], that=(self.RUNS, False)),
        ], "a garden fountain")

    def test_fountain_table(self):
        spec = self.fountain()
        piece = W.build(spec)
        world = W.World(spec)
        days = [[], [self.PUMP], [self.TANK], [self.TANK, self.RUNS]]
        pump = [(ef.FOLLOWS, ef.NORMALLY), (ef.FOLLOWS, ef.NORMALLY), (ef.DENIAL_FOLLOWS, ef.ALWAYS),
                (ef.PIECE_WANTING, None)]
        tank = [(ef.NOT_LICENSED, None)] * 3 + [(ef.PIECE_WANTING, None)]
        for i, d in enumerate(days):
            facts = [((x, True), ef.SURE, "what I saw") for x in d]
            case = W.build_case(piece, facts) if facts else None
            self.assertEqual(W.oracle(world, piece, case, facts, self.PUMP, self.RUNS)[0], pump[i], "row %d" % (i + 1))
            self.assertEqual(W.oracle(world, piece, case, facts, self.TANK, self.RUNS)[0], tank[i], "row %d" % (i + 1))

    def test_alarm_and_smoke(self):
        alarm, smoke, wake = "the alarm sounds", "there is smoke", "the neighbours wake"
        spec = W.Spec([alarm, smoke, wake], [
            W.St(ef.GOES_WITH, ef.ALWAYS, ef.SURE, 0, this=[(alarm, True)], that=(smoke, True)),
            W.St(ef.BRINGS_ABOUT, ef.NORMALLY, ef.SURE, 0, this=[(alarm, True)], that=(wake, True)),
        ], "an alarm")
        piece = W.build(spec)
        world = W.World(spec)
        self.assertEqual(W.oracle(world, piece, None, [], alarm, smoke)[0], (ef.NOT_LICENSED, None))
        self.assertEqual(W.oracle(world, piece, None, [], alarm, wake)[0], (ef.FOLLOWS, ef.NORMALLY))
        _, _, cut_other = W.changed_statements(spec, alarm)
        self.assertEqual(len(cut_other), 1)          # the smoke statement does not enter the changed world


def _answer_words(a):
    if isinstance(a, tuple):
        return list(a)
    return a


class Oracle(unittest.TestCase):
    def test_against_the_oracle(self):
        out = _out_dir()
        progress = os.path.join(out, "wi2-progress.txt")
        dis_path = os.path.join(out, "wi2-disagreements.jsonl")
        open(progress, "w").close()
        open(dis_path, "w").close()
        T = Counter()
        outcomes = Counter()
        kinds = Counter()
        t0 = time.time()
        for seed in range(FIRST_SEED, FIRST_SEED + N_SEEDS):
            S = Counter()
            spec, rng = W.generate(seed)
            piece = W.build(spec)
            body = ef.Body([piece])
            world = W.World(spec)
            reduced_spec = W.only_ba(spec)
            reduced = W.build(reduced_spec)
            rbody = ef.Body([reduced])
            days = [("no case", None), ("a case that stands", W.standing_case(rng, spec, piece)),
                    ("a case that cannot stand", W.wanting_case(rng, spec, piece))]
            for day, facts in days:
                if day != "no case" and facts is None:
                    S["days not made"] += 1
                    continue
                S["days"] += 1
                case = W.build_case(piece, facts) if facts else None
                rcase = W.build_case(reduced, facts) if facts else None
                stands = {x: body.ask(ef.IsItSo(x), standing_in=piece, case=case).outcome for x in spec.things}
                for change in spec.things:
                    for x in spec.things:
                        if x == change:
                            continue
                        S["asked"] += 1
                        q = ef.WhatIf(change, about=x)
                        try:
                            a = body.ask(q, standing_in=piece, case=case)
                            lib = (a.outcome, a.holds)
                            declined = W.is_declined(a)
                        except Exception as e:          # a refusal is reported, never hidden
                            lib, declined = ("raised", "%s: %s" % (type(e).__name__, e)), False
                        outcomes[lib[0]] += 1
                        orc, rule = W.oracle(world, piece, case, facts, change, x, day=day, stands=stands[x])
                        notes = {"rule": rule}
                        problem = None
                        if rule == 1:
                            S["rule 1"] += 1
                        elif rule == 2:
                            S["rule 2"] += 1
                            if x in W.downstream(spec, change, with_possibly=True):
                                S["chain only through possibly"] += 1
                        else:
                            _, cut_ba, cut_other = W.changed_statements(spec, change)
                            notes["cut brings-about"] = [s.words() for s in cut_ba]
                            notes["cut other kinds"] = [s.words() for s in cut_other]
                            if cut_other:
                                S["rule 3 removed"] += 1
                                if world.ask(change, x, facts, "uncut", day) != orc:
                                    S["rule 3 changed the answer"] += 1
                            if world.ask(change, x, facts, "ba", day) != orc:
                                S["rule 5 bore"] += 1
                                notes["rule 5 bore"] = True
                            try:
                                rdeclined = W.is_declined(rbody.ask(q, standing_in=reduced, case=rcase))
                            except Exception as e:
                                rdeclined = None
                                notes["reduced raised"] = "%s: %s" % (type(e).__name__, e)
                            if declined:
                                S["declined"] += 1
                            if rdeclined is None or declined != rdeclined:
                                problem = "guard: declined %s on the full piece, %s on the brings-about piece" % (
                                    declined, rdeclined)
                        if problem is None and not declined and lib != orc:
                            problem = "answer"
                        if problem is None and declined and rule != 5:
                            problem = "declined where rule %d decides" % rule
                        if problem:
                            label = ""
                            if rule == 5:
                                if orc[0] == ef.PIECE_WANTING:
                                    label = "the changed world cannot stand"
                            notes["label"] = label
                            S["disagreements"] += 1
                            kinds[problem.split(":")[0] + (", " + label if label else "")] += 1
                            row = {"seed": seed, "day": day, "change": change, "asked": x,
                                   "library": _answer_words(lib), "oracle": list(orc), "kind": problem,
                                   "notes": notes, "statements": spec.words(),
                                   "facts": [("" if so else "not ") + t + " (" + held + ")"
                                             for (t, so), held, _ in (facts or [])],
                                   "piece read back": piece.say(),
                                   "case read back": case.say() if case is not None else "no case"}
                            with open(dis_path, "a", encoding="utf-8") as f:
                                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                                f.flush()
            T.update(S)
            with open(progress, "a", encoding="utf-8") as f:
                f.write("seed %d: %s; %.1fs in all\n" % (seed, json.dumps(dict(sorted(S.items()))), time.time() - t0))
                f.flush()
        report = ["", "The oracle: %d pieces (seeds %d to %d), %.1fs; written to %s" % (
            N_SEEDS, FIRST_SEED, FIRST_SEED + N_SEEDS - 1, time.time() - t0, out),
            "  questions asked: %d on %d days (%d days could not be made)" % (T["asked"], T["days"], T["days not made"]),
            "  the library's outcomes: " + ", ".join("%s %d" % kv for kv in sorted(outcomes.items())),
            "  rule 1 decided (case cannot stand): %d" % T["rule 1"],
            "  rule 2 decided (not licensed): %d" % T["rule 2"],
            "  chain only through a statement held possibly: %d" % T["chain only through possibly"],
            "  rule 3 removed a statement of another kind: %d (and changed the answer in %d)" % (
                T["rule 3 removed"], T["rule 3 changed the answer"]),
            "  rule 5 kept a statement of another kind that bears on the answer: %d" % T["rule 5 bore"],
            "  declined for bearing back (rule 6): %d" % T["declined"],
            "  disagreements: %d %s" % (T["disagreements"], dict(kinds))]
        print("\n".join(report))
        with open(progress, "a", encoding="utf-8") as f:
            f.write("\n".join(report) + "\n")
        for k in ("rule 1", "rule 2", "chain only through possibly", "rule 3 removed", "rule 5 bore", "declined"):
            self.assertGreater(T[k], 0, "no question fell under %s: the rule has not been tested" % k)
        for o in (ef.FOLLOWS, ef.DENIAL_FOLLOWS, ef.OPEN, ef.NOT_LICENSED, ef.PIECE_WANTING):
            self.assertGreater(outcomes[o], 0, "no question gave %s" % o)
        self.assertEqual(T["disagreements"], 0, "see %s" % dis_path)


if __name__ == "__main__":
    unittest.main()
