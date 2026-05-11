import unittest

from bosskey.audio import AudioMuteController


class FakeVolume:
    def __init__(self, mute):
        self.mute = mute
        self.set_calls = []

    def GetMute(self):
        return self.mute

    def SetMute(self, value, _event_context):
        self.set_calls.append(value)
        self.mute = value


class FakeCtl:
    def __init__(self, volume):
        self.volume = volume

    def QueryInterface(self, _interface):
        return self.volume


class FakeProcess:
    def __init__(self, pid, name):
        self.pid = pid
        self._name = name

    def name(self):
        return self._name


class FakeSession:
    def __init__(self, pid, name, mute):
        self.Process = FakeProcess(pid, name)
        self._volume = FakeVolume(mute)
        self._ctl = FakeCtl(self._volume)


class AudioMuteControllerTests(unittest.TestCase):
    def test_capture_and_mute_preserves_first_seen_original_mute_state(self):
        controller = AudioMuteController()
        session = FakeSession(100, "chrome.exe", 0)

        controller.capture_and_mute_sessions({100}, session_provider=lambda: [session])
        self.assertEqual(controller.mute_states_to_restore[100], 0)
        self.assertEqual(session._volume.set_calls, [1])

        session._volume.mute = 1
        controller.capture_and_mute_sessions({100}, session_provider=lambda: [session])

        self.assertEqual(controller.mute_states_to_restore[100], 0)
        self.assertEqual(session._volume.set_calls, [1, 1])

    def test_restore_sessions_uses_tracked_original_state(self):
        controller = AudioMuteController()
        session = FakeSession(100, "chrome.exe", 1)
        controller.target_process_name = "chrome.exe"
        controller.target_pids = {100}
        controller.mute_states_to_restore = {100: 0}

        controller.restore_sessions({100}, session_provider=lambda: [session])

        self.assertEqual(session._volume.set_calls, [0])
        self.assertEqual(controller.mute_states_to_restore, {})
        self.assertEqual(controller.target_pids, set())


if __name__ == "__main__":
    unittest.main()
