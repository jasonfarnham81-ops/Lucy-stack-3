#!/usr/bin/env python3
"""Mock llama-server for testing f2.py without a GPU. Not part of the contract.

MODE=diff   cache_prompt changes the answer on E1 and I2
MODE=ws     cache_prompt changes only leading/trailing whitespace on E1
MODE=same   no difference at all
"""
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

MODE = os.environ.get("MODE", "diff")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/props":
            self._send({"model_path": "/models/mock.gguf", "default_generation_settings": {"n_ctx": 8192}})
        else:
            self.send_error(404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/apply-template":
            prompt = "".join("<%s>%s" % (m["role"], m["content"]) for m in body["messages"])
            self._send({"prompt": prompt})
            return
        if self.path == "/completion":
            cache = body.get("cache_prompt")
            prompt = body["prompt"]
            tail = prompt.split("<user>")[-1]
            hit = tail.startswith("What was my alarm panel code?")
            hit2 = tail.startswith("How many brass keys")
            text = "an answer"
            if cache and MODE in ("diff", "ws") and hit:
                text = "a different answer" if MODE == "diff" else "  an answer  "
            if cache and MODE == "diff" and hit2:
                text = "another different answer"
            self._send({"content": text, "stop_type": "limit", "timings": {"predicted_n": 3}})
            return
        self.send_error(404)


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()