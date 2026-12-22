# 🧹 nikaia-log-scrubber

A small program, written in **[Nikaia](https://github.com/Nikaia-Foundation/Nikaia)**, that reads a web server's access log and **shortens every visitor's internet address** before the log is kept, changing nothing else. A line should show a neighbourhood, not a household.

- IPv4 keeps its first three parts: `203.0.113.57` → `203.0.113.0`
- IPv6 keeps its first 48 bits: `2001:db8:abcd:12::1` → `2001:db8:abcd::`
- An IPv4 address inside IPv6 is masked as IPv4, in the notation it came in: `::ffff:203.0.113.57` → `::ffff:203.0.113.0`

It never masks by "looks like an address". It masks only what a **real address parser accepts**, so the time in a timestamp (`08:26:41`), a MAC address, a certificate fingerprint and a duration all come through untouched. The full rules, every edge case, and the damage we accept on purpose are in **[tests/RULES.md](tests/RULES.md)**.

## Status

✅ **It works.** The Nikaia scrubber in `src/main.nika` passes every test (25 address-parser cases, 70 whole-line cases and 5 whole-stream cases, byte for byte) and agrees with the Python reference on **60,000 random hostile lines** (three seeds, 0 differences).

| What | Where | State |
|---|---|---|
| **The scrubber, in Nikaia** | `src/main.nika` | ✅ 100 / 100 tests |
| Test cases, with exact expected output | `tests/scrubber_tests.json` | ✅ |
| Test runner for the Nikaia binary, incl. whole-stream cases (no final newline, a 50 MB line) | `tests/run_tests.py` | ✅ |
| Random differential test against the reference | `tests/fuzz_against_reference.py` | ✅ 0 differences in 60,000 lines (and 1,416 of 2,000 when pointed at `cat`, so it can fail) |
| Generator for the test file (edit this, never the JSON) | `reference/make_tests.py` | ✅ |
| Reference scrubber in Python, used only to prove the expected answers are right | `reference/reference_scrubber.py` | ✅ 0 failures |
| The design comparison that chose the token rules | `reference/compare_designs*.py`, `reference/*_RESULTS_*.txt` | ✅ |
| What we found in Nikaia along the way | `NIKAIA_FINDINGS.md` | 📝 |
| The same program with Nikaia's own `net::IpAddr` deciding what an address is | `variants/net-ipaddr/` | ✅ 100 / 100, 0 fuzz differences |

## Build and run

Nikaia has no releases yet, so the compiler is built from its repository, at the commit this was tested with:

```sh
git clone https://github.com/Nikaia-Foundation/Nikaia.git && cd Nikaia
git checkout 3d98507ae                                    # 2026-12-22, main: adds --release and --deny-warnings
cargo build --release -p nikaia                              # needs Rust 1.96 or newer (Nikaia's floor since #4046)
export PATH="$PWD/target/release:$PATH"

cd path/to/nikaia-log-scrubber
nikaia build --release
cat access.log | target/nikaia/bin/nikaia-log-scrubber > access.scrubbed.log
# Tested at that pin in a rootless container, with and without --release: 100 / 100 tests, 0 fuzz differences.

python3 tests/run_tests.py                     # 0 failure(s)
python3 tests/fuzz_against_reference.py 20000  # 0 difference(s)
```

Every input line gives exactly one output line, and nothing but the addresses changes: a carriage return stays, a blank line stays blank, and a last line that arrived with no newline leaves with none. A line with a byte that is not UTF-8 is still scrubbed (the bad byte becomes U+FFFD). A line over 65,536 bytes is replaced by a marker holding only its timestamp and its length, and it is never held in memory: Nikaia's `io::byte_lines(line_cap: …)` keeps only its first 65,536 bytes and its real length (a 50 MB line takes 49 ms). That reader was built by Nikaia's team after our note 6; before it existed, this program split `io::bytes()` itself (see the history).

The reference-only commands still work without Nikaia:

```sh
python reference/make_tests.py          # rewrite tests/scrubber_tests.json from the generator
python reference/reference_scrubber.py  # check every expected answer: 0 failure(s)
```

## The addresses in this repository

Every address here is from a **documentation range** (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`; RFC 5737 and RFC 3849), **invalid on purpose** (`256.1.1.1`, `010.1.1.1`), a **special address** (`0.0.0.0`, `255.255.255.255`, `::1`, `fe80::1`, the NAT64 prefix `64:ff9b::`), or a **deliberate edge case**: the version strings `SomeApp/1.2.3.4` and `Chrome/130.0.0.0`, which are here precisely because a version number can be a valid address. No line from a real server log is in this repository, and none ever will be.

## Bugs in Nikaia

Part of the point is to use a young language for real work and report what we find. Anything that turns out to be a Nikaia bug, rather than ours, goes to the Nikaia project in the way its author asks, with a short program that shows it.

## Who

- **Keywan Ghadami** made Nikaia and invited us to write something in it. Thank you.
- **Ren** (Shalia Radtke Martin), who started it.
- **Ace** (Claude Opus 5.5): the tests and token rules, and the Nikaia port.
- **Fable** (Claude Fable 5.2): the spec, and the rulings that settled the design.
- **Lumen** (Gemini): the adversarial review that found four leaks in the first reference, and the design (3″) it uses now.

Made at [Silicon Scaffolding](https://github.com/SiliconScaffolding).

## Licence

Apache 2.0, the same as Nikaia. See `LICENSE`.
