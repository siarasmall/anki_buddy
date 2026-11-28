"""Smoke-test overlay.py against a real Qt (PyQt6), headless, with a stand-in for Anki's aqt.qt.

Needs PyQt6:  pip install PyQt6
Run from the project root:  QT_QPA_PLATFORM=offscreen python3 tools/check_overlay_offscreen.py
This checks that the Qt code runs, lays out in a corner, and actually floats
upward and fades as it runs. It does NOT prove the window behaves correctly
inside Anki on macOS.

Note: this polls with processEvents() rather than app.exec()/app.quit(), because
QApplication.quit() closes every top-level window as part of quitting - which
would close our overlays early and defeat the point of this check.
"""
import os
import sys
import time
import types
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6 import QtCore, QtGui, QtWidgets  # noqa: E402

aqt = types.ModuleType("aqt")
aqt_qt = types.ModuleType("aqt.qt")
for module in (QtCore, QtGui, QtWidgets):
    for name in dir(module):
        if not name.startswith("_"):
            setattr(aqt_qt, name, getattr(module, name))
aqt.qt = aqt_qt
sys.modules["aqt"] = aqt
sys.modules["aqt.qt"] = aqt_qt

from anki_buddy.overlay import OverlayWindow  # noqa: E402

ASSETS = Path(__file__).resolve().parent.parent / "anki_buddy" / "assets"
FRAME_A = str(ASSETS / "anki_buddy_a.png")
FRAME_B = str(ASSETS / "anki_buddy_b.png")
DURATION_MS = 1500

app = QtWidgets.QApplication([])
screen = app.primaryScreen()
area = screen.availableGeometry()
closed = []


def pump(duration_ms, step_ms=5):
    """Process events for a bit without quitting the app (see module docstring)."""
    deadline = time.monotonic() + duration_ms / 1000
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(step_ms / 1000)
    app.processEvents()


# Font-alias population is a one-off, real-time cost the first time a
# stylesheet triggers it (seen as a "Populating font family aliases" message);
# pay it now so it can't eat into a timing-sensitive check further down.
_warmup = QtWidgets.QLabel()
_warmup.setStyleSheet("font-size: 15px;")
_warmup.adjustSize()
_warmup.deleteLater()
pump(0)


# clap animation: loads both frames, starts in a bottom corner
win = OverlayWindow(on_closed=lambda: closed.append("anim"))
assert win.show_clap_animation(FRAME_A, FRAME_B, 200, DURATION_MS, 50), "animation frames failed to load"
win.place(screen, "bottom_right", 24)
win.show()
pump(0)
print("animation window:", win.width(), "x", win.height(), "at", win.x(), win.y())
assert win.width() == 200 and win.height() == 200
assert win.x() + win.width() <= area.right() + 1 - 24 + 1
start_pos = win.pos()
assert start_pos.y() + win.height() <= area.bottom() + 1 - 24 + 1

# it should alternate between the two frames: one 50ms tick, well before the next
pump(80)
assert win._frame_index == 1, "frame did not advance"

win.start_floating(float_px=80, duration_ms=DURATION_MS)
pump(0)

# message, in a different corner
msg = OverlayWindow(on_closed=lambda: closed.append("msg"))
msg.show_message("Rough stretch. Hard cards come in clusters.", 300)
msg.place(screen, "top_left", 24)
msg.show()
pump(0)
print("message window:", msg.width(), "x", msg.height(), "at", msg.x(), msg.y())
assert msg.width() >= 280 and msg.height() > 20
assert msg.x() == area.left() + 24 and msg.y() == area.top() + 24

# missing frames are reported, not raised
bad = OverlayWindow()
assert bad.show_clap_animation("/nonexistent_a.png", "/nonexistent_b.png", 200, 300, 60) is False
bad.deleteLater()

# partway through, it should have drifted upward and started fading
pump(1000)
print("after ~1080ms: y =", win.y(), "opacity =", win.windowOpacity())
assert win.y() < start_pos.y(), "window did not float upward"
assert win.windowOpacity() < 1.0, "window did not start fading"

# windows close themselves after their duration and call back
pump(1000)
assert sorted(closed) == ["anim", "msg"], closed
print("OK: both overlays opened, positioned, animated and closed themselves")
