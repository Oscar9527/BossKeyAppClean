import unittest
from types import SimpleNamespace

from boss_key_app import BossKeyApp


class BossKeyAppAudioStateTests(unittest.TestCase):
    def build_app(self, hidden=False, overlay=False):
        app = BossKeyApp.__new__(BossKeyApp)
        app.is_hidden_by_bosskey = hidden
        app.disguise_frame = SimpleNamespace(overlay_visible=overlay)
        app.app_config = SimpleNamespace(target=SimpleNamespace(process_name="chrome.exe"))
        app.pending_audio_restore_after_ids = []
        app.root = SimpleNamespace(after=lambda *_args, **_kwargs: "after-id", after_cancel=lambda *_args, **_kwargs: None)
        app.calls = []
        app.set_processes_mute_by_name = lambda process_name, mute: app.calls.append((process_name, mute))
        return app

    def test_should_target_be_muted_when_hidden(self):
        app = self.build_app(hidden=True, overlay=False)
        self.assertTrue(app.should_target_be_muted())

    def test_should_target_be_muted_when_overlay_visible(self):
        app = self.build_app(hidden=False, overlay=True)
        self.assertTrue(app.should_target_be_muted())

    def test_sync_target_audio_state_unmutes_when_hidden_and_overlay_are_both_off(self):
        app = self.build_app(hidden=False, overlay=False)
        app.sync_target_audio_state()
        self.assertEqual(app.calls, [("chrome.exe", False)])

    def test_sync_target_audio_state_mutes_when_overlay_visible(self):
        app = self.build_app(hidden=False, overlay=True)
        app.sync_target_audio_state()
        self.assertEqual(app.calls, [("chrome.exe", True)])

    def test_sync_target_audio_state_schedules_delayed_restores_when_unmuting(self):
        app = self.build_app(hidden=False, overlay=False)
        scheduled = []
        app.pending_audio_restore_after_ids = []
        app.root = SimpleNamespace(
            after=lambda delay_ms, callback: scheduled.append(delay_ms) or f"after-{delay_ms}",
            after_cancel=lambda _after_id: None,
        )
        app.cancel_pending_audio_restores = BossKeyApp.cancel_pending_audio_restores.__get__(app, BossKeyApp)
        app.schedule_delayed_audio_restores = BossKeyApp.schedule_delayed_audio_restores.__get__(app, BossKeyApp)

        app.sync_target_audio_state()

        self.assertEqual(app.calls, [("chrome.exe", False)])
        self.assertEqual(scheduled, [250, 800, 1800])


if __name__ == "__main__":
    unittest.main()
