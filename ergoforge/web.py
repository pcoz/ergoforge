# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The guided interface: a small page served on 127.0.0.1 by the standard library. Nothing is sent anywhere.

It takes a practitioner through writing a piece down, a joiner through joining two pieces and a questioner through
asking, and makes the same library calls a program would. Every event goes to the session record.

It is a tool for one person on one machine. Every request must name the page's own address as its host; a
request that changes anything must come from the page's own origin and carry the secret made when the server started,
which every form of every page holds; a body over MAX_BODY is refused before it is read; and a request that stops
sending is dropped after REQUEST_TIMEOUT seconds.
"""
import hmac
import html
import os
import re
import secrets
import threading
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import terms as T
from .model import Piece, Case, Joint, Not, Is, Lit, norm_phrase, by_likeness, list_parts
from .questions import Body, IsItSo, CouldItBe, Why, WhatWouldSettle, WhatIf, WhatCouldAccountFor
from .session import Session

E = html.escape

# The guard of the page.
MAX_BODY = 1024 * 1024              # bytes of a form's body; larger is refused before it is read
REQUEST_TIMEOUT = 10                # seconds a request may wait to send or receive a byte
SECRET_FIELD = "page_secret"        # the hidden field that carries the secret in every form
HEADERS = (                         # sent with every page
    ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                                "frame-ancestors 'none'; base-uri 'none'"),
    ("X-Frame-Options", "DENY"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "same-origin"),
    ("Cache-Control", "no-store"),
)
_FORM_TAG = re.compile(r"<form\b[^>]*>", re.I)

STYLE = """body{font-family:Georgia,serif;max-width:60em;margin:2em auto;line-height:1.45;color:#222}
pre{white-space:pre-wrap;background:#f6f5f0;padding:1em;border:1px solid #ddd}
label{display:block;margin:.3em 0}.part{margin:.8em 0;padding:.5em;border-left:3px solid #ccc}
.two{display:flex;gap:1em}.two>div{flex:1}.note{color:#555}.helper{margin-top:3em;border-top:1px solid #ccc;font-size:90%}
input[type=text],textarea{width:100%}"""

TWO_LABELS = {
    T.FOLLOWS_FROM: ("When this is the case", "What follows?"),
    T.SUFFICIENT_FOR: ("This", "is sufficient for"),
    T.REQUIRED_FOR: ("This", "is required for"),
    T.KIND_OF: ("This", "is a kind of"),
    T.DEFINED_AS: ("This", "is defined as"),
    T.GOES_WITH: ("This", "goes with"),
    T.BRINGS_ABOUT: ("This", "brings about"),
    T.CANNOT_BOTH: ("This", "and this cannot both be so"),
    T.NOT_ENOUGH: ("This", "is not, by itself, enough for"),
}
# Kinds whose parts are things of the piece, so that "one or several?" and "the same thing?" are asked of them.
THING_PARTS = T.LIT_SIDED + T.MANY_SIDED


# The other direction, asked for these kinds: (the question, what is still to be said, the second kind).
OTHER_WAY = {
    T.GOES_WITH: ("And where the second is found, is the first found?",
                  "Still to be said: whether, where the second is found, the first is found.", T.GOES_WITH),
    T.SUFFICIENT_FOR: ("And is the first also needed for the second: where the first is not so, is the second not so?",
                       "Still to be said: whether the first is also needed for the second.", T.REQUIRED_FOR),
    T.REQUIRED_FOR: ("And is the first also enough for the second: where the first is so, is the second so?",
                     "Still to be said: whether the first is also enough for the second.", T.SUFFICIENT_FOR),
}


class Studio:
    """What one session holds: pieces, their cases, joints, and the statement being taken down."""

    def __init__(self, folder):
        self.folder = folder
        self.pieces_folder = os.path.join(folder, "pieces")
        os.makedirs(self.pieces_folder, exist_ok=True)
        self.session = Session(os.path.join(folder, "sessions"))
        self.pieces = {}        # pid -> Piece
        self.cases = {}         # pid -> the Case being worked on
        self.case_list = {}     # pid -> every Case of the piece, in the order begun
        self.joints = {}        # jid -> Joint
        self.drafts = {}        # pid -> dict of the statement being taken down
        self.size_said = {}     # pid -> what the page last said of the piece's size
        self.lock = threading.RLock()

    def pid_new(self):
        return "p%d" % (len(self.pieces) + 1)

    def body(self):
        ps = [p for p in self.pieces.values()]
        js = [j for j in self.joints.values() if j.confirmed]
        return Body(ps, js)

    def cases_of(self, pid):
        lst = self.case_list.setdefault(pid, [])
        c = self.cases.get(pid)
        if c is not None and not any(x is c for x in lst):
            lst.append(c)
        return lst

    def case_number(self, pid, case):
        for k, c in enumerate(self.cases_of(pid), 1):
            if c is case:
                return k
        return None

    def save_case(self, pid, case):
        """Case 1 as pN.case, case k (2 or more) as pN.k.case."""
        k = self.case_number(pid, case)
        case.save(os.path.join(self.pieces_folder, case_file(pid, k)))

    def save_cases(self, pid):
        for c in self.cases_of(pid):
            self.save_case(pid, c)

    def label(self, piece):
        for k, p in self.pieces.items():
            if p is piece:
                return k
        return None


# ---------------------------------------------------------------- pages

def case_file(base, k):
    return "%s.case" % base if (k or 1) == 1 else "%s.%d.case" % (base, k)


def page(title, body, studio=None, back=True):
    links = '<p><a href="/">Start</a></p>' if back else ""
    helper = ""
    if studio is not None:
        opts = ['<option value="">no statement in particular</option>']
        for pid, p in studio.pieces.items():
            for s in p.statements:
                opts.append('<option value="%s:%d">%s, statement %d</option>' % (pid, s.number, E(p.about), s.number))
        helper = ('<div class="helper"><form method="post" action="/helper"><b>Mark a helper intervention.</b> '
                  'Say what the helper did, and which statement it touched.<textarea name="what" rows="2"></textarea>'
                  '<select name="touched">%s</select> <button>Record it</button></form></div>' % "".join(opts))
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head><body>"
            "<h1>%s</h1>%s%s%s</body></html>" % (E(title), STYLE, E(title), body, links, helper))


def radio(name, options, checked=None):
    out = []
    for value, text in options:
        c = " checked" if value == checked else ""
        out.append('<label><input type="radio" name="%s" value="%s"%s> %s</label>' % (name, E(value), c, E(text)))
    return "".join(out)


def pre(text):
    return "<pre>%s</pre>" % E(text)


def home(st):
    rows = []
    for pid, p in st.pieces.items():
        state = "confirmed" if p.confirmed else "being constituted"
        rows.append('<li>%s (%s), %s: <a href="/piece/%s/know">go on</a> | <a href="/piece/%s/case">this case</a> | '
                    '<a href="/piece/%s/whole">read back the whole</a></li>' % (E(p.about), E(p.by), state, pid, pid, pid))
    stored_ = sorted(f for f in os.listdir(st.pieces_folder) if f.endswith(".piece"))
    opens = "".join('<li><form method="post" action="/open"><input type="hidden" name="file" value="%s">'
                    '<button>Open %s</button></form></li>' % (E(f), E(f)) for f in stored_)
    jopens = "".join('<li>%s<form method="post" action="/open_joint"><input type="hidden" name="file" value="%s">'
                     '<button>Open this joint</button></form></li>' % (E(words), E(f)) for f, words in stored_joints(st))
    body = ("<h2>A practitioner</h2><p>Explain your subject. Nothing here is notation.</p>"
            '<form method="post" action="/piece/begin">'
            "<label>What is this about?<input type='text' name='about'></label>"
            "<label>Who are you?<input type='text' name='by'></label>"
            "<label>What are you deliberately leaving out? (one to a line)<textarea name='leaving_out' rows='2'></textarea></label>"
            "<label>Is there anything where, if you have not listed it, it is not so? If so, say what (or leave empty)."
            "<input type='text' name='complete'></label>"
            "<label>What do you rely on? Name your sources in your own words, one to a line."
            "<textarea name='sources' rows='3'></textarea></label><button>Begin</button></form>"
            "<h2>Pieces in this session</h2><ul>%s</ul>"
            "<h2>Stored pieces</h2><ul>%s</ul>"
            "<h2>Stored joints</h2><ul>%s</ul>"
            '<h2>A joiner</h2><p><a href="/joint">Join two confirmed pieces</a></p>'
            '<h2>A questioner</h2><p><a href="/ask">Ask a question</a></p>'
            '<form method="post" action="/audit"><button>Audit the whole (the separate task)</button></form>'
            '<p class="note">This session is recorded in %s</p>'
            '<p><a href="/sheet">The experiment sheet of this session</a></p>' % ("".join(rows) or "<li>none yet</li>",
                                                                  opens or "<li>none</li>",
                                                                  jopens or "<li>none</li>", E(st.session.path)))
    return page("ergoforge", body, st, back=False)


def stored_joints(st):
    """(file, what it joins, in words) for each joint stored beside the pieces."""
    from . import stored
    out = []
    for f in sorted(x for x in os.listdir(st.pieces_folder) if x.endswith(".joint")):
        try:
            with open(os.path.join(st.pieces_folder, f), encoding="utf-8") as fh:
                (aa, ab), (ba, bb), by = stored.joint_heads(fh.read())
        except (OSError, ValueError, KeyError):
            continue
        out.append((f, 'The joint by %s between "%s" and "%s"' % (by, aa, ba)))
    return out


def _is_named(p, name):
    """Whether a confirmed piece is the one a stored joint names: the piece of that identifier at that revision where
    the file gives them, and in a joint stored in an earlier form the piece of that about and by."""
    about, by, identifier, revision = name
    if not p.confirmed:
        return False
    if identifier is not None:
        return (p.identifier, p.revision) == (identifier, revision)
    return p.about == about and p.by == by


def _find_piece(st, name, open_it=True):
    """The confirmed piece a stored joint names (`_is_named`): one of the session (the latest), else one stored, which
    is opened as "Open" opens it unless open_it is False. (pid, piece), with pid None for a stored piece left
    unopened; None where there is no such piece."""
    for pid in reversed(list(st.pieces)):
        if _is_named(st.pieces[pid], name):
            return pid, st.pieces[pid]
    for f in sorted(x for x in os.listdir(st.pieces_folder) if x.endswith(".piece")):
        try:
            p = Piece.read(os.path.join(st.pieces_folder, f))
        except Exception:
            continue
        if _is_named(p, name):
            if not open_it:
                return None, p
            pid = open_stored_piece(st, f)
            return pid, st.pieces[pid]
    return None


def open_stored_piece(st, fname):
    p = Piece.read(os.path.join(st.pieces_folder, fname))
    pid = st.pid_new()
    st.pieces[pid] = p
    base = fname[:-len(".piece")]
    k = 1
    while os.path.exists(os.path.join(st.pieces_folder, case_file(base, k))):
        c = Case.read(os.path.join(st.pieces_folder, case_file(base, k)), p)
        st.cases_of(pid).append(c)
        if k == 1:
            st.cases[pid] = c
        k += 1
    st.session.event("piece opened", piece=pid, file=fname)
    return pid


def open_joint(st, fname):
    """Open a stored joint, with its two pieces. Returns the page that follows."""
    from . import stored
    fname = os.path.basename(fname)
    path = os.path.join(st.pieces_folder, fname)
    if not fname.endswith(".joint") or not os.path.exists(path):
        msg = "There is no stored joint %s. The stored joints are listed on the start page." % fname
        st.session.event("asked back", question=msg)
        return page("Not opened", "<p>%s</p>" % E(msg), st)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    _, _, by = stored.joint_heads(text)
    names = stored.joint_names(text)
    # every piece must be found before anything is opened
    need = [n for n in names if _find_piece(st, n, open_it=False) is None]
    if need:
        # a piece of the same about and by that is not the one the joint was made for
        other = [n for n in need if _find_piece(st, n[:2] + (None, None), open_it=False) is not None]
        words = " and ".join('the piece about "%s" by %s' % n[:2] for n in need)
        one = len(need) == 1
        if other:
            msg = ("The joint by %s cannot be opened: it was made for %s as %s stood when the joint was made. A piece "
                   "of that name is here, but it is another piece, or the same one amended since. A joint holds for "
                   "the pieces it was made for; make the joint again for the pieces as they are now." % (
                       by, words, "it" if one else "they"))
        else:
            msg = ("The joint by %s cannot be opened yet: it joins %s, and %s not open in this session or stored as "
                   "confirmed. Confirm and store %s first, then open the joint again from the start page." % (
                       by, words, "that piece is" if one else "those pieces are", "it" if one else "them"))
        st.session.event("asked back", question=msg, file=fname)
        return page("Not opened", "<p>%s</p>" % E(msg), st)
    (pa_id, pa), (pb_id, pb) = _find_piece(st, names[0]), _find_piece(st, names[1])
    try:
        j = Joint.read(path, pa, pb)
    except T.EarlierForm:
        msg = ("The joint by %s is stored in an earlier form, which does not say which pieces it was made for, so it "
               "is not opened here. From Python, Joint.read(path, piece_a, piece_b, earlier=True) reads it; saved "
               "again, it opens here." % by)
        st.session.event("asked back", question=msg, file=fname)
        return page("Not opened", "<p>%s</p>" % E(msg), st)
    jid = "j%d" % (len(st.joints) + 1)
    st.joints[jid] = j
    st.session.event("joint opened", joint=jid, file=fname, a=pa_id, b=pb_id, text=j.say(), record=j.to_data())
    body = ("<p>The joint is open, with the two pieces it joins. This is how it reads:</p>%s"
            '<p><a href="/ask">Ask a question</a> (tick "taking the other piece into account" to ask across the '
            'joint)</p>' % pre(j.say()))
    return page("The joint, opened", body, st)


def size_note(st, pid):
    """Where a piece is near or beyond what the reasoner can handle, the page says so. The numbers are the
    library's (`readback.size`). Recorded when first said and whenever what it says changes."""
    from .readback import size, size_sentences
    p = st.pieces.get(pid)
    if p is None or p.confirmed:
        return ""
    sz = size(p)
    words = size_sentences(sz)
    if not words:
        st.size_said.pop(pid, None)
        return ""
    if st.size_said.get(pid) != sz.key():
        st.size_said[pid] = sz.key()
        st.session.event("size said", piece=pid, state=sz.state, things=sz.things, joined=sz.joined,
                         completions=sz.completions, limit=sz.limit, can=sz.can, statements=sz.members, text=words)
    return '<p class="note"><b>The size of your piece.</b> %s</p>' % E(words)


def know_page(st, pid, message=""):
    p = st.pieces[pid]
    listing = whole_html(st, pid, p, None) if p.statements or p.not_understood_items else ""
    body = (('<p class="note">%s</p>' % E(message) if message else "") + size_note(st, pid) + listing +
            '<form method="post" action="/piece/%s/know"><label><b>What do you know about this?</b> Say it in your own '
            'words.<textarea name="said" rows="3"></textarea></label><button>Go on</button></form>'
            '<h3>A thing that takes one of several values</h3>'
            '<form method="post" action="/piece/%s/valued"><label>The thing<input type="text" name="phrase"></label>'
            '<label>Its values, one to a line<textarea name="values" rows="3"></textarea></label>'
            '<button>Name it</button></form>'
            '<p><a href="/piece/%s/case">Go on to this case</a> | <a href="/piece/%s/whole">Read back the whole</a></p>'
            % (pid, pid, pid, pid))
    return page("%s: one thing known, at a time" % p.about, body, st)


def kind_page(st, pid, said):
    opts = [(k, plain) for plain, k in T.KIND_MENU] + [("none", "something else: none of these says what I mean")]
    body = ('<p>You said: <i>%s</i></p><form method="post" action="/piece/%s/kind">'
            '<input type="hidden" name="said" value="%s"><b>What kind of thing is that?</b>%s'
            '<button>Go on</button></form>' % (E(said), pid, E(said), radio("kind", opts)))
    return page("What kind of thing is that?", body, st)


def none_page(st, pid, said, what):
    p = st.pieces[pid]
    opts = '<option value="">no statement in particular</option>' + "".join(
        '<option value="%d">statement %d</option>' % (s.number, s.number) for s in p.statements)
    body = ('<p>None of the offered %s says what you mean. Say it in your own words. I will keep it, mark it as not '
            'understood by me, and list it in every answer.</p><form method="post" action="/piece/%s/none">'
            '<input type="hidden" name="what" value="%s"><textarea name="text" rows="3">%s</textarea>'
            '<label>Is it about one of the statements? <select name="about">%s</select></label>'
            '<button>Keep it</button></form>' % (E(what), pid, E(what), E(said), opts))
    return page("In your own words", body, st)


def _phrase_field(name, value="", neg=False, label=""):
    c = " checked" if neg else ""
    return ('<div class="part"><label>%s<input type="text" name="%s" value="%s"></label>'
            '<label><input type="checkbox" name="%s_not" value="1"%s> it is NOT so</label></div>'
            % (E(label), name, E(value), name, c))


def _slots(prev, asked=None):
    """How many slots for "this" the parts form offers: three, or as many as asked for, or as the statement has."""
    used = [int(k[5:]) for k in prev if re.match(r"^this_\d+$", k) and str(prev[k]).strip()]
    n = int(asked) if str(asked or "").isdigit() else 3
    return max([3, n] + used)


def parts_page(st, pid, kind, said, prev=None, message="", revise="", slots=None):
    p = st.pieces[pid]
    prev = prev or {}
    fields = []
    slots = _slots(prev, slots)
    more = ""
    if kind in T.LIT_SIDED:
        la, lb = TWO_LABELS[kind]
        for i in range(1, slots + 1):
            fields.append(_phrase_field("this_%d" % i, prev.get("this_%d" % i, ""), prev.get("this_%d_not" % i) == "1",
                                        la + ("" if i == 1 else " (and also, if needed)")))
        more = ('<input type="hidden" name="slots" value="%d"><label><input type="checkbox" name="more" value="1"> I have '
                'more conditions than there is room for here. Give me more room, keeping what I have typed.</label>'
                % slots)
        fields.append(more)
        fields.append(_phrase_field("that_1", prev.get("that_1", ""), prev.get("that_1_not") == "1", lb))
    elif kind in T.MANY_SIDED:
        for i in range(1, 6):
            fields.append(_phrase_field("among_%d" % i, prev.get("among_%d" % i, ""), prev.get("among_%d_not" % i) == "1",
                                        "A possibility" if i > 2 else "A possibility (at least two)"))
    else:
        fields.append('<label>This<input type="text" name="this_text" value="%s"></label>' % E(prev.get("this_text", "")))
        if kind != T.MUST_OR_MAY:
            fields.append('<label>%s<input type="text" name="that_text" value="%s"></label>' % (
                E(T.KIND_PLAIN[kind]), E(prev.get("that_text", ""))))
    if kind in OTHER_WAY and not revise:
        fields.append("<p><b>%s</b> I will take this down as a separate "
                      "statement only if you say yes.</p>" % E(OTHER_WAY[kind][0]) + radio("other_way", [
                          ("yes", "Yes"), ("no", "No, not necessarily"), ("unknown", "I do not know")],
                          prev.get("other_way")))
    holds = radio("holds", [(T.ALWAYS, "Always"), (T.NORMALLY, "Normally"), (T.POSSIBLY, "Possibly"),
                            ("none", "none of these says what I mean")], prev.get("holds"))
    exc = ""
    if kind in T.REASONED:
        for i in (1, 2):
            exc += _phrase_field("except_%d" % i, prev.get("except_%d" % i, ""), prev.get("except_%d_not" % i) == "1",
                                 "Are there circumstances where it does not apply?" if i == 1 else "Another such circumstance")
            exc += ("<p>If I do not know whether that is so in a particular case, should I</p>" +
                    radio("if_unknown_%d" % i, [(T.TAKE_AS_NOT, "take it that it is not, until I am told otherwise"),
                                                (T.HOLD_BACK, "hold the conclusion back until I know")],
                          prev.get("if_unknown_%d" % i)))
            exc += ("<p>How does this exception hold? (Leave it, and it holds as the statement does.)</p>" +
                    radio("except_holds_%d" % i, [(T.ALWAYS, "Always"), (T.NORMALLY, "Normally"),
                                                  ("same", "As the statement itself")], prev.get("except_holds_%d" % i)))
            exc += ("<p>How firmly do you hold this exception? (Leave it, and you hold it as firmly as the "
                    "statement.)</p>" +
                    radio("except_held_%d" % i, [(T.SURE, "Sure"), (T.FAIRLY_SURE, "Fairly sure"), (T.UNSURE, "Unsure"),
                                                 ("same", "As the statement itself")], prev.get("except_held_%d" % i)))
    srcs = "".join('<label><input type="checkbox" name="src" value="%s"%s> %s</label>' % (
        E(s.key), " checked" if s.key in prev.get("src_list", []) else "", E(s.phrase)) for s in p.sources)
    held = radio("held", [(T.SURE, "Sure"), (T.FAIRLY_SURE, "Fairly sure"), (T.UNSURE, "Unsure"),
                          ("none", "none of these says what I mean")], prev.get("held"))
    body = (('<p class="note">%s</p>' % E(message) if message else "") +
            '<p>You said: <i>%s</i></p><p>You chose: %s.</p><form method="post" action="/piece/%s/parts">'
            '<input type="hidden" name="kind" value="%s"><input type="hidden" name="said" value="%s">'
            '<input type="hidden" name="revise" value="%s">%s<p><b>How does it hold?</b></p>%s%s'
            '<p><b>What is your source?</b></p>%s<label>Another source, in your own words<input type="text" name="new_source"></label>'
            '<p><b>How firmly do you hold it?</b></p>%s<button>Read it back to me</button></form>' % (
                E(said), E(T.KIND_PLAIN[kind]), pid, E(kind), E(said), E(revise), "".join(fields), holds, exc, srcs, held))
    return page("The parts of what you know", body, st)


def _form_lit(p, text, neg):
    text = text.strip()
    if " = " in text:
        left, right = text.split(" = ", 1)
        t = p.find(left)
        if t is not None and t.values:
            x = Is(t.phrase, right.strip())
            return Not(x) if neg else x
    return Not(text) if neg else text


def _gather(p, kind, form):
    """The statement's arguments from the form, still in the practitioner's phrases."""
    kw = {"kind": kind}
    if kind in T.LIT_SIDED:
        idx = sorted(int(k[5:]) for k in form if re.match(r"^this_\d+$", k))
        kw["this"] = [_form_lit(p, form.get("this_%d" % i, ""), form.get("this_%d_not" % i) == "1")
                      for i in idx if form.get("this_%d" % i, "").strip()]
        kw["that"] = [_form_lit(p, form.get("that_1", ""), form.get("that_1_not") == "1")] if form.get("that_1", "").strip() else []
    elif kind in T.MANY_SIDED:
        kw["among"] = [_form_lit(p, form.get("among_%d" % i, ""), form.get("among_%d_not" % i) == "1")
                       for i in range(1, 6) if form.get("among_%d" % i, "").strip()]
    else:
        kw["this"] = form.get("this_text", "").strip() or None
        kw["that"] = form.get("that_text", "").strip() or None
    kw["holds"] = form.get("holds") or None
    kw["held"] = form.get("held") or None
    excs, unk, oh, of = [], [], [], []
    for i in (1, 2):
        if form.get("except_%d" % i, "").strip():
            excs.append(_form_lit(p, form["except_%d" % i], form.get("except_%d_not" % i) == "1"))
            if form.get("if_unknown_%d" % i):
                unk.append(form["if_unknown_%d" % i])
            oh.append(form.get("except_holds_%d" % i) if form.get("except_holds_%d" % i) not in (None, "", "same")
                      else None)
            of.append(form.get("except_held_%d" % i) if form.get("except_held_%d" % i) not in (None, "", "same")
                      else None)
    if excs:
        kw["except_when"] = excs
        kw["if_unknown"] = unk if len(unk) == len(excs) else None
        if any(x is not None for x in oh + of):         # unsaid: as the statement
            kw["except_holds"], kw["except_held"] = oh, of
    return kw


ROLE_SEVERAL = {
    "this": "Several things, each its own: all of them together, in the place where you typed it.",
    "that": "Several things, each its own: all of them together, in the place where you typed it.",
    "except_when": ("Several exceptions, each its own: where any one of them is so, the statement does not apply. "
                    "Each takes the choice you made for when it is not known."),
    "among": "Several possibilities, each its own.",
}


def _list_phrases(p, kw):
    """The typed phrases of a statement that look like a list and are not yet things of the piece:
    each with where it stands in the statement, whether it is ticked NOT, and the split the page would make."""
    out = []
    for key in ("this", "that", "among", "except_when"):
        for i, x in enumerate(kw.get(key) or []):
            neg = False
            while isinstance(x, Not):
                x, neg = x.x, not neg
            if not isinstance(x, str) or p.named(x):
                continue
            parts = list_parts(x)
            if parts:
                out.append({"key": key, "index": i, "phrase": x, "neg": neg, "parts": parts})
    return out


def list_page(st, pid, lists, message="", prev=None):
    prev = prev or {}
    blocks = []
    for i, x in enumerate(lists):
        shown = "".join("<li>%s</li>" % E(part) for part in x["parts"])
        neg = (" You ticked it as NOT so. Split, each of these would be taken as NOT so, which is not the same as "
               "saying that not all of them are so; if that is what you mean, keep it as one thing." if x["neg"] else "")
        box = prev.get("split_%d" % i) or "\n".join(x["parts"])
        blocks.append('<div class="part" id="list-%d"><p>You typed <i>%s</i>. Is this one thing, or several?</p>'
                      '<p>Split, it would be these:</p><ul>%s</ul><p>%s%s</p>%s'
                      '<label>Your own split, one to a line (used only if you choose it)'
                      '<textarea name="split_%d" rows="4">%s</textarea></label></div>' % (
                          i, E(x["phrase"]), shown, E(ROLE_SEVERAL[x["key"]]), E(neg),
                          radio("list_%d" % i, [("one", "One thing, as you typed it"),
                                                ("several", "Several things, split as shown above"),
                                                ("mine", "Several things, split as I write them in the box")],
                                prev.get("list_%d" % i)), i, E(box)))
    body = (('<p class="note">%s</p>' % E(message) if message else "") +
            "<p>Some of what you typed reads like a list. I never split it, or keep it whole, without asking you. If "
            "it is several things, each becomes a thing of its own, and your other statements can bear on each.</p>"
            '<form method="post" action="/piece/%s/list">%s<button>Go on</button></form>' % (pid, "".join(blocks)))
    return page("Is this one thing, or several?", body, st)


def _phrases(kw):
    out = []
    for key in ("this", "that", "among", "except_when"):
        v = kw.get(key)
        if not isinstance(v, list):
            continue
        for x in v:
            while isinstance(x, Not):
                x = x.x
            if isinstance(x, Is):
                continue
            if x not in out:
                out.append(x)
    return out


def _offered(p, news, i):
    """What is offered for the i-th new phrase of a statement, nearest the phrase first (a help to the eye only): the
    things named, and the new phrases before it in the same statement. Pairs of (form value, phrase)."""
    cands = _thing_offers(p)
    cands += [(("as_%d" % j, news[j]), [news[j]]) for j in range(i)]
    return by_likeness(news[i], cands)


def _thing_offers(p, only_plain=False):
    """((form value, what is shown), phrases for likeness) for each thing that is so or not so, and for each value
    of each thing with values."""
    out = []
    for t in p.things:
        if not t.values:
            out.append(((t.handle, t.phrase), [t.phrase] + list(t.also)))
        elif not only_plain:
            for v in t.values:
                shown = "%s is %s" % (t.phrase, v)
                out.append((("%s=%s" % (t.handle, v), shown),
                            [shown] + [ph for ph, x in getattr(t, "value_also", []) if x == v]))
    return out


def _value_answer(p, ans):
    """(thing, value) for a form value naming a value of a thing, else None."""
    if "=" not in ans:
        return None
    h, v = ans.split("=", 1)
    for t in p.things:
        if t.handle == h and t.values and v in t.values:
            return t, v
    return None


def _same_problem(p, news, form):
    """A sentence asking again, where an answer is wanting or one name would stand for two things. Else None."""
    names, targets = {}, []
    for i, ph in enumerate(news):
        ans = form.get("same_%d" % i, "")
        if not ans:
            return "Say, for each, whether it is the same thing as one already named, or a new thing."
        if ans == "new":
            target, words = ("new", i), [form.get("short_%d" % i, "").strip() or ph, ph]
        elif ans.startswith("as_"):
            j = ans[3:]
            if not j.isdigit() or int(j) >= i:
                return "Choose one of the things offered."
            target, words = targets[int(j)], [ph]
        elif _value_answer(p, ans) is not None:
            t, v = _value_answer(p, ans)
            target, words = ("value", t.handle, v), [ph]
        else:
            if ans not in [t.handle for t in p.things if not t.values]:
                return "Choose one of the things offered."
            target, words = ("thing", ans), [ph]
        targets.append(target)
        for w in words:
            t = p.find(w)
            tv = p.find_value(w)
            if ((t is not None and ("thing", t.handle) != target) or
                    (tv is not None and ("value", tv[0].handle, tv[1]) != target) or
                    names.get(norm_phrase(w), target) != target):
                return ("%s already names another thing. Say that it is the same thing, or give the new thing "
                        "another name." % w)
            names[norm_phrase(w)] = target
    return None


def same_page(st, pid, news, message="", prev=None):
    p = st.pieces[pid]
    prev = prev or {}
    blocks = []
    for i, ph in enumerate(news):
        opts = [("new", "No, it is a new thing")] + [(v, "Yes, the same as: %s" % t) for v, t in _offered(p, news, i)]
        blocks.append('<div class="part"><p>Is <i>%s</i> the same thing as one already named?</p>%s'
                      '<label>If it is new, I propose to call it: <input type="text" name="short_%d" value="%s"></label></div>'
                      % (E(ph), radio("same_%d" % i, opts), i, E(prev.get("short_%d" % i) or ph)))
    body = (('<p class="note">%s</p>' % E(message) if message else "") +
            '<p>I never decide this for you.</p><form method="post" action="/piece/%s/same">%s<button>Go on</button></form>'
            % (pid, "".join(blocks)))
    return page("Is this the same thing?", body, st)


def statement_page(st, pid, which, message=""):
    """One statement read back alone, to confirm, change or remove it. Opening it is recorded."""
    p = st.pieces[pid]
    ev = st.session.event
    n = int(which) if str(which).isdigit() else None
    if n is None or n not in [s.number for s in p.statements]:
        msg = "There is no statement %s in this piece. The statements it holds are listed above." % which
        ev("asked back", piece=pid, question=msg)
        return know_page(st, pid, msg)
    if p.confirmed:
        msg = ("This piece is confirmed, so its statements cannot be changed here. Amend it to make a new piece, "
               "which must be read back and confirmed again.")
        ev("asked back", piece=pid, question=msg, number=n)
        return page("Not changed", "<p>%s</p>%s" % (E(msg), pre(p.statement(n).say())), st)
    s = p.statement(n)
    ev("asked back", piece=pid, question="Is that what you intend?", number=s.number, readback=s.say(),
       means=s.means(), again=True)
    return readback_page(st, pid, s, message=message or (
        "Statement %d, read back alone. %s" % (s.number, "You confirmed it before. Say Yes to keep it, Not quite to "
                                               "change it, or Remove it." if s.confirmed else
                                               "It is not yet confirmed. Say Yes to confirm it, Not quite to change "
                                               "it, or Remove it.")))


def _directions_block(x):
    """For a definition: which side is the term, the two directions, each asked, and the reversal."""
    from .sentences import definition_directions
    dd = definition_directions(x)
    if dd is None:
        return ""
    asks = "".join('<div class="part"><p>%s</p>%s</div>' % (E(sent), radio("dir_%d_%d" % (x.number, k), [
        ("yes", "Yes, I mean that"), ("no", "No, I do not mean that")])) for k, sent in enumerate(dd["directions"], 1))
    return ("<p><b>Which side is the term defined.</b> %s</p><p>A definition says two things, one in each direction. "
            "Say of each whether you mean it.</p>%s<p>%s</p>" % (E(dd["term"]), asks, E(dd["reverse"])))


def readback_page(st, pid, s, *more, message=""):
    from . import sentences as S
    xs = (s,) + more
    if len(xs) == 2 and S.same_four(xs[0], xs[1]) and S.partner(xs[0]) is xs[1]:
        r, q = xs if xs[0].kind == T.REQUIRED_FOR else (xs[1], xs[0])
        shown = pre(S.pair_say(r, q)) + pre(S.pair_means(r, q))          # one thought, one sentence
    else:
        shown = "".join(pre(x.say()) + pre(x.means()) for x in xs)
    nums = ",".join(str(x.number) for x in xs)
    dirs = "".join(_directions_block(x) for x in xs)
    body = (('<p class="note">%s</p>' % E(message) if message else "") + size_note(st, pid) + shown +
            not_phrase_block(st, pid, xs) +
            "<form method='post' action='/piece/%s/confirm_statement'><input type='hidden' name='n' value='%s'>%s"
            "<b>Is that what you intend?</b> <button name='answer' value='yes'>Yes</button> "
            "<button name='answer' value='not quite'>Not quite</button> "
            "<button name='answer' value='remove'>Remove it</button></form>" % (pid, nums, dirs))
    return page("Read back", body, st)


def not_phrase_asks(p, xs):
    """(thing, proposal) for each plain thing the statements xs hold as not so that has no negative phrase yet and
    for which a negative can be proposed by rule. Nothing for any other."""
    from .sentences import propose_not
    out = []
    for x in xs:
        for lit in x.lits():
            t = p.thing_of(lit.h)
            if lit.pos or t.values or getattr(t, "not_phrase", None) is not None or any(t is y for y, _ in out):
                continue
            prop = propose_not(t.phrase)
            if prop is not None:
                out.append((t, prop))
    return out


def not_phrase_block(st, pid, xs):
    """The question of how a thing is said when it is not so, once for a thing, with its three answers, on the
    read-back."""
    p = st.pieces[pid]
    nums = ",".join(str(x.number) for x in xs)
    out = []
    for t, prop in not_phrase_asks(p, xs):
        out.append("<div class='part'><p>You hold <i>%s</i> as not so here. At present I say that as "
                   "<i>it is not so that %s</i>.</p><p>To say this is not so, I will say: '%s'. Is that how you would "
                   "say it?</p><form method='post' action='/piece/%s/say_not'><input type='hidden' name='thing' "
                   "value='%s'><input type='hidden' name='n' value='%s'><input type='hidden' name='proposed' "
                   "value='%s'><button name='answer' value='yes'>Yes</button> <label>Or in your own words"
                   "<input type='text' name='words'></label><button name='answer' value='mine'>Use my words</button> "
                   "<button name='answer' value='plain'>Say 'it is not so that %s'</button></form></div>" % (
                       E(t.phrase), E(t.phrase), E(prop), pid, E(t.handle), E(nums), E(prop), E(t.phrase)))
    return "".join(out)


def notes_html(st, pid, p, case):
    """The read-back's notes, one to a paragraph. A note that asks whether something is intended is followed by a
    way to answer it: Yes, or Not quite, which leads to the statements it names."""
    have = {s.number for s in p.statements}
    out = []
    for k, n in enumerate(p.check(case).items):
        if not n.text.rstrip().endswith("?"):
            out.append("<p>%s</p>" % E(n.text))
            continue
        nums = [x for x in dict.fromkeys(n.data) if x in have]
        out.append("<div class='part'><p>%s</p><form method='post' action='/piece/%s/note'><input type='hidden' "
                   "name='k' value='%d'><button name='answer' value='yes'>Yes, that is what I intend</button>"
                   "</form><p>Not quite: read back %s, and change it there.</p></div>" % (
                       E(n.text), pid, k, " or ".join('<a href="/piece/%s/statement/%d">statement %d</a>' % (pid, x, x)
                                                     for x in nums) or "the statements it names"))
    return "".join(out)


def whole_html(st, pid, p, case):
    """The whole read back: the listing in a box, then the notes."""
    from .sentences import piece_say
    return pre(piece_say(p, case, notes=False)) + notes_html(st, pid, p, case)


def _numbers_words(ns):
    from .sentences import join_and
    return ("statement %d" % ns[0]) if len(ns) == 1 else "statements %s" % join_and([str(n) for n in ns])


def unconfirmed_links(pid, p):
    """A link to each statement not yet confirmed, to read it back alone."""
    return "<ul>%s</ul>" % "".join('<li><a href="/piece/%s/statement/%d">Read back statement %d</a></li>' % (
        pid, s.number, s.number) for s in p.statements if not s.confirmed)


def remove_ask_page(st, pid, ns):
    p = st.pieces[pid]
    shown = "".join(pre(p.statement(n).say()) for n in ns)
    words = _numbers_words(ns)
    body = ("%s<p>%s</p><p>Do you want to remove %s?</p>"
            "<form method='post' action='/piece/%s/remove_statement'><input type='hidden' name='n' value='%s'>"
            "<button name='sure' value='yes'>Yes, remove it</button> <button name='sure' value='no'>No, keep it</button>"
            "</form>" % (shown, "It will be taken out of the piece. The other statements keep their numbers."
                         if len(ns) == 1 else "They will be taken out of the piece. The other statements keep their "
                         "numbers.", words, pid, ",".join(map(str, ns))))
    return page("Remove a statement?", body, st)


def case_page(st, pid, message=""):
    p = st.pieces[pid]
    c = st.cases.get(pid)
    opts = "".join('<option value="%s">%s</option>' % (E(t.handle), E(t.phrase)) for t in p.things if not t.values)
    for t in p.things:
        if t.values:
            opts += "".join('<option value="%s=%s">%s is %s</option>' % (E(t.handle), E(v), E(t.phrase), E(v))
                            for v in t.values)
    srcs = "".join('<option value="%s">%s</option>' % (E(s.key), E(s.phrase)) for s in (c.sources if c else []))
    body = (('<p class="note">%s</p>' % E(message) if message else "") + size_note(st, pid) + (pre(c.say()) if c else "") +
            '<form method="post" action="/piece/%s/given"><p><b>What do you know about this particular case, and from what?</b></p>'
            '%s<label>A thing of your piece <select name="thing"><option value="">(something else)</option>%s</select></label>'
            '<label>or, in your own words<input type="text" name="other"></label>%s'
            '<label>From what? <select name="src"><option value="">(a new source)</option>%s</select></label>'
            '<label>A new source, in your own words<input type="text" name="new_source"></label>'
            '<p>How firmly?</p>%s<button>Take it down</button></form>'
            '%s<p><a href="/piece/%s/whole">Read back the whole</a></p>' % (
                pid, "" if c else '<label>Which case is this?<input type="text" name="case_about"></label>', opts,
                radio("so", [("yes", "it is so"), ("no", "it is not so")]), srcs,
                radio("held", [(T.SURE, "Sure"), (T.FAIRLY_SURE, "Fairly sure"), (T.UNSURE, "Unsure")]),
                cases_block(st, pid) if c else "", pid))
    return page("%s: this case" % p.about, body, st)


def cases_block(st, pid):
    """The piece's cases, the one being worked on, a way to work on another, and a way to begin another."""
    cs = st.cases_of(pid)
    cur = st.cases.get(pid)
    items = []
    for k, c in enumerate(cs, 1):
        if c is cur:
            items.append("<li>Case %d, %s: the case you are working on.</li>" % (k, E(c.about)))
        else:
            items.append("<li>Case %d, %s.<form method='post' action='/piece/%s/case_choose'><input type='hidden' "
                         "name='k' value='%d'><button>Work on this case</button></form></li>" % (k, E(c.about), pid, k))
    return ("<h3>The cases of this piece</h3><p>What you say about a case goes into the case you are working on. A "
            "question is asked of one case, which the questioner chooses.</p><ul>%s</ul>"
            "<form method='post' action='/piece/%s/case_new'><label>Begin another case. Which case is it?"
            "<input type='text' name='case_about_new'></label><button>Begin it</button></form>" % ("".join(items), pid))


def _case_offered(p, text):
    """(form value, what is shown) for each thing so or not so and each value of a thing with values, nearest the
    phrase first."""
    return by_likeness(text, _thing_offers(p))


def case_same_page(st, pid, text, rest, message=""):
    p = st.pieces[pid]
    opts = [("none", "No, none of these")] + [(v, "Yes, the same as: %s" % shown) for v, shown in _case_offered(p, text)]
    hidden = "".join('<input type="hidden" name="%s" value="%s">' % (E(k), E(v)) for k, v in rest.items())
    body = (('<p class="note">%s</p>' % E(message) if message else "") +
            '<form method="post" action="/piece/%s/given_same">%s<p>Is <i>%s</i> the same thing as one already named?</p>%s'
            '<button>Go on</button></form>' % (pid, hidden, E(text), radio("same", opts)))
    return page("Is this the same thing?", body, st)


def whole_page(st, pid, message=""):
    p = st.pieces[pid]
    c = st.cases.get(pid)
    form = ("<form method='post' action='/piece/%s/confirm'><label>Confirmed by<input type='text' name='by'></label>"
            "<button>I confirm the whole</button></form>" % pid) if not p.confirmed else "<p>Confirmed by %s.</p>" % E(p.confirmed_by)
    if p.confirmed:
        from .xs_pages import review_link
        form += review_link(pid)
    else:
        if p.statements:
            form += ("<h3>One statement at a time</h3><p>To read one statement back, and then confirm it, change it or "
                     "remove it, follow its link.</p><ul>%s</ul>" % "".join(
                         '<li><a href="/piece/%s/statement/%d">Statement %d</a>, %s</li>' % (
                             pid, s.number, s.number, "confirmed" if s.confirmed else "not yet confirmed")
                         for s in p.statements))
        form += ("<h3>Saving it as it stands</h3><p>You can save the piece as it stands, without confirming it, and open "
                 "it again later from the start page.</p><form method='post' action='/piece/%s/save'>"
                 "<button>Save the piece as it stands</button></form>" % pid)
    return page("%s: the whole, read back" % p.about, message_html(message) + size_note(st, pid) +
                whole_html(st, pid, p, c) + form, st)


def message_html(message):
    return '<p class="note">%s</p>' % E(message) if message else ""


def _joint_listing(st, p):
    """A piece as the joiner sees it: its statements, and a link to its whole read-back with the notes."""
    from .sentences import piece_say
    pid = st.label(p)
    link = ('<p><a href="/piece/%s/whole">The whole read-back of this piece, with its notes</a></p>' % pid
            if pid else "")
    return pre(piece_say(p, notes=False)) + link


def joint_start(st):
    ps = [(pid, p) for pid, p in st.pieces.items() if p.confirmed]
    opts = "".join('<option value="%s">%s (%s)</option>' % (pid, E(p.about), E(p.by)) for pid, p in ps)
    body = ('<form method="post" action="/joint/begin"><label>The first piece <select name="a">%s</select></label>'
            '<label>The second piece <select name="b">%s</select></label><label>Who joins them?<input type="text" name="by"></label>'
            '<button>Begin</button></form>' % (opts, opts))
    return page("A joint between two pieces", body, st)


def joint_page(st, jid, message=""):
    j = st.joints[jid]
    pa, pb = j.piece_a, j.piece_b

    def opts(p, blank=False):
        o = '<option value="">(none)</option>' if blank else ""
        return o + "".join('<option value="%s">%s</option>' % (E(t.handle), E(t.phrase)) for t in p.things
                           if not t.values)
    hows = [(T.A_GIVES_B, "Whenever the first piece's is so, the second piece's is so"),
            (T.B_GIVES_A, "Whenever the second piece's is so, the first piece's is so"),
            (T.EACH_EXACTLY, "Each is so exactly when the other is"),
            (T.NOT_BOTH, "They cannot both be so"),
            (T.LOOK_ALIKE_ONLY, "They look alike and do not correspond")]
    body = (('<p class="note">%s</p>' % E(message) if message else "") +
            '<div class="two"><div><h3>%s</h3>%s</div><div><h3>%s</h3>%s</div></div>%s'
            '<form method="post" action="/joint/%s/correspond">'
            '<label>In the first piece <select name="a">%s</select></label><label><input type="checkbox" name="a_not" value="1"> it is NOT so</label>'
            '<label>In the second piece <select name="b">%s</select></label><label><input type="checkbox" name="b_not" value="1"> it is NOT so</label>'
            '<p><b>How do they correspond?</b></p>%s'
            '<label>Only in some circumstances? In the first piece <select name="ow_a">%s</select></label>'
            '<label>or in the second piece <select name="ow_b">%s</select></label>'
            '<label>Why?<input type="text" name="why"></label><p>How firmly?</p>%s<p>What may be carried across?</p>%s'
            '<button>Take it down</button></form>'
            '<form method="post" action="/joint/%s/confirm"><label>Confirmed by<input type="text" name="by"></label>'
            '<button>I confirm the joint</button></form>' % (
                E(pa.about), _joint_listing(st, pa), E(pb.about), _joint_listing(st, pb), pre(j.say()), jid, opts(pa),
                opts(pb), radio("how", hows),
                opts(pa, True), opts(pb, True),
                radio("held", [(T.SURE, "Sure"), (T.FAIRLY_SURE, "Fairly sure"), (T.UNSURE, "Unsure")]),
                radio("carries", [("follows", "what follows from what"), ("both", "also what brings about what")]), jid))
    return page("The joint", body, st)


FORMS = [("isitso", "Is it so?"), ("could", "Could it be so?"), ("why", "Why is it so?"), ("whynot", "Why is it not so?"),
         ("settle", "What would settle it?"), ("account", "What could account for it?"),
         ("whatif", "What if ...?")]


def _own_answer_fields():
    from .xs_pages import own_answer_fields
    return own_answer_fields()


def case_options(st):
    """The cases a question can be asked of: first the case being worked on, then each case of each piece."""
    out = '<option value="">the case being worked on</option>'
    for pid, p in st.pieces.items():
        if not p.confirmed:
            continue
        for k, c in enumerate(st.cases_of(pid), 1):
            out += '<option value="%s:%d">%s: %s</option>' % (pid, k, E(p.about), E(c.about))
    return out


def ask_page(st, answer_text=""):
    ps = [(pid, p) for pid, p in st.pieces.items() if p.confirmed]
    popts = "".join('<option value="%s">%s (%s)</option>' % (pid, E(p.about), E(p.by)) for pid, p in ps)
    topts = ""
    for pid, p in ps:
        for t in p.things:
            if t.values:
                topts += "".join('<option value="%s:%s=%s">%s: %s is %s</option>' % (pid, E(t.handle), E(v), E(p.about),
                                                                                    E(t.phrase), E(v))
                                 for v in t.values)
            else:
                topts += '<option value="%s:%s">%s: %s</option>' % (pid, E(t.handle), E(p.about), E(t.phrase))
    body = ((pre(answer_text) if answer_text else "") +
            '<form method="post" action="/ask"><label>Stand in <select name="piece">%s</select></label>'
            '<p><b>The question</b></p>%s<label>About <select name="target">%s</select></label>'
            '<label><input type="checkbox" name="target_not" value="1"> its denial (it is not so)</label>'
            '<label>Of which case? <select name="case">%s</select></label>'
            '<label>For "what if": the change <select name="change"><option value="">(none)</option>%s</select></label>'
            '<label><input type="checkbox" name="change_not" value="1"> made not so</label>'
            '<label><input type="checkbox" name="across" value="1"> taking the other piece into account, through the joint</label>'
            '%s<button>Ask</button></form>' % (popts, radio("form", FORMS, "isitso"), topts, case_options(st), topts,
                                               _own_answer_fields()))
    return page("A question", body, st)


# ---------------------------------------------------------------- handling

def _target(st, value, neg):
    pid, rest = value.split(":", 1)
    p = st.pieces[pid]
    if "=" in rest:
        h, v = rest.split("=", 1)
        return pid, Lit(h, v, not neg)
    p.thing_of(rest)
    return pid, Lit(rest, True, not neg)


def with_secret(html_text, secret):
    """Every form of a page, with the secret as a hidden field at its head."""
    field = '<input type="hidden" name="%s" value="%s">' % (SECRET_FIELD, E(secret))
    return _FORM_TAG.sub(lambda m: m.group(0) + field, html_text)


REFUSED = {
    "host": "This page answers only at its own address on this machine. Open it at the address it printed when "
            "it started.",
    "site": "This page takes requests only from its own pages. Open the start page of the page and go on from there.",
    "secret": "This form does not come from the page as it is running now. Open the start page again, and go on "
              "from there.",
    "length": "The form did not say how long it is, so it was not read.",
    "too long": "The form is longer than this page takes, so it was not read.",
    "unreadable": "The form could not be read.",
}


class Handler(BaseHTTPRequestHandler):
    studio = None
    secret = None
    timeout = REQUEST_TIMEOUT           # socketserver puts it on the socket: a request that stops is dropped

    def log_message(self, *a):
        pass

    def _send(self, html_text, code=200):
        if self.secret:
            html_text = with_secret(html_text, self.secret)
        data = html_text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for name, value in HEADERS:
            self.send_header(name, value)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionError, TimeoutError):          # the other end has gone: nothing to tell it
            self.close_connection = True

    # ---------------------------------------------------------------- the guard

    def _refuse(self, code, why):
        """A plain page with a plain sentence. Nothing of the request is repeated. The connection is closed after it,
        so that a body left unread is never taken for another request."""
        self.close_connection = True
        return self._send(page("Refused", "<p>%s</p>" % E(REFUSED[why])), code)

    def _own_hosts(self):
        port = self.server.server_address[1]
        hosts = {"127.0.0.1:%d" % port, "localhost:%d" % port}
        if port == 80:
            hosts |= {"127.0.0.1", "localhost"}
        return hosts

    def _host_ok(self):
        return (self.headers.get("Host") or "").strip().lower() in self._own_hosts()

    def _own_origin(self):
        return "http://" + self.headers.get("Host", "").strip().lower()

    def _origin_ok(self, required):
        """The request comes from the page's own origin: by `Origin`, or by `Referer` where there is no `Origin`.
        Where neither is sent, `required` decides."""
        own = self._own_origin()
        origin = self.headers.get("Origin")
        if origin is not None:
            return origin.strip().lower() == own
        referer = self.headers.get("Referer")
        if referer is not None:
            r = urllib.parse.urlsplit(referer.strip())
            return "%s://%s" % (r.scheme.lower(), r.netloc.lower()) == own
        return not required

    def _get_refused(self):
        if not self._host_ok():
            return 403, "host"
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() in ("cross-site", "same-site"):
            return 403, "site"
        if not self._origin_ok(required=False):
            return 403, "site"
        return None

    def _read_form(self):
        """(form, multi) of a POST, or (code, why) where it is refused. The body is read only when the request has
        passed every check that can be made without it, and only when it is no longer than MAX_BODY."""
        if not self._host_ok():
            return None, (403, "host")
        if not self._origin_ok(required=True):
            return None, (403, "site")
        if self.headers.get("Transfer-Encoding"):
            return None, (411, "length")
        length = self.headers.get("Content-Length")
        if length is None:
            return None, (411, "length")
        if not re.fullmatch(r"[0-9]+", length.strip()):
            return None, (400, "unreadable")
        n = int(length)
        if n > MAX_BODY:
            return None, (413, "too long")
        try:
            raw = self.rfile.read(n).decode("utf-8")
        except UnicodeDecodeError:
            return None, (400, "unreadable")
        multi = urllib.parse.parse_qs(raw, keep_blank_values=True)
        given = multi.pop(SECRET_FIELD, [])
        if not self.secret or len(given) != 1 or not hmac.compare_digest(given[0].encode("utf-8"),
                                                                          self.secret.encode("utf-8")):
            return None, (403, "secret")
        return (multi, {k: v[-1] for k, v in multi.items()}), None

    def do_GET(self):
        refused = self._get_refused()
        if refused:
            return self._refuse(*refused)
        st = self.studio
        with st.lock:
            try:
                path = urllib.parse.urlparse(self.path).path.strip("/").split("/")
                if path == [""]:
                    return self._send(home(st))
                if path[0] == "piece" and len(path) == 3 and path[1] in st.pieces:
                    pid, what = path[1], path[2]
                    if what == "know":
                        return self._send(know_page(st, pid))
                    if what == "case":
                        return self._send(case_page(st, pid))
                    if what == "whole":
                        st.session.event("whole read back", piece=pid, text=st.pieces[pid].say(st.cases.get(pid)))
                        return self._send(whole_page(st, pid))
                    if what == "review":
                        from .xs_pages import review_page
                        return self._send(review_page(st, pid))
                if path[0] == "piece" and len(path) == 4 and path[1] in st.pieces and path[2] == "statement":
                    return self._send(statement_page(st, path[1], path[3]))
                if path == ["sheet"]:
                    from .xs_pages import sheet_page
                    return self._send(sheet_page(st))
                if path == ["joint"]:
                    return self._send(joint_start(st))
                if path[0] == "joint" and len(path) == 2 and path[1] in st.joints:
                    return self._send(joint_page(st, path[1]))
                if path == ["ask"]:
                    return self._send(ask_page(st))
                return self._send(page("Not found", "<p>There is no such page.</p>"), 404)
            except Exception as e:
                st.session.event("error", where=self.path, error=repr(e), trace=traceback.format_exc())
                return self._send(page("Something went wrong", pre(str(e))), 500)

    def do_POST(self):
        st = self.studio
        got, refused = self._read_form()              # read before the lock: a stalled body holds no one else
        if refused:
            return self._refuse(*refused)
        multi, form = got
        with st.lock:
            try:
                return self._send(self.post(st, urllib.parse.urlparse(self.path).path.strip("/").split("/"), form, multi))
            except T.Confirmed as e:
                # a form from a page that stood before the piece was confirmed (the Back button, an old tab)
                st.session.event("asked back", where=self.path, question=str(e))
                return self._send(page("Not changed", "<p>%s</p>" % E(str(e)), st))
            except Exception as e:
                st.session.event("error", where=self.path, error=repr(e), trace=traceback.format_exc())
                return self._send(page("Something went wrong", pre(str(e))), 500)

    def post(self, st, path, form, multi):
        ev = st.session.event
        if path == ["piece", "begin"]:
            about, by = form.get("about", "").strip(), form.get("by", "").strip()
            try:
                p = Piece.begin(about=about, by=by)
            except T.Incomplete as e:
                ev("asked back", question=e.sentence)
                return home(st)
            for line in form.get("leaving_out", "").splitlines():
                if line.strip():
                    p.leaves_out(line.strip())
            if form.get("complete", "").strip():
                p.complete(form["complete"].strip())
            for line in form.get("sources", "").splitlines():
                if line.strip():
                    p.source(line.strip())
            pid = st.pid_new()
            st.pieces[pid] = p
            ev("about the knowledge", piece=pid, about=about, by=by, leaving_out=p.leaving_out,
               complete=p.complete_texts, sources=[s.phrase for s in p.sources])
            ev("asked back", piece=pid, question="What do you know about this?")
            return know_page(st, pid)
        if path == ["open"]:
            open_stored_piece(st, os.path.basename(form.get("file", "")))
            return home(st)
        if path == ["open_joint"]:
            return open_joint(st, form.get("file", ""))
        if path == ["helper"]:
            ev("helper intervention", what=form.get("what", ""), touched=form.get("touched", "") or None)
            return page("Recorded", "<p>The helper's intervention is recorded with the statement it touched.</p>", st)
        if path == ["audit"]:
            cases = list(st.cases.values())
            au = st.body().audit(cases)
            ev("audit", record=au.record(), text=au.say())
            return page("The audit", pre(au.say()), st)
        if path == ["ask"]:
            return self.ask(st, form)
        if path == ["sheet", "export"]:
            from .xs_pages import export_post
            return export_post(st)
        if path[0] == "joint":
            return self.joint(st, path, form)
        if path[0] != "piece" or len(path) != 3 or path[1] not in st.pieces:
            return page("Not found", "<p>There is no such page.</p>")
        pid, what = path[1], path[2]
        p = st.pieces[pid]
        if what == "know":
            said = form.get("said", "").strip()
            if not said:
                return know_page(st, pid, "Say it in your own words first.")
            ev("said", piece=pid, words=said)
            ev("asked back", piece=pid, question="What kind of thing is that?")
            return kind_page(st, pid, said)
        if what == "valued":
            vals = [v.strip() for v in form.get("values", "").splitlines() if v.strip()]
            try:
                t = p.thing(form.get("phrase", "").strip(), values=vals)
            except (ValueError, T.Confirmed) as e:
                return know_page(st, pid, str(e))
            ev("thing named with values", piece=pid, phrase=t.phrase, values=list(t.values))
            return know_page(st, pid)
        if what == "kind":
            said, kind = form.get("said", ""), form.get("kind", "")
            if kind == "none":
                ev("none of these", piece=pid, what="the relationship", words=said)
                ev("asked back", piece=pid, question="Say it in your own words.")
                return none_page(st, pid, said, "kinds of thing")
            if kind not in T.KINDS:
                ev("asked back", piece=pid, question="What kind of thing is that?", note="nothing was chosen")
                return kind_page(st, pid, said)
            ev("kind chosen", piece=pid, kind=kind, words=said)
            ev("asked back", piece=pid, question="The parts of %s" % T.KIND_PLAIN[kind])
            return parts_page(st, pid, kind, said)
        if what == "none":
            about = form.get("about", "")
            item = p.not_understood(form.get("text", ""), about=int(about) if about else None)
            ev("not understood taken down", piece=pid, number=item.number, text=item.text, about=item.about,
               what=form.get("what", ""))
            return know_page(st, pid)
        if what == "parts":
            kind, said, revise = form.get("kind"), form.get("said", ""), form.get("revise", "")
            if revise and (not revise.isdigit() or int(revise) not in [x.number for x in p.statements]):
                p._mutable()
                msg = ("There is no statement %s in this piece to change, so nothing is changed. The statements it "
                       "holds are listed above." % revise)
                ev("asked back", piece=pid, question=msg)
                return know_page(st, pid, msg)
            prev = dict(form)
            prev["src_list"] = multi.get("src", [])
            for which in ("holds", "held"):
                if form.get(which) == "none":
                    ev("none of these", piece=pid, what="how it holds" if which == "holds" else "how firmly it is held",
                       words=said)
                    return none_page(st, pid, said, "ways of saying %s" % ("how it holds" if which == "holds" else "how firmly"))
            if form.get("new_source", "").strip():
                src = p.source(form["new_source"].strip())
                prev["src_list"] = prev["src_list"] + [src.key]
                ev("source named", piece=pid, phrase=src.phrase)
            if form.get("more") == "1":                 # room for more conditions
                slots = _slots(prev, form.get("slots")) + 3
                ev("more room given", piece=pid, slots=slots)
                prev.pop("more", None)
                return parts_page(st, pid, kind, said, prev, "There is room for %d conditions now. What you typed "
                                  "is kept." % slots, revise, slots=slots)
            kw = _gather(p, kind, form)
            kw["on"] = prev["src_list"]
            kw["said"] = said
            try:
                p._build(p.next_number(), dry=True, **kw)
            except T.Incomplete as e:
                ev("asked back", piece=pid, question=e.sentence)
                return parts_page(st, pid, kind, said, prev, e.sentence, revise)
            except (ValueError, KeyError) as e:
                ev("asked back", piece=pid, question=getattr(e, "sentence", None) or str(e))
                return parts_page(st, pid, kind, said, prev, getattr(e, "sentence", None) or str(e), revise)
            if kind in OTHER_WAY and not revise:
                ow = form.get("other_way")
                if ow not in ("yes", "no", "unknown"):
                    msg = OTHER_WAY[kind][1]
                    ev("asked back", piece=pid, question=msg)
                    return parts_page(st, pid, kind, said, prev, msg, revise)
                ev("other direction answered", piece=pid, answer=ow, question=OTHER_WAY[kind][0])
            st.drafts[pid] = {"kw": kw, "revise": revise, "prev": prev, "other_way": form.get("other_way")}
            if kind in THING_PARTS:
                lists = _list_phrases(p, kw)
                if lists:
                    st.drafts[pid]["lists"] = lists
                    for x in lists:
                        ev("asked back", piece=pid, question="Is this one thing, or several?", phrase=x["phrase"],
                           proposed=x["parts"], role=x["key"])
                    return list_page(st, pid, lists)
            return self.after_parts(st, pid)
        if what == "list":
            d = st.drafts.get(pid)
            if d is None or not d.get("lists"):
                msg = ("There is no statement waiting for these answers. If it was taken down already, it is listed "
                       "above.")
                ev("asked back", piece=pid, question=msg)
                return know_page(st, pid, msg)
            lists = d["lists"]
            answers, problem = [], None
            for i, x in enumerate(lists):
                a = form.get("list_%d" % i, "")
                if a == "one":
                    answers.append((a, [x["phrase"]]))
                elif a == "several":
                    answers.append((a, list(x["parts"])))
                elif a == "mine":
                    mine = [l.strip() for l in form.get("split_%d" % i, "").splitlines() if l.strip()]
                    if len(mine) < 2:
                        problem = ("To split %s yourself, write at least two parts in its box, one to a line; or "
                                   "say that it is one thing." % x["phrase"])
                        break
                    answers.append((a, mine))
                else:
                    problem = "Say, for each, whether it is one thing or several."
                    break
            if problem:
                ev("asked back", piece=pid, question=problem)
                return list_page(st, pid, lists, problem, form)
            kw = d["kw"]
            for x, (a, got) in zip(lists, answers):
                ev("one or several answered", piece=pid, phrase=x["phrase"], answer=a, parts=got, role=x["key"])
            for x, (a, got) in sorted(zip(lists, answers), key=lambda z: (z[0]["key"], -z[0]["index"])):
                if a == "one":
                    continue
                items = [Not(g) if x["neg"] else g for g in got]
                kw[x["key"]][x["index"]:x["index"] + 1] = items
                if x["key"] == "except_when":
                    for k in ("if_unknown", "except_holds", "except_held"):
                        if kw.get(k):
                            u = kw[k][x["index"]]
                            kw[k][x["index"]:x["index"] + 1] = [u] * len(items)
            d.pop("lists")
            return self.after_parts(st, pid)
        if what == "same":
            d = st.drafts.get(pid)
            if d is None or not d.get("news"):
                msg = ("There is no statement waiting for these answers. If it was taken down already, it is listed "
                       "above.")
                ev("asked back", piece=pid, question=msg)
                return know_page(st, pid, msg)
            news = d.get("news", [])
            problem = _same_problem(p, news, form)
            if problem:
                ev("asked back", piece=pid, question=problem)
                return same_page(st, pid, news, problem, form)
            made = []
            for i, ph in enumerate(news):
                ans = form.get("same_%d" % i, "")
                if ans != "new":
                    if ans.startswith("as_"):
                        t, v = made[int(ans[3:])]
                    elif _value_answer(p, ans) is not None:
                        t, v = _value_answer(p, ans)
                    else:
                        t, v = p.thing_of(ans), None
                    if v is None:
                        p.same(ph, as_=t.phrase)
                        ev("same thing answered", piece=pid, phrase=ph, same_as=t.phrase)
                    else:
                        p.same_value(ph, as_=t.phrase, value=v)
                        ev("same thing answered", piece=pid, phrase=ph, same_as=t.phrase, value=v)
                else:
                    short = form.get("short_%d" % i, "").strip() or ph
                    t, v = p.thing(short), None
                    if short != ph:
                        p.same(ph, as_=short)
                    ev("same thing answered", piece=pid, phrase=ph, same_as=None, named=t.phrase)
                made.append((t, v))
            return self.take_down(st, pid)
        if what == "confirm_statement":
            raw_n = form.get("n", "")
            ns = [int(x) for x in raw_n.split(",") if x.strip().isdigit()]
            have = [x.number for x in p.statements]
            if not ns or any(n not in have for n in ns):
                wanting = [n for n in ns if n not in have][:1] or [None]
                d = st.drafts.get(pid)
                if d and d.get("news") and not d.get("revise") and wanting[0] == p.next_number():
                    msg = ("Statement %d is not taken down yet. Say, for each, whether it is the same thing as one "
                           "already named, or a new thing." % wanting[0])
                    ev("asked back", piece=pid, question=msg)
                    return same_page(st, pid, d["news"], msg)
                msg = ("There is no statement %s in this piece to confirm." % (wanting[0] if wanting[0] else raw_n)
                       if raw_n.strip() else "Say which statement you confirm.")
                ev("asked back", piece=pid, question=msg)
                return know_page(st, pid, msg)
            s = p.statement(ns[0])
            if form.get("answer") == "remove":
                p._mutable()
                msg = "Do you want to remove %s?" % _numbers_words(ns)
                ev("asked back", piece=pid, question=msg, number=ns)
                return remove_ask_page(st, pid, ns)
            if form.get("answer") == "yes":
                from .sentences import definition_directions
                defs = [(n, definition_directions(p.statement(n))) for n in ns]
                defs = [(n, dd) for n, dd in defs if dd is not None]
                given = {(n, k): form.get("dir_%d_%d" % (n, k), "") for n, _ in defs for k in (1, 2)}
                if any(v not in ("yes", "no") for v in given.values()):
                    msg = "Say, of each direction of the definition, whether you mean it."
                    ev("asked back", piece=pid, question=msg, number=ns)
                    return readback_page(st, pid, *[p.statement(n) for n in ns], message=msg)
                for n, dd in defs:
                    for k in (1, 2):
                        ev("definition direction answered", piece=pid, number=n, direction=dd["directions"][k - 1],
                           answer=given[(n, k)])
                unmeant = [dd["directions"][k - 1] for n, dd in defs for k in (1, 2) if given[(n, k)] == "no"]
                if unmeant:
                    msg = ("A definition says both directions. You do not mean: %s So, as it stands, it is not what "
                           "you mean, and it is not confirmed. Choose Not quite to change it; or Remove it, and say it "
                           "again as what is enough for what, or what is needed for what." % " ".join(
                               "\u201c%s\u201d" % u for u in unmeant))
                    ev("asked back", piece=pid, question=msg, number=ns)
                    return readback_page(st, pid, *[p.statement(n) for n in ns], message=msg)
                for n in ns:
                    x = p.statement(n)
                    x.confirm()
                    ev("statement confirmed", piece=pid, number=x.number, statement=x.to_data(), text=x.say())
                ev("asked back", piece=pid, question="What do you know about this?")
                return know_page(st, pid, "%s confirmed." % (
                    ("Statement %d is" % ns[0]) if len(ns) == 1 else "Statements %s are" % " and ".join(map(str, ns))))
            ev("not quite", piece=pid, number=s.number)
            prev = _prev_of(s)
            return parts_page(st, pid, s.kind, s.said or "", prev, "Change what is not right.", str(s.number))
        if what == "save":
            p._mutable()
            fname = pid + ".piece"
            p.save(os.path.join(st.pieces_folder, fname))
            st.save_cases(pid)
            ev("piece saved", piece=pid, file=fname, piece_record=p.to_data())
            return page("Saved", "<p>The piece is saved as it stands, not confirmed, as %s among the stored pieces on "
                                 "the start page. You can open it there in a later session.</p>"
                                 '<p><a href="/piece/%s/know">Go on with the piece</a> | '
                                 '<a href="/piece/%s/whole">Read back the whole</a></p>' % (E(fname), pid, pid), st)
        if what == "remove_statement":
            p._mutable()
            ns = [int(x) for x in form.get("n", "").split(",") if x.strip().isdigit()]
            have = [x.number for x in p.statements]
            if not ns or any(n not in have for n in ns):
                msg = ("There is no statement %s in this piece to remove. The statements it holds are listed above."
                       % ([n for n in ns if n not in have] or [form.get("n", "")])[0])
                ev("asked back", piece=pid, question=msg)
                return know_page(st, pid, msg)
            sure = form.get("sure", "")
            if sure == "no":
                ev("removal declined", piece=pid, number=ns)
                return statement_page(st, pid, str(ns[0]), "Nothing is removed.")
            if sure != "yes":
                msg = "Do you want to remove %s?" % _numbers_words(ns)
                ev("asked back", piece=pid, question=msg, number=ns)
                return remove_ask_page(st, pid, ns)
            for n in ns:
                s = p.statement(n)
                rec, said_text = s.to_data(), s.say()
                p.remove(n)
                ev("statement removed", piece=pid, number=n, statement=rec, text=said_text)
            d = st.drafts.get(pid)
            if d and d.get("revise") and int(d["revise"]) in ns:
                st.drafts.pop(pid, None)
            words = _numbers_words(ns)
            msg = ("%s is removed. The other statements keep their numbers, so there is no %s now." % (
                words[0].upper() + words[1:], words) if len(ns) == 1 else
                "%s are removed. The other statements keep their numbers, so there are no %s now." % (
                words[0].upper() + words[1:], words))
            ev("asked back", piece=pid, question="What do you know about this?")
            return know_page(st, pid, msg + " Say what else you know, or read back the whole.")
        if what == "given":
            return self.given(st, pid, form)
        if what == "case_new":                          # another case for the piece
            about = form.get("case_about_new", "").strip()
            if not about:
                msg = "Say which case this is: give it a name, such as the day or the matter."
                ev("asked back", piece=pid, question=msg)
                return case_page(st, pid, msg)
            c = Case.begin(p, about=about)
            st.cases_of(pid).append(c)
            st.cases[pid] = c
            k = st.case_number(pid, c)
            ev("case begun", piece=pid, about=about, number=k)
            if k > 1:
                st.save_case(pid, c)
            return case_page(st, pid, "Case %d, %s, is begun, and it is the case you are working on now. Say what "
                                      "you know about it." % (k, about))
        if what == "case_choose":
            ks = form.get("k", "")
            cs = st.cases_of(pid)
            if not ks.isdigit() or not 1 <= int(ks) <= len(cs):
                msg = "There is no such case of this piece. Its cases are listed below."
                ev("asked back", piece=pid, question=msg)
                return case_page(st, pid, msg)
            c = cs[int(ks) - 1]
            st.cases[pid] = c
            ev("case chosen", piece=pid, number=int(ks), about=c.about)
            return case_page(st, pid, "You are working on case %s, %s, now." % (ks, c.about))
        if what == "given_same":
            ans = form.get("same", "")
            text = form.get("other", "")
            if ans != "none" and ans not in [v for v, _ in _case_offered(p, text)]:
                msg = "Say whether it is the same thing as one already named, or none of these."
                ev("asked back", piece=pid, question=msg, phrase=text, in_case=True,
                   offered=[shown for _, shown in _case_offered(p, text)])
                return case_same_page(st, pid, text, {k: v for k, v in form.items() if k != "same"}, msg)
            tv = _value_answer(p, ans) if ans != "none" else None
            if tv is not None:
                ev("same thing answered", piece=pid, phrase=text, same_as=tv[0].phrase, value=tv[1], in_case=True)
            else:
                ev("same thing answered", piece=pid, phrase=text,
                   same_as=None if ans == "none" else p.thing_of(ans).phrase, in_case=True)
            if ans != "none":
                form = dict(form, thing=ans, other="")
                if not p.confirmed:
                    if tv is not None:
                        p.same_value(text, as_=tv[0].phrase, value=tv[1])
                    else:
                        p.same(text, as_=p.thing_of(ans).phrase)
            return self.given(st, pid, form, asked=True)
        if what == "confirm":
            by = form.get("by", "").strip()
            try:
                p.confirm(by=by, case=st.cases.get(pid))
            except T.NotConfirmed as e:
                ev("asked back", piece=pid, question=str(e))
                waiting = [s.number for s in p.statements if not s.confirmed]
                return page("Not yet", "<p>%s</p><p>Every statement must be read back and confirmed before the whole "
                                       "can be. Not yet confirmed: %s. Follow a link to read that statement back; "
                                       "there you can confirm it, change it or remove it.</p>%s"
                            % (E(str(e)), E(_numbers_words(waiting)), unconfirmed_links(pid, p)), st)
            except T.Incomplete as e:
                ev("asked back", piece=pid, question=e.sentence)
                return page("Not yet", '<p>%s</p><p><a href="/piece/%s/whole">Read back the whole</a> and confirm it '
                                       'there.</p>' % (E(str(e)), pid), st)
            p.save(os.path.join(st.pieces_folder, pid + ".piece"))
            st.save_cases(pid)
            ev("piece confirmed", piece=pid, by=by, text=p.say(st.cases.get(pid)), piece_record=p.to_data(),
               shown=p.shown_at_confirmation)
            from .xs_pages import review_link
            return page("Confirmed", whole_html(st, pid, p, st.cases.get(pid)) + "<p>Confirmed by %s, and stored.</p>"
                        % E(by) + review_link(pid), st)
        if what == "review":
            from .xs_pages import review_post
            return review_post(st, pid, form)
        if what == "say_not":
            return self.say_not(st, pid, form)
        if what == "note":
            return self.note(st, pid, form)
        return page("Not found", "<p>There is no such page.</p>")

    def say_not(self, st, pid, form):
        """The answer to "Is that how you would say it?": kept with the thing, recorded, stored with the
        piece when it is saved."""
        from .sentences import propose_not
        p = st.pieces[pid]
        ev = st.session.event
        have = [x.number for x in p.statements]
        ns = [int(x) for x in form.get("n", "").split(",") if x.strip().isdigit() and int(x) in have]
        handle = form.get("thing", "")
        t = [x for x in p.things if x.handle == handle and not x.values]
        if not t or not ns:
            msg = "There is nothing waiting for that answer. The statements are listed above."
            ev("asked back", piece=pid, question=msg)
            return know_page(st, pid, msg)
        t = t[0]
        shown = [p.statement(n) for n in ns]
        p._mutable()
        if getattr(t, "not_phrase", None) is not None:
            return readback_page(st, pid, *shown, message="You have already said how you would say that.")
        proposed = propose_not(t.phrase)
        answer = form.get("answer", "")
        if answer == "yes" and proposed is not None:
            words = proposed
        elif answer == "mine":
            words = " ".join(form.get("words", "").split())
            if not words:
                msg = "Give your own words in the box, or choose one of the other answers."
                ev("asked back", piece=pid, question=msg, thing=t.phrase)
                return readback_page(st, pid, *shown, message=msg)
        elif answer == "plain":
            words = ""
        else:
            msg = "Say whether that is how you would say it, give your own words, or keep 'it is not so that'."
            ev("asked back", piece=pid, question=msg, thing=t.phrase)
            return readback_page(st, pid, *shown, message=msg)
        try:
            p.say_not(t.phrase, words)
        except ValueError as e:
            ev("asked back", piece=pid, question=str(e), thing=t.phrase)
            return readback_page(st, pid, *shown, message=str(e))
        ev("not phrase answered", piece=pid, thing=t.phrase, proposed=proposed, answer=answer, phrase=words)
        return readback_page(st, pid, *shown, message=(
            "From now on, where %s is not so, I will say: %s." % (t.phrase, words) if words else
            "From now on, where %s is not so, I will say: it is not so that %s." % (t.phrase, t.phrase)))

    def note(self, st, pid, form):
        """Yes to a note of the whole read-back that asks whether something is intended."""
        p = st.pieces[pid]
        items = p.check(st.cases.get(pid)).items
        k = form.get("k", "")
        if not k.isdigit() or int(k) >= len(items) or not items[int(k)].text.rstrip().endswith("?"):
            msg = "There is no such note now. The notes are read back below."
            st.session.event("asked back", piece=pid, question=msg)
            return whole_page(st, pid, msg)
        n = items[int(k)]
        st.session.event("note answered", piece=pid, answer="yes", note=n.text, numbers=list(n.data))
        return whole_page(st, pid, "Recorded: that is what you intend.")

    def after_parts(self, st, pid):
        """After the parts (and any "one or several?" answers): ask "is this the same thing?" or take it down."""
        p = st.pieces[pid]
        d = st.drafts[pid]
        kw = d["kw"]
        news = []
        for ph in (_phrases(kw) if kw.get("kind") in THING_PARTS else []):
            if not p.named(ph) and norm_phrase(ph) not in [norm_phrase(x) for x in news]:
                news.append(ph)
        if news and (p.things or len(news) > 1):
            d["news"] = news
            for i, ph in enumerate(news):
                st.session.event("asked back", piece=pid, question="Is this the same thing as one already named?",
                                 phrase=ph, named=[t.phrase for t in p.things],
                                 offered=[t for _, t in _offered(p, news, i)])
            return same_page(st, pid, news)
        return self.take_down(st, pid)

    def take_down(self, st, pid):
        p = st.pieces[pid]
        d = st.drafts.pop(pid)
        kw = d["kw"]
        if d["revise"]:
            s = p.statement(int(d["revise"]))
            before = s.to_data()
            s.revise(**kw)
            st.session.event("correction", piece=pid, number=s.number, before=before, after=s.to_data(), text=s.say())
        else:
            s = p.state(**kw)
            st.session.event("statement taken down", piece=pid, number=s.number, statement=s.to_data(), text=s.say())
            if kw.get("kind") in OTHER_WAY and d.get("other_way") == "yes":
                said2 = (kw.get("said") or "") + " (the other direction, which you said also holds)"
                if kw["kind"] == T.GOES_WITH:
                    back = dict(kw, this=kw["that"], that=kw["this"], said=said2)
                else:                                   # the other kind, the same sides
                    back = dict(kw, kind=OTHER_WAY[kw["kind"]][2], said=said2)
                s2 = p.state(**back)
                st.session.event("statement taken down", piece=pid, number=s2.number, statement=s2.to_data(),
                                 text=s2.say(), other_direction_of=s.number)
                st.session.event("asked back", piece=pid, question="Is that what you intend?",
                                 number=[s.number, s2.number], readback=[s.say(), s2.say()], means=[s.means(), s2.means()])
                return readback_page(st, pid, s, s2)
        st.session.event("asked back", piece=pid, question="Is that what you intend?", number=s.number,
                         readback=s.say(), means=s.means())
        return readback_page(st, pid, s)

    def given(self, st, pid, form, asked=False):
        p = st.pieces[pid]
        c = st.cases.get(pid)
        if c is None:
            about = form.get("case_about", "").strip()
            if not about:
                return case_page(st, pid, "Say which case this is.")
            c = Case.begin(p, about=about)
            st.cases[pid] = c
            st.cases_of(pid)
            st.session.event("case begun", piece=pid, about=about, number=st.case_number(pid, c))
        if form.get("new_source", "").strip():
            src = c.source(form["new_source"].strip())
        elif form.get("src"):
            src = [s for s in c.sources if s.key == form["src"]][0]
        else:
            src = None
        neg = form.get("so") == "no"
        if form.get("thing"):
            v = form["thing"]
            if "=" in v:
                h, val = v.split("=", 1)
                x = Lit(h, val, not neg)
            else:
                x = Lit(v, True, not neg)
        else:
            text = form.get("other", "").strip()
            if not text:
                return case_page(st, pid, "Say what you know about the case.")
            if not asked and not p.named(text) and p.things:
                st.session.event("asked back", piece=pid, question="Is this the same thing as one already named?",
                                 phrase=text, in_case=True, offered=[shown for _, shown in _case_offered(p, text)])
                return case_same_page(st, pid, text, {k: v for k, v in form.items() if k not in ("same",)})
            x = Not(text) if neg else text
        try:
            got = c.given(x, on=[src] if src else None, held=form.get("held") or None)
        except T.Incomplete as e:
            st.session.event("asked back", piece=pid, question=e.sentence)
            return case_page(st, pid, e.sentence)
        st.session.event("particular taken down", piece=pid, record=got.to_data(), text=c.say())
        if (st.case_number(pid, c) or 1) > 1:
            st.save_case(pid, c)
        return case_page(st, pid)

    def joint(self, st, path, form):
        ev = st.session.event
        if path == ["joint", "begin"]:
            a, b = st.pieces[form["a"]], st.pieces[form["b"]]
            j = Joint.begin(a, b, by=form.get("by", "").strip())
            jid = "j%d" % (len(st.joints) + 1)
            st.joints[jid] = j
            ev("joint begun", joint=jid, a=form["a"], b=form["b"], by=j.by)
            return joint_page(st, jid)
        jid = path[1]
        j = st.joints[jid]
        if path[2] == "correspond":
            ow, owin = None, None
            if form.get("ow_a"):
                ow, owin = Lit(form["ow_a"], True, True), "a"
            elif form.get("ow_b"):
                ow, owin = Lit(form["ow_b"], True, True), "b"
            carries = {"follows": [T.WHAT_FOLLOWS], "both": [T.WHAT_FOLLOWS, T.WHAT_BRINGS_ABOUT]}.get(form.get("carries"))
            try:
                c = j.correspond(a=Lit(form["a"], True, form.get("a_not") != "1"), b=Lit(form["b"], True, form.get("b_not") != "1"),
                                 how=form.get("how") or None, why=form.get("why", "").strip() or None,
                                 held=form.get("held") or None, carries=carries, only_when=ow, only_when_in=owin)
            except (T.Incomplete, ValueError, KeyError) as e:
                ev("asked back", joint=jid, question=getattr(e, "sentence", None) or str(e))
                return joint_page(st, jid, getattr(e, "sentence", None) or str(e))
            from . import sentences
            ev("correspondence taken down", joint=jid, record=c.to_data(), text=sentences.correspondence_say(j, c))
            return joint_page(st, jid)
        if path[2] == "confirm":
            j.confirm(by=form.get("by", "").strip())
            j.save(os.path.join(st.pieces_folder, jid + ".joint"))
            ev("joint confirmed", joint=jid, by=j.confirmed_by, text=j.say(), record=j.to_data())
            return page("Joint confirmed", pre(j.say()), st)
        return page("Not found", "")

    def ask(self, st, form):
        pid = form["piece"]
        p = st.pieces[pid]
        tpid, lit = _target(st, form["target"], form.get("target_not") == "1")
        if st.pieces[tpid] is not p:
            return ask_page(st, "That thing is not in the piece you stand in. A question is put in a piece's own notions.")
        f = form.get("form", "isitso")
        if f == "isitso":
            q = IsItSo(lit)
        elif f == "could":
            q = CouldItBe(lit)
        elif f in ("why", "whynot"):
            q = Why(lit, so=(f == "why"))
        elif f == "settle":
            q = WhatWouldSettle(lit)
        elif f == "account":
            q = WhatCouldAccountFor(lit)
        else:
            if not form.get("change"):
                return ask_page(st, "Choose the change for a 'what if' question.")
            _, ch = _target(st, form["change"], form.get("change_not") == "1")
            q = WhatIf(ch, about=lit)
        across = form.get("across") == "1"
        mine = st.cases.get(pid)
        chosen = form.get("case", "")
        if chosen:                                      # the case chosen
            cpid, _, ck = chosen.partition(":")
            cs = st.cases_of(cpid)
            if cpid != pid or not ck.isdigit() or not 1 <= int(ck) <= len(cs):
                msg = "That case is not a case of the piece you stand in. Choose one of its cases."
                st.session.event("asked back", piece=pid, question=msg)
                return ask_page(st, msg)
            mine = cs[int(ck) - 1]
        elif len(st.cases_of(pid)) > 1:
            msg = ("Say which case the question is asked of: the piece you stand in has %d cases. Choose one in the "
                   "list of cases, and ask again." % len(st.cases_of(pid)))
            st.session.event("asked back", piece=pid, question=msg)
            return ask_page(st, msg)
        if across:
            cases = [mine if q == pid else c for q, c in st.cases.items()]
            if mine is not None and pid not in st.cases:
                cases.append(mine)
        else:
            cases = [mine] if mine is not None else []
        from .xs_pages import record_own_answer, what_was_asked
        own = record_own_answer(st, pid, form)
        again = what_was_asked(st, pid, form, across, mine)
        a = st.body().ask(q, standing_in=p, case=cases or None, across=across)
        st.session.event("question asked", piece=pid, form=f, across=across, answer=a.record(), own_answer=own,
                         again=again, case=None if mine is None else {
                             "piece": pid, "number": st.case_number(pid, mine), "about": mine.about})
        return ask_page(st, a.say())


def _prev_of(s):
    """A statement's parts as the parts form holds them, for 'not quite'."""
    p = s.piece
    prev = {"holds": s.holds, "held": s.held, "src_list": list(s.on)}

    def put(name, lit):
        t = p.thing_of(lit.h)
        prev[name] = ("%s = %s" % (t.phrase, lit.v)) if t.values else t.phrase
        if not lit.pos:
            prev[name + "_not"] = "1"
    if s.kind in T.LIT_SIDED:
        for i, l in enumerate(s.this, 1):
            put("this_%d" % i, l)
        put("that_1", s.that[0])
    elif s.kind in T.MANY_SIDED:
        for i, l in enumerate(s.among, 1):
            put("among_%d" % i, l)
    else:
        prev["this_text"], prev["that_text"] = s.this, s.that
    own = tuple(getattr(s, "exception_own", ()) or ()) or ((None, None),) * len(s.exceptions)
    for i, ((e, u), (oh, of)) in enumerate(zip(s.exceptions, own), 1):
        put("except_%d" % i, e)
        prev["if_unknown_%d" % i] = u
        if oh:
            prev["except_holds_%d" % i] = oh
        if of:
            prev["except_held_%d" % i] = of
    return prev


def make_server(folder, port=0, timeout=REQUEST_TIMEOUT):
    """The page, on 127.0.0.1. `server.secret` is the secret every form carries, made here and kept nowhere else;
    a program that posts to the page itself (as the tests do) reads it from there. `timeout` is for the tests."""
    studio = Studio(folder)
    secret = secrets.token_urlsafe(32)
    handler = type("BoundHandler", (Handler,), {"studio": studio, "secret": secret, "timeout": timeout})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.studio = studio
    server.secret = secret
    return server
