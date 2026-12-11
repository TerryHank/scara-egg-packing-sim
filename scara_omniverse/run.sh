#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export OMNI_DEV_RUNTIME="${OMNI_DEV_RUNTIME:-${TMPDIR:-/tmp}/omniverse-dev-$(id -u)}"
export XDG_CONFIG_HOME="$OMNI_DEV_RUNTIME/config" XDG_CACHE_HOME="$OMNI_DEV_RUNTIME/cache" XDG_DATA_HOME="$OMNI_DEV_RUNTIME/data" XDG_STATE_HOME="$OMNI_DEV_RUNTIME/state"
export WARP_CACHE_PATH="$OMNI_DEV_RUNTIME/warp-cache"
case "${1:-cpu}" in
cpu)
  p="$OMNI_DEV_RUNTIME/cpu/bin/python"
  test -x "$p" || { echo 'See README.md, install the CPU environment before recalculating.' >&2; exit 2; }
  if [[ "${2:-}" == --regenerate ]]; then "$p" make_scene.py; fi
  "$p" -u run_cpu.py
  ;;
kit)
  p="$OMNI_DEV_RUNTIME/kit/bin/python"
  test -x "$p" || { echo 'See README.md, install Kit 110.4 before running.' >&2; exit 2; }
  mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME" "$XDG_DATA_HOME" "$XDG_STATE_HOME"
  "$p" -u kit_open.py | tee "$OMNI_DEV_RUNTIME/scara-kit-check.log"
  grep -q 'KIT_SCARA_STAGE_PASS' "$OMNI_DEV_RUNTIME/scara-kit-check.log"
  ;;
*) echo 'Usage: ./run.sh [cpu [--regenerate]|kit]' >&2; exit 2 ;;
esac
