# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""Run every example and write what it prints to examples/output/NAME.txt.

Run from the repository root:  python ergoforge/examples/run_all.py
A test (tests/test_ef45_examples.py) checks that each kept file is what its example prints.
"""
import contextlib
import importlib.util
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ("claim_decision", "fault_diagnosis", "examine_a_claim", "teaching", "across_departments", "interview",
         "order_total")


def printed(name):
    """What the example prints, as one string."""
    spec = importlib.util.spec_from_file_location("ergoforge_example_" + name, os.path.join(HERE, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        module.main()
    return out.getvalue()


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "output"), exist_ok=True)
    for name in NAMES:
        path = os.path.join(HERE, "output", name + ".txt")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(printed(name))
        print("written:", path)
