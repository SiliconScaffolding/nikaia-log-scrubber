# Variant: Nikaia's own `net::IpAddr` decides what an address is

Asked for by Nikaia's team (2026-12-19). Identical to `src/main.nika` except `parse_ip`, which
asks `net::IpAddr::parse` (built in Nikaia 0.0.1796, after this program's first version) and reads
its canonical text back for the numbers the masking rules need. So any place this version and the
main one differ is a difference between the two PARSERS.

Result at Nikaia `ca6f0cb8a`: 25 / 25 parser cases, 70 / 70 line cases, 5 / 5 stream cases, and
0 differences against the Python reference in 60,000 fuzz lines (seeds 1, 2, 3). Their parser
accepts and refuses exactly what Python's does on everything we tried, `010.1.1.1` and the
IPv4-mapped forms included.

    cd variants/net-ipaddr && nikaia build
    SCRUBBER=variants/net-ipaddr/target/nikaia/bin/nikaia-log-scrubber-netip python3 tests/run_tests.py
