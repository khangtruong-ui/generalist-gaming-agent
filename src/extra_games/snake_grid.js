// Snake Grid: steer the snake with the arrow keys, eat food, avoid walls and yourself. Any key starts, R restarts.
(function () {
  var N = 20, C = 26, W = N * C, H = N * C + 30, STEP = 0.13;
  var mode = 'menu', snake, dir, queue, food, rnd, acc, eaten;
  function placeFood() {
    for (var tries = 0; tries < 400; tries++) {
      var f = { x: Math.floor(rnd() * N), y: Math.floor(rnd() * N) };
      if (!snake.some(function (s) { return s.x === f.x && s.y === f.y; })) { food = f; return; }
    }
  }
  function reset() { rnd = GGA.rng(3); snake = [{ x: 10, y: 10 }, { x: 9, y: 10 }, { x: 8, y: 10 }]; dir = { x: 1, y: 0 }; queue = []; acc = 0; eaten = 0; placeFood(); }
  var game = {
    w: W, h: H,
    update: function (dt) {
      if (mode === 'menu') { if (GGA.anyPressed()) { reset(); mode = 'play'; } return; }
      if (mode === 'over') { if (GGA.wasPressed('KeyR')) { reset(); mode = 'play'; } return; }
      var dirs = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1], KeyA: [-1, 0], KeyD: [1, 0], KeyW: [0, -1], KeyS: [0, 1] };
      for (var i = 0; i < GGA.pressed.length; i++) { var d = dirs[GGA.pressed[i]]; if (d && queue.length < 3) { queue.push({ x: d[0], y: d[1] }); } }
      acc += dt;
      while (acc >= STEP && mode === 'play') {
        acc -= STEP;
        while (queue.length) { var q = queue.shift(); if (q.x !== -dir.x || q.y !== -dir.y) { dir = q; break; } }
        var h = { x: snake[0].x + dir.x, y: snake[0].y + dir.y };
        if (h.x < 0 || h.y < 0 || h.x >= N || h.y >= N || snake.some(function (s) { return s.x === h.x && s.y === h.y; })) { mode = 'over'; break; }
        snake.unshift(h);
        if (h.x === food.x && h.y === food.y) { eaten++; placeFood(); } else { snake.pop(); }
      }
    },
    draw: function (c) {
      c.fillStyle = '#0d1f12'; c.fillRect(0, 0, W, H);
      GGA.text(c, 'Food ' + game.value(), 8, H - 15, 18, '#9f9');
      if (snake) {
        c.fillStyle = '#e44'; c.fillRect(food.x * C + 3, food.y * C + 3, C - 6, C - 6);
        for (var i = 0; i < snake.length; i++) { c.fillStyle = i ? '#4c4' : '#9f9'; c.fillRect(snake[i].x * C + 1, snake[i].y * C + 1, C - 2, C - 2); }
      }
      if (mode === 'menu') { c.fillStyle = 'rgba(0,0,0,.7)'; c.fillRect(0, 150, W, 200); GGA.text(c, 'SNAKE GRID', W / 2, 200, 40, '#fff', 'center'); GGA.text(c, 'Arrow keys steer', W / 2, 250, 18, '#ccc', 'center'); GGA.text(c, 'Press any key', W / 2, 295, 22, '#7f7', 'center'); }
      if (mode === 'over') { c.fillStyle = 'rgba(0,0,0,.7)'; c.fillRect(0, 150, W, 200); GGA.text(c, 'CRASH! food ' + eaten, W / 2, 210, 34, '#f77', 'center'); GGA.text(c, "Press 'R' to restart", W / 2, 275, 22, '#7f7', 'center'); }
    },
    state: function () { return mode === 'menu' ? 'menu' : mode === 'over' ? 'terminal' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : eaten; }
  };
  GGA.run(game);
})();
