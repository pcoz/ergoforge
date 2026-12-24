# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Checks that make a rule lost in a rewrite show itself.

A coding model that rewrites a function can drop a branch, and the function still runs. This file holds three
deposit rules as statements, five small checks, and a demonstration of each loss the checks are for.

    python elision.py

Replace `build`, `THINGS` and `ASKED_ABOUT` with your own. The checks do not depend on what the rules say.
"""
import itertools

import ergoforge as ef

ASKED_ABOUT = "a deduction can be supported"
WORN = "the carpet is worn after a long tenancy"
OLD = "the carpet was near the end of its life"
BURNT = "there are burn marks on the carpet"
FAIR = "the wear is fair wear and tear"
THINGS = (WORN, OLD, BURNT)          # what a check-out report can say of a flat


def build(leave_out=()):
    """The confirmed piece. `leave_out` names parts to leave out, as a faulty rewrite would:
    "the burn marks rule", "the exception" (inside the first rule) and "the crossing statement"."""
    rules = ef.Piece.begin(about="deposits", by="a property manager")
    guide = rules.source("the firm's inventory guide")
    exception = {} if "the exception" in leave_out else dict(except_when=OLD, if_unknown=ef.TAKE_AS_NOT)
    rules.state(kind=ef.FOLLOWS_FROM, when=WORN, then=FAIR, holds=ef.NORMALLY, on=[guide], held=ef.SURE,
                **exception).confirm()
    rules.state(kind=ef.FOLLOWS_FROM, when=FAIR, then=ef.Not(ASKED_ABOUT), holds=ef.ALWAYS, on=[guide],
                held=ef.SURE).confirm()
    if "the burn marks rule" not in leave_out:
        rules.state(kind=ef.FOLLOWS_FROM, when=BURNT, then=ASKED_ABOUT, holds=ef.ALWAYS, on=[guide],
                    held=ef.SURE).confirm()
    if "the crossing statement" not in leave_out:
        # The exception of the first rule, stated a second time in the opposite sense and as a statement of its own.
        rules.state(kind=ef.FOLLOWS_FROM, when=OLD, then=ef.Not(FAIR), holds=ef.ALWAYS, on=[guide],
                    held=ef.SURE).confirm()
    rules.confirm(by="the property manager")
    return rules


def flat(rules, about, **facts):
    """A case. `facts` maps "worn", "old" and "burnt" to True or False; a thing left out is not known."""
    case = ef.Case.begin(rules, about=about)
    report = case.source("the check-out report")
    for name, phrase in (("worn", WORN), ("old", OLD), ("burnt", BURNT)):
        if name in facts:
            case.given(phrase if facts[name] else ef.Not(phrase), on=[report], held=ef.SURE)
    return case


def ask(rules, case, phrase=ASKED_ABOUT):
    return ef.Body([rules]).ask(ef.IsItSo(phrase), standing_in=rules, case=case)


# ------------------------------------------------------------------------------------------------ the five checks
def route(answer):
    """Check 1: act on an answer with no default. An outcome this program has no rule for raises."""
    if answer.outcome == ef.FOLLOWS:
        return "deduct"
    if answer.outcome == ef.DENIAL_FOLLOWS:
        return "return the deposit"
    if answer.outcome == ef.OPEN:
        return "ask for: " + "; ".join(fact["value"] for fact in answer.record()["open"]["in this case"])
    raise RuntimeError("no rule for the outcome " + str(answer.outcome))


def statements_changed(before, after):
    """Check 2: the statements lost and the statements added between two pieces, as sentences a person can read."""
    was = [statement.say() for statement in before.statements]
    now = [statement.say() for statement in after.statements]
    return [s for s in was if s not in now], [s for s in now if s not in was]


def keep(rules, cases):
    """Check 3, first half: for each case the outcome, how it holds, what it rests on and what it took for granted."""
    kept = {}
    for name, case in cases.items():
        record = ask(rules, case).record()
        kept[name] = {"outcome": record["outcome"], "holds": record["holds"],
                      "rests on": sorted(member["text"] for line in record["grounds"] or [] for member in line["members"]),
                      "taken as not so": sorted(taken["exception"] for taken in record["presumed"] or [])}
    return kept


def kept_changed(kept, rules, cases):
    """Check 3, second half: the cases whose kept answer differs now, each with what differs."""
    now = keep(rules, cases)
    return {name: {part: (kept[name][part], now[name][part]) for part in kept[name] if kept[name][part] != now[name][part]}
            for name in kept if kept[name] != now[name]}


def not_covered(case):
    """Check 4: the facts of a case that no statement of the piece speaks of."""
    return case.not_covered()


def against_function(function, rules):
    """Check 5: every combination of what a report can say, with the function's result beside the piece's answer.
    Returns the combinations on which the two differ, each with what the piece's answer rests on."""
    differ = []
    for values in itertools.product((True, False), repeat=len(THINGS)):
        said = dict(zip(("worn", "old", "burnt"), values))
        answer = ask(rules, flat(rules, "a flat", **said))
        expected = {ef.FOLLOWS: True, ef.DENIAL_FOLLOWS: False}.get(answer.outcome)
        got = function(**said)
        if expected is None or got != expected:
            record = answer.record()
            differ.append({"report": said, "the function": got, "the statements": answer.outcome,
                           "rest on": [member["text"] for line in record["grounds"] or [] for member in line["members"]]})
    return differ


# ----------------------------------------------------------------------------------- the same rules in classical code
def decide(worn, old, burnt):
    if burnt:
        return True
    elif worn and not old:
        return False
    else:
        return False


def decide_after_a_rewrite(worn, old, burnt):
    """The branch for burn marks was lost. The function still runs."""
    if worn and not old:
        return False
    else:
        return False


def main():
    rules = build()

    print("1. A rule is lost: flat 7 has burn marks and no long-tenancy wear")
    print("   the function, whole:        ", decide(worn=False, old=False, burnt=True))
    print("   the function, branch lost:  ", decide_after_a_rewrite(worn=False, old=False, burnt=True))
    shorter = build(leave_out=["the burn marks rule"])
    whole_answer = ask(rules, flat(rules, "flat 7", worn=False, burnt=True))
    short_case = flat(shorter, "flat 7", worn=False, burnt=True)
    short_answer = ask(shorter, short_case)
    print("   the statements, whole:      ", whole_answer.outcome, "->", route(whole_answer))
    print("   the statements, one lost:   ", short_answer.outcome, "->", route(short_answer))
    print("   facts no statement covers:  ", not_covered(short_case))

    print("\n2. An exception is lost: flat 5 has a carpet worn after a long tenancy and near the end of its life")
    print("   Is the wear fair wear and tear?")
    for label, left in (("both forms of the exception kept", []),
                        ("the exception lost from its rule", ["the exception"]),
                        ("the crossing statement lost", ["the crossing statement"]),
                        ("both lost", ["the exception", "the crossing statement"])):
        piece = build(leave_out=left)
        case = flat(piece, "flat 5", worn=True, old=True)
        answer = ask(piece, case, FAIR)
        print("   %-34s %-15s %-9s not covered: %s" % (label + ":", answer.outcome, answer.holds, not_covered(case)))

    print("\n3. What an edit changed, read as sentences")
    lost, added = statements_changed(rules, shorter)
    for sentence in lost:
        print("   lost: ", sentence)
    for sentence in added:
        print("   added:", sentence)

    print("\n4. Kept answers, checked after an edit that lost the exception in both its forms")
    cases = {"flat 3": dict(worn=True), "flat 5": dict(worn=True, old=True), "flat 7": dict(worn=False, burnt=True)}
    kept = keep(rules, {name: flat(rules, name, **facts) for name, facts in cases.items()})
    edited = build(leave_out=["the exception", "the crossing statement"])
    for name, parts in kept_changed(kept, edited, {n: flat(edited, n, **f) for n, f in cases.items()}).items():
        for part, (before, after) in parts.items():
            if part == "rests on":
                for sentence in before:
                    if sentence not in after:
                        print("   %s no longer rests on: %s" % (name, sentence))
                for sentence in after:
                    if sentence not in before:
                        print("   %s now rests on:       %s" % (name, sentence))
            else:
                print("   %s, %s: %s -> %s" % (name, part, before, after))

    print("\n5. The function checked against the statements, on every report there can be")
    for label, function in (("whole", decide), ("after the rewrite", decide_after_a_rewrite)):
        differ = against_function(function, rules)
        print("   the function, %s: differs on %d of %d reports" % (label, len(differ), 2 ** len(THINGS)))
        for d in differ:
            said = ", ".join(k if v else "not " + k for k, v in d["report"].items())
            print("      %-30s function: %-5s statements: %s" % (said + ";", d["the function"], d["the statements"]))
        if differ:
            print("      the statements' answer rests on:", sorted({t for d in differ for t in d["rest on"]}))


if __name__ == "__main__":
    main()
