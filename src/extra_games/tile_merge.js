// Tile Merge: slide the 4x4 board with the arrow keys; equal tiles merge. Any key starts, R restarts after game over.
(function () {
  var N = 4, S = 110, W = 480, H = 560, M = 20;
  var mode = 'menu', g, score, rnd, moved;
  function reset() { rnd = GGA.rng(11); g = []; for (var i = 0; i < N * N; i++) { g.push(0); } score = 0; add(); add(); }
  function add() {
    var empty = []; for (var i = 0; i < g.length; i++) { if (!g[i]) { empty.push(i); } }
    if (!empty.length) { return; }
    g[empty[Math.floor(rnd() * empty.length)]] = rnd() < 0.9 ? 2 : 4;
  }
  function line(a) { // slide one line toward index 0
    var v = a.filter(function (x) { return x; }), out = [];
    for (var i = 0; i < v.length; i++) { if (v[i] === v[i + 1]) { out.push(v[i] * 2); score += v[i] * 2; i++; } else { out.push(v[i]); } }
    while (out.length < N) { out.push(0); }
    return out;
  }
  function move(d) { // 0 left, 1 right, 2 up, 3 down
    var before = g.join(',');
    for (var k = 0; k < N; k++) {
      var idx = [];
      for (var j = 0; j < N; j++) { idx.push(d < 2 ? k * N + (d === 0 ? j : N - 1 - j) : (d === 2 ? j : N - 1 - j) * N + k); }
      var res = line(idx.map(function (i) { return g[i]; }));
      for (j = 0; j < N; j++) { g[idx[j]] = res[j]; }
    }
    if (g.join(',') !== before) { add(); }
  }
  function canMove() {
    for (var i = 0; i < N * N; i++) { if (!g[i]) { return true; } var x = i % N, y = Math.floor(i / N); if ((x < N - 1 && g[i] === g[i + 1]) || (y < N - 1 && g[i] === g[i + N])) { return true; } }
    return false;
  }
  var game = {
    w: W, h: H,
    update: function () {
      if (mode === 'menu') { if (GGA.anyPressed()) { reset(); mode = 'play'; } return; }
      if (mode === 'over') { if (GGA.wasPressed('KeyR')) { reset(); mode = 'play'; } return; }
      var keys = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'KeyA', 'KeyD', 'KeyW', 'KeyS'];
      for (var i = 0; i < GGA.pressed.length; i++) {
        var d = keys.indexOf(GGA.pressed[i]);
        if (d >= 0) { move(d % 4); if (!canMove()) { mode = 'over'; } break; }
      }
    },
    draw: function (c) {
      c.fillStyle = '#faf8ef'; c.fillRect(0, 0, W, H);
      GGA.text(c, 'Score ' + score, M, 30, 26, '#776e65');
      if (g) { for (var i = 0; i < N * N; i++) {
        var x = M + (i % N) * S, y = 80 + Math.floor(i / N) * S, v = g[i];
        c.fillStyle = v ? 'hsl(' + (40 - Math.min(10, Math.log2(v)) * 4) + ',80%,' + (85 - Math.min(10, Math.log2(v)) * 4) + '%)' : '#cdc1b4'; c.fillRect(x, y, S - 6, S - 6);
        if (v) { GGA.text(c, String(v), x + (S - 6) / 2, y + (S - 6) / 2, v > 512 ? 28 : 36, '#4a4036', 'center'); } } }
      if (mode === 'menu') { c.fillStyle = 'rgba(250,248,239,.9)'; c.fillRect(0, 0, W, H); GGA.text(c, 'TILE MERGE', W / 2, 220, 44, '#776e65', 'center'); GGA.text(c, 'Arrow keys slide the tiles', W / 2, 280, 20, '#776e65', 'center'); GGA.text(c, 'Press any key to begin', W / 2, 330, 22, '#c60', 'center'); }
      if (mode === 'over') { c.fillStyle = 'rgba(250,248,239,.8)'; c.fillRect(0, 0, W, H); GGA.text(c, 'No more moves. Score ' + score, W / 2, 260, 30, '#776e65', 'center'); GGA.text(c, "Press 'R' to restart", W / 2, 320, 22, '#c60', 'center'); }
    },
    state: function () { return mode === 'menu' ? 'menu' : mode === 'over' ? 'terminal' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : score; }
  };
  GGA.run(game);
})();
