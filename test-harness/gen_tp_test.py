#!/usr/bin/env python3
"""Regenerate the generated parts of the tp-test harnesses from the driver.

The userspace harnesses mirror the serialized register programming of the
drivers/phy/cadence/phy-cadence-torrent.c driver.  Two regions of each harness
are generated from the driver source:

  * definitions  - register macros, technology tags, revisions, enums
  * functions    - the relevant tp_write_*() helpers and callers

The surrounding harness (includes, integer shims, trimmed struct copies,
tp_reg_write() and main()) is hand-written and is preserved as-is between the
markers.

Supported targets:
  pll     - tp-test-pll.c     : tp_write_pll_regs() and helpers
  refclk  - tp-test-refclk.c  : tp_write_refclk_regs() and helpers

Usage:
  python3 gen_tp_test.py --target pll            # rewrite tp-test-pll.c
  python3 gen_tp_test.py --target refclk         # rewrite tp-test-refclk.c
  python3 gen_tp_test.py --target refclk --check # exit 1 if out of date
"""

import argparse
import re
import sys
from pathlib import Path

DEFS_BEGIN = "/* >>> BEGIN GENERATED: definitions <<< */"
DEFS_END = "/* >>> END GENERATED: definitions <<< */"
FUNCS_BEGIN = "/* >>> BEGIN GENERATED: functions <<< */"
FUNCS_END = "/* >>> END GENERATED: functions <<< */"


def gen_note(target: str) -> str:
    return (
        "/*\n"
        " * Code between the BEGIN/END GENERATED markers is produced\n"
        " * by gen_tp_test.py from phy-cadence-torrent.c.  Do not edit it\n"
        f" * by hand: run 'python3 gen_tp_test.py --target {target}' after\n"
        " * changing the driver.\n"
        " */"
    )


def find_matching(text: str, open_idx: int) -> int:
    """Return the index of the brace matching text[open_idx] ('{').

    Braces inside comments, strings and character literals are ignored.
    """
    assert text[open_idx] == "{"
    depth = 0
    i = open_idx
    state = "code"  # code | line_comment | block_comment | string | char
    while i < len(text):
        c = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""

        if state == "code":
            if c == "/" and nxt == "/":
                state, i = "line_comment", i + 2
                continue
            if c == "/" and nxt == "*":
                state, i = "block_comment", i + 2
                continue
            if c == '"':
                state, i = "string", i + 1
                continue
            if c == "'":
                state, i = "char", i + 1
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return i
        elif state == "line_comment":
            if c == "\n":
                state = "code"
        elif state == "block_comment":
            if c == "*" and nxt == "/":
                state, i = "code", i + 2
                continue
        elif state == "string":
            if c == "\\":
                i += 2
                continue
            if c == '"':
                state = "code"
        elif state == "char":
            if c == "\\":
                i += 2
                continue
            if c == "'":
                state = "code"
        i += 1
    raise ValueError("unbalanced braces")


def extract_braced_construct(text: str, name: str) -> str:
    """Extract a top-level '{ ... }' construct such as an enum definition."""
    match = re.search(r"\b" + re.escape(name) + r"\s*\{", text)
    if not match:
        raise LookupError(f"'{name}' not found in driver source")
    close_idx = find_matching(text, match.end() - 1)

    # Include a trailing ';' (enum/struct typedefs) if present.
    end_idx = close_idx + 1
    while end_idx < len(text) and text[end_idx] in " \t":
        end_idx += 1
    if end_idx < len(text) and text[end_idx] == ";":
        end_idx += 1

    line_start = text.rfind("\n", 0, match.start()) + 1
    return text[line_start:end_idx]


def extract_function(text: str, name: str) -> str:
    """Extract a 'static <ret> name(...) { ... }' definition, comments kept."""
    pattern = re.compile(r"^static\s+[^\n]*?\b" + re.escape(name) + r"\s*\(",
                         flags=re.MULTILINE)
    match = pattern.search(text)
    if not match:
        raise LookupError(f"static function '{name}' not found in driver source")

    # Scan the parameter list up to its closing parenthesis.
    depth = 0
    i = match.end() - 1  # index of '('
    while True:
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                break
        i += 1

    # The body must start right after the parameter list.
    j = i + 1
    while j < len(text) and text[j] in " \t\r\n":
        j += 1
    if text[j] != "{":
        raise LookupError(f"'{name}': expected '{{' after parameter list")

    close_idx = find_matching(text, j)
    line_start = text.rfind("\n", 0, match.start()) + 1
    return text[line_start:close_idx + 1]


def _collect_define(lines: list[str], start: int) -> tuple[list[str], int]:
    """Collect a '#define' line and its backslash-continuation lines."""
    block = [lines[start]]
    i = start + 1
    while i < len(lines) and block[-1].rstrip().endswith("\\"):
        block.append(lines[i])
        i += 1
    return block, i


def extract_macro(text: str, name: str) -> str:
    """Extract a single '#define name ...' with continuation lines."""
    lines = text.splitlines()
    for line_no, line in enumerate(lines, start=1):
        if re.match(r"#\s*define\s+" + re.escape(name) + r"\b", line):
            block, _ = _collect_define(lines, line_no - 1)
            return "\n".join(block)
    raise LookupError(f"macro '{name}' not found in driver source")


def extract_macro_group(text: str, prefix: str) -> list[str]:
    """Extract all '#define prefix*' macros (with continuations), in order."""
    macros = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if re.match(r"#\s*define\s+" + re.escape(prefix) + r"\w*", lines[i]):
            block, i = _collect_define(lines, i)
            macros.append("\n".join(block))
            continue
        i += 1
    return macros


def extract_macro_list(text: str, names: list[str]) -> list[str]:
    """Extract the given macros by name, in order."""
    return [extract_macro(text, name) for name in names]


# ---------------------------------------------------------------------------
# Target: pll (tp-test-pll.c)
# ---------------------------------------------------------------------------

PLL_FUNCTIONS = [
    "tp_calc_pcie_pll_fb_div_mode",
    "tp_get_pll_lock_cnt_subtract",
    "tp_is_pll_fractional_mode_required",
    "tp_calc_pll_ref_clk_reg",
    "tp_write_ssc_ctrl",
    "tp_calc_pll_fb_div_clk_khz",
    "tp_write_pll_vco_regs",
    "tp_write_pll_lock_regs",
    "tp_write_pll_fd_div_regs",
    "tp_write_pll_itrim_reg",
    "tp_write_pll_ctrl_reg",
    "tp_write_pll_cp_padj",
    "tp_write_pll_cp_iadj",
    "tp_write_pll_filt_padj",
    "tp_write_pll_regs",
]


def generate_pll_defs(src: str, target: str) -> str:
    parts = [
        gen_note(target),
        "",
        "/* Cadence PHY common registers, PLL related */",
        *extract_macro_group(src, "CMN_PLLx_"),
        *extract_macro_group(src, "CMN_PDIAG_PLLx_"),
        "",
        "/* Revisions and revision masks */",
        extract_braced_construct(src, "enum tp_revision"),
        *extract_macro_group(src, "REV_MSK_"),
        "",
        "/* Technology tags */",
        *extract_macro_group(src, "TECH_"),
        "",
        "/* PHY standards */",
        extract_braced_construct(src, "enum tp_std_type"),
        extract_macro(src, "STD_FLAG_PCIE_ML"),
        "",
        "/* PLL feedback divider modes */",
        extract_braced_construct(src, "enum tp_pll_fb_div_mode"),
        extract_braced_construct(src, "enum tp_pll_id"),
    ]
    return "\n".join(parts)


def generate_pll_funcs(src: str, target: str) -> str:
    parts = [gen_note(target)]
    for name in PLL_FUNCTIONS:
        parts.append(extract_function(src, name))
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Target: refclk (tp-test-refclk.c)
# ---------------------------------------------------------------------------

REFCLK_FUNCTIONS = [
    "tp_write_lanes_reg",
    "tp_write_standards_lanes_reg",
    "tp_calc_refclk_reg",
    "tp_calc_refclk_div_shift",
    "tp_calc_pll_lock_tmr",
    "tp_write_refclk_regs",
]

REFCLK_REG_MACROS = [
    "CMN_SSM_BIAS_TMR",
    "CMN_PLLSM0_PLLPRE_TMR",
    "CMN_PLLSM0_PLLLOCK_TMR",
    "CMN_PLLSM1_PLLPRE_TMR",
    "CMN_PLLSM1_PLLLOCK_TMR",
    "CMN_BGCAL_INIT_TMR",
    "CMN_BGCAL_ITER_TMR",
    "CMN_IBCAL_INIT_TMR",
    "CMN_TXPUCAL_INIT_TMR",
    "CMN_TXPUCAL_ITER_TMR",
    "CMN_TXPDCAL_INIT_TMR",
    "CMN_TXPDCAL_ITER_TMR",
    "CMN_RXCAL_INIT_TMR",
    "CMN_RXCAL_ITER_TMR",
    "CMN_SD_CAL_INIT_TMR",
    "CMN_SD_CAL_ITER_TMR",
    "CMN_SD_CAL_REFTIM_START",
    "CMN_SD_CAL_PLLCNT_START",
    "TX_RCVDET_ST_TMR",
    "RX_SDCAL0_INIT_TMR",
    "RX_SDCAL0_ITER_TMR",
    "RX_SDCAL1_INIT_TMR",
    "RX_SDCAL1_ITER_TMR",
]

REFCLK_DEF_MACROS = [
    "MAX_NUM_LANES",
    "MAX_NUM_STANDARDS",
    "TORRENT_TX_LANE_CDB_OFFSET",
    "TORRENT_RX_LANE_CDB_OFFSET",
]


def generate_refclk_defs(src: str, target: str) -> str:
    parts = [
        gen_note(target),
        "",
        *extract_macro_list(src, REFCLK_DEF_MACROS),
        "",
        "/* Cadence PHY common registers, reference clock and calibration timers */",
        *extract_macro_list(src, REFCLK_REG_MACROS),
        "",
        "/* Technology tags */",
        *extract_macro_group(src, "TECH_"),
        "",
        "enum tp_pll_id { PLL0_MODE0, PLL0_MODE1, PLL1_MODE0, TP_NB_PLLS };",
    ]
    return "\n".join(parts)


def generate_refclk_funcs(src: str, target: str) -> str:
    parts = [gen_note(target)]
    for name in REFCLK_FUNCTIONS:
        parts.append(extract_function(src, name))
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------

TARGETS = {
    "pll": {
        "harness": "tp-test-pll.c",
        "defs": generate_pll_defs,
        "funcs": generate_pll_funcs,
    },
    "refclk": {
        "harness": "tp-test-refclk.c",
        "defs": generate_refclk_defs,
        "funcs": generate_refclk_funcs,
    },
}


def guess_target(test_name: str) -> str | None:
    if "refclk" in test_name:
        return "refclk"
    if "pll" in test_name:
        return "pll"
    return None


def regenerate(test_text: str, defs: str, funcs: str) -> str:
    """Replace both generated regions of the harness."""
    for begin, end, content in (
        (DEFS_BEGIN, DEFS_END, defs),
        (FUNCS_BEGIN, FUNCS_END, funcs),
    ):
        pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.DOTALL)
        replacement = begin + "\n" + content.rstrip() + "\n" + end
        test_text, count = pattern.subn(replacement, test_text, count=1)
        if count != 1:
            raise SystemExit(f"error: marker {begin!r} not found in harness")
    return test_text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", choices=sorted(TARGETS),
                        help="harness target; defaults to the target inferred "
                             "from --test")
    parser.add_argument("--src", default="phy-cadence-torrent.c",
                        help="driver source to extract from (default: %(default)s)")
    parser.add_argument("--test", default=None,
                        help="harness to update (default: the target's harness)")
    parser.add_argument("--check", action="store_true",
                        help="only verify the harness is up to date")
    args = parser.parse_args()

    src_path = Path(args.src)
    test_path = Path(args.test) if args.test else None
    if not src_path.is_file():
        print(f"error: {src_path} does not exist", file=sys.stderr)
        return 2

    target = args.target
    if target is None:
        target = guess_target(test_path.name if test_path else "tp-test-pll.c")
        if target is None:
            print("error: cannot infer target from --test; pass --target "
                  "{pll,refclk}", file=sys.stderr)
            return 2

    cfg = TARGETS[target]
    if test_path is None:
        test_path = Path(cfg["harness"])

    src = src_path.read_text()
    try:
        defs = cfg["defs"](src, target)
        funcs = cfg["funcs"](src, target)
    except LookupError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if not test_path.is_file():
        print(f"error: {test_path} does not exist; it must contain the markers "
              f"{DEFS_BEGIN!r} and {FUNCS_BEGIN!r}", file=sys.stderr)
        return 2

    current = test_path.read_text()
    try:
        updated = regenerate(current, defs, funcs)
    except SystemExit as error:
        print(error, file=sys.stderr)
        return 2

    if args.check:
        if updated == current:
            print(f"{test_path}: up to date")
            return 0
        print(f"{test_path}: out of date (run 'python3 gen_tp_test.py "
              f"--target {target}')", file=sys.stderr)
        return 1

    if updated == current:
        print(f"{test_path}: already up to date")
        return 0

    test_path.write_text(updated)
    print(f"{test_path}: regenerated from {src_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
