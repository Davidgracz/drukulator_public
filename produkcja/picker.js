/*
 * Druk24 Produkcja — wybór produktu z cennika Drukulatora w nowym zleceniu.
 * Ceny liczy ten sam kod co w Drukulatorze (js/calculators.js) z tego samego pliku data/prices.json,
 * więc zmiana cennika w panelu działa tu od razu (po odświeżeniu strony). Nic tu nie zmienia cen.
 * Część liczącą (products / resolve / result) da się uruchomić bez przeglądarki; DOM jest na dole pliku.
 */
(function (global) {
  'use strict';

  let prices = null;
  let products = [];
  const calc = () => global.Calculators;

  const keys = o => (o && typeof o === 'object' && !Array.isArray(o)) ? Object.keys(o) : [];
  const byNum = list => list.slice().sort((a, b) => Number(a) - Number(b));
  const clone = o => JSON.parse(JSON.stringify(o == null ? {} : o));
  const num = v => Number(String(v == null ? '' : v).trim().replace(',', '.'));
  const text = n => String(Math.round(n * 100) / 100).replace('.', ',');
  const whole = v => String(Math.round(num(v)));
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const unique = list => [...new Set(list.map(String))];
  const price2 = v => Math.round((Number(v) + Number.EPSILON) * 100) / 100;

  /* ---------- pola ---------- */
  const select = (key, label, options, extra) => ({key, label, options, ...(extra || {})});
  // Ilość z cennika progowego: kilka gotowych liczb + „Inna ilość”
  const qtyPresets = (label, presets, max) => ({key: 'qty', label, kind: 'number', presets: unique(presets), def: String(presets[0] == null ? 1 : presets[0]), min: 1, max: max || 0, step: 1});
  const size = (key, label, step, unit) => ({key, label, kind: 'number', presets: null, def: '', min: 0, step, unit});

  function qtyCheck(v, label) {
    const n = num(v.qty);
    if (!(n >= 1) || !Number.isInteger(n)) throw new Error((label || 'Nakład') + ' musi być liczbą całkowitą, np. 100.');
    return n;
  }

  /* ---------- produkty ---------- */
  function build(data) {
    const C = calc();
    const list = [];
    const add = (group, label, steps, result) => list.push({id: group + '|' + label, group, label, steps, result});

    // Wizytówki
    const bc = data.wizytowki;
    if (bc && bc.formaty) {
      add('Druk reklamowy', 'Wizytówki', [
        () => select('print', 'Rodzaj druku', ['Cyfrowy 24h', 'Offsetowy']),
        () => select('format', 'Format', bc.formaty),
        v => select('finish', 'Wykończenie', keys(v.print === 'Cyfrowy 24h' ? C.DIGITAL_FINISH_KEYS : C.OFFSET_FINISH_KEYS)),
        v => select('sides', 'Zadruk', v.print === 'Cyfrowy 24h' ? ['Jednostronne', 'Dwustronne'] : ['Dwustronne']),
        v => select('qty', 'Nakład', byNum(keys(v.print === 'Cyfrowy 24h' ? bc.cyfrowe[C.DIGITAL_FINISH_KEYS[v.finish]] : bc.offsetowe[C.OFFSET_FINISH_KEYS[v.finish]])), {suffix: ' szt.'})
      ], v => {
        const n = qtyCheck(v);
        return {
          title: v.print === 'Offsetowy' ? 'Wizytówki offsetowe' : 'Wizytówki 24h',
          description: v.format + ', druk ' + v.print.toLowerCase() + ', ' + v.finish + ', ' + v.sides.toLowerCase() + ', ' + n + ' szt.',
          price: C.calculateBusinessCards(data, v.print, v.finish, n, v.sides), qty: String(n),
          details: [['Format', v.format], ['Wykończenie', v.finish], ['Zadruk', v.sides]]
        };
      });
    }

    // Ulotki
    const fl = data.ulotki;
    if (fl && keys(fl).length) {
      add('Druk reklamowy', 'Ulotki', [
        () => select('print', 'Rodzaj druku', keys(fl)),
        v => select('variant', 'Rodzaj ulotki', keys(fl[v.print])),
        v => select('format', 'Format', keys(fl[v.print][v.variant])),
        v => select('qty', 'Nakład', byNum(keys(fl[v.print][v.variant][v.format])), {suffix: ' szt.'})
      ], v => {
        const n = qtyCheck(v);
        return {
          title: 'Ulotki', description: v.print + ', ' + v.variant + ', format ' + v.format + ', ' + n + ' szt.',
          price: C.calculateFlyers(data, v.print, v.variant, v.format, n), qty: String(n),
          details: [['Format', v.format], ['Papier', '130 g'], ['Zadruk', 'Kolor dwustronny']]
        };
      });
    }

    // Plakaty (standardowe formaty; własny wymiar jeszcze tylko ręcznie)
    const pl = data.plakaty;
    if (pl && keys(pl).length) {
      const LARGE = 'Wielkoformatowy 24h';
      add('Druk reklamowy', 'Plakaty', [
        () => select('print', 'Rodzaj druku', keys(pl)),
        v => select('format', 'Format', keys(pl[v.print])),
        v => {
          if (v.print !== LARGE) return select('qty', 'Nakład', byNum(keys(pl[v.print][v.format])), {suffix: ' szt.'});
          const tiers = ((pl[v.print][v.format] || {}).progi_ilosciowe || []).map(t => t.min_szt);
          return qtyPresets('Nakład', [...tiers, 1, 2, 3, 4, 5, 10, 15, 20, 30].filter((n, i, a) => Number(n) <= 30 && a.indexOf(n) === i).sort((a, b) => a - b), 30);
        }
      ], v => {
        const n = qtyCheck(v);
        const r = C.calculatePosters(data, v.print, v.format, n);
        return {
          title: 'Plakaty', description: v.print + ', format ' + v.format + ', ' + n + ' szt.',
          price: r && typeof r === 'object' ? r.price : r, qty: String(n),
          details: [['Format', v.format], ['Materiał', v.print === LARGE ? 'Papier satynowy 135 g' : 'Papier 170 g, kolor jednostronny']]
        };
      });
    }

    // Strony katalogowe: rodzaj → wariant → format → nakład
    const ENVELOPES = {DL: '110 × 220 mm', C5: '162 × 229 mm', C6: '114 × 162 mm'};
    const catalog = (group, root, calculate, qtyLabel) => keys(root).forEach(type => {
      const variants = () => (root[type] && root[type].warianty) || {};
      add(group, type, [
        () => select('variant', 'Wariant', keys(variants())),
        v => select('format', 'Format', keys((variants()[v.variant] || {}).formaty)),
        v => select('qty', qtyLabel(type), byNum(keys(((variants()[v.variant] || {}).formaty || {})[v.format])), {suffix: ' szt.'})
      ], v => {
        const n = qtyCheck(v);
        const r = calculate(type, v.variant, v.format, n);
        const nameDetail = type === 'Koperty z nadrukiem' && ENVELOPES[v.format] ? v.format + ' (' + ENVELOPES[v.format] + ')' : v.format;
        return {
          title: type, description: v.variant + ', format ' + v.format + ', ' + n + ' szt.', price: r.price, qty: String(n),
          details: [['Format', nameDetail], ['Wariant', v.variant], ['Specyfikacja', r.description || '']].filter(d => d[1])
        };
      });
    });
    const nonEmpty = o => o && keys(o).length;
    if (nonEmpty(data.notesy_i_bloczki)) {
      const root = clone(data.notesy_i_bloczki); delete root.Biuwary;
      catalog('Notesy i bloczki', root, (t, va, f, n) => C.calculateNotepads(data, t, va, f, n), t => t === 'Bloczki samokopiujące' ? 'Liczba bloczków' : 'Nakład');
    }
    const company = clone(data.materialy_firmowe);
    const preprint = data.papier_firmowy && data.papier_firmowy.preprint_90g_kolor_jednostronny;
    if (nonEmpty(preprint)) company['Papier firmowy'] = {warianty: {'Preprint 90 g, kolor jednostronny': {opis: 'Papier firmowy w formacie A4 lub A5, preprint 90 g, druk kolorowy jednostronny.', formaty: clone(preprint)}}};
    if (nonEmpty(company)) catalog('Koperty, teczki, papier firmowy', company, (t, va, f, n) => C.calculateCatalogProduct(company, t, va, f, n), () => 'Nakład');
    if (nonEmpty(data.kalendarze)) {
      const root = clone(data.kalendarze);
      catalog('Kalendarze', root, (t, va, f, n) => C.calculateCatalogProduct(root, t, va, f, n), () => 'Nakład');
    }
    // Restauracje i hotele: ten sam zestaw co w Drukulatorze (notesy kelnerskie i bloczki bez formatu A4)
    const hospitality = clone(data.restauracje_hotele);
    const notes = data.notesy_i_bloczki || {};
    const withoutA4 = formats => Object.fromEntries(Object.entries(formats || {}).filter(([name]) => name !== 'A4'));
    const waiter = {};
    ['Notesy klejone', 'Notesy spiralowane'].forEach(type => {
      Object.entries((notes[type] && notes[type].warianty) || {}).forEach(([name, item]) => {
        const formats = withoutA4(item.formaty);
        if (keys(formats).length) waiter[(type === 'Notesy klejone' ? 'Klejone' : 'Spiralowane') + ' — ' + name] = {opis: item.opis, formaty: formats};
      });
    });
    if (keys(waiter).length) hospitality['Notesy kelnerskie'] = {warianty: waiter};
    const pads = {};
    Object.entries(((notes['Bloczki samokopiujące'] || {}).warianty) || {}).forEach(([name, item]) => {
      const formats = withoutA4(item.formaty);
      if (keys(formats).length) pads[name] = {opis: item.opis, formaty: formats};
    });
    if (keys(pads).length) hospitality['Bloczki samokopiujące'] = {warianty: pads};
    if (nonEmpty(hospitality)) catalog('Restauracje i hotele', hospitality, (t, va, f, n) => C.calculateCatalogProduct(hospitality, t, va, f, n), t => t === 'Bloczki samokopiujące' ? 'Liczba bloczków' : 'Nakład');

    // Roll-up i X-baner
    keys(data.rollup).forEach(type => {
      const sizes = keys(data.rollup[type]).filter(name => data.rollup[type][name] && data.rollup[type][name].progi_ilosciowe);
      if (!sizes.length) return;
      add('Wielki format', type, [
        () => select('size', 'Szerokość / format', sizes),
        v => qtyPresets('Ilość', [...((data.rollup[type][v.size] || {}).progi_ilosciowe || []).map(t => t.min_szt), 1, 2, 3, 4, 5, 10].filter((n, i, a) => a.indexOf(n) === i).sort((a, b) => a - b))
      ], v => {
        const n = qtyCheck(v, 'Ilość');
        const r = C.calculateRollup(data, type, v.size, n);
        return {title: type, description: type + ', ' + v.size + ', ' + n + ' szt.', price: r.price, qty: String(n), details: [['Szerokość / format', v.size]]};
      });
    });

    // Banery i folie (cena z metrów kwadratowych)
    if (nonEmpty(data.banery)) {
      add('Wielki format', 'Banery i folie', [
        () => select('material', 'Materiał', keys(data.banery)),
        () => size('width', 'Szerokość, cm', 0.1, 'cm'),
        () => size('height', 'Wysokość, cm', 0.1, 'cm'),
        () => qtyPresets('Ilość', [1, 2, 3, 4, 5, 10])
      ], v => {
        if (v.width === '' || v.height === '') return null;
        const n = qtyCheck(v, 'Ilość');
        const w = num(v.width), h = num(v.height);
        const r = C.calculateBanner(data, w, h, n, v.material);
        const details = [['Wymiar', text(w) + ' × ' + text(h) + ' cm'], ['Materiał', v.material]];
        if ((data.banery[v.material] || {}).oczka_w_standardzie) details.push(['Wykończenie', 'Oczka']);
        return {title: v.material, description: v.material + ', ' + text(w) + ' × ' + text(h) + ' cm, ' + n + ' szt.', price: r.price, qty: String(n), details};
      });
    }

    // Naklejki, etykiety, magnesy i produkty taxi
    const st = data.naklejki;
    if (st) {
      keys(st.powierzchniowe).forEach(type => add('Naklejki i magnesy', type, [
        () => size('width', 'Szerokość sztuki, mm', 1, 'mm'),
        () => size('height', 'Wysokość sztuki, mm', 1, 'mm'),
        () => qtyPresets('Ilość', [50, 100, 200, 250, 500, 1000])
      ], v => {
        if (v.width === '' || v.height === '') return null;
        const n = qtyCheck(v, 'Ilość');
        const w = num(v.width), h = num(v.height);
        const r = C.calculateStickers(data, type, n, w, h);
        return {title: type, description: type + ', ' + text(w) + ' × ' + text(h) + ' mm, zamawiana ilość ' + n + ' szt.', price: r.price, qty: String(n), details: [['Wymiar', text(w) + ' × ' + text(h) + ' mm']]};
      }));
      keys(st.taxi).forEach(type => add('Naklejki i magnesy', type, [
        () => qtyPresets('Ilość kompletów / sztuk', [1, 2, 3, 4, 5, 10])
      ], v => {
        const n = qtyCheck(v, 'Ilość');
        const r = C.calculateStickers(data, type, n, null, null);
        return {title: type, description: type + ', ' + n + ' szt./kompletów', price: r.price, qty: String(n), details: []};
      }));
    }

    // Laminowanie
    if (data.laminowanie && nonEmpty(data.laminowanie.formaty)) {
      add('Inne', 'Laminowanie', [
        () => select('format', 'Format dokumentu', keys(data.laminowanie.formaty)),
        () => qtyPresets('Ilość', [1, 2, 5, 10, 20, 50, 100])
      ], v => {
        const n = qtyCheck(v, 'Ilość');
        const r = C.calculateLamination(data, v.format, n);
        return {title: 'Laminowanie', description: 'Format ' + v.format + ', ' + n + ' szt., folia ' + r.foilMicrons + ' µm', price: r.price, qty: String(n), details: [['Format', v.format]]};
      });
    }
    return list;
  }

  /**
   * Układa pola produktu po kolei: każdy wybór zawęża następne. Wartość spoza listy wraca do pierwszej z listy.
   * values: dotychczasowe wybory (tekst), own: pola ilości wpisane ręcznie zamiast z listy.
   */
  function resolve(product, values, own) {
    const out = {}, fields = [];
    (product.steps || []).forEach(make => {
      const f = make(out);
      if (!f) return;
      const have = values && values[f.key] != null ? String(values[f.key]) : '';
      if (f.options) {
        const list = f.options.map(String);
        out[f.key] = list.includes(have) ? have : (list[0] == null ? '' : list[0]);
      } else if (f.presets && !(own && own[f.key])) {
        out[f.key] = f.presets.includes(have) ? have : f.def;
      } else {
        out[f.key] = have !== '' || (own && own[f.key]) ? have : f.def;
      }
      fields.push({...f, value: out[f.key], own: !!(own && own[f.key])});
    });
    return {fields, values: out};
  }

  function load(url) {
    if (!calc()) return Promise.reject(new Error('Brak kalkulatora cen.'));
    if (prices) return Promise.resolve(products);
    return fetch(url, {cache: 'no-store', credentials: 'same-origin'}).then(r => {
      if (!r.ok) throw new Error('Cennik: HTTP ' + r.status);
      return r.json();
    }).then(data => {
      prices = data; products = build(data);
      return products;
    });
  }

  function useData(data) { prices = data; products = build(data); return products; }

  /* ---------- widok ---------- */
  function productOptions() {
    if (!products.length) return '<option value="">Cennik niedostępny</option>';
    const groups = [];
    products.forEach(p => {
      let g = groups.find(x => x.name === p.group);
      if (!g) groups.push(g = {name: p.group, items: []});
      g.items.push(p);
    });
    return '<option value="">Wybierz z cennika…</option>' + groups.map(g => '<optgroup label="' + esc(g.name) + '">' + g.items.map(p => '<option value="' + esc(p.id) + '">' + esc(p.label) + '</option>').join('') + '</optgroup>').join('');
  }

  function fieldHtml(f) {
    if (f.options) {
      if (f.options.length < 2) return '';
      return '<label class="f">' + esc(f.label) + '<select data-pk-f="' + f.key + '">' + f.options.map(o => '<option value="' + esc(o) + '"' + (String(o) === f.value ? ' selected' : '') + '>' + esc(o + (f.suffix || '')) + '</option>').join('') + '</select></label>';
    }
    if (f.presets) {
      return '<label class="f">' + esc(f.label) + '<span class="pk-qty"><select data-pk-f="' + f.key + '" data-pk-presets>' +
        f.presets.map(o => '<option value="' + esc(o) + '"' + (!f.own && o === f.value ? ' selected' : '') + '>' + esc(o + ' szt.') + '</option>').join('') +
        '<option value="__own"' + (f.own ? ' selected' : '') + '>Inna ilość…</option></select>' +
        '<input data-pk-n="' + f.key + '" type="number" inputmode="numeric" min="1"' + (f.max ? ' max="' + f.max + '"' : '') + ' step="1" value="' + esc(f.own ? f.value : '') + '" placeholder="szt."' + (f.own ? '' : ' hidden') + ' aria-label="Ilość"></span></label>';
    }
    return '<label class="f">' + esc(f.label) + '<input data-pk-n="' + f.key + '" type="number" inputmode="decimal" min="0" step="' + f.step + '" value="' + esc(f.value) + '" placeholder="' + esc(f.unit || '') + '"></label>';
  }

  function message(box, textValue, kind) {
    const el = box.querySelector('[data-pk-msg]');
    if (!el) return;
    el.textContent = textValue || '';
    el.hidden = !textValue;
    el.dataset.kind = kind || '';
  }

  function money(v) { return (Math.round(Number(v) * 100) / 100).toFixed(2).replace('.', ','); }

  function compute(box) {
    const st = box._pk;
    if (!st || !st.product) return message(box, '');
    try {
      const r = st.product.result(st.values);
      if (!r) { box.dispatchEvent(new CustomEvent('pk-clear', {bubbles: true})); return message(box, 'Wpisz wymiary, a cena wypełni się sama.', 'info'); }
      r.price = price2(r.price);
      if (!(r.price >= 0)) throw new Error('Brak ceny dla tego wyboru.');
      box.dispatchEvent(new CustomEvent('pk-result', {bubbles: true, detail: r}));
      message(box, 'Cena z cennika: ' + money(r.price) + ' zł. Pola poniżej możesz poprawić ręcznie.', 'ok');
    } catch (err) {
      box.dispatchEvent(new CustomEvent('pk-clear', {bubbles: true}));
      message(box, (err && err.message) || 'Nie udało się policzyć ceny.', 'error');
    }
  }

  function draw(box, focusKey) {
    const st = box._pk, area = box.querySelector('[data-pk-fields]');
    if (!st.product) { area.innerHTML = ''; return; }
    const res = resolve(st.product, st.values, st.own);
    st.values = res.values;
    area.innerHTML = res.fields.map(fieldHtml).join('');
    const again = focusKey && area.querySelector('[data-pk-f="' + focusKey + '"]');
    if (again) again.focus({preventScroll: true});
  }

  /** Obsługa zdarzeń formularza; true, gdy zdarzenie było z wyboru produktu. */
  function handle(e) {
    const t = e.target, box = t && t.closest && t.closest('[data-pk-box]');
    if (!box) return false;
    const st = box._pk || (box._pk = {product: null, values: {}, own: {}});
    if (e.type === 'change' && t.hasAttribute('data-pk')) {
      st.product = products.find(p => p.id === t.value) || null;
      st.values = {}; st.own = {};
      draw(box); message(box, ''); compute(box);
    } else if (e.type === 'change' && t.hasAttribute('data-pk-f')) {
      const key = t.getAttribute('data-pk-f');
      if (t.hasAttribute('data-pk-presets')) {
        if (t.value === '__own') st.own[key] = true; else { st.own[key] = false; st.values[key] = t.value; }
      } else st.values[key] = t.value;
      draw(box, key);
      const own = box.querySelector('[data-pk-n="' + key + '"]:not([hidden])');
      if (own && t.value === '__own') own.focus({preventScroll: true});
      compute(box);
    } else if (e.type === 'input' && t.hasAttribute('data-pk-n')) {
      st.values[t.getAttribute('data-pk-n')] = t.value;
      compute(box);
    }
    return true;
  }

  /** Po wczytaniu cennika uzupełnia listy produktów w już narysowanych pozycjach. */
  function fill(root) {
    (root || document).querySelectorAll('select[data-pk="product"]').forEach(s => {
      if (s.dataset.ready === '1') return;
      const keep = s.value;
      s.innerHTML = productOptions(); s.value = keep && products.some(p => p.id === keep) ? keep : '';
      s.disabled = !products.length; s.dataset.ready = '1';
    });
  }

  function boxHtml() {
    return '<div class="pk" data-pk-box><label class="f">Wybierz z cennika, a nazwa i cena wypełnią się same' +
      '<select data-pk="product"' + (products.length ? ' data-ready="1"' : ' disabled') + '>' + (products.length ? productOptions() : '<option value="">Wczytuję cennik…</option>') + '</select></label>' +
      '<div class="pk-fields" data-pk-fields></div><p class="pk-msg" data-pk-msg hidden></p></div>';
  }

  global.D24Pick = {load, useData, products: () => products, resolve, handle, fill, boxHtml, ready: () => products.length > 0};
})(typeof window !== 'undefined' ? window : globalThis);
