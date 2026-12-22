import json
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch, Mock

from service import serve, evaluate, CASES


class API(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve(0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, data=None, path="/v1/route", **headers):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        conn.request("GET" if data is None else "POST", path, json.dumps(data),
                     {"Content-Type": "application/json", **headers})
        response = conn.getresponse()
        raw = response.read()
        conn.close()
        return response.status, raw

    def test_assets(self):
        for name in ("", "app.js", "results.js", "style.css", "lab.html"):
            self.assertEqual(self.request(path="/" + name)[0], 200)
        self.assertEqual(self.request(path="/service.py")[0], 404)
        self.assertEqual(json.loads(self.request(path="/v1/info")[1])["mode"], "demo")

    def test_fallback(self):
        status, body = self.request(dict(mode="demo", prompt=list(CASES)[10]))
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertEqual(result["trace"], ["economy:unavailable", "premium:pass"])
        self.assertEqual(result["nominal_micro_usd"], 3500)
        self.assertEqual(len(result["attempts"]), 2)

    def test_bad_input(self):
        p = dict(mode="demo", prompt=next(iter(CASES)))
        for overrides in (dict(mode="live"), dict(prompt=""), dict(budget=True),
                          dict(policy="invented"), dict(extra="value")):
            self.assertEqual(self.request(p | overrides)[0], 400)
        self.assertEqual(self.request(p, Origin="https://example.org")[0], 403)

    @patch.dict("os.environ", {}, clear=True)
    def test_credentials_required(self):
        with self.assertRaises(ValueError):
            serve(0, True)

    @patch.dict("os.environ", dict(GROQ_MODEL="small", OPENAI_MODEL="large",
                                   GROQ_API_KEY="fake", OPENAI_API_KEY="fake"))
    @patch("service.HTTPSConnection")
    def test_live_contract(self, connection):
        first, second = Mock(status=429), Mock(status=200)
        second.read.return_value = json.dumps(dict(
            choices=[dict(message=dict(content="INR"), finish_reason="stop")],
            usage=dict(prompt_tokens=9, completion_tokens=2)))
        client = connection.return_value
        client.getresponse.side_effect = [first, second]
        data = evaluate(dict(mode="live", prompt="India currency?", expected="INR"), True)
        self.assertTrue(data["passed"])
        self.assertEqual(data["attempts"][1]["prompt_tokens"], 9)
        self.assertEqual(data["attempts"][0]["http_status"], 429)
        self.assertEqual([c.args[0] for c in connection.call_args_list],
                         ["api.groq.com", "api.openai.com"])
        self.assertNotIn("INR", client.request.call_args.args[2])
        self.assertNotIn("fake", json.dumps(data))
