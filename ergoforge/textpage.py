# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""A plain-text client for the guided page: what a person would see of it, as text, and what a person could do on it,
by typed commands. Nothing more.

    python -m ergoforge.textpage --url http://127.0.0.1:PORT/          at a terminal
    python -m ergoforge.textpage --serve --folder PATH                 the same, starting the page itself
    python -m ergoforge.textpage --url URL --answers FILE              commands from a file
    python -m ergoforge.textpage --state FILE --url URL --begin        one command per call: the first screen
    python -m ergoforge.textpage --state FILE --do "COMMAND"           ... and each command after it

It shows no field name, no hidden value and no link target, and adds no help of its own. It opens no connection
except to the address given, on this machine.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time
import http.client
import urllib.parse
from html.parser import HTMLParser


BLOCKS = {"p", "div", "ul", "ol", "li", "h1", "h2", "h3", "h4", "pre", "form", "br", "table", "tr", "hr", "body"}
DOTS = "." * 60


# ---------------------------------------------------------------- the client's one door to the page
# The client's connection is made in this module. It reaches a page on this machine
# only; every other address is refused before anything is opened.

LOCAL_HOSTS = ("127.0.0.1", "localhost")


def page_origin(url):
    """The (host, port) of an address of a page on this machine. Any other address is refused."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "http" or u.hostname not in LOCAL_HOSTS:
        raise ValueError("Only a page on this machine can be opened (an address such as http://127.0.0.1:8765/).")
    return (u.hostname, u.port or 80)


def page_join(current, href, origin):
    """The address a link or a form's target leads to, from the page at `current`. Refused if it leads elsewhere."""
    url = urllib.parse.urljoin(current, href or current)
    if page_origin(url) != tuple(origin):
        raise ValueError("That leads away from the page given, and is not opened.")
    return url.split("#", 1)[0]


def page_fetch(url, origin, pairs=None, method="GET"):
    """Fetch a page of the address given: (status, text). With `pairs`, send them as a browser sends a form."""
    if page_origin(url) != tuple(origin):
        raise ValueError("That leads away from the page given, and is not opened.")
    u = urllib.parse.urlsplit(url)
    target = (u.path or "/") + ("?" + u.query if u.query else "")
    body, headers = None, {}
    if pairs is not None:
        data = urllib.parse.urlencode(list(pairs))
        if method.upper() == "POST":
            # the page takes a form only from its own origin, which a browser names in Origin
            own = "http://%s" % origin[0] + ("" if origin[1] == 80 else ":%d" % origin[1])
            body, headers = data.encode("utf-8"), {"Content-Type": "application/x-www-form-urlencoded", "Origin": own}
        else:
            target = (u.path or "/") + "?" + data
    conn = http.client.HTTPConnection(origin[0], origin[1])
    try:
        conn.request(method.upper() if pairs is not None else "GET", target, body=body, headers=headers)
        r = conn.getresponse()
        return r.status, r.read().decode("utf-8", errors="replace")
    finally:
        conn.close()


# ---------------------------------------------------------------- reading a page

class Control:
    """One form control as the page holds it."""

    def __init__(self, kind, name, value, form):
        self.kind, self.name, self.value, self.form = kind, name, value, form
        self.checked = False
        self.options = []           # for a list: (value, text, selected)
        self.text = ""              # for a button
        self.field = None           # the number of the field it belongs to; None for a hidden one


class Field:
    """What a person sees and works: a box, a tick box, a choice of round buttons, a list, or a button."""

    def __init__(self, number, kind, form, label):
        self.number, self.kind, self.form, self.label = number, kind, form, label
        self.controls = []          # a choice has one control per option; the others have one


class Form:
    def __init__(self, index, method, action):
        self.index, self.method, self.action = index, (method or "get").lower(), action
        self.controls = []


class Page(HTMLParser):
    """A page read into what is shown (items, in the page's order), its fields, its forms and its links."""

    def __init__(self, url, text):
        super().__init__(convert_charrefs=True)
        self.url, self.html = url, text
        self.title = ""
        self.items = []             # ("title"|"h1".."h4"|"p"|"li"|"pre"|"dots", text) or ("field", n) or ("option", n, k)
        self.fields, self.forms, self.links = [], [], []
        self._buf, self._li = [], False
        self._head = None
        self._in = None             # "title", "style", "script", "pre", "textarea", "option", "button"
        self._raw = []
        self._label = None          # [text pieces, controls] while inside a label
        self._form = None
        self._select = None
        self._control = None
        self._link = None
        self._groups = {}           # (form index, name) -> field of round buttons
        self.feed(text)
        self.close()
        self._flush()

    # where inline text goes
    def _out(self):
        return self._label[0] if self._label is not None else self._buf

    def _flush(self):
        t = " ".join("".join(self._buf).split())
        self._buf = []
        if t:
            self.items.append(("li" if self._li else (self._head or "p"), t))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self._in in ("textarea", "option", "button", "title", "style", "script"):
            return
        if tag in ("title", "style", "script"):
            self._in, self._raw = tag, []
            return
        if tag in BLOCKS and self._label is None:
            self._flush()
            if tag == "li":
                self._li = True
            elif tag in ("h1", "h2", "h3", "h4"):
                self._head = tag
            elif tag == "pre":
                self._in, self._raw = "pre", []
            elif tag == "form":
                self._form = Form(len(self.forms), a.get("method"), a.get("action"))
                self.forms.append(self._form)
                self.items.append(("dots", DOTS))
            return
        if tag == "label":
            self._flush()
            self._label = [[], []]
        elif tag == "b" or tag == "strong":
            self._out().append("*")
        elif tag == "i" or tag == "em":
            self._out().append("_")
        elif tag == "a" and a.get("href") is not None:
            self._link = a.get("href")
        elif tag == "input":
            self._input(a)
        elif tag == "textarea":
            self._control = self._new_control("lines", a.get("name"), "")
            self._in, self._raw = "textarea", []
        elif tag == "select":
            self._select = self._new_control("list", a.get("name"), None)
        elif tag == "option" and self._select is not None:
            self._in, self._raw = "option", []
            self._option = (a.get("value"), "selected" in a)
        elif tag == "button":
            c = self._new_control("button", a.get("name"), a.get("value", ""))
            c.type = (a.get("type") or "submit").lower()
            self._control = c
            self._in, self._raw = "button", []

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self._in in ("title", "style", "script") and tag == self._in:
            if tag == "title":
                self.title = " ".join("".join(self._raw).split())
            self._in = None
            return
        if self._in == "pre" and tag == "pre":
            self.items.append(("pre", "".join(self._raw).strip("\n")))
            self._in = None
            return
        if self._in == "textarea" and tag == "textarea":
            v = "".join(self._raw)
            self._control.value = v[1:] if v.startswith("\n") else v
            self._in = None
            self._place(self._control)
            return
        if self._in == "option" and tag == "option":
            text = " ".join("".join(self._raw).split())
            value, sel = self._option
            self._select.options.append((text if value is None else value, text, sel))
            self._in = None
            return
        if self._in == "button" and tag == "button":
            self._control.text = " ".join("".join(self._raw).split())
            self._in = None
            if self._control.type != "button":
                self._place(self._control)
            return
        if self._in is not None:
            return
        if tag == "select" and self._select is not None:
            c, self._select = self._select, None
            self._place(c)
        elif tag == "label" and self._label is not None:
            words, controls = self._label
            self._label = None
            text = " ".join("".join(words).split())
            if not controls:
                if text:
                    self.items.append(("p", text))
            for i, c in enumerate(controls):
                self._emit(c, text if i == 0 else "")
        elif tag == "b" or tag == "strong":
            self._out().append("*")
        elif tag == "i" or tag == "em":
            self._out().append("_")
        elif tag == "a" and self._link is not None:
            self.links.append(self._link)
            self._out().append(" [link %d]" % len(self.links))
            self._link = None
        elif tag in BLOCKS and self._label is None:
            self._flush()
            if tag == "li":
                self._li = False
            elif tag in ("h1", "h2", "h3", "h4"):
                self._head = None
            elif tag == "form" and self._form is not None:
                self.items.append(("dots", DOTS))
                self._form = None

    def handle_data(self, data):
        if self._in is not None:
            if self._in in ("style", "script"):
                return
            self._raw.append(data)
            return
        self._out().append(data)

    # controls
    def _new_control(self, kind, name, value):
        c = Control(kind, name, value, self._form.index if self._form is not None else None)
        if self._form is not None:
            self._form.controls.append(c)
        return c

    def _input(self, a):
        t = (a.get("type") or "text").lower()
        if t == "hidden":
            self._new_control("hidden", a.get("name"), a.get("value", ""))
            return
        if t in ("submit", "image"):
            c = self._new_control("button", a.get("name"), a.get("value", ""))
            c.text, c.type = a.get("value", "Submit"), "submit"
            self._place(c)
            return
        if t in ("radio", "checkbox"):
            c = self._new_control("choice" if t == "radio" else "tick", a.get("name"), a.get("value", "on"))
            c.checked = "checked" in a
        else:
            c = self._new_control("line", a.get("name"), a.get("value", ""))
        self._place(c)

    def _place(self, c):
        """A control is shown where it stands: at the end of its label, or at once if it has none."""
        if self._label is not None:
            self._label[1].append(c)
        else:
            self._flush()
            self._emit(c, "")

    def _emit(self, c, label):
        if c.kind == "choice":
            key = (c.form, c.name)
            f = self._groups.get(key)
            if f is None:
                f = self._field("choice", c.form, "")
                self._groups[key] = f
                self.items.append(("field", f.number))
            f.controls.append(c)
            c.field = f.number
            c.text = label
            self.items.append(("option", f.number, len(f.controls) - 1))
            return
        f = self._field(c.kind, c.form, label)
        f.controls.append(c)
        c.field = f.number
        self.items.append(("field", f.number))

    def _field(self, kind, form, label):
        f = Field(len(self.fields) + 1, kind, form, label)
        self.fields.append(f)
        return f

    def field(self, n):
        return self.fields[n - 1] if 1 <= n <= len(self.fields) else None

    def defaults(self):
        """What each field holds as the page sets it."""
        v = {}
        for f in self.fields:
            c = f.controls[0]
            if f.kind in ("line", "lines"):
                v[f.number] = c.value
            elif f.kind == "tick":
                v[f.number] = c.checked
            elif f.kind == "choice":
                chosen = [i for i, x in enumerate(f.controls) if x.checked]
                v[f.number] = chosen[-1] if chosen else None
            elif f.kind == "list":
                sel = [i for i, o in enumerate(c.options) if o[2]]
                v[f.number] = sel[-1] if sel else (0 if c.options else None)
        return v


# ---------------------------------------------------------------- showing it

def field_lines(page, values, n, with_options=True):
    f = page.field(n)
    v = values.get(n)
    lab = (f.label + " ") if f.label else ""
    if f.kind == "line":
        box = '[box for one line: "%s"]' % v if v else "[box for one line, empty]"
        return ["[%d] %s%s" % (n, lab, box)]
    if f.kind == "lines":
        if not v:
            return ["[%d] %s[box for several lines, empty]" % (n, lab)]
        return ["[%d] %s[box for several lines, holding:]" % (n, lab)] + ["        " + x for x in v.splitlines()]
    if f.kind == "tick":
        return ["[%d] [%s] %s(tick box)" % (n, "x" if v else " ", lab)]
    if f.kind == "button":
        return ["[%d] [button: %s]" % (n, f.controls[0].text)]
    if f.kind == "list":
        opts = f.controls[0].options
        shown = opts[v][1] if v is not None and opts else ""
        out = ["[%d] %s[list; showing: %s]" % (n, lab, shown)]
        if with_options:
            out += ["    %d.%d %s" % (n, k + 1, o[1]) for k, o in enumerate(opts)]
        return out
    if f.kind == "choice":
        out = ["[%d] choose one:" % n]
        if with_options:
            out += [option_line(page, values, n, k) for k in range(len(f.controls))]
        return out
    return ["[%d]" % n]


def option_line(page, values, n, k):
    f = page.field(n)
    return "    %d.%d (%s) %s" % (n, k + 1, "o" if values.get(n) == k else " ", f.controls[k].text)


def render(page, values):
    out = []
    if page.title:
        out += ["Page: %s" % page.title, ""]
    prev = None
    for it in page.items:
        kind = it[0]
        if prev == "li" and kind != "li":
            out.append("")
        prev = kind
        if kind in ("h1", "h2", "h3", "h4"):
            under = {"h1": "=", "h2": "-", "h3": "~", "h4": "~"}[kind]
            out += [it[1], under * len(it[1]), ""]
        elif kind == "p":
            out += [it[1], ""]
        elif kind == "li":
            out += ["- " + it[1]]
        elif kind == "pre":
            out += [""] + ["    " + x for x in it[1].split("\n")] + [""]
        elif kind == "dots":
            out += [it[1]]
        elif kind == "field":
            f = page.field(it[1])
            out += field_lines(page, values, it[1], with_options=(f.kind == "list"))
        elif kind == "option":
            out += [option_line(page, values, it[1], it[2])]
    # tidy blank lines: no more than one in a row
    tidy = []
    for line in out:
        if line == "" and tidy and tidy[-1] == "":
            continue
        tidy.append(line)
    return "\n".join(tidy).strip("\n") + "\n"


# ---------------------------------------------------------------- the transcript

class Transcript:
    def __init__(self, path):
        self.path = path
        if path:
            d = os.path.dirname(os.path.abspath(path))
            os.makedirs(d, exist_ok=True)

    def write(self, what, text):
        if not self.path:
            return
        stamp = datetime.datetime.now().isoformat(timespec="seconds")
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write("--- %s %s ---\n%s\n" % (stamp, what, text.rstrip("\n")))


# ---------------------------------------------------------------- doing things on it

class TextPage:
    """The client: the page in front of the person, what they have typed into it, and the pages behind it."""

    def __init__(self, url, transcript=None):
        self.start = url
        self.origin = page_origin(url)
        self.page = None
        self.status = None          # the status of the last page fetched (not shown; a browser does not show it)
        self.values = {}
        self.history = []           # earlier pages: (url, text)
        self.last_form = None
        self.transcript = transcript if isinstance(transcript, Transcript) else Transcript(transcript)

    # state kept between calls (turn by turn)
    def to_state(self):
        return {"start": self.start, "url": self.page.url if self.page else None,
                "html": self.page.html if self.page else None,
                "values": {str(k): v for k, v in self.values.items()}, "history": self.history,
                "last_form": self.last_form, "transcript": self.transcript.path}

    @classmethod
    def from_state(cls, st):
        tp = cls(st["start"], st.get("transcript"))
        if st.get("html") is not None:
            tp.page = Page(st["url"], st["html"])
            tp.values = {int(k): v for k, v in st["values"].items()}
        tp.history = [tuple(h) for h in st.get("history", [])]
        tp.last_form = st.get("last_form")
        return tp

    # what is shown
    def screen(self):
        return render(self.page, self.values)

    def _arrive(self, url, text, keep=True):
        if keep and self.page is not None:
            self.history.append((self.page.url, self.page.html))
        self.page = Page(url, text)
        self.values = self.page.defaults()
        self.last_form = None
        return self.screen()

    def open(self, url=None):
        url = page_join(self.start, url or self.start, self.origin)
        self.status, text = page_fetch(url, self.origin)
        return self._arrive(url, text)

    def typed(self, line):
        """Do one typed command. Returns (what is shown in reply, whether to go on). The transcript gets both."""
        self.transcript.write("typed", line)
        shown, go_on = self._do(line)
        self.transcript.write("shown", shown)
        return shown, go_on

    def show_first(self, url=None):
        shown = self.open(url)
        self.transcript.write("shown", shown)
        return shown

    def _do(self, line):
        line = line.strip()
        if not line:
            return "", True
        if line == "quit":
            return "Ended.\n", False
        if self.page is None:
            return "There is no page open.\n", True
        if line == "show":
            return self.screen(), True
        if line == "back":
            if not self.history:
                return "There is no page to go back to.\n", True
            url, text = self.history.pop()
            return self._arrive(url, text, keep=False), True
        if line == "send":
            return self._send(), True
        m = re.match(r"^go\s+(\d+)$", line)
        if m:
            k = int(m.group(1))
            if not 1 <= k <= len(self.page.links):
                return "There is no link %d on this page.\n" % k, True
            try:
                url = page_join(self.page.url, self.page.links[k - 1], self.origin)
            except ValueError as e:
                return str(e) + "\n", True
            self.status, text = page_fetch(url, self.origin)
            return self._arrive(url, text), True
        m = re.match(r"^(\d+)(?:\.(\d+))?(?:\s+(.*))?$", line, re.S)
        if m:
            return self._field(int(m.group(1)), m.group(2), m.group(3)), True
        return ("That is not a command. The commands are: a field's number, followed by what to put in it; send; "
                "go and a link's number; back; show; quit.\n"), True

    def _field(self, n, dotted, rest):
        f = self.page.field(n)
        if f is None:
            return "There is no field %d on this page.\n" % n
        if dotted is not None:
            if rest is not None:
                return "Type %d.%s alone, or %d %s.\n" % (n, dotted, n, dotted)
            rest = dotted
        if f.kind == "button":
            if rest is not None:
                return "Field %d is a button; type its number alone to press it.\n" % n
            return self._press(f)
        if f.kind == "tick":
            if rest is not None:
                return "Field %d is a tick box; type its number alone to tick or untick it.\n" % n
            self.values[n] = not self.values.get(n)
        elif f.kind in ("choice", "list"):
            count = len(f.controls) if f.kind == "choice" else len(f.controls[0].options)
            if rest is None or not rest.strip().isdigit() or not 1 <= int(rest) <= count:
                return "Field %d takes the number of one of its choices, from 1 to %d.\n" % (n, count)
            self.values[n] = int(rest) - 1
        else:
            text = unescape(rest or "")
            if f.kind == "line":
                text = text.replace("\r", "").replace("\n", "")
            self.values[n] = text
        if f.form is not None:
            self.last_form = f.form
        return "\n".join(field_lines(self.page, self.values, n)) + "\n"

    def _send(self):
        if self.last_form is None:
            return "Nothing has been typed into a form yet. Type the number of the button you mean.\n"
        buttons = [f for f in self.page.fields if f.kind == "button" and f.form == self.last_form]
        if len(buttons) != 1:
            return ("That form has %s. Type the number of the button you mean.\n"
                    % ("no button" if not buttons else "more than one button"))
        return self._press(buttons[0])

    def _press(self, button):
        form = self.page.forms[button.form] if button.form is not None else None
        if form is None:
            return "That button belongs to no form, and does nothing.\n"
        pressed = button.controls[0]
        pairs = []
        for c in form.controls:
            if not c.name and c is not pressed:
                continue
            if c.kind == "hidden":
                pairs.append((c.name, c.value))
            elif c.kind == "line":
                pairs.append((c.name, self.values.get(c.field, "")))
            elif c.kind == "lines":
                v = self.values.get(c.field, "").replace("\r\n", "\n").replace("\n", "\r\n")
                pairs.append((c.name, v))
            elif c.kind == "tick":
                if self.values.get(c.field):
                    pairs.append((c.name, c.value))
            elif c.kind == "choice":
                f = self.page.field(c.field)
                k = self.values.get(c.field)
                if k is not None and f.controls[k] is c:
                    pairs.append((c.name, c.value))
            elif c.kind == "list":
                k = self.values.get(c.field)
                if k is not None and c.options:
                    pairs.append((c.name, c.options[k][0]))
            elif c.kind == "button":
                if c is pressed and c.name:
                    pairs.append((c.name, c.value))
        try:
            url = page_join(self.page.url, form.action or self.page.url, self.origin)
        except ValueError as e:
            return str(e) + "\n"
        self.status, text = page_fetch(url, self.origin, pairs, form.method)
        return self._arrive(url, text)


def unescape(s):
    """In a command, \\n stands for a line break and \\\\ for a backslash."""
    out, i = [], 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] in "n\\":
            out.append("\n" if s[i + 1] == "n" else "\\")
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


# ---------------------------------------------------------------- the three ways of driving it

def _print(text):
    sys.stdout.write(text)
    sys.stdout.flush()


def run_lines(tp, lines, echo):
    """At a terminal (echo False: the person's typing is already on the screen) or from a file of commands."""
    for line in lines:
        line = line.rstrip("\r\n")
        if echo:
            _print("> %s\n" % line)
        shown, go_on = tp.typed(line)
        _print(shown)
        if not go_on:
            return


def _terminal_lines():
    while True:
        try:
            yield input("> ")
        except EOFError:
            return


def _serve_here(folder, port):
    from .web import make_server
    server = make_server(folder, port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d/" % server.server_address[1]


def _serve_apart(folder, port, log):
    """Start the page as a process of its own that outlives this call (turn by turn). Its address and process id."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, PYTHONPATH=root + os.pathsep + os.environ.get("PYTHONPATH", ""))
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200      # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    with open(log, "w", encoding="utf-8") as out:
        pr = subprocess.Popen([sys.executable, "-B", "-m", "ergoforge", "--port", str(port), "--folder", folder],
                              stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, **kw)
    for _ in range(300):
        with open(log, encoding="utf-8") as f:
            m = re.search(r"(http://127\.0\.0\.1:\d+/)", f.read())
        if m:
            return m.group(1), pr.pid
        if pr.poll() is not None:
            break
        time.sleep(0.1)
    raise SystemExit("The page did not start; see %s" % log)


def _stop(pid):
    import signal
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m ergoforge.textpage",
                                 description="The guided page as plain text. How to operate it: TEXTPAGE.md.")
    ap.add_argument("--url", help="the address of the page, on this machine")
    ap.add_argument("--serve", action="store_true", help="start the page itself")
    ap.add_argument("--folder", help="with --serve: where the page keeps its work")
    ap.add_argument("--port", type=int, default=0, help="with --serve: the port (any free one if not given)")
    ap.add_argument("--transcript", help="the transcript file (default: textpage-transcript-<time>.txt here)")
    ap.add_argument("--answers", help="a file of commands, one to a line")
    ap.add_argument("--state", help="turn by turn: the file that keeps the state between calls")
    ap.add_argument("--begin", action="store_true", help="turn by turn: open the page and show the first screen")
    ap.add_argument("--do", dest="do", help="turn by turn: one command")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")

    if args.state:                                   # turn by turn
        if args.begin:
            url, pid = args.url, None
            if args.serve:
                if not args.folder:
                    ap.error("--serve needs --folder")
                url, pid = _serve_apart(os.path.abspath(args.folder), args.port, args.state + ".page-log.txt")
            if not url:
                ap.error("--begin needs --url, or --serve with --folder")
            tp = TextPage(url, args.transcript or args.state + ".transcript.txt")
            _print(tp.show_first())
            st = tp.to_state()
            st["served"] = pid
            _save(args.state, st)
            return 0
        if args.do is None:
            ap.error("turn by turn needs --begin or --do")
        if not os.path.exists(args.state):
            ap.error("there is no state file %s; begin with --begin" % args.state)
        with open(args.state, encoding="utf-8") as f:
            st = json.load(f)
        tp = TextPage.from_state(st)
        shown, go_on = tp.typed(args.do)
        _print(shown)
        new = tp.to_state()
        new["served"] = st.get("served")
        if not go_on and st.get("served"):
            _stop(st["served"])
            new["served"] = None
        _save(args.state, new)
        return 0

    server = None
    url = args.url
    if args.serve:
        if not args.folder:
            ap.error("--serve needs --folder")
        server, url = _serve_here(os.path.abspath(args.folder), args.port)
        _print("The page is at %s\n" % url)
    if not url:
        ap.error("give --url, or --serve with --folder")
    tp = TextPage(url, args.transcript or os.path.abspath("textpage-transcript-%s.txt" % stamp))
    try:
        _print(tp.show_first())
        if args.answers:
            with open(args.answers, encoding="utf-8") as f:
                run_lines(tp, f.read().splitlines(), echo=True)
        elif sys.stdin.isatty():
            run_lines(tp, _terminal_lines(), echo=False)
        else:
            run_lines(tp, sys.stdin, echo=True)
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
    return 0


def _save(path, st):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, path)


if __name__ == "__main__":
    sys.exit(main())
