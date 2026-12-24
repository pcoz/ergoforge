# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Pieces of several sizes for the tests, built through the library's own calls.

small(): pieces small enough for the listing method, with named lists of values among their things.
realistic(): pieces of 50 to 200 things with the structure of real accounts.
dense(): densely tangled pieces.
padded(), chain(): pieces whose answers are known by construction.
"""
import ergoforge as I

KINDS = [I.FOLLOWS_FROM, I.FOLLOWS_FROM, I.SUFFICIENT_FOR, I.KIND_OF, I.REQUIRED_FOR, I.DEFINED_AS, I.GOES_WITH,
         I.BRINGS_ABOUT, I.BRINGS_ABOUT, I.CANNOT_BOTH, I.ONE_OF, I.AT_LEAST_ONE]
HOLDS = [I.ALWAYS, I.ALWAYS, I.NORMALLY, I.NORMALLY, I.NORMALLY, I.POSSIBLY]


# ---------------------------------------------------------------- small pieces

def _small_lit(rng, p, t):
    if t.values:
        x = I.Is(t.phrase, rng.choice(t.values))
    else:
        x = t.phrase
    return I.Not(x) if rng.random() < 0.35 else x


def small(rng, n_things=(3, 9), n_statements=(2, 12), listed=0.25, exc=0.25, dup=0.15, name="a generated piece"):
    n = rng.randint(*n_things)
    p = I.Piece.begin(about=name, by="generated")
    srcs = [p.source("source %d" % i) for i in (1, 2, 3)]
    things = []
    for i in range(1, n + 1):
        if rng.random() < listed:
            k = rng.choice((2, 3, 3))
            things.append(p.thing("t%d" % i, values=["v%d%s" % (i, c) for c in "abc"[:k]]))
        else:
            things.append(p.thing("t%d" % i))
    for _ in range(rng.randint(*n_statements)):
        k = rng.choice(KINDS)
        kw = {}
        if k in (I.ONE_OF, I.AT_LEAST_ONE):
            kw["among"] = [_small_lit(rng, p, t) for t in rng.sample(things, min(len(things), rng.choice((2, 3))))]
            used = set()
        else:
            this = rng.sample(things, rng.choice((1, 1, 2)) if len(things) > 2 else 1)
            rest = [t for t in things if t not in this]
            that = rng.choice(rest)
            kw["this"] = [_small_lit(rng, p, t) for t in this]
            kw["that"] = _small_lit(rng, p, that)
            used = {t.handle for t in this} | {that.handle}
        free = [t for t in things if t.handle not in used] if k not in (I.ONE_OF, I.AT_LEAST_ONE) else []
        if free and rng.random() < exc:
            kw["except_when"] = _small_lit(rng, p, rng.choice(free))
            kw["if_unknown"] = rng.choice(I.IF_UNKNOWN)
        s = p.state(kind=k, holds=rng.choice(HOLDS), on=rng.sample(srcs, rng.choice((1, 2))),
                    held=rng.choice(I.FIRMNESS), **kw)
        s.confirm()
        if rng.random() < dup:
            p.state(**dict(s._args(), on=[rng.choice(srcs)], held=rng.choice(I.FIRMNESS))).confirm()
    p.confirm(by="generated")
    return p


def small_case(rng, p, n=(0, 3)):
    c = I.Case.begin(p, about="a case")
    src = c.source("observed")
    for t in rng.sample(p.things, min(len(p.things), rng.randint(*n))):
        c.given(_small_lit(rng, p, t), on=[src], held=rng.choice(I.FIRMNESS))
    return c


# ---------------------------------------------------------------- pieces with the structure of real accounts

def realistic(rng, n_things, name=None):
    """Mostly rules with a few conditions, chained in layers; some exactly-one-of; some required-for and defined-as;
    some cannot-both; about 30% held normally, with pairs that conclude opposite things; about 10% with an exception;
    statements to things about 1.1 to 1."""
    p = I.Piece.begin(about=name or "a generated account of %d things" % n_things, by="generated")
    srcs = [p.source("source %d" % i) for i in (1, 2, 3, 4)]
    names = ["thing %d" % i for i in range(1, n_things + 1)]
    for x in names:
        p.thing(x)
    layers = max(3, min(8, n_things // 12))
    layer = {x: min(layers - 1, i * layers // n_things) for i, x in enumerate(names)}
    by_layer = {}
    for x in names:
        by_layer.setdefault(layer[x], []).append(x)

    def lit(x, neg=0.2):
        return I.Not(x) if rng.random() < neg else x

    def pick_below(L, k):
        pool = [x for x in names if layer[x] < L] or names
        return rng.sample(pool, min(k, len(pool)))

    n_st = int(round(1.1 * n_things))
    made = 0
    while made < n_st:
        r = rng.random()
        holds = I.NORMALLY if rng.random() < 0.3 else I.ALWAYS
        on = [rng.choice(srcs)]
        held = rng.choice(I.FIRMNESS)
        kw = {}
        if r < 0.70:
            x = rng.choice([y for y in names if layer[y] > 0])
            conds = pick_below(layer[x], rng.choice((1, 1, 2, 2, 3)))
            kind = rng.choice((I.FOLLOWS_FROM, I.SUFFICIENT_FOR))
            if kind == I.FOLLOWS_FROM:
                kw = {"when": [lit(c) for c in conds], "then": lit(x, 0.25)}
            else:
                kw = {"this": [lit(c) for c in conds], "that": lit(x, 0.25)}
            used = set(conds) | {x}
            if holds == I.NORMALLY and rng.random() < 0.35 and made + 1 < n_st:
                # a normal statement that can conflict: overlapping conditions, the opposite conclusion
                other = conds[:1] + pick_below(layer[x], 1)
                tgt = kw.get("then", kw.get("that"))
                opp = tgt.x if isinstance(tgt, I.Not) else I.Not(tgt)
                p.state(when=list(dict.fromkeys(other)), then=opp, kind=I.FOLLOWS_FROM, holds=I.NORMALLY,
                        on=[rng.choice(srcs)], held=rng.choice(I.FIRMNESS)).confirm()
                made += 1
        elif r < 0.80:
            L = rng.randrange(layers)
            pool = by_layer[L] if len(by_layer[L]) >= 2 else names
            among = rng.sample(pool, min(len(pool), rng.choice((2, 3, 3, 4))))
            kind = I.ONE_OF
            kw = {"among": among}
            used = set(among)
            holds = I.ALWAYS
        elif r < 0.90:
            a, b = rng.sample(names, 2)
            if rng.random() < 0.5:
                kind = I.REQUIRED_FOR
                kw = {"this": [lit(a)], "that": lit(b)}
            else:
                kind = I.DEFINED_AS
                kw = {"this": [a], "that": b}
            used = {a, b}
        else:
            a, b = rng.sample(names, 2)
            kind = I.CANNOT_BOTH
            kw = {"this": [a], "that": b}
            used = {a, b}
        if kind != I.ONE_OF and rng.random() < 0.10:
            free = [y for y in names if y not in used]
            kw["except_when"] = rng.choice(free)
            kw["if_unknown"] = I.TAKE_AS_NOT if rng.random() < 0.5 else I.HOLD_BACK
        p.state(kind=kind, holds=holds, on=on, held=held, **kw).confirm()
        made += 1
    p.confirm(by="generated")
    return p


def realistic_case(rng, p):
    c = I.Case.begin(p, about="a case")
    src = c.source("observed")
    base = [t for t in p.things]
    lowest = base[:max(1, len(base) // 3)]
    for t in rng.sample(lowest, max(1, len(p.things) // 8)):
        c.given(t.phrase if rng.random() < 0.7 else I.Not(t.phrase), on=[src], held=I.SURE)
    return c


# ---------------------------------------------------------------- dense pieces

def dense(rng, n_things, ratio=4.3, normal_share=0.0, name=None):
    p = I.Piece.begin(about=name or "a dense piece of %d things" % n_things, by="generated")
    src = p.source("generated")
    names = ["x%d" % i for i in range(1, n_things + 1)]
    for x in names:
        p.thing(x)
    for _ in range(int(round(ratio * n_things))):
        three = rng.sample(names, 3)
        among = [x if rng.random() < 0.5 else I.Not(x) for x in three]
        holds = I.NORMALLY if rng.random() < normal_share else I.ALWAYS
        p.state(among=among, kind=I.AT_LEAST_ONE, holds=holds, on=[src], held=I.SURE).confirm()
    p.confirm(by="generated")
    return p


# ---------------------------------------------------------------- answers known by construction

def padded(core, n_total, rng):
    """The core piece's statements, each thing copied (the copy is defined as the thing), and padding on fresh things:
    rules among fresh things and normal statements whose conclusion is a fresh thing nothing else mentions, so every
    completion of the core extends at no cost in rank. Returns the piece and {copy phrase: core phrase}."""
    p = I.Piece.begin(about="%s, padded to %d things" % (core.about, n_total), by="generated")
    src = p.source("the core")
    pad = p.source("padding")
    for t in core.things:
        p.thing(t.phrase, values=t.values)
    for st in core.statements:
        a = st._args()
        on = [p.source(core.source_phrase(k)) for k in a["on"]]
        a["on"] = on
        p.state(**a).confirm()
    copies = {}
    for t in core.things:
        if t.values:
            continue
        c = "copy of %s" % t.phrase
        p.state(this=t.phrase, that=c, kind=I.DEFINED_AS, holds=I.ALWAYS, on=[src], held=I.SURE).confirm()
        copies[c] = t.phrase
    k = 0
    free = []
    while len(p.things) < n_total:
        k += 1
        a, b, c = "fresh %da" % k, "fresh %db" % k, "fresh %dc" % k
        # a always gives b; normally b gives c, and c is mentioned nowhere else, so c can always be made so
        p.state(when=a, then=b, kind=I.FOLLOWS_FROM, holds=I.ALWAYS, on=[pad], held=I.SURE).confirm()
        p.state(when=b, then=c, kind=I.FOLLOWS_FROM, holds=I.NORMALLY, on=[pad], held=I.SURE).confirm()
        free.append((a, b, c))
    p.confirm(by="generated")
    return p, copies, free


def chain(n, presumed_at):
    """Things c1..cn; ci gives c(i+1), held always at odd i and normally at even i; at link `presumed_at` an exception
    'the link is broken' taken as not so when unknown. The case gives c1."""
    p = I.Piece.begin(about="a chain of %d" % n, by="generated")
    s = p.source("the chain")
    for i in range(1, n):
        kw = {}
        if i == presumed_at:
            kw = {"except_when": "the link is broken", "if_unknown": I.TAKE_AS_NOT}
        p.state(when="c%d" % i, then="c%d" % (i + 1), kind=I.FOLLOWS_FROM,
                holds=I.ALWAYS if i % 2 else I.NORMALLY, on=[s], held=I.SURE, **kw).confirm()
    p.confirm(by="generated")
    c = I.Case.begin(p, about="the start")
    c.given("c1", on=[c.source("seen")], held=I.SURE)
    return p, c
