import importlib.util
import pathlib
import unittest

MODULE = pathlib.Path(__file__).resolve().parents[1] / "deploy" / "altare-one-server" / "control_center.py"
SPEC = importlib.util.spec_from_file_location("catarsis_control_center", MODULE)
control_center = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(control_center)


class ControlCenterTests(unittest.TestCase):
    def test_log_buffer_keeps_complete_lines(self):
        monitor = control_center.ControlCenter(max_lines=3)
        monitor._append("first line\\nsecond ")
        monitor._append("line\\npartial")
        messages = [item["message"] for item in monitor.tail(10)]
        self.assertEqual(messages, ["first line", "second line", "partial"])

    def test_log_buffer_is_bounded(self):
        monitor = control_center.ControlCenter(max_lines=2)
        monitor._append("one\\ntwo\\nthree\\n")
        self.assertEqual([x["message"] for x in monitor.tail(10)], ["two", "three"])

    def test_system_snapshot_has_expected_keys(self):
        monitor = control_center.ControlCenter()
        snapshot = monitor.system_snapshot()
        for key in ("cpu_percent", "memory_used_mb", "memory_total_mb",
                    "memory_percent", "disk_used_gb", "disk_total_gb",
                    "disk_percent"):
            self.assertIn(key, snapshot)


if __name__ == "__main__":
    unittest.main()
