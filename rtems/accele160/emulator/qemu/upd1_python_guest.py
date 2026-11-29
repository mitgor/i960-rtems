#!/usr/bin/env python3
"""Exercise the production NativeStage class from a Linux guest."""
import json
from pathlib import Path
import sys

sys.path.insert(0, "/opt/upd1/host/accele160/flash")
from stage_native_update import NativeStage  # noqa: E402

BDF = "0000:00:05.1"
print("__UPD1_PY_START__", flush=True)

with NativeStage(BDF, require_idle=False) as stage:
    assert (stage.read_word(8), stage.read_word(9)) == (1, 3)
    stage.abort()
    print(f"__UPD1_PY_ABORT1__ seq={stage.sequence}", flush=True)

target = Path("/target.bin").read_bytes()
manifest = json.loads(Path("/manifest.json").read_text())
with NativeStage(BDF) as stage:
    print(f"__UPD1_PY_STAGE_START__ seq={stage.sequence}", flush=True)
    stage.stage(target, manifest)
    print(f"__UPD1_PY_SEAL__ seq={stage.sequence} state={stage.read_word(8)}", flush=True)

with NativeStage(BDF, require_idle=False) as stage:
    stage.abort()
    print(f"__UPD1_PY_ABORT2__ seq={stage.sequence}", flush=True)
