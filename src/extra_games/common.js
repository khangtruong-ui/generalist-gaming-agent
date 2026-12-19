// Shared runtime of the GGA extra games (inlined into every index.html by build.py).
// Fixed 60 Hz update from the page clock (the harness's lockstep clock in evaluation), seeded RNG, keyboard + pointer
// state, and the score reader the harness polls: globalThis.__ggaGroundTruthRead() -> {state, value}.
var GGA = (function () {
  'use strict';
  var G = {};
  G.rng = function (seed) {
    var s = seed >>> 0;
    return function () { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
  };
  G.keys = {};
  G.pressed = [];          // key names pressed since the last update (each press once, even if released before it)
  G.mouse = { x: 0, y: 0, down: false };
  G.clicks = [];           // canvas-space points clicked since the last update
  var canvas = null;
  function name(e) { return e.code || e.key; }
  function canvasPoint(e) {
    var r = canvas.getBoundingClientRect();
    return { x: (e.clientX - r.left) * canvas.width / r.width, y: (e.clientY - r.top) * canvas.height / r.height };
  }
  window.addEventListener('keydown', function (e) {
    var n = name(e);
    if (!G.keys[n]) { G.pressed.push(n); }
    G.keys[n] = true;
    if (e.key) { G.keys[e.key.toLowerCase()] = true; }
    if (e.preventDefault && /Arrow|Space/.test(n)) { e.preventDefault(); }
  });
  window.addEventListener('keyup', function (e) {
    G.keys[name(e)] = false;
    if (e.key) { G.keys[e.key.toLowerCase()] = false; }
  });
  window.addEventListener('mousemove', function (e) { if (canvas) { var p = canvasPoint(e); G.mouse.x = p.x; G.mouse.y = p.y; } });
  window.addEventListener('mousedown', function (e) {
    if (canvas) { var p = canvasPoint(e); G.mouse.x = p.x; G.mouse.y = p.y; G.mouse.down = true; G.clicks.push(p); }
  });
  window.addEventListener('mouseup', function () { G.mouse.down = false; });
  G.wasPressed = function (n) { return G.pressed.indexOf(n) >= 0; };
  G.anyPressed = function () { return G.pressed.length > 0; };
  G.left = function () { return G.keys.ArrowLeft || G.keys.KeyA; };
  G.right = function () { return G.keys.ArrowRight || G.keys.KeyD; };
  G.up = function () { return G.keys.ArrowUp || G.keys.KeyW; };
  G.down = function () { return G.keys.ArrowDown || G.keys.KeyS; };
  G.inRect = function (p, x, y, w, h) { return p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h; };
  G.text = function (ctx, s, x, y, size, color, align) {
    ctx.font = (size || 16) + 'px monospace'; ctx.fillStyle = color || '#fff'; ctx.textAlign = align || 'left';
    ctx.textBaseline = 'middle'; ctx.fillText(s, x, y);
  };
  G.button = function (ctx, label, x, y, w, h, enabled) {
    ctx.fillStyle = enabled === false ? '#444' : '#2a7'; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = '#fff'; ctx.strokeRect(x, y, w, h);
    G.text(ctx, label, x + w / 2, y + h / 2, 18, '#fff', 'center');
  };
  // game: {w, h, update(dt), draw(ctx), state() -> menu|playing|terminal, value() -> number}
  G.run = function (game) {
    canvas = document.getElementById('c');
    canvas.width = game.w; canvas.height = game.h;
    var ctx = canvas.getContext('2d');
    var last = null, acc = 0, STEP = 1000 / 60;
    function frame(ts) {
      try {
        if (last === null) { last = ts; }
        acc += Math.min(100, ts - last); last = ts;
        while (acc >= STEP) {
          game.update(1 / 60);
          G.pressed.length = 0; G.clicks.length = 0;
          acc -= STEP;
        }
        game.draw(ctx);
      } finally {
        requestAnimationFrame(frame);       // a bug in one frame must never freeze the page
      }
    }
    globalThis.__ggaGroundTruthRead = function () { return { state: game.state(), value: game.value() }; };
    requestAnimationFrame(frame);
  };
  return G;
})();
