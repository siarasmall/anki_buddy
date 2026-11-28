"""Trigger logic for Anki Buddy.

Deliberately free of Anki and Qt imports so it can be unit tested with plain
Python. addon.py feeds it every answered card; it decides when to celebrate
and when to offer a supportive message.
"""
from __future__ import annotations

import random
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Deque, Dict, Optional

# Anki's answer buttons (the "ease" passed to the answer hook).
AGAIN, HARD, GOOD, EASY = 1, 2, 3, 4

# Anki's card types (card.type).
CARD_NEW, CARD_LEARNING, CARD_REVIEW, CARD_RELEARNING = 0, 1, 2, 3

CORNERS = ("bottom_right", "bottom_left", "top_right", "top_left")

# The celebration always floats up from a bottom corner, chosen at random each time.
CELEBRATE_CORNERS = ("bottom_right", "bottom_left")

DEFAULT_MESSAGES = [
    "You got this!",
    "Tough batch. Keep going.",
    "Misses are how it sticks.",
    "Hang in there.",
    "Quick break? Then back at it.",
    "Shake it off. Next card.",
]

# The built-in cat frames, used whenever the config has no valid pairs of its own.
DEFAULT_PAIRS = [
    {
        "name": "cat",
        "frame_a": "assets/anki_buddy_a.png",
        "frame_b": "assets/anki_buddy_b.png",
    }
]

# Keep in sync with config.json.
DEFAULTS: Dict[str, Any] = {
    "enabled": True,
    "quiet_mode": False,
    "celebrate_enabled": True,
    "celebrate_streak": 8,
    "celebrate_cooldown_minutes": 10,
    "support_enabled": True,
    "support_window": 12,
    "support_again_ratio": 0.5,
    "support_cooldown_minutes": 30,
    "support_messages": DEFAULT_MESSAGES,
    "overlay_corner": "bottom_right",
    "overlay_margin_px": 24,
    "overlay_size_px": 200,
    "animation_pairs": DEFAULT_PAIRS,
    "active_pairs": [],
    "animation_duration_ms": 3000,
    "animation_frame_interval_ms": 150,
    "animation_float_px": 220,
    "message_duration_ms": 6000,
}

_BOOLS = ("enabled", "quiet_mode", "celebrate_enabled", "support_enabled")

# key, min, max, type
_NUMERIC = (
    ("celebrate_streak", 1, 200, int),
    ("celebrate_cooldown_minutes", 0, 240, float),
    ("support_window", 3, 100, int),
    ("support_again_ratio", 0.1, 1.0, float),
    ("support_cooldown_minutes", 0, 480, float),
    ("overlay_margin_px", 0, 500, int),
    ("overlay_size_px", 60, 800, int),
    ("animation_duration_ms", 500, 30000, int),
    ("animation_frame_interval_ms", 50, 2000, int),
    ("animation_float_px", 40, 800, int),
    ("message_duration_ms", 1000, 60000, int),
)


def _clamped(value: Any, default: Any, lo: Any, hi: Any, cast: Callable[[Any], Any]) -> Any:
    try:
        number = cast(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, number))


def merge_config(user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Return a complete, validated config. Missing or bad values fall back to defaults."""
    user = user or {}
    cfg = dict(DEFAULTS)
    cfg["support_messages"] = list(DEFAULT_MESSAGES)

    for key in _BOOLS:
        if isinstance(user.get(key), bool):
            cfg[key] = user[key]

    for key, lo, hi, cast in _NUMERIC:
        if key in user:
            cfg[key] = _clamped(user[key], DEFAULTS[key], lo, hi, cast)

    if user.get("overlay_corner") in CORNERS:
        cfg["overlay_corner"] = user["overlay_corner"]

    messages = user.get("support_messages")
    if isinstance(messages, list):
        cleaned = [m.strip() for m in messages if isinstance(m, str) and m.strip()]
        if cleaned:
            cfg["support_messages"] = cleaned

    cfg["animation_pairs"] = [dict(p) for p in DEFAULT_PAIRS]
    pairs = user.get("animation_pairs")
    if isinstance(pairs, list):
        cleaned_pairs = []
        seen_names = set()
        for pair in pairs:
            cleaned_pair = _clean_pair(pair)
            if cleaned_pair is None or cleaned_pair["name"] in seen_names:
                continue
            seen_names.add(cleaned_pair["name"])
            cleaned_pairs.append(cleaned_pair)
        if cleaned_pairs:
            cfg["animation_pairs"] = cleaned_pairs

    valid_names = {pair["name"] for pair in cfg["animation_pairs"]}
    active = user.get("active_pairs")
    cfg["active_pairs"] = []
    if isinstance(active, list):
        seen_active = set()
        for name in active:
            if isinstance(name, str) and name.strip() in valid_names and name.strip() not in seen_active:
                seen_active.add(name.strip())
                cfg["active_pairs"].append(name.strip())

    return cfg


def _clean_pair(pair: Any) -> Optional[Dict[str, str]]:
    """Validate one {name, frame_a, frame_b} entry from animation_pairs, or None."""
    if not isinstance(pair, dict):
        return None
    name = pair.get("name")
    frame_a = pair.get("frame_a")
    frame_b = pair.get("frame_b")
    if not (isinstance(name, str) and name.strip()):
        return None
    if not (isinstance(frame_a, str) and frame_a.strip()):
        return None
    if not (isinstance(frame_b, str) and frame_b.strip()):
        return None
    return {"name": name.strip(), "frame_a": frame_a.strip(), "frame_b": frame_b.strip()}


@dataclass(frozen=True)
class Trigger:
    kind: str  # "celebrate" or "support"
    message: Optional[str] = None
    pair: Optional[Dict[str, str]] = None  # set for "celebrate": {name, frame_a, frame_b}
    corner: Optional[str] = None  # set for "celebrate": one of CELEBRATE_CORNERS


class Tracker:
    """Watches answers and says when to celebrate or encourage.

    Celebrate: `celebrate_streak` Good/Easy answers in a row (any card type).
    Support:   in the last `support_window` *review* cards, at least
               `support_again_ratio` were Again. New and learning cards are
               ignored here because failing them is normal.
    """

    def __init__(
        self,
        config: Dict[str, Any],
        clock: Callable[[], float] = time.monotonic,
        rng: Optional[random.Random] = None,
    ) -> None:
        self._cfg = config
        self._clock = clock
        self._rng = rng or random.Random()
        self._streak = 0
        self._lapses: Deque[bool] = deque(maxlen=config["support_window"])
        self._last_celebrate: Optional[float] = None
        self._last_support: Optional[float] = None
        self._last_message: Optional[str] = None
        self._last_pair: Optional[str] = None

    def set_config(self, config: Dict[str, Any]) -> None:
        self._cfg = config
        self._lapses = deque(self._lapses, maxlen=config["support_window"])

    def reset_session(self) -> None:
        """Forget recent answers (cooldowns are kept). Call when a review session starts."""
        self._streak = 0
        self._lapses.clear()

    def record(self, ease: int, card_type: int) -> Optional[Trigger]:
        cfg = self._cfg

        self._streak = self._streak + 1 if ease >= GOOD else 0
        if card_type == CARD_REVIEW:
            self._lapses.append(ease == AGAIN)

        # Hitting the streak target always restarts the streak, even if nothing
        # is shown (cooldown, quiet mode), so celebrations never fire late.
        streak_hit = self._streak >= cfg["celebrate_streak"]
        if streak_hit:
            self._streak = 0

        if not cfg["enabled"] or cfg["quiet_mode"]:
            return None

        now = self._clock()

        if (
            streak_hit
            and cfg["celebrate_enabled"]
            and self._cooled(self._last_celebrate, cfg["celebrate_cooldown_minutes"], now)
        ):
            self._last_celebrate = now
            self._lapses.clear()
            return Trigger("celebrate", pair=self.pick_pair(), corner=self.pick_corner())

        if (
            cfg["support_enabled"]
            and self._support_needed()
            and self._cooled(self._last_support, cfg["support_cooldown_minutes"], now)
        ):
            self._last_support = now
            self._lapses.clear()
            self._streak = 0
            return Trigger("support", self.pick_message())

        return None

    def pick_message(self) -> str:
        pool = self._cfg["support_messages"]
        choices = [m for m in pool if m != self._last_message] or pool
        message = self._rng.choice(choices)
        self._last_message = message
        return message

    def pick_pair(self) -> Dict[str, str]:
        """Pick a configured {name, frame_a, frame_b}, avoiding an immediate repeat."""
        pairs = self._cfg["animation_pairs"]
        active_names = set(self._cfg["active_pairs"])
        candidates = [p for p in pairs if p["name"] in active_names] if active_names else pairs
        candidates = candidates or pairs
        choices = [p for p in candidates if p["name"] != self._last_pair] or candidates
        pair = self._rng.choice(choices)
        self._last_pair = pair["name"]
        return pair

    def pick_corner(self) -> str:
        """Pick a random bottom corner for the celebration to float up from."""
        return self._rng.choice(CELEBRATE_CORNERS)

    def _support_needed(self) -> bool:
        window = self._lapses
        if window.maxlen is None or len(window) < window.maxlen:
            return False
        return sum(window) / len(window) >= self._cfg["support_again_ratio"]

    @staticmethod
    def _cooled(last: Optional[float], minutes: float, now: float) -> bool:
        return last is None or now - last >= minutes * 60
