"""Negative controls for the read reuse exception."""

import unittest
from collections import Counter

from replay import check_effects


def read(key, value="8", status="0", after="90"):
    return ["StorageRead", "100", "0", key, after, status, value]


def frame(*effects, status="success"):
    return {
        "syscalls": dict(Counter(e[0] for e in effects)),
        "effects": effects,
        "status": status,
    }


class ReadReuse(unittest.TestCase):
    def test_window(self):
        a, b = read("1"), read("2")
        self.assertEqual(check_effects(frame(a, b, a), frame(a, b), "ok"), 1)

    def test_refusals(self):
        a, b = read("1"), read("2")
        write = ["StorageWrite", "100", "0", "1", "3", "80", "0"]
        event = ["EmitEvent", "100", "0", "0", "90", "0"]
        for barrier in (write, event, read("2", status="1")):
            with self.assertRaises(SystemExit):
                check_effects(frame(a, barrier, a), frame(a, barrier), "barrier")
        for changed in (b, read("1", "9"), read("1", after="89"), write, event):
            with self.assertRaises(SystemExit):
                check_effects(frame(a, changed), frame(a), "changed")
        for old, new in [
            (frame(a), frame(a, a)),
            (frame(a, b), frame(b, a)),
            (frame(a, a, status="panic"), frame(a, status="panic")),
        ]:
            with self.assertRaises(SystemExit):
                check_effects(old, new, "invalid")
        bad = frame(a)
        bad["syscalls"]["StorageRead"] = 2
        with self.assertRaises(SystemExit):
            check_effects(frame(a, a), bad, "counts")
