#!/usr/bin/env bash
# Package offline using inputs from a working Accele160 injection bundle.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: $0 EXISTING_VERIFIED_BUNDLE NEW_BUNDLE_DIRECTORY" >&2
    exit 2
fi
release=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$release/../../.." && pwd)
(cd "$release" && sha256sum --quiet -c SHA256SUMS)
python3 - "$repo" "$1" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, str(Path(sys.argv[1]) / 'game/doom/play/accele160'))
from launch import verify
cfg = verify(Path(sys.argv[2]).resolve())
for name in ('reserve_command.ko','release_command.ko','copy_command.ko','digest_command.ko',
             'admit_command.ko','handler.bin','candidate.bin','dma_frames.ko','myrsread.ko',
             'rawreader.ko','native-requests.bin','freedoom1.wad'):
    if 'inputs/' + name not in cfg['files']:
        raise ValueError('Missing verified input: ' + name)
PY
inputs=$(cd "$1/inputs" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for dir in rtems game loader host card_profiles; do
    cp -R "$repo/$dir" "$work/"
done
src="$work/rtems/accele160/doom_dma"
cp "$release/rtems/engine/engine_identity.h" "$release/rtems/fnv_host.so" "$src/"
python3 "$src/write_manifest.py" "$src" "$release/rtems/kernel" "$release/rtems/engine/manifest.json" \
    "$inputs/dma_frames.ko" "$inputs/admit_command.ko"
python3 "$repo/game/doom/play/accele160/provision.py" --project "$work" \
    --kernel "$release/rtems/kernel" --admission "$release/rtems/engine" --command-inputs "$inputs" \
    --dma-module "$inputs/dma_frames.ko" --stock-driver "$inputs/myrsread.ko" --rawreader "$inputs/rawreader.ko" \
    --startup-oracle "$inputs/native-requests.bin" --wad "$inputs/freedoom1.wad" --out "$2"
