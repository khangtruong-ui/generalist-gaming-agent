// Lane Hopper: hop across lanes of cars with the arrow keys (one hop per press). Enter starts and restarts.
(function () {
  var W = 624, H = 624, C = 48, COLS = 13, ROWS = 13;
  var mode = 'menu', px, py, lives, cars, best_row, crossings, rnd, t, hit;
  function reset() {
    rnd = GGA.rng(5); cars = []; t = 0; lives = 3; crossings = 0; hit = 0;
    for (var r = 1; r < ROWS - 1; r++) {
      var dir = r % 2 ? 1 : -1, sp = 30 + (r * 37 % 45), gap = 230 + (r * 53 % 140), x = rnd() * gap;
      while (x < W + 200) { cars.push({ r: r, x: x, w: 36 + (r * 13 % 20), v: dir * sp }); x += gap + rnd() * 60; }
    }
    home();
  }
  function home() { px = 6; py = ROWS - 1; best_row = ROWS - 1; }
  var game = {
    w: W, h: H,
    update: function (dt) {
      if (mode === 'menu' || mode === 'over') { if (GGA.wasPressed('Enter')) { reset(); mode = 'play'; } return; }
      t += dt;
      for (var i = 0; i < cars.length; i++) { var c = cars[i]; c.x += c.v * dt; if (c.v > 0 && c.x > W + 40) { c.x = -80; } if (c.v < 0 && c.x < -80) { c.x = W + 40; } }
      var moves = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1], KeyA: [-1, 0], KeyD: [1, 0], KeyW: [0, -1], KeyS: [0, 1] };
      for (var k = 0; k < GGA.pressed.length; k++) {
        var m = moves[GGA.pressed[k]];
        if (m) { px = Math.max(0, Math.min(COLS - 1, px + m[0])); py = Math.max(0, Math.min(ROWS - 1, py + m[1])); if (py < best_row) { best_row = py; } break; }
      }
      if (py === 0) { crossings++; home(); return; }
      var X = px * C + 4, Y = py * C;
      for (i = 0; i < cars.length; i++) { c = cars[i]; if (c.r === py && X < c.x + c.w && X + C - 8 > c.x) { lives--; home(); if (lives <= 0) { mode = 'over'; } break; } }
    },
    draw: function (c) {
      c.fillStyle = '#1b2a1b'; c.fillRect(0, 0, W, H);
      for (var r = 1; r < ROWS - 1; r++) { c.fillStyle = '#333'; c.fillRect(0, r * C, W, C - 2); }
      c.fillStyle = '#2a5'; c.fillRect(0, 0, W, C); c.fillRect(0, (ROWS - 1) * C, W, C);
      if (cars) { for (var i = 0; i < cars.length; i++) { var k = cars[i]; c.fillStyle = k.v > 0 ? '#e55' : '#58f'; c.fillRect(k.x, k.r * C + 6, k.w, C - 14); } }
      if (mode !== 'menu') { c.fillStyle = '#7f7'; c.fillRect(px * C + 8, py * C + 8, C - 16, C - 16); }
      GGA.text(c, 'Score ' + game.value() + '  Lives ' + lives, 8, 14, 16, '#fff');
      if (mode === 'menu') { c.fillStyle = 'rgba(0,0,0,.7)'; c.fillRect(0, 200, W, 220); GGA.text(c, 'LANE HOPPER', W / 2, 250, 44, '#fff', 'center'); GGA.text(c, 'Arrow keys hop one tile. Reach the top.', W / 2, 310, 18, '#ccc', 'center'); GGA.text(c, 'Press Enter to start', W / 2, 360, 24, '#7f7', 'center'); }
      if (mode === 'over') { c.fillStyle = 'rgba(0,0,0,.7)'; c.fillRect(0, 200, W, 200); GGA.text(c, 'GAME OVER  score ' + game.value(), W / 2, 260, 34, '#f77', 'center'); GGA.text(c, 'Press Enter to play again', W / 2, 330, 22, '#7f7', 'center'); }
    },
    state: function () { return mode === 'menu' ? 'menu' : mode === 'over' ? 'terminal' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : crossings * 12 + (ROWS - 1 - best_row); }
  };
  globalThis.__ggaDebug = function () { return { px: px, py: py, C: C, cars: cars, lives: lives }; };   // for the headless tests
  GGA.run(game);
})();
