# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""One PinError, defined once, raised by both pins and caught by one public name."""
import os
import subprocess
import sys
import tempfile
import unittest

import ergoforge
from ergoforge import certified_maths_check_pin, hole_form_pin, terms

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)


class OnePinError(unittest.TestCase):
    def test_every_route_reaches_the_same_class(self):
        self.assertIn("PinError", ergoforge.__all__)
        self.assertIs(ergoforge.PinError, terms.PinError)
        self.assertIs(hole_form_pin.PinError, terms.PinError)
        self.assertIs(certified_maths_check_pin.PinError, terms.PinError)
        from ergoforge.hole_form_pin import PinError as a
        from ergoforge.certified_maths_check_pin import PinError as b
        self.assertIs(a, b)

    def test_a_refusal_of_each_pin_is_caught_by_the_one_name(self):
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "pin.json")
            with open(bad, "w", encoding="utf-8") as f:
                f.write("not a pin")
            for module in (hole_form_pin, certified_maths_check_pin):
                with self.subTest(pin=module.__name__):
                    try:
                        module.verify(bad)
                    except ergoforge.PinError as e:
                        self.assertIn("cannot be read", str(e))
                    else:
                        self.fail("the planted pin was not refused")

    def test_each_pin_still_runs_as_a_script(self):
        for name, args in (("hole_form_pin.py", []),
                           ("certified_maths_check_pin.py", [os.path.join(PACKAGE, "certified_maths_pin.json")])):
            with self.subTest(script=name):
                env = dict(os.environ)
                env.pop("HOLE_FORM_HOME", None)
                env.pop("CERTIFIED_MATHS_HOME", None)
                got = subprocess.run([sys.executable, "-B", os.path.join(PACKAGE, name), *args], capture_output=True,
                                     text=True, env=env, timeout=300)
                self.assertEqual(got.returncode, 0, got.stderr)
                self.assertIn("holds", got.stdout)


if __name__ == "__main__":
    unittest.main()
