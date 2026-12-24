# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""The complete record of a session: one JSON object to a line, appended as things happen."""
import datetime
import json
import os
import threading


class Session:
    """Appends every event of one session to its own file."""

    def __init__(self, folder, name=None):
        os.makedirs(folder, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S-%f")
        self.name = name or "session-%s" % stamp
        self.path = os.path.join(folder, self.name + ".jsonl")
        self.n = 0
        self._lock = threading.Lock()
        self.event("session begun", folder=os.path.abspath(folder))

    def event(self, what, /, **data):
        with self._lock:
            self.n += 1
            rec = {"n": self.n, "at": datetime.datetime.now().isoformat(timespec="seconds"), "event": what}
            rec.update(data)
            with open(self.path, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        return rec

    def events(self):
        with open(self.path, "r", encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]
