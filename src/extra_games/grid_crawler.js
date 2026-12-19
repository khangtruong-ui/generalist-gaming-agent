// Grid Crawler: a keyboard-only dungeon. Arrow keys step one tile (bumping a wall still costs battery); collect * nutrients
// and + batteries, take > down. At 0 battery the run ends: press R. Any key starts. The mouse does nothing here.
(function () {
  var CW = 24, CH = 16, T = 36, W = CW * T, H = CH * T + 40;
  var mode = 'menu', map, px, py, battery, floor, nutrients, rnd, msg, lock;
  function gen() {
    rnd = GGA.rng(100 + floor);
    map = [];
    for (var y = 0; y < CH; y++) { var row = []; for (var x = 0; x < CW; x++) { row.push(x === 0 || y === 0 || x === CW - 1 || y === CH - 1 || rnd() < 0.18 ? '#' : '.'); } map.push(row); }
    px = 1; py = 1; map[py][px] = '.';
    function free() { for (var k = 0; k < 500; k++) { var x = 1 + Math.floor(rnd() * (CW - 2)), y = 1 + Math.floor(rnd() * (CH - 2)); if (map[y][x] === '.' && (x + y) > 4) { return [x, y]; } } return [CW - 2, CH - 2]; }
    var s = free(), stairs = s; map[s[1]][s[0]] = '>';
    for (var i = 0; i < 6; i++) { s = free(); map[s[1]][s[0]] = '*'; }
    for (i = 0; i < 4; i++) { s = free(); map[s[1]][s[0]] = '+'; }
    // keep the stairs reachable: if the flood fill misses them, carve an L-shaped corridor from the start
    var seen = {}, stack = [[px, py]], found = false;
    while (stack.length) {
      var c = stack.pop(), key = c[0] + ',' + c[1];
      if (seen[key]) { continue; }
      seen[key] = 1;
      if (map[c[1]][c[0]] === '>') { found = true; }
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) { var nx = c[0] + d[0], ny = c[1] + d[1]; if (map[ny][nx] !== '#') { stack.push([nx, ny]); } });
    }
    if (!found) {
      for (var cx = 1; cx <= stairs[0]; cx++) { if (map[1][cx] === '#') { map[1][cx] = '.'; } }
      for (var cy = 1; cy <= stairs[1]; cy++) { if (map[cy][stairs[0]] === '#') { map[cy][stairs[0]] = '.'; } }
    }
  }
  function reset() { floor = 1; battery = 40; nutrients = 0; msg = ''; lock = 0; gen(); }
  var game = {
    w: W, h: H,
    update: function (dt) {
      if (mode === 'menu') { if (GGA.anyPressed()) { reset(); mode = 'play'; } return; }
      if (mode === 'over') { if (GGA.wasPressed('KeyR')) { reset(); mode = 'play'; } return; }
      if (lock > 0) { lock -= dt; return; }
      var moves = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      for (var i = 0; i < GGA.pressed.length; i++) {
        var m = moves[GGA.pressed[i]];
        if (!m) { continue; }
        lock = 0.1; battery--; msg = '';
        var nx = px + m[0], ny = py + m[1], t = map[ny][nx];
        if (t === '#') { msg = 'Ouch! You bump into a wall.'; }
        else {
          px = nx; py = ny;
          if (t === '*') { nutrients++; map[py][px] = '.'; msg = 'Nutrients +1'; }
          if (t === '+') { battery += 8; map[py][px] = '.'; msg = 'Battery +8'; }
          if (t === '>') { floor++; battery += 5; gen(); msg = 'Floor ' + floor; }
        }
        if (battery <= 0) { mode = 'over'; }
        break;
      }
    },
    draw: function (c) {
      c.fillStyle = '#000'; c.fillRect(0, 0, W, H);
      if (map) { for (var y = 0; y < CH; y++) { for (var x = 0; x < CW; x++) { var t = map[y][x]; if (t === '#') { c.fillStyle = '#445'; c.fillRect(x * T, y * T, T - 1, T - 1); } else if (t !== '.') { GGA.text(c, t, x * T + T / 2, y * T + T / 2, 26, t === '>' ? '#fd5' : t === '*' ? '#f6c' : '#6df', 'center'); } } }
        GGA.text(c, '@', px * T + T / 2, py * T + T / 2, 28, '#7f7', 'center'); }
      GGA.text(c, 'Battery ' + battery + '   Floor ' + floor + '   Nutrients ' + nutrients + '   Score ' + game.value() + '   ' + (msg || ''), 8, H - 20, 16, '#ddd');
      if (mode === 'menu') { c.fillStyle = 'rgba(0,0,0,.85)'; c.fillRect(0, 140, W, 240); GGA.text(c, 'GRID CRAWLER', W / 2, 200, 42, '#fff', 'center'); GGA.text(c, 'Arrow keys: one step per press. Find the > stairs.', W / 2, 260, 18, '#ccc', 'center'); GGA.text(c, 'Press any key to begin!', W / 2, 310, 24, '#7f7', 'center'); }
      if (mode === 'over') { GGA.text(c, "== BATTERY EMPTY == Press 'R' to restart! ==", 6, 10, 15, '#f88'); }
    },
    state: function () { return mode === 'menu' ? 'menu' : mode === 'over' ? 'terminal' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : floor * (1 + nutrients); }
  };
  GGA.run(game);
})();
