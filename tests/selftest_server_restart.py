#!/usr/bin/env python3
"""Two consecutive Server.start() calls on one port must give two processes.

The defect this tests: harness.py's arms share a port. If start() does not stop
the previous server, the next process cannot bind, /health is answered by the old
one, and every later arm silently measures the wrong process.

    python3 tests/selftest_server_restart.py <llama-server> <model.gguf> [port]

Exit 0 = second start got a new pid and the first pid is gone.
Exit 1 = old server survived (the pre-fix behaviour).
"""
import importlib.util, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("harness", os.path.join(HERE, "..", "harness.py"))
h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)

bin_path, model = sys.argv[1], sys.argv[2]
port = int(sys.argv[3]) if len(sys.argv) > 3 else 46081
slots = os.path.join(HERE, "..", "out_restarttest", "slots")

s = h.Server(bin_path, model, port, slots, [])
s.start(); p1 = s.proc.pid
print("first start  pid", p1)
time.sleep(1)
s.start(); p2 = s.proc.pid
print("second start pid", p2)
time.sleep(1)
alive1 = os.path.exists("/proc/%d" % p1)
s.kill9()
if alive1:
    print("FAIL: the first server is still running; /health answered from it")
    sys.exit(1)
if p1 == p2:
    print("FAIL: same pid twice")
    sys.exit(1)
print("PASS: new server on the port, previous one killed")
