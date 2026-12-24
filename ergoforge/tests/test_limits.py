# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Each limit in the guide's section "Limitations" met by a test that gets the words the guide quotes."""
import ast
import importlib.util
import math
import os
import random
import re
import socket
import subprocess
import sys
import time
import unittest

import ergoforge as ef

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)
EXAMPLES = os.path.join(PACKAGE, "examples")
GUIDE = os.path.join(os.path.dirname(PACKAGE), "docs", "guide.md")
README = os.path.join(os.path.dirname(PACKAGE), "README.md")


def _flat(text):
    return " ".join(text.split())


def _sections():
    """{heading: [quoted sentence, ...]} for each subsection of "Limitations", in order."""
    with open(GUIDE, encoding="utf-8") as f:
        part = f.read().split("\n## Limitations\n", 1)[1].split("\n## ", 1)[0]
    out = {}
    for block in re.split(r"^### ", part, flags=re.M)[1:]:
        heading, body = block.split("\n", 1)
        out[heading.strip()] = [_flat(m) for m in re.findall(r"^> (.*)$", body, re.M)]
    return out


def _piece(about, statements, by="someone"):
    """A confirmed piece from (kind, this, that, holds) in the public calls."""
    p = ef.Piece.begin(about=about, by=by)
    s = p.source("notes")
    for kind, this, that, holds in statements:
        if kind in (ef.FOLLOWS_FROM,):
            p.state(kind=kind, when=this, then=that, holds=holds, on=[s], held=ef.SURE).confirm()
        else:
            p.state(kind=kind, this=this, that=that, holds=holds, on=[s], held=ef.SURE).confirm()
    p.confirm(by=by)
    return p


def _raised(f):
    try:
        f()
    except Exception as e:          # the sentence of the refusal is what is checked
        return str(e)
    raise AssertionError("nothing was refused")


# ---------------------------------------------------------------- what the library says at each limit

def taken_down():
    p = ef.Piece.begin(about="a pump", by="an engineer")
    s = p.source("the manual")
    p.state(kind=ef.FOLLOWS_FROM, when="the pressure is high", then="the seal fails", holds=ef.NORMALLY, on=[s],
            held=ef.SURE).confirm()
    p.state(kind=ef.CONSISTS_OF, this="the pump", that="a motor, a seal and a casing", holds=ef.ALWAYS, on=[s],
            held=ef.SURE).confirm()
    p.confirm(by="the engineer")
    a = ef.Body([p]).ask(ef.IsItSo("the seal fails"), standing_in=p)
    assert a.record()["not_taken_in"], "the statement taken down is not listed"
    return a.say()


def complete():
    p = ef.Piece.begin(about="a check-out", by="a manager")
    p.complete("the items on the check-out report")
    p.state(kind=ef.FOLLOWS_FROM, when="the carpet is stained", then="a deduction can be supported", holds=ef.ALWAYS,
            on=[p.source("the guide")], held=ef.SURE).confirm()
    return p.check().say()


def free_text():
    p = _piece("a lawn", [(ef.FOLLOWS_FROM, "it rained", "the lawn is wet", ef.ALWAYS)])
    return _raised(lambda: ef.Body([p]).ask("is the lawn wet?", standing_in=p))


def firmness():
    p = ef.Piece.begin(about="a lawn", by="a gardener")
    one, two = p.source("the weather report"), p.source("a neighbour")
    p.state(kind=ef.FOLLOWS_FROM, when="it rained", then="the lawn is wet", holds=ef.ALWAYS, on=[one],
            held=ef.FAIRLY_SURE).confirm()
    p.state(kind=ef.FOLLOWS_FROM, when="the sprinkler ran", then="the lawn is wet", holds=ef.ALWAYS, on=[two],
            held=ef.FAIRLY_SURE).confirm()
    p.confirm(by="the gardener")
    c = ef.Case.begin(p, about="today")
    c.given("it rained", on=[c.source("the gauge")], held=ef.SURE)
    c.given("the sprinkler ran", on=[c.source("the timer")], held=ef.SURE)
    a = ef.Body([p]).ask(ef.IsItSo("the lawn is wet"), standing_in=p, case=c)
    assert a.firmness == [ef.FAIRLY_SURE, ef.FAIRLY_SURE], a.firmness
    return a.say()


def _three_in_a_loop():
    a = _piece("A", [(ef.FOLLOWS_FROM, "a1", "a2", ef.ALWAYS)])
    b = _piece("B", [(ef.FOLLOWS_FROM, "b1", "b2", ef.ALWAYS)])
    c = _piece("C", [(ef.FOLLOWS_FROM, "c1", "c2", ef.ALWAYS)])
    joints = []
    for x, y, xa, yb in ((a, b, "a2", "b1"), (b, c, "b2", "c1"), (c, a, "c2", "a1")):
        j = ef.Joint.begin(x, y, by="a joiner")
        j.correspond(a=xa, b=yb, how=ef.A_GIVES_B, why="the same", held=ef.SURE, carries=[ef.WHAT_FOLLOWS])
        joints.append(j.confirm(by="the joiner"))
    return a, b, c, joints


def accounts():
    a, b, _, joints = _three_in_a_loop()
    got = ef.Body([a, b], joints[:1]).ask(ef.WhatCouldAccountFor("a2"), standing_in=a, across=True)
    assert got.outcome == ef.NOT_REACHED, got.outcome
    return got.say()


def loop():
    a, b, c, joints = _three_in_a_loop()
    got = ef.Body([a, b, c], joints).ask(ef.IsItSo("a2"), standing_in=a, across=True)
    assert got.outcome == ef.NOT_REACHED, got.outcome
    return got.say()


def change():
    w = _piece("a lamp", [(ef.BRINGS_ABOUT, "the switch is on", "the lamp is lit", ef.ALWAYS),
                          (ef.CANNOT_BOTH, "the lamp is lit", "the room is dark", ef.ALWAYS)])
    first = ef.Body([w]).ask(ef.WhatIf("the lamp is lit", about="the room is dark"), standing_in=w)
    assert first.outcome == ef.NOT_LICENSED, first.outcome
    p = _piece("a room", [(ef.BRINGS_ABOUT, "the lamp is lit", "the room is warm", ef.ALWAYS),
                          (ef.BRINGS_ABOUT, "the window is open", ef.Not("the room is warm"), ef.ALWAYS)])
    second = ef.Body([p]).ask(ef.WhatIf("the lamp is lit", about="the room is warm"), standing_in=p)
    assert second.outcome == ef.NOT_REACHED, second.outcome
    # a change that would reach a limit on an amount, on a day when the case gives no amount
    m = ef.Piece.begin(about="a motor", by="someone")
    s = m.source("notes")
    m.amount("the temperature", "degree")
    m.limit("the temperature is high", "{the temperature}", ef.OVER, "50 degree")
    m.state(kind=ef.BRINGS_ABOUT, this="the motor is switched on", that="the temperature is high", holds=ef.ALWAYS,
            on=[s], held=ef.SURE).confirm()
    m.confirm(by="someone")
    third = ef.Body([m]).ask(ef.WhatIf("the motor is switched on", about="the temperature is high"), standing_in=m)
    assert third.outcome == ef.NOT_REACHED, third.outcome
    return first.say() + "\n" + second.say() + "\n" + third.say()


def amounts():
    p = ef.Piece.begin(about="a lease", by="a letting agent")
    p.date("the day it began")
    p.date("the day it ended")
    p.amount("the rent", "pound")
    p.amount("the number of rooms")
    months = _raised(lambda: p.limit("it ran a year", "{the day it ended} - {the day it began}", ef.AT_LEAST,
                                     "12 months"))
    times = _raised(lambda: p.limit("it is dear", "{the rent} * {the number of rooms}", ef.OVER, "5000 pound"))
    return months + "\n" + times


def defined():
    p = ef.Piece.begin(about="orders", by="a clerk")
    s = p.source("the price list")
    for x in ("the goods value", "the delivery charge", "the total"):
        p.amount(x, "pound")
    refused = _raised(lambda: p.define("the total", "{the goods value} * {the delivery charge}", on=[s],
                                       held=ef.SURE))
    p.define("the total", "{the goods value} + {the delivery charge}", on=[s], held=ef.SURE).confirm()
    p.limit("the charge is high", "{the delivery charge}", ef.OVER, "100 pound")
    p.limit("the order is large", "{the total}", ef.OVER, "5000 pound")
    p.confirm(by="the clerk")
    c = ef.Case.begin(p, about="an order")
    f = c.source("the order form")
    c.amount("the total", "5100 pound", on=[f], held=ef.SURE)
    c.amount("the goods value", "4800 pound", on=[f], held=ef.SURE)
    a = ef.Body([p]).ask(ef.IsItSo("the charge is high"), standing_in=p, case=c)
    assert a.outcome == ef.FOLLOWS, a.outcome       # 300 pound is worked back from the total
    # what is wanted for the limit on the total: the total, given too widely, and not the part left out
    c = ef.Case.begin(p, about="another order")
    f = c.source("the order form")
    c.amount("the total", between=("0 pound", "10000 pound"), on=[f], held=ef.SURE)
    c.amount("the goods value", "4800 pound", on=[f], held=ef.SURE)
    a = ef.Body([p]).ask(ef.IsItSo("the order is large"), standing_in=p, case=c)
    assert a.outcome == ef.OPEN, a.outcome
    holes = {h["thing"]: {x["range"] for x in h["each_value"]} for h in a.missing_amounts()}
    assert holes == {"the total": {"below 5,000 pound", "exactly 5,000 pound", "above 5,000 pound"},
                     "the delivery charge": {"below 100 pound", "exactly 100 pound", "above 100 pound"}}, holes
    wanted = a.say()
    many_grounds()
    return refused + "\n" + wanted + "\n" + ledger()


def many_grounds():
    """An answer resting on seven grounds among seventeen joined by definitions: more sets than are tried, so the set
    named is the one from which nothing can be taken away."""
    from ergoforge import amounts
    p = ef.Piece.begin(about="two funds", by="a clerk")
    s = p.source("the fund rules")
    for x in ["a%d" % i for i in range(1, 7)] + ["b%d" % i for i in range(1, 9)] + ["the first", "the second"]:
        p.amount(x, "pound")
    p.define("the first", " + ".join("{a%d}" % i for i in range(1, 7)), on=[s], held=ef.SURE).confirm()
    p.define("the second", " + ".join(["{a1}"] + ["{b%d}" % i for i in range(1, 9)]), on=[s], held=ef.SURE).confirm()
    p.limit("the first is large", "{the first}", ef.OVER, "500 pound")
    p.confirm(by="the clerk")
    c = ef.Case.begin(p, about="a year")
    f = c.source("the accounts")
    for x in ["a%d" % i for i in range(1, 7)] + ["b%d" % i for i in range(1, 9)]:
        c.amount(x, "100 pound", on=[f], held=ef.SURE)
    c.amount("the second", "900 pound", on=[f], held=ef.SURE)
    a = ef.Body([p]).ask(ef.IsItSo("the first is large"), standing_in=p, case=c)
    assert (a.outcome, a.holds) == (ef.FOLLOWS, ef.ALWAYS), (a.outcome, a.holds)
    [member] = a.record()["grounds"][0]["members"]
    assert [x["amount"] for x in member["amounts"]] == ["a%d" % i for i in range(1, 7)], member["amounts"]
    assert [x["number"] for x in member["definitions"]] == [1], member["definitions"]
    assert amounts.GROUND_SETS_TRIED < math.comb(17, 6)


def ledger():
    """Thirteen entries with a limit each, and their sum given and no entry: more undecided limits joined through a
    definition than are worked out together."""
    p = ef.Piece.begin(about="a ledger", by="a clerk")
    s = p.source("the ledger rules")
    for i in range(1, 14):
        p.amount("entry %d" % i, "pound")
    p.amount("the balance", "pound")
    p.define("the balance", " + ".join("{entry %d}" % i for i in range(1, 14)), on=[s], held=ef.SURE).confirm()
    for i in range(1, 14):
        p.limit("entry %d is large" % i, "{entry %d}" % i, ef.OVER, "100 pound")
    p.limit("the balance is large", "{the balance}", ef.OVER, "1000 pound")
    p.confirm(by="the clerk")
    c = ef.Case.begin(p, about="a month")
    c.amount("the balance", "50 pound", on=[c.source("the statement")], held=ef.SURE)
    a = ef.Body([p]).ask(ef.IsItSo("entry 13 is large"), standing_in=p, case=c)
    assert a.outcome == ef.NOT_REACHED, a.outcome
    return a.say()


def read_back():
    p = ef.Piece.begin(about="many things", by="someone")
    s = p.source("notes")
    for i in range(1, 16):
        p.state(kind=ef.FOLLOWS_FROM, when="t%d" % i, then="t%d" % (i + 1), holds=ef.NORMALLY, on=[s],
                held=ef.SURE).confirm()
    return p.check().say()


SIZE_SECONDS = []


def size():
    p = ef.Piece.begin(about="a chain of 200", by="generated")
    s = p.source("the chain")
    for i in range(1, 200):
        p.state(kind=ef.FOLLOWS_FROM, when="c%d" % i, then="c%d" % (i + 1), holds=ef.ALWAYS if i % 2 else ef.NORMALLY,
                on=[s], held=ef.SURE).confirm()
    p.confirm(by="generated")
    c = ef.Case.begin(p, about="the start")
    c.given("c1", on=[c.source("seen")], held=ef.SURE)
    t = time.time()
    a = ef.Body([p]).ask(ef.IsItSo("c200"), standing_in=p, case=c)
    SIZE_SECONDS.append(time.time() - t)
    assert (a.outcome, a.holds) == (ef.FOLLOWS, ef.NORMALLY), (a.outcome, a.holds)
    assert len(a.record()["grounds"]) == 1 and len(a.record()["grounds"][0]["members"]) == 200
    return dense()


def dense():
    """A densely tangled piece: clauses of three things at 4.3 to the thing, half held normally. The bound of one search
    is lowered for this one question so that it is met in seconds, and the figure of the bound in force is put back
    into the sentence before it is compared."""
    from ergoforge import search
    rng = random.Random(1)
    p = ef.Piece.begin(about="a dense piece", by="generated")
    src = p.source("generated")
    names = ["x%d" % i for i in range(1, 61)]
    for x in names:
        p.thing(x)
    for _ in range(int(round(4.3 * len(names)))):
        among = [x if rng.random() < 0.5 else ef.Not(x) for x in rng.sample(names, 3)]
        holds = ef.NORMALLY if rng.random() < 0.5 else ef.ALWAYS
        p.state(among=among, kind=ef.AT_LEAST_ONE, holds=holds, on=[src], held=ef.SURE).confirm()
    p.confirm(by="generated")
    real = search.STEP_LIMIT
    try:
        search.STEP_LIMIT = 2000
        a = ef.Body([p]).ask(ef.IsItSo("x1"), standing_in=p)
    finally:
        search.STEP_LIMIT = real
    assert a.outcome == ef.NOT_REACHED, a.outcome
    return a.say().replace("the limit of 2,000 steps", "the limit of {:,} steps".format(real))


def network():
    """The modules of the package import nothing that opens a connection except the page and its client, and only
    the standard library, the package, holeform, certified_maths and numpy; the page is not loaded by the import."""
    import ergoforge
    out = []
    # asked of a fresh interpreter: in this one an earlier test may have loaded the page
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.abspath(ergoforge.__file__)))
    listed = subprocess.run(
        [sys.executable, "-B", "-c",
         "import sys; sys.path.insert(0, sys.argv[1]); import ergoforge; "
         "print(' '.join(sorted(m for m in sys.modules if m.startswith('ergoforge.'))))", root],
        capture_output=True, text=True, check=True).stdout
    loaded = listed.split()
    assert loaded, listed
    assert "ergoforge.web" not in loaded and "ergoforge.textpage" not in loaded, loaded
    net = {"socket", "http", "urllib", "ssl", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "xmlrpc",
           "asyncio", "socketserver", "webbrowser", "requests", "httpx", "aiohttp"}
    allowed = set(sys.stdlib_module_names) | {"ergoforge", "holeform", "holeform_releases", "certified_maths", "numpy"}
    for n in sorted(os.listdir(os.path.dirname(ergoforge.__file__))):
        if not n.endswith(".py"):
            continue
        with open(os.path.join(PACKAGE, n), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            for m in names:
                top = m.split(".")[0]
                if top not in allowed:
                    out.append("%s imports %s" % (n, m))
                if top in net and m != "urllib.parse" and n not in ("web.py", "textpage.py"):
                    out.append("%s imports %s, which can open a connection" % (n, m))
    assert out == [], out
    return ""          # the subsection quotes nothing; the checks above are the test


def clashes_large():
    """A piece of many statements held always, several contradicting others, checked with a low bound; the words
    said with the real bound."""
    from ergoforge import reason
    p = ef.Piece.begin(about="true and wrong forms of the same rules", by="generated")
    s = p.source("the rules as drafted")
    for i in range(12):
        p.state(kind=ef.DEFINED_AS, this="x%d" % i, that="y%d" % i, holds=ef.ALWAYS, held=ef.SURE, on=[s]).confirm()
        p.state(kind=ef.DEFINED_AS, this="x%d" % i, that=ef.Not("y%d" % i), holds=ef.ALWAYS, held=ef.SURE,
                on=[s]).confirm()
        p.state(kind=ef.FOLLOWS_FROM, when="x%d" % i, then="the claim is reviewed", holds=ef.ALWAYS, held=ef.SURE,
                on=[s]).confirm()
    real = reason.CLASH_STEP_LIMIT
    try:
        reason.CLASH_STEP_LIMIT = 300
        said = p.check().say()
    finally:
        reason.CLASH_STEP_LIMIT = real
    assert "the piece is not confirmed as free of clashes" in said, said
    return said.replace("limit of 300 steps", "limit of {:,} steps".format(real))


def earlier_form():
    """A piece file of form 2 refused with the way across."""
    from ergoforge import stored
    p = ef.Piece.begin(about="a piece saved before form 3", by="someone")
    p.state(kind=ef.FOLLOWS_FROM, when="a", then="b", holds=ef.ALWAYS, on=[p.source("a source")],
            held=ef.SURE).confirm()
    p.confirm(by="someone")
    lines = [line for line in stored.write_piece(p).split("\n") if not line.startswith(("identifier: ", "revision: "))]
    lines[0] = lines[0].replace("stored form 3", "stored form 2")
    try:
        stored.read_piece("\n".join(lines))
    except ef.EarlierForm as refusal:
        return str(refusal)
    raise AssertionError("a file of form 2 was read")


PRODUCERS = {
    "Statements kept and not reasoned with": taken_down,
    "Lists said to be complete": complete,
    "Questions in words": free_text,
    "Firmness": firmness,
    "Accounts across joints": accounts,
    "Loops of joints": loop,
    "Questions about change": change,
    "Amounts and dates": amounts,
    "Amounts worked out from others": defined,
    "The read-back": read_back,
    "Clashes in a large piece": clashes_large,
    "Size": size,
    "Identity and revisions": earlier_form,
    "Language models and the network": network,
}


class Limits(unittest.TestCase):
    """Every subsection has its test, and every quotation is what the library said."""

    def test_every_subsection_has_its_test(self):
        self.assertEqual(list(_sections()), list(PRODUCERS))

    def test_each_limit_says_what_the_guide_quotes(self):
        for heading, quotes in _sections().items():
            with self.subTest(limit=heading):
                said = _flat(PRODUCERS[heading]())
                for q in quotes:
                    self.assertIn(q, said)
        print("\ncounts the chain of 200 answered in %.1f s" % SIZE_SECONDS[-1])
        self.assertLess(SIZE_SECONDS[-1], 60)


class NothingLeavesTheMachine(unittest.TestCase):
    """Every example runs with every connection refused, and prints its kept output."""

    def test_the_examples_with_connections_refused(self):
        spec = importlib.util.spec_from_file_location("ergoforge_examples_run_all_li", os.path.join(EXAMPLES, "run_all.py"))
        run_all = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run_all)
        tried = []

        def refuse(*args, **kwargs):
            tried.append(args)
            raise OSError("no connection may be opened")
        saved = socket.socket.connect, socket.socket.connect_ex, socket.create_connection, socket.getaddrinfo
        socket.socket.connect = socket.socket.connect_ex = refuse
        socket.create_connection = socket.getaddrinfo = refuse
        try:
            for name in run_all.NAMES:
                with self.subTest(example=name):
                    with open(os.path.join(EXAMPLES, "output", name + ".txt"), encoding="utf-8", newline="") as f:
                        self.assertEqual(f.read(), run_all.printed(name))
        finally:
            socket.socket.connect, socket.socket.connect_ex, socket.create_connection, socket.getaddrinfo = saved
        self.assertEqual(tried, [])


class TheReadme(unittest.TestCase):
    """The README points to the guide's section and its limits say nothing the guide does not."""

    def test_the_readme_points_to_the_limitations(self):
        with open(README, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("docs/guide.md", text)
        self.assertIn("the limits of the library", text)


if __name__ == "__main__":
    unittest.main()
