// SPDX-License-Identifier: GPL-2.0-only
/*
 * Userspace harness for tp_write_pll_regs() from phy-cadence-torrent.c.
 *
 * Only PLL0_MODE0 is invoked.  Change pll0 below to test a different PLL
 * configuration; its fields are the test parameters.
 *
 * Code between the BEGIN/END GENERATED markers is produced by
 * gen_tp_test.py and must not be edited by hand.  Run
 * 'python3 gen_tp_test.py --target pll' after changing the driver.
 *
 * Build: cc -std=gnu11 -Wall -Wextra -o tp-test-pll tp-test-pll.c
 */
#include <stdarg.h>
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

#define S32_MAX INT32_MAX
#define BIT(nr) (1U << (nr))
#define DIV_ROUND_UP(n, d) (((n) + (d) - 1) / (d))
#define DIV_ROUND_CLOSEST(n, d) (((n) + ((d) / 2)) / (d))
#define DIV_U64_ROUND_CLOSEST(n, d) (((n) + ((d) / 2)) / (d))
#define div_u64(n, d) ((u64)(n) / (d))
#define abs(x) ({ s32 __x = (x); (__x < 0) ? -__x : __x; })

/* >>> BEGIN GENERATED: definitions <<< */

/* >>> END GENERATED: definitions <<< */

/*
 * Userspace shims: trimmed copies of the driver structures.  Only the fields
 * read by the generated functions are kept; a driver change that makes a
 * generated function touch a new field will fail at compile time here.
 */
struct tp_reg_base {
	u32 block_off;
	u8 reg_offset_shift;
};

#define MAX_NUM_STANDARDS 2

struct tp_standard {
	enum tp_std_type type : 16;
	u8 ssc_mode;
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
	u32 tech_tag;
	enum tp_revision rev;
	struct tp_standard standards[MAX_NUM_STANDARDS];
	struct tp_pll_data plls[TP_NB_PLLS];
	struct tp_reg_base reg_common_cdb;
};

static void tp_reg_write(const struct tp_reg_base *ctx, u32 reg, u16 val)
{
	u32 offset = reg << ctx->reg_offset_shift;

	printf("cdns-torrent-phy: write: 0x%08X = 0x%04X\n", ctx->block_off + offset, val);
}

/* >>> BEGIN GENERATED: functions <<< */

/* >>> END GENERATED: functions <<< */

int main(int argc, char *argv[])
{
	/* PLL freqs:
	 * DP: 9720000, 8640000, 10800000, 8100000
	 * SATA: PLL_6_00_GHZ
	 * XAUI: PLL_6_25_GHZ
	 * PCIe: PLL_8_00_GHZ, PLL_10_00_GHZ
	 * USXGMII: PLL_10_31_GHZ
	 */

	static struct tp_pll_data pll0 = {
		.freq_khz = 10312500,
		.ref_clk_khz = 20000,
		.ssc = false,
	};

	if (argc > 2) {
		fprintf(stderr, "Usage: %s [ref_clk_khz]\n", argv[0]);
		return EXIT_FAILURE;
	}

	if (argc == 2)
		pll0.ref_clk_khz = strtoul(argv[1], NULL, 0);

	pll0.fractional_mode = tp_is_pll_fractional_mode_required(&pll0);

	struct tp_data tp_data = {
		.tech_tag = TECH_TSMC_16,
		.rev = REV_R130,
		.standards = {
			[0] = {
				.type = STD_TYPE_USXGMII,
				.flags = 0,
			}
		},
		.plls = { [PLL0_MODE0] = pll0 },
		.reg_common_cdb = {
			.block_off = 0,
			.reg_offset_shift = 1,
		},
	};

	tp_data.plls[PLL0_MODE0].fb_div_mode = tp_calc_pcie_pll_fb_div_mode(&tp_data);
	tp_write_pll_regs(&tp_data, PLL0_MODE0);
	return 0;
}
