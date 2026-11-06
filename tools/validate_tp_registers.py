#!/usr/bin/env python3
"""Compare TP register writes from standard input with a PMA CSV file."""

import argparse
import logging
import re
import sys
from pathlib import Path

LOG = logging.getLogger(__name__)

PMA_REG_PREFIX = "PMA_REG:"
TP_WRITE_RE = re.compile(
    r"cdns-torrent-phy.*: write:\s*0x[0-9a-fA-F]+\s+\[([^]\(]+)(?:\([^]]*\))?\]\s*=\s*(0x[0-9a-fA-F]+)\s*$"
)
WINDOWS_HEX_RE = re.compile(r"^(?:\d+)?['\u2019]h([0-9a-fA-F]+)$", re.IGNORECASE)


def parse_expected_value(value_text: str) -> int:
    """Parse conventional and Verilog-style hexadecimal register values."""
    match = WINDOWS_HEX_RE.match(value_text)
    if match:
        return int(match.group(1), 16)
    return int(value_text, 0)


def read_expected_values_with_encoding(csv_path: Path, encoding: str) -> dict[str, int]:
    """Return first expected values from *csv_path*, decoded with *encoding*."""
    expected_values: dict[str, int] = {}

    with csv_path.open(encoding=encoding) as csv_file:
        for line_number, line in enumerate(csv_file, start=1):
            if not line.startswith(PMA_REG_PREFIX):
                continue

            fields = line.rstrip("\r\n").split(";")
            if len(fields) < 4:
                LOG.debug("Ignoring malformed PMA_REG line %d", line_number)
                continue

            register_name = fields[0][len(PMA_REG_PREFIX) :].strip()
            value_text = fields[3].strip()
            try:
                expected_values.setdefault(
                    register_name, parse_expected_value(value_text)
                )
            except ValueError:
                LOG.debug(
                    "Ignoring PMA_REG line %d with invalid value %r",
                    line_number,
                    value_text,
                )

    return expected_values


def read_expected_values(csv_path: Path) -> dict[str, int]:
    """Return first expected values, accepting UTF-8 and Windows-1252 CSVs."""
    try:
        return read_expected_values_with_encoding(csv_path, "utf-8")
    except UnicodeDecodeError:
        LOG.debug("%s is not UTF-8; retrying with Windows-1252", csv_path)
        return read_expected_values_with_encoding(csv_path, "cp1252")


def check_writes(expected_values: dict[str, int], lines) -> int:
    """Check TP writes in *lines* and return the number of failures."""
    failures = 0

    for line_number, line in enumerate(lines, start=1):
        match = TP_WRITE_RE.search(line.rstrip("\r\n"))
        if not match:
            continue

        register_name, actual_text = match.groups()
        actual_value = int(actual_text, 0)
        expected_value = expected_values.get(register_name)

        if expected_value is None:
            LOG.error(
                "%s: no expected value in CSV (written %s)", register_name, actual_text
            )
            failures += 1
        elif actual_value != expected_value:
            LOG.error(
                "%s: wrote %s, expected 0x%04X",
                register_name,
                actual_text,
                expected_value,
            )
            failures += 1
        else:
            LOG.info(
                "%s: wrote %s, expected 0x%04X (match)",
                register_name,
                actual_text,
                expected_value,
            )

    return failures


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare TP register writes read from stdin against a PMA CSV file."
    )
    parser.add_argument(
        "csv_file", type=Path, help="CSV file containing PMA_REG expected values"
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="show comparison results; specify twice for debug output",
    )
    args = parser.parse_args()

    log_level = (
        logging.DEBUG
        if args.verbose >= 2
        else (logging.INFO if args.verbose else logging.WARNING)
    )
    logging.basicConfig(level=log_level, format="%(levelname)s: %(message)s")

    try:
        expected_values = read_expected_values(args.csv_file)
    except OSError as error:
        LOG.error("Cannot read %s: %s", args.csv_file, error)
        return 2

    if not expected_values:
        LOG.error("No valid PMA_REG entries found in %s", args.csv_file)
        return 2

    return 1 if check_writes(expected_values, sys.stdin) else 0


if __name__ == "__main__":
    sys.exit(main())
