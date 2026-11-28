"""Click-through, always-on-top corner overlay. Needs Anki's Qt (aqt.qt)."""
from __future__ import annotations

import os
from typing import List, Optional, Callable

from aqt.qt import (
    QApplication,
    QEasingCurve,
    QImageReader,
    QLabel,
    QPixmap,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
    QVBoxLayout,
    QWidget,
)

BUBBLE_STYLE = (
    "background-color: #fff8ee; color: #3b3b3b; border: 1px solid #e8d9c0;"
    "border-radius: 14px; padding: 12px 16px; font-size: 15px;"
)


def _load_scaled_pixmap(path: str, size_px: int) -> Optional[QPixmap]:
    """Load an image and scale it so its longest side is size_px. None if it can't be read."""
    if not os.path.isfile(path):
        return None
    reader = QImageReader(path)
    if not reader.canRead():
        return None
    image = reader.read()
    if image.isNull() or image.width() <= 0 or image.height() <= 0:
        return None
    scale = size_px / max(image.width(), image.height())
    target = QSize(max(1, round(image.width() * scale)), max(1, round(image.height() * scale)))
    return QPixmap.fromImage(image).scaled(
        target, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


class OverlayWindow(QWidget):
    """A frameless transparent window that never takes focus or mouse clicks."""

    def __init__(self, on_closed: Optional[Callable[[], None]] = None) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        mac_always_show = getattr(Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None)
        if mac_always_show is not None:
            self.setAttribute(mac_always_show, True)

        self._on_closed = on_closed
        self._frames: List[QPixmap] = []
        self._frame_index = 0
        self._frame_timer: Optional[QTimer] = None
        self._pos_anim: Optional[QPropertyAnimation] = None
        self._opacity_anim: Optional[QPropertyAnimation] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._label = QLabel(self)
        layout.addWidget(self._label)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.close)

    def show_clap_animation(
        self,
        frame_a_path: str,
        frame_b_path: str,
        size_px: int,
        duration_ms: int,
        frame_interval_ms: int,
    ) -> bool:
        """Alternate between two images (a rudimentary clap) until duration_ms has passed.

        Returns False if either image can't be loaded. Call start_floating() after
        place() to have the window drift upward and fade out while this runs.
        """
        frame_a = _load_scaled_pixmap(frame_a_path, size_px)
        frame_b = _load_scaled_pixmap(frame_b_path, size_px)
        if frame_a is None or frame_b is None:
            return False

        box_size = QSize(
            max(frame_a.width(), frame_b.width()),
            max(frame_a.height(), frame_b.height()),
        )
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setFixedSize(box_size)

        self._frames = [frame_a, frame_b]
        self._frame_index = 0
        self._label.setPixmap(self._frames[0])

        self._frame_timer = QTimer(self)
        self._frame_timer.timeout.connect(self._advance_frame)
        self._frame_timer.start(max(1, frame_interval_ms))

        self._timer.start(duration_ms)
        return True

    def _advance_frame(self) -> None:
        self._frame_index = 1 - self._frame_index
        self._label.setPixmap(self._frames[self._frame_index])

    def start_floating(self, float_px: int, duration_ms: int) -> None:
        """Drift upward by float_px and fade out, over duration_ms. Call after place()."""
        start_pos = self.pos()
        end_pos = QPoint(start_pos.x(), start_pos.y() - float_px)

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.setDuration(duration_ms)
        self._pos_anim.setStartValue(start_pos)
        self._pos_anim.setEndValue(end_pos)
        self._pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._pos_anim.start()

        # Hold fully visible for the first bit, then fade out by the end.
        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._opacity_anim.setDuration(duration_ms)
        self._opacity_anim.setStartValue(1.0)
        self._opacity_anim.setKeyValueAt(0.55, 1.0)
        self._opacity_anim.setEndValue(0.0)
        self._opacity_anim.start()

    def show_message(self, text: str, duration_ms: int) -> None:
        self._label.setStyleSheet(BUBBLE_STYLE)
        self._label.setWordWrap(True)
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setText(text)
        self._label.setFixedWidth(280)
        self._label.adjustSize()
        self._timer.start(duration_ms)

        # Stay fully visible, then fade out over the last stretch (up to 0.8s).
        fade_ms = min(800, duration_ms * 0.4)
        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._opacity_anim.setDuration(duration_ms)
        self._opacity_anim.setStartValue(1.0)
        self._opacity_anim.setKeyValueAt(1 - fade_ms / duration_ms, 1.0)
        self._opacity_anim.setEndValue(0.0)
        self._opacity_anim.start()

    def place(self, screen: object, corner: str, margin: int) -> None:
        """Move into a corner of the given screen's usable area."""
        screen = screen or QApplication.primaryScreen()
        area = screen.availableGeometry()
        self.adjustSize()
        width, height = self.width(), self.height()
        x = area.right() - width - margin if "right" in corner else area.left() + margin
        y = area.bottom() - height - margin if "bottom" in corner else area.top() + margin
        self.move(x, y)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if self._frame_timer is not None:
            self._frame_timer.stop()
        if self._pos_anim is not None:
            self._pos_anim.stop()
        if self._opacity_anim is not None:
            self._opacity_anim.stop()
        callback, self._on_closed = self._on_closed, None
        if callback is not None:
            callback()
        super().closeEvent(event)
