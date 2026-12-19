// Paddle Breaker: the mouse moves the paddle, a click launches the ball, break the bricks. Click to start.
(function () {
  var W = 640, H = 480, PW = 90, PH = 12, R = 7, COLS = 10, ROWS = 5, BW = 58, BH = 20;
  var mode = 'menu', px, ball, bricks, balls, broke, stuck;
  function reset() {
    bricks = []; for (var r = 0; r < ROWS; r++) { for (var c = 0; c < COLS; c++) { bricks.push({ x: 10 + c * (BW + 2), y: 50 + r * (BH + 4), r: r, alive: true }); } }
    balls = 3; broke = 0; px = W / 2; serve();
  }
  function serve() { stuck = true; ball = { x: px, y: H - 40 - R, vx: 0, vy: 0 }; }
  var game = {
    w: W, h: H,
    update: function (dt) {
      if (mode === 'menu') { if (GGA.clicks.length) { reset(); mode = 'play'; } return; }
      if (mode === 'over') { if (GGA.clicks.length) { reset(); mode = 'play'; } return; }
      px = Math.max(PW / 2, Math.min(W - PW / 2, GGA.mouse.x));
      if (stuck) {
        ball.x = px; ball.y = H - 40 - R;
        if (GGA.clicks.length) { stuck = false; ball.vx = 150; ball.vy = -260; }
        return;
      }
      ball.x += ball.vx * dt; ball.y += ball.vy * dt;
      if (ball.x < R) { ball.x = R; ball.vx = Math.abs(ball.vx); } if (ball.x > W - R) { ball.x = W - R; ball.vx = -Math.abs(ball.vx); }
      if (ball.y < R) { ball.y = R; ball.vy = Math.abs(ball.vy); }
      var py = H - 40;
      if (ball.vy > 0 && ball.y + R >= py && ball.y + R <= py + PH + 6 && Math.abs(ball.x - px) <= PW / 2 + R) {
        var off = (ball.x - px) / (PW / 2); ball.vy = -Math.abs(ball.vy); ball.vx = off * 300;
      }
      for (var i = 0; i < bricks.length; i++) {
        var b = bricks[i];
        if (b.alive && ball.x + R > b.x && ball.x - R < b.x + BW && ball.y + R > b.y && ball.y - R < b.y + BH) {
          b.alive = false; broke++; ball.vy = -ball.vy; ball.vy *= 1.01; break;
        }
      }
      if (broke >= COLS * ROWS) { mode = 'over'; return; }
      if (ball.y > H + 10) { balls--; if (balls <= 0) { mode = 'over'; } else { serve(); } }
    },
    draw: function (c) {
      c.fillStyle = '#0b0f1a'; c.fillRect(0, 0, W, H);
      if (bricks) { for (var i = 0; i < bricks.length; i++) { var b = bricks[i]; if (b.alive) { c.fillStyle = ['#e34', '#e83', '#ec3', '#5c5', '#4ae'][b.r]; c.fillRect(b.x, b.y, BW, BH); } } }
      if (mode !== 'menu') { c.fillStyle = '#ddd'; c.fillRect(px - PW / 2, H - 40, PW, PH); c.fillStyle = '#fff'; c.beginPath(); c.arc(ball.x, ball.y, R, 0, 7); c.fill(); }
      GGA.text(c, 'Score ' + game.value() + '  Balls ' + (balls || 0), 10, 18, 16);
      if (mode === 'menu') { GGA.text(c, 'PADDLE BREAKER', W / 2, 190, 42, '#fff', 'center'); GGA.text(c, 'Move the mouse. Click to launch the ball.', W / 2, 250, 18, '#ccc', 'center'); GGA.text(c, 'Click to start', W / 2, 300, 24, '#7f7', 'center'); }
      if (mode === 'over') { GGA.text(c, 'GAME OVER  score ' + game.value(), W / 2, 220, 36, '#f77', 'center'); GGA.text(c, 'Click to play again', W / 2, 280, 22, '#7f7', 'center'); }
    },
    state: function () { return mode === 'menu' ? 'menu' : mode === 'over' ? 'terminal' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : broke * 10; }
  };
  GGA.run(game);
})();
