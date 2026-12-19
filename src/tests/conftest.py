import io
import os
import sys
import tempfile
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
os.environ.setdefault("GGA_ROOT", str(Path.home() / "gga-kit-min" / "gga"))
WORK = Path(tempfile.mkdtemp(prefix="gga_agent_test_"))


def jpeg(color, size=(320, 200)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "JPEG")
    return b.getvalue()


class Obs:
    def __init__(self, t, color=(40, 40, 40), size=(320, 200), desc="a game", last_action=None):
        self.image = jpeg(color, size)
        self.elapsed_s, self.frame = t, int(t * 20)
        self.info = {"description": desc, "controls": "arrows", "remaining_s": 600 - t, "width": size[0], "height": size[1]}
        self.frames = [(t, self.image)]
        self.last_action, self.held, self.history = last_action, None, []


@pytest.fixture
def make_agent():
    """make_agent(**flags) -> (namespace, QwenAgent) with the model manager faked: ready, no coach, actor says 'wait 200'."""
    from agent.loader import load_agent

    def build(**flags):
        ns = load_agent(str(WORK / ("wd%d" % len(list(WORK.iterdir())))), flags=flags)
        ns["MANAGER"].ready = lambda: True
        ns["MANAGER"].generate = lambda *a, **k: "wait 200"
        ns["BACKGROUND_COACH"].available = lambda: False      # no coach request is ever started
        a = ns["QwenAgent"]()
        from gga.protocol import tools
        a._tools = tools(320, 200)
        return ns, a

    return build
