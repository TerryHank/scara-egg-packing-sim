#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
runtime="${OMNI_DEV_RUNTIME:-${TMPDIR:-/tmp}/omniverse-dev-$(id -u)}"
python="${PYTHON_BIN:-python3}"
mkdir -p "$runtime"
cd "$root"
command -v uv >/dev/null || { echo 'uv is required. Install uv in your environment first.' >&2; exit 2; }
"$python" -c 'import platform,sys; assert sys.version_info[:2]==(3,12) and platform.machine()=="x86_64" and sys.platform=="linux", "Requires Linux x86_64 and Python 3.12"'
grep -qw avx /proc/cpuinfo || { echo 'PhysX x86_64 wheel requires AVX.' >&2; exit 2; }
export UV_CACHE_DIR="$runtime/uv-cache"
export UV_LINK_MODE=hardlink
lock="$root/requirements-linux-x86_64-py312.lock"
grep -vE '^(omniverse-kit|ovstream)==' "$lock" > "$runtime/cpu.lock"
grep '^omniverse-kit==' "$lock" > "$runtime/kit.lock"
source_args=(--index-url https://pypi.org/simple)
if [[ -f "$root/vendor/wheels/SHA256SUMS" ]]; then
    (cd "$root/vendor/wheels"; sha256sum --quiet -c SHA256SUMS)
    source_args=(--no-index --find-links "$root/vendor/wheels")
fi
for profile in cpu kit; do
    prefix="$runtime/$profile"
    if [[ ! -x "$prefix/bin/python" ]]; then
        uv venv --python "$(command -v "$python")" "$prefix"
    fi
    uv pip install --python "$prefix/bin/python" "${source_args[@]}" --require-hashes -r "$runtime/$profile.lock"
    uv pip check --python "$prefix/bin/python"
done
if [[ -f "$root/vendor/kit-usd-exts-110.4.tar.zst" ]]; then
    kit_ext="$runtime/kit-usd-exts"
    (cd "$root/vendor"; sha256sum --quiet -c kit-usd-exts-110.4.sha256)
    if [[ ! -f "$kit_ext/.cache-marker" ]] ||
       ! cmp -s "$root/vendor/kit-usd-exts-110.4.sha256" "$kit_ext/.cache-marker"; then
        new_ext="$(mktemp -d "$runtime/kit-usd-exts.new.XXXXXX")"
        trap 'rm -rf -- "$new_ext"' EXIT
        tar --zstd --no-same-owner -xf "$root/vendor/kit-usd-exts-110.4.tar.zst" -C "$new_ext"
        cp "$root/vendor/kit-usd-exts-110.4.sha256" "$new_ext/.cache-marker"
        [[ ! -e "$kit_ext" ]] || rm -rf -- "$kit_ext"
        mv -- "$new_ext" "$kit_ext"
        trap - EXIT
    fi
fi
printf '\nRuntime: %s\nRun: ./verify.sh cpu OR ./verify.sh kit\n' "$runtime"
