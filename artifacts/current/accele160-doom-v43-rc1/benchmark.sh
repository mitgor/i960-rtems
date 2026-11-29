#!/usr/bin/env bash
# Run on the Linux host with the native RAM1 card.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: $0 DOOM2.WAD NEW_RECEIPT_DIRECTORY" >&2
    exit 2
fi
release=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$release/../../.." && pwd)
(cd "$release" && sha256sum --quiet -c SHA256SUMS)
exec python3 "$project/host/accele160/doom_native/run_browser.py" \
    --image "$release/ram1/runner-page.bin" --manifest "$release/ram1/runner-manifest.json" \
    --html "$project/rtems/accele160/doom_dma/index.html" --frame-fnv-lib "$release/ram1/frame_fnv.so" \
    --cache-upper --engine-cached --stop-after-frames 256 --wad "$1" --out "$2"
