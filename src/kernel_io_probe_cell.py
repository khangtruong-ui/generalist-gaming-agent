# [kernel-io-probe] How fast can the 185 GB of model weights be read from /kaggle/input, as a function of reader threads?
# Startup of every GGA notebook is dominated by this read (sub_001: 321 s, sub_004: 695 s on two machines). Each trial reads
# DIFFERENT files (cold page cache) with N threads x 32 MiB chunks, like `precache` in the notebooks; results go to
# /kaggle/working/eval/io_probe.json. Run on the RTX PRO 6000 configuration (same storage path as the scored rerun).
import os, time, threading, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
root = next(Path('/kaggle/input').rglob('model.safetensors.index.json')).parent
files = sorted(p for p in Path('/kaggle/input').rglob('*.safetensors') if 'flash-next-w4a16' in str(p))
print('model dir', root, 'files', len(files), 'GB', sum(p.stat().st_size for p in files) / 1e9, flush=True)
CH = 32 * 1024 * 1024
def read_chunk(a):
    path, off = a
    buf = bytearray(CH)
    with open(path, 'rb') as f:
        f.seek(off); n = f.readinto(buf)
    return n
def trial(threads, byte_budget, start_file):
    chunks, tot, i = [], 0, start_file
    while tot < byte_budget and i < len(files):
        sz = files[i].stat().st_size
        for off in range(0, sz, CH):
            chunks.append((str(files[i]), off)); tot += min(CH, sz - off)
        i += 1
    t = time.time()
    with ThreadPoolExecutor(threads) as ex:
        n = sum(ex.map(read_chunk, chunks))
    dt = time.time() - t
    return dict(threads=threads, GB=round(n / 1e9, 2), s=round(dt, 1), MBps=round(n / 1e6 / dt), next_file=i)
res, nxt = [], 0
for th in (3, 8, 16, 32, 64, 3, 16, 32):
    if nxt >= len(files) - 1: break
    r = trial(th, 14e9, nxt); nxt = r['next_file']; res.append(r); print(json.dumps(r), flush=True)
os.makedirs('/kaggle/working/eval', exist_ok=True)
json.dump(res, open('/kaggle/working/eval/io_probe.json', 'w'))
