import unittest

from bosskey.window_embed import compute_next_sync_state


class WindowEmbedTests(unittest.TestCase):
    def test_sync_state_stays_fast_until_threshold_then_slows(self):
        stable_cycles = 0
        interval_ms = 50

        for _ in range(4):
            stable_cycles, interval_ms = compute_next_sync_state(stable_cycles, geometry_changed=False)
            self.assertEqual(interval_ms, 50)

        stable_cycles, interval_ms = compute_next_sync_state(stable_cycles, geometry_changed=False)
        self.assertEqual(stable_cycles, 5)
        self.assertEqual(interval_ms, 150)

    def test_sync_state_resets_to_fast_when_geometry_changes(self):
        stable_cycles, interval_ms = compute_next_sync_state(5, geometry_changed=True)

        self.assertEqual(stable_cycles, 0)
        self.assertEqual(interval_ms, 50)


if __name__ == "__main__":
    unittest.main()
