# Cache builder (own copy of the upstream recipe, src/package_agent.py cache-builder): start the real server once so SGLang compiles
# everything for the shapes the agent uses, then pack venv + caches as /kaggle/working/sgl-intel-prebuilt.tar.zst. Submissions pin
# THIS kernel's output instead of a third party's.
import shutil, subprocess
from PIL import Image as _BImage

if chromium.wait():
    print('warning: Chromium install returned an error')
_ready = MANAGER.wait_until(60 * 60)
print(f'[cache-builder] model ready={_ready} at {time.time() - NOTEBOOK_START_TIME:.0f}s')
if not _ready:
    raise RuntimeError('the model server did not become ready: nothing to pack')
# Warm the request shapes of the agent (actor image + coach conversation with thinking), so their kernels are in the cache.
for _wh in ((1024, 640), (1024, 576), (768, 480), (1024, 1024)):
    _im = _BImage.new('RGB', _wh, (40, 44, 52))
    for _ in range(2):
        MANAGER.flash.generate('You play a game.', [_im], 'Say ok.', '', 8, 'line')
    _convo = CoachConvo()
    MANAGER.flash.generate('Reply in the required format. SCREEN: ...', [_im, _im], 'What is on screen? Reply: SCREEN: ...', 'SCREEN:', 200, 'plan', None, _convo)
    MANAGER.flash.generate('Reply in the required format. SCREEN: ...', [_im], 'Next turn. Reply: SCREEN: ...', 'SCREEN:', 200, 'plan', None, _convo)
if not (Path('/tmp/sgl-intel/venv').is_dir() and Path('/tmp/sgl-intel/cache').is_dir()):
    raise RuntimeError('/tmp/sgl-intel/{venv,cache} missing: nothing to pack')
_t = time.time()
if shutil.which('zstd'):
    _out, _cmd = '/kaggle/working/sgl-intel-prebuilt.tar.zst', 'tar -I "zstd -3 -T0" -cf /kaggle/working/sgl-intel-prebuilt.tar.zst -C /tmp/sgl-intel venv cache'
elif shutil.which('pigz'):
    _out, _cmd = '/kaggle/working/sgl-intel-prebuilt.tar.gz', 'tar -I "pigz -1" -cf /kaggle/working/sgl-intel-prebuilt.tar.gz -C /tmp/sgl-intel venv cache'
else:
    _out, _cmd = '/kaggle/working/sgl-intel-prebuilt.tar', 'tar -cf /kaggle/working/sgl-intel-prebuilt.tar -C /tmp/sgl-intel venv cache'
subprocess.run(_cmd, shell=True, check=True)
print(f'[cache-builder] packed {_out} in {time.time() - _t:.0f}s ({Path(_out).stat().st_size / 1e9:.2f} GB)')
with open('/kaggle/working/cache_manifest.json', 'w') as _f:
    json.dump({'file': _out, 'bytes': Path(_out).stat().st_size, 'ready_s': round(time.time() - NOTEBOOK_START_TIME)}, _f)
