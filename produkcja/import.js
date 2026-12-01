/* Druk24 Produkcja — przenoszenie zleceń z kartki: ze zdjęcia albo z wklejonego tekstu. */
window.D24Import = (host) => {
'use strict';

const {$, $$, esc, oneLine, box} = host;
const MAX_SIDE = 2576, MAX_BYTES = 1800000;   // mieści się nawet przy domyślnym limicie PHP 2 MB
const [PICKUP, DELIVERY, COURIER] = host.pickups;
const pickupFrom = text => /wysy|kurier|paczk/i.test(text) ? COURIER : /dostaw|dowie|dow[oó]z|adres|\bul\.|przywie/i.test(text) ? DELIVERY : PICKUP;
const plDate = d => d.slice(8, 10) + '.' + d.slice(5, 7) + '.' + d.slice(0, 4);
let rows = [], photos = [], busy = '', adding = false, serial = 0, session = 0;

const open = () => rows.some(r => !r.done) || !!busy || adding;

/** Zmniejsza zdjęcie i zapisuje jako JPEG (przy okazji znikają dane EXIF, np. miejsce). */
async function shrink(file){
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    await new Promise((ok, fail) => { img.onload = ok; img.onerror = () => fail(new Error('Przeglądarka nie otworzyła tego pliku. Zapisz zdjęcie jako JPG.')); img.src = url; });
    let side = MAX_SIDE, quality = .88, blob = null;
    for (let i = 0; i < 6; i++){
      const scale = Math.min(1, side / Math.max(img.naturalWidth, img.naturalHeight));
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      blob = await new Promise(done => canvas.toBlob(done, 'image/jpeg', quality));
      if (!blob) throw new Error('Nie udało się przygotować zdjęcia.');
      if (blob.size <= MAX_BYTES) break;
      if (quality > .75) quality -= .08; else side = Math.round(side * .85);
    }
    return blob;
  } finally { URL.revokeObjectURL(url); }
}

function addRows(list, photo){
  list.forEach(o => rows.push({
    key:++serial, photo, pick:!o.taken, done:'', error:'',
    takenNumber:o.taken ? o.number : '', bumpNumber:o.bump ? o.number : '',
    number:o.number || '', customer:o.customer || '', phone:o.phone || '', email:o.email || '', product:o.product || '',
    quantity:o.quantity || '', price:o.price || '', accepted:o.accepted_date || '', date:o.pickup_date || '', time:o.pickup_time || '',
    description:o.description || '', material:o.material || '', payment:o.payment || '',
    delivery:o.delivery || '', pickup:pickupFrom(o.delivery || ''), notes:o.notes || '', raw:o.raw || '', uncertain:o.uncertain || ''
  }));
}

async function readPhotos(files){
  const mine = session;
  let n = 0;
  for (const file of files){
    n++;
    busy = 'Czytam zdjęcie ' + n + ' z ' + files.length + '… to może potrwać do minuty.';
    paint();
    try {
      const blob = await shrink(file);
      const send = () => { const form = new FormData(); form.append('action', 'ocr'); form.append('csrf', host.csrf()); form.append('image', blob, 'kartka.jpg'); return host.request({method:'POST', body:form}); };
      let data;
      try { data = await send(); }
      catch (e) { if (!(e.data && e.data.csrf_expired)) throw e; await host.renewCsrf(); data = await send(); }
      if (mine !== session) return;
      const photo = {blob, url:URL.createObjectURL(blob), name:'kartka-' + (photos.length + 1) + '.jpg', attach:true};
      photos.push(photo);
      addRows(data.orders, photo);
    } catch (e) {
      if (mine !== session) return;
      host.toast((files.length > 1 ? 'Zdjęcie ' + n + ': ' : '') + (e.status === 0 ? 'Brak połączenia z serwerem.' : e.message), [], 14000);
    }
  }
  busy = '';
  paint();
}

async function readText(){
  const field = $('#impText', box);
  const text = field.value.trim();
  if (!text) return host.toast('Wklej tekst zleceń.');
  const mine = session;
  busy = 'Czytam tekst…'; paint();
  try {
    const data = await host.post('ocr', {text});
    if (mine !== session) return;
    addRows(data.orders, null);
    busy = ''; paint(); $('#impText', box).value = '';
  } catch (e) {
    if (mine !== session) return;
    busy = ''; paint(); host.toast(e.message, [], 9000);
  }
}

const f = (r, key, name, extra = '', wide = false) =>
  '<label class="f' + (wide ? ' wide' : '') + '">' + name + '<input data-k="' + key + '" value="' + esc(r[key]) + '"' + extra + '></label>';
const area = (r, key, name) => '<label class="f wide">' + name + '<textarea data-k="' + key + '" maxlength="1500">' + esc(r[key]) + '</textarea></label>';

function warnings(r){
  const out = [];
  if (r.takenNumber && r.number === r.takenNumber) out.push('Numer ' + esc(r.number) + ' ma już inne zlecenie. Zmień go albo wyczyść pole.');
  if (r.bumpNumber && r.number === r.bumpNumber) out.push('Numer ' + esc(r.number) + ' system nadał wcześniej innemu zleceniu. Zostanie przy tej kartce, a tamto dostanie następny wolny.');
  if (r.date && r.date < host.today()) out.push('Termin odbioru już minął.');
  if (r.uncertain) out.push(esc(r.uncertain));
  return out.map(t => '<p class="imp-warn">' + t + '</p>').join('');
}
function rowHtml(r){
  if (r.done) return '<div class="card imp-done" data-row="' + r.key + '"><b>' + esc(r.done) + '</b> dodane: ' + esc(r.customer || r.phone || 'Klient z kartki') + (r.error ? '<p class="imp-warn">' + esc(r.error) + '</p>' : '') + '</div>';
  return '<div class="card imp-row" data-row="' + r.key + '">' +
    '<label class="check"><input type="checkbox" data-pick' + (r.pick ? ' checked' : '') + '>Dodaj to zlecenie</label>' +
    (r.error ? '<p class="imp-warn imp-error">' + esc(r.error) + '</p>' : '') +
    '<div class="imp-warns">' + warnings(r) + '</div>' +
    '<div class="imp-grid">' +
      f(r, 'number', 'Numer zamówienia', ' maxlength="20" placeholder="sam"') + f(r, 'quantity', 'Nakład', ' inputmode="numeric"') +
      f(r, 'product', 'Zamówienie', ' maxlength="190"', true) +
      f(r, 'accepted', 'Data przejęcia', ' type="date"') + f(r, 'date', 'Data realizacji', ' type="date"') +
      f(r, 'time', 'Godzina odbioru', ' type="time"') + f(r, 'price', 'Wartość zł', ' inputmode="decimal"') +
      f(r, 'customer', 'Klient', ' maxlength="190" placeholder="Klient z kartki"') + f(r, 'phone', 'Telefon', ' inputmode="tel" maxlength="80"') +
      f(r, 'email', 'E-mail', ' type="email"', true) +
      area(r, 'description', 'Opis') +
      f(r, 'material', 'Materiał od klienta', ' maxlength="200"') + f(r, 'payment', 'Rozliczenie', ' maxlength="200"') +
      '<label class="f wide">Odbiór<select data-k="pickup">' + [PICKUP, DELIVERY, COURIER].map(p => '<option' + (p === r.pickup ? ' selected' : '') + '>' + esc(p) + '</option>').join('') + '</select></label>' +
      f(r, 'delivery', 'Adres albo uwagi do odbioru', ' maxlength="300"', true) +
      area(r, 'notes', 'Uwagi') +
    '</div>' +
    (r.raw ? '<details><summary>Tekst z kartki</summary><p class="pre">' + esc(r.raw) + '</p></details>' : '') +
  '</div>';
}

function listHtml(){
  let html = '', last;
  rows.forEach(r => {
    if (r.photo && r.photo !== last){
      html += '<div class="imp-photo"><button type="button" data-zoom aria-label="Powiększ zdjęcie"><img alt="Zdjęcie kartki" src="' + r.photo.url + '"></button>' +
        '<label class="check"><input type="checkbox" data-attach="' + photos.indexOf(r.photo) + '"' + (r.photo.attach ? ' checked' : '') + '>Dołącz to zdjęcie do zleceń z niego</label></div>';
    }
    last = r.photo;
    html += rowHtml(r);
  });
  return html;
}
const picked = () => rows.filter(r => r.pick && !r.done);
function paintFoot(){
  const foot = $('#impFoot', box); if (!foot) return;
  const n = picked().length;
  foot.hidden = !rows.some(r => !r.done);
  const b = $('[data-add]', foot);
  b.textContent = adding ? 'Dodaję…' : n ? 'Dodaj zaznaczone (' + n + ')' : 'Zaznacz, co dodać';
  b.disabled = adding || !n || !!busy;
}
function paint(){
  if (host.openId() !== 'import') return;
  const list = $('#impList', box); if (!list) return;
  const body = $('.d-body', box), scroll = body.scrollTop;
  // Przerysowanie nie może wyrywać kursora komuś, kto właśnie poprawia pole.
  const active = list.contains(document.activeElement) ? document.activeElement : null;
  const focus = active && active.dataset.k ? {row:active.closest('[data-row]').dataset.row, key:active.dataset.k} : null;
  $('#impBusy', box).textContent = busy;
  $('#impBusy', box).hidden = !busy;
  $$('[data-photo], [data-read-text]', box).forEach(b => { b.disabled = !!busy || adding; });
  list.innerHTML = listHtml();
  body.scrollTop = scroll;
  const again = focus && $('[data-row="' + focus.row + '"] [data-k="' + focus.key + '"]', list);
  if (again) again.focus({preventScroll:true});
  paintFoot();
}

async function addPicked(){
  if (adding) return;
  const todo = picked();
  const bad = todo.find(r => r.price.trim() && host.parseMoney(r.price) === null);
  if (bad){ bad.error = 'Cena musi być liczbą, np. 149,90.'; paint(); return host.toast('Popraw cenę w zaznaczonym zleceniu.'); }
  adding = true; paintFoot();
  let added = 0, failed = 0;
  for (const r of todo){
    r.error = '';
    const product = oneLine(r.product), quantity = oneLine(r.quantity);
    const price = r.price.trim() ? host.parseMoney(r.price) : 0;
    const date = r.date || (r.time ? host.today() : '');
    const lines = [
      r.accepted ? 'Przyjęte: ' + plDate(r.accepted) : '',
      r.material.trim() ? 'Materiał od klienta: ' + oneLine(r.material) : '',
      r.payment.trim() ? 'Rozliczenie: ' + oneLine(r.payment) : '',
      r.delivery.trim() ? 'Odbiór: ' + oneLine(r.delivery) : '',
      r.notes.trim()
    ].filter(Boolean).join('\n');
    const note = [lines, r.raw ? 'Z kartki:\n' + r.raw : ''].filter(Boolean).join('\n\n').slice(0, 4000);
    try {
      const data = await host.post('create', {
        number:oneLine(r.number), title:'', total:'',
        items:[{title:product || 'Zlecenie z kartki', description:r.description.trim(), price, details:quantity ? [['Nakład', /^\d+$/.test(quantity) ? quantity + ' szt.' : quantity]] : []}],
        customer_name:oneLine(r.customer) || oneLine(r.phone) || 'Klient z kartki', customer_phone:oneLine(r.phone), customer_email:r.email.trim(),
        pickup:r.pickup, customer_notes:'', due:date ? host.fromLocal(date + 'T' + (r.time || '17:00')) : null,
        source:'Papier', assignee_id:'', internal_note:note, urgent:false
      });
      r.done = data.number; added++;
      if (r.photo && r.photo.attach){
        try { await host.uploadFile(data.order_id, new File([r.photo.blob], r.photo.name, {type:'image/jpeg'}), () => {}); }
        catch (e) { r.error = 'Zlecenie jest, ale zdjęcie się nie dołączyło: ' + e.message; }
      }
    } catch (e) {
      r.error = e.message; failed++;
      if (e.status === 409) r.takenNumber = oneLine(r.number);
      if (e.status === 0 || e.status === 401){ paint(); break; }
    }
    paint();
  }
  adding = false;
  paint();
  if (added) host.toast('Dodane zlecenia: ' + added + (failed ? '. Nie weszły: ' + failed + ', zobacz opis przy nich.' : '.'), [], 9000);
  else if (failed) host.toast('Nic nie dodane. Zobacz opis przy zleceniach.', [], 9000);
  host.sync();
}

function render(){
  const ocr = !!host.settings().ocr;
  const textarea = '<label class="f">Tekst zleceń<textarea id="impText" rows="5" placeholder="26.12_001 Jan Kowalski 500 100 200&#10;ulotki A5 1000 szt 180 zł&#10;odbiór 04.12 godz. 14"></textarea></label>' +
    '<p class="meta">Na telefonie przytrzymaj tekst na zdjęciu (Tekst na żywo albo Obiektyw Google), skopiuj i wklej tutaj. Każde zlecenie zacznij numerem albo oddziel pustą linią.</p>' +
    '<div class="row"><button type="button" data-read-text>Odczytaj tekst</button></div>';
  box.innerHTML = '<div class="d-top"><b>Przenieś zlecenia z kartki</b><button type="button" data-close data-k="close">Zamknij</button></div>' +
  '<div class="d-body" id="impBody">' +
    '<div class="card"><h4>Ze zdjęcia</h4>' + (ocr
      ? '<div class="row"><button type="button" class="primary" data-photo>Zrób albo wybierz zdjęcie</button></div><p class="meta">Prosto z góry, w dobrym świetle, najlepiej jedna kartka na zdjęcie. Zdjęcie trafia do usługi Claude (Anthropic) w celu odczytania.</p><input type="file" id="impFile" accept="image/*" multiple hidden>'
      : '<p class="meta">Czytanie zdjęć nie jest jeszcze włączone. Administrator dodaje klucz API w pliku wp-config.php (opis w instrukcji). Do tego czasu możesz wkleić tekst.</p>') + '</div>' +
    (ocr ? '<details class="card"><summary>Albo wklej tekst</summary>' + textarea + '</details>' : '<div class="card"><h4>Z wklejonego tekstu</h4>' + textarea + '</div>') +
    '<p class="imp-busy" id="impBusy" role="status" hidden></p>' +
    '<div id="impList"></div>' +
    '<div class="imp-foot" id="impFoot" hidden><button type="button" class="primary" data-add></button><span class="meta">Sprawdź pola przed dodaniem, odczyt może się mylić.</span></div>' +
  '</div>';
  paint();
  $('[data-close]', box).focus();
}

box.addEventListener('click', e => {
  if (host.openId() !== 'import') return;
  const b = e.target.closest('button'); if (!b || b.disabled) return;
  if (b.hasAttribute('data-photo')) $('#impFile', box).click();
  else if (b.hasAttribute('data-read-text')) readText();
  else if (b.hasAttribute('data-add')) addPicked();
  else if (b.hasAttribute('data-zoom')) b.closest('.imp-photo').classList.toggle('big');
});
box.addEventListener('change', e => {
  if (host.openId() !== 'import') return;
  const el = e.target;
  if (el.id === 'impFile'){ const files = [...el.files].slice(0, 20); el.value = ''; if (files.length) readPhotos(files); return; }
  if (el.dataset.attach !== undefined){ photos[Number(el.dataset.attach)].attach = el.checked; return; }
  if (el.hasAttribute('data-pick')){ const r = rows.find(x => x.key === Number(el.closest('[data-row]').dataset.row)); if (r){ r.pick = el.checked; paintFoot(); } }
});
box.addEventListener('input', e => {
  if (host.openId() !== 'import') return;
  const el = e.target, card = el.closest('[data-row]');
  if (!card || !el.dataset.k) return;
  const r = rows.find(x => x.key === Number(card.dataset.row)); if (!r) return;
  r[el.dataset.k] = el.value;
  if (el.dataset.k === 'delivery'){ r.pickup = pickupFrom(el.value); $('[data-k="pickup"]', card).value = r.pickup; }
  if (el.dataset.k === 'number' || el.dataset.k === 'date') $('.imp-warns', card).innerHTML = warnings(r);
  if (el.dataset.k === 'number' && r.takenNumber && el.value !== r.takenNumber && !r.pick){ r.pick = true; $('[data-pick]', card).checked = true; paintFoot(); }
});

function reset(){
  session++;
  photos.forEach(p => URL.revokeObjectURL(p.url));
  rows = []; photos = []; busy = ''; adding = false;
}

return {render, reset, open, adding:() => adding};
};
