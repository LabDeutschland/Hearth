"""Opt-in live integration check. Never install anything in the user profile."""
from pathlib import Path
import tempfile
import releases
import sandbox

items = sandbox.worker("fetch", {"action": "catalog"}, stderr=None)
with tempfile.TemporaryDirectory() as root:
    folder = Path(root)
    src, dst = folder/"src", folder/"dst"
    src.mkdir()
    dst.mkdir()
    sandbox.worker("fetch", {"action": "tools", "items": items}, work=src, limit=180, stderr=None)
    sandbox.worker("verify", {"items": items}, files={k:src/k for k in releases.LIMITS}, work=dst, stderr=None)
    probes = sandbox.worker("probe", {}, files={k:dst/k for k in releases.REPOS}, stderr=None)
    assert probes == {k:v["version"] for k, v in items.items()}
    print("Verified", probes)
