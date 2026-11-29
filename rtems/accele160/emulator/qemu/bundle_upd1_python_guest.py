#!/usr/bin/env python3
"""Inside Ubuntu x86_64 build container, add Python and setpci to initramfs."""
from pathlib import Path
import re
import shutil
import subprocess
import sys

root = Path(sys.argv[1])
shutil.copytree("/usr/lib/python3.10", root / "usr/lib/python3.10", dirs_exist_ok=True)
for source, target in (("/usr/bin/python3.10", "/usr/bin/python3"),
                       ("/usr/bin/setpci", "/usr/bin/setpci")):
    destination = root / target.lstrip("/")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    destination.chmod(0o755)

executables = [Path("/usr/bin/python3.10"), Path("/usr/bin/setpci")]
executables += list(Path("/usr/lib/python3.10/lib-dynload").glob("*.so"))
libraries = {"/lib64/ld-linux-x86-64.so.2"}
for binary in executables:
    result = subprocess.run(["ldd", str(binary)], capture_output=True, text=True)
    for match in re.finditer(r"/(?:lib|usr/lib)[^\s()]+", result.stdout):
        libraries.add(match.group())
for library in sorted(libraries):
    destination = root / library.lstrip("/")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(library, destination)
print(f"bundled {len(libraries)} libraries")
