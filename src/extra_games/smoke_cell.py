# CPU smoke test of the extra games inside the real kit (Chromium + lockstep + gga.game.Game): does every game load without page
# errors, does the idle agent score 0, does a random-input agent score > 0 on the games that a random agent can progress in,
# and does Game.get_score() return a normalized value? Writes /kaggle/working/smoke.json. No model involved.
import json, os, random, subprocess, sys, time
from pathlib import Path

root = Path('/kaggle/input')
harness = next(root.rglob('gga/protocol.py')).parents[1]
kit = next(root.rglob('kit/wheels')).parent
chromium = subprocess.Popen(f'cp -r {kit}/browsers /tmp && chmod -R +x /tmp/browsers && dpkg -i {kit}/debs/*.deb > /dev/null 2>&1', shell=True)
subprocess.run(f'pip install -q --no-index --find-links {kit}/wheels playwright', shell=True, check=True)
subprocess.Popen(['Xvfb', ':99', '-screen', '0', '1920x1080x24'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.environ.update(GGA_SEED='0', DISPLAY=':99', PLAYWRIGHT_BROWSERS_PATH='/tmp/browsers')
chromium.wait()

OVERLAY_SRC_PLACEHOLDER = None   # replaced by src/extra_games/smoke.py with overlay.py's text
_extra = next(root.rglob('games_extra.json')).parent
_root = build_overlay(harness, _extra, '/kaggle/working/ggaroot')
sys.path.insert(0, str(_root)); os.environ['GGA_ROOT'] = str(_root)
from gga.game import Game
from gga.protocol import Action

GAMES = sorted(json.loads((_extra / 'games_extra.json').read_text())['games'])
SECONDS = float(os.environ.get('SMOKE_SECONDS', '45'))


class Idle:
    def step(self, obs, tools):
        return Action('skip')


class RandomInput:
    """Generic: starts with Space/Enter/click/any key, then random arrows / clicks / key taps. Knows no game."""
    def __init__(self):
        self.rng = random.Random(0); self.n = 0
    def step(self, obs, tools):
        self.n += 1
        w, h = int(obs.info['width']), int(obs.info['height'])
        r = self.rng.random()
        if self.n < 12:
            return [Action('press_key', {'key': 'Space'}), Action('press_key', {'key': 'Enter'}),
                    Action('click', {'x': w // 2, 'y': h // 2})][self.n % 3]
        if r < 0.5:
            return Action('press_key', {'key': self.rng.choice(['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'])})
        if r < 0.8:
            return Action('click', {'x': self.rng.randrange(w), 'y': self.rng.randrange(h)})
        return Action('press_key', {'key': self.rng.choice(['Space', 'Enter', 'r'])})


def play(game_id, agent, seconds):
    game = Game(game_id)
    t0, err, steps = time.time(), None, 0
    try:
        game.initialize({'minutes': seconds / 60.0})
        tools = game.tools()
        while not game.is_terminal():
            obs = game.get_observation()
            if obs.info.get('remaining_s') == 0.0:
                break
            a = agent.step(obs, tools)
            res = game.handle_tool(a.tool, a.params)
            steps += 1
            if not res.get('ok') and res.get('error') not in (None, 'episode is stopped'):
                err = err or str(res.get('error'))[:120]
    except Exception as e:
        err = repr(e)[:300]
    finally:
        game.stop()
    return dict(game=game_id, steps=steps, wall_s=round(time.time() - t0, 1), score=game.get_score(), raw=game.best_value, error=err,
                speed=(game.render_stats or {}).get('speed'), state_s=(game.render_stats or {}).get('state_s'),
                observer_failures=(game.render_stats or {}).get('observer_failures'))


out = []
for gid in GAMES:
    for name, ag in (('idle', Idle()), ('random', RandomInput())):
        try:
            r = play(gid, ag, SECONDS)
        except Exception as e:
            r = dict(game=gid, error=repr(e)[:300])
        r['agent'] = name
        out.append(r)
        print('[smoke]', json.dumps(r))
        json.dump(out, open('/kaggle/working/smoke.json', 'w'), indent=1)
print('[smoke] DONE')
