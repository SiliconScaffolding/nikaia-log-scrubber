# 🧹 nikaia-log-scrubber

A small program, written in **[Nikaia](https://github.com/Nikaia-Foundation/Nikaia)**, that reads a web server's access log and **shortens every visitor's internet address** before the log is kept, changing nothing else. A line should show a neighbourhood, not a household.

- IPv4 keeps its first three parts: `203.0.113.57` → `203.0.113.0`
- IPv6 keeps its first 48 bits: `2001:db8:abcd:12::1` → `2001:db8:abcd::`
- An IPv4 address inside IPv6 is masked as IPv4, in the notation it came in: `::ffff:203.0.113.57` → `::ffff:203.0.113.0`

It never masks by "looks like an address". It masks only what a **real address parser accepts**, so the time in a timestamp (`08:26:41`), a MAC address, a certificate fingerprint and a duration all come through untouched. The full rules, every edge case, and the damage we accept on purpose are in **[tests/RULES.md](tests/RULES.md)**.

## Status

🚧 **Tests first, Nikaia code next.** This repository starts with the test file and a checked reference version, written *before* any Nikaia code, so the Nikaia program has an exact target: its output must match the expected output byte for byte.

| What | Where | State |
|---|---|---|
| Test cases: 25 address-parser cases + 70 whole-line cases, with exact expected output | `tests/scrubber_tests.json` | ✅ |
| Generator for the test file (edit this, never the JSON) | `reference/make_tests.py` | ✅ |
| Reference scrubber in Python, used only to prove the expected answers are right | `reference/reference_scrubber.py` → `0 failure(s)` | ✅ |
| The design comparison that chose the token rules | `reference/compare_designs*.py`, `reference/*_RESULTS_*.txt` | ✅ |
| **The scrubber, in Nikaia** | `src/` | 🔨 in progress |

```sh
python reference/make_tests.py          # rewrite tests/scrubber_tests.json from the generator
python reference/reference_scrubber.py  # check every expected answer: 0 failure(s)
```

## The addresses in this repository

Every address here is from a **documentation range** (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`; RFC 5737 and RFC 3849), **invalid on purpose** (`256.1.1.1`, `010.1.1.1`), a **special address** (`0.0.0.0`, `255.255.255.255`, `::1`, `fe80::1`), or a **deliberate edge case**: the version strings `SomeApp/1.2.3.4` and `Chrome/130.0.0.0`, which are here precisely because a version number can be a valid address. No line from a real server log is in this repository, and none ever will be.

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
