#!/usr/bin/env python3
"""Run a command and sample the RSS of its whole process tree every 0.5 s.

    rss_sampler.py OUT.json -- COMMAND [ARGS...]

Writes OUT.json: the peak of the tree's summed RSS, the largest single-process
RSS seen, and each process's last sampled RSS (its RSS near its exit).
macOS and Linux, via `ps -A -o pid=,ppid=,rss=` (RSS in KiB).
"""
import json
import subprocess
import sys
import time


def tree_rss(root):
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss="],
                         capture_output=True, text=True).stdout
    kids, rss = {}, {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 3:
            continue
        pid, ppid, r = map(int, parts)
        kids.setdefault(ppid, []).append(pid)
        rss[pid] = r
    seen, stack = {}, [root]
    while stack:
        p = stack.pop()
        if p in rss:
            seen[p] = rss[p]
        stack.extend(kids.get(p, []))
    return seen


def main():
    out_path = sys.argv[1]
    cmd = sys.argv[3:] if sys.argv[2] == "--" else sys.argv[2:]
    proc = subprocess.Popen(cmd)
    peak_sum, peak_one, last = 0, 0, {}
    t0 = time.monotonic()
    while proc.poll() is None:
        s = tree_rss(proc.pid)
        if s:
            peak_sum = max(peak_sum, sum(s.values()))
            peak_one = max(peak_one, max(s.values()))
            last.update(s)
        time.sleep(0.5)
    gib = 1024 * 1024
    res = {
        "cmd": cmd, "exit": proc.returncode, "wall_s": round(time.monotonic() - t0, 1),
        "peak_tree_rss_gib": round(peak_sum / gib, 2),
        "peak_one_process_gib": round(peak_one / gib, 2),
        "last_rss_gib_by_pid": {str(k): round(v / gib, 2) for k, v in
                                sorted(last.items(), key=lambda kv: -kv[1])},
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
