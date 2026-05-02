import unittest

from bosskey.models import TargetWindowConfig, WindowMatch
from bosskey.window_control import find_best_window_match


class WindowControlTests(unittest.TestCase):
    def test_pid_match_has_highest_priority(self):
        windows = [
            WindowMatch(hwnd=1, pid=100, process_name="chrome.exe", title="bilibili", class_name="Chrome_WidgetWin_1"),
            WindowMatch(hwnd=2, pid=200, process_name="chrome.exe", title="bilibili", class_name="Chrome_WidgetWin_1"),
        ]
        target = TargetWindowConfig(
            process_name="chrome.exe",
            window_title="bilibili",
            window_class="Chrome_WidgetWin_1",
            pid=200,
        )

        match = find_best_window_match(windows, target)

        self.assertIsNotNone(match)
        self.assertEqual(match.hwnd, 2)
        self.assertEqual(match.pid, 200)

    def test_stale_pid_falls_back_to_other_criteria(self):
        windows = [
            WindowMatch(hwnd=3, pid=300, process_name="chrome.exe", title="Bilibili 首页", class_name="Chrome_WidgetWin_1"),
            WindowMatch(hwnd=4, pid=301, process_name="notepad.exe", title="记事本", class_name="Notepad"),
        ]
        target = TargetWindowConfig(
            process_name="chrome.exe",
            window_title="bilibili",
            window_class="Chrome_WidgetWin_1",
            pid=99999,
        )

        match = find_best_window_match(windows, target)

        self.assertIsNotNone(match)
        self.assertEqual(match.hwnd, 3)
        self.assertEqual(match.pid, 300)

    def test_pid_only_target_does_not_match_when_pid_is_stale(self):
        windows = [
            WindowMatch(hwnd=5, pid=500, process_name="chrome.exe", title="A", class_name="Chrome_WidgetWin_1"),
        ]
        target = TargetWindowConfig(process_name="", pid=99999)

        match = find_best_window_match(windows, target)

        self.assertIsNone(match)


if __name__ == "__main__":
    unittest.main()
