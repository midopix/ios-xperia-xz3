#!/usr/bin/env bash
# Extract the akatsuki DTBs from the local UniXNU archive into dtb/akatsuki/
# and REDACT the device serial / IMEI embedded in the /chosen bootargs.
#
#   tools/prepare-akatsuki-dtb.sh [ARCHIVE.tar.gz]
#
# dtb/ stays in .gitignore because the stock DTB identifies this specific
# phone. Only the redacted copies used by the build live here; never commit
# them or flash a stock DTB from a different device.
set -euo pipefail
cd "$(dirname "$0")/.."

ARCHIVE=${1:-D:/XZ3/akatsuki-archive-2026-11-20/vm-changes.tar.gz}
DEST=dtb/akatsuki
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

[[ -f "$ARCHIVE" ]] || { echo "archive not found: $ARCHIVE" >&2; exit 1; }
mkdir -p "$DEST"

tar --force-local -xzf "$ARCHIVE" -C "$TMP" --strip-components=3 \
    vmchanges/uefi-tree/DTBs/akatsuki.dtb
tar --force-local -xzf "$ARCHIVE" -C "$TMP" --strip-components=4 \
    vmchanges/unixnu/UniXNU-akatsuki/dtb/hardware.dtb

python3 tools/redact-dtb.py "$TMP/akatsuki.dtb" "$TMP/hardware.dtb"

mv -f "$TMP/akatsuki.dtb" "$DEST/akatsuki.dtb"
mv -f "$TMP/hardware.dtb" "$DEST/hardware.dtb"
echo "--- installed ---"
sha256sum "$DEST"/*.dtb
