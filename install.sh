#!/usr/bin/env bash
set -Eeuo pipefail

archive_url="${ZSEDIT_ARCHIVE_URL:-https://github.com/pboechat/zsedit/archive/refs/heads/main.tar.gz}"
root_override="${ZSEDIT_ROOT:-${ZSEDIT_INSTALL_DIR:-}}"
default_root="${XDG_DATA_HOME:-$HOME/.local/share}/zsedit"
bin_dir="${ZSEDIT_BIN_DIR:-$HOME/.local/bin}"
work_dir=""
launcher_tmp=""

log() {
    printf '%s - [%s] - %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" "$2" >&2
}

fail() {
    log ERROR "$1"
    exit 1
}

cleanup() {
    if [[ -n "$work_dir" ]]; then
        rm -rf -- "$work_dir"
    fi
    if [[ -n "$launcher_tmp" ]]; then
        rm -f -- "$launcher_tmp"
    fi
}
trap cleanup EXIT

python_bin=""
if [[ -n "${ZSEDIT_PYTHON:-}" ]]; then
    python_candidates=("$ZSEDIT_PYTHON")
else
    python_candidates=(python3)
    for ((minor = 30; minor >= 11; minor--)); do
        python_candidates+=("python3.$minor")
    done
fi
for candidate in "${python_candidates[@]}"; do
    if command -v "$candidate" >/dev/null 2>&1 && \
        "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
        python_bin="$candidate"
        break
    fi
done
[[ -n "$python_bin" ]] || fail 'Python 3.11 or newer is required (set ZSEDIT_PYTHON to its path).'

source_dir=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
    script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
    if [[ -f "$script_dir/pyproject.toml" && -d "$script_dir/src/zsedit" ]]; then
        source_dir="$script_dir"
    fi
fi

if [[ -z "$source_dir" && -f "$HOME/zsedit/pyproject.toml" && -d "$HOME/zsedit/src/zsedit" ]]; then
    source_dir="$(cd -- "$HOME/zsedit" && pwd -P)"
fi

if [[ -n "$root_override" ]]; then
    install_root="$root_override"
elif [[ -n "$source_dir" && "${source_dir}" == "$HOME/zsedit" ]]; then
    install_root="$source_dir"
else
    install_root="$default_root"
fi

if [[ -z "$source_dir" ]]; then
    command -v tar >/dev/null 2>&1 || fail 'tar is required to extract the source archive.'
    work_dir="$(mktemp -d)"
    archive="$work_dir/source.tar.gz"
    if command -v curl >/dev/null 2>&1; then
        curl --fail --location --silent --show-error --retry 3 --output "$archive" "$archive_url" \
            || fail "Could not download $archive_url"
    elif command -v wget >/dev/null 2>&1; then
        wget --quiet --output-document="$archive" "$archive_url" \
            || fail "Could not download $archive_url"
    else
        fail 'curl or wget is required to download the source archive.'
    fi
    source_dir="$work_dir/source"
    mkdir -p -- "$source_dir"
    tar -xzf "$archive" --strip-components=1 -C "$source_dir" \
        || fail 'Could not extract the source archive.'
    [[ -f "$source_dir/pyproject.toml" ]] || fail 'The archive does not contain zsedit.'
fi

mkdir -p -- "$install_root" "$bin_dir"
install_root="$(cd -- "$install_root" && pwd -P)"
bin_dir="$(cd -- "$bin_dir" && pwd -P)"
if [[ "$(cd -- "$source_dir" && pwd -P)" != "$install_root" ]]; then
    cp -a "$source_dir"/. "$install_root"/
    source_dir="$install_root"
fi
venv_dir="$install_root/.venv"
launcher="$bin_dir/zsedit"

if [[ -e "$launcher" ]] && ! grep -q '^# Installed by zsedit/install.sh$' "$launcher"; then
    fail "Refusing to replace an unrelated launcher: $launcher"
fi

if [[ ! -x "$venv_dir/bin/python" ]]; then
    "$python_bin" -m venv "$venv_dir" \
        || fail 'Could not create a virtual environment. Install the Python venv module.'
fi
"$venv_dir/bin/python" -m pip install --disable-pip-version-check --upgrade "$source_dir" \
    || fail 'Could not install zsedit into the virtual environment.'

launcher_tmp="$(mktemp "$bin_dir/.zsedit.XXXXXX")"
cat > "$launcher_tmp" <<EOF
#!/usr/bin/env bash
# Installed by zsedit/install.sh
set -Eeuo pipefail
venv_dir=$(printf '%q' "$venv_dir")
source_root=$(printf '%q' "$install_root")
source_version=""
if [[ -f "\$source_root/pyproject.toml" ]]; then
    source_version="\$(
        "\$venv_dir/bin/python" -c 'import pathlib, tomllib, sys; p = pathlib.Path(sys.argv[1]); print(tomllib.loads(p.read_text())["project"]["version"])' "\$source_root/pyproject.toml" 2>/dev/null || true
    )"
fi
installed_version="\$("\$venv_dir/bin/python" -c 'import zsedit; print(zsedit.__version__)' 2>/dev/null || true)"
source_mtime="\$(find "\$source_root/src" "\$source_root/pyproject.toml" -type f -printf '%T@\n' 2>/dev/null | sort -nr | head -n1)"
installed_mtime="\$(find "\$venv_dir/lib" -path '*/site-packages/zsedit/*' -type f -printf '%T@\n' 2>/dev/null | sort -nr | head -n1)"
needs_install=0
if [[ -n "\$source_version" && "\$source_version" != "\$installed_version" ]]; then
    needs_install=1
elif [[ -n "\$source_mtime" && -n "\$installed_mtime" && \$(awk "BEGIN { print (\$source_mtime > \$installed_mtime) }") -eq 1 ]]; then
    needs_install=1
fi
if [[ "\$needs_install" -eq 1 ]]; then
    "\$venv_dir/bin/python" -m pip install --disable-pip-version-check --upgrade "\$source_root" >&2
fi
exec "\$venv_dir/bin/zsedit" "\$@"
EOF
chmod 755 "$launcher_tmp"
mv -f -- "$launcher_tmp" "$launcher"
launcher_tmp=""

log INFO "Installed zsedit at $launcher"
log INFO "Run: $launcher --help"
