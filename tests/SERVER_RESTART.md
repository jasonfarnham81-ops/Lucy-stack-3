# Verifying the arm-restart fix

`FIXED.txt` says `harness.py`'s `Server.start()` now stops the previous arm's
server. That claim is checkable in about two minutes without running the seven
arms:

    python3 tests/selftest_server_restart.py <llama-server> <model.gguf> <free port>

Run against the pre-fix harness (commit `9fe08ac`), on a 0.5B Q4 CPU build:

    first start pid 9538
    second start pid 9549
    old process still alive: True
    RESULT FAIL old server survived

Run against the fixed harness (`a0c14a95`):

    first start pid 9638
    second start pid 9639
    old process still alive: False
    RESULT PASS new server, old killed

Both starts report `/health` ok in the failing case, which is the point: a live
old server makes a dead new one look healthy.
