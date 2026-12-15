# [variant: two-frame-actor] The fast actor sees an older screenshot next to NOW.
# The base actor gets ONE image per decision, so it cannot tell which way a ball / enemy / car is moving or how
# fast; only the (slow) coach sees earlier frames. With a second image taken ~0.6 s earlier (same crop and grid) the
# actor can read direction and speed of whatever moves. Cost: one more image per actor call (prefill), so measure
# `thought_s` on the RTX Pro 6000. Falls back to the single image whenever no suitable older frame exists.
PAIR_TARGET_AGE_S = 0.6       # the older screenshot is the one closest to this age ...
PAIR_MIN_AGE_S = 0.4          # ... but at least this old
PAIR_MAX_AGE_S = 1.6          # ... and at most this old


class TwoFrameMixin:
    def _new_game(self):
        super()._new_game()
        self._pair_age = None
        self.pair_calls = 0

    def _act_images(self, img, el):
        """[older, NOW] when an older frame of this game is available, else [NOW]."""
        self._pair_age = None
        try:
            older = [f for f in list(self.frames)[:-1] if PAIR_MIN_AGE_S <= el - f[0] <= PAIR_MAX_AGE_S]
            if not older:
                return [img]
            f = min(older, key=lambda f: abs((el - f[0]) - PAIR_TARGET_AGE_S))
            prev = self._view(Image.open(io.BytesIO(f[1])).convert('RGB'))
            if prev.size != img.size:
                return [img]
            self._pair_age = el - f[0]
            self.pair_calls += 1
            return [prev, img]
        except Exception as e:
            print('two-frame error:', repr(e)[:120])
            return [img]

    def _act_prompt(self, info, el, refused, skey):
        prompt = super()._act_prompt(info, el, refused, skey)
        if self._pair_age is not None:
            prompt = prompt.replace(
                'The screenshot is NOW.',
                f'Two screenshots: the FIRST was taken {self._pair_age:.1f} s ago, the LAST is NOW. Compare them: what moved, '
                'which way and how fast; aim ahead of moving things. The last screenshot is NOW.', 1)
        return prompt


def _install_two_frame_warmup():
    """Also warm the two-image prefill path (first use of a new shape can cost seconds). Never raises."""
    orig = FlashNextBackend.warmup

    def warmup(self):
        orig(self)
        try:
            for w, h in ((1024, 640), (1024, 576)):
                im = Image.new('RGB', (w, h), (40, 44, 52))
                self.generate(globals().get('SYSTEM_ACT') or 'Reply with one word.', [im, im], 'Say ok.', '', 4, 'line')
        except Exception as e:
            print('two-image warm-up skipped:', repr(e)[:120])

    FlashNextBackend.warmup = warmup


_install_two_frame_warmup()
