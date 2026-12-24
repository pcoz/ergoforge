# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""python -m ergoforge [--port N] [--folder PATH]: serve the guided interface on 127.0.0.1 only.

python -m ergoforge sheet PATH [--export FILE]: the experiment sheet of a recorded session.
"""
import argparse
import os
import sys


def main():
    if sys.argv[1:2] == ["sheet"]:
        from .sheet_command import sheet_main
        sys.exit(sheet_main(sys.argv[2:]))
    from .web import make_server
    ap = argparse.ArgumentParser(prog="python -m ergoforge", description="The guided interface, on this machine only.",
                                 epilog="python -m ergoforge sheet PATH [--export FILE] gives the experiment sheet of "
                                        "the session recorded at PATH; python -m ergoforge sheet --help says more.")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--folder", default=os.path.join(os.getcwd(), "ergoforge-work"),
                    help="where pieces and session records are kept")
    args = ap.parse_args()
    server = make_server(args.folder, args.port)
    host, port = server.server_address[:2]
    print("ergoforge: the guided interface is at http://%s:%d/" % (host, port), flush=True)
    print("ergoforge: this session is recorded in %s" % server.studio.session.path, flush=True)
    print("ergoforge: press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
