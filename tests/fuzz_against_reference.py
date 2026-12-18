#!/usr/bin/env python3
r"""
🎲 fuzz_against_reference.py: thousands of random, address-shaped, hostile lines through BOTH
the Nikaia scrubber and the Python reference; every output must be identical.

The fixed tests check the cases people thought of. This checks the ones nobody did: random
mixes of hex digits, colons, dots, letters, brackets, and real address pieces glued together.

    python3 tests/fuzz_against_reference.py [count] [seed]

All lines go through the binary in ONE run (one per line), and through the reference's
scrub_line(), then line N is compared with line N. Any difference prints the input, both outputs,
and exits 1. The seed is printed, so any failure can be run again exactly.
"""
import os, random, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
sys.path.insert(0, os.path.join(root, "reference"))
import reference_scrubber as ref

binary = os.environ.get("SCRUBBER", os.path.join(root, "target", "nikaia", "bin", "nikaia-log-scrubber"))
count = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
seed = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(1 << 30)
rnd = random.Random(seed)

PIECES = ["203.0.113.57", "198.51.100.7", "192.0.2.255", "2001:db8::1", "2001:db8:abcd:12::1",
          "::ffff:203.0.113.9", "::FFFF:cb00:7139", "::", "::1", "fe80::1", "1.2.3.4", "0.0.0.0",
          "255.255.255.255", "010.1.1.1", "256.1.1.1", "08:26:41.671", "cafe:babe", "dead:beef",
          "2001:db8:abcd:12:34:56:78:9a", "64:ff9b::203.0.113.9", "1.2.3.4.5", "a:b:c:d:e:f:0:1"]
ALPHA = "0123456789abcdefABCDEF:.:.::..xyzG -/[]%\t,=\"'"

def token():
    k = rnd.random()
    if k < 0.45:
        # real pieces glued with separators that join tokens (dots, colons, hex letters)
        parts = [rnd.choice(PIECES) for _ in range(rnd.randint(1, 3))]
        glue = [rnd.choice([".", ":", "::", "", "a", "b", "f0", ".."]) for _ in parts]
        return "".join(g + p for g, p in zip(glue, parts)) + rnd.choice(["", ".", ":", "::", ":8080", "b", "."])
    if k < 0.85:
        return "".join(rnd.choice(ALPHA) for _ in range(rnd.randint(1, 40)))
    # mutate a real address one character at a time
    p = list(rnd.choice(PIECES))
    for _ in range(rnd.randint(1, 3)):
        i = rnd.randrange(len(p) + 1)
        op = rnd.random()
        if op < 0.4 and p:
            del p[min(i, len(p) - 1)]
        elif op < 0.8:
            p.insert(i, rnd.choice("0123456789abcdef:."))
        elif p:
            p[min(i, len(p) - 1)] = rnd.choice("0123456789abcdefF:.")
    return "".join(p)

lines = [" ".join(token() for _ in range(rnd.randint(1, 6))) for _ in range(count)]
lines = [l.replace("\n", " ").replace("\r", " ") for l in lines]
p = subprocess.run([binary], input=("\n".join(lines) + "\n").encode("utf-8"), capture_output=True, timeout=600)
if p.returncode:
    print("binary exited", p.returncode, p.stderr.decode("utf-8", "replace")[:500]); sys.exit(1)
got = p.stdout.decode("utf-8").split("\n")[:-1]
if len(got) != len(lines):
    print(f"line count differs: sent {len(lines)}, got {len(got)}"); sys.exit(1)
bad = 0
for l, g in zip(lines, got):
    want = ref.scrub_line(l.encode("utf-8"))
    if g != want:
        bad += 1
        if bad <= 10:
            print("DIFF\n  in:  ", repr(l), "\n  ref: ", repr(want), "\n  nika:", repr(g))
print(f"seed {seed}: {count} random lines, {bad} difference(s)")
sys.exit(1 if bad else 0)
