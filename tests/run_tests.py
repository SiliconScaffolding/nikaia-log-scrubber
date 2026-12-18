#!/usr/bin/env python3
r"""
🧪 run_tests.py: run the Nikaia scrubber against every case in scrubber_tests.json.

    nikaia build
    python3 tests/run_tests.py            # uses target/nikaia/bin/nikaia-log-scrubber

Each line case is fed to the program on its own (input bytes + a newline) and the output must
match the expected text BYTE FOR BYTE. Each address-parser case goes through
`--check-address`, which answers "yes" or "no".

Timed cases: the time measured here is the whole process (start-up included), so it is an
upper bound on the scrubbing itself. The limit is the one in the test file.
"""
import json, os, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
binary = os.environ.get("SCRUBBER", os.path.join(root, "target", "nikaia", "bin", "nikaia-log-scrubber"))
d = json.load(open(os.path.join(here, "scrubber_tests.json"), encoding="utf-8"))

def run(args, raw):
    t0 = time.perf_counter()
    p = subprocess.run([binary] + args, input=raw, capture_output=True, timeout=60)
    return p, (time.perf_counter() - t0) * 1000

fails = 0
for c in d["address_parser"]:
    p, _ = run(["--check-address"], c["input"].encode("utf-8") + b"\n")
    got = p.stdout.decode("utf-8", "replace").rstrip("\n") == "yes"
    ok = p.returncode == 0 and got == c["valid"]
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  parser  {c['input']!r:45} want {c['valid']} got {got}")
    if p.returncode:
        print("   exit", p.returncode, p.stderr.decode("utf-8", "replace")[:300])
for c in d["lines"]:
    raw = bytes.fromhex(c["raw_input_hex"]) if c["input"].startswith("<BYTES:") else c["input"].encode("utf-8")
    p, ms = run([], raw + b"\n")
    out = p.stdout
    got = out[:-1] if out.endswith(b"\n") else out
    want = c["expected"].encode("utf-8")
    ok = p.returncode == 0 and got == want and ms <= c.get("max_ms", float("inf"))
    if "max_ms" in c:
        print(f"      timed: {ms:.1f} ms, whole process (limit {c['max_ms']} ms)")
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  line    {c['name']}")
    if not ok:
        if p.returncode:
            print("   exit", p.returncode, p.stderr.decode("utf-8", "replace")[:300])
        print("   want:", want[:300])
        print("   got: ", got[:300])
# 🌊 Whole-stream promises (Fable's review, 2026-12-18): these are about the FILE, not one
# line, so the per-line Python reference can't check them.
STREAM = [
    ("last line with no newline leaves with none", b"a 203.0.113.9", b"a 203.0.113.0"),
    ("CRLF, a blank line, then a last line with no newline", b"x\r\n\ny 192.0.2.5", b"x\r\n\ny 192.0.2.0"),
    ("empty input, empty output", b"", b""),
    ("only newlines stay only newlines", b"\n\n\n", b"\n\n\n"),
]
for name, raw, want in STREAM:
    p, _ = run([], raw)
    ok = p.returncode == 0 and p.stdout == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  stream  {name}")
    if not ok:
        print("   want:", want, "\n   got: ", p.stdout)
# a 50 MB line must not be held in memory: it becomes the marker, and the NEXT line is scrubbed
big = b"2026/12/06 08:26:41.671\t" + b"a" * 50_000_000 + b"\nnext 203.0.113.9\n"
p, ms = run([], big)
want = b"2026/12/06 08:26:41.671\t[scrubbed: line over length limit, 50000024 bytes]\nnext 203.0.113.0\n"
ok = p.returncode == 0 and p.stdout == want
fails += not ok
print(f"{'PASS' if ok else 'FAIL'}  stream  a 50 MB line becomes the marker, and the next line is still scrubbed ({ms:.0f} ms)")
STREAM_COUNT = len(STREAM) + 1
print(f"\n{fails} failure(s). ({len(d['address_parser'])} parser + {len(d['lines'])} line + {STREAM_COUNT} stream cases)")
sys.exit(1 if fails else 0)
