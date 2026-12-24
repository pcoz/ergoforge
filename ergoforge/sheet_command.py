# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""python -m ergoforge sheet PATH [--export FILE]: print the experiment sheet of the session recorded at PATH.

The sheet is printed and nothing is written, unless --export is given: then the list of things not taken in is
written to FILE, and to nowhere else."""
import argparse
import os
import sys

from . import sheet


def sheet_main(argv):
    ap = argparse.ArgumentParser(
        prog="python -m ergoforge sheet",
        description="The experiment sheet of a recorded session: the four measures of the design, kept apart, each "
                    "figure with the numbers of the session events it was counted from. Nothing is written unless "
                    "--export is given.")
    ap.add_argument("path", help="the session record, a file of JSON lines")
    ap.add_argument("--export", metavar="FILE",
                    help="also write the list of things not taken in to FILE")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    if not os.path.isfile(args.path):
        print("There is no session record at %s." % args.path, file=sys.stderr)
        return 2
    sh = sheet.make(args.path)
    sys.stdout.write(sh.say())
    if args.export:
        sheet.write_not_taken_in(sh, args.export)
        sys.stdout.write("\nThe list of things not taken in is written to %s\n" % os.path.abspath(args.export))
    sys.stdout.flush()
    return 0
