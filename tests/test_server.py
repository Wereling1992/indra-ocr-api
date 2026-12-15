"""Unit tests for the mode handling in server.py.

No model weights needed: a fake Converter stands in for indra_ocr.Converter.
Run with: python -m unittest discover -s tests -v
"""

import asyncio
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402


class FakePage:
    def __init__(self, text):
        self.source = "ocr"
        self.text = text
        self.markdown = None
        self.rotation = 0.0
        self.skew = 0.0
        self.lines = []
        self.blocks = []
        self.timings = {}


class FakeConverter:
    """Records the mode seen inside the generator."""

    def __init__(self, delay=0.0, boom=False):
        self.mode = "auto"
        self.delay = delay
        self.boom = boom
        self.seen = []
        self.active = 0
        self.max_active = 0
        self._guard = threading.Lock()

    def convert(self, path, max_pages=0):
        with self._guard:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            self.seen.append(self.mode)
            if self.delay:
                time.sleep(self.delay)
            if self.boom:
                raise RuntimeError("boom")
            yield 0, FakePage(self.mode)
        finally:
            with self._guard:
                self.active -= 1


class ConvertWithModeTest(unittest.TestCase):
    def test_sets_mode_for_the_whole_iteration(self):
        conv = FakeConverter()
        pages = server.convert_with_mode(conv, "x.pdf", "text", 0)
        self.assertEqual(conv.seen, ["text"])
        self.assertEqual(pages[0].text, "text")
        self.assertEqual(pages[0].source, "ocr")

    def test_restores_previous_mode(self):
        conv = FakeConverter()
        conv.mode = "text"
        server.convert_with_mode(conv, "x.pdf", "ocr", 0)
        self.assertEqual(conv.mode, "text")

    def test_restores_previous_mode_when_convert_raises(self):
        conv = FakeConverter(boom=True)
        with self.assertRaises(RuntimeError):
            server.convert_with_mode(conv, "x.pdf", "ocr", 0)
        self.assertEqual(conv.mode, "auto")

    def test_max_pages_is_forwarded(self):
        conv = FakeConverter()
        calls = []
        conv.convert = lambda path, max_pages=0: (
            calls.append(max_pages) or iter([(0, FakePage("x"))])
        )
        server.convert_with_mode(conv, "x.pdf", "ocr", 7)
        self.assertEqual(calls, [7])


class RunConvertTest(unittest.TestCase):
    def test_mode_is_restored_to_default_after_a_request(self):
        conv = FakeConverter()
        server.run_convert(conv, "x.pdf", "ocr", 0)
        self.assertEqual(conv.mode, "auto")

    def test_concurrent_requests_are_serialised(self):
        conv = FakeConverter(delay=0.05)
        errors = []

        def worker(mode):
            try:
                server.run_convert(conv, "x.pdf", mode, 0)
            except Exception as exc:  # pragma: no cover - surfaced below
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(m,)) for m in ("ocr", "text", "auto")]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(errors, [])
        self.assertEqual(conv.max_active, 1, "convert() ran concurrently")
        self.assertEqual(sorted(conv.seen), ["auto", "ocr", "text"])
        self.assertEqual(conv.mode, "auto")


class ModeViaEndpointsTest(unittest.TestCase):
    """The endpoints drive the same shared converter."""

    def setUp(self):
        from fastapi.testclient import TestClient

        self.conv = FakeConverter()
        server.converter = self.conv
        self.client = TestClient(server.app)

    def tearDown(self):
        server.converter = None

    def test_ocr_uses_requested_mode_and_restores_default(self):
        resp = self.client.post(
            "/ocr",
            files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")},
            data={"format": "text", "mode": "text"},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["filename"], "a.png")
        self.assertEqual(self.conv.seen, ["text"])
        self.assertEqual(self.conv.mode, "auto")

    def test_ocr_image_forces_ocr_mode(self):
        resp = self.client.post(
            "/ocr/image",
            files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")},
            data={"format": "md"},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(self.conv.seen, ["ocr"])
        self.assertEqual(self.conv.mode, "auto")

    def test_health_still_answers_while_ocr_runs(self):
        # /health is async and touches no lock, so it answers during a slow OCR.
        self.conv.delay = 0.5
        job = threading.Thread(
            target=lambda: self.client.post(
                "/ocr",
                files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")},
                data={"format": "md", "mode": "ocr"},
            )
        )
        job.start()
        time.sleep(0.1)  # let the OCR request take the converter lock
        t0 = time.perf_counter()
        payload = asyncio.run(server.health())
        elapsed = time.perf_counter() - t0
        job.join()
        self.assertEqual(payload["status"], "ok")
        self.assertLess(elapsed, 0.1, "health was blocked by the running OCR")


if __name__ == "__main__":
    unittest.main()
