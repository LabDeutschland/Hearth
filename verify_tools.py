"""Opt-in live integration check. Never install anything in the user profile."""
from pathlib import Path
import tempfile
import components

with tempfile.TemporaryDirectory() as root:
    components.BASE = Path(root)/"tools"
    versions = components.update()
    assert versions == components.probe()
    print("Verified", versions)
