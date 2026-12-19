#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Host-process restart witness, no physical device."""
import fcntl
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

def sync_append(path, data):
    with path.open("ab", buffering=0) as stream:
        if stream.write(data) != len(data):
            raise OSError("short write")
        os.fsync(stream.fileno())

def init(base):
    for name in ("journal", "fixture-effects", "lock"):
        with (base / name).open("xb", buffering=0) as stream:
            os.fsync(stream.fileno())
    d = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(d)
    finally:
        os.close(d)

def record(kind):
    return kind + b" " + hashlib.sha256(kind).hexdigest().encode("ascii") + b"\n"

claim, ack = record(b"CLAIM case:1"), record(b"ACK case:1")
def state(journal):
    content = journal.read_bytes()
    if content == b"":
        return "UNSEEN"
    if content == claim:
        return "UNKNOWN"
    if content == claim + ack:
        return "DONE"
    return "QUARANTINE"

def worker(base, command):
    journal = base / "journal"
    with (base / "lock").open("r+b", buffering=0) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        status = state(journal)
        if command == "recover" or status != "UNSEEN":
            print(status)
            return
        if command == "before_claim":
            os._exit(77)
        if command == "torn_claim":
            sync_append(journal, claim[:17])
            os._exit(77)
        sync_append(journal, claim)
        if command == "after_claim":
            os._exit(77)
        # The external counter is a separate host file used only as fixture ground truth.
        sync_append(base / "fixture-effects", b"case:1\n")
        if command == "after_effect":
            os._exit(77)
        if command == "torn_ack":
            sync_append(journal, ack[:17])
            os._exit(77)
        sync_append(journal, ack)
        if command == "after_ack":
            os._exit(77)
        print("DONE")

def invoke(base, command):
    p = subprocess.run([sys.executable, __file__, "worker", str(base), command],
                       text=True, capture_output=True)
    if p.stderr:
        raise RuntimeError(p.stderr)
    return p.returncode, p.stdout.strip()

def run():
    cases = [
        ("before_claim", "UNSEEN", 0), ("torn_claim", "QUARANTINE", 0),
        ("after_claim", "UNKNOWN", 0), ("after_effect", "UNKNOWN", 1),
        ("torn_ack", "QUARANTINE", 1), ("after_ack", "DONE", 1),
        ("normal", "DONE", 1), ("corrupt", "QUARANTINE", 1),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for command, expected, count in cases:
            base = Path(tmp) / command
            base.mkdir()
            init(base)
            actual = invoke(base, "normal" if command == "corrupt" else command)
            assert actual == ((0, "DONE") if command in ("normal", "corrupt") else (77, "")), actual
            if command == "corrupt":
                with (base / "journal").open("r+b", buffering=0) as stream:
                    stream.seek(18)
                    assert stream.write(b"!") == 1
                    os.fsync(stream.fileno())
            for _ in range(2):
                assert invoke(base, "recover") == (0, expected), command
                assert (base / "fixture-effects").read_bytes().count(b"\n") == count
            # Explicit re-submission is admitted only if there was no claim at all.
            assert invoke(base, "normal") == (0, "DONE" if expected=="UNSEEN" else expected)
            final_count = (base / "fixture-effects").read_bytes().count(b"\n")
            assert final_count == (1 if expected=="UNSEEN" else count)
            print(f"{command}: recovery={expected} effects_before={count} effects_after_explicit={final_count}")
    print("PASS cases=8 recovery_processes=16 explicit_retry_checks=8 automatic_replays=0")

if __name__ == "__main__":
    if len(sys.argv)==4 and sys.argv[1]=="worker":
        worker(Path(sys.argv[2]), sys.argv[3])
    elif len(sys.argv)==1:
        run()
    else:
        raise SystemExit("usage: witness.py")
