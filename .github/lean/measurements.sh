#!/usr/bin/env bash
# Run one measurement from the selected revision in its own matrix job.
set -euo pipefail

case "${1:?missing study name}" in
  stability)
    # gate test - expect exit 0 on the recorded negative
    python3 tools/spectral-defocus/defocus.py --admit-null --n-null 50
    ;;
  amplitude)
    # amplitude sweep 6 x 3 seeds
    for s in 0.25 0.5 0.75 1.0 1.5 2.0; do
      for seed in 20260822 5 10; do
        echo "--- amp $s seed $seed ---"
        python3 papers/scripts/gapD_lens_power.py --amplitude "$s" --seed "$seed" --out "$RUNNER_TEMP/amp_${s}_${seed}.json"
      done
    done
    python3 .github/gapd_tab2.py "$RUNNER_TEMP/amp_*.json"
    ;;
  budget)
    # 6x budget on the 4 sub-bar seeds
    for seed in 10 12345 777 6; do
      echo "--- seed $seed big budget ---"
      python3 papers/scripts/gapD_lens_power.py --seed "$seed" --n-random 2000 --n-coord-rounds 100 --out "$RUNNER_TEMP/bud_${seed}.json"
    done
    python3 .github/gapd_tab2.py "$RUNNER_TEMP/bud_*.json"
    ;;
  real-corpus)
    # Require the real gain to clear the full matched selection-null panel.
    python3 tests/unit/test_gapd_selection.py
    python3 papers/scripts/gapD_selection_gate.py
    ;;
  gapd)
    # 15-seed sweep
    for s in 20260822 777 12345 1 2 3 4 5 6 7 8 9 10 11 12; do
      echo "--- seed $s ---"
      python3 papers/scripts/gapD_lens_power.py --out "$RUNNER_TEMP/g_$s.json" --seed "$s"
    done
    python3 .github/gapd_sweep_tabulate.py "$RUNNER_TEMP/g_*.json"
    ;;
  loxnav)
    # loxodromic navigation
    python3 papers/scripts/gapD_loxodromic_navigation.py --out "$RUNNER_TEMP/lox.json"
    echo '=== LOX JSON ==='
    cat "$RUNNER_TEMP/lox.json"
    ;;
  *)
    echo "Unknown study: $1" >&2
    exit 2
    ;;
esac
