# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""No copy of the searches is held here.

reason.py keeps the four names (minimal_hitting_sets, paired_minimal_sets, minimal_sets_by_search,
minimal_connected_sets) so that no caller changes, but each is one call of the function of the same name in the pinned
library: after its docstring the body is a single return of that call. No line that does the work of any of the four
is left in reason.py, and the calls answer as the library does.
"""
import ast
import os
import unittest

from ergoforge import reason as R
from ergoforge import hole_form_pin

HERE = os.path.dirname(os.path.abspath(__file__))
REASON = os.path.join(os.path.dirname(HERE), "reason.py")
FOUR = ("minimal_hitting_sets", "paired_minimal_sets", "minimal_sets_by_search", "minimal_connected_sets",
        "minimal_sets_above")       # the fifth, held to the same rule
# lines that do the work of the searches in holeform/search.py
WORK = ("new.add(h | {x})", "hs = [h for h in new if not any(o < h for o in new)]",
        "for combo in itertools.combinations(items, k):", "def shrink(", "if used > budget:",
        "near = {x: sorted(", "level = sorted(nxt, key=", "made += 1", "cache[s] = prop(s)")


class NoCopy(unittest.TestCase):
    def test_each_is_one_call(self):
        with open(REASON, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        defs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name in FOUR:
            self.assertIn(name, defs)
            body = defs[name].body
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
                body = body[1:]
            self.assertEqual(len(body), 1, name)
            self.assertIsInstance(body[0], ast.Return, name)
            call = body[0].value
            self.assertIsInstance(call, ast.Call, name)
            self.assertIsInstance(call.func, ast.Attribute, name)
            self.assertEqual(call.func.attr, name)

    def test_no_line_of_the_work(self):
        with open(REASON, encoding="utf-8") as f:
            text = f.read()
        for w in WORK:
            self.assertNotIn(w, text)

    def test_the_calls_are_the_library_s(self):
        S = hole_form_pin.holeform().search
        fam = [frozenset({1, 2}), frozenset({2, 3}), frozenset({4})]
        self.assertEqual(sorted(map(sorted, R.minimal_hitting_sets(fam))),
                         sorted(map(sorted, S.minimal_hitting_sets(fam))))
        prop = lambda s: {1, 3} <= s or {2} <= s          # noqa: E731
        self.assertEqual(R.paired_minimal_sets(range(4), prop), S.paired_minimal_sets(range(4), prop))
        odd = lambda s: len(s) == 2 and 0 in s             # noqa: E731
        self.assertEqual(R.minimal_sets_by_search(range(4), odd), S.minimal_sets_by_search(range(4), odd))
        self.assertEqual(R.minimal_sets_by_search(range(6), odd, budget=3),
                         S.minimal_sets_by_search(range(6), odd, budget=3))
        things = {0: {"a"}, 1: {"a", "b"}, 2: {"b"}, 3: {"c"}}
        args = (range(4), lambda s: 2 in s, things.get, {"a"}, lambda i: i != 3)
        self.assertEqual(R.minimal_connected_sets(*args), S.minimal_connected_sets(*args))
        self.assertEqual(R.minimal_connected_sets(*args, limit=1), S.minimal_connected_sets(*args, limit=1))
        self.assertEqual(R.minimal_sets_above(range(5), odd, [{0}]), S.minimal_sets_above(range(5), odd, [{0}]))
        self.assertEqual(R.minimal_sets_above(*args[:2], [{1}], *args[2:]),
                         S.minimal_sets_above(*args[:2], [{1}], *args[2:]))
        self.assertEqual(R.minimal_sets_above(range(6), lambda s: False, [{0}], limit=3),
                         S.minimal_sets_above(range(6), lambda s: False, [{0}], limit=3))
        self.assertEqual(R.SEARCH_BUDGET, S.SEARCH_BUDGET)
        self.assertEqual(R.CANDIDATE_LIMIT, S.CANDIDATE_LIMIT)


if __name__ == "__main__":
    unittest.main()
