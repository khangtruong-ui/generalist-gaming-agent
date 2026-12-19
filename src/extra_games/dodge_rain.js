// Dodge Rain: move the blue block, dodge red blocks, catch gold coins. Space starts and restarts.
(function () {
  var W = 800, H = 600, PS = 30;
  var st, rnd, p, things, t, lives, coins, hurt, spawnT, mode = 'menu', attempt = 0;
  function reset() {
    rnd = GGA.rng(7); things = []; t = 0; lives = 3; coins = 0; hurt = 0; spawnT = 0;
    p = { x: W / 2 - PS / 2, y: H - PS - 20 };
  }
  var game = {
    w: W, h: H,
    update: function (dt) {
      if (mode === 'menu' || mode === 'over') {
        if (GGA.wasPressed('Space')) { reset(); mode = 'play'; attempt++; }
        return;
      }
      t += dt;
      var sp = 320;
      if (GGA.left()) { p.x -= sp * dt; } if (GGA.right()) { p.x += sp * dt; }
      if (GGA.up()) { p.y -= sp * dt; } if (GGA.down()) { p.y += sp * dt; }
      p.x = Math.max(0, Math.min(W - PS, p.x)); p.y = Math.max(H * 0.55, Math.min(H - PS, p.y));
      spawnT -= dt;
      if (spawnT <= 0) {
        spawnT = Math.max(0.18, 0.7 - t * 0.006);
        var coin = rnd() < 0.28, s = coin ? 20 : 24 + rnd() * 30;
        things.push({ x: rnd() * (W - s), y: -s, s: s, v: (coin ? 170 : 190) + rnd() * 90 + t * 1.5, coin: coin });
      }
      if (hurt > 0) { hurt -= dt; }
      for (var i = things.length - 1; i >= 0; i--) {
        var o = things[i]; o.y += o.v * dt;
        if (o.y > H) { things.splice(i, 1); continue; }
        if (o.x < p.x + PS && o.x + o.s > p.x && o.y < p.y + PS && o.y + o.s > p.y) {
          if (o.coin) { coins++; things.splice(i, 1); }
          else if (hurt <= 0) { lives--; hurt = 1.5; things.splice(i, 1); if (lives <= 0) { mode = 'over'; } }
        }
      }
    },
    draw: function (c) {
      c.fillStyle = '#10131f'; c.fillRect(0, 0, W, H);
      for (var i = 0; i < things.length; i++) { var o = things[i]; c.fillStyle = o.coin ? '#ffd23f' : '#e03c3c'; c.fillRect(o.x, o.y, o.s, o.s); }
      if (mode !== 'menu') { c.fillStyle = hurt > 0 && Math.floor(hurt * 10) % 2 ? '#9cf' : '#3a8dff'; c.fillRect(p.x, p.y, PS, PS); }
      GGA.text(c, 'Score ' + game.value() + '   Lives ' + lives + '   Coins ' + coins, 12, 16, 18);
      if (mode === 'menu') { GGA.text(c, 'DODGE RAIN', W / 2, 220, 48, '#fff', 'center'); GGA.text(c, 'Arrows / WASD move. Catch gold, dodge red.', W / 2, 290, 20, '#ccc', 'center'); GGA.text(c, 'Press Space to start', W / 2, 340, 24, '#7f7', 'center'); }
      if (mode === 'over') { GGA.text(c, 'GAME OVER  score ' + game.value(), W / 2, 260, 40, '#f77', 'center'); GGA.text(c, 'Press Space to play again', W / 2, 320, 24, '#7f7', 'center'); }
    },
    state: function () { return mode === 'menu' ? 'menu' : mode === 'over' ? 'terminal' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : coins * 10 + Math.floor(t); }
  };
  reset();
  GGA.run(game);
})();
