#!/usr/bin/env python3
r"""
🔷 lumen3pp_reference.py: CANDIDATE 3'' for the side-by-side, Lumen's design (2026-12-07 21:49),
written down by Ace from his description so it can be run beside the baseline. Uses the baseline's
own parser, masking, R2 peel and R5 IPv4 rescue (imported, unchanged).

Lumen's steps:
  1. Find the IPv4 ATOMS in the token: maximal runs of digits and dots, outer dots stripped, that a
     real parser accepts as IPv4 (and NOTHING else becomes an atom: Fable's 3''b is withdrawn).
  2. Try the whole token as an IPv6 address (+ the R2 end rule for stray colons/dots).
  3. Otherwise split the token ONLY on dots that are OUTSIDE every atom. For each piece: try it as
     IPv6 (+ R2); if it isn't one, apply the IPv4 masks inside the piece (R5 rescue).
"""
import re
from reference_scrubber import parse_ip, mask, peel_candidates, rescue_v4, TOKEN_CHARS, LIMIT, TS_RE

RUN = re.compile(r"[0-9.]+")

def _atoms(tok):
    spans = []
    for m in RUN.finditer(tok):
        run = m.group(0)
        lead = len(run) - len(run.lstrip("."))
        core = run.strip(".")
        ip = parse_ip(core) if core else None
        if ip is not None and ip.version == 4:
            s = m.start() + lead
            spans.append((s, s + len(core)))
    return spans

def _as_v6(piece):
    """IPv6 whole, or after the R2 end peel. Returns the masked piece or None."""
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
    # 🔍 Lumen, 23:07: the old 'inside' check rescanned every atom for every dot (quadratic: 5.6 s on a
    # 64 KB line of dense addresses). Atoms are sorted and disjoint, so one pointer sweeps them once.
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
