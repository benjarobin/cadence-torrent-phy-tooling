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

They drive several areas of the driver:

- `tp-test-pll.c` — the `tp_write_pll_regs()` PLL programming path. Only
  `PLL0_MODE0` is invoked by default; edit the `pll0` struct to test a
  different PLL configuration. The various supported PLL frequencies are listed
  in the source comments.
- `tp-test-refclk.c` — the `tp_write_refclk_regs()` reference-clock and
  calibration-timer path.
- `tp-full-old.c` — the whole `cdns_torrent_phy_init()` or
  `cdns_torrent_phy_configure_multilink` path. This application mirror the
   "old" kernel driver code behavior.
- `tp-full-new.c` — the whole `tp_configure_links()` path. This application
  mirror the "new" kernel driver code behavior. It runs the same test cases
  (single standards, standard couples, PCIe-Multilink, internal-SSC variants)
  as `tp-full-old.c`.

Because `tp-full-old.c` and `tp-full-new.c` run the same test cases, the
repository also provides tooling to compare their output against each other:
`compare_tp_full.py` — runs `tp-full-old` and `tp-full-new` for the same
test-case id(s) and compares their register writes by address. (see
[`compare_tp_full.py`](#compare_tp_fullpy)).

### `Makefile`

A `Makefile` wraps the most common build, regeneration and comparison steps.

The `PHY_CADENCE_TORRENT_SRC` variable must point to the path of the
`phy-cadence-torrent.c` driver source file.
If `PHY_CADENCE_TORRENT_SRC` is not set, `KERNEL_DIR` must point to the root of
a kernel git repository, from which the Makefile derives the driver path
`$(KERNEL_DIR)/drivers/phy/cadence/phy-cadence-torrent.c`.

Targets (run with `PHY_CADENCE_TORRENT_SRC` set, e.g. from the
`test-harness/` directory):

- `tp-test-pll`, `tp-test-refclk`, `tp-full-old`, `tp-full-new`: compile the
  harnesses.
- `all`: regenerate the test harnesses, then build the four applications
  (default goal).
- `gen-all`: force-regenerate the generated harnesses
  (`tp-test-pll.c`, `tp-test-refclk.c`, `tp-full-new.c`) from the driver at
  `$(PHY_CADENCE_TORRENT_SRC)`.
- `strip-all`: remove the code between the BEGIN/END GENERATED markers.
- `compare`: rebuild `tp-full-old` and `tp-full-new`, then compare their
  register-write output for every test case. Pass `TESTCASE=...` to compare a
  single id and `VERBOSE=...` to increase verbosity.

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
python3 gen_tp_test.py --target full           # rewrite tp-full-new.c
python3 gen_tp_test.py --target refclk --check # exit 1 if out of date
python3 gen_tp_test.py --strip --target refclk # strip code between markers
```

By default the driver source is read from `phy-cadence-torrent.c` in the
current directory; pass `--src $(PHY_CADENCE_TORRENT_SRC)` to point it at a
specific driver file (this is what the `Makefile` does). With `--strip`, no
driver source is needed.

### `compare_tp_full.py`

Compares the register-write output of the `tp-full-old` and `tp-full-new`
applications for the same test-case id(s). It is a Python 3 script with no
third-party dependencies:

```
./compare_tp_full.py                        # run and compare ALL test cases
./compare_tp_full.py <test-case-id> [...]   # compare the given id(s)
```

For each address written by both applications the values must match:
 - A value mismatch is reported as an error.
 - Addresses written only by `old` are reported as warnings.
 - Addresses written only by `new` are reported as debug notes, since the
   older driver writes fewer registers.

The full list of test-case ids is obtained by running either application without
arguments. The script returns exit code `1` if any value error is found.

Options:

- `-v` / `-vv` — enable debug / more verbose messages.
- `--old PATH`, `--new PATH` — paths to the two applications.

A reference capture of this comparison tool's output, with explanation for
each known difference, is stored in `compare-result.txt`.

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
