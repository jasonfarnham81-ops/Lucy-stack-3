#!/usr/bin/env bash
# Stub nvidia-smi for the simulation lane. It reports a 4070 Ti because that is
# the string run_4070ti.sh gates on, and it says SIMULATED STUB in every field a
# human would read. It queries no hardware.
echo "SIMULATED STUB: no GPU was queried" >&2
case "$*" in
  *"--query-gpu=name,memory.total,driver_version"*)
    echo "NVIDIA GeForce RTX 4070 Ti (SIMULATED STUB), 12282 MiB, 000.00.00" ;;
  *"--query-gpu=name,memory.total,memory.used,driver_version"*)
    echo "NVIDIA GeForce RTX 4070 Ti (SIMULATED STUB), 12282 MiB, 0 MiB, 000.00.00" ;;
  *"--query-compute-apps"*)
    echo "" ;;
  *"-q"*)
    for i in $(seq 1 12); do echo "SIMULATED STUB: this is not a GPU dump line $i"; done ;;
  *)
    echo "SIMULATED STUB: no GPU was queried" ;;
esac