import os
import unittest

import psutil

from bosskey.constants import DEFAULT_AD_FONT
from bosskey.diagnostics import DiagnosticService
from bosskey.hotkeys import HotkeyService
from bosskey.models import AppConfig, HotkeyConfig, TargetWindowConfig, TextStyleConfig, WindowMatch


class FakeHotkeyService:
    def __init__(self, last_error=""):
        self.last_error = last_error

    @staticmethod
    def validate_spec(hotkey_config):
        return HotkeyService.validate_spec(hotkey_config)


class DiagnosticsTests(unittest.TestCase):
    def test_diagnostics_report_missing_resources_and_invalid_hotkeys(self):
        config = AppConfig(
            target=TargetWindowConfig(process_name="definitely_missing_process.exe"),
            ad_images=["missing-file.jpg"],
            disguise_hotkey=HotkeyConfig(char="F99"),
            boss_key=HotkeyConfig(char="F12"),
            text_style=TextStyleConfig(
                title_font_family="MissingFont",
                marquee_font_family="MissingFont",
                animation_font_family="MissingFont",
            ),
        )
        diagnostics = DiagnosticService(
            hotkey_service=FakeHotkeyService(),
            loaded_private_fonts=[],
            font_provider=lambda: set(),
            session_provider=lambda: [],
            window_enumerator=lambda: [],
            window_matcher=lambda app_config: None,
            path_exists=lambda path: False if path.endswith("missing-file.jpg") else os.path.exists(path),
        )

        results = {result.key: result for result in diagnostics.run_checks(config)}

        self.assertEqual(results["target"].status, "error")
        self.assertEqual(results["hotkeys"].status, "error")
        self.assertEqual(results["assets"].status, "error")
        self.assertEqual(results["fonts"].status, "warn")
        self.assertEqual(results["audio"].status, "info")

    def test_audio_warns_when_process_exists_without_sessions(self):
        current_process_name = psutil.Process().name()
        match = WindowMatch(hwnd=1, pid=psutil.Process().pid, process_name=current_process_name, title="当前窗口", class_name="TestWindow")
        config = AppConfig(
            target=TargetWindowConfig(process_name=current_process_name, window_title="当前窗口"),
            disguise_hotkey=HotkeyConfig(char="F11"),
            boss_key=HotkeyConfig(char="F12"),
            text_style=TextStyleConfig(
                title_font_family=DEFAULT_AD_FONT,
                marquee_font_family=DEFAULT_AD_FONT,
                animation_font_family=DEFAULT_AD_FONT,
            ),
        )
        diagnostics = DiagnosticService(
            hotkey_service=FakeHotkeyService(),
            loaded_private_fonts=[],
            font_provider=lambda: {DEFAULT_AD_FONT},
            session_provider=lambda: [],
            window_enumerator=lambda: [match],
            window_matcher=lambda app_config: match,
        )

        results = {result.key: result for result in diagnostics.run_checks(config)}

        self.assertEqual(results["target"].status, "ok")
        self.assertEqual(results["audio"].status, "warn")


if __name__ == "__main__":
    unittest.main()
