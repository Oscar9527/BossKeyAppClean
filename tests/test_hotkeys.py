import unittest

import win32con

from bosskey.hotkeys import HotkeyService
from bosskey.models import HotkeyConfig


class HotkeyTests(unittest.TestCase):
    def test_function_key_parsing(self):
        modifiers, vk_code = HotkeyService.validate_spec(HotkeyConfig(ctrl=True, alt=False, shift=True, char="F11"))

        self.assertEqual(modifiers, win32con.MOD_CONTROL | win32con.MOD_SHIFT)
        self.assertEqual(vk_code, win32con.VK_F11)

    def test_single_character_parsing(self):
        modifiers, vk_code = HotkeyService.validate_spec(HotkeyConfig(ctrl=False, alt=True, shift=False, char="A"))

        self.assertEqual(modifiers, win32con.MOD_ALT)
        self.assertEqual(vk_code, ord("A"))

    def test_invalid_hotkey_raises(self):
        with self.assertRaises(ValueError):
            HotkeyService.validate_spec(HotkeyConfig(char="F99"))


if __name__ == "__main__":
    unittest.main()
