"""Anki wiring for Anki Buddy: hooks, Tools menu, overlay lifecycle."""
from __future__ import annotations

import functools
import os
import traceback
from typing import Any, Callable, Dict, Optional, Tuple

from aqt import gui_hooks, mw
from aqt.qt import QAction
from aqt.utils import tooltip

from . import logic
from .overlay import OverlayWindow

ADDON_DIR = os.path.dirname(os.path.abspath(__file__))

_cfg = logic.merge_config(None)
_tracker = logic.Tracker(_cfg)
_overlay: Optional[OverlayWindow] = None
# (card id, card type) captured when the question appeared. By the time the
# answer hook runs, Anki has already moved the card on (e.g. new -> learning).
_last_shown: Optional[Tuple[int, int]] = None
_quiet_action: Optional[QAction] = None


def _log(message: str) -> None:
    print(f"[anki_buddy] {message}")


def _safe(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Never let a bug here interrupt his studying with an error dialog."""

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except Exception:
            traceback.print_exc()
            return None

    return wrapper


@_safe
def _reload_config(*_args: Any) -> None:
    global _cfg
    _cfg = logic.merge_config(mw.addonManager.getConfig(__name__))
    _tracker.set_config(_cfg)
    if _quiet_action is not None:
        _quiet_action.setChecked(bool(_cfg["quiet_mode"]))


def _clear_overlay() -> None:
    global _overlay
    _overlay = None


def _present(
    kind: str,
    message: Optional[str] = None,
    pair: Optional[Dict[str, str]] = None,
    corner: Optional[str] = None,
) -> Optional[str]:
    """Show the overlay. Returns an error string if nothing could be shown."""
    global _overlay
    if _overlay is not None:
        return "An overlay is already showing."

    window = OverlayWindow(on_closed=_clear_overlay)
    if kind == "celebrate":
        pair = pair or _cfg["animation_pairs"][0]
        frame_a = os.path.join(ADDON_DIR, pair["frame_a"])
        frame_b = os.path.join(ADDON_DIR, pair["frame_b"])
        if not window.show_clap_animation(
            frame_a,
            frame_b,
            _cfg["overlay_size_px"],
            _cfg["animation_duration_ms"],
            _cfg["animation_frame_interval_ms"],
        ):
            window.deleteLater()
            return f"Couldn't load animation frames for '{pair['name']}': {frame_a} / {frame_b}"
        corner = corner or logic.CELEBRATE_CORNERS[0]
    else:
        window.show_message(message or "", _cfg["message_duration_ms"])
        corner = _cfg["overlay_corner"]

    window.place(mw.screen(), corner, _cfg["overlay_margin_px"])
    if kind == "celebrate":
        window.start_floating(_cfg["animation_float_px"], _cfg["animation_duration_ms"])
    _overlay = window
    window.show()
    return None


# --- Hooks -----------------------------------------------------------------


@_safe
def _on_question(card: Any) -> None:
    global _last_shown
    _last_shown = (card.id, card.type)


@_safe
def _on_answer(_reviewer: Any, card: Any, ease: int) -> None:
    if _last_shown is not None and _last_shown[0] == card.id:
        card_type = _last_shown[1]
    else:
        card_type = card.type
    trigger = _tracker.record(ease, card_type)
    if trigger is None:
        return
    error = _present(trigger.kind, trigger.message, trigger.pair, trigger.corner)
    if error:
        _log(error)


@_safe
def _on_state_change(new_state: str, _old_state: str) -> None:
    if new_state == "review":
        _tracker.reset_session()


# --- Tools menu ------------------------------------------------------------


@_safe
def _toggle_quiet(checked: bool = False) -> None:
    raw = mw.addonManager.getConfig(__name__) or {}
    raw["quiet_mode"] = bool(checked)
    mw.addonManager.writeConfig(__name__, raw)
    _reload_config()
    tooltip("Anki Buddy: quiet mode on" if checked else "Anki Buddy: quiet mode off")


@_safe
def _preview_clap(*_args: Any) -> None:
    error = _present("celebrate", pair=_tracker.pick_pair(), corner=_tracker.pick_corner())
    if error:
        tooltip(error)


@_safe
def _preview_message(*_args: Any) -> None:
    error = _present("support", _tracker.pick_message())
    if error:
        tooltip(error)


def _add_action(menu: Any, text: str, handler: Callable[..., Any]) -> QAction:
    action = QAction(text, mw)
    action.triggered.connect(handler)
    menu.addAction(action)
    return action


def _setup_menu() -> None:
    global _quiet_action
    menu = mw.form.menuTools.addMenu("Anki Buddy")
    _quiet_action = _add_action(menu, "Quiet mode (no popups)", _toggle_quiet)
    _quiet_action.setCheckable(True)
    _quiet_action.setChecked(bool(_cfg["quiet_mode"]))
    menu.addSeparator()
    _add_action(menu, "Preview the clap", _preview_clap)
    _add_action(menu, "Preview an encouraging message", _preview_message)


def _init() -> None:
    _setup_menu()
    _reload_config()
    gui_hooks.reviewer_did_show_question.append(_on_question)
    gui_hooks.reviewer_did_answer_card.append(_on_answer)
    gui_hooks.state_did_change.append(_on_state_change)
    mw.addonManager.setConfigUpdatedAction(__name__, _reload_config)


_init()
