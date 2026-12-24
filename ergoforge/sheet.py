# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The experiment sheet: four measures, kept apart, from a session's record alone.

Each figure carries the numbers of the session events it was counted from. No figure is made from two measures.
Where the practitioner's review or the questioner's own answers are absent, the sheet says "not done" and gives no
figure for them. Producing the sheet writes no file and opens no connection; the list of things not taken in is
written only when asked (`write_not_taken_in`).
"""
import json
import os

from . import terms as T
from .again import ask_again, NotAskedAgain

COVERAGE, FIDELITY, REASONING, PRACTICE = "coverage", "fidelity", "reasoning", "practice"

OUTCOME_PLAIN = [
    (T.FOLLOWS, "it follows"),
    (T.DENIAL_FOLLOWS, "its denial follows"),
    (T.OPEN, "it is left open"),
    (T.NOT_LICENSED, "the piece does not license an answer"),
    (T.NOT_REACHED, "it was not reached"),
    (T.PIECE_WANTING, "the piece is wanting"),
    (T.CONTRADICTION, "the pieces clash"),
    (T.ACCOUNTS, "accounts were given"),
]
_PLAIN = dict(OUTCOME_PLAIN)

# The questioner's own answer, as the page offers it: a choice among outcomes, which can be set against the machine's.
OWN_CHOICES = [
    (T.FOLLOWS, "Yes: it follows"),
    (T.DENIAL_FOLLOWS, "No: its denial follows"),
    (T.OPEN, "It is open: the piece does not settle it"),
    (T.NOT_LICENSED, "The piece does not license an answer to this question"),
]


def outcome_plain(oc):
    if oc in _PLAIN:
        return _PLAIN[oc]
    return str(oc).lower().replace("_", " ")


def read_record(path):
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def events_text(ns):
    ns = sorted(set(ns))
    if not ns:
        return "Counted from no event."
    if len(ns) == 1:
        return "Counted from event %d." % ns[0]
    return "Counted from events %s and %d." % (", ".join(str(n) for n in ns[:-1]), ns[-1])


def _count(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


def _percent(a, b):
    return (200 * a + b) // (2 * b)


class Sheet:
    """The figures of one session. `figures[key]` is (value, sorted event numbers); `not_done` names what was not done."""

    def __init__(self, events, path=None, ask_again_too=True):
        self.events = sorted(events, key=lambda e: e["n"])
        self.path = path
        self.figures = {}
        self.not_done = []
        self.lines = {COVERAGE: [], FIDELITY: [], REASONING: [], PRACTICE: []}
        self._pieces()
        self._coverage()
        self._fidelity()
        self._reasoning(ask_again_too)
        self._practice()

    # ------------------------------------------------------------ reading the record
    def _pieces(self):
        self.about = {}
        self.opened = []
        self.stmts = {}            # (pid, number) -> what the record says of it
        self.none_uses = []
        self.not_understood = []   # (pid, n, text, event)
        self.complete = []         # (pid, text, event)
        self.confirmed_pieces = {}  # pid -> (event n, [statement numbers])
        self.folder = None
        for e in self.events:
            kind, n = e.get("event"), e["n"]
            pid = e.get("piece")
            if kind == "session begun" and self.folder is None:
                self.folder = e.get("folder")
            elif kind == "about the knowledge":
                self.about[pid] = e.get("about")
                for t in e.get("complete") or []:
                    self.complete.append((pid, t, n))
            elif kind == "piece opened":
                self.opened.append((pid, e.get("file"), n))
            elif kind == "statement taken down":
                self.stmts[(pid, e["number"])] = {
                    "taken": n, "first_kind": e["statement"]["kind"], "kind": e["statement"]["kind"],
                    "kind_changes": [], "text": e.get("text", ""), "corrections": [], "not_quite": [],
                    "confirmed": None, "history": [], "removed": None}
            elif kind == "statement removed" and (pid, e.get("number")) in self.stmts:
                self.stmts[(pid, e["number"])]["removed"] = n
            elif kind == "correction" and (pid, e.get("number")) in self.stmts:
                s = self.stmts[(pid, e["number"])]
                if s["confirmed"] is not None:                          # confirmed, then changed
                    s["history"].append(s["confirmed"])
                s["corrections"].append(n)
                s["history"].append(n)
                if e["after"]["kind"] != s["kind"]:
                    s["kind_changes"].append(n)
                s["kind"] = e["after"]["kind"]
                s["text"] = e.get("text", s["text"])
                s["confirmed"] = None
            elif kind == "not quite" and (pid, e.get("number")) in self.stmts:
                s = self.stmts[(pid, e["number"])]
                s["not_quite"].append(n)
                s["history"].append(n)
            elif kind == "statement confirmed" and (pid, e.get("number")) in self.stmts:
                s = self.stmts[(pid, e["number"])]
                if s["confirmed"] is None:
                    s["confirmed"] = n
            elif kind == "none of these":
                self.none_uses.append(n)
            elif kind == "not understood taken down":
                self.not_understood.append((pid, e.get("number"), e.get("text", ""), n))
            elif kind == "piece confirmed":
                rec = e.get("piece_record") or {}
                self.confirmed_pieces[pid] = (n, [s["number"] for s in rec.get("statements", [])])
                if pid not in self.about and rec.get("about") is not None:
                    self.about[pid] = rec["about"]
        if self.folder:
            self.pieces_folder = os.path.join(os.path.dirname(self.folder), "pieces")
        else:
            self.pieces_folder = None

    def _piece_name(self, pid):
        if pid in self.about:
            return 'the piece about "%s"' % self.about[pid]
        return "a piece opened from storage"

    def _fig(self, measure, key, value, evs, sentence):
        evs = sorted(set(evs))
        self.figures[key] = (value, evs)
        self.lines[measure].append("%s %s" % (sentence, events_text(evs)))

    # ------------------------------------------------------------ coverage
    def _coverage(self):
        reasoned, not_reasoned = [], []
        for key in sorted(self.stmts):
            s = self.stmts[key]
            if s["removed"] is not None:
                continue
            evs = [s["taken"]] + s["kind_changes"]
            (reasoned if s["kind"] in T.REASONED else not_reasoned).extend([(key, evs)])
        r_ev = [n for _, evs in reasoned for n in evs]
        nr_ev = [n for _, evs in not_reasoned for n in evs]
        self._fig(COVERAGE, "coverage.reasoned", len(reasoned), r_ev,
                  "Statements taken in and reasoned with: %d." % len(reasoned))
        self._fig(COVERAGE, "coverage.not reasoned", len(not_reasoned), nr_ev,
                  "Statements taken down and not reasoned with: %d." % len(not_reasoned))
        self._fig(COVERAGE, "coverage.none of these", len(self.none_uses), self.none_uses,
                  'Uses of "none of these says what I mean": %d.' % len(self.none_uses))
        whole = len(reasoned) + len(not_reasoned) + len(self.none_uses)
        if whole:
            self._fig(COVERAGE, "coverage.share", (len(reasoned), whole), r_ev + nr_ev + self.none_uses,
                      "The statements taken in and reasoned with are %d of these %d together, or %d per cent."
                      % (len(reasoned), whole, _percent(len(reasoned), whole)))
        else:
            self.lines[COVERAGE].append("There is no share to give: no statement was taken down and "
                                        '"none of these says what I mean" was not used.')
        self._fig(COVERAGE, "coverage.complete", len(self.complete), [n for _, _, n in self.complete],
                  'Things said to be complete ("if it is not listed, it is not so"), kept and not reasoned with: %d. '
                  "They are not part of the share above." % len(self.complete))

    # ------------------------------------------------------------ fidelity
    def _fidelity(self):
        first, revised, unconfirmed, removed = [], [], [], []
        for key in sorted(self.stmts):
            s = self.stmts[key]
            if s["removed"] is not None:
                removed.append(s)
            elif s["confirmed"] is None:
                unconfirmed.append(s)
            elif s["corrections"]:
                revised.append(s)
            else:
                first.append(s)
        self._fig(FIDELITY, "fidelity.first", len(first), [s["confirmed"] for s in first],
                  "Statements confirmed as first read back: %d." % len(first))
        nrev = sum(len(s["corrections"]) for s in revised)
        self._fig(FIDELITY, "fidelity.revised", (len(revised), nrev),
                  [n for s in revised for n in s["history"] + [s["confirmed"]]],
                  "Statements revised before being confirmed: %d, with %s in all."
                  % (len(revised), _count(nrev, "revision", "revisions")))
        self._fig(FIDELITY, "fidelity.not confirmed", len(unconfirmed), [n for s in unconfirmed for n in [s["taken"]] + s["history"]],
                  "Statements taken down and never confirmed: %d." % len(unconfirmed))
        if removed:                                                     # only where there was one
            self._fig(FIDELITY, "fidelity.removed", len(removed),
                      [n for s in removed for n in [s["taken"]] + s["history"] +
                       ([s["confirmed"]] if s["confirmed"] is not None else []) + [s["removed"]]],
                      "Statements taken down and then removed by the practitioner: %d. They are counted in no other "
                      "figure." % len(removed))
        reviews = {}
        for e in self.events:
            if e.get("event") == "statement reviewed":
                reviews[(e.get("piece"), e.get("number"))] = e
        if not reviews:
            self.not_done.append("fidelity.review")
            self.lines[FIDELITY].append("The practitioner's review of the finished piece, statement by statement: "
                                        "not done. There is no figure for it.")
            return
        meant = [reviews[k] for k in sorted(reviews) if reviews[k].get("meant")]
        not_meant = [reviews[k] for k in sorted(reviews) if not reviews[k].get("meant")]
        self.lines[FIDELITY].append("The practitioner's review of the finished piece, statement by statement:")
        self._fig(FIDELITY, "fidelity.review meant", len(meant), [e["n"] for e in meant],
                  "  Statements reviewed as what the practitioner meant: %d." % len(meant))
        self._fig(FIDELITY, "fidelity.review not quite", len(not_meant), [e["n"] for e in not_meant],
                  "  Statements reviewed as not quite what the practitioner meant: %d." % len(not_meant))
        for e in not_meant:
            words = (e.get("words") or "").strip()
            self.lines[FIDELITY].append(
                "    Statement %d of %s, event %d: %s" % (
                    e["number"], self._piece_name(e.get("piece")), e["n"],
                    'in the practitioner\'s words, "%s".' % words if words else "the practitioner gave no words."))
        left, left_ev = 0, []
        for pid in sorted(self.confirmed_pieces):
            n, numbers = self.confirmed_pieces[pid]
            missing = [x for x in numbers if (pid, x) not in reviews]
            if missing:
                left += len(missing)
                left_ev.append(n)
        self._fig(FIDELITY, "fidelity.review left", left, left_ev,
                  "  Statements of the pieces confirmed in this session that were not reviewed: %d." % left)

    # ------------------------------------------------------------ reasoning
    def _reasoning(self, ask_again_too):
        asked = [e for e in self.events if e.get("event") == "question asked"]
        self._fig(REASONING, "reasoning.asked", len(asked), [e["n"] for e in asked],
                  "Questions asked: %d." % len(asked))
        by = {}
        for e in asked:
            by.setdefault(e["answer"]["outcome"], []).append(e["n"])
        known = [oc for oc, _ in OUTCOME_PLAIN]
        order = [oc for oc in known if oc in by] + sorted(oc for oc in by if oc not in known)
        if order:
            self.lines[REASONING].append("Answers by outcome:")
        for oc in order:
            self._fig(REASONING, "reasoning.outcome %s" % oc, len(by[oc]), by[oc],
                      "  %s: %d." % (outcome_plain(oc)[0].upper() + outcome_plain(oc)[1:], len(by[oc])))
        ref = by.get(T.NOT_LICENSED, [])
        self._fig(REASONING, "reasoning.refusals", len(ref), ref,
                  "Refusals, where the piece does not license an answer: %d." % len(ref))
        if not ask_again_too:
            return
        same, different, not_again = [], [], []
        for e in asked:
            try:
                text = ask_again(e.get("again"), self.pieces_folder)
            except NotAskedAgain as x:
                not_again.append((e["n"], str(x)))
                continue
            (same if text == e["answer"]["sentences"] else different).append(e["n"])
        if not asked:
            self.lines[REASONING].append("No question was asked, so none was asked again.")
            return
        self.lines[REASONING].append("Each question asked again, from the pieces as they are stored now:")
        self._fig(REASONING, "reasoning.again same", len(same), same,
                  "  Answers that came out byte for byte the same: %d of %d." % (len(same), len(asked)))
        self._fig(REASONING, "reasoning.again different", len(different), different,
                  "  Answers that came out different: %d." % len(different))
        self._fig(REASONING, "reasoning.again not asked", len(not_again), [n for n, _ in not_again],
                  "  Questions that could not be asked again: %d." % len(not_again))
        for n, why in not_again:
            self.lines[REASONING].append("    The question of event %d was not asked again, because %s." % (n, why))

    # ------------------------------------------------------------ practice
    def _practice(self):
        own = {e["n"]: e for e in self.events if e.get("event") == "questioner's own answer"}
        if not own:
            self.not_done.append("practice")
            self.lines[PRACTICE].append("The questioner's own answers, written before the machine's was shown: not done. "
                                        "There is no figure for it.")
            return
        asked = [e for e in self.events if e.get("event") == "question asked"]
        agree, differ, words_only, unwritten, rows = [], [], [], [], []
        for e in asked:
            o = own.get(e.get("own_answer"))
            if o is None:
                unwritten.append([e["n"]])
                continue
            pair = [o["n"], e["n"]]
            oc = e["answer"]["outcome"]
            choice = o.get("choice")
            words = (o.get("words") or "").strip()
            if choice:
                (agree if choice == oc else differ).append(pair)
                verdict = "they agree" if choice == oc else "they differ"
                said = 'the questioner answered "%s"' % outcome_plain(choice)
            else:
                words_only.append(pair)
                verdict = "the questioner's words alone cannot be set against the machine's"
                said = "the questioner chose no answer"
            if words:
                said += ', in their words "%s"' % words
            rows.append('  Event %d, "%s": %s; the machine\'s answer is that %s; %s.' % (
                e["n"], e["answer"].get("question", ""), said, outcome_plain(oc), verdict))
        flat = lambda xs: [n for x in xs for n in x]   # noqa: E731
        self._fig(PRACTICE, "practice.agree", len(agree), flat(agree),
                  "Questions where the questioner's own answer agrees with the machine's: %d." % len(agree))
        self._fig(PRACTICE, "practice.differ", len(differ), flat(differ),
                  "Questions where the questioner's own answer differs from the machine's: %d." % len(differ))
        self._fig(PRACTICE, "practice.words only", len(words_only), flat(words_only),
                  "Questions where the questioner wrote words but chose no answer, so that nothing can be set "
                  "against the machine's: %d." % len(words_only))
        self._fig(PRACTICE, "practice.not written", len(unwritten), flat(unwritten),
                  "Questions where the questioner wrote no answer of their own: %d." % len(unwritten))
        pending = sorted(set(own) - {e.get("own_answer") for e in asked})
        if pending:
            self.lines[PRACTICE].append("Answers the questioner wrote for which no answer of the machine's was recorded: "
                                        "%d. %s" % (len(pending), events_text(pending)))
        if rows:
            self.lines[PRACTICE].append("Question by question:")
            self.lines[PRACTICE].extend(rows)

    # ------------------------------------------------------------ the sheet as text
    def say(self):
        out = ["THE EXPERIMENT SHEET"]
        if self.path:
            out.append("Made from the session record %s alone. Only the asking of questions again also reads the "
                       "stored pieces." % self.path)
        out.append("The four measures of the design are kept apart, and no figure is made from two of them. "
                   "After each figure come the numbers of the session events it was counted from.")
        heads = [(COVERAGE, "COVERAGE: how much of what the practitioner wanted to say could be expressed."),
                 (FIDELITY, "FIDELITY: whether what was taken in is what the practitioner meant."),
                 (REASONING, "REASONING: whether the conclusions follow from what was taken in."),
                 (PRACTICE, "PRACTICE: whether the conclusions are right about the subject.")]
        for m, head in heads:
            out.append("")
            out.append(head)
            out.extend("  " + l for l in self.lines[m])
        return "\n".join(out) + "\n"

    def not_taken_in_say(self):
        out = ["THINGS THE PRACTITIONER TOLD THE MACHINE THAT IT COULD NOT TAKE IN"]
        if self.path:
            out.append("From the session record %s." % self.path)
        pids = sorted(set([k[0] for k, s in self.stmts.items() if s["kind"] not in T.REASONED and s["removed"] is None] +
                          [x[0] for x in self.not_understood] + [x[0] for x in self.complete]))
        for pid in pids:
            out.append("")
            out.append("In %s:" % self._piece_name(pid))
            for key in sorted(k for k in self.stmts if k[0] == pid):
                s = self.stmts[key]
                if s["kind"] not in T.REASONED and s["removed"] is None:
                    out.append("  Statement %d, taken down and not reasoned with: %s" % (key[1], s["text"]))
            for _, _, text, _ in [x for x in self.not_understood if x[0] == pid]:
                out.append('  In the practitioner\'s own words, kept and marked not understood: "%s"' % text)
            for _, text, _ in [x for x in self.complete if x[0] == pid]:
                out.append('  That this is complete: "%s"' % text)
        if not pids:
            out.append("")
            out.append("Nothing the practitioner told the machine in this session was left out.")
        for pid, fname, n in self.opened:
            out.append("")
            out.append("A piece was opened from the stored file %s (event %d). What it holds that was not taken in "
                       "is not in this session's record." % (fname, n))
        return "\n".join(out) + "\n"


def make(path):
    """The sheet of the session recorded at `path`. Reads the record (and the stored pieces); writes nothing."""
    return Sheet(read_record(path), path=path)


def write_not_taken_in(sheet, out_path):
    """Write the list of things not taken in to `out_path`. Done only when the user asks."""
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(sheet.not_taken_in_say())
    return out_path
