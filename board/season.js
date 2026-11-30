/* seasonal theme for every board page.
   on by itself from Dec 1 to Jan 2 (device clock, Vancouver is the only place this runs).
   ?season=holiday forces it on and ?season=off forces it off; the choice is remembered in localStorage
   until ?season=auto. Adds: tree + countdown in the masthead, a string of lights, light snowfall. */
(function () {
  'use strict';
  var de = document.documentElement, LS = 'board.season';

  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { if (v == null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) {} }

  var q = /[?&]season=(holiday|off|auto)\b/.exec(location.search);
  if (q) set(LS, q[1] === 'auto' ? null : q[1]);
  var pin = get(LS);

  var now = new Date(), od = /[?&]xmasdate=(\d{4})-(\d{2})-(\d{2})/.exec(location.search);
  if (od) { var t0 = new Date(); now = new Date(+od[1], +od[2] - 1, +od[3], t0.getHours(), t0.getMinutes()); }   // preview only
  var m = now.getMonth(), d = now.getDate();
  var inWindow = m === 11 || (m === 0 && d <= 2);
  var on = pin === 'holiday' || (pin !== 'off' && inWindow);
  if (!on) return;

  de.setAttribute('data-season', 'holiday');

  /* days until Christmas, and what to say once it's here */
  function message(t) {
    var mo = t.getMonth(), da = t.getDate();
    if (mo === 11 && da === 25) return { text: 'merry christmas' };
    if (mo === 11 && da > 25) return { text: 'happy holidays' };
    if (mo === 0) return { text: 'happy new year' };
    var xmas = new Date(t.getFullYear(), 11, 25), days = Math.ceil((xmas - new Date(t.getFullYear(), mo, da)) / 86400000);
    return { days: days, text: days === 1 ? 'day until christmas' : 'days until christmas' };
  }

  var TREE = '<svg class="xm-tree" viewBox="0 0 20 24" aria-hidden="true"><path d="M10 1 L16 9 H13 L18.5 16 H14 L20 22 H0 L6 16 H1.5 L7 9 H4 Z" fill="#2f9e66" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/><rect x="8.5" y="22" width="3" height="2" fill="#fff"/><circle cx="10" cy="1.5" r="1.6" fill="#f2c94c"/></svg>';

  function ready(fn) { if (document.body) fn(); else document.addEventListener('DOMContentLoaded', fn); }

  ready(function () {
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', '#b3202f');

    /* masthead: tree before the brand, countdown after it */
    var brand = document.querySelector('.masthead .brand');
    if (brand) {
      brand.insertAdjacentHTML('afterbegin', TREE);
      var msg = message(now), span = document.createElement('span');
      span.className = 'xm-count';
      span.innerHTML = msg.days ? '<b>' + msg.days + '</b> ' + msg.text : msg.text;
      brand.appendChild(span);
    }

    /* string of lights: wire sags between pegs, a bulb every 38px */
    var lights = document.createElement('div');
    lights.id = 'xm-lights';
    document.body.appendChild(lights);
    function drawLights() {
      var w = window.innerWidth, step = 44, colors = ['#e0453a', '#f2c94c', '#3fbf7f', '#4a86d8', '#e0538a'], wire = '', bulbs = '', i, n = Math.ceil(w / step) + 1;
      for (i = 0; i < n; i++) {
        var x0 = i * step, x1 = x0 + step, mid = (x0 + x1) / 2;
        wire += (i === 0 ? 'M' + x0 + ' 2 ' : '') + 'Q' + mid + ' 12 ' + x1 + ' 2 ';
        var by = 8.2, c = colors[i % colors.length];
        bulbs += '<g class="bulb"><rect x="' + (mid - 1.6) + '" y="' + (by - 2) + '" width="3.2" height="3.4" fill="#2b2b2b"/>' +
          '<ellipse cx="' + mid + '" cy="' + (by + 5) + '" rx="3.6" ry="5" fill="' + c + '"/>' +
          '<ellipse cx="' + mid + '" cy="' + (by + 5) + '" rx="8" ry="9" fill="' + c + '" opacity=".22"/></g>';
      }
      lights.innerHTML = '<svg viewBox="0 0 ' + w + ' 26" preserveAspectRatio="none"><path d="' + wire + '" fill="none" stroke="#2b2b2b" stroke-width="1.2"/>' + bulbs + '</svg>';
    }
    drawLights();
    var rt; window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(drawLights, 150); });

    /* snow: 16 snowflake designs (snow/snowflake_N.svg, artwork from lttstore.com), a few sizes, drifting and spinning slowly.
       White flakes get a soft grey glow on the light theme so they show up on white; plain white on dark.
       If the artwork fails to load, six-armed crystals are drawn instead. */
    if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    var cv = document.createElement('canvas'); cv.id = 'xm-snow'; document.body.appendChild(cv);
    var ctx = cv.getContext('2d'), W = 0, H = 0, flakes = [], dpr = Math.min(window.devicePixelRatio || 1, 2);
    var pool = [], tinted = [], tintedFor = '', SIZES = [22, 32, 44, 60];
    function size() { W = window.innerWidth; H = window.innerHeight; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); }
    size(); window.addEventListener('resize', size);
    for (var n = 1; n <= 16; n++) (function (n) {
      var im = new Image();
      im.onload = function () { pool.push(im); };
      im.src = 'snow/snowflake_' + n + '.svg';
    })(n);
    var fallback = (function () {
      var c = document.createElement('canvas'), g; c.width = c.height = 128; g = c.getContext('2d');
      g.translate(64, 64); g.strokeStyle = '#fff'; g.lineWidth = 7; g.lineCap = 'round';
      for (var k = 0; k < 6; k++) { g.save(); g.rotate(k * Math.PI / 3); g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -58); g.moveTo(0, -26); g.lineTo(-15, -40); g.moveTo(0, -26); g.lineTo(15, -40); g.stroke(); g.restore(); }
      return c;
    })();
    /* light theme: recolour the white artwork pale ice blue so it reads on a white page */
    function tint(im, color) {
      var c = document.createElement('canvas'), k = 128 / Math.max(im.width, im.height), g;
      c.width = Math.round(im.width * k); c.height = Math.round(im.height * k); g = c.getContext('2d');
      g.drawImage(im, 0, 0, c.width, c.height); g.globalCompositeOperation = 'source-in'; g.fillStyle = color; g.fillRect(0, 0, c.width, c.height);
      return c;
    }
    function flake(top) {
      var px = SIZES[Math.min(SIZES.length - 1, Math.floor(Math.pow(Math.random(), 1.5) * SIZES.length))];
      return { x: Math.random() * W, y: top ? -px : Math.random() * H, px: px, d: Math.random(), vy: 12 + px * .5 + Math.random() * 12, sw: Math.random() * 6.28, sa: 8 + Math.random() * 22,
               rot: Math.random() * 6.28, vr: (Math.random() - .5) * .5, a: .5 + Math.random() * .35 };
    }
    for (var i = 0; i < 42; i++) flakes.push(flake(false));
    var last = 0;
    function frame(t) {
      var dt = Math.min((t - last) / 1000, .1) || 0; last = t;
      var dark = de.getAttribute('data-theme') === 'dark';
      ctx.clearRect(0, 0, W, H);
      var src = pool;
      if (!dark && pool.length) {
        if (tintedFor !== 'light' || tinted.length !== pool.length) { tinted = pool.map(function (im) { return tint(im, '#a9cdf0'); }); tintedFor = 'light'; }
        src = tinted;
      }
      ctx.shadowColor = dark ? 'rgba(255,255,255,.35)' : 'rgba(70,130,200,.55)'; ctx.shadowBlur = 3 * dpr;
      for (var i = 0; i < flakes.length; i++) {
        var f = flakes[i];
        f.y += f.vy * dt; f.sw += dt * .6; f.rot += f.vr * dt;
        if (f.y > H + f.px) flakes[i] = f = flake(true);
        var im = src.length ? src[Math.floor(f.d * src.length)] : fallback, k = f.px / Math.max(im.width, im.height);
        var w = im.width * k, h = im.height * k;
        ctx.save(); ctx.globalAlpha = f.a; ctx.translate(f.x + Math.sin(f.sw) * f.sa, f.y); ctx.rotate(f.rot);
        ctx.drawImage(im, -w / 2, -h / 2, w, h); ctx.restore();
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  });
})();
