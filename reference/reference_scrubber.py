#!/usr/bin/env python3
r"""
🧪 reference_scrubber.py: a tiny Python scrubber that follows the spec, used ONLY to check that the
expected answers in scrubber_tests.json are right (a test file with wrong answers is worse than none).
It is not the deliverable; the deliverable is in Nikaia. Ace (heartbeat arm), 2026-12-06.

Run: python reference_scrubber.py   -> checks every case, prints PASS/FAIL, exit 0 only if all pass.
"""
import ipaddress, json, os, re, sys, time

LIMIT = 65536
TOKEN_CHARS = re.compile(r"[0-9A-Fa-f:.]+")
TS_RE = re.compile(r"^\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}(\.\d+)?$")

def parse_ip(s):
    """Rust std::net-style: the WHOLE string must be an address. Python's ipaddress also rejects
    IPv4 leading zeros (since 3.9.5) and zone IDs only parse with '%', which our tokenizer never keeps."""
    if not s or "%" in s:
        return None
    try:
        return ipaddress.ip_address(s)
    except ValueError:
        return None

def mask(ip, original):
    if ip.version == 4:
        return str(ipaddress.ip_network(f"{ip}/24", strict=False).network_address)
    m = ip.ipv4_mapped
    if m is not None:
        # 🗣️ FABLE R1 (2026-12-07 21:08, final 21:09): zero the last 8 bits and write the address back in the
        # notation it arrived in, case kept. Never splice one notation into the other.
        if "." in original:
            # dotted in, dotted out: the prefix is unchanged, so it keeps its input case (Lumen's uppercase case)
            prefix = original[: original.rfind(":") + 1]
            return prefix + str(ipaddress.ip_network(f"{m}/24", strict=False).network_address)
        # pure hex in, pure hex out. Mask the NUMBER, never cut characters (Lumen: '::ffff:cb00:79' is 0x0079).
        # The last 8 bits always live in the last group; if the address ends in '::' they are already zero.
        head, _, last = original.rpartition(":")
        if last == "":
            return original
        value = int(last, 16) & 0xFF00
        text = format(value, "X" if any(c in "ABCDEF" for c in last) else "x")
        return head + ":" + text
    return str(ipaddress.ip_network(f"{ip}/48", strict=False).network_address)

def peel_candidates(tok):
    """🗣️ FABLE R2, restated 21:11 (covers mixes): take the WHOLE run of dots and colons at each end of
    the token, mixed or not. Tail: keep '::' only if that run STARTS with two colons, else keep nothing.
    Head: keep '::' only if that run ENDS with two colons, else nothing. At most FOUR candidates, longest
    first. Never a search, never recursion (Lumen's blow-up warning). Returns (start, end) slices."""
    head = len(tok) - len(tok.lstrip(".:"))
    if head == len(tok):           # nothing but dots and colons
        return []
    tail = len(tok) - len(tok.rstrip(".:"))
    head_run, tail_run = tok[:head], tok[len(tok) - tail:]
    starts = ([head - 2] if head_run.endswith("::") else []) + [head]
    ends = ([len(tok) - tail + 2] if tail_run.startswith("::") else []) + [len(tok) - tail]
    combos = [(st, en) for st in starts for en in ends]
    combos.sort(key=lambda c: -(c[1] - c[0]))
    return combos

def scrub_token_r1r5(tok):
    # The whole-token test always comes first, so '::1' is never peeled.
    got = scrub_core(tok)
    if got != tok:
        return got
    for start, end in peel_candidates(tok):
        cand = tok[start:end]
        got = scrub_core(cand)
        if got != cand:
            return tok[:start] + got + tok[end:]
    # R4 (IPv6 half): a dot can only appear in IPv6 inside its final dotted quad, so a dot BEFORE the
    # first colon is peeled through and the rest retried (one level: the rest has no dot before its colon).
    colon = tok.find(":")
    if colon > 0 and "." in tok[:colon]:
        cut = tok.rfind(".", 0, colon) + 1
        rest = tok[cut:]
        got = scrub_token_r1r5(rest)
        if got != rest:
            return tok[:cut] + got
    return tok

RUN = re.compile(r"[0-9.]+")

def rescue_v4(piece):
    """IPv4 rescue for one colon-separated piece. 🗣️ FABLE R5 (21:11, replaces R4's first half): an IPv4
    address is digits and dots only, so a LETTER is a separator. Test each maximal run of digits and dots
    on its own, dots stripped from its ends (R3). '203.0.113.9b', 'a203.0.113.9', 'a.203.0.113.9.b' all
    mask. Accepted over-masking: a four-part number inside hex text (fail closed). Returns None if nothing
    in the piece was masked."""
    changed = False
    def one(m):
        nonlocal changed
        run = m.group(0)
        lead = len(run) - len(run.lstrip("."))
        core = run.strip(".")
        ip = parse_ip(core) if core else None
        if ip is None or ip.version != 4:
            return run
        changed = True
        return run[:lead] + mask(ip, core) + run[lead + len(core):]
    out = RUN.sub(one, piece)
    return out if changed else None

def scrub_core(tok):
    ip = parse_ip(tok)
    if ip is not None:
        return mask(ip, tok)
    # 🐙+Fable (12-06 08:32): split on EVERY colon and rescue each piece that holds an IPv4, leaving the
    # rest as it was. Covers v4:port, ':v4', 'abc:v4', and (R4) a token with no colon at all.
    # Stated limit: an IPv6 glued to other hex text by a COLON is not rescued.
    pieces = tok.split(":")
    changed = False
    out = []
    for pc in pieces:
        r = rescue_v4(pc)
        if r is not None:
            out.append(r); changed = True
        else:
            out.append(pc)
    if changed:
        return ":".join(out)
    return tok

def scrub_line_r1r5(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    if len(raw) > LIMIT:
        first = text.split("\t", 1)[0]
        ts = first if TS_RE.match(first) else ""
        return f"{ts}\t[scrubbed: line over length limit, {len(raw)} bytes]"
    return TOKEN_CHARS.sub(lambda m: scrub_token_r1r5(m.group(0)), text)


# ==========================================================================================
# ⭐ THE CHOSEN DESIGN (Fable's ruling 2026-12-07 23:05, after the side-by-side): LUMEN'S 3''.
# Principle (Lumen): only what a real parser accepts becomes an atom, never a raw digit-and-dot shape.
#   1. IPv4 ATOMS first: maximal digit-and-dot runs, outer dots stripped, that parse as IPv4.
#   2. Whole token as IPv6 (+ R2 end peel).
#   3. Else split ONLY on dots outside every atom; each piece: IPv6 (+R2), else R5 IPv4 rescue.
# The R1-R5 finder above (scrub_token_r1r5) is kept for the side-by-side, not used by the checker.
# ==========================================================================================

def _atoms(tok):
    spans = []
    for m in RUN.finditer(tok):
        run = m.group(0)
        lead = len(run) - len(run.lstrip("."))
        core = run.strip(".")
        ip = parse_ip(core) if core else None
        if ip is not None and ip.version == 4:
            s0 = m.start() + lead
            spans.append((s0, s0 + len(core)))
    return spans

def _as_v6(piece):
    ip = parse_ip(piece)
    if ip is not None and ip.version == 6:
        return mask(ip, piece)
    for start, end in peel_candidates(piece):
        cand = piece[start:end]
        ip = parse_ip(cand)
        if ip is not None and ip.version == 6:
            return piece[:start] + mask(ip, cand) + piece[end:]
    return None

def _piece(piece):
    if not piece:
        return piece
    v6 = _as_v6(piece)
    if v6 is not None:
        return v6
    r = rescue_v4(piece)
    return r if r is not None else piece

def scrub_token(tok):
    v6 = _as_v6(tok)
    if v6 is not None:
        return v6
    atoms = _atoms(tok)
    # 🔍 Lumen 23:07: one forward pointer over sorted, disjoint atoms (linear, never stalls)
    ai = 0
    pieces, start = [], 0
    for k, ch in enumerate(tok):
        if ch == ".":
            while ai < len(atoms) and atoms[ai][1] <= k:
                ai += 1
            if not (ai < len(atoms) and atoms[ai][0] <= k):
                pieces.append(tok[start:k])
                start = k + 1
    pieces.append(tok[start:])
    return ".".join(_piece(p) for p in pieces)

def scrub_line(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    if len(raw) > LIMIT:
        first = text.split("\t", 1)[0]
        ts = first if TS_RE.match(first) else ""
        return f"{ts}\t[scrubbed: line over length limit, {len(raw)} bytes]"
    return TOKEN_CHARS.sub(lambda m: scrub_token(m.group(0)), text)

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    d = json.load(open(os.path.join(here, "..", "tests", "scrubber_tests.json"), encoding="utf-8"))
    fails = 0
    for c in d["address_parser"]:
        got = parse_ip(c["input"]) is not None
        ok = got == c["valid"]
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  parser  {c['input']!r:45} want {c['valid']} got {got}")
    for c in d["lines"]:
        if c["input"].startswith("<BYTES:"):
            raw = c["raw_input_hex"] and bytes.fromhex(c["raw_input_hex"])
        else:
            raw = c["input"].encode("utf-8")
        t0 = time.perf_counter()
        got = scrub_line(raw)
        ms = (time.perf_counter() - t0) * 1000
        ok = got == c["expected"] and ms <= c.get("max_ms", float("inf"))
        if "max_ms" in c:
            print(f"      timed: {ms:.2f} ms (limit {c['max_ms']} ms)")
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  line    {c['name']}")
        if not ok:
            print("   want:", c["expected"][:300]); print("   got: ", got[:300])
    print(f"\n{fails} failure(s). (search complete: {len(d['address_parser'])} parser + {len(d['lines'])} line cases)")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
