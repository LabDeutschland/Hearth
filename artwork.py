"""Render app icons and flags from the checked-in SVG files during packaging."""
from pathlib import Path
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf

def render(source, dest, width, height):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(source, width, height, True)
    pix.savev(str(dest), "png", [], [])

if __name__ == "__main__":
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        render("hearth.svg", f"build/icons/{size}x{size}/apps/hearth.png", size, size)
    for code in ("gb", "de"):
        render(f"flags/{code}.svg", f"build/flags/{code}.png", 100, 60)
