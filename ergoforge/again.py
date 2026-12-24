# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Asking a recorded question again, from the pieces as they are stored.

When a question is asked on the page, `what_was_asked` notes in the session record what the question was put to:
every piece of the session in order, with the stored file of each confirmed piece and a digest of its stored form,
and the same for the joints and cases. `ask_again` reads those files back, checks that each is still stored as it
stood when the question was asked, puts the same question, and gives the answer's text. Nothing here writes a file.
"""
import hashlib
import os

from . import stored
from .model import Piece, Case, Joint, Lit
from .questions import Body, IsItSo, CouldItBe, Why, WhatWouldSettle, WhatIf, WhatCouldAccountFor


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _stored_names(studio):
    """The stored file of each piece of the session: its own on confirmation, or the one it was opened from."""
    opened = {}
    for e in studio.session.events():
        if e.get("event") == "piece opened":
            opened[e["piece"]] = e["file"]
    return opened


def what_was_asked(studio, pid, form, across, case=None):
    """What a question asked on the page was put to, for the session record. Handles here are never shown."""
    opened = _stored_names(studio)
    pieces = []
    for k, p in studio.pieces.items():
        entry = {"piece": k, "about": p.about, "by": p.by}
        if p.confirmed:
            entry["file"] = opened.get(k, k + ".piece")
            entry["form"] = digest(stored.write_piece(p))
        pieces.append(entry)
    joints = []
    jopened = {e["joint"]: e["file"] for e in studio.session.events() if e.get("event") == "joint opened"}
    for jid, j in studio.joints.items():
        if j.confirmed:
            joints.append({"joint": jid, "a": studio.label(j.piece_a), "b": studio.label(j.piece_b),
                           "file": jopened.get(jid, jid + ".joint"), "form": digest(stored.write_joint(j))})
    mine = case if case is not None else studio.cases.get(pid)      # the case chosen
    used = [(k, mine if k == pid else c) for k, c in studio.cases.items()] if across else []
    if mine is not None and not any(k == pid for k, _ in used):
        used.append((pid, mine))
    cases = []
    for k, c in used:
        base = opened[k][:-len(".piece")] if k in opened else k
        n = studio.case_number(k, c) if hasattr(studio, "case_number") else 1
        fname = base + ".case" if (n or 1) == 1 else "%s.%d.case" % (base, n)
        cases.append({"piece": k, "file": fname, "form": digest(stored.write_case(c))})
    return {"form": form.get("form", "isitso"), "piece": pid, "target": form.get("target"),
            "target_not": form.get("target_not") == "1", "change": form.get("change") or None,
            "change_not": form.get("change_not") == "1", "across": bool(across),
            "pieces": pieces, "joints": joints, "cases": cases}


class NotAskedAgain(Exception):
    """The question cannot be asked again; the message says why, in a sentence."""


def _lit(value, neg):
    pid, rest = value.split(":", 1)
    if "=" in rest:
        h, v = rest.split("=", 1)
        return pid, Lit(h, v, not neg)
    return pid, Lit(rest, True, not neg)


def _question(rec, pieces):
    f = rec["form"]
    tpid, lit = _lit(rec["target"], rec["target_not"])
    pieces[tpid].thing_of(lit.h)
    if f == "isitso":
        return IsItSo(lit)
    if f == "could":
        return CouldItBe(lit)
    if f in ("why", "whynot"):
        return Why(lit, so=(f == "why"))
    if f == "settle":
        return WhatWouldSettle(lit)
    if f == "account":
        return WhatCouldAccountFor(lit)
    if f == "whatif":
        _, ch = _lit(rec["change"], rec["change_not"])
        return WhatIf(ch, about=lit)
    raise NotAskedAgain("the sheet does not know how to ask a question of this form again")


def _read(path, what, reader):
    if not os.path.exists(path):
        raise NotAskedAgain("%s is not stored" % what)
    try:
        return reader(path)
    except Exception:
        raise NotAskedAgain("%s is stored, but can no longer be read" % what)


def ask_again(rec, pieces_folder):
    """The text of the answer the recorded question gets now, from the stored pieces. Raises NotAskedAgain."""
    if not rec or not pieces_folder:
        raise NotAskedAgain("the record does not say what the question was put to")
    pieces, order = {}, []
    for e in rec["pieces"]:
        if "file" in e:
            what = 'the piece about "%s"' % e["about"]
            p = _read(os.path.join(pieces_folder, e["file"]), what, Piece.read)
            if digest(stored.write_piece(p)) != e["form"]:
                raise NotAskedAgain("%s is stored, but not as it stood when the question was asked" % what)
        else:
            # A piece not confirmed is never consulted; only what it is about appears in an answer.
            p = Piece(e["about"], e["by"])
        pieces[e["piece"]] = p
        order.append(p)
    joints = []
    for e in rec["joints"]:
        what = "the joint between the pieces about \"%s\" and \"%s\"" % (pieces[e["a"]].about, pieces[e["b"]].about)
        j = _read(os.path.join(pieces_folder, e["file"]), what,
                  lambda path: Joint.read(path, pieces[e["a"]], pieces[e["b"]]))
        if digest(stored.write_joint(j)) != e["form"]:
            raise NotAskedAgain("%s is stored, but not as it stood when the question was asked" % what)
        joints.append(j)
    cases = []
    confirmed = {e["piece"] for e in rec["pieces"] if "file" in e}
    for e in rec["cases"]:
        if e["piece"] not in confirmed:
            continue
        what = 'the case of the piece about "%s"' % pieces[e["piece"]].about
        c = _read(os.path.join(pieces_folder, e["file"]), what, lambda path: Case.read(path, pieces[e["piece"]]))
        if digest(stored.write_case(c)) != e["form"]:
            raise NotAskedAgain("%s is stored, but not as it stood when the question was asked" % what)
        cases.append(c)
    q = _question(rec, pieces)
    a = Body(order, joints).ask(q, standing_in=pieces[rec["piece"]], case=cases or None, across=rec["across"])
    return a.say()
