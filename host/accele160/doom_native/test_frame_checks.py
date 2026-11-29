"""The browser owner must refuse bad frames before publication and ACK."""
import threading
import time
import unittest
from unittest.mock import Mock, patch

import run_browser as browser


class FrameChecks(unittest.TestCase):
    def test_zero_digest_is_valid_on_a_checked_frame(self):
        digest = Mock(return_value=0)
        self.assertTrue(browser.verify_frame(b'frame', 32, 0, 32, digest))
        digest.assert_called_once_with(b'frame')

    def test_unscheduled_digest_is_never_computed(self):
        digest = Mock(side_effect=AssertionError)
        self.assertFalse(browser.verify_frame(b'frame', 2, 0, 32, digest))
        with self.assertRaises(RuntimeError):
            browser.verify_frame(b'frame', 2, 123, 32, digest)
        digest.assert_not_called()

    def test_owner_refuses_before_ack(self):
        for failure in ('wrong_version', 'wrong_interval', 'bad_digest', 'stale_generation'):
            with self.subTest(failure=failure):
                fields = {0:browser.MAGIC, 1:2, 2:99, 3:browser.FRAME, 6:1,
                          7:0, 8:browser.STAGE_ADDRESS, 9:123, browser.FNV_INTERVAL:32}
                if failure == 'wrong_version':
                    fields[1] = 1
                if failure == 'wrong_interval':
                    fields[browser.FNV_INTERVAL] = 1
                def read(_link, offset):
                    return fields[offset]
                def capture(*_args):
                    if failure == 'stale_generation':
                        fields[6] = 2
                    return b'frame'
                state = {'stop':threading.Event(), 'packet':None}
                with patch.object(browser, 'word', read), patch.object(browser, 'write') as write, \
                     patch.object(browser, 'read_stage', capture):
                    with self.assertRaises(RuntimeError):
                        browser.drive(Mock(), Mock(), 99, state, time.monotonic(),
                                      lambda _: 456 if failure == 'bad_digest' else 123, 0, 2)
                self.assertIsNone(state['packet'])
                self.assertFalse(any(call.args[1] == 7 for call in write.call_args_list))

    def test_legacy_runner_checks_every_frame(self):
        self.assertEqual(browser.checksum_interval(1, 0), 1)
        self.assertEqual(browser.checksum_interval(2, 256), 1)
        self.assertEqual(browser.checksum_interval(2, 0), 32)
        with self.assertRaises(ValueError):
            browser.checksum_interval(3, 0)


if __name__ == '__main__':
    unittest.main()
