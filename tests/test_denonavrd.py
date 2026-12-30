"""Tests du démon, sans ampli ni Jeedom : python3 -m unittest discover -s tests"""
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

DAEMON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'resources', 'denonavrd')
sys.dont_write_bytecode = True
sys.path.insert(0, DAEMON_DIR)
import denonavrd  # noqa: E402


class ParseTest(unittest.TestCase):
    def check(self, line, *expected):
        self.assertEqual(denonavrd.parse(line), list(expected), line)

    def test_main_zone(self):
        self.check('ZMON', ('main', 'power_state', 1))
        self.check('ZMOFF', ('main', 'power_state', 0))
        self.check('MUON', ('main', 'mute_state', 1))
        self.check('MUOFF', ('main', 'mute_state', 0))
        self.check('SITV', ('main', 'input', 'TV'))
        self.check('SISAT/CBL', ('main', 'input', 'SAT/CBL'))
        self.check('SYSMI Dolby Audio - Dolby Surround', ('main', 'sound_mode', 'Dolby Audio - Dolby Surround'))

        self.check('SSSMG PUR', ('main', 'sound_category', 'PUR'))

    def test_volume_in_db(self):
        self.check('MV36', ('main', 'volume', -44))
        self.check('MV365', ('main', 'volume', -43.5))
        self.check('MV80', ('main', 'volume', 0))
        self.check('MV00', ('main', 'volume', -80))

    def test_standby_applies_to_all_zones(self):
        self.check('PWSTANDBY', *((zone, 'power_state', 0) for zone in ('main', '2', '3')))

    def test_secondary_zones(self):
        self.check('Z2ON', ('2', 'power_state', 1))
        self.check('Z240', ('2', 'volume', -40))
        self.check('Z3MUON', ('3', 'mute_state', 1))
        self.check('Z2SOURCE', ('2', 'input', 'SOURCE'))

    def test_ignored_lines(self):
        for line in ('', 'MVMAX 70', 'MSDIRECT', 'SVOFF', 'SSINFAISSIG 02', 'Z2SLPOFF', 'PWON', 'SSFUNDVD Freebox', 'SYSDA PCM'):
            self.check(line)


class DaemonTest(unittest.TestCase):
    """Lance le vrai démon face à un faux ampli et un faux Jeedom."""

    def setUp(self):
        self.received = []
        received = self.received

        class Jeedom(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        self.jeedom = http.server.HTTPServer(('127.0.0.1', 0), Jeedom)
        threading.Thread(target=self.jeedom.serve_forever, daemon=True).start()
        self.amp = socket.create_server(('127.0.0.1', 0))
        self.amp.settimeout(10)
        self.folder = tempfile.TemporaryDirectory()
        self.pid = os.path.join(self.folder.name, 'pid')
        config = os.path.join(self.folder.name, 'config.json')
        with open(config, 'w', encoding='utf-8') as file:
            json.dump({'apikey': 'key', 'callback': 'http://127.0.0.1:%d/' % self.jeedom.server_port, 'devices': ['127.0.0.1']}, file)
        code = ('import sys; sys.path.insert(0, %r); import denonavrd as d; d.TELNET_PORT = %d; d.RETRY_DELAY = 0.2; d.ASK_DELAY = 0.3; d.main()'
                % (DAEMON_DIR, self.amp.getsockname()[1]))
        self.process = subprocess.Popen([sys.executable, '-B', '-c', code, '--config', config, '--pid', self.pid],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def tearDown(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        self.amp.close()
        self.jeedom.shutdown()
        self.jeedom.server_close()
        self.folder.cleanup()

    def accept(self):
        connection, _ = self.amp.accept()
        self.addCleanup(connection.close)
        return connection

    def wait_for(self, count):
        end = time.time() + 5
        while len(self.received) < count and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(len(self.received), count, self.received)

    def test_burst_is_sent_once_with_last_value(self):
        self.accept().sendall(b'MV35\rMVMAX 70\rMV355\rMV36\r')
        self.wait_for(1)
        time.sleep(0.5)
        self.assertEqual(self.received, [{'apikey': 'key', 'ip': '127.0.0.1', 'changes': {'main': {'volume': -44}}}])

    def test_message_split_between_packets(self):
        connection = self.accept()
        connection.sendall(b'MU')
        time.sleep(0.1)
        connection.sendall(b'ON\r')
        self.wait_for(1)
        self.assertEqual(self.received[0]['changes'], {'main': {'mute_state': 1}})

    def test_power_off_is_sent_even_if_amp_disconnects(self):
        connection = self.accept()
        connection.recv(1024)
        time.sleep(0.5)
        connection.sendall(b'ZMOFF\r')
        connection.shutdown(socket.SHUT_WR)
        self.wait_for(1)
        self.assertEqual(self.received[0]['changes'], {'main': {'power_state': 0}})

    def test_reconnects_when_amp_refuses_first_connections(self):
        self.accept().close()
        self.accept().close()
        self.accept().sendall(b'ZMON\r')
        self.wait_for(1)
        self.assertEqual(self.received[0]['changes'], {'main': {'power_state': 1}})

    def test_asks_again_until_amp_answers(self):
        connection = self.accept()
        connection.settimeout(0.8)
        time.sleep(0.6)
        connection.recv(4096)  # premières questions ignorées : l'ampli démarre
        connection.sendall(b'MV36\r')  # une autre information ne suffit pas
        self.assertIn(b'ZM?', connection.recv(4096))
        connection.sendall(b'ZMON\r')
        # Le volume et l'état peuvent arriver ensemble ou séparément
        end = time.time() + 5
        while time.time() < end and not any('power_state' in message['changes']['main'] for message in self.received):
            time.sleep(0.02)
        self.assertEqual(self.received[-1]['changes']['main'].get('power_state'), 1)
        # Une fois l'état connu, toutes les questions ignorées sont reposées, une seule fois
        data = self.read_during(connection, 1.5)
        self.assertEqual(data.count(b'MV?'), 1, data)
        self.assertEqual(self.read_during(connection, 0.8), b'')

    @staticmethod
    def read_during(connection, duration):
        connection.settimeout(0.1)
        data, end = b'', time.time() + duration
        while time.time() < end:
            try:
                data += connection.recv(4096)
            except socket.timeout:
                pass
        return data

    def test_only_sends_questions(self):
        connection = self.accept()
        connection.settimeout(0.2)
        data, end = b'', time.time() + 1.5
        while time.time() < end:
            try:
                data += connection.recv(1024)
            except socket.timeout:
                pass
        lines = data.decode().split('\r')[:-1]
        self.assertTrue(lines)
        self.assertTrue(all(line.endswith('?') for line in lines), lines)

    def test_stops_cleanly(self):
        self.accept()
        self.assertTrue(os.path.exists(self.pid))
        self.process.terminate()
        self.assertEqual(self.process.wait(5), 0)
        self.assertFalse(os.path.exists(self.pid))


if __name__ == '__main__':
    unittest.main()
