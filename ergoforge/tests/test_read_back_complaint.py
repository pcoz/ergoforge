# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""How the bosun's piece is read back.

Of the piece fixtures/bosun.piece: no sentence has the form "clause is required for clause" or "clause is sufficient for
clause"; statements 2 and 3, and 4 and 5, are each said as one sentence; statement 6 says the term defined first and its
conditions once.
"""
import json
import os
import re
import unittest

import ergoforge as I
from ergoforge import sentences as S

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures", "bosun.piece")
FIVE = ["the hull is sound", "the buoyancy is good", "the rudder is sound", "the bung is in", "the ropes are sound"]


class Complaint(unittest.TestCase):
    def setUp(self):
        self.p = I.Piece.read(FIX)

    def test_no_clause_is_required_for_clause(self):
        p = self.p
        texts = [S.statement_body(s) for s in p.statements] + [p.say()]
        texts += [s.say() for s in p.statements]
        for t in texts:
            self.assertNotIn(" is required for ", t)
            self.assertNotIn(" is sufficient for ", t)

    def test_pairs_said_once(self):
        listing = self.p.say()
        self.assertRegex(listing, r"(?m)^  2 and 3\. ")
        self.assertRegex(listing, r"(?m)^  4 and 5\. ")
        for n in (2, 3, 4, 5):
            self.assertNotRegex(listing, r"(?m)^  %d\. " % n)
        pairs = [(a.number, b.number) for a, b in S.pairs(self.p)]
        self.assertEqual(sorted(tuple(sorted(x)) for x in pairs), [(2, 3), (4, 5)])
        line = [x for x in listing.split("\n") if x.startswith("  2 and 3. ")][0]
        self.assertEqual(line, "  2 and 3. The boat is passed if, and only if, the boat is chalked up on the board.")

    def test_pair_read_back_has_no_denial_of_the_other(self):
        p = self.p
        for a, b in ((2, 3), (4, 5)):
            r, s = p.statement(a), p.statement(b)
            text = S.pair_say(r, s) + "\n" + S.pair_means(r, s)
            self.assertTrue(text.startswith("Statements %d and %d: " % (a, b)), text)
            self.assertNotIn("It does not mean that %s alone is enough" % S.side(p, r.this), text)
            self.assertNotIn("it does not mean that, where %s, %s" % (S.side(p, r.this), S.side(p, r.that)), text)
            self.assertNotIn("does not mean that, where", text)

    def test_definition_term_first_conditions_once(self):
        s6 = self.p.statement(6)
        body = S.statement_body(s6)
        self.assertTrue(body.startswith("the term defined is that "), body)
        for c in FIVE:
            self.assertEqual(body.count(c), 1, (c, body))
        say = s6.say()
        for c in FIVE:
            self.assertEqual(say.count(c), 1, (c, say))
        means = s6.means()
        for sent in re.split(r"(?<=\.)\s+", means):
            for c in FIVE:
                self.assertLessEqual(sent.count(c), 1, (c, sent))
        self.assertIn("the term defined", means.split(". ")[0])


if __name__ == "__main__":
    unittest.main()
