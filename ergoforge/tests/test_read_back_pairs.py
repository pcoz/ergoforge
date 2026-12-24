# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""One thought, one sentence.

On generated pieces: a required-for and a sufficient-for pair is said as one sentence exactly when the four respects
agree (the same sides, held the same way, on the same sources, equally firmly); changing any one respect of either
member parts them; removing one member leaves the other said alone; the numbers in the joint sentence are the
members'. And on the page: a pair taken down together is read back once, and each member can still be opened alone.
"""
import random
import re
import unittest

import ergoforge as I
from ergoforge import sentences as S
import test_page_dead_ends as PD

EXTRA = "a source the pair never rests on"


def make(rng):
    """A piece with a matched pair among other statements, and the numbers of the pair."""
    names = ["t%d" % i for i in range(1, 6)]
    p = I.Piece.begin(about="pairs", by="generated")
    srcs = [p.source("source %d" % i) for i in (1, 2, 3)]
    extra = p.source(EXTRA)
    for nm in names:
        p.thing(nm)

    def lit(x):
        return I.Not(x) if rng.random() < 0.3 else x
    for _ in range(rng.randint(0, 2)):
        a, b = rng.sample(names, 2)
        p.state(this=lit(a), that=lit(b), kind=rng.choice([I.FOLLOWS_FROM, I.GOES_WITH, I.REQUIRED_FOR]),
                holds=rng.choice([I.ALWAYS, I.NORMALLY]), on=[extra], held=I.SURE).confirm()
    this = [lit(x) for x in rng.sample(names[:3], rng.choice((1, 2)))]
    that = lit(rng.choice(names[3:]))
    kw = dict(this=this, that=that, holds=rng.choice([I.ALWAYS, I.NORMALLY]), on=rng.sample(srcs, rng.choice((1, 2))),
              held=rng.choice(I.FIRMNESS))
    if rng.random() < 0.3:
        t = that.x if isinstance(that, I.Not) else that
        kw.update(except_when=lit(names[4] if t != names[4] else names[3]), if_unknown=rng.choice(I.IF_UNKNOWN))
    first, second = (I.REQUIRED_FOR, I.SUFFICIENT_FOR) if rng.random() < 0.5 else (I.SUFFICIENT_FOR, I.REQUIRED_FOR)
    a = p.state(kind=first, **kw)
    a.confirm()
    for _ in range(rng.randint(0, 2)):
        x, y = rng.sample(names, 2)
        p.state(this=x, that=y, kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[extra], held=I.UNSURE).confirm()
    b = p.state(kind=second, **kw)
    b.confirm()
    return p, a.number, b.number


def listed_pairs(p):
    return sorted(tuple(int(x) for x in m) for m in re.findall(r"(?m)^  (\d+) and (\d+)\. ", p.say()))


def listed_alone(p):
    return sorted(int(x) for x in re.findall(r"(?m)^  (\d+)\. ", p.say()))


class Pairs(unittest.TestCase):
    def test_generated(self):
        rng = random.Random(5)
        n_pairs = n_parted = n_removed = n_apart = n_negative = 0
        for k in range(200):
            p, a, b = make(rng)
            want = tuple(sorted((a, b)))
            r_ = p.statement(a) if p.statement(a).kind == I.REQUIRED_FOR else p.statement(b)
            if not r_.that[0].pos and any(not l.pos for l in r_.this):
                # both sides negative: the two members are said apart
                self.assertNotIn(want, listed_pairs(p), (k, p.say()))
                self.assertIn(a, listed_alone(p))
                self.assertIn(b, listed_alone(p))
                n_apart += 1
                continue
            self.assertIn(want, listed_pairs(p), (k, p.say()))
            if not r_.that[0].pos:
                # a negative conclusion is said last: "A if, and only if, <not b>"
                line = [x for x in p.say().split("\n") if x.startswith("  %d and %d. " % want)][0]
                self.assertIn("if, and only if, %s" % S.lit_text(p, r_.that[0]), line)
                n_negative += 1
            n_pairs += 1
            # the joint sentence carries the members' numbers, and each member is not also said alone
            self.assertNotIn(a, listed_alone(p))
            self.assertNotIn(b, listed_alone(p))
            # change one respect of either member: they are said apart
            src_other = [s for s in p.sources if s.key not in p.statement(a).on and s.phrase != EXTRA][0]
            for who in (a, b):
                st = p.statement(who)
                firm = [f for f in I.FIRMNESS if f != st.held][0]
                holds = I.NORMALLY if st.holds == I.ALWAYS else I.ALWAYS
                side = [l for l in st.this]
                side[0] = side[0]._replace(pos=not side[0].pos)
                for change in (dict(held=firm), dict(holds=holds), dict(on=list(st.on) + [src_other.key]),
                               dict(this=side), dict(that=[st.that[0]._replace(pos=not st.that[0].pos)])):
                    q = p.copy_unconfirmed()
                    q.statement(who).revise(**change)
                    self.assertNotIn(want, listed_pairs(q), (k, who, change, q.say()))
                    self.assertIn(a, listed_alone(q), (k, change))
                    self.assertIn(b, listed_alone(q), (k, change))
                    n_parted += 1
            # remove one member: the other is said alone
            for who, other in ((a, b), (b, a)):
                q = p.copy_unconfirmed()
                q.remove(who)
                self.assertNotIn(want, listed_pairs(q))
                self.assertIn(other, listed_alone(q))
                n_removed += 1
        print("\ncounts: %d pairs said as one (%d with a negative conclusion, said last); %d with both sides negative said "
              "apart; %d changes of one respect parted them; %d removals left one alone" % (
                  n_pairs, n_negative, n_apart, n_parted, n_removed))
        self.assertGreater(n_negative, 10)
        self.assertGreater(n_apart, 5)

    def test_no_pair_without_the_four(self):
        p = I.Piece.begin(about="x", by="y")
        s = p.source("s")
        p.state(this="A", that="B", kind=I.REQUIRED_FOR, holds=I.POSSIBLY, on=[s], held=I.SURE)
        p.state(this="A", that="B", kind=I.SUFFICIENT_FOR, holds=I.POSSIBLY, on=[s], held=I.SURE)
        p.state(this="A", that="B", kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[s], held=I.SURE)
        p.state(this="B", that="A", kind=I.SUFFICIENT_FOR, holds=I.ALWAYS, on=[s], held=I.SURE)
        p.state(this="A", that="B", kind=I.REQUIRED_FOR, holds=I.ALWAYS, on=[s], held=I.SURE)
        self.assertEqual(S.pairs(p), [])
        self.assertEqual(listed_pairs(p), [])

    def test_pair_sentences(self):
        p = I.Piece.begin(about="x", by="y")
        s = p.source("the book")
        p.state(this="the boat is fit", that="the boat is passed", kind=I.REQUIRED_FOR, holds=I.ALWAYS, on=[s],
                held=I.SURE)
        p.state(this="the boat is fit", that="the boat is passed", kind=I.SUFFICIENT_FOR, holds=I.ALWAYS, on=[s],
                held=I.SURE)
        r, q = p.statement(1), p.statement(2)
        self.assertEqual(S.pair_body(r, q), "the boat is passed if, and only if, the boat is fit")
        self.assertEqual(S.pair_say(r, q), "Statements 1 and 2: You are sure, on the book, that the boat is passed "
                                           "if, and only if, the boat is fit.")
        m = S.pair_means(r, q)
        self.assertNotIn("alone is enough", m)
        self.assertNotIn("does not mean that, where", m)


class Page(PD.Served):
    def test_taken_down_together_read_back_once(self):
        d = PD.Driver(self.c)
        d.begin(about="passing", by="the bosun", sources="the boat book")
        page = d.statement("I pass every boat I find fit, and nothing that isn't.", I.SUFFICIENT_FOR,
                           dict(this_1="the boat is fit", that_1="the boat is passed", holds=I.ALWAYS, held=I.SURE,
                                src=["s1"]), other_way="yes")
        t = PD.text(page)
        self.assertIn("Statements 1 and 2: You are sure, on the boat book, that the boat is passed if, and only if, "
                      "the boat is fit.", t)
        self.assertEqual(t.count("if, and only if,"), 1, t)
        self.assertNotIn("does not mean that, where", t)
        page = d.confirm(page)
        self.assertIn("Statements 1 and 2 are confirmed.", PD.text(page))
        # each can still be opened alone
        st, page = self.c.get("/piece/p1/statement/1")
        self.assertIn("Statement 1, read back alone.", PD.text(page))
        self.assertIn("name='n' value='1'", page)
        self.assertNoError()


if __name__ == "__main__":
    unittest.main()
