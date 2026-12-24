# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The page's parts for the experiment sheet: the practitioner's review of the finished piece, the
questioner's own answer written before the machine's is shown, the sheet of the current session, and the list of
things not taken in, written to a file only when the user presses the button."""
import os

from . import sheet
from .again import what_was_asked
from .web import page, radio, pre, E


def review_link(pid):
    return '<p><a href="/piece/%s/review">Review the finished piece, statement by statement</a></p>' % pid


def review_page(st, pid):
    p = st.pieces[pid]
    if not p.confirmed:
        return page("Not yet", "<p>The review is of the finished piece. Confirm the whole first.</p>", st)
    from .sentences import pairs, pair_say
    joint = {}
    for r, q in pairs(p):                   # a pair is reviewed as the one sentence it is said as
        a, b = sorted((r, q), key=lambda x: x.number)
        joint[a.number], joint[b.number] = (r, q), None
    blocks = []
    for s in p.statements:
        if s.number in joint and joint[s.number] is None:
            continue
        said = pre(pair_say(*joint[s.number])) if s.number in joint else pre(s.say())
        blocks.append('<div class="part">%s%s<label>In your own words, if you wish<textarea name="words_%d" rows="2">'
                      "</textarea></label></div>" % (said, radio("meant_%d" % s.number, [
                          ("yes", "This is what I meant"), ("no", "This is not quite what I meant")]), s.number))
    blocks = "".join(blocks)
    body = ("<p>Go through what you told me, now that the piece is finished. For each statement, say whether it is "
            "what you meant. A statement you leave unmarked is not reviewed.</p>"
            '<form method="post" action="/piece/%s/review">%s<button>Record my review</button></form>' % (pid, blocks))
    return page("%s: your review of the finished piece" % p.about, body, st)


def review_post(st, pid, form):
    p = st.pieces[pid]
    if not p.confirmed:
        return review_page(st, pid)
    from .sentences import partner
    done = 0
    for s in p.statements:
        v = form.get("meant_%d" % s.number, "")
        other = partner(s)
        if other is not None and other.number < s.number:           # reviewed with the first of its pair
            v = form.get("meant_%d" % other.number, "")
            form = dict(form, **{"words_%d" % s.number: form.get("words_%d" % other.number, "")})
        if v not in ("yes", "no"):
            continue
        st.session.event("statement reviewed", piece=pid, number=s.number, meant=(v == "yes"),
                         words=form.get("words_%d" % s.number, "").strip(), text=s.say())
        done += 1
    if done == 0:
        msg = "You marked no statement, so nothing is recorded."
    elif done == 1:
        msg = "Your review of one statement is recorded."
    else:
        msg = "Your review of %d statements is recorded." % done
    return page("Your review", "<p>%s</p>" % msg + review_link(pid), st)


def own_answer_fields():
    """The questioner's own answer, asked for on the question form so that it is written before the answer is seen."""
    opts = [("", "I leave it unanswered")] + list(sheet.OWN_CHOICES)
    return ("<p><b>Your own answer, before you see mine</b> (you may leave it unanswered)</p>%s"
            '<label>In your own words, if you wish<textarea name="own_words" rows="2"></textarea></label>'
            % radio("own_answer", opts, ""))


def record_own_answer(st, pid, form):
    """Record the questioner's own answer, if one was written, before the machine's answer exists. Its event number."""
    choice = form.get("own_answer", "")
    words = form.get("own_words", "").strip()
    if choice not in [c for c, _ in sheet.OWN_CHOICES]:
        choice = ""
    if not choice and not words:
        return None
    rec = st.session.event("questioner's own answer", piece=pid, form=form.get("form", "isitso"),
                           choice=choice or None, words=words)
    return rec["n"]


def sheet_page(st, message=""):
    sh = sheet.Sheet(st.session.events(), path=st.session.path)
    body = (('<p class="note">%s</p>' % E(message) if message else "") + pre(sh.say()) +
            "<p>The list of the things you told me that I could not take in is written to a file only if you ask.</p>"
            '<form method="post" action="/sheet/export"><button>Write the list of things not taken in to a file'
            "</button></form>")
    return page("The experiment sheet", body, st)


def export_post(st):
    folder = os.path.join(st.folder, "exports")
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, st.session.name + "-not-taken-in.txt")
    sh = sheet.Sheet(st.session.events(), path=st.session.path, ask_again_too=False)
    sheet.write_not_taken_in(sh, out)
    st.session.event("list of things not taken in written", file=os.path.abspath(out))
    return sheet_page(st, "The list of things not taken in is written to %s" % os.path.abspath(out))
