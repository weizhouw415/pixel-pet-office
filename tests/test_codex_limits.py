"""Account snapshots and desk frames, without a live Codex session or board."""
import io
import json
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from mac.codex_limits import read_limits


def window(minutes, used, reset):
    return dict(windowDurationMins=minutes, usedPercent=used, resetsAt=reset)


class CodexLimits(unittest.TestCase):
    def test_prolite_week_in_primary(self):
        server = Mock()
        server.request.return_value = {
            'rateLimits': {'primary': window(300, 10, 111)},
            'rateLimitsByLimitId': {'codex': {'planType': 'prolite',
                'primary': window(10080, 25, 222), 'secondary': None,
                'credits': {'balance': '12.34'}}},
            'rateLimitResetCredits': {'availableCount': 3},
        }
        row = read_limits(server)
        server.request.assert_called_once_with(2, 'account/rateLimits/read', {})
        self.assertEqual(row['plan'], 'pro')
        self.assertIsNone(row['five_hour'])
        self.assertEqual(row['weekly'], {'remaining_percent': 75, 'resets_at': 222})
        self.assertEqual(row['credits']['balance'], '12.34')
        self.assertEqual(row['reset_cards']['availableCount'], 3)

    def test_switch_plan_and_window_order(self):
        server = Mock()
        for plan, swapped in [('plus', False), ('pro', False), ('plus', True), ('pro', True)]:
            a, b = window(300, 0, 111), window(10080, 100, 222)
            server.request.return_value = {'rateLimits': {'planType': plan,
                'primary': b if swapped else a, 'secondary': a if swapped else b}}
            row = read_limits(server)
            self.assertEqual(row['plan'], plan)
            self.assertEqual(row['weekly'], {'remaining_percent': 0, 'resets_at': 222})
            self.assertEqual(row['five_hour'], None if plan == 'pro' else
                             {'remaining_percent': 100, 'resets_at': 111})

    def test_partial_data_does_not_change_plan_or_relabel_five_hours(self):
        server = Mock()
        server.request.return_value = {'rateLimits': {'planType': 'plus', 'primary': window(10080, 5, 222)}}
        row = read_limits(server)
        self.assertEqual(row['plan'], 'plus')
        self.assertIsNone(row['five_hour'])
        self.assertEqual(row['weekly']['resets_at'], 222)
        server.request.return_value = {'rateLimits': {'planType': 'pro', 'primary': window(300, 8, 111)}}
        row = read_limits(server)
        self.assertIsNone(row['five_hour'])
        self.assertIsNone(row['weekly'])

    def test_missing_duration_and_account_fallback(self):
        server = Mock()
        server.request.side_effect = [
            {'rateLimits': {'primary': window(None, 43, 222)}}, {'account': {'planType': 'pro'}},
            {'rateLimits': {'planType': 'plus', 'primary': window(None, 92, 111),
                            'secondary': window(None, 21, 222)}},
            {'rateLimits': {'primary': window(10080, 36, 333)}}, RuntimeError(),
        ]
        row = read_limits(server)
        self.assertEqual(row['plan'], 'pro')
        self.assertEqual(row['weekly']['remaining_percent'], 57)
        row = read_limits(server)
        self.assertEqual([row[k]['remaining_percent'] for k in ('five_hour', 'weekly')], [8, 79])
        row = read_limits(server)
        self.assertEqual(row['plan'], 'unknown')
        self.assertIsNone(row['five_hour'])
        self.assertEqual(row['weekly']['resets_at'], 333)

    def test_plan_heartbeat(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'mac'), *sys.path]):
            from desk_link import DeskLink
        sent = []
        link = DeskLink(None, lambda frames, _: sent.extend(frames) or True, lambda x: x)
        link.next_usage = float('inf')
        for transport in ('usb', 'ble'):
            link.transport = transport
            for plan, code in [('plus', 1), ('pro', 2), ('unknown', 0)]:
                sent.clear()
                link.codex_plan = plan
                link._heartbeat()
                self.assertIn(bytes([0x1a, code]), [frame[12:] for frame in sent])

    def test_weekly_only_bridge_packet(self):
        # The installed bridge supplies hardware and speech modules on the Mac.
        stubs = {name: Mock() for name in ('serial', 'voice_pipeline', 'desk_station')}
        with patch.dict(sys.modules, stubs), patch.object(
            sys, 'path', [str(Path(__file__).resolve().parents[1]/'mac'), *sys.path]
        ):
            import pixel_station_bridge as bridge
        server = Mock()
        server.request.return_value = {
            'rateLimits': {'planType': 'prolite', 'primary': window(10080, 100, 1798665360),
                           'credits': {'balance': '12.34'}},
            'rateLimitResetCredits': {'availableCount': 3},
        }
        result = Mock(stdout=json.dumps(read_limits(server)))
        with patch.object(bridge.subprocess, 'run', return_value=result):
            record = bridge.limits()
        self.assertEqual(record, (-1, 0, 0, bridge.local_epoch(1798665360), 1234, 3, 'pro'))
        radio = bridge.Bluetooth(bytes(8))
        radio.ready = True
        radio.proc = Mock(stdin=io.StringIO())
        self.assertTrue(radio.send(1, 0, *record[:-1], 123))
        packet = bytes.fromhex(radio.proc.stdin.getvalue())
        self.assertEqual(struct.unpack('<4B5I', packet[8:]),
                         (1, 0, 255, 0, 0, bridge.local_epoch(1798665360), 1234, 3, 123))
