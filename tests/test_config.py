import json
import os
import tempfile
import unittest

from bosskey.config import apply_profile_snapshot, build_runtime_config, load_config, save_config
from bosskey.models import AppConfig


class ConfigTests(unittest.TestCase):
    def test_old_config_migrates_and_roundtrips(self):
        raw_config = {
            "target_process_name": "chrome.exe",
            "target_window_title": "bilibili",
            "target_window_class": "Chrome_WidgetWin_1",
            "target_pid": 12345,
            "ad_title": "test ad",
            "ad_text": "scrolling text",
            "animation_text": "gift",
            "ad_display": {
                "layout_mode": "background",
                "marquee_enabled": True,
                "animation_enabled": True,
                "background_image_ratio": {"width": 16, "height": 9},
            },
            "text_style": {
                "rainbow_colors": "#FF0000, #00FF00",
            },
            "ad_images": ["missing-file.jpg"],
            "ad_image_crops": {
                "assets/ads/images.jpg": {
                    "background": {"focus_x": 0.25, "focus_y": 0.4, "zoom": 1.8},
                    "card": {"focus_x": 0.7, "focus_y": 0.55, "zoom": 2.2, "ratio_width": 1, "ratio_height": 1},
                }
            },
            "disguise_hotkey": {"ctrl": True, "alt": False, "shift": True, "char": "F11"},
            "boss_key": {"ctrl": True, "alt": False, "shift": True, "char": "F12"},
            "auto_mute_on_hide": True,
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, "config.json")
            with open(config_path, "w", encoding="utf-8") as handle:
                json.dump(raw_config, handle, ensure_ascii=False)

            config = load_config(config_path)
            self.assertIsInstance(config, AppConfig)
            self.assertEqual(config.config_version, 2)
            self.assertEqual(config.target.process_name, "chrome.exe")
            self.assertEqual(config.target.pid, 12345)
            self.assertEqual(config.text_style.rainbow_colors, ["#FF0000", "#00FF00"])
            self.assertEqual(config.ad_display.background_image_ratio.width, 16)
            self.assertEqual(config.ad_display.background_image_ratio.height, 9)
            self.assertEqual([os.path.normpath(path) for path in config.ad_images], [os.path.normpath("assets/ads/images.jpg")])
            crop_key = os.path.normpath("assets/ads/images.jpg")
            self.assertIn(crop_key, config.ad_image_crops)
            self.assertAlmostEqual(config.ad_image_crops[crop_key].background.focus_x, 0.25)
            self.assertAlmostEqual(config.ad_image_crops[crop_key].card.zoom, 2.2)
            self.assertEqual(config.ad_image_crops[crop_key].card.ratio_width, 1)
            self.assertEqual(config.ad_image_crops[crop_key].card.ratio_height, 1)
            self.assertTrue(config.ad_display.border_flash_enabled)
            self.assertEqual(config.enhancement_style.cta.block_height, 34)
            self.assertAlmostEqual(config.ad_display.background_element_positions.animation.x, 0.50)

            save_config(config, config_path)
            with open(config_path, "r", encoding="utf-8") as handle:
                saved = json.load(handle)

            self.assertEqual(saved["config_version"], 2)
            self.assertEqual(saved["target_process_name"], "chrome.exe")
            self.assertEqual(saved["target_pid"], 12345)
            self.assertIn("ad_display", saved)
            self.assertIn("text_style", saved)
            self.assertIn("ad_image_crops", saved)
            self.assertIn("template_library", saved)
            self.assertIn("profiles", saved)
            self.assertIn("enhancement_style", saved)
            self.assertIn("background_image_ratio", saved["ad_display"])
            self.assertIn("background_element_positions", saved["ad_display"])

    def test_text_only_mode_does_not_force_default_image(self):
        raw_config = {
            "target_process_name": "chrome.exe",
            "ad_display": {"layout_mode": "text_only"},
            "ad_images": ["missing-file.jpg"],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, "config.json")
            with open(config_path, "w", encoding="utf-8") as handle:
                json.dump(raw_config, handle, ensure_ascii=False)

            config = load_config(config_path)

        self.assertEqual(config.ad_display.layout_mode, "text_only")
        self.assertEqual(config.ad_images, [])

    def test_runtime_config_applies_template_overlay_selectively(self):
        raw_config = {
            "ad_title": "base title",
            "ad_text": "base marquee",
            "animation_text": "base animation",
            "ad_display": {"layout_mode": "text_only"},
            "ad_enhancements": {"enabled": False},
            "template_library": {
                "enabled": True,
                "template_id": "flash_sale",
                "apply_text": True,
                "apply_style": False,
                "apply_layout": True,
                "apply_images": False,
                "apply_enhancements": True,
            },
        }

        runtime = build_runtime_config(load_config_from_dict(raw_config))

        self.assertNotEqual(runtime.ad_title, "base title")
        self.assertEqual(runtime.text_style.title_font_family, load_config_from_dict(raw_config).text_style.title_font_family)
        self.assertEqual(runtime.ad_display.layout_mode, "background")
        self.assertTrue(runtime.ad_enhancements.enabled)

    def test_crop_ratio_override_requires_both_width_and_height(self):
        raw_config = {
            "ad_images": ["assets/ads/images.jpg"],
            "ad_image_crops": {
                "assets/ads/images.jpg": {
                    "background": {"ratio_width": 21},
                    "card": {"ratio_width": 4, "ratio_height": 3},
                }
            },
        }

        config = load_config_from_dict(raw_config)
        crop_key = os.path.normpath("assets/ads/images.jpg")

        self.assertIsNone(config.ad_image_crops[crop_key].background.ratio_width)
        self.assertIsNone(config.ad_image_crops[crop_key].background.ratio_height)
        self.assertEqual(config.ad_image_crops[crop_key].card.ratio_width, 4)
        self.assertEqual(config.ad_image_crops[crop_key].card.ratio_height, 3)

    def test_profile_snapshot_restores_profile_payload(self):
        config = load_config_from_dict(
            {
                "ad_title": "base title",
                "ad_text": "base text",
                "profiles": {
                    "enabled": True,
                    "active_profile": "gaming",
                    "items": {
                        "gaming": {
                            "name": "gaming",
                            "payload": {
                                "ad_title": "profile title",
                                "ad_text": "profile text",
                                "ad_display": {"layout_mode": "card"},
                            },
                        }
                    },
                },
            }
        )

        restored = apply_profile_snapshot(config, "gaming")

        self.assertEqual(restored.ad_title, "profile title")
        self.assertEqual(restored.ad_text, "profile text")
        self.assertEqual(restored.ad_display.layout_mode, "card")
        self.assertEqual(restored.profiles.active_profile, "gaming")

    def test_overlay_image_and_hotkey_roundtrip(self):
        raw_config = {
            "overlay_image": {
                "enabled": True,
                "image_path": "assets/ads/images.jpg",
                "fit_mode": "cover",
            },
            "overlay_hotkey": {
                "ctrl": False,
                "alt": True,
                "shift": True,
                "char": "E",
            },
        }

        config = load_config_from_dict(raw_config)

        self.assertTrue(config.overlay_image.enabled)
        self.assertEqual(os.path.normpath(config.overlay_image.image_path), os.path.normpath("assets/ads/images.jpg"))
        self.assertEqual(config.overlay_image.fit_mode, "cover")
        self.assertFalse(config.overlay_hotkey.ctrl)
        self.assertTrue(config.overlay_hotkey.alt)
        self.assertTrue(config.overlay_hotkey.shift)
        self.assertEqual(config.overlay_hotkey.char, "E")

    def test_missing_overlay_image_is_disabled(self):
        config = load_config_from_dict(
            {
                "overlay_image": {
                    "enabled": True,
                    "image_path": "missing-overlay.png",
                    "fit_mode": "contain",
                }
            }
        )

        self.assertFalse(config.overlay_image.enabled)
        self.assertEqual(config.overlay_image.image_path, "")
        self.assertEqual(config.overlay_image.fit_mode, "contain")


def load_config_from_dict(raw_config):
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = os.path.join(temp_dir, "config.json")
        with open(config_path, "w", encoding="utf-8") as handle:
            json.dump(raw_config, handle, ensure_ascii=False)
        return load_config(config_path)


if __name__ == "__main__":
    unittest.main()
