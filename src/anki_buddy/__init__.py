"""Anki Buddy: an Anki add-on that celebrates good review streaks with a cat animation."""
try:
    from aqt import mw
except ImportError:  # imported outside Anki, e.g. by the unit tests
    mw = None

if mw is not None:
    from . import addon  # noqa: F401
