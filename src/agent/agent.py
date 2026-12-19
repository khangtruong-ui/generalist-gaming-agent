class QwenAgent:
    def __init__(self):
        self.last_elapsed = float('inf')
        self.desc = None
        self.game_epoch = 0
        self.table, self._tools_id = ToolTable([]), None
        self._new_game()

    # -- per-game state --------------------------------------------------------------------------------
    def reset_game(self):
        self.last_elapsed = float('inf')
        self.desc = None
        self._new_game()

    def _new_game(self):
        self.game_epoch = getattr(self, 'game_epoch', 0) + 1
        print('coach thinking so far:', COACH_STATS, '| ours:', OURS_STATS)
        if STEP_LAT:
            _s = sorted(STEP_LAT)
            print('agent step latency so far: n=%d median=%.3fs p95=%.3fs max=%.3fs' % (
                len(_s), _s[len(_s) // 2], _s[int(0.95 * (len(_s) - 1))], _s[-1]))
        self.steps = 0
        self.notes = ''
        self.big_before = None
        self.convo = CoachConvo()
        self.journal = []
        self.turn_hold, self.turn_ops, self.turn_until, self.turn_t = False, None, None, 0.0
        self.turn_live, self.turn_live_prev, self.turn_moves, self.turn_still = 0.0, 0.0, 0, 0
        self.last_prog_s = 0.0
        self.plan_t = None
        self.pending_plan = None
        self.coach_reply_can_act = False
        self.log = deque(maxlen=8)          # {'t', 'cmd', 'change', 'active', 'key', 'ops', 'commit'}
        self.frames = deque(maxlen=48)      # (elapsed, jpeg bytes)
        self.prev_small = None
        self.frozen = 0
        self.scores = deque(maxlen=6)
        self.pointer = None
        self.use_sequence = True
        self.seq_refusals = 0
        self.last_tool = None
        self.noop = {}                      # screen_key -> set of commands that changed nothing there
        self.unstick_i = 0
        self.last_action = 'none'
        self.thought_s = 0.0
        self.mode = ''
        self.run_entry = None               # log entry whose program ran during the last interval
        self.next_entry = None              # sent last step; it starts at the next observation
        self.commit_until = -1.0
        self.lat_est = 0.4                  # game seconds from a model step to its program's start
        self.win_active = 0.0               # largest change since the last model step
        self.union, self.full = None, False
        self.box = self.fbox = None         # crop box in screen px / frame px, None = whole frame
        self.view_box = None
        self.ctl = None                     # the coach's running controller (Controller) or None
        self.ctl_cur = self.ctl_prev = None # controller views of this and the previous observation
        self.ctl_note = ''                  # why the last controller was rejected or dropped (told to the coach)
        self.ctl_events = []                # start / stop / reject events (diagnostic logs)
        self.ctl_track = CtlTracker()       # objects of the game area: the player (s.me()), static pixels
        self.ctl_vnow = None                # controller view of this observation (the tracker's)
        self.ctl_samples = deque(maxlen=3)  # recent views for compile-time controller dry-run
        self.reflections = deque(maxlen=REFLECT_KEEP)   # [ours] failure lessons (el, text)
        self.reflect_dirty = False
        self.last_stall_frame_at = -1e9     # [ours] stall-only second actor frame
        self.scene_pre_small = None         # [ours] game area just before the change that stopped the controller
        self.ctl_held = None                # (code, el): a valid controller the coach wrote across a scene change
        self.turn_seen, self.turn_sent_n, self.turn_dead, self.turn_ban = 0.0, 0, 0, False   # turns-mode effect check
        self.mode_note = ''                 # told to the coach: why MODE: turns was switched off
        self.probe, self.probe_text, self.probe_shown = None, '', 0     # lever 1: control-discovery probe
        self.click_marks = deque(maxlen=MARK_KEEP)    # lever 2: (px, py, t, label) of the last clicks, drawn on frames
        self.screen_wh = (1, 1)
        self.watchdog = ControllerWatchdog()          # lever 4
        self.force_plan = False             # a hand-back asks the coach for a fix at once

    # -- public interface ------------------------------------------------------------------------------
    def step(self, obs, tools):
        t0 = time.time()
        pad = T('ACT_SECONDS')
        try:
            action, pad = self._step(obs, tools)
        except Exception as e:
            print('agent error:', repr(e)[:300])
            action = Action('skip')
        self.thought_s = time.time() - t0
        STEP_LAT.append(self.thought_s)
        del STEP_LAT[:-20000]
        time.sleep(max(0.0, pad - self.thought_s))
        return action

    # -- core --------------------------------------------------------------------------------------------
    def _step(self, obs, tools):
        el = float(getattr(obs, 'elapsed_s', 0.0) or 0.0)
        info = getattr(obs, 'info', None) or {}
        desc = str(info.get('description', ''))
        receipt = getattr(obs, 'last_action', None) or {}
        restarted = any(d.get('code') in ('reload', 'relaunch') for d in (receipt.get('dropped') or []))
        if restarted or el < self.last_elapsed - 0.5 or (self.desc is not None and desc != self.desc):
            self._new_game()
        self.desc = desc
        self.last_elapsed = el
        if id(tools) != self._tools_id:
            self.table, self._tools_id = ToolTable(tools), id(tools)

        frame = Image.open(io.BytesIO(obs.image)).convert('RGB')
        W = int(info.get('width') or frame.size[0])
        H = int(info.get('height') or frame.size[1])
        self.screen_wh = (W, H)

        # screen change in the interval that just ended
        small = _small(frame)
        _pre_small = self.prev_small
        delta = 1.0 if self.prev_small is None else float(np.abs(small - self.prev_small).mean())
        motion = 0.0
        recent = list(getattr(obs, 'frames', None) or [])
        if len(recent) >= 2:
            a, b = _jpeg_of(recent[0]), _jpeg_of(recent[-1])
            if a and b:
                motion = float(np.abs(_small(Image.open(io.BytesIO(b))) - _small(Image.open(io.BytesIO(a)))).mean())
        active = max(delta, motion) if self.prev_small is not None else 1.0
        # A reply takes effect at the grid point of the NEXT observation, so the change seen now belongs to the
        # program that was running before this point, not to the one sent last step (that one starts now).
        if self.run_entry is not None and self.prev_small is not None:
            e = self.run_entry
            e['change'] = max(e['change'] or 0.0, delta)
            e['active'] = max(e['active'], active)
        ran = self.run_entry
        if self.next_entry is not None:
            self._finish(self.run_entry)
            self.run_entry, self.next_entry = self.next_entry, None
            self.lat_est = _clamp(0.7 * self.lat_est + 0.3 * (el - self.run_entry['t']), 0.2, 1.5)
            self.commit_until = el + self.run_entry['commit']
        self.win_active = max(self.win_active, active)
        self.turn_still = self.turn_still + 1 if active < FROZEN_EPS else 0
        self.prev_small = small
        skey = _screen_key(small)

        refused = _refusal(getattr(obs, 'last_action', None))
        if refused and self.last_tool == 'sequence':
            self.seq_refusals += 1
            if self.seq_refusals >= 3:
                self.use_sequence = False      # harness keeps refusing programs: degrade to single tools
        elif self.last_tool == 'sequence':
            self.seq_refusals = 0

        self._update_crop(frame, W, H)
        if (OURS_CTL_RESUME and delta > BIG_CHANGE and _pre_small is not None and self.ctl is not None
                and self.ctl.on):
            self.scene_pre_small = _pre_small
            OURS_STATS['ctl_scene_stop'] += 1
        if delta > BIG_CHANGE:
            self.coach_reply_can_act = False
            self.turn_ban, self.turn_dead, self.mode_note = False, 0, ''     # a new screen: turns may work again
            if self.frames and self.steps > 2:
                self.big_before = (self.frames[-1][0], self.frames[-1][1], el)   # the screen just before a scene change
        self.frames.append((el, obs.image))
        try:
            held = ran['cmd'] if ran is not None and el - ran['t'] < 2.0 else None
            self.ctl_vnow = ctl_view(frame, self.fbox)
            self.ctl_samples.append((el, self.ctl_vnow))
            self.ctl_track.update(self.ctl_vnow, el, held, scene_change=delta > BIG_CHANGE)
        except Exception as e:
            print('ctl tracker error:', repr(e)[:160])
            self.ctl_vnow = None
        self.steps += 1

        if not MANAGER.ready():   # model server still loading or restarting: cheap probes, no model
            self.mode = 'no-model'
            ops = parse_program(UNSTICK[self.unstick_i % len(UNSTICK)])
            self.unstick_i += 1
            return self._send(ops, W, H, el, None), 1.0

        if FLAGS['probe']:
            res = self._probe_step(info, small, W, H, el, skey)
            if res is not None:
                return res

        since = None if self.plan_t is None else el - self.plan_t
        need_plan = (since is None or since >= (CTL_PLAN_EVERY_S if self.ctl is not None and self.ctl.on
                                               else T('PLAN_EVERY_S'))
                     or (self.frozen >= 3 and since >= T('PLAN_MIN_GAP_S'))
                     or (delta > BIG_CHANGE and since >= T('PLAN_MIN_GAP_S'))
                     or (self._looping() and since >= T('PLAN_MIN_GAP_S'))
                     or (self.force_plan and since >= 2.0))

        if self.pending_plan is not None:
            fut, fut_epoch = self.pending_plan
            if fut.done():
                try:
                    advice = fut.result()
                except Exception as e:
                    print('coach error:', repr(e)[:200])
                    advice = ''
                self.pending_plan = None
                if fut_epoch == self.game_epoch and advice and self.plan_t is not None and el - self.plan_t <= COACH_STALE_S:
                    self._read_advice(advice, self.plan_t, allow_actions=self.coach_reply_can_act)
        if self.turn_hold and not (self.ctl is not None and self.ctl.on):
            # turns: ask again once the coach's move has played and the screen has settled
            need_plan = (self.turn_ops is None and self.turn_until is not None and el >= self.turn_until
                         and (self.turn_still >= 3 or el >= self.turn_until + TURN_SETTLE_MAX_S))
        if need_plan and self.pending_plan is None and BACKGROUND_COACH.available():
            self.coach_reply_can_act = True
            self.force_plan = False
            self.pending_plan = (BACKGROUND_COACH.start(self._plan_request(info, el, refused)), self.game_epoch)
            self.plan_t = el

        # [ours] a hit flash / explosion / shake stopped the controller as a 'scene change': resume it once the
        # game area looks as it did before (a real new screen - game over, menu, next level - stays with the coach)
        if (OURS_CTL_RESUME and self.ctl is not None and not self.ctl.on and self.ctl.stopped == 'scene change'
                and self.scene_pre_small is not None and 0.4 <= el - self.ctl.stop_t <= 10.0
                and delta <= BIG_CHANGE and not self.turn_hold
                and float(np.abs(small - self.scene_pre_small).mean()) < 0.5 * BIG_CHANGE):
            self.ctl.on, self.ctl.still, self.ctl.renewed = True, 0, max(self.ctl.renewed, el - CTL_MAX_S + 10.0)
            self.ctl_cur = self.ctl_prev = None
            self.scene_pre_small = None
            self.ctl_events.append(f'auto-resume {el:.1f}s (the game area came back)')
            OURS_STATS['ctl_resume'] += 1
        # The coach's controller plays every grid point between model replies (variant C).
        if self.ctl is not None and self.ctl.on:
            res = self._ctl_step(frame, el, delta, refused, W, H, skey)
            if res is not None:
                return res

        # Turns mode: the coach's move is the only input until its next reply.
        if self.turn_hold and not (self.ctl is not None and self.ctl.on):
            if el - self.turn_t > COACH_STALE_S + 15.0:
                self.turn_hold, self.turn_ops = False, None     # no reply for too long: the actor plays
            elif self.turn_ops:
                ops, self.turn_ops = self.turn_ops, None
                self.mode = 'turn'
                self.turn_moves += 1
                self.turn_seen, self.turn_sent_n = 0.0, self.turn_sent_n + 1
                act = self._send(ops, W, H, el, skey)
                self.turn_until = el + self.lat_est + self.last_prog_s + TURN_SETTLE_S
                return act, 0.0
            else:
                self.turn_seen = max(self.turn_seen, active)
                if self.turn_until is not None and el >= self.turn_until + TURN_QUIET_S:
                    self.turn_live = max(self.turn_live, active)
                self.mode = 'turn-wait'
                return Action('skip'), 0.0

        # Let the timed part of the running program finish: a reply now would cut it (the model plans
        # "move, then jump"; without this only the first ~0.4 s of every program ever ran).
        if (self.run_entry is not None and el + self.lat_est < self.commit_until - 0.05
                and delta <= BIG_CHANGE and not refused):
            self.mode = 'commit'
            return Action('skip'), 0.0

        self.frozen = self.frozen + 1 if self.win_active < FROZEN_EPS else 0
        self.win_active = 0.0

        if (self.frozen >= UNSTICK_AFTER and self.frozen % 2 == 0
                and (coach_reads_menu(self.notes) or (self.frozen >= 60 and self.frozen % 8 == 0))):
            self.mode = 'unstick'
            text = UNSTICK[self.unstick_i % len(UNSTICK)]
            self.unstick_i += 1
        else:
            self.mode = 'act'
            img = self._view(frame, marks=True, el=el)
            try:
                imgs, prompt = [img], self._act_prompt(info, el, refused, skey)
                if OURS_STALL_FRAME:
                    imgs, prompt = self._stall_inputs(img, el, refused, prompt)
                text = MANAGER.generate(SYSTEM_ACT, imgs, prompt, '', T('ACT_MAX_TOKENS'), 'line')
            except Exception as e:
                print('actor error:', repr(e)[:160])
                text = ''

        ops = parse_program(text)
        if self.mode == 'act' and not ops and self.frozen < 3:
            good = self._last_good()
            if good:
                ops, self.mode = good, 'repeat'   # no dead turn: keep playing what last moved the screen
        return self._send(ops, W, H, el, skey), T('ACT_SECONDS')

    def _probe_step(self, info, small, W, H, el, skey):
        """Lever 1: the first seconds of a game are a scripted control probe (what does each input do?); None once it is over."""
        if self.probe is None:
            self.probe = ControlProbe(probe_candidates(str(info.get('controls', '')), str(info.get('description', ''))))
            self.probe_t0 = el
        pr = self.probe
        if pr.done:
            return None
        if self.steps < 3:                                # the start step may still be leaving a title screen
            self.mode = 'probe-wait'
            return Action('skip'), 0.0
        if (self.ctl is not None and self.ctl.on) or el - self.probe_t0 > PROBE_WINDOW_S:
            pr.done = True
            self.probe_text = pr.table()
            return None
        prog = pr.next_program(small)
        if pr.done:
            self.probe_text = pr.table()
            OURS_STATS['probe_rows'] = len(pr.rows)
            return None
        if prog is None:
            self.mode = 'probe-wait'
            return Action('skip'), 0.0
        self.mode = 'probe'
        return self._send(parse_program(prog), W, H, el, skey), 0.0

    def _send(self, ops, W, H, el, skey):
        comp = Compiler(W, H, self.table, self.pointer, self.box)
        action = comp.compile(ops, self.use_sequence)
        for px, py, label in comp.marks:
            self.click_marks.append((px, py, el, label))
        self.last_prog_s = comp.committed_ms / 1000.0
        self.pointer = (comp.px, comp.py)
        self.last_tool = action.tool
        cmd = fmt_program(ops) or 'skip'
        self.last_action = f'[{self.mode}] {cmd}'
        entry = {'t': el, 'cmd': cmd, 'change': None, 'active': 0.0, 'key': skey if ops else None,
                 'ops': ops if self.mode in ('act', 'repeat') and ops else None,
                 'commit': min(comp.committed_ms / 1000.0, COMMIT_MAX_S) if action.tool == 'sequence' else 0.0}
        self.log.append(entry)
        self.next_entry = entry
        return action

    def _finish(self, e):
        """A program was replaced: if the screen never moved while it ran, remember it did nothing here."""
        if e is not None and e['key'] and e['change'] is not None and e['active'] < FROZEN_EPS:
            self.noop.setdefault(e['key'], set()).add(e['cmd'])

    def _last_good(self):
        for e in reversed(list(self.log)[-5:]):
            if e['ops'] and e['change'] is not None and e['active'] >= FROZEN_EPS:
                return e['ops']
        return None

    # -- game-area crop --------------------------------------------------------------------------------
    def _update_crop(self, frame, W, H):
        if not CROP or self.full:
            self.box = self.fbox = None
            return
        b = content_box(frame)
        if b is None:                          # the game reaches the page edge: whole frame for this game
            self.full, self.box, self.fbox = True, None, None
            return
        u = self.union
        self.union = b if u is None else (min(u[0], b[0]), min(u[1], b[1]), max(u[2], b[2]), max(u[3], b[3]))
        fw, fh = frame.size
        x0, y0, x1, y1 = self.union
        x0, y0 = max(0.0, x0 - CROP_MARGIN * fw), max(0.0, y0 - CROP_MARGIN * fh)
        x1, y1 = min(float(fw), x1 + CROP_MARGIN * fw), min(float(fh), y1 + CROP_MARGIN * fh)
        if (x1 - x0 < CROP_MIN_SIDE * fw or y1 - y0 < CROP_MIN_SIDE * fh
                or (x1 - x0) * (y1 - y0) > (1 - CROP_MIN_CUT) * fw * fh):
            self.box = self.fbox = None
            return
        self.fbox = tuple(int(round(v)) for v in (x0, y0, x1, y1))
        sx, sy = W / fw, H / fh
        self.box = (int(round(x0 * sx)), int(round(y0 * sy)), int(round(x1 * sx)), int(round(y1 * sy)))

    def _view(self, frame, side=None, marks=False, el=0.0):
        """What the model sees: the game area (or the whole frame), at least UPSCALE_TO px, grid on top."""
        im = frame.crop(self.fbox) if self.fbox else frame.copy()
        s0 = max(im.size)
        if s0 < UPSCALE_TO:
            k = min(3, -(-UPSCALE_TO // s0))
            im = im.resize((im.size[0] * k, im.size[1] * k), Image.NEAREST)
        side = side or IMG_SIDE
        im.thumbnail((side, side))
        self.view_box = self.box
        out = grid_overlay(im) if GRID_OVERLAY else im
        if marks and FLAGS['overlay'] and self.click_marks:
            W, H = self.screen_wh
            out = draw_marks(out, self.click_marks, self.pointer, self.box or (0, 0, W, H), el)
        return out

    def _looping(self):
        if len(self.log) < 4:
            return False
        last = list(self.log)[-4:]
        same = len({e['cmd'] for e in last}) == 1
        changes = [e['change'] for e in last if e['change'] is not None]
        return same and bool(changes) and max(changes) < 0.02

    # -- prompts ---------------------------------------------------------------------------------------
    def _brief(self, info):
        parts = []
        for key in ('title', 'genre'):
            if info.get(key):
                parts.append(f'{key.capitalize()}: {info[key]}')
        parts.append(f"Brief: {info.get('description', '')}")
        parts.append(f"Controls: {info.get('controls', '')}")
        return '\n'.join(parts)

    def _log_text(self, n):
        rows = []
        for e in list(self.log)[-n:]:
            ch = 'not seen yet' if e['change'] is None else f"{100 * e['change']:.1f}%"
            rows.append(f"  t={e['t']:.0f}s: {e['cmd'][:90]} -> screen change while it ran: {ch}")
        return '\n'.join(rows) if rows else '  (none yet)'

    def _warnings(self, refused, skey):
        w = []
        if refused:
            w.append(f'The game refused your previous input: {refused}')
        if self.frozen >= 3:
            w.append(f'The screen has not changed for {self.frozen} replies: your inputs are not working. '
                     'Try something different (click a visible button, Enter, Space, other keys).')
        if self._looping():
            w.append('You repeated the same input 4 times with almost no effect. Change it.')
        dead = sorted(self.noop.get(skey, ()))[:5]
        if dead:
            w.append('On this screen these inputs did nothing: ' + ' | '.join(d[:60] for d in dead))
        return '\n'.join(w)

    def _time(self, info, el):
        rem = info.get('remaining_s')
        return f'Game time: {el:.0f} s played' + (f', {float(rem):.0f} s left.' if rem is not None else '.')

    def _stall_inputs(self, current, el, refused, prompt):
        """[ours; evgendvorkin's 'Fast Actor' idea, dosjannazirbayev's shape] stalled -> also an earlier 384 px frame."""
        if (refused or not (self.frozen >= 3 or self._looping()) or coach_reads_menu(self.notes)
                or el - self.last_stall_frame_at < 5.0):
            return [current], prompt
        earlier = next(((t, j) for t, j in reversed(self.frames) if 1.5 <= el - t <= 5.0), None)
        if earlier is None:
            return [current], prompt
        try:
            t, jpeg = earlier
            previous = Image.open(io.BytesIO(jpeg)).convert('RGB')
            if self.fbox is not None:
                previous = previous.crop(self.fbox)
            previous.thumbnail((384, 384))
            self.last_stall_frame_at = el
            OURS_STATS['stall_frame'] = OURS_STATS.get('stall_frame', 0) + 1
            hint = (f'First image: {el - t:.1f} seconds ago. Second image: NOW. Use the second image for '
                    'coordinates. Compare your last inputs with what visibly changed.')
            return [previous, current], hint + '\n' + prompt
        except Exception as e:
            print('stall frame error:', repr(e)[:120])
            return [current], prompt

    def _act_prompt(self, info, el, refused, skey):
        text = [self._brief(info), self._time(info, el)]
        if self.notes:
            text.append('NOTES from your coach:\n' + self.notes)
        if OURS_REFLECT and self.reflections:
            text.append('LESSONS from earlier failed tries in this game (apply the change): '
                        + ' | '.join(r for _, r in self.reflections))
        text.append('Recent inputs (oldest first):\n' + self._log_text(4))
        w = self._warnings(refused, skey)
        if w:
            text.append('WARNING: ' + w)
        text.append('The screenshot is NOW. Your commands:')
        return '\n'.join(text)

    def _plan_request(self, info, el, refused):
        imgs = self._plan_images(el)
        if self.convo.turns:
            imgs = imgs[-2:]      # earlier screenshots are already in the conversation
        text = ([] if self.convo.turns else [self._brief(info)]) + [self._time(info, el)]
        if self.convo.turns:
            pass                  # the conversation holds the coach's earlier replies
        elif self.journal:
            text.append(self._journal_text(el))
        elif self.notes:
            text.append('Your previous notes:\n' + self.notes)
        if self.scores:
            text.append('Score readings so far: ' + ', '.join(f'{t:.0f}s: {s}' for t, s in self.scores))
        if OURS_REFLECT and self.reflections and (self.reflect_dirty or not self.convo.turns
                                                  or self.convo.tokens >= CONVO_TRIM_AT):
            text.append('LESSONS from your earlier failed tries in this game (keep applying the change):\n'
                        + '\n'.join(f'- {r}' for _, r in self.reflections))
            self.reflect_dirty = False
        text.append('Recent inputs (oldest first):\n' + self._log_text(8))
        w = self._warnings(refused, _screen_key(self.prev_small))
        if w:
            text.append('WARNING: ' + w)
        if self.turn_hold:
            t = (f'MODE turns: only your ACT lines play ({self.turn_moves} moves so far); nothing else touched '
                 'the game since your last reply.')
            if self.turn_live_prev >= TURN_LIVE_EPS:
                t += (f' But with no input the screen kept changing by itself (up to '
                      f'{100 * self.turn_live_prev:.1f}% a step): if things move on their own, the game is live.')
            text.append(t)
        if self.mode_note:
            text.append('NOTE: ' + self.mode_note)
        if self.probe_text and self.probe_shown < 2:
            text.append(self.probe_text)
            self.probe_shown += 1
        text.append(self._ctl_brief(el))
        bb = self.big_before
        if bb is not None and (self.plan_t is None or bb[2] > self.plan_t):
            if all(abs(t - bb[0]) > 0.5 for t, _ in imgs):
                try:
                    imgs = [(bb[0], self._view(Image.open(io.BytesIO(bb[1])).convert('RGB')))] + imgs
                    text.append(f'The screen changed completely at t={bb[2]:.0f}s (a game over, a new level or a '
                                f'menu?). The FIRST image is the screen just before that, at t={bb[0]:.0f}s: '
                                'check it for what happened - what ended the run, or what was completed.'
                                + (' If the run ended, fill REFLECT.' if OURS_REFLECT else ''))
                except Exception as e:
                    print('death frame error:', repr(e)[:120])
            self.big_before = None
        ages = ', '.join(f'{el - t:.0f} s ago' for t, _ in imgs[:-1])
        diff = self._diff_image(imgs[-2][1], imgs[-1][1]) if len(imgs) >= 2 else None
        if diff is not None:
            text.append(f'Screenshots: {ages + ", " if ages else ""}and NOW, then a CHANGES image: the pixels '
                        'that changed from the screenshot before NOW to NOW in their own colours, everything '
                        'unchanged dark grey.')
            imgs = imgs + [(el, diff)]
        else:
            text.append(f'Screenshots: {ages + ", " if ages else ""}and NOW (last).'
                        + (' Nothing changed between the last two.' if len(imgs) >= 2 else ''))
        self._convo_trim(info, el)
        return (SYSTEM_PLAN_REFLECT if OURS_REFLECT else SYSTEM_PLAN, [im for _, im in imgs], '\n'.join(text), 'SCREEN:', T('PLAN_MAX_TOKENS'), 'plan',
                None, self.convo)

    def _turn_advice(self, fields):
        """MODE: turns -> the coach's ACT is the only input until its next reply (turn-based games)."""
        mode = re.sub(r'[^a-z]', ' ', fields.get('MODE', '').lower()).split()
        ops = parse_program('ACT: ' + fields['ACT']) if fields.get('ACT') else []
        busy = self.ctl is not None and self.ctl.on
        self.turn_live_prev, self.turn_live = self.turn_live, 0.0
        # gwu-1: the coach took 2048 for a turn game (15 moves in 4 min, 620 points against 3268 live);
        # the actor's harm in turn games came from blind clicks and drags, so turns needs a mouse move
        mouse = any(o.get('op') in ('click', 'clicks', 'drag') or (o.get('op') == 'hold' and o.get('buttons'))
                    for o in ops)
        if FLAGS['fix_turn_lockup']:
            # the moves played since the last reply: did the screen react at all? (a click on a screen that only
            # listens to keys changes nothing, and the coach would otherwise keep sending it - measured: 95% of a
            # game in 'turn-wait' while every click was dead)
            if self.turn_sent_n:
                self.turn_dead = self.turn_dead + 1 if self.turn_seen < TURN_EFFECT_EPS else 0
                self.turn_sent_n = 0
            if self.turn_dead >= TURN_MAX_DEAD and not self.turn_ban:
                self.turn_ban = True
                OURS_STATS['turn_ban'] = OURS_STATS.get('turn_ban', 0) + 1
                self.mode_note = (f'MODE turns was switched off: your last {self.turn_dead} turn moves changed nothing on '
                                  'the screen (the clicks hit nothing, or this screen listens to keys, not the mouse). '
                                  'Do not answer MODE: turns with clicks again here; try keys (arrows, WASD, Space, '
                                  'Enter), a different spot, or a controller.')
            if self.turn_ban:
                mouse = False
        if mode and mode[0].startswith('turn') and ops and mouse and not busy:
            self.turn_hold, self.turn_ops, self.turn_until = True, ops, None
            self.turn_t = self.last_elapsed
        else:
            self.turn_hold, self.turn_ops, self.turn_until = False, None, None

    def _convo_trim(self, info, el):
        """Cut a long conversation back to its last exchanges (one prefill, then appends are cached again)."""
        c = self.convo
        # Trim hysteresis: every trim rewrites the prefix, so SGLang's cache is lost and ~the whole conversation is
        # prefilled again (measured: 5 trims in 21 coach calls, 49% cached tokens). Keep fewer exchanges and drop the
        # old reasoning (2000 tokens a reply), so a trim leaves headroom for many calls instead of two.
        pairs = max(1, CONVO_KEEP_PAIRS - 1) if FLAGS['fix_coach_budget'] else CONVO_KEEP_PAIRS
        if c.tokens < CONVO_TRIM_AT or len(c.messages) < 2 * (pairs + 1):
            return
        kept = [json.loads(json.dumps(m)) for m in c.messages[-2 * pairs:]]
        for m in kept[:-2]:
            if m['role'] == 'user' and isinstance(m['content'], list):
                m['content'] = [p for p in m['content'] if p.get('type') == 'text']
            elif FLAGS['fix_coach_budget'] and m['role'] == 'assistant':
                m.pop('reasoning_content', None)
                if isinstance(m.get('content'), str) and '<think>' in m['content']:
                    m['content'] = re.sub(r'(?s)<think>.*?</think>\s*', '', m['content'])
        head = (self._brief(info) + '\n' + self._journal_text(el) + '\n(The earlier turns of this game were '
                'dropped to save memory; the replies listed above are yours from them.)\n\n')
        first = kept[0]
        if isinstance(first['content'], list):
            for p in first['content']:
                if p.get('type') == 'text':
                    p['text'] = head + p['text']
                    break
        else:
            first['content'] = head + str(first['content'])
        c.messages, c.tokens = kept, 0
        c.trims += 1
        COACH_STATS['trims'] += 1

    def _diff_image(self, prev, cur):
        """Changed pixels in colour on dark grey; None when (almost) nothing changed or sizes differ."""
        try:
            a = np.asarray(prev.convert('RGB'), dtype=np.int16)
            b = np.asarray(cur.convert('RGB'), dtype=np.int16)
            if a.shape != b.shape:
                return None
            mask = np.abs(a - b).max(axis=2) > DIFF_EPS
            if mask.mean() < DIFF_MIN_SHARE:
                return None
            out = (b.mean(axis=2, keepdims=True).repeat(3, axis=2) * 0.18 + 12).astype(np.uint8)
            out[mask] = b[mask].astype(np.uint8)
            return Image.fromarray(out)
        except Exception as e:
            print('diff image error:', repr(e)[:120])
            return None

    def _journal_text(self, el):
        """The coach's memory of this game: its last replies, oldest first, with their age."""
        rows = []
        for t, f in self.journal:
            parts = [f'{k}: {f[k]}' for k in ('SCREEN', 'SCORE', 'LEARNED', 'PLAN', 'MODE', 'ACT') if f.get(k)]
            rows.append(f'[{max(0.0, el - t):.0f} s ago] ' + ' | '.join(parts))
        while len(rows) > 1 and sum(len(r) + 1 for r in rows) > JOURNAL_MAX_CHARS:
            rows.pop(0)
        return ('Your replies so far in this game (oldest first; this is your memory of the game: build on '
                'what you established, and change it where the screenshots now contradict it):\n' + '\n'.join(rows))

    def _read_advice(self, out, el, *, allow_actions=True):
        fields = {}
        for line in out.splitlines():
            m = re.match(r'\s*(SCREEN|SCORE|LEARNED|PLAN|MODE|ACT)\s*:\s*(.*)', line)
            if m:
                fields[m.group(1)] = m.group(2).strip()
        if OURS_FIELDS or OURS_REFLECT:
            in_fence = False
            for line in out.splitlines():
                if line.lstrip().startswith('```'):
                    in_fence = not in_fence
                    continue
                m = None if in_fence else re.match(
                    r'\s*[*_]*\s*(SCREEN|SCORE|LEARNED|REFLECT|PLAN|MODE|ACT)\s*[*_]*\s*:\s*[*_]*\s*(.*)', line, re.I)
                if m:
                    k = m.group(1).upper()
                    if k == 'REFLECT' or (OURS_FIELDS and k not in fields):
                        fields[k] = m.group(2).strip().rstrip('*_').strip()
                        if k != 'REFLECT':
                            OURS_STATS['fields_rescued'] += 1
        rf = fields.pop('REFLECT', '').strip().strip('"\'')
        if OURS_REFLECT and rf and not re.match(r'(?i)^(none|n/?a|-|no\b|nothing)', rf):
            rf = rf[:REFLECT_MAX]
            if all(rf != r for _, r in self.reflections):
                self.reflections.append((el, rf))
                self.reflect_dirty = True
                OURS_STATS['reflect'] += 1
        notes = [f'{k}: {fields[k][:JOURNAL_NOTE_MAX]}' for k in ('SCREEN', 'LEARNED', 'PLAN') if fields.get(k)]
        kept = {k: fields[k][:JOURNAL_FIELD_MAX] for k in ('SCREEN', 'SCORE', 'LEARNED', 'PLAN', 'MODE', 'ACT')
                if fields.get(k)}
        if kept:
            self.journal.append((el, kept))
            del self.journal[:-JOURNAL_N]
        if notes:
            self.notes = '\n'.join(notes)
        if allow_actions:
            self._ctl_advice(out)
            self._turn_advice(fields)
        elif FLAGS['fix_held_controller']:
            self._ctl_hold(out, el)
        sc = fields.get('SCORE', '').strip()
        if sc and sc != '?':
            self.scores.append((el, sc[:24]))

    # -- coach-written controllers (variant C) ---------------------------------------------------------
    def _ctl_step(self, frame, el, delta, refused, W, H, skey):
        """One controller call; (action, pad) while it plays, None once it has handed back to the actor."""
        c = self.ctl
        fresh = FLAGS['fix_held_controller'] and c.n == 0 and delta > BIG_CHANGE   # the change predates it: let it play once
        why = ('scene change' if delta > BIG_CHANGE and not fresh else
               'input refused: ' + refused[:60] if refused else
               'not renewed by the coach' if el - c.renewed > CTL_MAX_S else '')
        if not why:
            self.ctl_prev, self.ctl_cur = self.ctl_cur, (self.ctl_vnow if self.ctl_vnow is not None
                                                        else ctl_view(frame, self.fbox))
            c.still = c.still + 1 if ctl_still(self.ctl_cur, self.ctl_prev) else 0
            self.frozen, self.win_active = c.still, 0.0
            if c.still >= CTL_STILL:
                why = 'frozen screen'
        if not why:
            text, fail = c.call(self.ctl_cur, self.ctl_prev, el, self.ctl_track)
            self.mode = 'ctl'
            wd = ''
            if FLAGS['ctl_watchdog'] and not fail:
                wd = self.watchdog.update({q: len(b) for q, b in c.last_seen.items()}, text, c.still == 0)
            if wd:
                why = wd
                self.ctl_note = (f'your controller was handed back by the watchdog ({wd}). Fix the cause - CONTROLLER shows what each '
                                 'query found - or stop it with CODE: none.')
                self.force_plan = True
                OURS_STATS['ctl_watchdog'] = OURS_STATS.get('ctl_watchdog', 0) + 1
            elif fail:
                if c.errors < CTL_MAX_ERR:
                    self.last_action = '[ctl] error: ' + fail[:100]
                    return Action('skip'), 0.0
                why = 'error: ' + fail
            elif text.upper().startswith('DONE'):
                why = 'it returned DONE'
            elif not text and el - max(c.t0, c.last_t) > (15.0 if OURS_CTL_QUIET else 5.0):
                why = 'no command for five seconds'
            elif not text or (text == c.last and el - c.last_t < CTL_RESEND_S
                              and text.lower().startswith(('hold ', 'keys ', 'move '))
                              and len(parse_program(text)) == 1
                              and not parse_program(text)[0].get('ms')):
                self.last_action = '[ctl] (keep) ' + c.last
                return Action('skip'), 0.0
            else:
                ops = parse_program(text)
                if ops:
                    if text == c.last and self.run_entry and el + 0.20 < self.commit_until - 0.05:
                        self.last_action = '[ctl] (commit) ' + c.last
                        return Action('skip'), 0.0
                    c.last, c.last_t = text, el
                    return self._send(ops, W, H, el, skey), 0.0
                c.errors += 1
                c.err = 'unreadable command ' + repr(text[:60])
                if c.errors < CTL_MAX_ERR:
                    self.last_action = '[ctl] ' + c.err
                    return Action('skip'), 0.0
                why = 'error: ' + c.err
        self._ctl_stop(why, el, drop=why.startswith('error'))
        return None

    def _ctl_stop(self, why, el, drop=False):
        c = self.ctl
        if c is None:
            return
        if c.on:
            self.ctl_events.append(f'stop {el:.1f}s after {c.n} calls: {why}')
        c.on, c.stopped, c.stop_t = False, why, el
        self.ctl_cur = self.ctl_prev = None
        if drop:
            self.ctl_note = f'your last controller was dropped: {why}'
            self.ctl = None

    def _ctl_advice(self, out):
        """The coach's CODE field: none / keep / a new controller."""
        m = re.search(r'(?im)^[ \t*#]*CODE[ \t*]*:', out)
        if not m:
            return
        rest = out[m.end():]
        head = rest.strip().lower()
        el = self.last_elapsed
        if 'def control' not in rest:
            if head.startswith('keep') and self.ctl_held is not None and FLAGS['fix_held_controller']:
                self._ctl_start_held(el)
            elif head.startswith('keep') and self.ctl is not None:
                if not self.ctl.on:
                    self.ctl_events.append(f'resume {el:.1f}s')
                    self.ctl.still = 0
                self.ctl.on, self.ctl.renewed, self.ctl.errors = True, el, 0
            elif head.startswith(('none', 'no', 'stop', 'n/a', '-')) and self.ctl is not None:
                self._ctl_stop('the coach said none', el)
                self.ctl = None
            return
        code, problem = ctl_extract(rest)
        fn, err = (None, problem) if problem else ctl_compile(code)
        if fn is not None and (self.ctl is None or self.ctl.src != code):
            t_err = ctl_trial(fn, code, list(self.ctl_samples), self.ctl_track)
            if t_err:
                fn, err = None, t_err
        if fn is None:
            self.ctl_note = f'your last controller was rejected: {err}'
            self.ctl_events.append(f'reject {el:.1f}s: {err}\n{code[:1500]}')
            OURS_STATS['ctl_rejected'] = OURS_STATS.get('ctl_rejected', 0) + 1
            return
        self.ctl_held = None
        if self.ctl is not None and self.ctl.src == code:
            if not self.ctl.on:
                self.ctl_events.append(f'resume {el:.1f}s (same code)')
                self.ctl.still = 0
            self.ctl.on, self.ctl.renewed, self.ctl.errors = True, el, 0
            return
        self.ctl = Controller(fn, code, el)
        self.watchdog = ControllerWatchdog()
        self.ctl_note = ''
        self.ctl_cur = self.ctl_prev = None
        self.ctl_events.append(f'start {el:.1f}s:\n{code}')

    def _ctl_hold(self, out, el):
        """A coach reply that arrived across a scene change may not act (its plan was written for another screen), but a
        controller in it is validated and kept: dropping it silently left the coach believing it was running."""
        m = re.search(r'(?im)^[ \t*#]*CODE[ \t*]*:', out)
        if not m or 'def control' not in out[m.end():]:
            return
        code, problem = ctl_extract(out[m.end():])
        fn, err = (None, problem) if problem else ctl_compile(code)
        if fn is None:
            self.ctl_note = f'your last controller was rejected: {err}'
            self.ctl_events.append(f'reject (held reply) {el:.1f}s: {err}\n{code[:800]}')
            OURS_STATS['ctl_rejected'] = OURS_STATS.get('ctl_rejected', 0) + 1
            return
        self.ctl_held = (code, fn, el)
        OURS_STATS['ctl_held'] = OURS_STATS.get('ctl_held', 0) + 1
        self.ctl_note = ('the controller you wrote was NOT started: the screen changed completely (a game over, a menu or a '
                         'new level?) while you were thinking, so that whole reply (CODE, MODE and ACT) was held back. '
                         'Look at the screenshots; if it still fits, answer CODE: keep to start it now, or write a new one.')
        self.ctl_events.append(f'held {el:.1f}s (scene change while the coach was thinking):\n{code[:800]}')

    def _ctl_start_held(self, el):
        code, fn, _ = self.ctl_held
        self.ctl_held = None
        self.ctl = Controller(fn, code, el)
        self.watchdog = ControllerWatchdog()
        self.ctl_note = ''
        self.ctl_cur = self.ctl_prev = None
        self.ctl_events.append(f'start (held) {el:.1f}s:\n{code}')

    def _ctl_brief(self, el):
        """Coach request text: colours and blobs of the game area now, and the controller's state."""
        parts = []
        try:
            tr = self.ctl_track
            if tr.view is not None:
                cur, prev = tr.view, tr.prev
            else:
                tr = None
                fr = list(self.frames)
                cur = ctl_view(Image.open(io.BytesIO(fr[-1][1])).convert('RGB'), self.fbox)
                prev = ctl_view(Image.open(io.BytesIO(fr[-2][1])).convert('RGB'), self.fbox) if len(fr) >= 2 else None
            parts.append('COLOURS now (approximate rgb, share of the game area, largest blobs as x,y wxh on the '
                         '0-999 grid; static = unchanged for 5 s):\n' + ctl_palette(cur, prev, tracker=tr))
        except Exception as e:
            print('ctl palette error:', repr(e)[:160])
        if self.ctl is not None:
            parts.append('CONTROLLER: ' + self.ctl.status(el) + '\n' + self.ctl.src
                         + (f'\n  NOTE: {self.ctl_note}' if self.ctl_note else ''))
        else:
            parts.append('CONTROLLER: none' + (f' ({self.ctl_note})' if self.ctl_note else ''))
        return '\n'.join(parts)

    def _plan_images(self, el):
        """Frames ~8 s and ~3 s ago and now, all cut to the CURRENT game area, so every image (and the
        coordinates in the coach's notes) share one frame of reference with the actor's screenshot."""
        frames = list(self.frames)
        now = frames[-1]
        chosen = []
        for age in (8.0, 3.0):
            older = [f for f in frames[:-1] if f[0] <= el - age + 0.6]
            if older and all(older[-1][0] != c[0] for c in chosen):
                chosen.append(older[-1])
        side = FLAGS['coach_img_side']
        items = chosen + [now]
        return [(t, self._view(Image.open(io.BytesIO(j)).convert('RGB'), side=side, marks=(k == len(items) - 1), el=el))
                for k, (t, j) in enumerate(items)]

