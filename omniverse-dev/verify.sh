#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
runtime="${OMNI_DEV_RUNTIME:-${TMPDIR:-/tmp}/omniverse-dev-$(id -u)}"
export XDG_CACHE_HOME="$runtime/cache" XDG_DATA_HOME="$runtime/data"
export XDG_CONFIG_HOME="$runtime/config" XDG_STATE_HOME="$runtime/state"
export WARP_CACHE_PATH="$runtime/warp-cache" OMNI_DEV_PORTABLE_ROOT="$runtime/kit-portable"
mkdir -p "$XDG_CACHE_HOME" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME" "$XDG_STATE_HOME" "$WARP_CACHE_PATH" "$OMNI_DEV_PORTABLE_ROOT"
cd "$root"
case "${1:-cpu}" in
cpu)
  test -x "$runtime/cpu/bin/python" || { echo 'Run ./setup.sh first.' >&2; exit 2; }
  "$runtime/cpu/bin/python" -u tests/cpu_acceptance.py
  "$runtime/cpu/bin/python" -u tests/storage_acceptance.py
  ;;
kit)
  test -x "$runtime/kit/bin/python" || { echo 'Run ./setup.sh first.' >&2; exit 2; }
  "$runtime/kit/bin/python" -u tests/kit_core_acceptance.py | tee "$runtime/kit-verify.log"
  grep -q 'KIT_CAPTURE.*local_extension=pass' "$runtime/kit-verify.log"
  if [[ -d "$runtime/kit-usd-exts" ]]; then
    export OMNI_DEV_KIT_EXTS="$runtime/kit-usd-exts"
  fi
  "$runtime/kit/bin/python" -u tests/kit_usd_acceptance.py | tee "$runtime/kit-usd-verify.log"
  grep -q 'KIT_USD_PASS.*edit_export_reopen=pass' "$runtime/kit-usd-verify.log"
  ;;
*)
  echo 'Usage: ./verify.sh [cpu|kit]' >&2; exit 2
  ;;
esac
