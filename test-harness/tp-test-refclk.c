// SPDX-License-Identifier: GPL-2.0-only
/*
 * Userspace harness for tp_write_refclk_regs() from phy-cadence-torrent.c.
 *
 * Code between the BEGIN/END GENERATED markers is produced by
 * gen_tp_test.py and must not be edited by hand.  Run
 * 'python3 gen_tp_test.py --target refclk' after changing the driver.
 *
 * Build: cc -std=gnu11 -Wall -Wextra -o tp-test-refclk tp-test-refclk.c
 * Usage: ./tp-test-refclk [ref_clk_khz]
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;

#define BIT(nr) (1U << (nr))
#define DIV_ROUND_UP(n, d) (((n) + (d) - 1) / (d))

/* Logging is not needed by this userspace test. */
#define dev_dbg(...) do { } while (0)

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

struct tp_instance {
	u8 mlane;
	u8 num_lanes;
};

struct tp_std_data {
	struct tp_instance phys[MAX_NUM_LANES];
	u8 nb_phys;
};

struct tp_pll_data {
	bool fractional_mode;
};

struct tp_phy {
	u32 ref_clk_khz;
	u8 tech_tag;
	u8 nb_standards;
	struct tp_std_data *std_ptr[MAX_NUM_STANDARDS];
	struct tp_pll_data plls[TP_NB_PLLS];
	struct tp_reg_base reg_common_cdb;
	struct tp_reg_base reg_tx_lane_cdb[MAX_NUM_LANES];
	struct tp_reg_base reg_rx_lane_cdb[MAX_NUM_LANES];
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
	struct tp_std_data std = {
		.nb_phys = 1,
		.phys[0] = { .mlane = 0, .num_lanes = 1 },
	};
	struct tp_phy tp_phy = {
		.ref_clk_khz = 100000,
		.tech_tag = TECH_TSMC_16,
		.nb_standards = 1,
		.std_ptr = { &std },
	};

	if (argc > 2) {
		fprintf(stderr, "Usage: %s [ref_clk_khz]\n", argv[0]);
		return EXIT_FAILURE;
	}

	if (argc == 2)
		tp_phy.ref_clk_khz = strtoul(argv[1], NULL, 0);

	tp_phy.reg_common_cdb.reg_offset_shift = 1;

	for (u32 i = 0; i < MAX_NUM_LANES; ++i) {
		tp_phy.reg_tx_lane_cdb[i].block_off = TORRENT_TX_LANE_CDB_OFFSET(i, 0, 1);
		tp_phy.reg_tx_lane_cdb[i].reg_offset_shift = 1;
		tp_phy.reg_rx_lane_cdb[i].block_off = TORRENT_RX_LANE_CDB_OFFSET(i, 0, 1);
		tp_phy.reg_rx_lane_cdb[i].reg_offset_shift = 1;
	}

	tp_write_refclk_regs(&tp_phy);
	return EXIT_SUCCESS;
}
