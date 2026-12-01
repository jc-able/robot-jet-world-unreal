#!/usr/bin/env python3
"""Run a command while holding the project's exclusive Unreal lock (compiles, commandlets, -game runs).
Usage: Tools/ue/ue_lock.py [--wait SECONDS] <command> [args...]
--wait N: give up after N seconds (exit 75, prints the current holder). Without it, waits forever.
The lock is released when the command exits. The holder line is in .ue.lock."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import fcntl, os, subprocess, sys, time
LOCK = f'{RJ_ROOT}/.ue.lock'
args = sys.argv[1:]
wait = None
if args[:1] == ['--wait']:
    wait = float(args[1]); args = args[2:]
fd = open(LOCK, 'a+')
t0 = time.time()
while True:
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); break
    except BlockingIOError:
        if wait is not None and time.time() - t0 > wait:
            fd.seek(0); holder = fd.read().strip()
            print(f"[ue_lock] busy after {wait:.0f} s; holder: {holder}", file=sys.stderr); sys.exit(75)
        time.sleep(1.0)
fd.seek(0); fd.truncate()
fd.write(f"{os.getpid()} {time.strftime('%H:%M:%S')} {' '.join(args)[:300]}\n"); fd.flush()
w = time.time() - t0
if w > 1:
    print(f"[ue_lock] waited {w:.0f} s for the project lock", file=sys.stderr, flush=True)
sys.exit(subprocess.call(args))
