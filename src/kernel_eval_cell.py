# [kernel-eval] In-kernel evaluation on the RTX PRO 6000 (replaces the serve + demo cells of a submission notebook).
# Plays EVAL_GAMES for EVAL_MINUTES each with the notebook's own Agent against the REAL model server, through the
# same gga.game.Game class the gateway uses (lockstep 20 fps, the game does not wait for the agent).
# Writes to /kaggle/working/eval/: summary.json, per-game trace/jsonl + screenshots + coach replies, gpu.csv, server log tail.
# SCORES: the public kit has no score readers (gga/readers is empty), so the 4 sample games read score=None. The extra games
# (dataset khangtruong1108/gga-extra-games, src/extra_games/) carry their own page-side reader; the `gga-overlay` cell registers
# them, and `game.get_score()` / `game.best_value` then give exactly what the gateway computes for a scored game
# (best valid reading, normalized with games.json scoring). Per game: summary `score` ([0,1]), `raw_best`, `reading`; run-level
# `scores.json` + `mean_score_extra`. Also measured: startup time, latency (thought_s, wall_latency_s), refused actions,
# stuck fraction, behaviour modes, coach busy fraction, VRAM.
import csv as _csv, hashlib as _hashlib, json as _json, os as _os, statistics as _stats, subprocess as _sp, threading as _th, time as _time
from collections import Counter as _Counter
from pathlib import Path as _Path

EVAL_GAMES = ['asteroid_capitalist', 'blarglike', 'cavebots', 'off_line']   # patched by src/kernel_eval.py
EVAL_MINUTES = 10.0                                                          # patched by src/kernel_eval.py
EVAL_SHOT_EVERY_S = 20.0                                                     # one screenshot per N game seconds
EVAL_DIR = _Path('/kaggle/working/eval')
EVAL_DIR.mkdir(parents=True, exist_ok=True)


def _smi(fields):
    try:
        out = _sp.run(['nvidia-smi', f'--query-gpu={fields}', '--format=csv,noheader,nounits'],
                      capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
        return [[x.strip() for x in line.split(',')] for line in out]
    except Exception:
        return []


GPU_INFO = _smi('name,memory.total,driver_version')
print('GPU:', GPU_INFO)
if not _os.environ.get('GGA_EVAL_ANY_GPU') and not any('RTX PRO 6000' in ' '.join(r) for r in GPU_INFO):
    raise RuntimeError(f'not the RTX PRO 6000 (check competition source + docker image + machine_shape): {GPU_INFO}')

_gpu_stop = _th.Event()


def _gpu_sampler():
    with open(EVAL_DIR / 'gpu.csv', 'w', newline='') as f:
        w = _csv.writer(f)
        w.writerow(['t_since_start_s', 'util_gpu_pct', 'util_mem_pct', 'mem_used_mib', 'mem_total_mib', 'power_w', 'temp_c'])
        while not _gpu_stop.is_set():
            rows = _smi('utilization.gpu,utilization.memory,memory.used,memory.total,power.draw,temperature.gpu')
            if rows:
                w.writerow([round(_time.time() - NOTEBOOK_START_TIME, 1)] + rows[0])
                f.flush()
            _gpu_stop.wait(3.0)


_th.Thread(target=_gpu_sampler, daemon=True).start()


def _pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else None


def _vram_peak():
    try:
        vals = [float(r[3]) for r in _csv.reader(open(EVAL_DIR / 'gpu.csv')) if r and r[0] != 't_since_start_s' and len(r) > 3]
        return max(vals) if vals else None
    except Exception:
        return None


from gga.game import Game

if chromium.wait():
    print('warning: Chromium install returned an error')
_ready = MANAGER.wait_until(SERVE_AT_S)
STARTUP_S = round(_time.time() - NOTEBOOK_START_TIME, 1)
print(f'[eval] model ready={_ready} state={MANAGER.state} startup={STARTUP_S}s (limit 900 s)')
READY_AT_S = STARTUP_S if _ready else None
# A slow disk can push the model past the 900 s limit; the games must still be played WITH the model to say anything about behaviour.
# `startup_s` / `model_ready` keep the limit-based verdict; `ready_at_s` is when the server actually answered (waits up to ~1 h more).
if not _ready:
    if MANAGER.wait_until(SERVE_AT_S + 3300):
        READY_AT_S = round(_time.time() - NOTEBOOK_START_TIME, 1)
    print(f'[eval] model not ready within the limit; late wait ended: ready_at_s={READY_AT_S}')
_json.dump(dict(startup_s=STARTUP_S, model_ready=bool(_ready), ready_at_s=READY_AT_S, state=str(MANAGER.state), gpu=GPU_INFO),
           open(EVAL_DIR / 'startup.json', 'w'))


def play_one(game_id, minutes):
    gdir = EVAL_DIR / game_id
    (gdir / 'shots').mkdir(parents=True, exist_ok=True)
    os0 = dict(globals().get('OURS_STATS', {}))
    cs0 = dict(COACH_STATS)                                          # COACH_STATS is cumulative over games: report per-game deltas
    game, pilot = Game(game_id), Agent()
    agent = getattr(pilot, 'player', None) or getattr(pilot, 'gemma', None)   # solver-router base: .player; start-step Agent (B2): .gemma
    rows, replies, errors_seen = [], [], []
    shot_next, wall0 = 0.0, _time.time()
    err = None
    try:
        game.initialize({'minutes': minutes})
        tools = game.tools()
        while not game.is_terminal():
            obs = game.get_observation()
            if obs.info.get('remaining_s') == 0.0:
                break
            count = agent.steps
            t0 = _time.time()
            try:
                action = pilot.step(obs, tools)
            except Exception as e:                                   # the real harness would fall back to skip
                errors_seen.append(repr(e)[:300])
                from gga.protocol import Action
                action = Action('skip')
            step_s = _time.time() - t0
            res = game.handle_tool(action.tool, action.params)
            role = agent.mode if agent.steps != count else 'opening'
            row = dict(t=obs.elapsed_s, frame=obs.frame, step_s=round(step_s, 4), mode=role, tool=action.tool,
                       cmd=str(getattr(pilot, 'previous', ''))[:120], ok=res.get('ok', False), error=res.get('error'),
                       wall_latency_s=res.get('wall_latency_s'), effect_frame=res.get('frame'),
                       held=getattr(obs, 'held', None), sha=_hashlib.md5(obs.image).hexdigest()[:10])
            if role == 'act':
                row['response'] = str(getattr(agent, 'actor_reply', ''))[:300]
            rows.append(row)
            _coach = getattr(agent, 'last_coach', None) or getattr(agent, 'notes', None)   # B2 keeps the coach's notes in .notes
            if _coach and (not replies or replies[-1]['text'] != str(_coach)[:4000]):
                replies.append(dict(t=obs.elapsed_s, text=str(_coach)[:4000], review=getattr(agent, 'review', None)))
            if obs.elapsed_s >= shot_next:
                (gdir / 'shots' / f'{int(obs.elapsed_s):04d}.jpg').write_bytes(obs.image)
                shot_next = obs.elapsed_s + EVAL_SHOT_EVERY_S
    except Exception as e:
        err = repr(e)[:400]
        print(f'[eval] {game_id} crashed: {err}')
    finally:
        try:
            game.stop()
        except Exception as e:
            print('[eval] stop error', repr(e)[:200])
    score_norm, raw_best, reading = None, None, None
    try:                                 # after stop(): the frozen final score; None for games without a reader
        score_norm, raw_best = game.get_score(), game.best_value
        reading = {k: v for k, v in (getattr(game, 'reading', None) or {}).items() if k in ('state', 'value', 'best_value', 'reason')}
    except Exception as e:
        print('[eval] score read error', repr(e)[:200])
    try:
        stats = game.render_stats
    except Exception:
        stats = None
    try:
        cadence = dict(game.cadence_stats)
    except Exception:
        cadence = None
    th = [r['step_s'] for r in rows]
    wl = [r['wall_latency_s'] for r in rows if r['wall_latency_s'] is not None]
    shas = [r['sha'] for r in rows]
    stuck = sum(1 for a, b in zip(shas, shas[1:]) if a == b) / max(1, len(shas) - 1)
    noop = sum(1 for r in rows if r['tool'] in ('skip', 'wait')) / max(1, len(rows))
    summ = dict(game=game_id, minutes=minutes, wall_s=round(_time.time() - wall0, 1), error=err, agent_errors=errors_seen[:5],
                turns=len(rows), thought_s=dict(median=_pct(th, .5), p95=_pct(th, .95), max=max(th) if th else None),
                wall_latency_s=dict(median=_pct(wl, .5), p95=_pct(wl, .95), max=max(wl) if wl else None),
                refused=sum(1 for r in rows if not r['ok'] and r['error'] != 'episode is stopped'),
                first_refusals=[(r['t'], r['tool'], r['error']) for r in rows if not r['ok']][:5],
                stuck_frac=round(stuck, 3), skip_wait_frac=round(noop, 3), modes=dict(_Counter(r['mode'] for r in rows)),
                tools=dict(_Counter(r['tool'] for r in rows)), coach_replies=len(replies), render=stats, cadence=cadence,
                coach_stats=dict(COACH_STATS),
                coach_game={k: round(COACH_STATS[k] - cs0.get(k, 0), 2) for k in COACH_STATS if isinstance(COACH_STATS[k], (int, float)) and k != 'think_budget'},
                score=score_norm, raw_best=raw_best, reading=reading,
                scored=game.reader is not None, ctl_events=len(getattr(agent, 'ctl_events', []) or []),
                ours_stats={k: v - os0.get(k, 0) for k, v in dict(globals().get('OURS_STATS', {})).items() if isinstance(v, (int, float))},   # per game (the counter is cumulative)
                 agent_flags=dict(globals().get('FLAGS', {})))
    with open(gdir / 'trace.jsonl', 'w') as f:
        for r in rows:
            f.write(_json.dumps(r, default=str) + '\n')
    _json.dump(replies, open(gdir / 'coach.json', 'w'), default=str)
    _json.dump(summ, open(gdir / 'summary.json', 'w'), indent=1, default=str)
    try:
        _json.dump(dict(events=getattr(agent, 'ctl_events', None), diag=list(getattr(agent, 'diagnostics', []))[-40:]),
                   open(gdir / 'agent_events.json', 'w'), default=str)
    except Exception:
        pass
    _cg = summ['coach_game']
    summ['coach_busy_frac'] = round(_cg.get('seconds', 0.0) / max(1.0, minutes * 60.0), 3)       # share of the episode a coach call was in flight
    summ['coach_fallback_frac'] = round(_cg.get('fallbacks', 0) / max(1, _cg.get('calls', 0)), 3)
    summ['coach_cached_frac'] = round(_cg.get('cached_tokens', 0) / max(1, _cg.get('prompt_tokens', 0)), 3)
    print(f"[eval] {game_id}: coach busy={summ['coach_busy_frac']} fallback={summ['coach_fallback_frac']} cached={summ['coach_cached_frac']} trims={_cg.get('trims')}")
    print(f"[eval] {game_id}: score={score_norm} raw={raw_best} turns={summ['turns']} thought p50/p95/max={summ['thought_s']} refused={summ['refused']} "
          f"stuck={summ['stuck_frac']} modes={summ['modes']} speed={(stats or {}).get('speed')}")
    return summ


ALL = []
for _g in EVAL_GAMES:
    try:
        ALL.append(play_one(_g, EVAL_MINUTES))
    except Exception as _e:
        print('[eval] fatal in', _g, repr(_e)[:300])
        ALL.append(dict(game=_g, error=repr(_e)[:300]))
_gpu_stop.set()
_time.sleep(3.5)
_scored = [g for g in ALL if g.get('score') is not None]
SCORES = dict(games={g['game']: dict(score=g['score'], raw_best=g.get('raw_best')) for g in _scored},
              mean_score=round(sum(g['score'] for g in _scored) / len(_scored), 4) if _scored else None,
              n_scored=len(_scored), n_played=len(ALL),
              note='mean over the games that have a reader (the extra games); the 4 sample games are unscored locally')
_json.dump(SCORES, open(EVAL_DIR / 'scores.json', 'w'), indent=1)
print('[eval] SCORES', _json.dumps(SCORES))
_server_log = ''
for _p in ('/kaggle/working/serve.log', '/kaggle/working/sglang.log'):
    try:
        _server_log = _Path(_p).read_text(errors='replace')[-6000:]
        break
    except Exception:
        pass
(EVAL_DIR / 'server_log_tail.txt').write_text(_server_log)
_json.dump(dict(startup_s=STARTUP_S, gpu=GPU_INFO, vram_peak_mib=_vram_peak(), games=ALL, coach_stats=dict(COACH_STATS), scores=SCORES,
                notebook_wall_s=round(_time.time() - NOTEBOOK_START_TIME, 1)), open(EVAL_DIR / 'summary.json', 'w'), indent=1, default=str)
print('[eval] DONE', _json.dumps(dict(startup_s=STARTUP_S, vram_peak_mib=_vram_peak())))
# leave only small files in /kaggle/working for the output download (the agent modules are small too)
