#!/usr/bin/env python3
r"""
⚖️ compare_designs.py: the side-by-side Fable asked for (2026-12-07). Runs three designs on the same
inputs and prints where they disagree. Choose by what each one OUTPUTS, not by how it sounds.
  baseline  = reference_scrubber.py (R1-R5, untouched)
  scanner   = scanner_reference.py  (candidate 2)
  lumen3pp  = lumen3pp_reference.py (candidate 3'', Lumen)
Part 1: the 73 test cases (25 parser cases are about the parser, shared by all, so only the 48 line
cases are compared), with timing. Part 2: the deciding inputs, with a leak check: for each input we
list the strings that must NOT survive (the host part of each address) and the inputs that must come
back UNCHANGED. Ace (heartbeat arm), builder beat.
"""
import json, os, sys, time
import reference_scrubber as base
import scanner_reference as scan
import lumen3pp_reference as l3

DESIGNS = [("baseline", base.scrub_line_r1r5), ("scanner", scan.scrub_line), ("lumen3pp", l3.scrub_line)]
here = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(here, "..", "tests", "scrubber_tests.json"), encoding="utf-8"))

N = len(d["lines"])
print(f"PART 1: the {N} line cases")
fails = {n: [] for n, _ in DESIGNS}
times = {n: 0.0 for n, _ in DESIGNS}
slowest = {n: ("", 0.0) for n, _ in DESIGNS}
for c in d["lines"]:
    raw = bytes.fromhex(c["raw_input_hex"]) if c["input"].startswith("<BYTES:") else c["input"].encode("utf-8")
    for n, f in DESIGNS:
        t0 = time.perf_counter(); got = f(raw); ms = (time.perf_counter() - t0) * 1000
        times[n] += ms
        if ms > slowest[n][1]:
            slowest[n] = (c["name"], ms)
        ok = got == c["expected"] and ms <= c.get("max_ms", float("inf"))
        if not ok:
            fails[n].append((c["name"], ms, got[:160]))
for n, _ in DESIGNS:
    print(f"  {n:9} {N - len(fails[n])}/{N} pass · total {times[n]:.1f} ms · slowest {slowest[n][0]} {slowest[n][1]:.1f} ms")
    for name, ms, got in fails[n]:
        print(f"      FAIL {name} ({ms:.1f} ms)  got: {got!r}")

SHA1 = ":".join(["3a", "7f", "c2", "19", "e4", "5b", "08", "d1", "6c", "af", "92", "4e", "b7", "01", "fd", "28", "c3", "5a", "e9", "70"])
DECIDERS = [
    # (input, strings that must NOT appear in the output, must the input come back unchanged?)
    ("host.203.0.113.9", ["113.9"], False),
    ("a.203.0.113.9.b", ["113.9"], False),
    ("2001:db8:abcd:12::1.a", ["12::1"], False),
    ("a.::ffff:203.0.113.9.b", ["113.9"], False),
    ("client 2001:db8:abcd:12::: blocked", ["12::"], False),
    ("cert " + SHA1, [], True),
    ("mac 3c:22:fb:12:34:56", [], True),
    ("at 21:14:07.123", [], True),
    ("SomeApp/1.2.3.4", ["1.2.3.4"], False),
    ("::ffff:203.0.113.9:8080", ["113.9"], False),
    ("::ffff:203.0.113.9b", ["113.9"], False),
    ("64:ff9b::203.0.113.9:8080", ["113.9"], False),
    ("2001:db8:abcd:12::1.a.203.0.113.9", ["12::1", "113.9"], False),
    ("::ffff:203.0.113.9.5", ["113.9"], False),
    ("2001:db8:abcd:12::1.5", ["12::1"], False),
    ("1.2001:db8:abcd:12::1", ["12::1"], False),
    ("v1.2.3.2001:db8:abcd:12::1", ["12::1"], False),
    ("2001:db8:abcd:12::1.2026.12.07", ["12::1"], False),
    ("203.0.113.9b", ["113.9"], False),
    ("2001:db8:abcd:12::.::", ["12::."], False),
]
print("\nPART 2: deciding inputs  (LEAK = a host part survived · CHANGED = must be untouched · ok)")
score = {n: [0, 0] for n, _ in DESIGNS}   # [leaks, changed]
for inp, secrets, unchanged in DECIDERS:
    row = []
    outs = {}
    for n, f in DESIGNS:
        got = f(inp.encode())
        outs[n] = got
        verdict = "ok"
        if unchanged and got != inp:
            verdict = "CHANGED"; score[n][1] += 1
        elif any(s in got for s in secrets):
            verdict = "LEAK"; score[n][0] += 1
        row.append((n, verdict, got))
    agree = len({o for o in outs.values()}) == 1
    print(f"\n  {inp[:70]!r}{'' if not agree else '   (all agree)'}")
    for n, v, got in row:
        print(f"     {n:9} {v:8} {got[:90]!r}")
print("\nTOTALS on deciders (leaks, changed-when-it-must-not):")
for n, _ in DESIGNS:
    print(f"  {n:9} leaks {score[n][0]} · changed {score[n][1]}")
