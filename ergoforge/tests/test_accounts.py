# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
""""What could account for it?", on generated pieces, on named cases and on the page."""
import html
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import unittest

import ergoforge as I
from ergoforge.web import make_server
import oracle_accounts as OA

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

MUST = "As this piece holds it, one of these must be so."
MAY = ("The piece does not say that nothing else brings this about; it may be so for a reason the piece does not "
       "hold.")


# ---------------------------------------------------------------- generated pieces

def _l(rng, name, neg=0.25):
    return I.Not(name) if rng.random() < neg else name


def gen_piece(rng):
    n = rng.randint(4, 8)
    names = ["t%d" % i for i in range(1, n + 1)]
    p = I.Piece.begin(about="generated causes", by="generated")
    srcs = [p.source("source 1"), p.source("source 2")]
    for x in names:
        p.thing(x)

    def say(kind, holds, **kw):
        s = p.state(kind=kind, holds=holds, on=rng.sample(srcs, rng.choice((1, 2))), held=rng.choice(I.FIRMNESS), **kw)
        s.confirm()
        if rng.random() < 0.12:
            p.state(**dict(s._args(), on=[rng.choice(srcs)], held=rng.choice(I.FIRMNESS))).confirm()

    def bring(this, that):
        kw = {"this": [_l(rng, x) for x in this], "that": _l(rng, that, 0.2)}
        free = [x for x in names if x not in this and x != that]
        if free and rng.random() < 0.25:
            kw["except_when"] = _l(rng, rng.choice(free))
            kw["if_unknown"] = rng.choice(I.IF_UNKNOWN)
        say(I.BRINGS_ABOUT, rng.choice((I.ALWAYS, I.ALWAYS, I.NORMALLY)), **kw)

    made = 0
    while made < 2 or (made < 5 and rng.random() < 0.5):
        shape = rng.choice(("single", "joint", "chain2", "chain3"))
        if shape == "single":
            a, b = rng.sample(names, 2)
            bring([a], b)
            made += 1
        elif shape == "joint":
            a, b, c = rng.sample(names, 3)
            bring([a, b], c)
            made += 1
        else:
            k = 3 if shape == "chain2" else 4
            if k > n:
                continue
            seq = rng.sample(names, k)
            for x, y in zip(seq, seq[1:]):
                bring([x], y)
                made += 1
    for _ in range(rng.randint(0, 3)):
        k = rng.choice((I.FOLLOWS_FROM, I.GOES_WITH, I.CANNOT_BOTH, I.CANNOT_BOTH, I.AT_LEAST_ONE, I.ONE_OF,
                        I.REQUIRED_FOR, I.DEFINED_AS, I.BRINGS_ABOUT))
        holds = rng.choice((I.ALWAYS, I.NORMALLY, I.POSSIBLY)) if k != I.BRINGS_ABOUT else I.POSSIBLY
        if k in (I.AT_LEAST_ONE, I.ONE_OF):
            say(k, holds, among=[_l(rng, x) for x in rng.sample(names, rng.choice((2, 3)))])
        else:
            a, b = rng.sample(names, 2)
            say(k, holds, this=[_l(rng, a)], that=_l(rng, b))
    p.confirm(by="generated")
    c = I.Case.begin(p, about="a case")
    src = c.source("observed")
    for x in rng.sample(names, rng.randint(0, 3)):
        c.given(_l(rng, x, 0.4), on=[src], held=rng.choice(I.FIRMNESS))
    return p, c


def _oid(mid):
    """A library member id in the oracle's terms."""
    return (mid[0], mid[2])


def library_view(a):
    """The library's answer in the oracle's terms."""
    if a.outcome == I.PIECE_WANTING:
        return {"outcome": a.outcome, "clashes": sorted((frozenset(_oid(m) for m in s) for s in a.clashes),
                                                        key=lambda s: (len(s), sorted(s)))}
    if a.outcome != I.ACCOUNTS:
        return {"outcome": a.outcome}
    live = [x for x in a.accounts if x.stands[0] != "ruled out"]
    accs = {}
    for x in a.accounts:
        S = frozenset(x.members)
        accs[S] = {"members": S,
                   "routes": frozenset((frozenset(m[2] for m in r.mids), r.holds, r.firmness,
                                        frozenset((m[2], e) for m, e in r.unknown)) for r in x.routes),
                   "holds": x.holds, "stands": x.stands, "parts": dict(x.parts),
                   "ruled out by": sorted((frozenset(_oid(m) for m in s) for s in x.ruled_out_by),
                                          key=lambda s: (len(s), sorted(s)))}
    apart = None
    if a.accounting["apart"] is not None:
        apart = {t[1]: {v: frozenset(frozenset(live[g - 1].members) for g in gone) for v, gone in per}
                 for t, per in a.accounting["apart"]}
    return {"outcome": a.outcome, "accounts": accs, "must": a.accounting["must"], "apart": apart}


class AgainstOracle(unittest.TestCase):

    def test_generated(self):
        rng = random.Random(1213)
        pieces = asked = n_acc = n_live = n_out = n_norm = n_always = n_routes2 = 0
        outcomes, musts, aparts = {}, 0, 0
        for n in range(320):
            p, c = gen_piece(rng)
            pieces += 1
            body = I.Body([p])
            obs = []
            for s in p.statements:
                if s.kind == I.BRINGS_ABOUT:
                    for l in s.that:
                        for x in (l, l._replace(pos=not l.pos)):
                            if x not in obs:
                                obs.append(x)
            for lit in obs:
                a = body.ask(I.WhatCouldAccountFor(lit), standing_in=p, case=c)
                want = OA.Oracle(p, c, lit).answer()
                got = library_view(a)
                where = "piece %d, observation %r\n%s" % (n, lit, a.say())
                self.assertEqual(got["outcome"], want["outcome"], where)
                outcomes[got["outcome"]] = outcomes.get(got["outcome"], 0) + 1
                asked += 1
                if want["outcome"] == I.PIECE_WANTING:
                    self.assertEqual(got["clashes"], want["clashes"], where)
                if want["outcome"] != I.ACCOUNTS:
                    continue
                self.assertTrue(a.accounting["complete"], where)
                self.assertEqual(set(got["accounts"]), set(want["accounts"]), where)
                for S, w in want["accounts"].items():
                    g = got["accounts"][S]
                    for key in ("routes", "holds", "stands", "parts", "ruled out by"):
                        self.assertEqual(g[key], w[key], "%s: %s\n%s" % (key, sorted(S), where))
                    n_acc += 1
                    n_live += w["stands"][0] != "ruled out"
                    n_out += w["stands"][0] == "ruled out"
                    n_norm += w["holds"] == I.NORMALLY
                    n_always += w["holds"] == I.ALWAYS
                    n_routes2 += len(w["routes"]) > 1
                self.assertEqual(got["must"], want["must"], where)
                text = a.say()
                self.assertIn(MUST if want["must"] else MAY, text, where)
                self.assertNotIn(MAY if want["must"] else MUST, text, where)
                musts += want["must"]
                self.assertEqual(got["apart"], want["apart"], where)
                aparts += bool(want["apart"])
        self.assertGreaterEqual(pieces, 300)
        for o in (I.ACCOUNTS, I.NOT_LICENSED, I.PIECE_WANTING):
            self.assertGreater(outcomes.get(o, 0), 20, o)
        for x in (n_live, n_out, n_norm, n_always, n_routes2, musts, aparts):
            self.assertGreater(x, 20)
        print("\ncounts generated: %d pieces, %d questions (%s); %d accounts (%d not ruled out, %d ruled out; %d always, "
              "%d normally; %d with more than one route); %d answers saying one must be so; %d with things that "
              "tell accounts apart" % (pieces, asked, ", ".join("%s %d" % kv for kv in sorted(outcomes.items())),
                                       n_acc, n_live, n_out, n_always, n_norm, n_routes2, musts, aparts))


# ---------------------------------------------------------------- the named cases, expected values by hand

RAIN, SPR, WET, WATER = "it rains", "the sprinkler runs", "the lawn is wet", "the water is off"


def lawn(extra=None, case=(), exc=False):
    p = I.Piece.begin(about="the garden", by="a gardener")
    g = p.source("the manual")
    p.state(this=RAIN, that=WET, kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[g], held=I.SURE).confirm()
    if exc:
        p.state(this=SPR, that=WET, kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[g], held=I.SURE, except_when=WATER,
                if_unknown=I.TAKE_AS_NOT).confirm()
    else:
        p.state(this=SPR, that=WET, kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[g], held=I.SURE).confirm()
    if extra:
        extra(p, g)
    p.confirm(by="the gardener")
    c = I.Case.begin(p, about="this morning")
    r = c.source("a look outside")
    for x in case:
        c.given(x, on=[r], held=I.SURE)
    return p, c


def ask(p, c, target):
    return I.Body([p]).ask(I.WhatCouldAccountFor(target), standing_in=p, case=c)


def view(a):
    """{frozenset of (phrase, so?): (holds, stands, [(numbers of the route's statements, ...)])}"""
    p = a.piece
    out = {}
    for x in a.accounts:
        k = frozenset((p.thing_of(l.h).phrase, l.pos) for l in x.members)
        out[k] = (x.holds, x.stands, sorted(tuple(m[2] for m in r.mids) for r in x.routes))
    return out


def acc(*items):
    return frozenset((x, True) if isinstance(x, str) else x for x in items)


class NamedCases(unittest.TestCase):
    """Small pieces whose accounts are worked out by hand."""

    def test_a_wet_lawn(self):
        p, c = lawn()
        a = ask(p, c, WET)
        self.assertEqual(a.outcome, I.ACCOUNTS)
        self.assertEqual(view(a), {acc(RAIN): (I.ALWAYS, ("can", None), [(1,)]),
                                   acc(SPR): (I.ALWAYS, ("can", None), [(2,)])})
        self.assertFalse(a.accounting["must"])
        self.assertIn(MAY, a.say())

    def test_a_wet_lawn_what_tells_them_apart(self):
        """A thing is listed when
        some value of it, once learned, rules out at least one account and leaves at least one. Learning that it does
        not rain rules out {rain} and leaves {the sprinkler}, and likewise for the sprinkler, so both are listed."""
        p, c = lawn()
        a = ask(p, c, WET)
        apart = a.accounting["apart"]
        self.assertEqual([thing[1] for thing, _ in apart], ["rains", "sprinkler-runs"])
        for _, by_value in apart:
            self.assertEqual([(value, len(out)) for value, out in by_value], [(False, 1), (True, 0)])

    def test_b_cannot_both(self):
        p, c = lawn(lambda p, g: p.state(this=RAIN, that=SPR, kind=I.CANNOT_BOTH, holds=I.ALWAYS, on=[g],
                                         held=I.SURE).confirm(), [I.Not(RAIN)])
        a = ask(p, c, WET)
        self.assertEqual(view(a), {acc(RAIN): (I.ALWAYS, ("ruled out", None), [(1,)]),
                                   acc(SPR): (I.ALWAYS, ("can", None), [(2,)])})
        out = [x for x in a.accounts if x.stands[0] == "ruled out"][0]
        self.assertEqual(out.ruled_out_by, [(("p", 0, 1),)])
        text = a.say()
        self.assertIn("What rules it out:   it is not so that it rains (this case).", text)
        self.assertIn(MAY, text)
        self.assertNotIn("It is so", text)
        self.assertIsNone(a.accounting["apart"])

    def test_c_at_least_one(self):
        p, c = lawn(lambda p, g: p.state(among=[I.Not(WET), RAIN, SPR], kind=I.AT_LEAST_ONE, holds=I.ALWAYS, on=[g],
                                         held=I.SURE).confirm(), [I.Not(RAIN)])
        a = ask(p, c, WET)
        self.assertEqual(view(a), {acc(RAIN): (I.ALWAYS, ("ruled out", None), [(1,)]),
                                   acc(SPR): (I.ALWAYS, ("so", I.ALWAYS), [(2,)])})
        self.assertTrue(a.accounting["must"])
        self.assertIn("In this case:   It is so, always.", a.say())
        self.assertIn(MUST, a.say())

    def test_d_chain(self):
        p = I.Piece.begin(about="the pump", by="an engineer")
        g = p.source("the manual")
        p.state(this="the filter is blocked", that="the pressure is low", kind=I.BRINGS_ABOUT, holds=I.NORMALLY,
                on=[g], held=I.SURE).confirm()
        p.state(this="the pressure is low", that="the warning light is on", kind=I.BRINGS_ABOUT, holds=I.ALWAYS,
                on=[g], held=I.SURE).confirm()
        p.confirm(by="the engineer")
        a = ask(p, I.Case.begin(p, about="today"), "the warning light is on")
        self.assertEqual(view(a), {acc("the pressure is low"): (I.ALWAYS, ("can", None), [(2,)]),
                                   acc("the filter is blocked"): (I.NORMALLY, ("can", None), [(1, 2)])})
        self.assertIn("How it holds:   Normally.  Statement 1 holds only normally.", a.say())

    def test_e_joint_condition(self):
        p = I.Piece.begin(about="fires", by="an inspector")
        g = p.source("the code")
        p.state(this=["a spark", "gas"], that="a fire", kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[g],
                held=I.SURE).confirm()
        p.confirm(by="the inspector")
        c = I.Case.begin(p, about="the kitchen")
        c.given("gas", on=[c.source("a meter")], held=I.SURE)
        a = ask(p, c, "a fire")
        self.assertEqual(view(a), {acc("a spark", "gas"): (I.ALWAYS, ("can", None), [(1,)])})
        parts = {p.thing_of(l.h).phrase: s for l, s in a.accounts[0].parts}
        self.assertEqual(parts, {"gas": ("so", I.ALWAYS), "a spark": ("can", None)})
        self.assertIn("Of its parts, in this case:   a spark: it can be so;  gas: it is so, always.", a.say())

    def test_f_no_licence(self):
        p = I.Piece.begin(about="weather", by="a gardener")
        g = p.source("experience")
        p.state(when=RAIN, then=WET, kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[g], held=I.SURE).confirm()
        p.state(this=RAIN, that="there is cloud", kind=I.GOES_WITH, holds=I.ALWAYS, on=[g], held=I.SURE).confirm()
        p.confirm(by="the gardener")
        a = ask(p, None, WET)
        self.assertEqual(a.outcome, I.NOT_LICENSED)
        self.assertIn("It holds nothing about what brings it about that the lawn is wet.", a.say())

    def test_g_cannot_stand(self):
        p, c = lawn(case=[I.Not(WET)])
        a = ask(p, c, WET)
        self.assertEqual(a.outcome, I.PIECE_WANTING)
        self.assertEqual(a.clashes, [(("o", 0, 1), ("p", 0, 1))])

    def test_h_exception(self):
        p, c = lawn(exc=True)
        a = ask(p, c, WET)
        self.assertEqual(view(a), {acc(RAIN): (I.ALWAYS, ("can", None), [(1,)]),
                                   acc(SPR): (I.NORMALLY, ("can", None), [(2,)])})
        self.assertIn("It stands only if it is not so that the water is off.  That is not known.", a.say())
        # without "it rains", and with the water off: the statement is not used, and nothing licenses the question
        q = I.Piece.begin(about="the garden", by="a gardener")
        g = q.source("the manual")
        q.state(this=SPR, that=WET, kind=I.BRINGS_ABOUT, holds=I.ALWAYS, on=[g], held=I.SURE, except_when=WATER,
                if_unknown=I.TAKE_AS_NOT).confirm()
        q.confirm(by="the gardener")
        c = I.Case.begin(q, about="this morning")
        c.given(WATER, on=[c.source("the meter")], held=I.SURE)
        a = ask(q, c, WET)
        self.assertEqual(a.outcome, I.NOT_LICENSED)
        self.assertIn("Statement 1 says what brings it about, but it does not apply in this case, because the "
                      "water is off.", a.say())
        # with "it rains" still there, the water off leaves only {it rains}
        p, c = lawn(exc=True, case=[WATER])
        self.assertEqual(view(ask(p, c, WET)), {acc(RAIN): (I.ALWAYS, ("can", None), [(1,)])})


# ---------------------------------------------------------------- the page, the audit kept apart, determinism

def first_pre(page):
    m = re.search(r"<pre>(.*?)</pre>", page, re.S)
    return html.unescape(m.group(1)) if m else None


class Page(unittest.TestCase):
    def test_page(self):
        import urllib.parse
        import urllib.request
        with tempfile.TemporaryDirectory() as d:
            server = make_server(d, 0)
            th = threading.Thread(target=server.serve_forever, daemon=True)
            th.start()
            try:
                base = "http://127.0.0.1:%d" % server.server_address[1]

                def post(path, data):
                    # sent as the page's own form is: from its origin, with its secret
                    body = urllib.parse.urlencode(dict(data, page_secret=server.secret), doseq=True).encode("utf-8")
                    with urllib.request.urlopen(urllib.request.Request(base + path, data=body,
                                                                       headers={"Origin": base})) as r:
                        return r.read().decode("utf-8")
                post("/piece/begin", {"about": "the garden", "by": "a gardener", "leaving_out": "", "complete": "",
                                      "sources": "the manual"})
                # the "same thing?" questions: statement 1 puts both its phrases, statement 2 its new one;
                # the practitioner says each is a new thing
                for n, this, asked in ((1, RAIN, 2), (2, SPR, 1)):
                    post("/piece/p1/know", {"said": "%s makes the lawn wet" % this})
                    post("/piece/p1/kind", {"said": "x", "kind": I.BRINGS_ABOUT})
                    page = post("/piece/p1/parts", {"kind": I.BRINGS_ABOUT, "said": "x", "revise": "", "this_1": this,
                                                    "that_1": WET, "holds": I.ALWAYS, "held": I.SURE, "src": ["s1"]})
                    self.assertEqual(len(set(re.findall(r'name="same_(\d+)"', page))), asked)
                    page = post("/piece/p1/same", {"same_%d" % i: "new" for i in range(asked)})
                    self.assertIn("Is that what you intend?", page)
                    post("/piece/p1/confirm_statement", {"n": str(n), "answer": "yes"})
                post("/piece/p1/confirm", {"by": "the gardener"})
                with urllib.request.urlopen(base + "/ask") as r:
                    page = r.read().decode("utf-8")
                self.assertIn('value="account"', page)
                self.assertIn("What could account for it?", page)
                p = server.studio.pieces["p1"]
                target = "p1:%s" % p.find(WET).handle
                page = post("/ask", {"piece": "p1", "form": "account", "target": target})
                got = first_pre(page)
                want = I.Body([p]).ask(I.WhatCouldAccountFor(WET), standing_in=p).say()
                self.assertEqual(got, want)
                evs = server.studio.session.events()
                asked = [e for e in evs if e["event"] == "question asked"]
                self.assertEqual(len(asked), 1)
                self.assertEqual(asked[0]["form"], "account")
                self.assertEqual(asked[0]["answer"]["form"], "what could account for it")
                self.assertEqual(asked[0]["answer"]["outcome"], I.ACCOUNTS)
                self.assertEqual(asked[0]["answer"]["sentences"], want)
                self.assertEqual(len(asked[0]["answer"]["accounting"]["accounts"]), 2)
                self.assertNotIn("error", [e["event"] for e in evs])
            finally:
                server.shutdown()
                server.server_close()

    def test_never_audits(self):
        import ergoforge.readback as RB
        called = []
        real = RB.audit
        RB.audit = lambda *x, **k: called.append(1) or real(*x, **k)
        try:
            for case, target in (((), WET), ((I.Not(WET),), WET), ((), RAIN)):
                p, c = lawn(case=case)
                a = ask(p, c, target)
                self.assertFalse(a.examined["audited"])
                self.assertIn("the whole was not audited", a.say())
        finally:
            RB.audit = real
        self.assertEqual(called, [])

    def test_across_not_reached(self):
        p, c = lawn()
        q = I.Piece.begin(about="the weather", by="a forecaster")
        q.thing("rain is forecast")
        q.confirm(by="the forecaster")
        J = I.Joint.begin(q, p, by="a joiner")
        J.correspond(a="rain is forecast", b=RAIN, how=I.A_GIVES_B, why="forecasts", held=I.FAIRLY_SURE,
                     carries=[I.WHAT_FOLLOWS, I.WHAT_BRINGS_ABOUT])
        J.confirm(by="a joiner")
        a = I.Body([p, q], [J]).ask(I.WhatCouldAccountFor(WET), standing_in=p, case=[c], across=True)
        self.assertEqual(a.outcome, I.NOT_REACHED)
        self.assertIn("It is not answered across a joint.", a.say())


SCRIPT = r'''
import sys
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
import ergoforge as I
import test_accounts as T
out = []
for kw in ({}, {"case": [I.Not(T.RAIN)]}, {"exc": True}, {"case": [I.Not(T.WET)]}):
    p, c = T.lawn(**kw)
    a = T.ask(p, c, T.WET)
    out.append(a.say())
    out.append(repr(sorted(a.record().items(), key=lambda kv: kv[0])))
import random
rng = random.Random(5)
for n in range(15):
    p, c = T.gen_piece(rng)
    for s in p.statements:
        if s.kind == I.BRINGS_ABOUT:
            out.append(T.ask(p, c, s.that[0]).say())
sys.stdout.buffer.write("\n####\n".join(out).encode("utf-8"))
'''


class Determinism(unittest.TestCase):
    def test_same_words_across_hash_seeds(self):
        runs = []
        for seed in ("0", "1", "4242"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            r = subprocess.run([sys.executable, "-B", "-c", SCRIPT, ROOT, HERE], capture_output=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            # a piece's identifier is made afresh in each run; everything else must be the same
            runs.append(re.sub(rb"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", b"<identifier>", r.stdout))
        self.assertEqual(runs[0], runs[1])
        self.assertEqual(runs[0], runs[2])
        self.assertGreater(len(runs[0]), 5000)

    def test_no_handles_or_structures(self):
        p, c = lawn(exc=True)
        text = ask(p, c, WET).say()
        for bad in ("{", "}", "[", "]", "True", "False", "Lit(", "frozenset", "s1", "c1", "it-rains", "lawn-wet"):
            self.assertNotIn(bad, text, bad)


if __name__ == "__main__":
    unittest.main()
