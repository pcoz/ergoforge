# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""What the read-back says of statements that can point different ways, an exception with its own standing, "is not by
itself enough for", stored joints opened on the page, and several cases for a piece.

The oracle below is written apart from the library: its own table of what each kind concludes in its own direction, its
own closure over the values each thing can still take, its own conditions on completions. It uses no code of the
library's reasoning and none of the other oracles of tests/."""
import itertools
import os
import random
import sys
import unittest

import ergoforge as I

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate as G                 # noqa: E402
import named_fixtures as F           # noqa: E402
from test_page_dead_ends import a_piece_1_to_7     # noqa: E402

LEAD_IN = ("The statements below do not disagree as written.  Read back from a case where its conclusion is not so, a "
           "statement can deny what another concludes.  Each place where that can happen is said below, so that you "
           "can check it is what you intend.")
A_56 = ("Statement 5 holds always.  So if a case says that the buoyancy is good, statement 5 means that it is not so "
        "that a buoyancy tank leaks, and statement 6's normal conclusion that a buoyancy tank leaks will give way to "
        "it.  Is that what you intend?")
CARPET_12 = ("Statements 1 and 2 can point different ways.  Statement 2 holds normally and statement 1 always, so where "
             "both apply, statement 1 will prevail.  Is that what you intend?")
CARPET_24 = ("Statements 2 and 4 can point different ways, and both hold normally, so where both apply, neither "
             "prevails over the other and an answer that turns on them will be not settled.  Is that what you intend?")
CARPET_23 = ("Statement 3 holds always.  So if a case says that a deduction for the carpet can be supported, statement 3 "
             "means that it is not so that the wear is fair wear and tear, and statement 2's normal conclusion that the "
             "wear is fair wear and tear will give way to it.  Is that what you intend?")


# ---------------------------------------------------------------- the oracle

def o_dom(piece, h):
    t = piece.thing_of(h)
    return list(t.values) if t.values else [False, True]


def o_sat(lit, value):
    h, v, pos = lit
    return (value == v) == pos


def o_neg(lit):
    return (lit[0], lit[1], not lit[2])


def o_cond(st, env):
    """The condition a statement puts on what can be so, from the table."""
    allA = all(o_sat(l, env[l[0]]) for l in st.this) if st.kind not in (I.ONE_OF, I.AT_LEAST_ONE) else None
    allB = all(o_sat(l, env[l[0]]) for l in st.that) if st.kind not in (I.ONE_OF, I.AT_LEAST_ONE) else None
    k = st.kind
    if k in (I.FOLLOWS_FROM, I.SUFFICIENT_FOR, I.KIND_OF, I.BRINGS_ABOUT, I.GOES_WITH):
        ok = allB or not allA
    elif k == I.REQUIRED_FOR:
        ok = allA or not allB
    elif k == I.DEFINED_AS:
        ok = allA == allB
    elif k == I.CANNOT_BOTH:
        ok = not (allA and allB)
    elif k == I.ONE_OF:
        ok = sum(o_sat(l, env[l[0]]) for l in st.among) == 1
    else:
        ok = any(o_sat(l, env[l[0]]) for l in st.among)
    return ok or any(o_sat(e, env[e[0]]) for e, _ in st.exceptions)


def o_rules(st):
    """What each kind concludes in its own direction, as its read-back says: (premises, conclusions, all-or-not-all)."""
    k, A, B = st.kind, list(st.this) if st.kind not in (I.ONE_OF, I.AT_LEAST_ONE) else [], \
        list(st.that) if st.kind not in (I.ONE_OF, I.AT_LEAST_ONE) else []
    out = []
    forward = (A, B, "each")
    back_none = [([o_neg(a)], B, "not all") for a in A]
    if k in (I.FOLLOWS_FROM, I.SUFFICIENT_FOR, I.KIND_OF, I.BRINGS_ABOUT, I.GOES_WITH):
        out = [forward]
    elif k == I.REQUIRED_FOR:
        out = ([(B, A, "each")] if st.holds == I.ALWAYS else []) + back_none
    elif k == I.DEFINED_AS:
        out = [forward, (B, A, "each")] + back_none + [([o_neg(b)], A, "not all") for b in B]
    elif k == I.CANNOT_BOTH:
        out = [(A, B, "not all"), (B, A, "not all")]
    elif k == I.ONE_OF:
        L = list(st.among)
        for i, l in enumerate(L):
            out.append(([l], [o_neg(x) for j, x in enumerate(L) if j != i], "each"))
            out.append(([o_neg(x) for j, x in enumerate(L) if j != i], [l], "each"))
    else:
        L = list(st.among)
        for i, l in enumerate(L):
            out.append(([o_neg(x) for j, x in enumerate(L) if j != i], [l], "each"))
    return out


def o_closure(piece, sts, given):
    """The values each thing can still take, from what is given and from what the statements conclude in their own
    direction. Returns (given values, concluded values)."""
    hs = sorted({l.h for s in sts for l in s.lits()})
    gv = {h: ({given[h]} if given.get(h) is not None else set(o_dom(piece, h))) for h in hs}
    cv = {h: set(o_dom(piece, h)) for h in hs}

    def so(l):
        vals = gv[l[0]] & cv[l[0]]
        return bool(vals) and all(o_sat(l, v) for v in vals)
    changed = True
    while changed:
        changed = False
        for s in sts:
            if not all(so(o_neg(e)) for e, _ in s.exceptions):
                continue
            for prem, concl, how in o_rules(s):
                if not all(so(l) for l in prem):
                    continue
                adds = []
                if how == "each":
                    adds = list(concl)
                elif len(concl) == 1:
                    adds = [o_neg(concl[0])]
                else:
                    for l in concl:
                        if all(so(x) for x in concl if x is not l):
                            adds.append(o_neg(l))
                for l in adds:
                    keep = {v for v in cv[l[0]] if o_sat(l, v)}
                    if keep != cv[l[0]]:
                        cv[l[0]] = keep
                        changed = True
    return gv, cv


def o_always_rows(piece):
    sts = [s for s in piece.statements if s.reasoned() and s.holds in (I.ALWAYS, I.NORMALLY)]
    hs = sorted({l.h for s in sts for l in s.lits()})
    rows = []
    for vals in itertools.product(*[o_dom(piece, h) for h in hs]):
        env = dict(zip(hs, vals))
        if all(o_cond(s, env) for s in sts if s.holds == I.ALWAYS):
            rows.append(env)
    return rows


def o_stands(rows, given):
    """`given`: a dict of values (None: not given), or a list of literals."""
    if isinstance(given, dict):
        given = lits_of(given)
    return any(all(o_sat(l, env[l[0]]) for l in given) for env in rows)


def o_kind(piece, nums, rows):
    """'a' if some particulars that stand with the statements held always have statements of the set conclude, in
    their own direction, things that cannot all be so; else 'b'. Returns (kind, the particulars found or None)."""
    sts = [piece.statement(n) for n in nums]
    hs = sorted({l.h for s in sts for l in s.lits()})
    for cube in itertools.product(*[[None] + o_dom(piece, h) for h in hs]):
        given = dict(zip(hs, cube))
        if not o_stands(rows, given):
            continue
        gv, cv = o_closure(piece, sts, given)
        if any(not cv[h] for h in hs):
            return "a", given
    return "b", None


def o_none_stands(piece, sts, given_lits):
    hs = sorted({l.h for s in sts for l in s.lits()} | {l[0] for l in given_lits})
    for vals in itertools.product(*[o_dom(piece, h) for h in hs]):
        env = dict(zip(hs, vals))
        if all(o_sat(l, env[l[0]]) for l in given_lits) and all(o_cond(s, env) for s in sts):
            return False
    return True


def o_entails(piece, sts, given_lits, target):
    hs = sorted({l.h for s in sts for l in s.lits()} | {l[0] for l in given_lits} | {target[0]})
    for vals in itertools.product(*[o_dom(piece, h) for h in hs]):
        env = dict(zip(hs, vals))
        if all(o_sat(l, env[l[0]]) for l in given_lits) and all(o_cond(s, env) for s in sts):
            if not o_sat(target, env[target[0]]):
                return False
    return True


def lits_of(given):
    return [(h, v, True) if not isinstance(v, bool) else (h, True, v) for h, v in given.items() if v is not None]


# ---------------------------------------------------------------- statements that can point different ways

class PointingDifferentWays(unittest.TestCase):
    def test_b_statements_5_and_6(self):
        p = a_piece_1_to_7()
        said = p.check().say()
        self.assertNotIn("Statements 5 and 6 can point different ways", said)
        lines = said.split("\n")
        self.assertIn(LEAD_IN, lines)
        self.assertIn(A_56, lines)
        self.assertEqual(lines.index(A_56), lines.index(LEAD_IN) + 1)

    def test_c_carpet(self):
        p = F.carpet()
        lines = p.say(F.carpet_case(p)).split("\n")
        k = lines.index(CARPET_12)
        self.assertEqual(lines[k:k + 4], [CARPET_12, CARPET_24, LEAD_IN, CARPET_23])
        self.assertNotIn("Statements 2 and 3 can point different ways", "\n".join(lines))

    def test_c_the_note_quotes_what_was_shown(self):
        p = F.carpet()
        p.confirm(by="the practitioner", case=F.carpet_case(p))
        a = I.Body([p]).ask(I.IsItSo(F.S), standing_in=p, case=F.carpet_case(p, [F.D]))
        self.assertEqual(a.confirmed_shown, [CARPET_12, CARPET_23])
        self.assertIn('At read-back you were shown: "%s"  You confirmed the piece.' % CARPET_23, a.say())

    def test_d_claim_unchanged(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples"))
        import claim_decision
        p = claim_decision.piece()
        from ergoforge import readback as RB
        said = RB.pointing_said(p)
        self.assertEqual([(x["nums"], x["kind"]) for x in said], [((1, 3), "a"), ((2, 3), "a")])

    def test_e_f_generated_against_the_oracle(self):
        from ergoforge import readback as RB
        rng = random.Random(20261213)
        counts = {"pieces": 0, "sets": 0, "a": 0, "b read back": 0, "b general": 0}
        for i in range(320):
            p = G.piece(rng, "g", n_things=rng.choice((3, 4, 5)), n_statements=(3, 5))
            counts["pieces"] += 1
            pts = RB.pointing(p)
            said = RB.pointing_said(p)
            if pts is None:
                self.assertIsNone(said)
                continue
            # nothing dropped: the sets said are exactly those reported
            self.assertEqual(sorted(x["nums"] for x in said), sorted(x[0] for x in pts), i)
            rows = o_always_rows(p)
            for x in said:
                counts["sets"] += 1
                want, wit = o_kind(p, x["nums"], rows)
                self.assertEqual(x["kind"], want, (i, x["nums"], x["text"]))
                sts = [p.statement(n) for n in x["nums"]]
                if want == "a":
                    counts["a"] += 1
                    self.assertTrue(o_stands(rows, x["witness"]), (i, x["nums"]))
                    self.assertTrue(o_none_stands(p, sts, x["witness"]), (i, x["nums"]))
                    gv, cv = o_closure(p, sts, {l[0]: (l[1] if l[2] else None) if not isinstance(l[1], bool) else
                                                (l[1] == l[2]) for l in x["witness"]})
                    self.assertTrue(any(not v for v in cv.values()), (i, x["nums"]))
                    continue
                rb = x["readback"]
                if rb is not None:
                    counts["b read back"] += 1
                    R, O = p.statement(rb["R"]), p.statement(rb["O"])
                    Gl = [tuple(l) for l in rb["G"]]
                    pl = tuple(rb["p"])
                    excR = [o_neg(tuple(e)) for e, _ in R.exceptions]
                    excO = [o_neg(tuple(e)) for e, _ in O.exceptions]
                    self.assertTrue(o_entails(p, [R], Gl + excR, o_neg(pl)), (i, x["text"]))
                    self.assertTrue(o_entails(p, [O], [tuple(l) for l in rb["O premises"]] + excO, pl), (i, x["text"]))
                    self.assertTrue(o_stands(rows, x["witness"]), (i, x["text"]))
                    self.assertTrue(o_none_stands(p, [R, O], x["witness"]), (i, x["text"]))
                    for l in Gl + excR + excO + [tuple(l) for l in rb["O premises"]]:
                        self.assertIn(l, [tuple(w) for w in x["witness"]], (i, x["text"]))
                else:
                    counts["b general"] += 1
                    self.assertTrue(o_stands(rows, x["witness"]), (i, x["text"]))
                    self.assertTrue(o_none_stands(p, sts, x["witness"]), (i, x["text"]))
                    for k in range(len(sts)):
                        self.assertFalse(o_none_stands(p, sts[:k] + sts[k + 1:], x["witness"]), (i, x["text"]))
        self.counts = counts
        print("\ncounts: %s" % counts)
        self.assertGreaterEqual(counts["pieces"], 300)
        self.assertGreater(counts["a"], 0)
        self.assertGreater(counts["b read back"], 0)

    def test_f_named_nothing_dropped(self):
        from ergoforge import readback as RB
        for p in (F.carpet(), a_piece_1_to_7()):
            self.assertEqual(sorted(x["nums"] for x in RB.pointing_said(p)), sorted(x[0] for x in RB.pointing(p)))


# ---------------------------------------------------------------- an exception with its own qualification

import html                                             # noqa: E402
import re                                               # noqa: E402
import tempfile                                         # noqa: E402
import threading                                        # noqa: E402
import test_page_dead_ends as PD                          # noqa: E402
from ergoforge.web import make_server                   # noqa: E402

B1_CONDS = [PD.OPEN_, PD.ORDER, PD.WITHIN]
B1_SAY = ("You are sure, on The club's sailing instructions, that whenever all of these are so: the session is open; "
          "the sailor is in order: signed on the day sheet, wearing a buoyancy aid, and their boat cleared; the wind is "
          "within the sailor's limit; then the sailor may launch, unless %s (an exception that holds normally). You "
          "are fairly sure of the exception where %s." % (PD.EBB, PD.EBB))
B1_MEANS = ("You hold that exception normally, and you are fairly sure of it, apart from the statement itself. Wherever "
            "the exception is so, I set the statement aside. An answer that rests on the exception is held no more firmly "
            "than you hold the exception, and holds at most normally.")


def b1_piece():
    p = I.Piece.begin(about=PD.B_BEGIN["about"], by=PD.B_BEGIN["by"])
    for src in PD.B_BEGIN["sources"].split("\n"):
        p.source(src)
    s = p.state(kind=I.SUFFICIENT_FOR, this=B1_CONDS, that=PD.LAUNCH, holds=I.ALWAYS, held=I.SURE,
                except_when=[PD.EBB], if_unknown=[I.HOLD_BACK], except_holds=[I.NORMALLY],
                except_held=[I.FAIRLY_SURE], on=[p.sources[0]])
    return p, s


B1_PARTS = dict(PD._S, this_1=PD.OPEN_, this_2=PD.ORDER, this_3=PD.WITHIN, that_1=PD.LAUNCH, except_1=PD.EBB,
                if_unknown_1=I.HOLD_BACK, except_holds_1=I.NORMALLY, except_held_1=I.FAIRLY_SURE, src=["s1"])


def flow_exception_own(c):
    d = PD.Driver(c)
    d.begin(**dict(PD.B_BEGIN, complete="", leaving_out=""))
    out = {}
    out["read back"] = rb = d.statement("the first rule, with the ebb rule as its exception", I.SUFFICIENT_FOR, B1_PARTS)
    out["not quite"] = c.post("/piece/p1/confirm_statement", {"n": "1", "answer": "not quite"})
    out["again"] = d.parts("the first rule, with the ebb rule as its exception", I.SUFFICIENT_FOR, B1_PARTS,
                           out["not quite"], "1")
    d.confirm(out["again"])
    said, kind, parts = PD.A_STATEMENTS[5]
    out["plain"] = d.statement(said, kind, dict(parts, src=["s1"]))
    d.confirm(out["plain"])
    out["done"] = d.confirm_whole("the officer of the day")
    return out


class ExceptionOwn(unittest.TestCase):
    def test_b_read_back_with_both(self):
        p, s = b1_piece()
        self.assertEqual(s.say(), B1_SAY)
        self.assertIn(B1_MEANS, s.means())
        self.assertIn("Where %s, the statement does not apply." % PD.EBB, s.means())

    def test_c_stored(self):
        from ergoforge import stored
        p, s = b1_piece()
        text = stored.write_piece(p)
        self.assertIn("; if unknown: hold back; holds: normally; held: fairly sure", text)
        q = stored.read_piece(text)
        self.assertEqual(q, p)
        self.assertEqual(stored.write_piece(q), text)
        self.assertEqual(q.statement(1).say(), B1_SAY)

    def test_c_refused(self):
        p = I.Piece.begin(about="x", by="y")
        src = p.source("z")
        with self.assertRaises(ValueError):
            p.state(kind=I.FOLLOWS_FROM, this="a", that="b", holds=I.ALWAYS, held=I.SURE, on=[src],
                    except_when=["c"], if_unknown=[I.TAKE_AS_NOT], except_holds=[I.POSSIBLY])

    def test_e_answer_firmness(self):
        """The firmness of an answer takes in the firmness of the exception it rests on."""
        p, s = b1_piece()
        s.confirm()
        p.confirm(by="the officer of the day")
        c = I.Case.begin(p, about="this morning")
        src = c.source("the day sheet")
        for x in B1_CONDS:
            c.given(x, on=[src], held=I.SURE)
        c.given(I.Not(PD.EBB), on=[src], held=I.SURE)
        text = I.Body([p]).ask(I.IsItSo(PD.LAUNCH), standing_in=p, case=c).say()
        self.assertIn("YES, in the normal course.", text)
        self.assertIn("How firmly:      Fairly sure.", text)


class ExceptionOwnPage(PD.Served):
    def test_d_page(self):
        got = flow_exception_own(self.c)
        t = PD.text(got["read back"])
        self.assertIn(B1_SAY, t)
        self.assertIn(B1_MEANS, t)
        blank = _blank_form(self)
        for name in ("except_holds_1", "except_held_1"):
            radios = re.findall(r'<input type="radio" name="%s"[^>]*>' % name, blank)
            self.assertEqual(len(radios), 3 if name == "except_holds_1" else 4)
            self.assertNotIn("checked", "".join(radios))
        self.assertIn('name="except_holds_1" value="normally" checked', got["not quite"])
        self.assertIn('name="except_held_1" value="fairly sure" checked', got["not quite"])
        evs = self.events()
        taken = [e for e in evs if e["event"] == "statement taken down"]
        self.assertEqual(taken[0]["statement"]["exception_own"], [[I.NORMALLY, I.FAIRLY_SURE]])
        self.assertNotIn("exception_own", taken[1]["statement"])
        p = self.server.studio.pieces["p1"]
        self.assertEqual(p.statement(1).exception_own, ((I.NORMALLY, I.FAIRLY_SURE),))
        self.assertIn("Confirmed by the officer of the day, and stored.", PD.text(got["done"]))
        self.assertEqual(I.Piece.read(os.path.join(self.tmp.name, "pieces", "p1.piece")), p)
        self.assertNoError()


def _blank_form(t):
    """The parts form as first offered, for a statement with an exception: no answer chosen for the exception's own."""
    page = t.c.post("/piece/p1/know", {"said": "x"})
    page = t.c.post("/piece/p1/kind", {"said": "x", "kind": I.FOLLOWS_FROM})
    return page


class ExceptionOwnClient(unittest.TestCase):
    """The flows of this file through the text client: every page faithful, the record equal."""

    def check(self, flows):
        import test_text_page as TP
        return TP.DeadEndsThroughTheClient.check_flows(self, flows)

    def test_flows(self):
        self.assertGreater(self.check([("exception own", flow_exception_own)]), 10)


# ---------------------------------------------------------------- "is not by itself enough for"

NE_SAY = ("You are sure, on My own twelve years of doing this, of this: that %s is not, by itself, enough to conclude "
          "that %s." % (PD.RAIN, PD.UNSAFE))
NE_MEANS = ("This means: that %s, by itself, does not settle that %s: where %s, and nothing else is known, I will not "
            "conclude from it that %s. It puts no condition on what is so. I take it down and keep it, and I check it "
            "against your other statements; I do not otherwise reason with it in this first build, and every answer "
            "will list it among what I did not take into account.\nIt does not mean that, where %s, it is not so that %s; "
            "or that it has no bearing on whether %s." % (PD.RAIN, PD.UNSAFE, PD.RAIN, PD.UNSAFE, PD.RAIN, PD.UNSAFE,
                                                          PD.UNSAFE))
NE_CLASH_ALWAYS = ("Statement 1 says that, where %s, that by itself is not enough to conclude that %s; but from that alone "
                   "the rest of your piece concludes that %s, always, through statement 2. The two disagree. Change one "
                   "of them, or remove one."
                   % (PD.RAIN, PD.UNSAFE, PD.UNSAFE))
HEAVY = "the boat is heavy"
NE_CLASH_NORMALLY = ("Statement 1 says that, where %s, that by itself is not enough to conclude that %s; but from that "
                     "alone the rest of your piece concludes that %s, in the normal course, through statements 2 and 3. "
                     "The two disagree. Change one of them, or remove one." % (PD.RAIN, PD.UNSAFE, PD.UNSAFE))


def ne_piece(more=()):
    p = I.Piece.begin(about=PD.A_BEGIN["about"], by=PD.A_BEGIN["by"])
    src = p.source("My own twelve years of doing this")
    s = p.state(kind=I.NOT_ENOUGH, this=PD.RAIN, that=PD.UNSAFE, holds=I.ALWAYS, held=I.SURE, on=[src])
    for kw in more:
        p.state(on=[src], held=I.SURE, **kw)
    return p, s


class NotEnough(unittest.TestCase):
    def test_b_read_back_and_no_condition(self):
        p, s = ne_piece()
        self.assertEqual(s.say(), NE_SAY)
        self.assertEqual(s.means(), NE_MEANS)
        self.assertFalse(s.reasoned())
        self.assertNotIn("not enough", p.check().kinds())
        for x in p.statements:
            x.confirm()
        p.confirm(by="the bosun")
        c = I.Case.begin(p, about="this morning")
        c.given(PD.RAIN, on=[c.source("I looked")], held=I.SURE)
        a = I.Body([p]).ask(I.IsItSo(PD.UNSAFE), standing_in=p, case=c)
        self.assertEqual(a.outcome, I.OPEN)
        self.assertIn('statement 1: "That %s is not, by itself, enough to conclude that %s"   (taken down; I do not '
                      'reason with this kind)' % (PD.RAIN, PD.UNSAFE), a.say())
        # entered as sufficient: stronger
        q = I.Piece.begin(about="x", by="y")
        src = q.source("z")
        q.state(kind=I.SUFFICIENT_FOR, this=PD.RAIN, that=I.Not(PD.UNSAFE), holds=I.ALWAYS, held=I.SURE,
                on=[src]).confirm()
        q.confirm(by="y")
        c = I.Case.begin(q, about="this morning")
        c.given(PD.RAIN, on=[c.source("I looked")], held=I.SURE)
        self.assertEqual(I.Body([q]).ask(I.IsItSo(PD.UNSAFE), standing_in=q, case=c).outcome, I.DENIAL_FOLLOWS)

    def test_c_reported(self):
        p, s = ne_piece([dict(kind=I.SUFFICIENT_FOR, this=PD.RAIN, that=PD.UNSAFE, holds=I.ALWAYS)])
        self.assertIn(NE_CLASH_ALWAYS, p.check().say().split("\n"))
        p, s = ne_piece([dict(kind=I.BRINGS_ABOUT, this=PD.RAIN, that=HEAVY, holds=I.NORMALLY),
                         dict(kind=I.SUFFICIENT_FOR, this=HEAVY, that=PD.UNSAFE, holds=I.ALWAYS)])
        self.assertIn(NE_CLASH_NORMALLY, p.check().say().split("\n"))
        p, s = ne_piece([dict(kind=I.SUFFICIENT_FOR, this=PD.RAIN, that=PD.UNSAFE, holds=I.POSSIBLY)])
        self.assertNotIn("not enough", p.check().kinds())
        p, s = ne_piece([dict(kind=I.SUFFICIENT_FOR, this=PD.RAIN, that=HEAVY, holds=I.ALWAYS)])
        self.assertNotIn("not enough", p.check().kinds())

    def test_e_stored(self):
        from ergoforge import stored
        p, s = ne_piece([dict(kind=I.SUFFICIENT_FOR, this=PD.RAIN, that=PD.UNSAFE, holds=I.ALWAYS)])
        text = stored.write_piece(p)
        q = stored.read_piece(text)
        self.assertEqual(q, p)
        self.assertEqual(stored.write_piece(q), text)

    def test_refused_exception(self):
        p = I.Piece.begin(about="x", by="y")
        src = p.source("z")
        with self.assertRaises(ValueError):
            p.state(kind=I.NOT_ENOUGH, this="a", that="b", holds=I.ALWAYS, held=I.SURE, on=[src],
                    except_when=["c"], if_unknown=[I.TAKE_AS_NOT])


def flow_not_enough(c):
    d = PD.Driver(c)
    d.begin(**PD.A_BOAT)
    out = {}
    d.confirm(d.statement("A boat left uncovered fills with rainwater.", I.SUFFICIENT_FOR,
                          dict(PD._S, this_1=PD.RAIN, that_1=PD.UNSAFE, src=["s3"])))
    out["read back"] = rb = d.statement("Rainwater in the hull does not make the boat unsafe.", I.NOT_ENOUGH,
                                        dict(PD._S, this_1=PD.RAIN, that_1=PD.UNSAFE, src=["s3"]))
    d.confirm(rb)
    st, out["whole"] = c.get("/piece/p1/whole")
    out["done"] = d.confirm_whole(PD.A_BY)
    return out


class NotEnoughPage(PD.Served):
    def test_d_page(self):
        c = self.c
        PD.Driver(c).begin(**PD.A_BOAT)
        page = c.post("/piece/p1/know", {"said": "x"})
        self.assertIn("what is not, by itself, enough for what", PD.text(page))
        parts = c.post("/piece/p1/kind", {"said": "x", "kind": I.NOT_ENOUGH})
        self.assertIn('name="this_1"', parts)
        self.assertIn('name="that_1"', parts)
        self.assertNotIn('name="except_1"', parts)

    def test_d_flow(self):
        got = flow_not_enough(self.c)
        p = self.server.studio.pieces["p1"]
        self.assertIn(NE_SAY, PD.text(got["read back"]))
        self.assertIn(NE_MEANS.split("\n")[0], PD.text(got["read back"]))
        self.assertIn(NE_CLASH_ALWAYS.replace("Statement 1", "Statement 2").replace("statement 2.", "statement 1."),
                      PD.text(got["whole"]))
        self.assertEqual(p.statement(2).kind, I.NOT_ENOUGH)
        self.assertEqual(p.statement(2).this, p.statement(1).this)
        self.assertEqual(I.Piece.read(os.path.join(self.tmp.name, "pieces", "p1.piece")), p)
        from ergoforge import sheet as SH
        sh = SH.make(self.server.studio.session.path)
        self.assertEqual(sh.figures["coverage.not reasoned"][0], 1)
        self.assertNoError()


class NotEnoughClient(unittest.TestCase):
    def test_flow(self):
        import test_text_page as TP
        self.assertGreater(TP.DeadEndsThroughTheClient.check_flows(self, [("not enough", flow_not_enough)]), 8)


# ---------------------------------------------------------------- a stored joint opened on the page

def option_of(page, text):
    for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', page):
        if html.unescape(t) == text:
            return html.unescape(v)
    raise AssertionError("no option %r" % text)


def serve(folder):
    server = make_server(folder, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d" % server.server_address[1]


def ask_across(c):
    st, page = c.get("/ask")
    target = option_of(page, "the lawyer's: a deduction is lawful")
    page = c.post("/ask", {"piece": "p2", "form": "isitso", "target": target, "across": "1"})
    return PD.pre_texts(page)[0]


def session_1(folder):
    """Two pieces (the second with a case), a joint with two correspondences, all confirmed and stored; a question
    across it. Returns (the joint's text, the answer's text)."""
    server, base = serve(folder)
    try:
        c = PD.Client(base)
        for pid, about, phrase in (("p1", "the manager's", "a deduction can be supported"),
                                   ("p2", "the lawyer's", "a deduction is lawful")):
            d = PD.Driver(c, pid)
            d.begin(about, "someone", sources="a source")
            d.confirm(d.statement("x", I.FOLLOWS_FROM, {"this_1": "there is evidence", "that_1": phrase,
                                                        "holds": I.NORMALLY, "held": I.SURE, "src": ["s1"]}))
            if pid == "p2":
                st, page = c.get("/piece/p2/case")
                c.post("/piece/p2/given", {"case_about": "the flat at no. 4", "thing": option_of(page, "there is evidence"),
                                           "so": "yes", "src": "", "new_source": "the report", "held": I.SURE})
            d.confirm_whole("someone")
        c.post("/joint/begin", {"a": "p1", "b": "p2", "by": "a third person"})
        st, page = c.get("/joint/j1")
        c.post("/joint/j1/correspond", {"a": option_of(page, "a deduction can be supported"),
                                        "b": option_of(page, "a deduction is lawful"), "how": I.B_GIVES_A,
                                        "why": "lawful also needs the scheme", "held": I.FAIRLY_SURE,
                                        "carries": "follows", "ow_a": "", "ow_b": ""})
        c.post("/joint/j1/correspond", {"a": option_of(page, "there is evidence"),
                                        "b": option_of(page, "there is evidence"), "how": I.EACH_EXACTLY,
                                        "why": "the same report", "held": I.SURE, "carries": "follows",
                                        "ow_a": "", "ow_b": ""})
        c.post("/joint/j1/confirm", {"by": "a third person"})
        text = server.studio.joints["j1"].say()
        return text, ask_across(c), server.studio.session.events()
    finally:
        server.shutdown()
        server.server_close()


def flow_open_joint(c):
    c.get("/")
    out = {"opened": c.post("/open_joint", {"file": "j1.joint"})}
    out["answer"] = ask_across(c)
    return out


class StoredJoint(unittest.TestCase):
    def test_b_two_sessions(self):
        with tempfile.TemporaryDirectory() as d:
            joint_text, answer, evs1 = session_1(d)
            self.assertNotIn("error", [e["event"] for e in evs1])
            server, base = serve(d)
            try:
                st, home = PD.Client(base).get("/")
                self.assertIn("Stored joints", home)
                self.assertIn('The joint by a third person between "the manager\'s" and "the lawyer\'s"', PD.text(home))
                got = flow_open_joint(PD.Client(base))
                self.assertIn(joint_text, PD.pre_texts(got["opened"]))
                self.assertEqual(got["answer"], answer)
                evs = server.studio.session.events()
                kinds = [e["event"] for e in evs]
                self.assertEqual(kinds.count("joint opened"), 1)
                self.assertEqual(kinds.count("piece opened"), 2)
                self.assertNotIn("error", kinds)
                from ergoforge import sheet as SH
                sh = SH.make(server.studio.session.path)
                self.assertEqual(sh.figures["reasoning.asked"][0], 1)
                self.assertEqual(sh.figures["reasoning.again same"][0], 1)
            finally:
                server.shutdown()
                server.server_close()

    def test_c_missing_piece(self):
        with tempfile.TemporaryDirectory() as d:
            session_1(d)
            os.remove(os.path.join(d, "pieces", "p1.piece"))
            server, base = serve(d)
            try:
                c = PD.Client(base)
                c.get("/")
                page = PD.text(c.post("/open_joint", {"file": "j1.joint"}))
                self.assertIn("The joint by a third person cannot be opened yet: it joins the piece about \"the "
                              "manager's\" by someone, and that piece is not open in this session or stored as "
                              "confirmed.", page)
                self.assertEqual(server.studio.joints, {})
                self.assertNotIn("error", [e["event"] for e in server.studio.session.events()])
            finally:
                server.shutdown()
                server.server_close()

    def test_e_a_piece_of_the_same_name_is_not_the_joints_piece(self):
        """A joint is opened with the pieces it was made for, found by identifier and revision. A piece of the same
        about and by that is another piece, or the same piece amended since, is not taken for it."""
        def amended(path):
            q = I.Piece.read(path).copy_unconfirmed()
            q.thing("something further")
            q.confirm(by="someone")
            return q

        def another(path):
            q = I.Piece.begin(about="the manager's", by="someone")
            src = q.source("a source")
            q.thing("there is evidence")
            q.thing("a deduction can be supported")
            q.state(kind=I.FOLLOWS_FROM, when=["there is evidence"], then="a deduction can be supported",
                    holds=I.NORMALLY, on=[src], held=I.SURE).confirm()
            q.confirm(by="someone")
            return q

        for label, make in (("amended since", amended), ("another piece", another)):
            with tempfile.TemporaryDirectory() as d:
                session_1(d)
                path = os.path.join(d, "pieces", "p1.piece")
                was = I.Piece.read(path)
                now = make(path)
                self.assertEqual((now.about, now.by), (was.about, was.by), label)
                self.assertNotEqual((now.identifier, now.revision), (was.identifier, was.revision), label)
                now.save(path)
                server, base = serve(d)
                try:
                    c = PD.Client(base)
                    c.get("/")
                    page = PD.text(c.post("/open_joint", {"file": "j1.joint"}))
                    self.assertIn("The joint by a third person cannot be opened: it was made for the piece about "
                                  "\"the manager's\" by someone as it stood when the joint was made. A piece of that "
                                  "name is here, but it is another piece, or the same one amended since.", page, label)
                    self.assertEqual(server.studio.joints, {}, label)
                    self.assertEqual(server.studio.pieces, {}, label)
                    self.assertNotIn("error", [e["event"] for e in server.studio.session.events()], label)
                finally:
                    server.shutdown()
                    server.server_close()

    def test_d_client(self):
        import test_text_page as TP
        runs = {}
        for through in (False, True):
            with tempfile.TemporaryDirectory() as d:
                session_1(d)
                server, base = serve(d)
                try:
                    c = TP.ThroughClient(base) if through else PD.Client(base)
                    got = flow_open_joint(c)
                    runs[through] = {"events": server.studio.session.events(), "folder": d, "client": c, "got": got}
                finally:
                    server.shutdown()
                    server.server_close()
        for url, pg, shown in runs[True]["client"].arrivals:
            self.assertEqual(TP.faithfulness_faults(pg, shown), [], url)
        diffs, added, _ = TP.compare(runs[False]["events"], runs[True]["events"],
                                     [runs[False]["folder"], runs[True]["folder"]])
        self.assertEqual(diffs, [])
        self.assertEqual(added, [])
        self.assertEqual(runs[True]["got"]["answer"], runs[False]["got"]["answer"])


# ---------------------------------------------------------------- several cases for a piece

RAINS, WET, SLIPPERY = "it rains", "the lawn is wet", "the path is slippery"
DAYS = [("Monday", RAINS, "yes"), ("Tuesday", RAINS, "no"), ("Wednesday", WET, "no")]


def flow_cases(c):
    d = PD.Driver(c)
    d.begin(**GARDEN_)
    d.confirm(d.statement("rain wets the lawn", I.SUFFICIENT_FOR,
                          dict(PD._G, this_1=RAINS, that_1=WET)))
    d.confirm(d.statement("a wet lawn makes the path slippery", I.SUFFICIENT_FOR,
                          dict(PD._G, this_1=WET, that_1=SLIPPERY, holds=I.NORMALLY)))
    out = {}
    for k, (day, thing, so) in enumerate(DAYS, 1):
        st, page = c.get("/piece/p1/case")
        if k == 1:
            c.post("/piece/p1/given", {"case_about": day, "thing": option_of(page, thing), "so": so, "src": "",
                                       "new_source": "what I saw", "held": I.SURE})
            d.confirm_whole("the gardener")
        else:
            page = c.post("/piece/p1/case_new", {"case_about_new": day})
            out["case page %d" % k] = page
            c.post("/piece/p1/given", {"thing": option_of(page, thing), "so": so, "src": "",
                                       "new_source": "what I saw", "held": I.SURE})
    st, page = c.get("/ask")
    target = option_of(page, "the garden: " + SLIPPERY)
    out["unchosen"] = c.post("/ask", {"piece": "p1", "form": "isitso", "target": target})
    out["answers"] = []
    for k, (day, _, _) in enumerate(DAYS, 1):
        st, page = c.get("/ask")
        page = c.post("/ask", {"piece": "p1", "form": "isitso", "target": target,
                               "case": option_of(page, "the garden: " + day)})
        out["answers"].append(PD.pre_texts(page)[0])
    return out


GARDEN_ = dict(about="the garden", by="a gardener", sources="the manual")


class SeveralCases(PD.Served):
    def test_b_to_d(self):
        got = flow_cases(self.c)
        p = self.server.studio.pieces["p1"]
        b = I.Body([p])
        outcomes = []
        for (day, thing, so), text in zip(DAYS, got["answers"]):
            c = I.Case.begin(p, about=day)
            c.given(thing if so == "yes" else I.Not(thing), on=[c.source("what I saw")], held=I.SURE)
            a = b.ask(I.IsItSo(SLIPPERY), standing_in=p, case=c)
            self.assertEqual(text, a.say(), day)
            outcomes.append((a.outcome, a.holds))
        self.assertEqual(outcomes, [(I.FOLLOWS, I.NORMALLY), (I.OPEN, None), (I.OPEN, None)])
        evs = self.events()
        asked = [e for e in evs if e["event"] == "question asked"]
        self.assertEqual([(e["case"]["number"], e["case"]["about"]) for e in asked],
                         [(1, "Monday"), (2, "Tuesday"), (3, "Wednesday")])
        self.assertIn("Say which case the question is asked of", PD.text(got["unchosen"]))
        self.assertIn("Say which case the question is asked of", " ".join(
            e.get("question", "") for e in evs if e["event"] == "asked back"))
        self.assertEqual([e["number"] for e in evs if e["event"] == "case begun"], [1, 2, 3])
        t = PD.text(got["case page 3"])
        for day, _, _ in DAYS:
            self.assertIn(day, t)
        from ergoforge import sheet as SH
        sh = SH.make(self.server.studio.session.path)
        self.assertEqual(sh.figures["reasoning.asked"][0], 3)
        self.assertEqual(sh.figures["reasoning.again same"][0], 3)
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, "pieces", "p1.3.case")))
        self.assertNoError()


class SeveralCasesClient(unittest.TestCase):
    def test_flow(self):
        import test_text_page as TP
        self.assertGreater(TP.DeadEndsThroughTheClient.check_flows(self, [("cases", flow_cases)]), 10)


if __name__ == "__main__":
    unittest.main()
