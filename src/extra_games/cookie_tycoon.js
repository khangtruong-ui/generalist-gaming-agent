// Cookie Tycoon: click the big cookie, buy upgrades in the shop (mouse only). Click PLAY to start.
(function () {
  var W = 800, H = 560;
  var mode = 'menu', total, cookies, per_click, items, acc;
  function reset() {
    total = 0; cookies = 0; per_click = 1; acc = 0;
    items = [
      { name: 'Cursor (+1/s)', cost: 15, rate: 1, n: 0 },
      { name: 'Oven (+6/s)', cost: 100, rate: 6, n: 0 },
      { name: 'Factory (+40/s)', cost: 800, rate: 40, n: 0 },
      { name: 'Strong finger (+1/click)', cost: 60, click: 1, n: 0 }
    ];
  }
  function perSec() { var s = 0; for (var i = 0; i < items.length; i++) { s += (items[i].rate || 0) * items[i].n; } return s; }
  var game = {
    w: W, h: H,
    update: function (dt) {
      if (mode === 'menu') { for (var i = 0; i < GGA.clicks.length; i++) { if (GGA.inRect(GGA.clicks[i], 300, 330, 200, 60)) { reset(); mode = 'play'; } } return; }
      var add = perSec() * dt; cookies += add; total += add;
      for (var k = 0; k < GGA.clicks.length; k++) {
        var p = GGA.clicks[k], dx = p.x - 250, dy = p.y - 280;
        if (dx * dx + dy * dy <= 120 * 120) { cookies += per_click; total += per_click; continue; }
        for (var j = 0; j < items.length; j++) {
          var it = items[j];
          if (GGA.inRect(p, 520, 80 + j * 90, 250, 76) && cookies >= it.cost) {
            cookies -= it.cost; it.n++; it.cost = Math.ceil(it.cost * 1.18); if (it.click) { per_click += it.click; }
          }
        }
      }
    },
    draw: function (c) {
      c.fillStyle = '#2a1d14'; c.fillRect(0, 0, W, H);
      if (mode === 'menu') { GGA.text(c, 'COOKIE TYCOON', W / 2, 200, 46, '#fff', 'center'); GGA.text(c, 'Click the cookie. Buy upgrades.', W / 2, 270, 20, '#ccc', 'center'); GGA.button(c, 'PLAY', 300, 330, 200, 60); return; }
      c.fillStyle = '#c9893b'; c.beginPath(); c.arc(250, 280, 120, 0, 7); c.fill();
      c.fillStyle = '#6b4220'; for (var d = 0; d < 7; d++) { c.beginPath(); c.arc(250 + Math.cos(d * 2) * 70, 280 + Math.sin(d * 3) * 60, 10, 0, 7); c.fill(); }
      GGA.text(c, 'Cookies: ' + Math.floor(cookies), 250, 80, 30, '#fff', 'center');
      GGA.text(c, 'per second: ' + perSec() + '   per click: ' + per_click, 250, 120, 16, '#ddd', 'center');
      for (var j = 0; j < items.length; j++) {
        var it = items[j];
        GGA.button(c, '', 520, 80 + j * 90, 250, 76, cookies >= it.cost);
        GGA.text(c, it.name + ' x' + it.n, 535, 102 + j * 90, 16, '#fff'); GGA.text(c, 'cost ' + it.cost, 535, 130 + j * 90, 16, '#ffd');
      }
    },
    state: function () { return mode === 'menu' ? 'menu' : 'playing'; },
    value: function () { return mode === 'menu' ? 0 : Math.floor(total); }
  };
  GGA.run(game);
})();
