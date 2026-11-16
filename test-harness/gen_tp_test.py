#!/usr/bin/env python3
"""Regenerate the generated parts of the tp-test harnesses from the driver.

The userspace harnesses mirror the serialized register programming of the
drivers/phy/cadence/phy-cadence-torrent.c driver.  Two regions of each harness
are generated from the driver source:

  * definitions  - register macros, standards/enums, link configurations
  * functions    - the relevant tp_*() helpers and callers

The surrounding harness (includes, integer shims, trimmed struct copies,
tp_reg_write() and main()) is hand-written and is preserved as-is between the
markers.

Supported targets:
  pll     - tp-test-pll.c     : tp_write_pll_regs() and helpers
  refclk  - tp-test-refclk.c  : tp_write_refclk_regs() and helpers
  full    - tp-full-new.c     : the whole tp_configure_links() path

Usage:
  python3 gen_tp_test.py --target pll            # rewrite tp-test-pll.c
  python3 gen_tp_test.py --target refclk         # rewrite tp-test-refclk.c
  python3 gen_tp_test.py --target full           # rewrite tp-full-new.c
  python3 gen_tp_test.py --target full --check   # exit 1 if out of date
  python3 gen_tp_test.py --strip                 # empty the code between the
                                                 # BEGIN/END GENERATED markers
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


def extract_array(text: str, name: str) -> str:
    """Extract a 'static ... name[] = { ... };' definition (comments kept)."""
    match = re.search(r"\b" + re.escape(name) + r"\s*\[\s*\]\s*=\s*\{", text)
    if not match:
        raise LookupError(f"array '{name}' not found in driver source")
    close_idx = find_matching(text, match.end() - 1)

    # Include a trailing ';'.
    end_idx = close_idx + 1
    while end_idx < len(text) and text[end_idx] in " \t":
        end_idx += 1
    if end_idx < len(text) and text[end_idx] == ";":
        end_idx += 1

    line_start = text.rfind("\n", 0, match.start()) + 1
    return text[line_start:end_idx]


def extract_function(text: str, name: str) -> str:
    """Extract a 'static <ret> name(...) { ... }' definition, comments kept."""
    pattern = re.compile(
        r"^static\s+[^\n]*?\b" + re.escape(name) + r"\s*\(", flags=re.MULTILINE
    )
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
    return text[line_start : close_idx + 1]


def extract_functions_in_order(text: str, names: list[str]) -> list[str]:
    """Return @names ordered by their first *definition* in the driver source.

    The driver contains no static forward-declaration, so this order guarantees
    that every callee is defined before its caller.
    """
    positions = []
    for name in names:
        match = re.search(
            r"^static\s+[^\n]*?\b" + re.escape(name) + r"\s*\(", text, re.MULTILINE
        )
        if match:
            positions.append((match.start(), name))
    return [name for _, name in sorted(positions)]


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
    "tp_write_links_lanes_reg",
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
# Target: full (tp-full-new.c) - the whole tp_configure_links() path
# ---------------------------------------------------------------------------

FULL_DEF_MACROS = [
    "MAX_NUM_LANES",
    "MAX_NUM_STANDARDS",
    "TORRENT_TX_LANE_CDB_OFFSET",
    "TORRENT_RX_LANE_CDB_OFFSET",
    "TORRENT_PHY_PCS_COMMON_OFFSET",
    "TORRENT_PHY_PMA_COMMON_OFFSET",
    "REG_COMPUTED",
]

# Non-parameterized register macros used by the generated functions.
FULL_REG_MACROS = [
    "PHY_PLL_CFG",
    "CMN_SSM_BIAS_TMR",
    "CMN_PLLSM0_PLLPRE_TMR",
    "CMN_PLLSM0_PLLLOCK_TMR",
    "CMN_PLLSM1_PLLPRE_TMR",
    "CMN_PLLSM1_PLLLOCK_TMR",
    "CMN_BGCAL_INIT_TMR",
    "CMN_BGCAL_ITER_TMR",
    "CMN_IBCAL_INIT_TMR",
    "CMN_CDIAG_CDB_PWRI_OVRD",
    "CMN_CDIAG_XCVRC_PWRI_OVRD",
    "CMN_DIAG_BIAS_OVRD1",
    "CMN_RXCAL_INIT_TMR",
    "CMN_RXCAL_ITER_TMR",
    "CMN_SD_CAL_INIT_TMR",
    "CMN_SD_CAL_ITER_TMR",
    "CMN_SD_CAL_REFTIM_START",
    "CMN_SD_CAL_PLLCNT_START",
    "CMN_TXPUCAL_TUNE",
    "CMN_TXPUCAL_INIT_TMR",
    "CMN_TXPUCAL_ITER_TMR",
    "CMN_TXPDCAL_TUNE",
    "CMN_TXPDCAL_INIT_TMR",
    "CMN_TXPDCAL_ITER_TMR",
    "PHY_PIPE_USB3_GEN2_PRE_CFG0",
    "PHY_PIPE_USB3_GEN2_POST_CFG0",
    "PHY_PIPE_USB3_GEN2_POST_CFG1",
    "PHY_PMA_CMN_CTRL1",
    "TX_TXCC_CTRL",
    "TX_TXCC_CPOST_MULT_00",
    "TX_TXCC_CPOST_MULT_01",
    "TX_TXCC_MGNFS_MULT_000",
    "TX_TXCC_MGNFS_MULT_100",
    "DRV_DIAG_TX_DRV",
    "XCVR_DIAG_PLLDRC_CTRL",
    "XCVR_DIAG_HSCLK_SEL",
    "XCVR_DIAG_HSCLK_DIV",
    "XCVR_DIAG_RXCLK_CTRL",
    "XCVR_DIAG_BIDI_CTRL",
    "XCVR_DIAG_PSC_OVRD",
    "TX_PSC_A0",
    "TX_PSC_A1",
    "TX_PSC_A2",
    "TX_PSC_A3",
    "TX_RCVDET_ST_TMR",
    "TX_DIAG_ACYA",
    "TX_DIAG_ACYA_HBDC_MASK",
    "RX_PSC_A0",
    "RX_PSC_A1",
    "RX_PSC_A2",
    "RX_PSC_A3",
    "RX_PSC_CAL",
    "RX_SDCAL0_INIT_TMR",
    "RX_SDCAL0_ITER_TMR",
    "RX_SDCAL1_INIT_TMR",
    "RX_SDCAL1_ITER_TMR",
    "RX_CDRLF_CNFG",
    "RX_CDRLF_CNFG2",
    "RX_CDRLF_CNFG3",
    "RX_SIGDET_HL_FILT_TMR",
    "RX_REE_GCSM1_CTRL",
    "RX_REE_GCSM1_EQENM_PH1",
    "RX_REE_GCSM1_EQENM_PH2",
    "RX_REE_GCSM2_CTRL",
    "RX_REE_PERGCSM_CTRL",
    "RX_REE_PEAK_UTHR",
    "RX_REE_PEAK_LTHR",
    "RX_REE_ATTEN_THR",
    "RX_REE_TAP1_CLIP",
    "RX_REE_TAP2TON_CLIP",
    "RX_REE_SMGM_CTRL1",
    "RX_REE_SMGM_CTRL2",
    "RX_DIAG_DFE_CTRL",
    "RX_DIAG_DFE_AMP_TUNE_2",
    "RX_DIAG_DFE_AMP_TUNE_3",
    "RX_DIAG_REE_DAC_CTRL",
    "RX_DIAG_NQST_CTRL",
    "RX_DIAG_SIGDET_TUNE",
    "RX_DIAG_PI_RATE",
    "RX_DIAG_PI_CAP",
    "RX_DIAG_ACYA",
]

# The whole call-graph of tp_configure_links(), plus the link-cfg selection
# helpers used by main() to mirror the probe (tp_find_link_cfg flow).
FULL_FUNCTIONS = [
    "tp_calc_pll_ref_clk_reg",
    "tp_calc_refclk_reg",
    "tp_calc_refclk_div_shift",
    "tp_calc_pll_lock_tmr",
    "tp_get_pll_lock_cnt_subtract",
    "tp_calc_pll_fb_div_clk_khz",
    "tp_calc_pcie_pll_fb_div_mode",
    "tp_calc_pll_fb_div_modes",
    "tp_is_pll_fractional_mode_required",
    "tp_dp_link_from_pll_id",
    "tp_dp_pll_freq_from_bit_rate",
    "tp_dp_get_default_pll_freq",
    "tp_dp_pll_clk_sel_from_bit_rate",
    "tp_dp_xcvr_diag_hsclk_div_from_bit_rate",
    "tp_write_pll_clk_sel",
    "tp_write_pll_vco_regs",
    "tp_write_pll_lock_regs",
    "tp_write_pll_fd_div_regs",
    "tp_write_pll_itrim_reg",
    "tp_write_pll_ctrl_reg",
    "tp_write_pll_cp_padj",
    "tp_write_pll_cp_iadj",
    "tp_write_pll_filt_padj",
    "tp_write_ssc_ctrl",
    "tp_write_pll_regs",
    "tp_write_ana_cfg",
    "tp_write_refclk_rcv_out_en",
    "tp_write_refclk_regs",
    "tp_init_plls_data",
    "tp_write_lanes_reg",
    "tp_write_links_lanes_reg",
    "tp_find_cfg_write_lanes_reg",
    "tp_write_tx_lane_reg",
    "tp_write_rx_lane_reg",
    "tp_write_rx_psc_a0",
    "tp_write_rx_psc_a1",
    "tp_write_rx_psc_a2",
    "tp_write_rx_psc_a3",
    "tp_write_rx_psc_cal",
    "tp_write_rx_cdrlf_cnfg",
    "tp_write_rx_cdrlf_cnfg2",
    "tp_write_rx_cdrlf_cnfg3",
    "tp_write_rx_sigdet_hl_filt_tmr",
    "tp_write_rx_ree_gcsm1_ctrl",
    "tp_write_rx_ree_gcsm1_eqenm_ph1",
    "tp_write_rx_ree_gcsm1_eqenm_ph2",
    "tp_write_rx_ree_gcsm2_ctrl",
    "tp_write_rx_ree_pergcsm_ctrl",
    "tp_write_rx_ree_peak_uthr",
    "tp_write_rx_ree_peak_lthr",
    "tp_write_rx_ree_atten_thr",
    "tp_write_rx_ree_tap_clip",
    "tp_write_rx_ree_smgm_ctrl1",
    "tp_write_rx_ree_smgm_ctrl2",
    "tp_write_rx_diag_dfe_ctrl",
    "tp_write_rx_diag_dfe_amp_tune_2",
    "tp_write_rx_diag_dfe_amp_tune_3",
    "tp_write_rx_diag_ree_dac_ctrl",
    "tp_write_rx_diag_nqst_ctrl",
    "tp_write_rx_diag_sigdet_tune",
    "tp_write_rx_diag_pi_rate",
    "tp_write_rx_diag_pi_cap",
    "tp_write_rx_diag_acya",
    "tp_write_xcvr_diag_hsclk_sel",
    "tp_write_xcvr_diag_hsclk_div",
    "tp_write_xcvr_diag_plldrc_ctrl",
    "tp_write_tx_txcc_ctrl",
    "tp_write_tx_txcc_cpost_mult_00",
    "tp_write_tx_txcc_cpost_mult_01",
    "tp_write_tx_txcc_mgnfs_mult_000",
    "tp_write_tx_txcc_mgnfs_mult_100",
    "tp_write_drv_diag_tx_drv",
    "tp_write_xcvr_diag_rxclk_ctrl",
    "tp_write_xcvr_diag_bidi_ctrl",
    "tp_write_xcvr_diag_psc_ovrd",
    "tp_write_tx_psc_a0",
    "tp_write_tx_psc_a1",
    "tp_write_tx_psc_a2_a3",
    "tp_write_phy_pipe_usb3_gen2_cfg",
    "tp_write_cmn_cdiag_pwri_ovrd",
    "tp_check_multiple_pcie_links",
    "tp_get_std_name",
    "tp_find_link_cfg_is_same_std",
    "tp_find_link_cfg_from_standards",
    "tp_find_link_cfg",
    "tp_link_can_share_std",
    "tp_configure_links",
]


def generate_full_defs(src: str, target: str) -> str:
    parts = [
        gen_note(target),
        "",
        *extract_macro_list(src, FULL_DEF_MACROS),
        "",
        "/* Cadence PHY PLL register macros (parameterized) */",
        *extract_macro_group(src, "CMN_PLLx_"),
        *extract_macro_group(src, "CMN_PDIAG_PLLx_"),
        "",
        "/* Cadence PHY registers used by the link configuration path */",
        *extract_macro_list(src, FULL_REG_MACROS),
        "",
        "/* PHY standards */",
        extract_braced_construct(src, "enum tp_std_type"),
        *extract_macro_list(
            src,
            [
                "STD_ID",
                "STD_TYPE_FROM_ID",
                "STD_FLAGS_FROM_ID",
                "STD_FLAG_FIND_CFG_MASK",
            ],
        ),
        *extract_macro_group(src, "STD_FLAG_"),
        extract_braced_construct(src, "enum tp_standard0"),
        extract_braced_construct(src, "enum tp_standard1"),
        "",
        "/* PLL enums */",
        extract_braced_construct(src, "enum tp_pll_freq"),
        extract_braced_construct(src, "enum tp_pll_fb_div_mode"),
        extract_braced_construct(src, "enum tp_pll_id"),
        "",
        "/* Revisions and technology tags */",
        extract_braced_construct(src, "enum tp_revision"),
        *extract_macro_group(src, "REV_"),
        *extract_macro_group(src, "TECH_"),
        "",
        "/* Register configuration structures and the link configuration table */",
        extract_braced_construct(src, "union tp_reg_cfg_key"),
        extract_braced_construct(src, "struct tp_reg_cfg"),
        extract_braced_construct(src, "struct tp_init_data"),
        extract_braced_construct(src, "struct tp_link_cfg"),
        extract_array(src, "tp_link_cfgs"),
    ]
    return "\n".join(parts)


def generate_full_funcs(src: str, target: str) -> str:
    parts = [gen_note(target)]
    for name in extract_functions_in_order(src, FULL_FUNCTIONS):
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
    "full": {
        "harness": "tp-full-new.c",
        "defs": generate_full_defs,
        "funcs": generate_full_funcs,
    },
}


def guess_target(test_name: str) -> str | None:
    if "full" in test_name:
        return "full"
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
        # Use a callable replacement so that escape sequences ('\n', '\1', ...)
        # present in the generated C source (e.g. inside string literals) are
        # inserted verbatim instead of being interpreted by re.sub.
        test_text, count = pattern.subn(lambda _m: replacement, test_text, count=1)
        if count != 1:
            raise SystemExit(f"error: marker {begin!r} not found in harness")
    return test_text


def strip_generated(test_text: str) -> str:
    """Empty the code between the BEGIN/END GENERATED markers (keep the markers).

    Nothing is regenerated: the harness is reduced to its hand-written part so
    it can be committed to git as a template, and later re-filled by running
    gen_tp_test.py without --strip (see regenerate()).
    """
    for begin, end in ((DEFS_BEGIN, DEFS_END), (FUNCS_BEGIN, FUNCS_END)):
        pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.DOTALL)
        replacement = begin + "\n\n" + end
        # Use a callable replacement so that escape sequences are preserved
        test_text, count = pattern.subn(lambda _m: replacement, test_text, count=1)
        if count != 1:
            raise SystemExit(f"error: marker {begin!r} not found in harness")
    return test_text


def strip_harnesses(args: argparse.Namespace, paths: list[Path]) -> int:
    """Strip the generated regions of each harness; --check only dry-runs it."""
    rc = 0
    for path in paths:
        if not path.is_file():
            print(
                f"error: {path} does not exist; it must contain the markers "
                f"{DEFS_BEGIN!r} and {FUNCS_BEGIN!r}",
                file=sys.stderr,
            )
            rc = 2
            continue

        current = path.read_text()
        try:
            stripped = strip_generated(current)
        except SystemExit as error:
            print(error, file=sys.stderr)
            rc = 2
            continue

        if args.check:
            if stripped != current:
                print(f"{path}: not stripped (generated code present)", file=sys.stderr)
                rc = 1
            else:
                print(f"{path}: already stripped (no generated code)")
            continue

        if stripped == current:
            print(f"{path}: already stripped (no generated code)")
            continue

        path.write_text(stripped)
        print(f"{path}: stripped generated code")
    return rc


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--target",
        choices=sorted(TARGETS),
        help="harness target; defaults to the target inferred from --test",
    )
    parser.add_argument(
        "--src",
        default="phy-cadence-torrent.c",
        help="driver source to extract from (default: %(default)s)",
    )
    parser.add_argument(
        "--test", default=None, help="harness to update (default: the target's harness)"
    )
    parser.add_argument(
        "--check", action="store_true", help="only verify the harness is up to date"
    )
    parser.add_argument(
        "--strip",
        action="store_true",
        help="remove the code between the BEGIN/END GENERATED markers",
    )
    args = parser.parse_args()

    test_path = Path(args.test) if args.test else None

    # --strip: no driver source is needed. With no --target/--test, strip every
    # generated harness.
    if args.strip:
        if test_path is not None:
            paths = [test_path]
        elif args.target is not None:
            paths = [Path(TARGETS[args.target]["harness"])]
        else:
            paths = [Path(cfg["harness"]) for cfg in TARGETS.values()]
        return strip_harnesses(args, paths)

    src_path = Path(args.src)
    if not src_path.is_file():
        print(f"error: {src_path} does not exist", file=sys.stderr)
        return 2

    target = args.target
    if target is None:
        target = guess_target(test_path.name if test_path else "tp-test-pll.c")
        if target is None:
            print(
                "error: cannot infer target from --test; pass --target "
                "{full,pll,refclk}",
                file=sys.stderr,
            )
            return 2

    cfg = TARGETS[target]
    if test_path is None:
        test_path = Path(cfg["harness"])

    if not test_path.is_file():
        print(
            f"error: {test_path} does not exist; it must contain the markers "
            f"{DEFS_BEGIN!r} and {FUNCS_BEGIN!r}",
            file=sys.stderr,
        )
        return 2

    src = src_path.read_text()
    try:
        defs = cfg["defs"](src, target)
        funcs = cfg["funcs"](src, target)
    except LookupError as error:
        print(f"error: {error}", file=sys.stderr)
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
        print(
            f"{test_path}: out of date (run 'python3 gen_tp_test.py "
            f"--target {target}')",
            file=sys.stderr,
        )
        return 1

    if updated == current:
        print(f"{test_path}: already up to date")
        return 0

    test_path.write_text(updated)
    print(f"{test_path}: regenerated from {src_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
