# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The local page refuses what does not come from itself.

Requests are written byte by byte on a socket, so that a header can be left out, a host named that a browser would
not name, and a request stopped part way.
"""
import html
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import ergoforge as ef                                  # noqa: E402
from ergoforge import web                               # noqa: E402
from ergoforge.web import make_server                   # noqa: E402

BEGIN = {"about": "the garden", "by": "a gardener", "leaving_out": "", "complete": "", "sources": "the manual"}


class Served(unittest.TestCase):
    TIMEOUT = 30                       # far longer than any wait of these tests, so a reply never comes from it

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = make_server(self.tmp.name, 0, timeout=self.TIMEOUT)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]
        self.own = "http://127.0.0.1:%d" % self.port

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    # ---------------------------------------------------------------- talking to the page

    def raw(self, data, wait=5.0):
        """Send bytes; (status, headers text, body text) of the reply, or None if none came within `wait`."""
        s = socket.create_connection(("127.0.0.1", self.port))
        s.settimeout(wait)
        try:
            s.sendall(data)
            got = b""
            while True:
                try:
                    b = s.recv(65536)
                except socket.timeout:
                    return None
                except ConnectionError:
                    break
                if not b:
                    break
                got += b
        finally:
            s.close()
        head, _, body = got.partition(b"\r\n\r\n")
        lines = head.decode("latin-1").split("\r\n")
        return int(lines[0].split()[1]), "\r\n".join(lines[1:]), body.decode("utf-8")

    def get(self, path="/", host=None, headers=()):
        hs = ["Host: %s" % (host or "127.0.0.1:%d" % self.port)] + list(headers)
        return self.raw(("GET %s HTTP/1.0\r\n%s\r\n\r\n" % (path, "\r\n".join(hs))).encode("latin-1"))

    def post(self, path, data, host=None, origin="own", referer=None, secret="own", extra=()):
        pairs = list(data.items())
        if secret == "own":
            pairs.append((web.SECRET_FIELD, self.server.secret))
        elif isinstance(secret, (list, tuple)):
            pairs += [(web.SECRET_FIELD, x) for x in secret]
        elif secret is not None:
            pairs.append((web.SECRET_FIELD, secret))
        body = urllib.parse.urlencode(pairs).encode("utf-8")
        hs = ["Host: %s" % (host or "127.0.0.1:%d" % self.port),
              "Content-Type: application/x-www-form-urlencoded", "Content-Length: %d" % len(body)]
        if origin is not None:
            hs.append("Origin: %s" % (self.own if origin == "own" else origin))
        if referer is not None:
            hs.append("Referer: %s" % referer)
        hs += list(extra)
        return self.raw(("POST %s HTTP/1.0\r\n%s\r\n\r\n" % (path, "\r\n".join(hs))).encode("latin-1") + body)

    def pieces(self):
        return [p.about for p in self.server.studio.pieces.values()]

    def assertRefused(self, got, code, sentence):
        self.assertIsNotNone(got)
        self.assertEqual(got[0], code)
        self.assertIn("<h1>Refused</h1>", got[2])
        self.assertIn(html.escape(sentence), got[2])


class HostChecked(Served):
    def test_a_foreign_host_is_refused(self):
        for host in ("evil.example", "evil.example:%d" % self.port, "127.0.0.1:%d" % (self.port + 1), "127.0.0.1",
                     "192.168.1.5:%d" % self.port):
            with self.subTest(host=host):
                self.assertRefused(self.get(host=host), 403, web.REFUSED["host"])
                self.assertRefused(self.post("/piece/begin", BEGIN, host=host, origin="http://" + host), 403,
                                   web.REFUSED["host"])
        self.assertEqual(self.pieces(), [])

    def test_the_page_s_own_names_are_served(self):
        for host in ("127.0.0.1:%d" % self.port, "localhost:%d" % self.port, "LOCALHOST:%d" % self.port):
            with self.subTest(host=host):
                got = self.get(host=host)
                self.assertEqual(got[0], 200)
                self.assertIn("A practitioner", got[2])
        got = self.post("/piece/begin", BEGIN, host="localhost:%d" % self.port,
                        origin="http://localhost:%d" % self.port)
        self.assertEqual(got[0], 200)
        self.assertEqual(self.pieces(), ["the garden"])

    def test_a_get_sent_from_another_site_is_refused(self):
        self.assertRefused(self.get(headers=["Sec-Fetch-Site: cross-site"]), 403, web.REFUSED["site"])
        self.assertRefused(self.get(headers=["Sec-Fetch-Site: same-site"]), 403, web.REFUSED["site"])
        self.assertRefused(self.get(headers=["Referer: http://evil.example/page"]), 403, web.REFUSED["site"])
        self.assertEqual(self.get(headers=["Sec-Fetch-Site: same-origin"])[0], 200)
        self.assertEqual(self.get(headers=["Sec-Fetch-Site: none"])[0], 200)
        self.assertEqual(self.get(headers=["Referer: %s/ask" % self.own])[0], 200)


class OriginChecked(Served):
    def test_a_foreign_or_missing_origin_is_refused(self):
        for origin in ("http://evil.example", "null", "https://127.0.0.1:%d" % self.port,
                       "http://127.0.0.1:%d" % (self.port + 1), "http://localhost:%d" % self.port):
            with self.subTest(origin=origin):
                self.assertRefused(self.post("/piece/begin", BEGIN, origin=origin), 403, web.REFUSED["site"])
        self.assertRefused(self.post("/piece/begin", BEGIN, origin=None), 403, web.REFUSED["site"])
        self.assertRefused(self.post("/piece/begin", BEGIN, origin=None, referer="http://evil.example/"), 403,
                           web.REFUSED["site"])
        self.assertEqual(self.pieces(), [])

    def test_the_own_origin_with_the_secret_is_taken(self):
        got = self.post("/piece/begin", BEGIN)
        self.assertEqual(got[0], 200)
        self.assertIn("What do you know about this?", got[2])
        self.assertEqual(self.pieces(), ["the garden"])

    def test_a_referer_of_the_own_origin_stands_for_a_missing_origin(self):
        got = self.post("/piece/begin", BEGIN, origin=None, referer=self.own + "/")
        self.assertEqual(got[0], 200)
        self.assertEqual(self.pieces(), ["the garden"])


class SecretChecked(Served):
    def test_no_secret_a_wrong_one_or_two_are_refused(self):
        wrong = self.server.secret[:-1] + ("A" if self.server.secret[-1] != "A" else "B")
        for secret in (None, "", wrong, "x" * 200, "\u00e9t\u00e9", [self.server.secret, wrong],
                       [self.server.secret, self.server.secret]):
            with self.subTest(secret=secret):
                self.assertRefused(self.post("/piece/begin", BEGIN, secret=secret), 403, web.REFUSED["secret"])
        self.assertEqual(self.pieces(), [])

    def test_every_form_of_every_page_carries_the_secret(self):
        self.post("/piece/begin", BEGIN)
        for path in ("/", "/piece/p1/know", "/piece/p1/case", "/piece/p1/whole", "/ask", "/joint", "/sheet"):
            with self.subTest(path=path):
                text = self.get(path)[2]
                forms = text.count("<form")
                self.assertGreater(forms, 0)
                self.assertEqual(text.count('<input type="hidden" name="%s" value="%s">' % (
                    web.SECRET_FIELD, self.server.secret)), forms)

    def test_each_server_has_its_own_secret_and_it_is_not_recorded(self):
        other = make_server(self.tmp.name, 0)
        try:
            self.assertNotEqual(other.secret, self.server.secret)
            self.assertGreaterEqual(len(self.server.secret), 40)
        finally:
            other.server_close()
        self.post("/piece/begin", BEGIN)
        self.post("/piece/p1/know", {"said": "rain wets the lawn"})
        with open(self.server.studio.session.path, encoding="utf-8") as f:
            record = f.read()
        self.assertNotIn(self.server.secret, record)
        self.assertNotIn(web.SECRET_FIELD, record)


class SizeLimited(Served):
    def test_a_body_over_the_limit_is_refused_before_it_is_read(self):
        head = ("POST /piece/begin HTTP/1.0\r\nHost: 127.0.0.1:%d\r\nOrigin: %s\r\n"
                "Content-Type: application/x-www-form-urlencoded\r\nContent-Length: %d\r\n\r\n")
        t = time.time()
        # not one byte of the body is sent: a page that tried to read it would wait for the timeout of 30 seconds
        got = self.raw((head % (self.port, self.own, web.MAX_BODY + 1)).encode("latin-1"), wait=10)
        self.assertRefused(got, 413, web.REFUSED["too long"])
        self.assertLess(time.time() - t, 5)
        got = self.raw((head % (self.port, self.own, 10 ** 12)).encode("latin-1"), wait=10)
        self.assertRefused(got, 413, web.REFUSED["too long"])
        self.assertEqual(self.pieces(), [])

    def test_the_limit_and_lengths_that_cannot_be_read(self):
        self.assertEqual(web.MAX_BODY, 1024 * 1024)
        base = "POST /piece/begin HTTP/1.0\r\nHost: 127.0.0.1:%d\r\nOrigin: %s\r\n" % (self.port, self.own)
        self.assertRefused(self.raw((base + "\r\n").encode("latin-1")), 411, web.REFUSED["length"])
        self.assertRefused(self.raw((base + "Content-Length: abc\r\n\r\n").encode("latin-1")), 400,
                           web.REFUSED["unreadable"])
        self.assertRefused(self.raw((base + "Content-Length: -5\r\n\r\n").encode("latin-1")), 400,
                           web.REFUSED["unreadable"])
        self.assertRefused(self.raw((base + "Transfer-Encoding: chunked\r\n\r\n").encode("latin-1")), 411,
                           web.REFUSED["length"])
        bad = b"about=\xff\xfe"
        self.assertRefused(self.raw((base + "Content-Length: %d\r\n\r\n" % len(bad)).encode("latin-1") + bad), 400,
                           web.REFUSED["unreadable"])
        self.assertEqual(self.pieces(), [])

    def test_a_body_at_the_limit_is_read(self):
        filler = "x" * (web.MAX_BODY - 2000)
        got = self.post("/helper", {"what": filler, "touched": ""})
        self.assertEqual(got[0], 200)
        self.assertIn("The helper's intervention is recorded", got[2])


class TimeLimited(Served):
    TIMEOUT = 1

    def test_the_default_is_the_stated_one(self):
        self.assertEqual(web.REQUEST_TIMEOUT, 10)
        server = make_server(self.tmp.name, 0)
        try:
            self.assertEqual(server.RequestHandlerClass.timeout, web.REQUEST_TIMEOUT)
        finally:
            server.server_close()

    def _dropped_after(self, data):
        s = socket.create_connection(("127.0.0.1", self.port))
        s.settimeout(10)
        t = time.time()
        try:
            s.sendall(data)
            try:
                got = s.recv(65536)
            except ConnectionError:
                got = b""
        finally:
            s.close()
        return got, time.time() - t

    def test_a_stalled_request_is_dropped_at_the_timeout(self):
        stalls = {
            "in its request line": b"POST /piece/beg",
            "in its headers": ("POST /piece/begin HTTP/1.0\r\nHost: 127.0.0.1:%d\r\nOrigin: %s\r\n"
                               % (self.port, self.own)).encode("latin-1"),
            "in its body": ("POST /piece/begin HTTP/1.0\r\nHost: 127.0.0.1:%d\r\nOrigin: %s\r\n"
                            "Content-Length: 500\r\n\r\nabout=the+gar" % (self.port, self.own)).encode("latin-1"),
        }
        for where, data in stalls.items():
            with self.subTest(stalled=where):
                done = {}

                def stall():
                    done["got"], done["after"] = self._dropped_after(data)
                th = threading.Thread(target=stall)
                th.start()
                time.sleep(0.2)
                # meanwhile the page serves another request
                self.assertEqual(self.get()[0], 200)
                th.join(15)
                self.assertFalse(th.is_alive())
                self.assertEqual(done["got"], b"", where)
                self.assertGreaterEqual(done["after"], 0.9)
                self.assertLess(done["after"], 8)
        self.assertEqual(self.pieces(), [])


HOSTILE = '<script>alert(1)</script>"\'&x'


class Escaping(Served):
    """Every kind of field the page writes back, given a hostile string, comes back escaped."""

    def assertSafe(self, text, where):
        self.assertNotIn("<script>", text, where)
        self.assertNotIn('"\'&x', text, where)

    def test_hostile_strings_come_back_escaped(self):
        h = HOSTILE
        pages = []

        def keep(got, where):
            self.assertIsNotNone(got, where)
            pages.append((where, got[2]))
            return got[2]
        keep(self.post("/piece/begin", {"about": "about " + h, "by": "by " + h, "leaving_out": "out " + h,
                                        "complete": "complete " + h, "sources": "source " + h}), "begin")
        keep(self.post("/piece/p1/know", {"said": "said " + h}), "said")
        keep(self.post("/piece/p1/valued", {"phrase": "thing " + h, "values": "value " + h + "\nother"}), "values")
        keep(self.post("/piece/p1/kind", {"said": "said " + h, "kind": ef.FOLLOWS_FROM}), "kind")
        keep(self.post("/piece/p1/parts", {"kind": ef.FOLLOWS_FROM, "said": "said " + h, "revise": "",
                                           "this_1": "when " + h, "that_1": "then " + h, "holds": ef.ALWAYS,
                                           "held": ef.SURE, "new_source": "new source " + h}), "parts")
        keep(self.post("/piece/p1/same", {"same_0": "new", "same_1": "new", "short_0": "short " + h,
                                          "short_1": "other " + h}), "same")
        keep(self.post("/piece/p1/none", {"text": "own words " + h, "what": "what " + h, "about": ""}), "none")
        keep(self.post("/piece/p1/given", {"case_about": "case " + h, "other": "fact " + h, "so": "yes",
                                           "new_source": "case source " + h, "held": ef.SURE}), "given")
        keep(self.post("/piece/p1/case_new", {"case_about_new": "second case " + h}), "case_new")
        keep(self.post("/helper", {"what": "helper " + h, "touched": ""}), "helper")
        keep(self.post("/piece/p1/statement/x" + urllib.parse.quote(h), {}), "unknown path")
        for path in ("/", "/piece/p1/know", "/piece/p1/case", "/piece/p1/whole", "/ask", "/sheet",
                     "/piece/p1/statement/" + urllib.parse.quote(h)):
            keep(self.get(path), "GET " + path)
        for where, text in pages:
            with self.subTest(page=where):
                self.assertSafe(text, where)
        everything = "".join(t for _, t in pages)
        for field in ("about ", "by ", "said ", "thing ", "value ", "when ", "source ", "case ", "fact "):
            with self.subTest(field=field):
                self.assertIn(html.escape(field + h), everything)

    def test_a_hostile_string_put_into_a_stored_piece_is_refused(self):
        """A stored piece altered after it was confirmed, here by a hostile string put in place of a handle, is refused
        with the library's own reason, by the library and by the page; nothing of it reaches a page."""
        p = ef.Piece.begin(about="a stored piece", by="someone")
        s = p.source("a source")
        p.state(kind=ef.FOLLOWS_FROM, when="it rains", then="the lawn is wet", holds=ef.ALWAYS, on=[s],
                held=ef.SURE).confirm()
        p.confirm(by="someone")
        path = os.path.join(self.server.studio.pieces_folder, "stored.piece")
        p.save(path)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        handle = p.things[0].handle
        self.assertIn(handle, text)
        hostile_handle = 'x"><script>alert(1)</script>'
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace(handle, hostile_handle.replace('"', '\\"')))
        reason = ("This stored piece states revision %s, but what it holds is revision " % p.revision,
                  ": it has been changed since it was confirmed. Read the file as it was saved, or amend the piece "
                  "and confirm it again.")
        with self.assertRaises(ValueError) as cm:
            ef.Piece.read(path)
        said = str(cm.exception)
        self.assertTrue(said.startswith(reason[0]), said)
        self.assertTrue(said.endswith(reason[1]), said)
        self.assertNotIn("script", said)
        # the page opens nothing and says the same reason, as text
        got = self.post("/open", {"file": "stored.piece"})
        self.assertIsNotNone(got)
        self.assertEqual(got[0], 500)
        self.assertIn(html.escape(reason[0]), got[2])
        self.assertIn(html.escape(reason[1]), got[2])
        self.assertNotIn("<script>", got[2])
        self.assertEqual(self.pieces(), [])
        for path_ in ("/", "/ask"):
            text = self.get(path_)[2]
            with self.subTest(page=path_):
                self.assertNotIn("<script>", text)

    def test_a_hostile_string_in_a_piece_stored_honestly_is_shown_as_text(self):
        """The same string, in a piece's words, the piece confirmed and stored as it is: it is read back, opened, and
        shown on every page as text, never as markup that would run."""
        hostile = 'x"><script>alert(1)</script>'
        p = ef.Piece.begin(about="about " + hostile, by="by " + hostile)
        s = p.source("source " + hostile)
        p.state(kind=ef.FOLLOWS_FROM, when=hostile, then="the lawn is wet", holds=ef.ALWAYS, on=[s],
                held=ef.SURE).confirm()
        p.confirm(by="someone")
        path = os.path.join(self.server.studio.pieces_folder, "honest.piece")
        p.save(path)
        back = ef.Piece.read(path)
        self.assertEqual(back.revision, p.revision)
        self.assertIn(hostile, [t.phrase for t in back.things])
        got = self.post("/open", {"file": "honest.piece"})
        self.assertEqual(got[0], 200)
        self.assertEqual(self.pieces(), ["about " + hostile])
        for path_ in ("/", "/ask", "/piece/p1/case", "/piece/p1/whole", "/piece/p1/know"):
            text = self.get(path_)[2]
            with self.subTest(page=path_):
                self.assertNotIn("<script>", text)
                self.assertIn(html.escape(hostile), text)

    def test_refusals_repeat_nothing_of_the_request(self):
        got = self.get("/" + urllib.parse.quote(HOSTILE), host="evil<script>.example")
        self.assertRefused(got, 403, web.REFUSED["host"])
        self.assertNotIn("evil", got[2])
        self.assertNotIn("script", got[2])

    def test_every_page_has_the_headers(self):
        _, headers, _ = self.get()
        for name, value in web.HEADERS:
            with self.subTest(header=name):
                self.assertIn("%s: %s" % (name, value), headers)
        self.assertIn("frame-ancestors 'none'", headers)


if __name__ == "__main__":
    unittest.main()
