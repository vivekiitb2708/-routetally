"""Loopback-only RouteTally API and static demo. Python 3.10+."""
import argparse
import csv
import json
import os
import time
from http.client import HTTPSConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from routetally import Model, Router, POLICIES

ROOT = Path(__file__).resolve().parent
with (ROOT / "cases.csv").open(encoding="utf8", newline="") as f:
    CASES = {row["prompt"]: row for row in csv.DictReader(f)}

PROVIDERS = {
    "economy": ("api.groq.com", "/openai/v1/chat/completions", "GROQ"),
    "premium": ("api.openai.com", "/v1/chat/completions", "OPENAI"),
}
ASSETS = {"sample.html": "sample.html", "": "index.html", "index.html": "index.html", "lab.html": "lab.html",
          "results.js": "results.js", "app.js": "app.js", "style.css": "style.css"}


def completion(tier, prompt, record):
    host, path, prefix = PROVIDERS[tier]
    model = os.environ[prefix + "_MODEL"]
    record["model"] = model
    body = json.dumps({"model": model, "max_completion_tokens": 256,
                       "messages": [{"role": "user", "content": prompt}]})
    conn = HTTPSConnection(host, timeout=20)
    try:
        conn.request("POST", path, body, {
            "Authorization": "Bearer " + os.environ[prefix + "_API_KEY"],
            "Content-Type": "application/json"})
        response = conn.getresponse()
        record["http_status"] = response.status
        if response.status != 200:
            raise ConnectionError
        data = json.loads(response.read(1048576))
        usage = data.get("usage") or {}
        for key in ("prompt_tokens", "completion_tokens"):
            count = usage.get(key)
            if type(count) is int and count >= 0:
                record[key] = count
        choice = data["choices"][0]
        if choice["finish_reason"] != "stop":
            return ""
        return choice["message"]["content"]
    except (HTTPException, OSError, ValueError, KeyError, AttributeError,
            TypeError, IndexError) as exc:
        raise ConnectionError from exc
    finally:
        conn.close()


def evaluate(payload, live=False):
    fields = {"prompt", "policy", "budget", "expected", "mode"}
    mode = "live" if live else "demo"
    if not isinstance(payload, dict) or set(payload) - fields or payload.get("mode") != mode:
        raise ValueError("Use the server mode and documented JSON fields")
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4000:
        raise ValueError("Prompt must contain 1–4000 characters")
    if not live and prompt not in CASES:
        raise ValueError("Choose a prompt from the demo dataset")
    expected = payload.get("expected") if live else CASES[prompt]["expected"]
    if not isinstance(expected, str) or not expected.strip() or len(expected) > 1000:
        raise ValueError("Provide a reference answer of 1–1000 characters")
    attempts = []

    def adapter(tier):
        def generate(text):
            record = {"tier": tier, "prompt_tokens": None, "completion_tokens": None}
            attempts.append(record)
            start = time.perf_counter()
            try:
                if live:
                    return completion(tier, text, record)
                answer = CASES[text][tier]
                if answer == "!timeout":
                    raise TimeoutError
                return answer
            finally:
                record["elapsed_ms"] = round((time.perf_counter() - start) * 1000, 3)
        return generate

    router = Router(Model(500, adapter("economy")), Model(3000, adapter("premium")))
    result = router.route(prompt, lambda a: a.strip() == expected.strip(),
                          policy=payload.get("policy", "adaptive"),
                          budget=payload.get("budget", 3500))
    return dict(mode=mode, passed=result.answer is not None, answer=result.answer,
                trace=result.trace, attempts=attempts, nominal_micro_usd=result.cost)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/v1/info":
            return self.reply(200, dict(mode="live" if self.server.live else "demo",
                                        policies=POLICIES, prompts=list(CASES)))
        name = ASSETS.get(path[1:])
        if not name:
            return self.reply(404, {"error": "Unknown path"})
        mime = {"html": "text/html", "js": "text/javascript", "css": "text/css"}
        self.reply(200, (ROOT / "docs" / name).read_bytes(), mime[name.split(".")[-1]])

    def do_POST(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        if self.headers.get("Host") != host or self.headers.get("Origin") not in (None, "http://" + host):
            return self.reply(403, {"error": "Use the local server address"})
        if self.path != "/v1/route":
            return self.reply(404, {"error": "Unknown path"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Expected JSON"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 32768:
                return self.reply(413, {"error": "Invalid body size"})
            payload = json.loads(self.rfile.read(size))
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "Invalid JSON"})
        try:
            self.reply(200, evaluate(payload, self.server.live))
        except ValueError as exc:
            self.reply(400, {"error": str(exc)})


def serve(port=8000, live=False):
    if live:
        for _, _, prefix in PROVIDERS.values():
            for suffix in ("_MODEL", "_API_KEY"):
                if not os.getenv(prefix + suffix, "").strip():
                    raise ValueError("Set " + prefix + suffix)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.live = live
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Send prompts to paid providers")
    args = parser.parse_args()
    with serve(live=args.live) as app:
        print("http://127.0.0.1:8000", "LIVE — paid requests enabled" if args.live else "offline demo")
        app.serve_forever()
