import json, tempfile, unittest, time, threading
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from bench import parse, request, summary, percentile
from bundle import bundle


def event(text):
    return b"data: " + json.dumps({"choices": [{"delta": {"content": text}}]}).encode()


def trace():
    return [
        b": ping",
        event(""),
        event("he"),
        event("llo"),
        b'data: {"choices":[],"usage":{"completion_tokens":3,"prompt_tokens":2}}',
        b"data: [DONE]",
    ]


class Streams(unittest.TestCase):
    def test_latency(self):
        with patch("bench.clock", side_effect=[1, 2, 3, 4, 5, 6]):
            out = parse(trace(), 0)
        self.assertEqual(
            (out["ttft_ms"], out["itl_ms"], out["text"]), (3000, 500, "hello")
        )

    def test_single_chunk(self):
        self.assertIsNone(parse(trace()[3:], time.perf_counter())["itl_ms"])

    def test_abort(self):
        with self.assertRaisesRegex(ValueError, "truncated"):
            parse(trace()[:-1], time.perf_counter())

    def test_missing_usage(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            parse(trace()[:4] + trace()[-1:], time.perf_counter())

    def test_provider_error(self):
        with self.assertRaisesRegex(ValueError, "stream error"):
            parse([b'data: {"error":"oops"}'], time.perf_counter())

    def test_deadline(self):
        with patch("bench.clock", return_value=121), self.assertRaises(TimeoutError):
            parse(trace(), 0)

    def test_local_endpoint(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if (
                    self.path != "/v1/chat/completions"
                    or not body["stream_options"]["include_usage"]
                ):
                    return self.send_error(400)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b"\n\n".join(trace()) + b"\n\n")

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        t = threading.Thread(target=server.serve_forever)
        t.start()
        try:
            r = request(
                "http://127.0.0.1:" + str(server.server_port),
                "fake",
                (0, ("test", "HELLO")),
            )
            self.assertTrue(r["correct"])
        finally:
            server.shutdown()
            t.join()
            server.server_close()


class Measurements(unittest.TestCase):
    def test_quantile(self):
        self.assertEqual(percentile([0, None, 10], 0.95), 9.5)
        self.assertIsNone(percentile([], 0.99))

    def test_failed(self):
        s = summary([dict(error="Timeout", correct=False)], 10, 1)
        self.assertEqual(s["success"], 0)
        self.assertIsNone(s["usd_per_million"])
        self.assertEqual(s["graded"], 1)

    def test_rate(self):
        r = dict(correct=None, ttft_ms=30, itl_ms=7, latency_ms=44, tokens=100)
        s = summary([r, r], 2, 0.36)
        self.assertEqual((s["tps"], s["usd_per_million"], s["rps"]), (100, 1, 1))

    def test_published_records(self):
        tasks = json.loads(Path("tasks.json").read_text())
        files = list(Path("results").glob("*.json"))
        self.assertTrue(files)
        for path in files:
            data = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual([r["concurrency"] for r in data["runs"]], [1, 2, 4])
            for run in data["runs"]:
                rows = run["rows"]
                self.assertEqual(
                    sorted(r["task"] for r in rows),
                    sorted(list(range(len(tasks))) * data["meta"]["repeats"]),
                )
                for r in rows:
                    self.assertLessEqual(r["ttft_ms"], r["latency_ms"])
                    key = tasks[r["task"]][1]
                    self.assertEqual(
                        r["correct"],
                        None
                        if key is None
                        else key.casefold() == r["text"].strip().casefold(),
                    )
                s = run["summary"]
                again = summary(rows, s["seconds"], data["meta"]["hourly_usd"])
                for k, v in again.items():
                    if isinstance(v, float):
                        self.assertAlmostEqual(s[k], v, delta=0.02)
                    else:
                        self.assertEqual(s[k], v)

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            bundle(Path(d))
            for item in json.loads((Path(d) / "runs.json").read_text()):
                self.assertTrue((Path(d) / item["path"]).is_file())
