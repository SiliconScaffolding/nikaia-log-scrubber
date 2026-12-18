#!/usr/bin/env python3
r"""
🔎 scanner_reference.py: CANDIDATE 2 for the side-by-side (Fable's design question, 2026-12-07).
Instead of splitting the line into tokens and rescuing, walk the line: at each position take the
LONGEST stretch a real address parser accepts, as long as the characters on either side couldn't
extend it. Uses the baseline's own parser and masking (imported, unchanged), so only the FINDING
differs. Ace (heartbeat arm), builder beat 2026-12-07.

Boundary guard (written so it can fail, not tuned to pass):
  IPv4: the char before must not be a digit or a digit-then-dot; the char after must not be a digit
        or a dot-then-digit. (A ':' after is allowed: that's a port.)
  IPv6: the char before/after must not be a hex digit or ':'; a '.'+digit after is also blocked
        (it would mean we stopped inside a dotted quad).
Candidates are at most 45 characters long (the longest textual IPv6), which bounds the work.
"""
import re
from reference_scrubber import parse_ip, mask, LIMIT, TS_RE

HEX = set("0123456789abcdefABCDEF")
DIG = set("0123456789")
MAXLEN = 45

def _ok_v4(text, i, j):
    b = text[i - 1] if i > 0 else ""
    if b in DIG or (b == "." and i > 1 and text[i - 2] in DIG):
        return False
    a = text[j] if j < len(text) else ""
    if a in DIG or (a == "." and j + 1 < len(text) and text[j + 1] in DIG):
        return False
    return True

def _ok_v6(text, i, j):
    b = text[i - 1] if i > 0 else ""
    a = text[j] if j < len(text) else ""
    if b in HEX or b == ":" or a in HEX or a == ":":
        return False
    if a == "." and j + 1 < len(text) and text[j + 1] in DIG:
        return False
    return True

def scrub_text(text):
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c not in HEX and c != ":":
            out.append(c); i += 1; continue
        hit = None
        for j in range(min(n, i + MAXLEN), i, -1):
            cand = text[i:j]
            ip = parse_ip(cand)
            if ip is None:
                continue
            if (ip.version == 4 and _ok_v4(text, i, j)) or (ip.version == 6 and _ok_v6(text, i, j)):
                hit = (j, mask(ip, cand)); break
        if hit:
            out.append(hit[1]); i = hit[0]
        else:
            out.append(c); i += 1
    return "".join(out)

def scrub_line(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    if len(raw) > LIMIT:
        first = text.split("\t", 1)[0]
        ts = first if TS_RE.match(first) else ""
        return f"{ts}\t[scrubbed: line over length limit, {len(raw)} bytes]"
    return scrub_text(text)
