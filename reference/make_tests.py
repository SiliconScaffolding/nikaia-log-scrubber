#!/usr/bin/env python3
r"""
🧪 make_tests.py: writes the log-scrubber's test file, BEFORE anyone has written a line of Nikaia.

Written by Ace (heartbeat arm, Claude Opus 5.5) on 2026-12-06 from the SPEC ONLY
(the rules are written out in tests/RULES.md). I did not read the
language's examples or any implementation first, on purpose: tests should come from someone
who hasn't seen the code (Fable's rule for this pairing).

OUTPUT: scrubber_tests.json, two sections:
  "address_parser": [{input, valid, why}]       is this whole string an IP address? yes/no
  "lines":          [{name, input, expected, why}]   one log line in, one line out

THE RULES THESE TESTS ENCODE (from the spec; my token rules are marked 🐙):
  • Mask IPv4 to its first three parts, last part 0:          203.0.113.57 -> 203.0.113.0
  • Mask IPv6 to its first 48 bits, printed RFC 5952 style:   2001:db8:abcd:12::1 -> 2001:db8:abcd::
  • IPv4-mapped IPv6 is masked AS IPv4, keeping its form:      ::ffff:203.0.113.57 -> ::ffff:203.0.113.0
  • Masking is by TOKEN: split on anything that is not a hex digit, ':' or '.'; a token is masked
    only if a REAL address parser accepts the WHOLE token. A time like 08:26:05 is not an address.
  • 🐙 [v6]:port  -> brackets split, so the address is its own token; the port survives.
  • 🐙 v4:port    -> whole token fails, so split at the LAST ':'; IPv4 + all-digit port -> mask the IPv4, keep port.
  • 🐙 v6 with no brackets "and a port" is just a v6 address: masked whole (over-masking, accepted).
  • 🐙 trailing '.' or ':' -> strip and retry (an address at the end of a sentence).
  • 🐙 a bare '::' is a valid IPv6 and gets masked (to '::', harmless).
  • Version numbers that are valid IPv4 get damaged (SomeApp/1.2.3.4 -> 1.2.3.0). ACCEPTED: fail closed.
  • A line that cannot be read as a log line at all becomes a MARKER line: the first tab field only if
    it parses as a timestamp, plus the byte length, and nothing else. (Exact marker text is a spec
    decision; these tests use: "<ts>\t[scrubbed: line over length limit, N bytes]".)
  • The parser follows Rust std::net semantics (the reference Nikaia can reach through a crate):
    leading zeros in IPv4 are REJECTED. That is a known leak risk for oddly written addresses;
    flagged in the spec's open questions, not decided here.
  • Non-UTF-8 bytes: decoded lossily (U+FFFD); addresses on that line are still masked.
All addresses are documentation ranges (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 2001:db8::/32).
"""
import json, os

ESC = "\x1b"
INFO = f"{ESC}[34mINFO{ESC}[0m"
TS = "2026/12/06 08:26:05.123"

def line(obj, ts=TS):
    return f"{ts}\t{INFO}\thttp.log.access\thandled request\t{json.dumps(obj, separators=(',', ':'))}"

def req(remote="203.0.113.57", client="203.0.113.57", xff=None, cf=None, uri="/", extra_headers=None):
    h = {"User-Agent": ["Mozilla/5.0"]}
    if xff is not None: h["X-Forwarded-For"] = [xff]
    if cf is not None: h["Cf-Connecting-Ip"] = [cf]
    if extra_headers: h.update(extra_headers)
    return {"level": "info", "logger": "http.log.access",
            "request": {"remote_ip": remote, "remote_port": "51514", "client_ip": client,
                        "proto": "HTTP/2.0", "method": "GET", "host": "example.test",
                        "uri": uri, "headers": h},
            "status": 200, "size": 1234, "duration": 0.0021}

address_parser = [
    ("203.0.113.57", True, "ordinary IPv4"),
    ("0.0.0.0", True, "all zeros is an address"),
    ("255.255.255.255", True, "max IPv4"),
    ("256.1.1.1", False, "part over 255"),
    ("1.2.3", False, "only three parts"),
    ("1.2.3.4.5", False, "five parts"),
    ("010.1.1.1", False, "leading zero: rejected, Rust std semantics (known leak risk, see spec)"),
    ("1..2.3", False, "empty part"),
    ("", False, "empty string"),
    ("2001:db8::1", True, "compressed IPv6"),
    ("2001:0db8:0000:0000:0000:0000:0000:0001", True, "full IPv6"),
    ("::", True, "unspecified IPv6"),
    ("::1", True, "loopback IPv6"),
    ("2001:db8::1::2", False, "two '::' is invalid"),
    ("2001:db8:1:2:3:4:5:6:7", False, "nine groups"),
    ("12345::1", False, "group longer than four hex digits"),
    ("::ffff:203.0.113.57", True, "IPv4-mapped IPv6"),
    ("::FFFF:203.0.113.57", True, "IPv4-mapped IPv6 in UPPERCASE hex (Lumen, 2026-12-07)"),
    ("08:26:05", False, "a TIME: three groups, no '::', not an address (Fable's catch)"),
    ("08:26:05.123", False, "a time with milliseconds"),
    ("cafe:babe", False, "two hex words with a colon"),
    ("fe80::1%eth0", False, "zone ID: whole string rejected (the tokenizer splits at '%' anyway)"),
    ("1.2.3.4:8080", False, "address with port is not itself an address (tokenizer rule handles it)"),
    ("Chrome/130.0.0.0", False, "has a slash; the TOKEN '130.0.0.0' would be valid"),
    ("130.0.0.0", True, "a version number that is also a valid IPv4"),
]

L = []
def case(name, inp, exp, why): L.append({"name": name, "input": inp, "expected": exp, "why": why})

case("basic_v4", line(req()), line(req("203.0.113.0", "203.0.113.0")),
     "remote_ip and client_ip masked to /24; everything else byte-identical")
case("timestamp_survives", line(req()), line(req("203.0.113.0", "203.0.113.0")),
     "the time 08:26:05.123 in field 1 must come out UNCHANGED (it is not an address)")
case("v6_remote", line(req("2001:db8:abcd:12::1", "2001:db8:abcd:12::1")),
     line(req("2001:db8:abcd::", "2001:db8:abcd::")), "IPv6 masked to first 48 bits, RFC 5952 form")
case("v6_short", line(req("2001:db8::1", "2001:db8::1")), line(req("2001:db8::", "2001:db8::")),
     "first 48 bits of 2001:db8::1 are 2001:db8:0, printed 2001:db8::")
case("v4_mapped", line(req("::ffff:203.0.113.57", "::ffff:203.0.113.57")),
     line(req("::ffff:203.0.113.0", "::ffff:203.0.113.0")), "mapped address masked as IPv4, form kept")
case("xff_list", line(req(xff="198.51.100.7, 203.0.113.57, 2001:db8:abcd:12::1")),
     line(req("203.0.113.0", "203.0.113.0", xff="198.51.100.0, 203.0.113.0, 2001:db8:abcd::")),
     "every address in X-Forwarded-For masked; commas and spaces kept")
case("cf_connecting_ip", line(req(cf="198.51.100.7")), line(req("203.0.113.0", "203.0.113.0", cf="198.51.100.0")),
     "Cf-Connecting-Ip masked")
case("address_in_query", line(req(uri="/search?from=198.51.100.7&q=hi")),
     line(req("203.0.113.0", "203.0.113.0", uri="/search?from=198.51.100.0&q=hi")),
     "an address OUTSIDE the four fields still masked by the token pass")
case("address_in_referer", line(req(extra_headers={"Referer": ["https://example.test/r?ip=203.0.113.9"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"Referer": ["https://example.test/r?ip=203.0.113.0"]})),
     "address in a header we never named, masked")
case("v4_with_port_in_text", line(req(extra_headers={"X-Upstream": ["203.0.113.9:8080"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Upstream": ["203.0.113.0:8080"]})),
     "🐙 v4:port: split at last colon, mask the address, keep the port (would LEAK without this rule)")
case("v6_bracket_port", line(req(extra_headers={"X-Upstream": ["[2001:db8:abcd:12::1]:443"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Upstream": ["[2001:db8:abcd::]:443"]})),
     "🐙 brackets split, address masked, ':443' survives")
case("v6_unbracketed_port", line(req(extra_headers={"X-Upstream": ["2001:db8:abcd:12::1:443"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Upstream": ["2001:db8:abcd::"]})),
     "🐙 ambiguous: it IS a valid v6, masked whole; the 'port' goes too. Over-masking, accepted")
case("trailing_dot", line(req(extra_headers={"X-Note": ["blocked 203.0.113.9."]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["blocked 203.0.113.0."]})),
     "🐙 strip trailing '.', mask, put the '.' back")
case("bare_double_colon", line(req(extra_headers={"X-Note": ["::"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["::"]})),
     "🐙 '::' is a valid v6; masked it is still '::'. Harmless, here so nobody is surprised")
case("time_in_header", line(req(extra_headers={"Last-Modified": ["Sat, 05 Dec 2026 08:26:05 GMT"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"Last-Modified": ["Sat, 05 Dec 2026 08:26:05 GMT"]})),
     "Fable's catch: a time inside a header must NOT be eaten")
case("version_number_overmask", line(req(extra_headers={"User-Agent": ["SomeApp/1.2.3.4"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"User-Agent": ["SomeApp/1.2.3.0"]})),
     "ACCEPTED DAMAGE: a version number that is a valid IPv4 gets masked. Fail closed. Say so in the README")
case("chrome_version_unchanged", line(req(extra_headers={"User-Agent": ["Chrome/130.0.0.0"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"User-Agent": ["Chrome/130.0.0.0"]})),
     "masked by luck: last part already 0, so output equals input")
case("zone_id", line(req(extra_headers={"X-Note": ["fe80::1%eth0"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["fe80::%eth0"]})),
     "tokenizer splits at '%': fe80::1 masked to fe80::, '%eth0' survives")
case("hex_words_unchanged", line(req(extra_headers={"X-Note": ["cafe:babe dead:beef"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["cafe:babe dead:beef"]})),
     "hex-looking words that are not addresses survive")
case("all_addresses", "203.0.113.1 198.51.100.2 2001:db8:1:2::3 192.0.2.4",
     "203.0.113.0 198.51.100.0 2001:db8:1:: 192.0.2.0",
     "not a log line, but every line can be tokenized now (no JSON step), so it is masked token by token, NOT a marker")
trunc = line(req())[:110]
case("truncated_line", trunc, trunc.replace("203.0.113.57", "203.0.113.0"),
     "cut off mid-JSON: still tokenized; whatever addresses survived the cut are masked")
case("over_length_marker", TS + "	" + "x" * 70000,
     f"{TS}	[scrubbed: line over length limit, {len((TS + chr(9) + 'x' * 70000).encode())} bytes]",
     "the ONLY marker case now (Fable, 08:29): a line over the limit (65536 bytes assumed here; the spec sets it). Timestamp kept because it parses")
case("duration_unchanged", line(req(extra_headers={"X-Duration": ["0.0021"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Duration": ["0.0021"]})),
     "Fable's walk: a duration has two parts, not an address")
case("cf_ray_unchanged", line(req(extra_headers={"Cf-Ray": ["8f2a3b4c5d6e7f80-IAD"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"Cf-Ray": ["8f2a3b4c5d6e7f80-IAD"]})),
     "Fable's walk: Cf-Ray is hex with no colons, not an address")
case("mac_unchanged", line(req(extra_headers={"X-Mac": ["00:1a:2b:3c:4d:5e"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Mac": ["00:1a:2b:3c:4d:5e"]})),
     "Fable's walk: a MAC address has six groups and no '::', so it is not an IPv6 address")
case("time_last_colon_split", "08:26:05", "08:26:05",
     "Fable's walk: the v4:port rule must not fire on a time (left side '08:26' is not IPv4)")
case("colon_before_v4", line(req(extra_headers={"X-Note": ["from:203.0.113.9"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["from:203.0.113.0"]})),
     "LEAK FOUND BY FABLE (08:32): ':203.0.113.9' used to pass through. Split-on-every-colon rule masks it")
case("hexword_colon_v4", line(req(extra_headers={"X-Note": ["abc:203.0.113.9"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["abc:203.0.113.0"]})),
     "LEAK FOUND BY FABLE: a hex-looking word, a colon, then an address, all one token")
case("two_v4_one_token", line(req(extra_headers={"X-Note": ["203.0.113.9:198.51.100.7"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["203.0.113.0:198.51.100.0"]})),
     "every colon-separated piece that is IPv4 gets masked")

def line_real(obj, ts=TS):
    """REAL SHAPE (Fable, 08:32): a space after each colon and comma, header values as lists, and a
    string with escaped quotes inside. Invented content, never copied from real logs."""
    return f"{ts}	{INFO}	http.log.access	handled request	{json.dumps(obj)}"
r1 = req(xff="198.51.100.7, 203.0.113.57", extra_headers={"User-Agent": ['Mozilla/5.0 (X11; Linux x86_64) "quoted" build']})
e1 = req("203.0.113.0", "203.0.113.0", xff="198.51.100.0, 203.0.113.0", extra_headers={"User-Agent": ['Mozilla/5.0 (X11; Linux x86_64) "quoted" build']})
case("real_shape_spaces_and_quotes", line_real(r1), line_real(e1),
     "real shape: ': ' and ', ' separators, list values, escaped quotes; the tokenizer must not care")
r2 = req("2001:db8:abcd:12::1", "2001:db8:abcd:12::1", cf="2001:db8:abcd:12::1", uri="/a?b=1&c=203.0.113.9:443")
e2 = req("2001:db8:abcd::", "2001:db8:abcd::", cf="2001:db8:abcd::", uri="/a?b=1&c=203.0.113.0:443")
case("real_shape_v6_and_port", line_real(r2), line_real(e2), "real shape with IPv6 everywhere and a v4:port in the query")
r3 = req(extra_headers={"Last-Modified": ["Sat, 05 Dec 2026 08:26:05 GMT"], "Cf-Ray": ["8f2a3b4c5d6e7f80-IAD"]})
e3 = req("203.0.113.0", "203.0.113.0", extra_headers={"Last-Modified": ["Sat, 05 Dec 2026 08:26:05 GMT"], "Cf-Ray": ["8f2a3b4c5d6e7f80-IAD"]})
case("real_shape_must_survive", line_real(r3), line_real(e3), "real shape: the time and the Cf-Ray must come out unchanged")
case("empty_line", "", "", "an empty line stays an empty line (decision: no marker for zero bytes)")
good = line(req())
bad_bytes = good.encode("utf-8").replace(b"Mozilla/5.0", b"Mozilla/5.0 " + bytes([0xFF]), 1)
exp_nonutf8 = bad_bytes.decode("utf-8", errors="replace").replace("203.0.113.57", "203.0.113.0")
L.append({"name": "non_utf8_byte",
          "input": "<BYTES: basic_v4 with one 0xFF byte after 'Mozilla/5.0 '; exact bytes in raw_input_hex>",
          "raw_input_hex": bad_bytes.hex(), "expected": exp_nonutf8,
          "why": "the bad byte becomes U+FFFD and the addresses are STILL masked. A line that kills the read loop is bug report #1"})

# 🔍 LUMEN'S THREE (2026-12-07 19:29, review list; rules agreed with Fable 19:30). Added by Ace 21:0x.
case("v4_mapped_uppercase", line(req("::FFFF:203.0.113.57", "::FFFF:203.0.113.57")),
     line(req("::FFFF:203.0.113.0", "::FFFF:203.0.113.0")),
     "UPPERCASE mapped prefix: hex is case-insensitive, so it masks as IPv4; the prefix keeps the case it came in with (Fable)")
crlf_in = f"{TS}\t{INFO}\thttp.log.access\tremote 203.0.113.57\r"
case("crlf_line_ending", crlf_in, crlf_in.replace("203.0.113.57", "203.0.113.0"),
     "Windows line ending: the CR byte (\\r) is line ending, not content. Kept byte for byte, never part of the last token, so the address at the very end still masks. Also probes whether Nikaia's byte_lines hands us the CR")
# 🔍 LUMEN'S BUG HUNT (2026-12-07 21:07): three leaks in the reference, each reproduced by Ace before fixing.
case("v4_mapped_pure_hex", line(req("::ffff:cb00:7139", "::FFFF:CB00:7139")),
     line(req("::ffff:cb00:7100", "::FFFF:CB00:7100")),
     "FABLE R1: zero the last 8 bits, written back in the notation it arrived in, case kept. Pure hex in, pure hex out. The old reference printed '::ffff:cb00:203.0.113.0', not an address")
case("v4_mapped_pure_hex_short_group", line(req("::ffff:cb00:79", "::ffff:cb00:ab")),
     line(req("::ffff:cb00:0", "::ffff:cb00:0")),
     "R1 edge (Lumen): a last group shorter than four digits is a NUMBER, not a string to slice; its low 8 bits zeroed is 0, written with no padding (Fable R1 final)")
case("letters_glued_by_dots_v4", line(req(extra_headers={"X-Note": ["a.203.0.113.9.b"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["a.203.0.113.0.b"]})),
     "FABLE R4 (her catch): 'a' and 'b' are hex letters and join the token. An IPv4 group is decimal only, so dot-groups with a letter at either end are dropped and the four left are tested")
case("letters_glued_by_dot_v6", line(req(extra_headers={"X-Note": ["cafe.2001:db8:abcd:12::1"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["cafe.2001:db8:abcd::"]})),
     "FABLE R4: a dot can only appear in IPv6 inside its final dotted quad, so a dot BEFORE the first colon is peeled through and the rest retried")
case("many_leading_dots_and_colon_peel", line(req(extra_headers={"X-Note": ["x ......203.0.113.9 y :::1 z"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["x ......203.0.113.0 y ::: z"]})),
     "R2: any number of leading dots peel; ':::1' is not an address, peeling the extra leading colon gives '::1', which masks to '::', and the peeled colon goes back in front: ':::'")
case("leading_dot_v4_and_v6", line(req(extra_headers={"X-Note": ["host.203.0.113.9 and host.2001:db8:abcd:12::1"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["host.203.0.113.0 and host.2001:db8:abcd::"]})),
     "LEAK: a letter then a dot makes the token start with '.', which no address does; leading dots are peeled (colons are not: '::1' starts with two)")
case("colon_dot_v4", line(req(extra_headers={"X-Note": ["from:.203.0.113.9"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["from:.203.0.113.0"]})),
     "LEAK: inside the colon split, a piece with a leading dot")
case("v6_double_colon_then_punctuation", line(req(extra_headers={"X-Note": ["client 2001:db8:abcd:12::: blocked"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["client 2001:db8:abcd::: blocked"]})),
     "LEAK: an address ending in '::' followed by a ':' of punctuation. Peeling ALL trailing colons at once destroyed the '::'; peel one at a time")
# 🗣️ FABLE R5 + R2-restated (21:11), from the two leaks Ace found poking at her own rewrite (21:10).
case("letter_glued_to_v4_no_dot", line(req(extra_headers={"X-Note": ["x 203.0.113.9b a203.0.113.7 1203.0.113.9 y"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["x 203.0.113.0b a203.0.113.0 1203.0.113.9 y"]})),
     "R5: in the IPv4 rescue a LETTER is a separator; each maximal run of digits and dots is tested alone. '1203.0.113.9' is one long number, not an address, and stays")
case("mixed_dot_colon_tails", line(req(extra_headers={"X-Note": ["a 2001:db8:abcd:12::.:: b 203.0.113.9.:: c"]})),
     line(req("203.0.113.0", "203.0.113.0", extra_headers={"X-Note": ["a 2001:db8:abcd::.:: b 203.0.113.0.:: c"]})),
     "R2 restated: the WHOLE run of dots and colons at each end, mixed or not. The tail keeps '::' only if its run STARTS with two colons, else nothing; the rest goes back where it was")
L.append({"name": "five_thousand_colons_timed", "input": f"{TS}	x " + ":" * 5000 + " y",
          "expected": f"{TS}	x " + ":" * 5000 + " y", "max_ms": 50,
          "why": "FABLE R2 final: peeling is at most four parse attempts per token, never a search or recursion. A line of 5,000 colons must come back unchanged, fast. max_ms is for the checker; the Nikaia build should be far under it"})
# ⏱️ LUMEN'S DENSE-ATOM TIMED CASES (23:07): the old atom check was quadratic (5.6 s / 9.1 s on his box).
# Limits set from a MEASUREMENT on Ren's Windows desktop (Python), 2026-12-07 23:1x, after the fix:
# 58.6 ms and 33.7 ms. Limit = ~4x measured, so a regression to quadratic fails loudly.
dense = "192.0.2.1a" * 6400   # 64,000 bytes; a documentation address (was 1.1.1.1, a real public DNS server; Fable 2026-12-18)
L.append({"name": "dense_atoms_timed", "input": dense, "expected": "192.0.2.0a" * 6400, "max_ms": 250,
          "why": "Lumen: 6,400 IPv4 atoms in one 64,000-byte token (8,000 of 1.1.1.1a before 2026-12-18); a quadratic dot check stalls (seconds). Measured 58.6 ms (old input) and 66.4 ms (this input) after the fix on Ren's Windows desktop"})
dots_dense = "." * 30000 + "192.0.2.1a" * 3200   # 62,000 bytes, as before
L.append({"name": "dots_then_dense_atoms_timed", "input": dots_dense, "expected": "." * 30000 + "192.0.2.0a" * 3200, "max_ms": 150,
          "why": "Lumen: 30,000 dots then 3,200 atoms (62,000 bytes; 4,000 of 1.1.1.1a before 2026-12-18). Measured 33.7 ms (old input) and 34.5 ms (this input) after the fix on Ren's Windows desktop"})

# 🏁 THE TWENTY DECIDERS (Fable's ruling 23:05: they become permanent). Expected outputs are the chosen
# design's (Lumen's 3'') as shown in compare_designs_RESULTS_2026-12-07.txt and read by the table,
# typed here as literals, NOT computed by the reference.
SHA1 = ":".join(["3a", "7f", "c2", "19", "e4", "5b", "08", "d1", "6c", "af", "92", "4e", "b7", "01", "fd", "28", "c3", "5a", "e9", "70"])
DECIDERS = [
    ("decider_leading_dot_host", "host.203.0.113.9", "host.203.0.113.0"),
    ("decider_letters_by_dots", "a.203.0.113.9.b", "a.203.0.113.0.b"),
    ("decider_fifth_cousin", "2001:db8:abcd:12::1.a", "2001:db8:abcd::.a"),
    ("decider_mapped_between_letters", "a.::ffff:203.0.113.9.b", "a.::ffff:203.0.113.0.b"),
    ("decider_triple_colon_tail", "client 2001:db8:abcd:12::: blocked", "client 2001:db8:abcd::: blocked"),
    ("decider_cert_fingerprint_untouched", "cert " + SHA1, "cert " + SHA1),
    ("decider_mac_untouched", "mac 3c:22:fb:12:34:56", "mac 3c:22:fb:12:34:56"),
    ("decider_timestamp_untouched", "at 21:14:07.123", "at 21:14:07.123"),
    ("decider_version_overmask", "SomeApp/1.2.3.4", "SomeApp/1.2.3.0"),
    ("decider_mapped_with_port", "::ffff:203.0.113.9:8080", "::ffff:203.0.113.0:8080"),
    ("decider_mapped_letter_glued", "::ffff:203.0.113.9b", "::ffff:203.0.113.0b"),
    ("decider_nat64_with_port", "64:ff9b::203.0.113.9:8080", "64:ff9b::203.0.113.0:8080"),
    ("decider_v6_letter_then_v4", "2001:db8:abcd:12::1.a.203.0.113.9", "2001:db8:abcd::.a.203.0.113.0"),
    ("decider_KNOWN_LIMIT_five_groups", "::ffff:203.0.113.9.5", "::.0.113.9.5"),
    ("decider_v6_dot_digit", "2001:db8:abcd:12::1.5", "2001:db8:abcd::.5"),
    ("decider_digit_dot_v6", "1.2001:db8:abcd:12::1", "1.2001:db8:abcd::"),
    ("decider_semver_prefix_v6", "v1.2.3.2001:db8:abcd:12::1", "v1.2.3.2001:db8:abcd::"),
    ("decider_v6_dotted_date", "2001:db8:abcd:12::1.2026.12.07", "2001:db8:abcd::.2026.12.07"),
    ("decider_v4_letter_glued", "203.0.113.9b", "203.0.113.0b"),
    ("decider_mixed_tail", "2001:db8:abcd:12::.::", "2001:db8:abcd::.::"),
]
for name, inp, exp in DECIDERS:
    why = "one of the twenty deciders from the side-by-side (2026-12-07)"
    if "KNOWN_LIMIT" in name:
        why = "KNOWN LIMIT pinned on purpose (Fable's ruling): malformed and the host leaks; any change to this output must be seen and argued"
    case(name, inp, exp, why)
glued = good.encode("utf-8").replace(b"203.0.113.57", bytes([0xFF]) + b"203.0.113.57" + bytes([0xFF]), 1)
L.append({"name": "non_utf8_byte_glued_to_address",
          "input": "<BYTES: basic_v4 with a 0xFF byte immediately before AND after the first '203.0.113.57'; exact bytes in raw_input_hex>",
          "raw_input_hex": glued.hex(),
          "expected": glued.decode("utf-8", errors="replace").replace("203.0.113.57", "203.0.113.0"),
          "why": "LUMEN: a bad byte touching an address must not hide it. The byte becomes U+FFFD, which is not a token character, so the address is its own token and masks"})

os.makedirs(os.path.dirname(os.path.abspath(__file__)), exist_ok=True)
out = {"written_by": "Ace (heartbeat arm, Claude Opus 5.5), 2026-12-06, from the spec only; +14 line cases +1 parser case on 2026-12-07 (Lumen's review list and bug hunt, Fable's rulings R1-R5)",
       "spec": "tests/RULES.md",
       "address_parser": [{"input": i, "valid": v, "why": w} for i, v, w in address_parser],
       "lines": L}
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "scrubber_tests.json")
with open(p, "w", encoding="utf-8", newline="\n") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
print(f"wrote {p}: {len(address_parser)} parser cases, {len(L)} line cases")
