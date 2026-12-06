import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[1]


class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.data.cleanup)
        sockets = [socket.socket() for _ in range(3)]
        try:
            for sock in sockets:
                sock.bind(('127.0.0.1', 0))
            cls.ports = {name: sock.getsockname()[1] for name, sock in zip(('store', 'analyze', 'gateway'), sockets)}
        finally:
            for sock in sockets:
                sock.close()
        cls.processes = {}
        cls.env = dict(os.environ, STORE_URL = cls.url('store'), ANALYZE_URL = cls.url('analyze'), STORE_DB = str(Path(cls.data.name) / 'store.db'), ANALYZE_DB = str(Path(cls.data.name) / 'analyze.db'), NO_PROXY = '127.0.0.1')
        cls.client = httpx.Client(base_url = cls.url('gateway'), timeout = 20, trust_env = False)
        cls.addClassCleanup(cls.client.close)
        for service in cls.ports:
            cls.addClassCleanup(cls.stop, service)
            cls.start(service)

    @classmethod
    def url(cls, service):
        return f'http://127.0.0.1:{cls.ports[service]}'

    @classmethod
    def start(cls, service):
        cmd = [sys.executable, '-m', 'uvicorn', f'{service}.main:app', '--host', '127.0.0.1', '--port', str(cls.ports[service]), '--log-level', 'warning']
        process = subprocess.Popen(cmd, cwd = ROOT, env = cls.env)
        cls.processes[service] = process
        deadline = time.monotonic() + 15
        while process.poll() is None and time.monotonic() < deadline:
            try:
                response = cls.client.get(cls.url(service) + '/openapi.json')
                if response.is_success:
                    return
            except httpx.RequestError:
                pass
            time.sleep(0.1)
        raise RuntimeError(f'Не удалось запустить {service}')

    @classmethod
    def stop(cls, service):
        process = cls.processes.pop(service, None)
        if process is not None:
            process.terminate()
            process.wait(timeout = 10)

    def submit(self, assignment, filename, content):
        return self.client.post('/submissions', data = dict(student = 'Ирек', assignment_id = assignment), files = {'file': (filename, content)})

    def test_full_flow(self):
        success = self.submit('HW1', 'main.py', b'print(1)')
        self.assertEqual(success.status_code, 201, success.text)
        report = success.json()
        self.assertTrue(report['successful'])
        submission_id = report['submission_id']
        self.assertEqual(self.client.get(f'/submissions/{submission_id}/file').content, b'print(1)')
        self.assertEqual(self.client.get(f'/submissions/{submission_id}/report').json(), report)
        self.assertEqual(self.client.post(f'/submissions/{submission_id}/check').json(), report)
        failure = self.submit('HW1', 'empty.py', b'').json()
        self.assertFalse(failure['successful'])
        summary = self.client.get('/assignments/HW1/reports').json()
        self.assertEqual((summary['total'], summary['passed'], summary['failed'], summary['pending']), (2, 1, 1, 0))
        self.assertIn('empty.py', self.client.get('/assignments/HW1/view').text)
        self.assertEqual(self.client.get('/assignments/OTHER/reports').json()['reports'], [])

    def test_analyze_outage(self):
        self.stop('analyze')
        try:
            response = self.submit('HW2', 'solution.py', b'pass')
            self.assertEqual(response.status_code, 503)
            detail = response.json()['detail']
            self.assertIn('Analyze', detail['reason'])
            submission_id = detail['submission_id']
            self.assertEqual(self.client.get(f'/submissions/{submission_id}/file').content, b'pass')
        finally:
            self.start('analyze')
        summary = self.client.get('/assignments/HW2/reports').json()
        self.assertEqual(summary['pending'], 1)
        before = self.client.get(f'/submissions/{submission_id}/report').json()
        self.assertIsNone(before['successful'])
        report = self.client.post(f'/submissions/{submission_id}/check').json()
        self.assertTrue(report['successful'])
        self.stop('store')
        self.start('store')
        self.stop('analyze')
        self.start('analyze')
        self.assertEqual(self.client.get(f'/submissions/{submission_id}/report').json(), report)

    def test_store_outage(self):
        self.stop('store')
        try:
            response = self.submit('HW3', 'main.py', b'pass')
            self.assertEqual(response.status_code, 503)
            self.assertIn('Store', response.json()['detail']['reason'])
        finally:
            self.start('store')
        self.assertEqual(self.client.get('/assignments/HW3/reports').json()['total'], 0)
