import unittest

import toasts


class ToastPacketTests(unittest.TestCase):
    def test_packet_has_protocol_prefix_and_type(self):
        packet = toasts.packet("logged_in")
        self.assertTrue(packet.startswith(b"\x03\x00"))
        self.assertIn(b"Logged in", packet)

    def test_close_reason_is_compact_json(self):
        payload = toasts.close_reason("report_reason", reason_max=120)
        self.assertIn(b'"type":"error"', payload)
        self.assertIn(b"Reason must be 1-120 characters long", payload)

    def test_unknown_toast_key_raises(self):
        with self.assertRaises(KeyError):
            toasts.packet("not-a-real-toast")


if __name__ == "__main__":
    unittest.main()
