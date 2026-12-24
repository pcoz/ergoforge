# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""An exception's own firmness and qualification in an
answer.

The library is compared with oracle_merged.World, which shares no code with ergoforge.reason, on generated pieces
whose exceptions are given, at random, something of their own. Every question is asked again of the same piece made
without it. EO_PIECES sets the number of generated pieces (1,000 by default)."""
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(os.path.dirname(HERE))]

import ergoforge as I                                   # noqa: E402
import generate as G                                    # noqa: E402
import oracle_merged as O                               # noqa: E402

N = int(os.environ.get("EO_PIECES", "1000"))
SETTLED = (I.FOLLOWS, I.DENIAL_FOLLOWS)
ORDER = {I.UNSURE: 0, I.FAIRLY_SURE: 1, I.SURE: 2}


def piece(rng, own=True, n_things=4, n_statements=(2, 6)):
    """As generate.piece, with an exception on about half the statements, and each exception given, at random, nothing
    of its own, how it holds, how firmly, or both. With own=False the same piece without them (the same draws)."""
    names = ["x%d" % i for i in range(1, n_things + 1)]
    p = I.Piece.begin(about="piece x", by="generated")
    srcs = [p.source("source x%d" % i) for i in (1, 2)]
    for nm in names:
        p.thing(nm)
    for _ in range(rng.randint(*n_statements)):
        k = rng.choice(G.KINDS)
        h = rng.choice(G.HOLDS)
        held = rng.choice(I.FIRMNESS)
        on = rng.sample(srcs, rng.choice((1, 2)))
        kw = {}
        if k in (I.ONE_OF, I.AT_LEAST_ONE):
            kw["among"] = [G._lit(rng, x) for x in rng.sample(names, rng.choice((2, 3)))]
            used = set(names)
        else:
            this = rng.sample(names, rng.choice((1, 1, 2)))
            rest = [x for x in names if x not in this]
            that = rng.choice(rest)
            kw["this"] = [G._lit(rng, x) for x in this]
            kw["that"] = G._lit(rng, that)
            used = set(this) | {that}
        free = [x for x in names if x not in used]
        if free and rng.random() < 0.6:
            kw["except_when"] = G._lit(rng, rng.choice(free))
            kw["if_unknown"] = rng.choice(I.IF_UNKNOWN)
            eh = rng.choice((None, None, I.ALWAYS, I.NORMALLY, I.NORMALLY))
            ef = rng.choice((None, None, I.SURE, I.FAIRLY_SURE, I.UNSURE))
            if own and (eh or ef):
                kw["except_holds"], kw["except_held"] = [eh], [ef]
        p.state(kind=k, holds=h, on=on, held=held, **kw).confirm()
    return p.confirm(by="generated")


def case(rng, p):
    c = I.Case.begin(p, about="a case")
    src = c.source("observed")
    for x in rng.sample([t.phrase for t in p.things], rng.randint(0, 3)):
        c.given(G._lit(rng, x), on=[src], held=rng.choice(I.FIRMNESS))
    return c


def expected(w, p, lit, line_mids):
    """(outcome, holds, [(rests_on, firmness)] of each line) from the oracle."""
    asked = ("A", lit.h)
    target = w.outcome("A", lit)
    allids = list(w.byid)
    W = w.strict_completions(allids)
    known = w.known(allids, W)
    may = w.presumable(allids, W, asked)
    lines, every = [], True
    for mids in line_mids:
        rests = []
        for kind, pi, n in mids:
            if kind != "s":
                continue
            st = p.statement(n)
            own = tuple(st.exception_own or ())
            for k, (h, f) in enumerate(own):
                xid = ("A", n, k)
                if (h or f) and (known.get(xid) in (True, False) or xid in may):
                    rests.append((("s", 0, n), k, h, f))
        firm = min([w.firmness([("A", kind, n) for kind, _, n in mids])] + [f for *_, f in rests if f],
                   key=lambda g: ORDER[g])
        lines.append((rests, firm))
        every = every and any(h == I.NORMALLY for _, _, h, _ in rests)
    holds = target[1]
    if target[0] in SETTLED and holds == I.ALWAYS and every and line_mids:
        holds = I.NORMALLY
    return target[0], holds, lines


def shape(a):
    """Everything of an answer that an exception's own standing does not change, with the keys of normal propositions
    (whose words include how an exception holds) given by the statements that hold them."""
    gw = None
    if a.gave_way:
        gw = (sorted(sorted(i for k in alt for i in a.gave_way["holders"].get(k, [])) for alt in a.gave_way["alternatives"]),
              a.gave_way["to what"], a.confirmed_shown)
    op = None if a.open is None else (a.open.surely, a.open.in_this_case, a.open.complete)
    return dict(outcome=a.outcome, lines=[l.mids for l in a.grounds], complete=a.lines_complete, needed=a.needed,
                removal=a.removal_sets, overturned=a.overturned_by, reversed=a.reversed_by,
                defeated=[l.defeated_by for l in a.grounds], presumed=[(p["statements"], p["if held back"])
                                                                         for p in a.presumed],
                gave_way=gw, pointing=a.pointing, open=op, values=a.values, about=a.presumed_about)


class AgainstOracle(unittest.TestCase):
    """Against the oracle, and against the same piece without the exceptions' own standing."""

    def test_generated(self):
        counts = dict(pieces=0, answers=0, settled=0, lines=0, resting=0, less_firm=0, made_normal=0, kept_always=0)
        for n in range(N):
            seed = 620000 + n
            rng = random.Random(seed)
            p = piece(rng, n_things=rng.choice((3, 4, 5)))
            c = case(rng, p)
            rng0 = random.Random(seed)
            p0 = piece(rng0, own=False, n_things=rng0.choice((3, 4, 5)))
            c0 = case(rng0, p0)
            w = O.World([("A", p, c)])
            counts["pieces"] += 1
            for t in p.things:
                a = I.Body([p]).ask(I.IsItSo(t.phrase), standing_in=p, case=c)
                b = I.Body([p0]).ask(I.IsItSo(t.phrase), standing_in=p0, case=c0)
                counts["answers"] += 1
                where = "piece %d, thing %s" % (n, t.phrase)
                # nothing else changes
                self.assertEqual(shape(a), shape(b), where)
                if a.outcome not in SETTLED:
                    continue
                counts["settled"] += 1
                out, holds, lines = expected(w, p, a.target[1], [l.mids for l in a.grounds])
                self.assertEqual((a.outcome, a.holds), (out, holds), where)
                for l, l0, (rests, firm) in zip(a.grounds, b.grounds, lines):
                    counts["lines"] += 1
                    self.assertEqual(l.rests_on, rests, where)
                    self.assertEqual(l.firmness, firm, where)
                    self.assertEqual(l0.rests_on, [], where)
                    counts["resting"] += bool(l.rests_on)
                    counts["less_firm"] += l.firmness != l0.firmness
                if a.holds != b.holds:
                    self.assertEqual((b.holds, a.holds), (I.ALWAYS, I.NORMALLY), where)
                    counts["made_normal"] += 1
                elif b.holds == I.ALWAYS and any(any(h == I.NORMALLY for _, _, h, _ in l.rests_on) for l in a.grounds):
                    counts["kept_always"] += 1          # another line rests on no such exception
        print("\ncounts: %s" % ", ".join("%s %d" % kv for kv in counts.items()))
        self.assertEqual(counts["pieces"], N)
        if N >= 1000:
            self.assertGreater(counts["made_normal"], 0)
            self.assertGreater(counts["less_firm"], 0)


def sailing(both=True, holds=I.ALWAYS):
    p = I.Piece.begin(about="launching", by="an officer of the day")
    rules = p.source("the club's sailing instructions")
    p.state(kind=I.SUFFICIENT_FOR, this=["the session is open", "the wind is within the limit"], that="the sailor may launch",
            holds=holds, held=I.SURE, except_when=["the ebb rule applies"], if_unknown=[I.HOLD_BACK],
            except_holds=[I.NORMALLY], except_held=[I.FAIRLY_SURE], on=[rules]).confirm()
    if both:
        p.state(kind=I.FOLLOWS_FROM, when="the instructor sends the sailor out", then="the sailor may launch",
                holds=I.NORMALLY, held=I.SURE, on=[rules]).confirm()
    return p.confirm(by="the officer of the day")


class Words(unittest.TestCase):
    """The two forms of "How it holds", and what a statement means."""

    def ask(self, p, given):
        c = I.Case.begin(p, about="this morning")
        src = c.source("the day sheet")
        for x in given:
            c.given(x, on=[src], held=I.SURE)
        return I.Body([p]).ask(I.IsItSo("the sailor may launch"), standing_in=p, case=c)

    def test_rests_only_on_the_exception(self):
        a = self.ask(sailing(False), ["the session is open", "the wind is within the limit", I.Not("the ebb rule applies")])
        text = a.say()
        self.assertIn("As this piece holds:   YES, in the normal course.", text)
        self.assertIn("How it holds:    Normally.  It rests on statement 1's exception, which holds only normally, so the "
                      "conclusion does.", text)
        self.assertIn("How firmly:      Fairly sure.", text)
        # the statement's piece is named exactly beside its number
        self.assertEqual(a.record()["grounds"][0]["rests_on"], [
            {"piece": a.piece.about, "identifier": a.piece.identifier, "revision": a.piece.revision,
             "statement": 1, "exception": "the ebb rule applies", "holds": I.NORMALLY, "firmness": I.FAIRLY_SURE}])

    def test_also_rests(self):
        a = self.ask(sailing(holds=I.NORMALLY), ["the session is open", "the wind is within the limit",
                                                 I.Not("the ebb rule applies"), "the instructor sends the sailor out"])
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY))
        self.assertEqual(len(a.grounds), 2)
        self.assertIn("How it holds:    Normally.  Statements 1 and 2 hold only normally, so the conclusion does.  It also "
                      "rests on statement 1's exception, which holds only normally.", a.say())
        self.assertIn("How firmly:      each line separately, not combined:  line 1 sure;  line 2 fairly sure.", a.say())

    def test_exception_unknown_and_held_back(self):
        """The exception not known and held back: the statement is not used, and nothing rests on it."""
        a = self.ask(sailing(), ["the session is open", "the wind is within the limit",
                                 "the instructor sends the sailor out"])
        self.assertEqual((a.outcome, a.holds), (I.FOLLOWS, I.NORMALLY))
        self.assertTrue(all(l.rests_on == [] for l in a.grounds))
        self.assertNotIn("rests on", a.say())

    def test_means(self):
        p = I.Piece.begin(about="x", by="y")
        src = p.source("z")
        s = p.state(kind=I.FOLLOWS_FROM, when="a", then="b", holds=I.ALWAYS, held=I.SURE, on=[src],
                    except_when=["c"], if_unknown=[I.TAKE_AS_NOT], except_held=[I.UNSURE])
        self.assertIn("and you offer it tentatively, apart from the statement itself. Wherever the exception is so, I set the "
                      "statement aside. An answer that rests on the exception is held no more firmly than you hold the "
                      "exception.", s.means())
        t = p.state(kind=I.FOLLOWS_FROM, when="a", then="d", holds=I.ALWAYS, held=I.SURE, on=[src],
                    except_when=["c"], if_unknown=[I.TAKE_AS_NOT], except_holds=[I.ALWAYS])
        self.assertIn("Wherever the exception is so, I set the statement aside. Where I do not know", t.means())


if __name__ == "__main__":
    unittest.main()
