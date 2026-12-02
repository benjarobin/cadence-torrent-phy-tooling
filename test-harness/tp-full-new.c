// SPDX-License-Identifier: GPL-2.0-only
/*
 * Userspace harness for tp_configure_links() from phy-cadence-torrent.c.
 *
 * The test cases are the same (and in the same order) as tp-full-old.c:
 * every supported single standard, every supported standard couple, and
 * SCC variants.  Each test case is run against every tp_init_data variant
 * of the driver.
 *
 * Code between the BEGIN/END GENERATED markers is produced by
 * gen_tp_test.py and must not be edited by hand.  Run
 * 'python3 gen_tp_test.py --target full' after changing the driver.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define __iomem

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint64_t u64;
typedef int32_t s32;
typedef int64_t s64;

/* The generated code calls helpers through the dev_err()/WARN*() arguments;
 * with those macros no-op in userspace, some helpers end up unused. */
#pragma GCC diagnostic ignored "-Wunused-value"
#pragma GCC diagnostic ignored "-Wunused-function"

#define S32_MAX INT32_MAX
#define BIT(nr) (1U << (nr))
#define GENMASK_U16(h, l) ((u16)((~0U << (l)) & (0xFFFFU >> (15 - (h)))))
#define DIV_ROUND_UP(n, d) (((n) + (d) - 1) / (d))
#define DIV_ROUND_CLOSEST(n, d) (((n) + ((d) / 2)) / (d))
#define DIV_U64_ROUND_CLOSEST(n, d) (((n) + ((d) / 2)) / (d))
#define div_u64(n, d) ((u64)(n) / (d))
#define abs(x) ({ s32 __x = (x); (__x < 0) ? -__x : __x; })
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#ifndef __always_inline
#define __always_inline inline
#endif
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define __ffs(x) (__builtin_ctz(x))
#define swap(a, b) do { typeof(a) __tmp = (a); (a) = (b); (b) = __tmp; } while (0)

#ifndef EINVAL
#define EINVAL 22
#endif

#define WARN_ON(cond) (!!(cond))
#define WARN(cond, ...) ((void)(cond))
#define __WARN()

/* The driver logs with dev_dbg()/dev_err(); keep them quiet in userspace. */
#define dev_dbg(dev, fmt, ...) do { (void)(dev); } while (0)
#define dev_err(dev, fmt, ...) do { (void)(dev); } while (0)

struct device;

/* From dt-bindings/phy/phy-cadence.h */
#define CDNS_SERDES_NO_SSC		0
#define CDNS_SERDES_EXTERNAL_SSC	1
#define CDNS_SERDES_INTERNAL_SSC	2

#define CDNS_TORRENT_MODE_NONE		0x00
#define CDNS_TORRENT_MODE_USB_G1	0x01
#define CDNS_TORRENT_MODE_USB_IO_11V	0x02
#define CDNS_TORRENT_MODE_XAUI_LP	0x04
#define CDNS_TORRENT_MODE_SATA_LP	0x08
#define CDNS_TORRENT_MODE_2500_BASEX	0x10
#define CDNS_TORRENT_MODE_QSGMII	0x20

#define DEFAULT_MAX_BIT_RATE		8100 /* in Mbps */

/* Reference clock selector used by the test descriptions. */
enum cdns_torrent_ref_clk {
	CLK_19_2_MHZ = 19200,
	CLK_25_MHZ = 25000,
	CLK_100_MHZ = 100000,
	CLK_156_25_MHZ = 156250,
};

/* >>> BEGIN GENERATED: definitions <<< */

/* >>> END GENERATED: definitions <<< */

/*
 * Userspace shims: trimmed copies of the driver structures.  Only the fields
 * read by the generated functions (and by the hand-written reg access below)
 * are kept; a driver change that makes a generated function touch a new field
 * will fail at compile time here.
 */
struct tp_reg_base {
	u32 block_off;
	u8 reg_offset_shift;
};

struct tp_reg_field {
	u16 mask;
	u32 reg_off;
};

struct tp_link {
	enum tp_std_type type;
	u32 flags;
	u8 std_idx;
	u8 mlane;
	u8 num_lanes;
	u16 bit_rate;
};

struct tp_standard {
	enum tp_std_type type : 16;
	u8 ssc_mode; /* CDNS_SERDES_NO_SSC / CDNS_SERDES_INTERNAL_SSC */
	u32 flags;
};

struct tp_pll_data {
	u32 freq_khz;
	u32 ref_clk_khz;
	bool ssc;
	bool fractional_mode;
	enum tp_pll_fb_div_mode fb_div_mode : 8;
};

struct tp_data {
	struct device *dev;
	const struct tp_init_data *init_data;
	const struct tp_link_cfg *link_cfg;
	enum tp_revision rev;
	u32 tech_tag;
	u8 nb_links;
	bool clk1;
	u32 ref_clk_khz;
	u32 ref_clk1_khz;
	struct tp_standard standards[MAX_NUM_STANDARDS];
	struct tp_pll_data plls[TP_NB_PLLS];
	struct tp_link links[MAX_NUM_LANES];
	struct tp_reg_field phy_pll_cfg;
	struct tp_reg_base reg_common_cdb;
	struct tp_reg_base reg_phy_pcs_common_cdb;
	struct tp_reg_base reg_phy_pma_common_cdb;
	struct tp_reg_base reg_tx_lane_cdb[MAX_NUM_LANES];
	struct tp_reg_base reg_rx_lane_cdb[MAX_NUM_LANES];
};

/* Register access leaf functions: userspace only logs the access, mirroring
 * the 'write:' / 'write (field):' dev_dbg lines of the driver. */
static void tp_reg_write(const struct tp_reg_base *ctx, u32 reg, u16 val)
{
	u32 offset = reg << ctx->reg_offset_shift;

	printf("cdns-torrent-phy: write: 0x%08X = 0x%04X\n", ctx->block_off + offset, val);
}

static u16 tp_reg_read(const struct tp_reg_base *ctx, u32 reg)
{
	(void)ctx;
	(void)reg;
	return 0;
}

static void tp_reg_field_write(const struct tp_reg_field *field, u16 val)
{
	u16 reg_val = val << __ffs(field->mask);

	printf("cdns-torrent-phy: write (field): 0x%08X = 0x%04X\n", field->reg_off, reg_val);
}

static u16 tp_reg_field_read(const struct tp_reg_field *field)
{
	(void)field;
	return 0;
}

/* >>> BEGIN GENERATED: functions <<< */

/* >>> END GENERATED: functions <<< */

/* =====================================================================
 * "Input" for the test: from 1 to MAX_NUM_LINKS links (standards).
 * Same test cases, same order as tp-full-old.c.
 *
 * ref_clk is the reference clock of PLL0 (link0) / PLL1 (last link).
 * ssc_mode is CDNS_SERDES_NO_SSC or CDNS_SERDES_INTERNAL_SSC.
 * std_flags is useful e.g. to set CDNS_TORRENT_MODE_QSGMII for QSGMII.
 * ===================================================================== */
#define MAX_NUM_LINKS	4

struct test_link {
	enum tp_std_type std_type;
	u32 std_flags;		/* e.g. CDNS_TORRENT_MODE_QSGMII for QSGMII */
	u32 mlane;		/* index of the first (main) lane */
	u32 num_lanes;		/* number of lanes used by this link */
	u32 ssc_mode;		/* CDNS_SERDES_NO_SSC or CDNS_SERDES_INTERNAL_SSC */
	enum cdns_torrent_ref_clk ref_clk;
};

static const char *cdns_torrent_ref_clk_name(enum cdns_torrent_ref_clk clk)
{
	switch (clk) {
	case CLK_19_2_MHZ:	return "19.2MHz";
	case CLK_25_MHZ:	return "25MHz";
	case CLK_100_MHZ:	return "100MHz";
	case CLK_156_25_MHZ:	return "156.25MHz";
	default:		return "?";
	}
}

static const struct tp_init_data cdns_map_torrent = {
	.block_offset_shift = 0x2,
	.reg_offset_shift = 0x2,
	.mask_available_lanes = 0x0F,
};

/* Shared by the "ti,j721e-serdes-10g" and "ti,j7200-serdes-10g" compatibles. */
static const struct tp_init_data ti_j72xx_map_torrent = {
	.block_offset_shift = 0x0,
	.reg_offset_shift = 0x1,
	.mask_available_lanes = 0x0F,
	.usxgmii_refclk_rcv_out_en = true,
	.rxda_des_clk_2x_en = true,
};

/* Mirror tp_reg_bases_init()/tp_reg_fields_init(), logging the physical
 * block offsets of the regmaps. */
static void tp_reg_bases_init(struct tp_data *tp_data)
{
	u8 bs = tp_data->init_data->block_offset_shift;
	u8 rs = tp_data->init_data->reg_offset_shift;

	tp_data->reg_common_cdb.reg_offset_shift = rs;
	tp_data->reg_common_cdb.block_off = 0;

	for (u32 i = 0; i < MAX_NUM_LANES; ++i) {
		tp_data->reg_tx_lane_cdb[i].reg_offset_shift = rs;
		tp_data->reg_tx_lane_cdb[i].block_off = TORRENT_TX_LANE_CDB_OFFSET(i, bs, rs);
		tp_data->reg_rx_lane_cdb[i].reg_offset_shift = rs;
		tp_data->reg_rx_lane_cdb[i].block_off = TORRENT_RX_LANE_CDB_OFFSET(i, bs, rs);
	}

	tp_data->reg_phy_pcs_common_cdb.reg_offset_shift = rs;
	tp_data->reg_phy_pcs_common_cdb.block_off = TORRENT_PHY_PCS_COMMON_OFFSET(bs);
	tp_data->reg_phy_pma_common_cdb.reg_offset_shift = rs;
	tp_data->reg_phy_pma_common_cdb.block_off = TORRENT_PHY_PMA_COMMON_OFFSET(bs);

	/* PHY_PLL_CFG[1:0], located in the PHY PCS common block */
	tp_data->phy_pll_cfg.mask = GENMASK_U16(1, 0);
	tp_data->phy_pll_cfg.reg_off = tp_data->reg_phy_pcs_common_cdb.block_off +
				       (PHY_PLL_CFG << rs);
}

/* Group the links into the (max 2) standards, like tp_add_phy_from_of_subnode() */
static void tp_add_link(struct tp_data *tp_data, const struct test_link *test_data)
{
	struct tp_standard *standard = NULL;
	u8 std_idx = 0;
	u32 std_flags;

	/* QSGMII (and other modes) are link-specific, not part of the standard. */
	std_flags = test_data->std_flags & ~STD_FLAG_QSGMII;

	for (u8 i = 0; i < MAX_NUM_STANDARDS; ++i) {
		struct tp_standard *std = &tp_data->standards[i];

		if (std->type == STD_TYPE_NONE) {
			std->type = test_data->std_type;
			std->flags = std_flags;
			std->ssc_mode = test_data->ssc_mode;
			standard = std;
			std_idx = i;
			break;

		} else if (tp_link_can_share_std(std, test_data->std_type, std_flags)) {
			standard = std;
			std_idx = i;
			break;
		}
	}

	if (!standard) {
		fprintf(stderr, "unsupported configuration\n");
		return;
	}

	if (standard->ssc_mode != test_data->ssc_mode) {
		fprintf(stderr, "unsupported configuration (SSC mismatch)\n");
		return;
	}

	if (tp_data->nb_links >= MAX_NUM_LANES)
		return;

	struct tp_link *link = &tp_data->links[tp_data->nb_links];

	link->type = test_data->std_type;
	link->flags = test_data->std_flags;
	link->std_idx = std_idx;
	link->mlane = test_data->mlane;
	link->num_lanes = test_data->num_lanes;

	if (test_data->std_type == STD_TYPE_DP)
		link->bit_rate = DEFAULT_MAX_BIT_RATE;

	tp_data->nb_links += 1;
}

static void run_config(const char *name, const char *compatible,
		       const struct tp_init_data *init_data,
		       const struct test_link links[MAX_NUM_LINKS])
{
	struct tp_data tp_data = {0};
	unsigned int i;
	unsigned int nlinks = 0;

	tp_data.init_data = init_data;
	tp_data.dev = NULL;
	tp_data.tech_tag = TECH_TSMC_16;
	tp_data.rev = REV_R130;

	for (i = 0; i < MAX_NUM_LINKS; i++) {
		if (links[i].std_type == STD_TYPE_NONE)
			break;

		tp_add_link(&tp_data, &links[i]);
		nlinks++;
	}

	tp_data.ref_clk_khz = links[0].ref_clk;
	tp_data.ref_clk1_khz = links[nlinks - 1].ref_clk;
	tp_data.clk1 = (tp_data.ref_clk_khz != tp_data.ref_clk1_khz);

	tp_reg_bases_init(&tp_data);

	printf("=== %s (%s) ===\n", name, compatible);

	for (i = 0; i < nlinks; ++i)
		printf("  link%u: %s @%u lanes lane0=%u refclk=%s ssc=%s\n", i,
		       tp_get_std_name(links[i].std_type, links[i].std_flags),
		       links[i].num_lanes, links[i].mlane,
		       cdns_torrent_ref_clk_name(links[i].ref_clk),
		       links[i].ssc_mode == CDNS_SERDES_INTERNAL_SSC ? "internal" : "none");

	/* Mirror the probe flow: convert PCIe-ML, find the link config, then
	 * configure the links. */
	tp_check_multiple_pcie_links(&tp_data);
	if (tp_find_link_cfg(&tp_data) != 0) {
		fprintf(stderr, "%s: unsupported configuration\n", name);
		printf("\n");
		return;
	}
	tp_configure_links(&tp_data);

	printf("\n");
}

/* test-cases */
struct tp_test {
	const char *id;		/* machine-friendly slug (lowercase + underscore) */
	const char *name;	/* human-readable description */
	struct test_link links[MAX_NUM_LINKS];
};

static const struct tp_test tp_tests[] = {
	/* ---------------- single standards ---------------- */
	{ "single_dp_x4_100mhz", "single DP x4 @100MHz", {
		{ STD_TYPE_DP,     0,            0, 4, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "single_pcie_x4_100mhz", "single PCIe x4 @100MHz", {
		{ STD_TYPE_PCIE,   0,            0, 4, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "single_pcie_x4_100mhz_ssc", "single PCIe x4 @100MHz SCC", {
		{ STD_TYPE_PCIE,   0,            0, 4, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "single_sgmii_100mhz", "single SGMII @100MHz", {
		{ STD_TYPE_SGMII,  0,            0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "single_qsgmii_100mhz", "single QSGMII @100MHz", {
		{ STD_TYPE_SGMII,  CDNS_TORRENT_MODE_QSGMII, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "single_usb_100mhz", "single USB @100MHz", {
		{ STD_TYPE_USB_TXRX, 0,           0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "single_usb_100mhz_ssc", "single USB @100MHz SCC", {
		{ STD_TYPE_USB_TXRX, 0,           0, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "single_usxgmii_156mhz", "single USXGMII @156.25MHz", {
		{ STD_TYPE_USXGMII, 0,           0, 1, CDNS_SERDES_NO_SSC, CLK_156_25_MHZ } }
	},

	/* ---------------- couples ---------------- */
	{ "pcie_dp_100mhz", "PCIe+DP @100MHz", {
		{ STD_TYPE_PCIE, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_DP,   0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "usb_dp_100mhz", "USB+DP @100MHz", {
		{ STD_TYPE_USB_TXRX, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_DP,   0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "pcie_pcie_x2_x1_ml_100mhz", "PCIe+PCIe x2/x1 (ML) @100MHz", {
		{ STD_TYPE_PCIE, 0, 0, 2, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_PCIE, 0, 2, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "pcie_sgmii_100mhz", "PCIe+SGMII @100MHz", {
		{ STD_TYPE_PCIE, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_SGMII, 0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "pcie_qsgmii_100mhz", "PCIe+QSGMII @100MHz", {
		{ STD_TYPE_PCIE, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_SGMII, CDNS_TORRENT_MODE_QSGMII, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "pcie_x2_usb_100mhz", "PCIe x2+USB @100MHz", {
		{ STD_TYPE_PCIE, 0, 0, 2, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 2, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "pcie_xaui_100mhz", "PCIe+XAUI @100MHz", {
		{ STD_TYPE_PCIE, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_XAUI, 0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "pcie_usxgmii_100_156mhz", "PCIe+USXGMII @100/156.25MHz", {
		{ STD_TYPE_PCIE, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_USXGMII, 0, 1, 1, CDNS_SERDES_NO_SSC, CLK_156_25_MHZ } }
	},
	{ "sgmii_usb_100mhz", "SGMII+USB @100MHz", {
		{ STD_TYPE_SGMII, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "usb_sgmii_100mhz", "USB+SGMII @100MHz", {
		{ STD_TYPE_USB_TXRX, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_SGMII, 0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "qsgmii_usb_100mhz", "QSGMII+USB @100MHz", {
		{ STD_TYPE_SGMII, CDNS_TORRENT_MODE_QSGMII, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "sgmii_qsgmii_100mhz", "SGMII+QSGMII @100MHz", {
		{ STD_TYPE_SGMII, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_SGMII, CDNS_TORRENT_MODE_QSGMII, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "usxgmii_sgmii_156_100mhz", "USXGMII+SGMII @156.25/100MHz", {
		{ STD_TYPE_USXGMII, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_156_25_MHZ },
		{ STD_TYPE_SGMII, 0, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},
	{ "usxgmii_qsgmii_100_156mhz", "USXGMII+QSGMII @156.25/100MHz", {
		{ STD_TYPE_USXGMII, 0, 0, 1, CDNS_SERDES_NO_SSC, CLK_156_25_MHZ },
		{ STD_TYPE_SGMII, CDNS_TORRENT_MODE_QSGMII, 1, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},

	/* ---------------- PCIe Multilink + USB (3 links) ---------------- */
	{ "pcie_ml_2x_pcie_x2_x1_usb_100mhz", "PCIe-ML (2x PCIe x2/x1)+USB @100MHz", {
		{ STD_TYPE_PCIE, 0, 0, 2, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_PCIE, 0, 2, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 3, 1, CDNS_SERDES_NO_SSC, CLK_100_MHZ } }
	},

	/* ---------------- SSC variants (INTERNAL_SSC) ---------------- */
	{ "pcie_pcie_x2_x1_ml_100mhz_ssc", "PCIe+PCIe x2/x1 (ML) @100MHz SCC", {
		{ STD_TYPE_PCIE, 0, 0, 2, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_PCIE, 0, 2, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "pcie_sgmii_100mhz_ssc", "PCIe+SGMII @100MHz SCC", {
		{ STD_TYPE_PCIE, 0, 0, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_SGMII, 0, 1, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "pcie_qsgmii_100mhz_ssc", "PCIe+QSGMII @100MHz SCC", {
		{ STD_TYPE_PCIE, 0, 0, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_SGMII, CDNS_TORRENT_MODE_QSGMII, 1, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "pcie_x2_usb_100mhz_ssc", "PCIe x2+USB @100MHz SCC", {
		{ STD_TYPE_PCIE, 0, 0, 2, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 2, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "sgmii_usb_100mhz_ssc", "SGMII+USB @100MHz SCC", {
		{ STD_TYPE_SGMII, 0, 0, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 1, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "qsgmii_usb_100mhz_ssc", "QSGMII+USB @100MHz SCC", {
		{ STD_TYPE_SGMII, CDNS_TORRENT_MODE_QSGMII, 0, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 1, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
	{ "pcie_ml_2x_pcie_x2_x1_usb_100mhz_ssc", "PCIe-ML (2x PCIe x2/x1)+USB @100MHz SCC", {
		{ STD_TYPE_PCIE, 0, 0, 2, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_PCIE, 0, 2, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ },
		{ STD_TYPE_USB_TXRX, 0, 3, 1, CDNS_SERDES_INTERNAL_SSC, CLK_100_MHZ } }
	},
};

static const struct tp_variant {
	const char *id;		/* machine-friendly slug (lowercase + underscore) */
	const char *compatible;
	const struct tp_init_data *data;
} tp_variants[] = {
	{ "cdns",   "cdns,torrent-phy",    &cdns_map_torrent },
	{ "j721e",  "ti,j721e-serdes-10g", &ti_j72xx_map_torrent },
	{ "j7200",  "ti,j7200-serdes-10g", &ti_j72xx_map_torrent },
};

int main(int argc, char *argv[])
{
	unsigned int i, v;
	int found = 0;

	/* No argument: print every test case id (one per line). */
	if (argc < 2) {
		for (i = 0; i < ARRAY_SIZE(tp_tests); i++)
			for (v = 0; v < ARRAY_SIZE(tp_variants); v++)
				printf("%s_%s\n", tp_tests[i].id, tp_variants[v].id);
		return 0;
	}

	for (i = 0; i < ARRAY_SIZE(tp_tests); i++) {
		/* A bare test id runs the test against every variant. */
		if (strcmp(argv[1], tp_tests[i].id) == 0) {
			for (v = 0; v < ARRAY_SIZE(tp_variants); v++)
				run_config(tp_tests[i].name, tp_variants[v].compatible,
					   tp_variants[v].data, tp_tests[i].links);
			found = 1;
		} else {
			for (v = 0; v < ARRAY_SIZE(tp_variants); v++) {
				char id[128];

				snprintf(id, sizeof(id), "%s_%s",
					 tp_tests[i].id, tp_variants[v].id);
				if (strcmp(id, argv[1]) == 0) {
					run_config(tp_tests[i].name, tp_variants[v].compatible,
						   tp_variants[v].data, tp_tests[i].links);
					found = 1;
				}
			}
		}
	}

	if (!found)
		fprintf(stderr, "unknown test case id: %s\n", argv[1]);

	return 0;
}
