import json
import pathlib
import random
import unittest

from anki_buddy import logic
from anki_buddy.logic import AGAIN, CARD_LEARNING, CARD_NEW, CARD_REVIEW, EASY, GOOD, HARD

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, minutes):
        self.t += minutes * 60


def make(**overrides):
    clock = Clock()
    tracker = logic.Tracker(logic.merge_config(overrides), clock=clock, rng=random.Random(0))
    return tracker, clock


def feed(tracker, answers, card_type=CARD_REVIEW):
    return [tracker.record(ease, card_type) for ease in answers]


class CelebrateTests(unittest.TestCase):
    def test_streak_triggers_and_resets(self):
        t, _ = make(celebrate_streak=3)
        results = feed(t, [GOOD, EASY, GOOD])
        self.assertEqual([r and r.kind for r in results], [None, None, "celebrate"])
        # streak restarted, so two more are not enough
        self.assertEqual(feed(t, [GOOD, GOOD]), [None, None])

    def test_hard_and_again_break_the_streak(self):
        t, _ = make(celebrate_streak=3)
        self.assertEqual(feed(t, [GOOD, GOOD, HARD, GOOD, GOOD]), [None] * 5)
        self.assertEqual(feed(t, [GOOD])[0].kind, "celebrate")
        t, _ = make(celebrate_streak=3)
        self.assertEqual(feed(t, [GOOD, GOOD, AGAIN, GOOD, GOOD]), [None] * 5)

    def test_counts_new_and_learning_cards(self):
        t, _ = make(celebrate_streak=3)
        results = feed(t, [GOOD, GOOD, GOOD], card_type=CARD_NEW)
        self.assertEqual(results[-1].kind, "celebrate")

    def test_cooldown(self):
        t, clock = make(celebrate_streak=2, celebrate_cooldown_minutes=10)
        self.assertEqual(feed(t, [GOOD, GOOD])[-1].kind, "celebrate")
        self.assertEqual(feed(t, [GOOD, GOOD]), [None, None])  # still cooling down
        clock.advance(11)
        self.assertEqual(feed(t, [GOOD, GOOD])[-1].kind, "celebrate")

    def test_celebrate_disabled(self):
        t, _ = make(celebrate_streak=2, celebrate_enabled=False)
        self.assertEqual(feed(t, [GOOD] * 6), [None] * 6)


class SupportTests(unittest.TestCase):
    def test_triggers_when_window_is_full_and_bad(self):
        t, _ = make(support_window=4, support_again_ratio=0.5)
        results = feed(t, [AGAIN, AGAIN, GOOD, GOOD])
        self.assertEqual([r is not None for r in results], [False, False, False, True])
        self.assertEqual(results[-1].kind, "support")
        self.assertIn(results[-1].message, logic.DEFAULT_MESSAGES)

    def test_needs_a_full_window(self):
        t, _ = make(support_window=6)
        self.assertEqual(feed(t, [AGAIN] * 5), [None] * 5)

    def test_ignores_new_and_learning_cards(self):
        t, _ = make(support_window=4)
        self.assertEqual(feed(t, [AGAIN] * 10, card_type=CARD_NEW), [None] * 10)
        self.assertEqual(feed(t, [AGAIN] * 10, card_type=CARD_LEARNING), [None] * 10)

    def test_window_clears_after_firing(self):
        t, clock = make(support_window=4, support_cooldown_minutes=30)
        self.assertEqual(feed(t, [AGAIN] * 4)[-1].kind, "support")
        clock.advance(31)
        self.assertEqual(feed(t, [AGAIN] * 3), [None] * 3)  # window refilling
        self.assertEqual(feed(t, [AGAIN])[0].kind, "support")

    def test_cooldown_then_fires_if_still_struggling(self):
        t, clock = make(support_window=4, support_cooldown_minutes=30)
        feed(t, [AGAIN] * 4)
        self.assertEqual(feed(t, [AGAIN] * 4), [None] * 4)  # window full again, but cooling down
        clock.advance(31)
        self.assertEqual(feed(t, [AGAIN])[0].kind, "support")

    def test_celebration_wins_and_clears_the_window(self):
        t, _ = make(celebrate_streak=2, support_window=4, support_again_ratio=0.5)
        results = feed(t, [AGAIN, AGAIN, GOOD, GOOD])
        self.assertEqual(results[-1].kind, "celebrate")
        self.assertEqual(feed(t, [AGAIN])[0], None)  # window was cleared

    def test_support_disabled(self):
        t, _ = make(support_window=4, support_enabled=False)
        self.assertEqual(feed(t, [AGAIN] * 8), [None] * 8)


class SwitchTests(unittest.TestCase):
    def test_quiet_mode_and_enabled_suppress_everything(self):
        for override in ({"quiet_mode": True}, {"enabled": False}):
            t, _ = make(celebrate_streak=2, support_window=4, **override)
            self.assertEqual(feed(t, [GOOD] * 4), [None] * 4)
            self.assertEqual(feed(t, [AGAIN] * 6), [None] * 6)

    def test_no_late_celebration_after_quiet_mode_ends(self):
        t, _ = make(celebrate_streak=3, quiet_mode=True)
        feed(t, [GOOD] * 10)
        t.set_config(logic.merge_config({"celebrate_streak": 3, "quiet_mode": False}))
        self.assertIsNone(t.record(GOOD, CARD_REVIEW))

    def test_reset_session_forgets_recent_answers(self):
        t, _ = make(celebrate_streak=3)
        feed(t, [GOOD, GOOD])
        t.reset_session()
        self.assertIsNone(t.record(GOOD, CARD_REVIEW))

    def test_shrinking_the_window_keeps_latest_answers(self):
        t, _ = make(support_window=6)
        feed(t, [GOOD, GOOD, GOOD, AGAIN, AGAIN, AGAIN][:5])
        t.set_config(logic.merge_config({"support_window": 3, "support_again_ratio": 0.6}))
        self.assertEqual(t.record(AGAIN, CARD_REVIEW).kind, "support")


class MessageTests(unittest.TestCase):
    def test_no_immediate_repeats(self):
        t, _ = make()
        picks = [t.pick_message() for _ in range(60)]
        self.assertTrue(all(a != b for a, b in zip(picks, picks[1:])))

    def test_single_message_pool(self):
        t, _ = make(support_messages=["Only one."])
        self.assertEqual({t.pick_message() for _ in range(5)}, {"Only one."})


class AnimationPairTests(unittest.TestCase):
    PAIRS = [
        {"name": "cat", "frame_a": "a1.png", "frame_b": "b1.png"},
        {"name": "friend", "frame_a": "a2.png", "frame_b": "b2.png"},
    ]

    def test_celebrate_trigger_carries_a_pair_and_a_bottom_corner(self):
        t, _ = make(celebrate_streak=1, animation_pairs=self.PAIRS)
        trigger = t.record(GOOD, CARD_REVIEW)
        self.assertEqual(trigger.kind, "celebrate")
        self.assertIn(trigger.pair["name"], {"cat", "friend"})
        self.assertIn(trigger.corner, logic.CELEBRATE_CORNERS)

    def test_no_immediate_repeat_pair_when_multiple_configured(self):
        t, _ = make(animation_pairs=self.PAIRS)
        picks = [t.pick_pair()["name"] for _ in range(60)]
        self.assertTrue(all(a != b for a, b in zip(picks, picks[1:])))

    def test_single_pair_always_returned(self):
        t, _ = make(animation_pairs=self.PAIRS[:1])
        self.assertTrue(all(t.pick_pair()["name"] == "cat" for _ in range(5)))

    def test_active_pairs_restricts_the_choices(self):
        t, _ = make(animation_pairs=self.PAIRS, active_pairs=["friend"])
        self.assertTrue(all(t.pick_pair()["name"] == "friend" for _ in range(20)))

    def test_empty_active_pairs_means_use_all(self):
        t, _ = make(animation_pairs=self.PAIRS, active_pairs=[])
        names = {t.pick_pair()["name"] for _ in range(40)}
        self.assertEqual(names, {"cat", "friend"})

    def test_pick_corner_only_returns_bottom_corners(self):
        t, _ = make()
        corners = {t.pick_corner() for _ in range(40)}
        self.assertTrue(corners <= set(logic.CELEBRATE_CORNERS))
        self.assertEqual(corners, set(logic.CELEBRATE_CORNERS))  # both show up eventually


class ConfigTests(unittest.TestCase):
    def test_bad_values_fall_back_or_clamp(self):
        cfg = logic.merge_config(
            {
                "celebrate_streak": -5,
                "support_again_ratio": 7,
                "overlay_corner": "middle",
                "support_messages": [],
                "enabled": "yes",
                "overlay_size_px": "big",
                "bogus": 1,
            }
        )
        self.assertEqual(cfg["celebrate_streak"], 1)
        self.assertEqual(cfg["support_again_ratio"], 1.0)
        self.assertEqual(cfg["overlay_corner"], "bottom_right")
        self.assertEqual(cfg["support_messages"], logic.DEFAULT_MESSAGES)
        self.assertIs(cfg["enabled"], True)
        self.assertEqual(cfg["overlay_size_px"], 200)
        self.assertNotIn("bogus", cfg)

    def test_none_gives_defaults(self):
        self.assertEqual(logic.merge_config(None), logic.DEFAULTS)

    def test_config_json_matches_defaults(self):
        shipped = json.loads((ROOT / "anki_buddy" / "config.json").read_text())
        self.assertEqual(shipped, logic.DEFAULTS)

    def test_invalid_pairs_fall_back_to_the_default_cat_pair(self):
        for bad in (
            "not a list",
            [],
            [{"name": "cat"}],  # missing frames
            [{"name": "", "frame_a": "a.png", "frame_b": "b.png"}],  # blank name
            [{"frame_a": "a.png", "frame_b": "b.png"}],  # no name at all
            ["just a string"],
        ):
            cfg = logic.merge_config({"animation_pairs": bad})
            self.assertEqual(cfg["animation_pairs"], logic.DEFAULT_PAIRS)

    def test_pairs_are_cleaned_and_deduped_by_name(self):
        cfg = logic.merge_config(
            {
                "animation_pairs": [
                    {"name": " cat ", "frame_a": " a1.png ", "frame_b": " b1.png "},
                    {"name": "bogus", "frame_a": "", "frame_b": "b2.png"},  # dropped
                    {"name": "cat", "frame_a": "a3.png", "frame_b": "b3.png"},  # dup name, dropped
                ]
            }
        )
        self.assertEqual(
            cfg["animation_pairs"],
            [{"name": "cat", "frame_a": "a1.png", "frame_b": "b1.png"}],
        )

    def test_active_pairs_keeps_only_known_names_and_drops_duplicates(self):
        pairs = [
            {"name": "cat", "frame_a": "a1.png", "frame_b": "b1.png"},
            {"name": "friend", "frame_a": "a2.png", "frame_b": "b2.png"},
        ]
        cfg = logic.merge_config(
            {"animation_pairs": pairs, "active_pairs": ["friend", "nope", "friend", "cat"]}
        )
        self.assertEqual(cfg["active_pairs"], ["friend", "cat"])

    def test_active_pairs_defaults_to_empty_meaning_all(self):
        cfg = logic.merge_config(None)
        self.assertEqual(cfg["active_pairs"], [])


if __name__ == "__main__":
    unittest.main()
