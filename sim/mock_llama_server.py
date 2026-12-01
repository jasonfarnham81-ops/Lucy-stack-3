#!/usr/bin/env python3
"""Mock llama-server for the simulation lane. NOT llama.cpp, no model, no GPU.

It answers the endpoints harness.py uses, with fixed strings, so the runner and
the receipt writer can be exercised end to end on a box with no card.

Every response carries "simulated": true. Nothing here is a measurement.
"""
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

VERSION = "mock-llama-server 0.0.0 (SIMULATION, not llama.cpp)"
HELP = ("--slot-save-path DIR   (SIMULATION STUB)\n"
        "--port N\n")


def arg(name, default=None):
    argv = sys.argv
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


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
        if self.path == "/health":
            self._send({"status": "ok", "simulated": True})
        elif self.path == "/props":
            self._send({"model_path": arg("-m", "mock.gguf"),
                        "default_generation_settings": {"n_ctx": 8192},
                        "simulated": True})
        else:
            self.send_error(404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path.startswith("/apply-template"):
            prompt = "".join("<%s>%s" % (m["role"], m["content"]) for m in body["messages"])
            self._send({"prompt": prompt, "simulated": True})
            return
        if self.path.startswith("/slots/"):
            fn = body.get("filename", "unknown")
            slots = arg("--slot-save-path")
            if slots and self.path.endswith("action=save"):
                try:
                    os.makedirs(slots, exist_ok=True)
                    with open(os.path.join(slots, fn), "wb") as f:
                        f.write(b"SIMULATED SLOT FILE, NOT A KV CACHE\n" * 64)
                except Exception as e:
                    self._send({"error": str(e), "simulated": True})
                    return
            self._send({"filename": fn, "simulated": True})
            return
        if self.path.startswith("/completion"):
            self._send({"content": "simulated answer", "stop_type": "limit",
                        "timings": {"predicted_n": 2, "prompt_n": 1},
                        "simulated": True})
            return
        self.send_error(404)


def main():
    if "--version" in sys.argv:
        print(VERSION)
        return
    if "--help" in sys.argv or "-h" in sys.argv:
        print(HELP)
        return
    port = int(arg("--port", "8080"))
    print("SIMULATION: mock llama-server on port %d. No model loaded." % port, flush=True)
    HTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    main()