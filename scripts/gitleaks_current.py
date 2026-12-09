#!/usr/bin/env python3
"""Scan Git candidate files, including new source but excluding ignored runtime files."""
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"]).decode().strip())
paths = subprocess.check_output(["git", "ls-files", "-c", "-o", "--exclude-standard", "-z"], cwd=root)
with tempfile.TemporaryDirectory(prefix="credential-snapshot-") as directory:
    snapshot = Path(directory)
    for raw in set(paths.split(b"\0")):
        if not raw:
            continue
        relative = Path(raw.decode())
        source = root / relative
        if source.is_file() and not source.is_symlink():
            target = snapshot / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    raise SystemExit(subprocess.call(["gitleaks", "dir", "--redact", "--no-banner",
        "--ignore-gitleaks-allow", "--config", str(root / ".gitleaks.toml"),
        "--max-target-megabytes", "10", str(snapshot)]))
