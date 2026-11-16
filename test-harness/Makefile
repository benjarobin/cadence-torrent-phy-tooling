# Path to the Cadence Torrent PHY source. Honors an externally-set
# PHY_CADENCE_TORRENT_SRC (e.g. via environment); otherwise falls back
# to the in-tree copy referenced through $(KERNEL_DIR).
PHY_CADENCE_TORRENT_SRC ?= $(KERNEL_DIR)/drivers/phy/cadence/phy-cadence-torrent.c

# Add FORCE as an extra prerequisite only when FORCE_GEN=1
ifneq ($(FORCE_GEN),1)
_FORCE_GEN =
else
_FORCE_GEN = FORCE
endif

tp-test-pll.c: $(PHY_CADENCE_TORRENT_SRC) $(_FORCE_GEN)
	./gen_tp_test.py --target pll --src $(PHY_CADENCE_TORRENT_SRC)

tp-test-refclk.c: $(PHY_CADENCE_TORRENT_SRC) $(_FORCE_GEN)
	./gen_tp_test.py --target refclk --src $(PHY_CADENCE_TORRENT_SRC)

gen-all:
	$(MAKE) FORCE_GEN=1 tp-test-pll.c tp-test-refclk.c

tp-test-pll: tp-test-pll.c
	gcc -std=gnu11 -Wall -Wextra -Os -o $@ $<

tp-test-refclk: tp-test-refclk.c
	gcc -std=gnu11 -Wall -Wextra -Os -o $@ $<

all:
	$(MAKE) FORCE_GEN=1 tp-test-pll tp-test-refclk

FORCE:

.DEFAULT_GOAL := all
.PHONY: FORCE
