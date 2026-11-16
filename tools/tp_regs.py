#!/usr/bin/env python3

import argparse
import dataclasses
import pathlib
import re
import sys
from collections.abc import Callable

reg_offset_shift = 0
block_offset_shift = 0


@dataclasses.dataclass(frozen=True)
class Reg:
    name: str
    off: int
    lane: int | None = None

    def __str__(self) -> str:
        if self.lane is None:
            return self.name
        return f"{self.name}({self.lane})"

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Reg):
            return NotImplemented
        return self.off < other.off


# TORRENT_COMMON_CDB_OFFSET
def torrent_common_cdb_offset(block_offset: int) -> int:
    return 0 << block_offset


regs_cmn = [
    Reg("CMN_PID_TYPE", 0x0000),
    Reg("CMN_PID_NUM", 0x0003),
    Reg("CMN_PID_REV", 0x0004),
    Reg("CMN_PID_MFG", 0x0008),
    Reg("CMN_PID_NODE", 0x0009),
    Reg("CMN_SSM_BANDGAP_TMR", 0x0021),
    Reg("CMN_SSM_BIAS_TMR", 0x0022),
    Reg("CMN_PLLSM0_PLLPRE_TMR", 0x002A),
    Reg("CMN_PLLSM0_PLLLOCK_TMR", 0x002C),
    Reg("CMN_PLLSM1_PLLPRE_TMR", 0x0032),
    Reg("CMN_PLLSM1_PLLLOCK_TMR", 0x0034),
    Reg("CMN_CDIAG_CDB_PWRI_OVRD", 0x0041),
    Reg("CMN_CDIAG_XCVRC_PWRI_OVRD", 0x0047),
    Reg("CMN_CDIAG_REFCLK_OVRD", 0x004C),
    Reg("CMN_CDIAG_REFCLK_DRV0_CTRL", 0x0050),
    Reg("CMN_BGCAL_INIT_TMR", 0x0064),
    Reg("CMN_BGCAL_ITER_TMR", 0x0065),
    Reg("CMN_IBCAL_INIT_TMR", 0x0074),
    Reg("CMN_TXPUCAL_TUNE", 0x0103),
    Reg("CMN_TXPUCAL_INIT_TMR", 0x0104),
    Reg("CMN_TXPUCAL_ITER_TMR", 0x0105),
    Reg("CMN_TXPDCAL_TUNE", 0x010B),
    Reg("CMN_TXPDCAL_INIT_TMR", 0x010C),
    Reg("CMN_TXPDCAL_ITER_TMR", 0x010D),
    Reg("CMN_RXCAL_INIT_TMR", 0x0114),
    Reg("CMN_RXCAL_ITER_TMR", 0x0115),
    Reg("CMN_SD_CAL_INIT_TMR", 0x0124),
    Reg("CMN_SD_CAL_ITER_TMR", 0x0125),
    Reg("CMN_SD_CAL_REFTIM_START", 0x0126),
    Reg("CMN_SD_CAL_PLLCNT_START", 0x0128),
    Reg("CMN_DIAG_BIAS_OVRD1", 0x01E1),
]

# off + 32 * x
regs_pll1 = [
    Reg("CMN_PLLx_VCOCAL_TCTRL", 0x0082),
    Reg("CMN_PLLx_VCOCAL_INIT_TMR", 0x0084),
    Reg("CMN_PLLx_VCOCAL_ITER_TMR", 0x0085),
    Reg("CMN_PLLx_VCOCAL_REFTIM_START", 0x0086),
    Reg("CMN_PLLx_VCOCAL_PLLCNT_START", 0x0088),
    Reg("CMN_PLLx_LOCK_REFCNT_START", 0x009C),
    Reg("CMN_PLLx_LOCK_PLLCNT_START", 0x009E),
    Reg("CMN_PLLx_LOCK_PLLCNT_THR", 0x009F),
]

# off + 16u * (x) * (x)
regs_pll2 = [
    Reg("CMN_PLLx_INTDIV_Mx", 0x0090),
    Reg("CMN_PLLx_FRACDIVL_Mx", 0x0091),
    Reg("CMN_PLLx_FRACDIVH_Mx", 0x0092),
    Reg("CMN_PLLx_HIGH_THR_Mx", 0x0093),
    Reg("CMN_PLLx_DSM_DIAG_Mx", 0x0094),
    Reg("CMN_PLLx_DSM_FBH_OVRD_Mx", 0x0095),
    Reg("CMN_PLLx_DSM_FBL_OVRD_Mx", 0x0096),
    Reg("CMN_PLLx_SS_CTRL1_Mx", 0x0098),
    Reg("CMN_PLLx_SS_CTRL2_Mx", 0x0099),
    Reg("CMN_PLLx_SS_CTRL3_Mx", 0x009A),
    Reg("CMN_PLLx_SS_CTRL4_Mx", 0x009B),
]

# off + 16u * (x)
regs_pll3 = [
    Reg("CMN_PDIAG_PLLx_CTRL_Mx", 0x01A0),
    Reg("CMN_PDIAG_PLLx_CLK_SEL_Mx", 0x01A1),
    Reg("CMN_PDIAG_PLLx_ITRIM_Mx", 0x01A3),
    Reg("CMN_PDIAG_PLLx_CP_PADJ_Mx", 0x01A4),
    Reg("CMN_PDIAG_PLLx_CP_IADJ_Mx", 0x01A5),
    Reg("CMN_PDIAG_PLLx_FILT_PADJ_Mx", 0x01A6),
]


# TORRENT_TX_LANE_CDB_OFFSET
def torrent_tx_lane_cdb_offset(ln: int, block_offset: int, reg_offset: int) -> int:
    return (0x4000 << block_offset) + ((ln << 9) << reg_offset)


regs_tx = [
    Reg("TX_TXCC_CTRL", 0x0040),
    Reg("TX_TXCC_CPOST_MULT_00", 0x004C),
    Reg("TX_TXCC_CPOST_MULT_01", 0x004D),
    Reg("TX_TXCC_MGNFS_MULT_000", 0x0050),
    Reg("TX_TXCC_MGNFS_MULT_100", 0x0054),
    Reg("DRV_DIAG_TX_DRV", 0x00C6),
    Reg("XCVR_DIAG_PLLDRC_CTRL", 0x00E5),
    Reg("XCVR_DIAG_HSCLK_SEL", 0x00E6),
    Reg("XCVR_DIAG_HSCLK_DIV", 0x00E7),
    Reg("XCVR_DIAG_RXCLK_CTRL", 0x00E9),
    Reg("XCVR_DIAG_BIDI_CTRL", 0x00EA),
    Reg("XCVR_DIAG_PSC_OVRD", 0x00EB),
    Reg("TX_PSC_A0", 0x0100),
    Reg("TX_PSC_A1", 0x0101),
    Reg("TX_PSC_A2", 0x0102),
    Reg("TX_PSC_A3", 0x0103),
    Reg("TX_RCVDET_ST_TMR", 0x0123),
    Reg("TX_DIAG_ACYA", 0x01E7),
    Reg("TX_DIAG_ACYA_HBDC_MASK", 0x0001),
]


# TORRENT_RX_LANE_CDB_OFFSET
def torrent_rx_lane_cdb_offset(ln: int, block_offset: int, reg_offset: int) -> int:
    return (0x8000 << block_offset) + ((ln << 9) << reg_offset)


regs_rx = [
    Reg("RX_PSC_A0", 0x0000),
    Reg("RX_PSC_A1", 0x0001),
    Reg("RX_PSC_A2", 0x0002),
    Reg("RX_PSC_A3", 0x0003),
    Reg("RX_PSC_CAL", 0x0006),
    Reg("RX_SDCAL0_INIT_TMR", 0x0044),
    Reg("RX_SDCAL0_ITER_TMR", 0x0045),
    Reg("RX_SDCAL1_INIT_TMR", 0x004C),
    Reg("RX_SDCAL1_ITER_TMR", 0x004D),
    Reg("RX_CDRLF_CNFG", 0x0080),
    Reg("RX_CDRLF_CNFG2", 0x0081),
    Reg("RX_CDRLF_CNFG3", 0x0082),
    Reg("RX_SIGDET_HL_FILT_TMR", 0x0090),
    Reg("RX_REE_GCSM1_CTRL", 0x0108),
    Reg("RX_REE_GCSM1_EQENM_PH1", 0x0109),
    Reg("RX_REE_GCSM1_EQENM_PH2", 0x010A),
    Reg("RX_REE_GCSM2_CTRL", 0x0110),
    Reg("RX_REE_PERGCSM_CTRL", 0x0118),
    Reg("RX_REE_PEAK_UTHR", 0x0142),
    Reg("RX_REE_PEAK_LTHR", 0x0143),
    Reg("RX_REE_ATTEN_THR", 0x0149),
    Reg("RX_REE_TAP1_CLIP", 0x0171),
    Reg("RX_REE_TAP2TON_CLIP", 0x0172),
    Reg("RX_REE_SMGM_CTRL1", 0x0177),
    Reg("RX_REE_SMGM_CTRL2", 0x0178),
    Reg("RX_DIAG_DFE_CTRL", 0x01E0),
    Reg("RX_DIAG_DFE_AMP_TUNE_2", 0x01E2),
    Reg("RX_DIAG_DFE_AMP_TUNE_3", 0x01E3),
    Reg("RX_DIAG_REE_DAC_CTRL", 0x01E4),
    Reg("RX_DIAG_NQST_CTRL", 0x01E6),
    Reg("RX_DIAG_SIGDET_TUNE", 0x01E8),
    Reg("RX_DIAG_PI_RATE", 0x01F4),
    Reg("RX_DIAG_PI_CAP", 0x01F5),
    Reg("RX_DIAG_ACYA", 0x01FF),
]


# TORRENT_PHY_PCS_COMMON_OFFSET
def torrent_phy_pcs_common_offset(block_offset: int) -> int:
    return 0xC000 << block_offset


regs_pcs_cmn = [
    Reg("PHY_PIPE_CMN_CTRL1", 0x0000),
    Reg("PHY_PLL_CFG", 0x000E),
    Reg("PHY_PIPE_USB3_GEN2_PRE_CFG0", 0x0020),
    Reg("PHY_PIPE_USB3_GEN2_POST_CFG0", 0x0022),
    Reg("PHY_PIPE_USB3_GEN2_POST_CFG1", 0x0023),
]


# TORRENT_PHY_PCS_LANE_CDB_OFFSET
def torrent_phy_pcs_lane_cdb_offset(ln: int, block_offset: int, reg_offset: int) -> int:
    return (0xD000 << block_offset) + ((ln << 8) << reg_offset)


regs_pcs_lane = [
    Reg("PHY_PCS_ISO_LINK_CTRL", 0x000B),
]


# TORRENT_PHY_PMA_COMMON_OFFSET
def torrent_phy_pma_common_offset(block_offset: int) -> int:
    return 0xE000 << block_offset


regs_pma = [
    Reg("PHY_PMA_CMN_CTRL1", 0x0000),
    Reg("PHY_PMA_CMN_CTRL2", 0x0001),
    Reg("PHY_PMA_PLL_RAW_CTRL", 0x0003),
]

# DPTX PHY register

regs_dptx = [
    Reg("PHY_AUX_CTRL", 0x04),
    Reg("PHY_RESET", 0x20),
    Reg("PHY_PMA_XCVR_PLLCLK_EN", 0x24),
    Reg("PHY_PMA_XCVR_PLLCLK_EN_ACK", 0x28),
    Reg("PHY_PMA_XCVR_POWER_STATE_REQ", 0x2C),
    Reg("PHY_PMA_XCVR_POWER_STATE_ACK", 0x30),
    Reg("PHY_PMA_CMN_READY", 0x34),
]


def gen_simple_regs(base: Callable[[int], int], regs: list[Reg]) -> list[Reg]:
    b = base(block_offset_shift)
    return [Reg(r.name, b + (r.off << reg_offset_shift)) for r in regs]


def gen_lanes_regs(base: Callable[[int, int, int], int], regs: list[Reg]) -> list[Reg]:
    lst_regs: list[Reg] = []
    for i in range(8):
        b = base(i, block_offset_shift, reg_offset_shift)
        lst_regs.extend(Reg(r.name, b + (r.off << reg_offset_shift), i) for r in regs)
    return lst_regs


def gen_pll1_regs(base: Callable[[int], int], regs: list[Reg]) -> list[Reg]:
    lst_regs: list[Reg] = []
    b = base(block_offset_shift)
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL0_")
        lst_regs.append(Reg(name, b + ((r.off + 32 * 0) << reg_offset_shift)))
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL1_")
        lst_regs.append(Reg(name, b + ((r.off + 32 * 2) << reg_offset_shift)))
    return lst_regs


def gen_pll2_regs(base: Callable[[int], int], regs: list[Reg]) -> list[Reg]:
    lst_regs: list[Reg] = []
    b = base(block_offset_shift)
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL0_").replace("_Mx", "_M0")
        lst_regs.append(Reg(name, b + ((r.off + 16 * 0 * 0) << reg_offset_shift)))
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL0_").replace("_Mx", "_M1")
        lst_regs.append(Reg(name, b + ((r.off + 16 * 1 * 1) << reg_offset_shift)))
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL1_").replace("_Mx", "_M0")
        lst_regs.append(Reg(name, b + ((r.off + 16 * 2 * 2) << reg_offset_shift)))
    return lst_regs


def gen_pll3_regs(base: Callable[[int], int], regs: list[Reg]) -> list[Reg]:
    lst_regs: list[Reg] = []
    b = base(block_offset_shift)
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL0_").replace("_Mx", "_M0")
        lst_regs.append(Reg(name, b + ((r.off + 16 * 0) << reg_offset_shift)))
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL0_").replace("_Mx", "_M1")
        lst_regs.append(Reg(name, b + ((r.off + 16 * 1) << reg_offset_shift)))
    for r in regs:
        name = r.name.replace("_PLLx_", "_PLL1_").replace("_Mx", "_M0")
        lst_regs.append(Reg(name, b + ((r.off + 16 * 2) << reg_offset_shift)))
    return lst_regs


def gen_all_regs() -> list[Reg]:
    lst_regs: list[Reg] = []
    lst_regs.extend(gen_simple_regs(torrent_common_cdb_offset, regs_cmn))
    lst_regs.extend(gen_pll1_regs(torrent_common_cdb_offset, regs_pll1))
    lst_regs.extend(gen_pll2_regs(torrent_common_cdb_offset, regs_pll2))
    lst_regs.extend(gen_pll3_regs(torrent_common_cdb_offset, regs_pll3))
    lst_regs.extend(gen_lanes_regs(torrent_tx_lane_cdb_offset, regs_tx))
    lst_regs.extend(gen_lanes_regs(torrent_rx_lane_cdb_offset, regs_rx))
    lst_regs.extend(gen_simple_regs(torrent_phy_pcs_common_offset, regs_pcs_cmn))
    lst_regs.extend(gen_lanes_regs(torrent_phy_pcs_lane_cdb_offset, regs_pcs_lane))
    lst_regs.extend(gen_simple_regs(torrent_phy_pma_common_offset, regs_pma))
    return lst_regs


def print_regs(args: argparse.Namespace, lst_regs: list[Reg]) -> None:
    for r in sorted(lst_regs):
        print(f"0x{r.off:08X}\t{r!s}")


def add_names_to_file(
    path: pathlib.Path | None,
    replace: bool,
    in_place: bool,
    lst_regs: list[Reg],
    lst_dptx_regs: list[Reg],
) -> None:
    map_addr_regs: dict[int, Reg] = {r.off: r for r in lst_regs}
    map_addr_dptx_regs: dict[int, Reg] = {r.off: r for r in lst_dptx_regs}

    def _replace(m: re.Match[str]) -> str:
        val = m.group(0)
        a = int(val, 16)
        r = map_addr_regs.get(a)
        if not r:
            return val
        if replace:
            return str(r)
        return f"{val} [{r!s}]"

    def _replace_dptx(m: re.Match[str]) -> str:
        prefix, val = m.groups()
        a = int(val, 16)
        r = map_addr_dptx_regs.get(a)
        if not r:
            return m.group(0)
        if replace:
            return f"{prefix}{r!s}"
        return f"{prefix}{val} [{r!s}]"

    if path is not None:
        with path.open(mode="r", encoding="utf-8") as f:
            content = f.read()
    else:
        content = sys.stdin.read()

    content = re.sub(r"\b0x[0-9A-Fa-f]{8}\b", _replace, content)
    content = re.sub(r"(dptx.*)\b(0x[0-9A-Fa-f]{8})\b", _replace_dptx, content)

    if (not in_place) or (path is None):
        sys.stdout.write(content)
        return

    with path.open(mode="w", encoding="utf-8") as f:
        f.write(content)


def add_names_to_files(args: argparse.Namespace, lst_regs: list[Reg]) -> None:
    paths: list[pathlib.Path | None] = args.path
    replace: bool = args.replace
    in_place: bool = args.in_place
    lst_dptx_regs = [Reg(r.name, r.off) for r in regs_dptx]

    for path in paths:
        add_names_to_file(path, replace, in_place, lst_regs, lst_dptx_regs)


def _path_or_none(value: str) -> pathlib.Path | None:
    return None if value == "-" else pathlib.Path(value)


def main() -> None:
    global reg_offset_shift, block_offset_shift

    parser = argparse.ArgumentParser()
    action_parser = parser.add_subparsers(dest="action", required=True)
    sub_print_regs = action_parser.add_parser(
        "regs",
        help="Prints registers with their addresses.",
    )
    sub_print_regs.set_defaults(func=print_regs)

    sub_add_names = action_parser.add_parser(
        "add-names",
        help="Add name to each address.",
    )
    sub_add_names.add_argument(
        "--in-place",
        "-i",
        action="store_true",
        help="Modify filename in place, instead of outputting to stdout.",
    )
    sub_add_names.add_argument(
        "--replace",
        "-r",
        action="store_true",
        help="Replace addresses with names, instead of adding them.",
    )
    sub_add_names.add_argument(
        "--block-offset-shift",
        type=int,
        help="Block offset shift.",
        default=0,
    )
    sub_add_names.add_argument(
        "--reg-offset-shift",
        type=int,
        help="Register offset shift.",
        default=1,
    )
    sub_add_names.add_argument(
        "path",
        type=_path_or_none,
        nargs="+",
        help="Filename to update.",
    )
    sub_add_names.set_defaults(func=add_names_to_files)

    args = parser.parse_args()
    reg_offset_shift = args.reg_offset_shift
    block_offset_shift = args.block_offset_shift
    regs = gen_all_regs()
    args.func(args, regs)


if __name__ == "__main__":
    main()
