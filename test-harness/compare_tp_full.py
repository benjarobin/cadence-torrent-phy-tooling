#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""
compare_tp_full.py -- compare the register-write output of tp-full-old and
tp-full-new for the same test case id.

Each of the two applications logs the register writes it would perform for a
given test case (one per configured PHY variant), as lines of the form:

    cdns-torrent-phy: write (field): 0xAAAAAAAA = 0xVVVV
    cdns-torrent-phy: write: 0xAAAAAAAA = 0xVVVV

For a given test-case id (e.g. ``single_dp_x4_100mhz_cdns``) the two programs
are run and compared register by register (by absolute address):

  * address written by both but with a different value  -> ERROR
  * address written by old but not by new (new writes fewer) -> WARNING each
  * address written by new but not by old (old writes fewer) -> DEBUG (ok)

Message verbosity is controlled with -v (enable debug) / -vv (even more
verbose).  Errors and warnings are always shown.

Usage:
    ./compare_tp_full.py                        # run and compare ALL test cases
    ./compare_tp_full.py <test-case-id> [...]   # compare the given id(s)

The full list of ids is printed by running either test application without
arguments.
"""

import argparse
import re
import subprocess
import sys

WRITE_RE = re.compile(
    r"^cdns-torrent-phy: write(?: \(field\))?: "
    r"(0x[0-9A-Fa-f]+) = (0x[0-9A-Fa-f]+)"
)

# Logging levels (lower = more verbose).
VERBOSE = 5
DEBUG = 10
INFO = 20
WARNING = 30
ERROR = 40

_LEVEL_NAMES = {
    ERROR: "ERROR",
    WARNING: "WARNING",
    INFO: "INFO",
    DEBUG: "DEBUG",
    VERBOSE: "VERBOSE",
}


class Logger:
    """Minimal leveled logger; prefix every line with the test case id."""

    def __init__(self, tcid, threshold):
        self.tcid = tcid
        self.threshold = threshold

    def _emit(self, level, msg):
        if level >= self.threshold:
            name = _LEVEL_NAMES.get(level, str(level))
            print(f"[{self.tcid}] {name}: {msg}")

    def verbose(self, fmt, *args):
        self._emit(VERBOSE, fmt % args if args else fmt)

    def debug(self, fmt, *args):
        self._emit(DEBUG, fmt % args if args else fmt)

    def info(self, fmt, *args):
        self._emit(INFO, fmt % args if args else fmt)

    def warning(self, fmt, *args):
        self._emit(WARNING, fmt % args if args else fmt)

    def error(self, fmt, *args):
        self._emit(ERROR, fmt % args if args else fmt)


def run_app(prog, tcid):
    """Run an application for tcid and return {address: value}."""
    proc = subprocess.run([prog, tcid], check=False, capture_output=True, text=True)
    regs = {}
    for line in proc.stdout.splitlines():
        m = WRITE_RE.match(line.strip())
        if m:
            regs[int(m.group(1), 16)] = int(m.group(2), 16)
    return regs


def compare(tcid, old_prog, new_prog, threshold):
    log = Logger(tcid, threshold)
    old = run_app(old_prog, tcid)
    new = run_app(new_prog, tcid)

    log.debug("tp-full-old wrote %d registers", len(old))
    log.debug("tp-full-new wrote %d registers", len(new))

    errors = 0
    warnings = 0

    old_addrs = set(old)
    new_addrs = set(new)

    # Addresses written by both: values must match.
    for addr in sorted(old_addrs & new_addrs):
        if old[addr] != new[addr]:
            errors += 1
            log.error(
                "register 0x%08X differs: old=0x%04X new=0x%04X",
                addr,
                old[addr],
                new[addr],
            )
        else:
            log.verbose("register 0x%08X matches (0x%04X)", addr, old[addr])

    # Written by new only: old writes fewer registers than new -- acceptable.
    for addr in sorted(new_addrs - old_addrs):
        log.debug(
            "tp-full-old wrote fewer registers: missing "
            "0x%08X (= 0x%04X) present in new",
            addr,
            new[addr],
        )

    # Written by old only: new writes fewer registers than old -- warn.
    for addr in sorted(old_addrs - new_addrs):
        warnings += 1
        log.warning(
            "tp-full-new wrote fewer registers: 0x%08X (= 0x%04X) written by old only",
            addr,
            old[addr],
        )

    log.info("done: %d register diffs, %d extra-old registers", errors, warnings)
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compare register writes of tp-full-old vs tp-full-new."
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="-v enables debug messages; -vv adds more detail",
    )
    parser.add_argument(
        "tests",
        nargs="*",
        help="test case id(s) to compare (default: all ids from the applications)",
    )
    parser.add_argument(
        "--old", default="./tp-full-old", help="path to the 'old' application"
    )
    parser.add_argument(
        "--new", default="./tp-full-new", help="path to the 'new' application"
    )
    args = parser.parse_args(argv)

    if args.verbose >= 2:
        threshold = VERBOSE
    elif args.verbose == 1:
        threshold = DEBUG
    else:
        threshold = WARNING

    if args.tests:
        test_ids = list(args.tests)
    else:
        # Fetch the full list from the old app (both lists are identical).
        proc = subprocess.run([args.old], check=True, capture_output=True, text=True)
        test_ids = [
            line.strip()
            for line in proc.stdout.splitlines()
            if line.strip() and not line.startswith("unknown test case")
        ]

    total_errors = 0
    summary = Logger("<summary>", threshold)

    for tcid in test_ids:
        summary.debug("comparing test case: %s", tcid)
        # Re-run a lightweight logger per id from compare(), so we get the
        # per-id numbers by aggregating from compare()'s return.
        errors = compare(tcid, args.old, args.new, threshold)
        total_errors += errors

    summary.info(
        "compared %d test case(s), %d register value error(s)",
        len(test_ids),
        total_errors,
    )

    # Non-zero exit if any value difference was found.
    return 1 if total_errors else 0


if __name__ == "__main__":
    sys.exit(main())
