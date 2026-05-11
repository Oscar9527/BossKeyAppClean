import unittest

from bosskey.models import AppConfig
from bosskey.settings_preview import build_preview_signature, compute_dragged_background_position


def background_positions_dict(config):
    positions = config.ad_display.background_element_positions
    return {
        "title": {"x": positions.title.x, "y": positions.title.y},
        "marquee": {"x": positions.marquee.x, "y": positions.marquee.y},
        "animation": {"x": positions.animation.x, "y": positions.animation.y},
        "badge": {"x": positions.badge.x, "y": positions.badge.y},
        "ad_tag": {"x": positions.ad_tag.x, "y": positions.ad_tag.y},
        "countdown": {"x": positions.countdown.x, "y": positions.countdown.y},
    }


class SettingsPreviewTests(unittest.TestCase):
    def test_preview_signature_ignores_non_preview_fields(self):
        config = AppConfig()
        positions = background_positions_dict(config)
        base_signature = build_preview_signature(config, positions, (720, 240), 3, 2)

        config.target.process_name = "notepad.exe"
        config.target.window_title = "Notes"
        config.boss_key.char = "F9"
        config.disguise_hotkey.char = "F10"

        changed_signature = build_preview_signature(config, positions, (720, 240), 3, 2)
        self.assertEqual(base_signature, changed_signature)

    def test_dragged_position_clamps_and_preserves_marquee_x(self):
        updated = compute_dragged_background_position(
            "marquee",
            event_x=500,
            event_y=-20,
            drag_origin=(10, 5),
            background_bounds=(10, 20, 210, 120),
            bbox=(60, 40, 180, 64),
            current_position={"x": 0.03, "y": 0.58},
        )

        self.assertEqual(updated["x"], 0.03)
        self.assertEqual(updated["y"], 0.0)

    def test_dragged_animation_position_uses_center_clamp(self):
        updated = compute_dragged_background_position(
            "animation",
            event_x=500,
            event_y=500,
            drag_origin=(0, 0),
            background_bounds=(10, 20, 210, 120),
            bbox=(80, 50, 140, 90),
            current_position={"x": 0.5, "y": 0.78},
        )

        self.assertEqual(updated["x"], 0.85)
        self.assertEqual(updated["y"], 0.8)


if __name__ == "__main__":
    unittest.main()
