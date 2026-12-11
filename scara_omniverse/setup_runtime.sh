#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
root="${OMNI_DEV_RUNTIME:-${TMPDIR:-/tmp}/omniverse-dev-$(id -u)}"
py="${PYTHON_BIN:-python3}"
mkdir -p "$root"
"$py" -c 'import platform,sys; assert sys.version_info[:2]==(3,12) and platform.machine()=="x86_64" and sys.platform=="linux", "Requires Linux x86_64 and Python 3.12"'
grep -qw avx /proc/cpuinfo || { echo 'PhysX x86_64 requires AVX.' >&2; exit 2; }
command -v uv >/dev/null || { echo 'Install uv first.' >&2; exit 2; }
export UV_CACHE_DIR="$root/uv-cache" UV_LINK_MODE=hardlink
grep -vE '^(omniverse-kit|ovstream)==' requirements-linux-x86_64-py312.lock > "$root/cpu.lock"
grep '^omniverse-kit==' requirements-linux-x86_64-py312.lock > "$root/kit.lock"
mode="${1:-cpu}"
[[ "$mode" == cpu || "$mode" == kit ]] || { echo 'Usage: ./setup_runtime.sh [cpu|kit]' >&2; exit 2; }
[[ -x "$root/$mode/bin/python" ]] || uv venv --python "$(command -v "$py")" "$root/$mode"
uv pip install --python "$root/$mode/bin/python" --require-hashes --index-url https://pypi.org/simple -r "$root/$mode.lock"
uv pip check --python "$root/$mode/bin/python"
