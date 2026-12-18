#!/usr/bin/env python3
"""Read a Kaggle kernel log WITHOUT flooding the context.

Kernel logs (`kaggle kernels output|logs`, <slug>.log) are JSON-lines `{"stream_name","time","data"}`; serve.log(.gz) is plain text whose
`server_args=` line alone is ~10 KB. Never `cat`/`tail` them. Use this instead:

    klog.py FILE                      # summary: line count, time span, longest line, key events (startup/ready/errors)
    klog.py FILE -g 'Precaching|ready|Traceback|Error' [-n 40] [-w 180]   # matching lines only, time-stamped, cut to -w chars
    klog.py FILE --tail 15            # last 15 lines, each cut to -w chars
Handles .gz and both formats. Output is capped (-n lines x -w chars).
"""
import argparse, gzip, json, re, sys

KEY = re.compile(r"Precaching: loaded|extracted in|Flash-Next ready|\[eval\]|Load weight end|Engine startup timings|Traceback|Error|OOM|killed|ready to roll", re.I)


def lines(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", errors="replace") as f:
        for raw in f:
            raw = raw.rstrip("\n")
            t, text = None, raw
            s = raw.lstrip(",[").rstrip(",]")
            if s.startswith("{") and '"data"' in s:
                try:
                    j = json.loads(s); t, text = j.get("time"), j.get("data", "").rstrip("\n")
                except Exception:
                    pass
            for part in (text.split("\n") or [""]):
                yield t, part


def show(t, text, w):
    ts = f"{t:8.1f}s " if isinstance(t, (int, float)) else "          "
    return ts + (text if len(text) <= w else text[:w] + f"...(+{len(text) - w})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file"); ap.add_argument("-g", "--grep"); ap.add_argument("-n", type=int, default=40)
    ap.add_argument("-w", type=int, default=180); ap.add_argument("--tail", type=int)
    a = ap.parse_args()
    rows = list(lines(a.file))
    if a.tail:
        for t, x in rows[-a.tail:]: print(show(t, x, a.w))
    elif a.grep:
        rx = re.compile(a.grep, re.I); n = 0
        for t, x in rows:
            if rx.search(x):
                print(show(t, x, a.w)); n += 1
                if n >= a.n: print(f"... capped at {a.n} matches"); break
    else:
        ts = [t for t, _ in rows if isinstance(t, (int, float))]
        print(f"{len(rows)} lines; time span {min(ts):.0f}-{max(ts):.0f}s" if ts else f"{len(rows)} lines (no timestamps)")
        print("longest line:", max((len(x) for _, x in rows), default=0), "chars")
        n = 0
        for t, x in rows:
            if KEY.search(x):
                print(show(t, x, a.w)); n += 1
                if n >= a.n: print("... capped"); break


if __name__ == "__main__":
    main()
