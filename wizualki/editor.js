/**
 * Druk24 Wizualki — edytor wizualizacji koszulki (przód i tył na jednym obrazie 2576×1449, jak dotychczasowe wizualki).
 *
 * D24Editor.create({root, assetBase, swatches, onChange}) → {load(spec), getSpec(), hasContent(), exportBlob(maxBytes), addFiles(files), destroy()}
 * D24Editor.imageToBlob(file, maxBytes) → Promise<Blob>   // własny obraz zamiast generatora
 *
 * Opis (spec) to zwykły JSON: kolor koszulki i listy warstw (grafika albo napis) z położeniem względem koszulki,
 * więc wizualizację można otworzyć ponownie i poprawić. Grafiki zapisują się w opisie jako zmniejszone data-URL.
 */
(function (global) {
  'use strict';

  var W = 2576, H = 1449;
  var BOX = { front: { x: 22, y: 101, w: 1203, h: 1212 }, back: { x: 1357, y: 108, w: 1203, h: 1212 } };
  var LOGO = { x: 1128, y: 26, w: 322, h: 104 };
  var LABELS = { front: { text: 'PRZÓD', cx: 622 }, back: { text: 'TYŁ', cx: 1974 }, baseline: 1386, font: 'bold 48.5px Arial, Helvetica, sans-serif' };
  var CENTER_X = 603 / 1203;          // środek korpusu koszulki w ramce
  var SNAP = 0.012;                   // przyciąganie do środka
  var MAX_SOURCE = 1600;              // dłuższy bok wgranej grafiki po zmniejszeniu
  var DEFAULT_COLOR = { name: '00 WHITE', hex: '#e7e9e7' };
  var FONTS = [
    ['Arial', 'Arial, Helvetica, sans-serif'], ['Arial Black', '"Arial Black", Arial, sans-serif'], ['Impact', 'Impact, "Arial Narrow", sans-serif'],
    ['Archivo', 'Archivo, Arial, sans-serif'], ['Georgia', 'Georgia, serif'], ['Verdana', 'Verdana, Geneva, sans-serif'],
    ['Trebuchet', '"Trebuchet MS", sans-serif'], ['Courier New', '"Courier New", monospace'], ['Comic Sans', '"Comic Sans MS", cursive']
  ];

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function niceName(name) {
    var m = /^(\w{2})\s+(.*)$/.exec(name || '');
    if (!m) return name || '';
    return m[1] + ' ' + m[2].toLowerCase().replace(/(^|\s)\S/g, function (c) { return c.toUpperCase(); });
  }

  function loadImage(url) {
    return new Promise(function (resolve, reject) {
      var im = new Image();
      im.onload = function () { resolve(im); };
      im.onerror = function () { reject(new Error('Nie wczytano: ' + url)); };
      im.src = url;
    });
  }

  function readFileImage(file) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file);
      var im = new Image();
      im.onload = function () { URL.revokeObjectURL(url); resolve(im); };
      im.onerror = function () { URL.revokeObjectURL(url); reject(new Error('Nie da się odczytać „' + file.name + '” jako obrazu. Użyj PNG, JPG, WebP lub SVG.')); };
      im.src = url;
    });
  }

  function toBlobAsync(canvas, type, quality) {
    return new Promise(function (resolve) { canvas.toBlob(resolve, type, quality); });
  }

  /** Zmniejsza grafikę i zamienia na data-URL: JPG dla zdjęć, WebP (albo PNG) gdy może mieć przezroczystość. */
  function shrinkToDataUrl(im, file) {
    var nw = im.naturalWidth || im.width, nh = im.naturalHeight || im.height;
    if (!nw || !nh) throw new Error('Plik „' + file.name + '” nie ma rozmiaru (SVG bez wymiarów?). Zapisz go jako PNG.');
    var k = Math.min(1, MAX_SOURCE / Math.max(nw, nh));
    var c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(nw * k));
    c.height = Math.max(1, Math.round(nh * k));
    c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
    var url;
    if (file.type === 'image/jpeg') {
      url = c.toDataURL('image/jpeg', 0.92);
    } else {
      url = c.toDataURL('image/webp', 0.92);
      if (url.indexOf('data:image/webp') !== 0) url = c.toDataURL('image/png');
    }
    return { src: url, aspect: c.height / c.width };
  }

  /** Własny obraz (np. wizualka z Photoshopa) → JPG o szerokości do 2576 px, mieszczący się w limicie. */
  function imageToBlob(file, maxBytes) {
    return readFileImage(file).then(function (im) {
      var nw = im.naturalWidth || im.width, nh = im.naturalHeight || im.height;
      if (!nw || !nh) throw new Error('Nie da się odczytać wymiarów obrazu.');
      var k = Math.min(1, W / nw);
      var c = document.createElement('canvas');
      c.width = Math.max(500, Math.round(nw * k));
      c.height = Math.max(300, Math.round(nh * k));
      var ctx = c.getContext('2d');
      ctx.fillStyle = '#fff';
      ctx.fillRect(0, 0, c.width, c.height);
      var fit = Math.min(c.width / nw, c.height / nh);
      ctx.drawImage(im, (c.width - nw * fit) / 2, (c.height - nh * fit) / 2, nw * fit, nh * fit);
      return jpegUnder(c, maxBytes);
    });
  }

  function jpegUnder(canvas, maxBytes) {
    var qualities = [0.92, 0.86, 0.8, 0.72, 0.64, 0.55];
    var blob = null;
    return qualities.reduce(function (chain, q) {
      return chain.then(function (done) {
        if (done && done.size <= maxBytes) return done;
        return toBlobAsync(canvas, 'image/jpeg', q);
      });
    }, Promise.resolve(null)).then(function (b) { blob = b; return blob; });
  }

  function create(opts) {
    var root = opts.root;
    var base = opts.assetBase || 'assets/';
    var swatches = opts.swatches || [];
    var onChange = opts.onChange || function () {};
    var state = { color: { name: DEFAULT_COLOR.name, hex: DEFAULT_COLOR.hex }, front: [], back: [] };
    var side = 'front';
    var selected = null;
    var drag = null;
    var guide = false;
    var assets = null;
    var assetsReady = Promise.all([
      loadImage(base + 'front_fill.png'), loadImage(base + 'front_line.png'), loadImage(base + 'back_fill.png'),
      loadImage(base + 'back_line.png'), loadImage(base + 'logo.png')
    ]).then(function (list) {
      assets = { front: { fill: list[0], line: list[1] }, back: { fill: list[2], line: list[3] }, logo: list[4] };
      draw();
    });
    var work = document.createElement('canvas');
    work.width = BOX.front.w; work.height = BOX.front.h;
    var wctx = work.getContext('2d');
    var measure = document.createElement('canvas').getContext('2d');
    var raf = 0;

    root.innerHTML = [
      '<div class="ed">',
      '<div class="ed-stage"><canvas class="ed-canvas" width="' + W + '" height="' + H + '" tabindex="0" aria-label="Podgląd wizualizacji koszulki"></canvas>',
      '<p class="ed-hint">Przeciągnij grafikę, żeby ją przesunąć. Rogiem zmienisz rozmiar, uchwytem nad ramką obrócisz. Pliki możesz upuścić na podgląd albo wkleić (Ctrl+V).</p></div>',
      '<div class="ed-side">',
      '<section><h3>Kolor koszulki</h3><div class="ed-sw" role="listbox" aria-label="Kolory koszulek Malfini"></div>',
      '<div class="ed-colorline"><strong class="ed-cname"></strong><label class="ed-own">Inny kolor <input type="color" class="ed-cpick" aria-label="Własny kolor koszulki"></label></div></section>',
      '<section><h3>Nadruk</h3><div class="seg ed-seg" role="group" aria-label="Strona koszulki"><button type="button" data-side="front">Przód</button><button type="button" data-side="back">Tył</button></div>',
      '<ul class="ed-layers" aria-label="Warstwy nadruku"></ul>',
      '<div class="ed-add"><button type="button" data-add="img">Dodaj grafikę</button><button type="button" data-add="txt">Dodaj napis</button></div>',
      '<input type="file" class="ed-file" accept="image/*" multiple hidden>',
      '<div class="ed-props"></div></section>',
      '</div></div>'
    ].join('');
    var canvas = root.querySelector('.ed-canvas');
    var ctx = canvas.getContext('2d');
    var swBox = root.querySelector('.ed-sw');
    var cname = root.querySelector('.ed-cname');
    var cpick = root.querySelector('.ed-cpick');
    var layersBox = root.querySelector('.ed-layers');
    var propsBox = root.querySelector('.ed-props');
    var fileInput = root.querySelector('.ed-file');

    // ---------- geometria warstw ----------
    function geom(layer, sd) {
      var b = BOX[sd];
      var cx = b.x + layer.cx * b.w, cy = b.y + layer.cy * b.h, w, h;
      if (layer.t === 'img') {
        w = layer.w * b.w;
        h = w * (layer._ar || 1);
      } else {
        var px = layer.size * b.w;
        measure.font = fontString(layer, px);
        var lines = String(layer.text || '').split('\n');
        w = 0;
        lines.forEach(function (ln) { w = Math.max(w, measure.measureText(ln || ' ').width); });
        h = px * 1.15 * lines.length;
      }
      return { cx: cx, cy: cy, w: Math.max(w, 8), h: Math.max(h, 8), rot: (layer.rot || 0) * Math.PI / 180 };
    }

    function fontString(layer, px) {
      return (layer.bold ? 'bold ' : '') + Math.round(px) + 'px ' + (layer.font || FONTS[0][1]);
    }

    function toLocal(g, p) {
      var dx = p.x - g.cx, dy = p.y - g.cy, c = Math.cos(-g.rot), s = Math.sin(-g.rot);
      return { x: dx * c - dy * s, y: dx * s + dy * c };
    }

    function fromLocal(g, x, y) {
      var c = Math.cos(g.rot), s = Math.sin(g.rot);
      return { x: g.cx + x * c - y * s, y: g.cy + x * s + y * c };
    }

    // ---------- rysowanie ----------
    function drawLayer(c, layer, b, sd) {
      var g = geom(layer, sd);
      var cx = g.cx - b.x, cy = g.cy - b.y;
      c.save();
      c.translate(cx, cy);
      c.rotate(g.rot);
      if (layer.t === 'img') {
        if (layer._el && layer._el.complete && layer._el.naturalWidth) c.drawImage(layer._el, -g.w / 2, -g.h / 2, g.w, g.h);
      } else {
        var px = layer.size * b.w;
        c.font = fontString(layer, px);
        c.fillStyle = layer.color || '#000';
        c.textAlign = 'center';
        c.textBaseline = 'middle';
        var lines = String(layer.text || '').split('\n');
        lines.forEach(function (ln, i) { c.fillText(ln, 0, (i - (lines.length - 1) / 2) * px * 1.15); });
      }
      c.restore();
    }

    function drawShirt(target, sd) {
      var b = BOX[sd];
      wctx.globalCompositeOperation = 'source-over';
      wctx.clearRect(0, 0, work.width, work.height);
      wctx.fillStyle = state.color.hex;
      wctx.fillRect(0, 0, b.w, b.h);
      wctx.globalCompositeOperation = 'destination-in';
      wctx.drawImage(assets[sd].fill, 0, 0);
      wctx.globalCompositeOperation = 'source-atop';
      state[sd].forEach(function (layer) { drawLayer(wctx, layer, b, sd); });
      wctx.globalCompositeOperation = 'source-over';
      wctx.drawImage(assets[sd].line, 0, 0);
      target.drawImage(work, b.x, b.y);
    }

    function render(target) {
      target.fillStyle = '#fff';
      target.fillRect(0, 0, W, H);
      drawShirt(target, 'front');
      drawShirt(target, 'back');
      target.drawImage(assets.logo, LOGO.x, LOGO.y, LOGO.w, LOGO.h);
      target.fillStyle = '#000';
      target.font = LABELS.font;
      target.textAlign = 'center';
      target.textBaseline = 'alphabetic';
      target.fillText(LABELS.front.text, LABELS.front.cx, LABELS.baseline);
      target.fillText(LABELS.back.text, LABELS.back.cx, LABELS.baseline);
    }

    function drawSelection() {
      if (guide) {
        var b = BOX[side], gx = b.x + CENTER_X * b.w;
        ctx.save();
        ctx.strokeStyle = '#e5007e';
        ctx.lineWidth = 3;
        ctx.setLineDash([14, 10]);
        ctx.beginPath();
        ctx.moveTo(gx, b.y);
        ctx.lineTo(gx, b.y + b.h);
        ctx.stroke();
        ctx.restore();
      }
      if (!selected) return;
      var g = geom(selected, side);
      ctx.save();
      ctx.translate(g.cx, g.cy);
      ctx.rotate(g.rot);
      ctx.strokeStyle = '#00a3da';
      ctx.lineWidth = 4;
      ctx.setLineDash([16, 10]);
      ctx.strokeRect(-g.w / 2, -g.h / 2, g.w, g.h);
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.moveTo(0, -g.h / 2);
      ctx.lineTo(0, -g.h / 2 - 54);
      ctx.stroke();
      ctx.fillStyle = '#fff';
      [[g.w / 2, g.h / 2], [0, -g.h / 2 - 54]].forEach(function (pt) {
        ctx.beginPath();
        ctx.arc(pt[0], pt[1], 17, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      });
      ctx.restore();
    }

    function draw() {
      if (!assets) return;
      render(ctx);
      drawSelection();
    }

    function redraw() {
      if (raf) return;
      raf = requestAnimationFrame(function () { raf = 0; draw(); });
    }

    function changed() {
      redraw();
      onChange();
    }

    // ---------- warstwy ----------
    function attachImage(layer) {
      var im = new Image();
      im.onload = function () {
        layer._ar = (im.naturalHeight || 1) / (im.naturalWidth || 1);
        redraw();
        if (selected === layer) renderProps();
      };
      im.src = layer.src;
      layer._el = im;
    }

    function addFiles(files) {
      var list = Array.prototype.slice.call(files || []).filter(function (f) { return /^image\//.test(f.type); });
      if (!list.length) return Promise.reject(new Error('Wybierz plik graficzny (PNG, JPG, WebP lub SVG).'));
      return list.reduce(function (chain, file) {
        return chain.then(function () {
          return readFileImage(file).then(function (im) {
            var shrunk = shrinkToDataUrl(im, file);
            var w = shrunk.aspect > 1.2 ? 0.28 : 0.42;
            var layer = { t: 'img', name: file.name || 'grafika', src: shrunk.src, cx: CENTER_X, cy: side === 'front' ? 0.3 : 0.32, w: w, rot: 0 };
            attachImage(layer);
            layer._ar = shrunk.aspect;
            state[side].push(layer);
            selected = layer;
          });
        });
      }, Promise.resolve()).then(function () { renderAll(); changed(); });
    }

    function addText() {
      var layer = { t: 'txt', text: 'Napis', font: FONTS[0][1], bold: true, color: '#ffffff', cx: CENTER_X, cy: side === 'front' ? 0.3 : 0.32, size: 0.07, rot: 0 };
      state[side].push(layer);
      selected = layer;
      renderAll();
      changed();
    }

    function removeLayer(layer) {
      var list = state[side];
      var i = list.indexOf(layer);
      if (i >= 0) list.splice(i, 1);
      if (selected === layer) selected = null;
      renderAll();
      changed();
    }

    function moveLayer(layer, dir) {
      var list = state[side], i = list.indexOf(layer), j = i + dir;
      if (i < 0 || j < 0 || j >= list.length) return;
      list.splice(i, 1);
      list.splice(j, 0, layer);
      renderAll();
      changed();
    }

    // ---------- panel boczny ----------
    function renderSwatches() {
      swBox.innerHTML = swatches.map(function (s, i) {
        var on = s.hex.toLowerCase() === state.color.hex.toLowerCase();
        return '<button type="button" role="option" aria-selected="' + on + '" class="ed-swatch' + (on ? ' on' : '') + '" data-i="' + i + '" style="--c:' + esc(s.hex) + '" title="' + esc(niceName(s.name)) + '"><span class="sr">' + esc(niceName(s.name)) + '</span></button>';
      }).join('');
      var known = swatches.filter(function (s) { return s.hex.toLowerCase() === state.color.hex.toLowerCase(); })[0];
      cname.textContent = known ? niceName(known.name) : (state.color.name ? niceName(state.color.name) : 'Własny kolor') + ' ' + state.color.hex;
      cpick.value = /^#[0-9a-f]{6}$/i.test(state.color.hex) ? state.color.hex : '#e7e9e7';
    }

    function renderSide() {
      Array.prototype.forEach.call(root.querySelectorAll('.ed-seg button'), function (b) { b.setAttribute('aria-pressed', b.dataset.side === side ? 'true' : 'false'); });
    }

    function renderLayers() {
      var list = state[side];
      if (!list.length) {
        layersBox.innerHTML = '<li class="ed-empty">Na tej stronie nie ma jeszcze nadruku.</li>';
        return;
      }
      layersBox.innerHTML = list.map(function (l, i) {
        var label = l.t === 'img' ? l.name : '„' + String(l.text).split('\n')[0] + '”';
        var thumb = l.t === 'img' ? '<img src="' + esc(l.src) + '" alt="">' : '<b>T</b>';
        return '<li class="' + (l === selected ? 'on' : '') + '" data-i="' + i + '"><button type="button" class="ed-pick">' + thumb + '<span>' + esc(label) + '</span></button>'
          + '<button type="button" class="ed-mini" data-act="up" title="Wyżej" aria-label="Przesuń warstwę wyżej">▲</button>'
          + '<button type="button" class="ed-mini" data-act="down" title="Niżej" aria-label="Przesuń warstwę niżej">▼</button>'
          + '<button type="button" class="ed-mini" data-act="del" title="Usuń" aria-label="Usuń warstwę">✕</button></li>';
      }).reverse().join('');
    }

    function slider(label, name, value, min, max, step, unit) {
      return '<label class="ed-row"><span>' + label + '</span><input type="range" data-prop="' + name + '" min="' + min + '" max="' + max + '" step="' + step + '" value="' + value + '"><output>' + Math.round(value) + unit + '</output></label>';
    }

    function renderProps() {
      var l = selected;
      if (!l) { propsBox.innerHTML = ''; return; }
      var html = '';
      if (l.t === 'txt') {
        html += '<label class="ed-row ed-col"><span>Tekst</span><textarea data-prop="text" rows="2" maxlength="200">' + esc(l.text) + '</textarea></label>';
        html += '<div class="ed-row"><label>Czcionka <select data-prop="font">' + FONTS.map(function (f) { return '<option value="' + esc(f[1]) + '"' + (f[1] === l.font ? ' selected' : '') + '>' + esc(f[0]) + '</option>'; }).join('') + '</select></label>'
          + '<label class="ed-chk"><input type="checkbox" data-prop="bold"' + (l.bold ? ' checked' : '') + '> Pogrubienie</label>'
          + '<label>Kolor <input type="color" data-prop="color" value="' + esc(l.color) + '"></label></div>';
        html += slider('Rozmiar', 'size', l.size * 100, 2, 40, 0.5, '%');
      } else {
        html += slider('Rozmiar', 'w', l.w * 100, 3, 100, 0.5, '%');
      }
      html += slider('Obrót', 'rot', l.rot || 0, -180, 180, 1, '°');
      html += '<div class="ed-row ed-actions"><button type="button" data-act="center">Wyśrodkuj poziomo</button><button type="button" data-act="unrotate">Zerowy obrót</button></div>';
      propsBox.innerHTML = html;
    }

    function renderAll() {
      renderSwatches();
      renderSide();
      renderLayers();
      renderProps();
    }

    root.addEventListener('click', function (e) {
      var t = e.target;
      var sw = t.closest('.ed-swatch');
      if (sw) {
        var s = swatches[Number(sw.dataset.i)];
        state.color = { name: s.name, hex: s.hex };
        renderSwatches();
        changed();
        return;
      }
      var sd = t.closest('[data-side]');
      if (sd) { side = sd.dataset.side; selected = null; renderAll(); redraw(); return; }
      var add = t.closest('[data-add]');
      if (add) {
        if (add.dataset.add === 'txt') addText(); else fileInput.click();
        return;
      }
      var li = t.closest('.ed-layers li[data-i]');
      if (li) {
        var layer = state[side][Number(li.dataset.i)];
        var act = t.closest('[data-act]');
        if (act && act.dataset.act === 'del') return removeLayer(layer);
        if (act && act.dataset.act === 'up') return moveLayer(layer, 1);
        if (act && act.dataset.act === 'down') return moveLayer(layer, -1);
        selected = layer;
        renderLayers();
        renderProps();
        redraw();
        return;
      }
      var action = t.closest('.ed-props [data-act]');
      if (action && selected) {
        if (action.dataset.act === 'center') selected.cx = CENTER_X;
        if (action.dataset.act === 'unrotate') selected.rot = 0;
        renderProps();
        changed();
      }
    });

    root.addEventListener('input', function (e) {
      var el = e.target;
      if (el === cpick) {
        state.color = { name: '', hex: cpick.value };
        renderSwatches();
        changed();
        return;
      }
      var prop = el.dataset && el.dataset.prop;
      if (!prop || !selected) return;
      if (prop === 'text') {
        selected.text = el.value;
        renderLayers();
      } else if (prop === 'font' || prop === 'color') {
        selected[prop] = el.value;
      } else if (prop === 'bold') {
        selected.bold = el.checked;
      } else if (prop === 'w' || prop === 'size') {
        selected[prop] = Number(el.value) / 100;
        var out = el.parentNode.querySelector('output');
        if (out) out.textContent = Math.round(Number(el.value)) + '%';
      } else if (prop === 'rot') {
        selected.rot = Number(el.value);
        var out2 = el.parentNode.querySelector('output');
        if (out2) out2.textContent = Math.round(Number(el.value)) + '°';
      }
      changed();
    });

    fileInput.addEventListener('change', function () {
      var files = fileInput.files;
      addFiles(files).catch(notify).then(function () { fileInput.value = ''; });
    });

    function notify(error) {
      if (opts.onError) opts.onError(error); else console.error(error); // eslint-disable-line no-console
    }

    // ---------- mysz i dotyk ----------
    function toCanvas(e) {
      var r = canvas.getBoundingClientRect();
      return { x: (e.clientX - r.left) * W / r.width, y: (e.clientY - r.top) * H / r.height };
    }

    function sideAt(p) {
      return p.x < (BOX.front.x + BOX.front.w + BOX.back.x) / 2 ? 'front' : 'back';
    }

    function hitHandle(p) {
      if (!selected) return null;
      var g = geom(selected, side);
      var r = 46;
      var sc = fromLocal(g, g.w / 2, g.h / 2), ro = fromLocal(g, 0, -g.h / 2 - 54);
      if (Math.hypot(p.x - ro.x, p.y - ro.y) < r) return 'rotate';
      if (Math.hypot(p.x - sc.x, p.y - sc.y) < r) return 'scale';
      return null;
    }

    function hitLayer(p, sd) {
      var list = state[sd];
      for (var i = list.length - 1; i >= 0; i--) {
        var g = geom(list[i], sd), q = toLocal(g, p);
        if (Math.abs(q.x) <= g.w / 2 + 6 && Math.abs(q.y) <= g.h / 2 + 6) return list[i];
      }
      return null;
    }

    canvas.addEventListener('pointerdown', function (e) {
      if (!assets || e.button > 0) return;
      var p = toCanvas(e);
      var handle = hitHandle(p);
      if (handle) {
        var g = geom(selected, side);
        drag = { mode: handle, g: g, d0: Math.hypot(p.x - g.cx, p.y - g.cy), w0: selected.w, size0: selected.size };
      } else {
        var sd = sideAt(p);
        var hit = hitLayer(p, sd);
        if (sd !== side) { side = sd; renderSide(); }
        selected = hit;
        renderLayers();
        renderProps();
        if (hit) {
          var b = BOX[sd];
          drag = { mode: 'move', dx: p.x - (b.x + hit.cx * b.w), dy: p.y - (b.y + hit.cy * b.h) };
        }
      }
      if (drag) {
        try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* stary przeglądarkowy dotyk */ }
        e.preventDefault();
      }
      redraw();
    });

    canvas.addEventListener('pointermove', function (e) {
      if (!drag || !selected) return;
      var p = toCanvas(e), b = BOX[side];
      if (drag.mode === 'move') {
        selected.cx = clamp((p.x - drag.dx - b.x) / b.w, -0.15, 1.15);
        selected.cy = clamp((p.y - drag.dy - b.y) / b.h, -0.1, 1.1);
        guide = Math.abs(selected.cx - CENTER_X) < SNAP;
        if (guide) selected.cx = CENTER_X;
      } else if (drag.mode === 'scale') {
        var k = Math.hypot(p.x - drag.g.cx, p.y - drag.g.cy) / Math.max(drag.d0, 1);
        if (selected.t === 'img') selected.w = clamp(drag.w0 * k, 0.03, 1.2);
        else selected.size = clamp(drag.size0 * k, 0.02, 0.4);
      } else if (drag.mode === 'rotate') {
        var deg = Math.atan2(p.y - drag.g.cy, p.x - drag.g.cx) * 180 / Math.PI + 90;
        if (deg > 180) deg -= 360;
        if (deg < -180) deg += 360;
        [0, 90, -90, 180, -180].forEach(function (snap) { if (Math.abs(deg - snap) < 4) deg = snap; });
        selected.rot = Math.round(deg);
      }
      redraw();
    });

    function endDrag() {
      if (!drag) return;
      drag = null;
      guide = false;
      renderProps();
      changed();
    }
    canvas.addEventListener('pointerup', endDrag);
    canvas.addEventListener('pointercancel', endDrag);

    canvas.addEventListener('keydown', function (e) {
      if (!selected) return;
      var step = e.shiftKey ? 0.02 : 0.004;
      var moved = true;
      if (e.key === 'ArrowLeft') selected.cx -= step;
      else if (e.key === 'ArrowRight') selected.cx += step;
      else if (e.key === 'ArrowUp') selected.cy -= step;
      else if (e.key === 'ArrowDown') selected.cy += step;
      else if (e.key === 'Delete' || e.key === 'Backspace') { removeLayer(selected); e.preventDefault(); return; }
      else moved = false;
      if (moved) { e.preventDefault(); changed(); }
    });

    canvas.addEventListener('dragover', function (e) { e.preventDefault(); });
    canvas.addEventListener('drop', function (e) {
      e.preventDefault();
      if (!e.dataTransfer || !e.dataTransfer.files.length) return;
      side = sideAt(toCanvas(e));
      selected = null;
      renderSide();
      addFiles(e.dataTransfer.files).catch(notify);
    });

    function onPaste(e) {
      if (!root.isConnected || /^(INPUT|TEXTAREA|SELECT)$/.test((e.target || {}).tagName || '')) return;
      var files = (e.clipboardData && e.clipboardData.files) || [];
      if (files.length) {
        e.preventDefault();
        addFiles(files).catch(notify);
      }
    }
    document.addEventListener('paste', onPaste);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(redraw);

    function stripped(layer) {
      var out = {};
      Object.keys(layer).forEach(function (k) { if (k.charAt(0) !== '_') out[k] = layer[k]; });
      return out;
    }

    renderAll();

    return {
      ready: assetsReady,
      getSpec: function () { return { v: 1, kind: 'tshirt', color: state.color, front: state.front.map(stripped), back: state.back.map(stripped) }; },
      load: function (spec) {
        spec = spec && typeof spec === 'object' ? spec : {};
        state = { color: spec.color && /^#[0-9a-f]{6}$/i.test(spec.color.hex || '') ? { name: String(spec.color.name || ''), hex: spec.color.hex } : { name: DEFAULT_COLOR.name, hex: DEFAULT_COLOR.hex }, front: [], back: [] };
        ['front', 'back'].forEach(function (sd) {
          (Array.isArray(spec[sd]) ? spec[sd] : []).slice(0, 12).forEach(function (l) {
            if (!l || (l.t !== 'img' && l.t !== 'txt')) return;
            var layer = Object.assign({}, l);
            if (layer.t === 'img') attachImage(layer);
            state[sd].push(layer);
          });
        });
        selected = null;
        side = 'front';
        renderAll();
        redraw();
      },
      hasContent: function () { return state.front.length + state.back.length > 0; },
      specBytes: function () { return JSON.stringify(this.getSpec()).length; },
      exportBlob: function (maxBytes) {
        return assetsReady.then(function () {
          var c = document.createElement('canvas');
          c.width = W; c.height = H;
          render(c.getContext('2d'));
          return jpegUnder(c, maxBytes);
        });
      },
      addFiles: addFiles,
      destroy: function () { document.removeEventListener('paste', onPaste); root.innerHTML = ''; }
    };
  }

  global.D24Editor = { create: create, imageToBlob: imageToBlob, size: { w: W, h: H } };
})(window);
