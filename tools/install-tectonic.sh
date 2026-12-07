#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
version=0.17.0
case "$(uname -s):$(uname -m)" in
  Darwin:arm64)
    target=aarch64-apple-darwin
    sha256=a3f1cac7c5678f01661a92212f58480ae3b0634115d880dbc59e2953ded45667
    ;;
  Linux:x86_64)
    target=x86_64-unknown-linux-musl
    sha256=8533d07f9ccbd7a65824b9e0459041bca34af1eb33daba48f59215593753a3b7
    ;;
  *)
    printf '%s\n' 'Supported build hosts are Apple Silicon macOS and x86-64 Linux. GitHub Actions uses Linux.' >&2
    exit 1
    ;;
esac

install_dir=.build/toolchain
if [ -x "$install_dir/tectonic" ] && [ "$("$install_dir/tectonic" --version)" = "Tectonic $version" ]; then
  exit 0
fi

mkdir -p "$install_dir"
temp_dir=$(mktemp -d "$install_dir/install.XXXXXX")
trap 'rm -rf "$temp_dir"' EXIT
archive="$temp_dir/tectonic.tar.gz"
asset="tectonic-$version-$target.tar.gz"
curl --fail --silent --show-error --location --retry 3 --max-time 120 \
  "https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40$version/$asset" \
  --output "$archive"
printf '%s  %s\n' "$sha256" "$archive" | LC_ALL=C shasum -a 256 --check
LC_ALL=C tar -xzf "$archive" -C "$temp_dir" tectonic
mv "$temp_dir/tectonic" "$install_dir/tectonic"
