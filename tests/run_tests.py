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
print(f"\n{fails} failure(s). ({len(d['address_parser'])} parser + {len(d['lines'])} line cases)")
sys.exit(1 if fails else 0)
