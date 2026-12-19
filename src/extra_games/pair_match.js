// Pair Match: flip two cards at a time with the mouse and find the pairs. Click START. Boards keep coming.
(function () {
  var W = 640, H = 700, N = 4, CS = 130, X0 = 50, Y0 = 120;
  var mode = 'menu', cards, first, second, wait, matched, wrong, board, rnd;
  function deal() {
    var ids = []; for (var i = 0; i < 8; i++) { ids.push(i, i); }
    for (i = ids.length - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)), t = ids[i]; ids[i] = ids[j]; ids[j] = t; }
    cards = ids.map(function (v) { return { v: v, up: false, done: false }; }); first = second = -1; wait = 0;
  }
  function reset() { rnd = GGA.rng(21); matched = 0; wrong = 0; board = 1; deal(); }
  var game = {
    w: W, h: H,
    update: function (dt) {
      if (mode === 'menu') { for (var i = 0; i < GGA.clicks.length; i++) { if (GGA.inRect(GGA.clicks[i], 220, 340, 200, 60)) { reset(); mode = 'play'; } } return; }
      if (wait > 0) { wait -= dt; if (wait <= 0) { cards[first].up = cards[second].up = false; first = second = -1; } return; }
      for (var k = 0; k < GGA.clicks.length; k++) {
        var p = GGA.clicks[k], cx = Math.floor((p.x - X0) / CS), cy = Math.floor((p.y - Y0) / CS);
        if (cx < 0 || cy < 0 || cx >= N || cy >= N || (p.x - X0) % CS > CS - 10 || (p.y - Y0) % CS > CS - 10) { continue; }
        var idx = cy * N + cx, cd = cards[idx];
        if (cd.up || cd.done) { continue; }
        cd.up = true;
        if (first < 0) { first = idx; }
        else {
          second = idx;
          if (cards[first].v === cards[second].v) { cards[first].done = cards[second].done = true; matched++; first = second = -1; if (matched % 8 === 0) { board++; deal(); } }
          else { wrong++; wait = 0.8; }
          break;
        }
      }
    },
    draw: function (c) {
      c.fillStyle = '#16213a'; c.fillRect(0, 0, W, H);
      if (mode === 'menu') { GGA.text(c, 'PAIR MATCH', W / 2, 220, 46, '#fff', 'center'); GGA.text(c, 'Click two cards to find the pairs.', W / 2, 290, 20, '#ccc', 'center'); GGA.button(c, 'START', 220, 340, 200, 60); return; }
      GGA.text(c, 'Score ' + game.value() + '   Board ' + board, 20, 30, 24);
      GGA.text(c, 'Pairs ' + matched + '   Misses ' + wrong, 20, 70, 18, '#9ab');
      var cols = ['#e44', '#4c4', '#48f', '#fc3', '#c5e', '#3cc', '#f84', '#aaa'];
      for (var i = 0; i < cards.length; i++) {
        var cd = cards[i], x = X0 + (i % N) * CS, y = Y0 + Math.floor(i / N) * CS;
        c.fillStyle = cd.done ? '#243' : cd.up ? '#eee' : '#3b4a7a'; c.fillRect(x, y, CS - 10, CS - 10);
        if (cd.up || cd.done) { c.fillStyle = cols[cd.v]; if (cd.v % 2) { c.fillRect(x + 30, y + 30, 50, 50); } else { c.beginPath(); c.arc(x + 55, y + 55, 28, 0, 7); c.fill(); } }
      }
    },
    state: function () { return mode === 'menu' ? 'menu' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : matched * 100 - wrong * 10; }
  };
  GGA.run(game);
})();
