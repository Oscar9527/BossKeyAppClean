import unittest

from bosskey.ad_renderer import build_crop_signature, build_image_render_key
from bosskey.models import ImageCropPresetConfig
from bosskey.utils import compute_cover_size, compute_visible_cover_crop_box


class AdRendererTests(unittest.TestCase):
    def test_image_render_key_reuses_same_inputs(self):
        preset = ImageCropPresetConfig(focus_x=0.25, focus_y=0.6, zoom=1.8, ratio_width=16, ratio_height=9)
        crop_signature = build_crop_signature(preset)

        first_key = build_image_render_key("assets/ads/a.jpg", "background", (720, 180, 864, 216), (16, 9), crop_signature)
        second_key = build_image_render_key("assets/ads/a.jpg", "background", (720, 180, 864, 216), (16, 9), crop_signature)

        self.assertEqual(first_key, second_key)

    def test_image_render_key_changes_when_layout_size_or_crop_changes(self):
        preset = ImageCropPresetConfig(focus_x=0.25, focus_y=0.6, zoom=1.8, ratio_width=16, ratio_height=9)
        other_preset = ImageCropPresetConfig(focus_x=0.5, focus_y=0.6, zoom=1.8, ratio_width=16, ratio_height=9)

        base_key = build_image_render_key(
            "assets/ads/a.jpg",
            "background",
            (720, 180, 864, 216),
            (16, 9),
            build_crop_signature(preset),
        )

        self.assertNotEqual(
            base_key,
            build_image_render_key("assets/ads/a.jpg", "card", (180, 105), (12, 7), build_crop_signature(preset)),
        )
        self.assertNotEqual(
            base_key,
            build_image_render_key("assets/ads/a.jpg", "background", (800, 180, 864, 216), (16, 9), build_crop_signature(preset)),
        )
        self.assertNotEqual(
            base_key,
            build_image_render_key("assets/ads/a.jpg", "background", (720, 180, 864, 216), (16, 9), build_crop_signature(other_preset)),
        )

    def test_visible_cover_crop_box_matches_full_image_when_no_overflow(self):
        visible_box = compute_visible_cover_crop_box(
            (1600, 900),
            (720, 240),
            (3, 1),
            focus_x=0.5,
            focus_y=0.5,
            zoom=1.0,
        )
        self.assertEqual(visible_box, (0, 184, 1600, 717))

    def test_visible_cover_crop_box_shifts_with_focus_when_cover_overflows(self):
        cover_width, cover_height = compute_cover_size(720, 240, 16, 9)
        self.assertEqual((cover_width, cover_height), (720, 405))

        top_box = compute_visible_cover_crop_box(
            (1600, 900),
            (720, 240),
            (16, 9),
            focus_x=0.5,
            focus_y=0.0,
            zoom=1.0,
        )
        bottom_box = compute_visible_cover_crop_box(
            (1600, 900),
            (720, 240),
            (16, 9),
            focus_x=0.5,
            focus_y=1.0,
            zoom=1.0,
        )

        self.assertEqual(top_box, (0, 0, 1600, 533))
        self.assertEqual(bottom_box, (0, 367, 1600, 900))


if __name__ == "__main__":
    unittest.main()
