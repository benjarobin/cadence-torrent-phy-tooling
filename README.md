# Cadence Torrent PHY Driver Validation Tooling

A set of small tools used to validate the register values computed by the
Cadence Torrent PHY driver
(`drivers/phy/cadence/phy-cadence-torrent.c`) against the reference values
produced by the official *Torrent Programmers Guide* spreadsheet.

The goal is to check that the values written by the driver match what the
spreadsheet computes, in order to validate driver register programming
when comparing it to the vendor reference data.

## Repository layout

| Path | Purpose |
| --- | --- |
| `tools/` | Python tools to inspect register addresses and validate writes |
| `test-harness/` | Userspace C harnesses that mirror driver register programming |

## Workflow overview

1. **Enable DEBUG** to the kernel to make the driver log every
   register access (`write: ...`, `read: ...`, plus `(field)` and
   `(dptx)` variants).
2. **Capture the driver logs** (`dmesg`) or the **output of a userspace test
   harness** to get the list of register writes performed.
3. **Export expected values** from the *Torrent Programmers Guide* spreadsheet
   to a CSV file (see [Expected values CSV](#expected-values-csv)).
4. **Validate** the recorded writes against the CSV using
   [`validate_tp_registers.py`](#validate_tp_registerspy), and use
   [`tp_regs.py`](#tp_regspy) to turn raw addresses into readable register
   names.

## `tools/`

Both scripts are standalone Python 3 programs with no third-party
dependencies.

### `tp_regs.py`

Lists the register addresses supported by the Torrent PHY driver (compatible
with TI board), and annotates raw addresses in dmesg output with the
corresponding register name.

```
python3 tools/tp_regs.py regs
```

Prints all known registers, sorted by address, as `0xADDR  NAME` pairs (e.g.
`0x00004080  TX_TXCC_CTRL(0)`).

```
python3 tools/tp_regs.py add-names [--in-place] [--replace] path [...]
```

Reads each `path` (or stdin when `-` is passed), and appends the register name
next to every matching 8-digit hex address:

```
$ echo 'cdns-torrent-phy: write: 0x00004080 = 0x0001' | python3 tools/tp_regs.py add-names -
cdns-torrent-phy: write: 0x00004080 [TX_TXCC_CTRL(0)] = 0x0001
```

Options:

- `-i, --in-place` — modify the file in place instead of printing to stdout.
- `-r, --replace` — replace addresses with their names instead of annotating
  them.

`dptx` registers are detected and named through a separate offset map. Unknown
addresses are left unchanged.

### `validate_tp_registers.py`

Compares `cdns-torrent-phy*: write:` lines read from stdin against the expected
values in a CSV file:

```
python3 tools/validate_tp_registers.py [-v] path/to/config.csv < writes.log
```

For each `cdns-torrent-phy*: write: 0xADDR [NAME] = 0xVAL` line it looks up the
expected value for `NAME` in the CSV and reports any mismatch. Returns exit code
`0` on success and `1` when at least one check fails.

Options:

- `-v` — show comparison results (match / mismatch for every register).
- `-vv` — also enable debug logging.

#### Expected values CSV

The reference values come from the *Torrent Programmers Guide* spreadsheet,
which exports a CSV containing `PMA_REG;...;...;VALUE` lines. Only the first
expected value found for a register name is used.

> **Note:** by default the spreadsheet only exports values that differ from the
> reset value. To get the **full** list of register values (including those
> written back to their reset value), the VBA of the spreadsheet must be
> modified to export every register.

## `test-harness/`

Userspace applications, generated from the driver source, used to generate test
cases and validate that the computed register values match the values generated
by the Excel file. They run in userspace (no kernel or PHY hardware needed) and
print the same `cdns-torrent-phy: write: ...` lines that the driver logs.

They drive two areas of the driver:

- `tp-test-pll.c` — the `tp_write_pll_regs()` PLL programming path. Only
  `PLL0_MODE0` is invoked by default; edit the `pll0` struct to test a
  different PLL configuration. The various supported PLL frequencies are listed
  in the source comments.
- `tp-test-refclk.c` — the `tp_write_refclk_regs()` reference-clock and
  calibration-timer path.

### `Makefile`

A `Makefile` wraps the most common build and regeneration steps. The
`KERNEL_DIR` variable must point to the root of a kernel git repository (the
Makefile reads the driver source through it):

```
make -C test-harness tp-test-pll            # build tp-test-pll
make -C test-harness tp-test-refclk         # build tp-test-refclk
```

Targets:

- `tp-test-pll`, `tp-test-refclk`: compile the harnesses.
- `gen-all`: regenerate the test harnesses, from the driver at
  `$(KERNEL_DIR)/drivers/phy/cadence/phy-cadence-torrent.c`, e.g.:
  ```
  make -C test-harness gen-all KERNEL_DIR=/path/to/linux`.
  ```

### `gen_tp_test.py`

The C harnesses mirror the register programming of the driver. Two regions of
each harness — the **definitions** (register macros, technology tags,
revisions, enums) and the **functions** (the relevant `tp_write_*()` helpers
and callers) — are generated from the driver source and kept between
`BEGIN GENERATED` / `END GENERATED` markers.

Regenerate a harness after changing the driver:

```
python3 gen_tp_test.py --target pll            # rewrite tp-test-pll.c
python3 gen_tp_test.py --target refclk         # rewrite tp-test-refclk.c
python3 gen_tp_test.py --target refclk --check # exit 1 if out of date
```

### Run the validation applications

A typical validation run pipes a harness through the two tools: the harness
emits the raw `cdns-torrent-phy: write:` lines, `tp_regs.py` annotates each
address with its register name, and `validate_tp_registers.py` compares the
named writes against the CSV exported from the spreadsheet:

```
./test-harness/tp-test-pll | ./tools/tp_regs.py add-names - | ./tools/validate_tp_registers.py <path/to/Gen_Regs.csv>
```

Replace `tp-test-pll` with `tp-test-refclk` to validate the reference-clock
path instead.
