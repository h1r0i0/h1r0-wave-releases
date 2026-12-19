"""Wave OBS contract checks using an ephemeral loopback port and synthetic data."""
from http.client import HTTPConnection
import json
import unittest

from miniplayer.core.obs_overlay import OverlayServer


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.overlay = OverlayServer()
        self.addCleanup(self.overlay.stop)

    def test_invalid_key_does_not_create_listener(self):
        for key in ('', 'invalid/key', None):
            self.assertFalse(self.overlay.start(key, 0))
            self.assertIsNone(self.overlay.server)

    def test_publish_pause_resume_and_shutdown(self):
        overlay = self.overlay
        self.assertTrue(overlay.start('fixture', 0), overlay.error)
        host, port = overlay.server.server_address
        self.assertEqual(host, '127.0.0.1')
        worker = overlay.thread

        def read(path, status=200):
            client = HTTPConnection(host, port, timeout=3)
            try:
                client.request('GET', path)
                response = client.getresponse()
                self.assertEqual(response.status, status)
                if status == 200:
                    self.assertEqual(response.getheader('Cache-Control'), 'no-store')
                return response.read()
            finally:
                client.close()

        overlay.publish({'title': 'Трек', 'visible': True}, b'first')
        read('/other/state', 404)
        state = json.loads(read('/fixture/state'))
        self.assertEqual(state['title'], 'Трек')
        self.assertEqual(read('/fixture/cover.png'), b'first')
        overlay.pause()
        paused = json.loads(read('/fixture/state'))
        self.assertFalse(paused['visible'])
        self.assertEqual(paused['title'], '')
        self.assertEqual(read('/fixture/cover.png'), b'')
        overlay.publish({'title': 'Next'}, b'second')
        resumed = json.loads(read('/fixture/state'))
        self.assertGreater(resumed['cover_version'], state['cover_version'])
        self.assertEqual(read('/fixture/cover.png'), b'second')
        overlay.stop()
        self.assertFalse(worker.is_alive())
        self.assertEqual(overlay.url, '')
