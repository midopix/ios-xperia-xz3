#!/usr/bin/env python3
"""Redact device serial / IMEI from an FDT blob with equal-length placeholders.

The akatsuki DTB carries the live /chosen cmdline including
androidboot.serialno=<value> and oemandroidboot.imei=<value>. Replacing with
equal-length strings keeps every FDT offset valid. Run on extracted DTBs
before copying them into the repo (or into a boot image).
"""
import re, sys

RULES = [
    ('serialno', rb'(androidboot\.serialno=)([^ \x00]+)'),
    ('imei',     rb'(oemandroidboot\.imei=)([0-9]+)'),
    ('serial',   rb'(androidboot\.serial=)([^ \x00]+)'),
]


def redact(path):
    d = open(path, 'rb').read()
    originals = []
    for label, pattern in RULES:
        found = [m.group(2) for m in re.finditer(pattern, d)]
        for value in found:
            originals.append(value)
        def repl(m):
            return m.group(1) + b'0' * len(m.group(2))
        d, n = re.subn(pattern, repl, d)
        print('%s: redacted %d %s field(s)' % (path, n, label))

    # Fail closed: every original identifier must be gone from the blob.
    leaked = [v.decode('ascii', 'replace') for v in originals if v in d]
    if leaked:
        print('ERROR: original identifiers still present in %s: %s'
              % (path, leaked), file=sys.stderr)
        sys.exit(1)
    # And no remaining serialno/imei field may hold a non-placeholder value.
    for label, pattern in RULES:
        for m in re.finditer(pattern, d):
            if m.group(2).strip(b'0'):
                print('ERROR: %s still has a real value in %s' % (label, path),
                      file=sys.stderr)
                sys.exit(1)
    open(path, 'wb').write(d)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('usage: redact-dtb.py DTB [DTB ...]')
    for p in sys.argv[1:]:
        redact(p)
