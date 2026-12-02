/* Druk24 Produkcja — import zleceń: ze zdjęcia kartki, z pliku CSV albo z wklejonego tekstu. */
window.D24Import = (host) => {
'use strict';

const {$, $$, esc, oneLine, box} = host;
const MAX_SIDE = 2576, MAX_BYTES = 1800000;   // mieści się nawet przy domyślnym limicie PHP 2 MB
const [PICKUP, DELIVERY, COURIER] = host.pickups;
const pickupFrom = text => /wysy|kurier|paczk/i.test(text) ? COURIER : /dostaw|dowie|dow[oó]z|adres|\bul\.|przywie/i.test(text) ? DELIVERY : PICKUP;
const plDate = d => d.slice(8, 10) + '.' + d.slice(5, 7) + '.' + d.slice(0, 4);
const CSV_MAX_FILE = 600000;
const TEMPLATE = ['Numer', 'Klient', 'Telefon', 'E-mail', 'Zamówienie', 'Nakład', 'Opis', 'Cena', 'Data przyjęcia', 'Data realizacji', 'Godzina', 'Materiał od klienta', 'Rozliczenie', 'Dostawa', 'Uwagi'];
let rows = [], photos = [], busy = '', progress = '', adding = false, serial = 0, session = 0;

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

function addRows(list, photo, csv = false){
  list.forEach(o => rows.push({
    key:++serial, photo, csv, edit:false, dup:!!o.dup, pick:!o.taken, done:'', error:'',
    takenNumber:o.taken ? o.number : '', bumpNumber:o.bump ? o.number : '',
    number:o.number || '', customer:o.customer || '', phone:o.phone || '', email:o.email || '', product:o.product || '',
    quantity:o.quantity || '', price:o.price || '', accepted:o.accepted_date || '', date:o.pickup_date || '', time:o.pickup_time || '',
    description:o.description || '', material:o.material || '', payment:o.payment || '',
    delivery:o.delivery || '', pickup:pickupFrom(o.delivery || ''), notes:o.notes || '', raw:o.raw || '', uncertain:o.uncertain || ''
  }));
}

/** Lista jest pod przyciskami, więc po wczytaniu przewijamy do pierwszego nowego zlecenia. */
function reveal(from){
  if (host.openId() !== 'import' || !rows[from]) return;
  const row = $('[data-row="' + rows[from].key + '"]', box);
  if (!row) return;
  const photo = row.previousElementSibling;
  (photo && photo.classList.contains('imp-photo') ? photo : row).scrollIntoView({block:'start'});
}

async function readPhotos(files){
  const mine = session, from = rows.length;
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
  reveal(from);
}

async function readText(){
  const field = $('#impText', box);
  const text = field.value.trim();
  if (!text) return host.toast('Wklej tekst zleceń.');
  const mine = session, from = rows.length;
  busy = 'Czytam tekst…'; paint();
  try {
    const data = await host.post('ocr', {text});
    if (mine !== session) return;
    addRows(data.orders, null, data.format === 'csv');
    busy = ''; paint(); $('#impText', box).value = '';
    reveal(from);
    tellUnknown(data.unknown);
  } catch (e) {
    if (mine !== session) return;
    busy = ''; paint(); host.toast(e.message, [], 9000);
  }
}

function tellUnknown(names){
  if (names && names.length) host.toast('Kolumny, których nie znam, są w uwagach: ' + names.join(', ') + '.', [], 12000);
}

/** Excel po polsku często zapisuje CSV w Windows-1250 zamiast UTF-8. */
function decode(bytes){
  if (bytes[0] === 0xFF && bytes[1] === 0xFE) return new TextDecoder('utf-16le').decode(bytes);
  try { return new TextDecoder('utf-8', {fatal:true}).decode(bytes); }
  catch (e) { return new TextDecoder('windows-1250').decode(bytes); }
}

async function readCsv(file){
  if (file.size > CSV_MAX_FILE) return host.toast('Plik jest za duży. Podziel go na części.', [], 9000);
  const mine = session, from = rows.length;
  busy = 'Czytam plik…'; paint();
  try {
    const bytes = new Uint8Array(await file.arrayBuffer());
    if ((bytes[0] === 0x50 && bytes[1] === 0x4B) || (bytes[0] === 0xD0 && bytes[1] === 0xCF)) throw new Error('To plik arkusza (Excel, Numbers), nie CSV. Zapisz go jako CSV i wybierz jeszcze raz.');
    const data = await host.post('ocr', {text:decode(bytes), csv:1});
    if (mine !== session) return;
    addRows(data.orders, null, true);
    busy = ''; paint();
    reveal(from);
    tellUnknown(data.unknown);
  } catch (e) {
    if (mine !== session) return;
    busy = ''; paint(); host.toast(e.message, [], 12000);
  }
}

function template(){
  const url = URL.createObjectURL(new Blob(['\uFEFF' + TEMPLATE.join(';') + '\r\n'], {type:'text/csv;charset=utf-8'}));
  const a = document.createElement('a');
  a.href = url; a.download = 'wzor-zlecen.csv';
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

const f = (r, key, name, extra = '', wide = false) =>
  '<label class="f' + (wide ? ' wide' : '') + '">' + name + '<input data-k="' + key + '" value="' + esc(r[key]) + '"' + extra + '></label>';
const area = (r, key, name) => '<label class="f wide">' + name + '<textarea data-k="' + key + '" maxlength="1500">' + esc(r[key]) + '</textarea></label>';

function warnings(r){
  const out = [];
  if (r.takenNumber && r.number === r.takenNumber) out.push('Numer ' + esc(r.number) + (r.dup ? ' jest w pliku drugi raz.' : ' ma już inne zlecenie.') + ' Zmień go albo wyczyść pole.');
  if (r.bumpNumber && r.number === r.bumpNumber) out.push('Numer ' + esc(r.number) + ' system nadał wcześniej innemu zleceniu. Zostanie przy tym z importu, a tamto dostanie następny wolny.');
  if (r.date && r.date < host.today()) out.push('Termin odbioru już minął.');
  if (r.uncertain) out.push(esc(r.uncertain));
  return out.map(t => '<p class="imp-warn">' + t + '</p>').join('');
}
const who = r => r.customer || r.phone || (r.csv ? 'Klient z importu' : 'Klient z kartki');

function fields(r){
  return '<div class="imp-grid">' +
    f(r, 'number', 'Numer zamówienia', ' maxlength="20" placeholder="sam"') + f(r, 'quantity', 'Nakład', ' inputmode="numeric"') +
    f(r, 'product', 'Zamówienie', ' maxlength="190"', true) +
    f(r, 'accepted', 'Data przejęcia', ' type="date"') + f(r, 'date', 'Data realizacji', ' type="date"') +
    f(r, 'time', 'Godzina odbioru', ' type="time"') + f(r, 'price', 'Wartość zł', ' inputmode="decimal"') +
    f(r, 'customer', 'Klient', ' maxlength="190"') + f(r, 'phone', 'Telefon', ' inputmode="tel" maxlength="80"') +
    f(r, 'email', 'E-mail', ' type="email"', true) +
    area(r, 'description', 'Opis') +
    f(r, 'material', 'Materiał od klienta', ' maxlength="200"') + f(r, 'payment', 'Rozliczenie', ' maxlength="200"') +
    '<label class="f wide">Odbiór<select data-k="pickup">' + [PICKUP, DELIVERY, COURIER].map(p => '<option' + (p === r.pickup ? ' selected' : '') + '>' + esc(p) + '</option>').join('') + '</select></label>' +
    f(r, 'delivery', 'Adres albo uwagi do odbioru', ' maxlength="300"', true) +
    area(r, 'notes', 'Uwagi') +
  '</div>';
}

/** Zlecenia z tabeli są zwinięte do dwóch linii — bywa ich kilkadziesiąt naraz. */
function summary(r){
  const facts = [
    r.product, r.quantity ? r.quantity + ' szt.' : '',
    r.date ? 'odbiór ' + plDate(r.date) + (r.time ? ' ' + r.time : '') : (host.settings().auto_due && host.settings().auto_due.on ? 'termin ustawi się sam' : 'bez terminu'),
    r.price ? r.price + ' zł' : ''
  ].filter(Boolean).join(', ');
  return '<p class="imp-sum"><b>' + esc(r.number || 'numer nada się sam') + '</b> ' + esc(who(r)) + '</p><p class="meta">' + esc(facts) + '</p>';
}

function rowHtml(r){
  if (r.done) return '<div class="card imp-done" data-row="' + r.key + '"><b>' + esc(r.done) + '</b> dodane: ' + esc(who(r)) + (r.error ? '<p class="imp-warn">' + esc(r.error) + '</p>' : '') + '</div>';
  return '<div class="card imp-row' + (r.csv ? ' compact' : '') + '" data-row="' + r.key + '">' +
    '<label class="check"><input type="checkbox" data-pick' + (r.pick ? ' checked' : '') + '>Dodaj to zlecenie</label>' +
    (r.csv ? summary(r) : '') +
    (r.error ? '<p class="imp-warn imp-error">' + esc(r.error) + '</p>' : '') +
    '<div class="imp-warns">' + warnings(r) + '</div>' +
    (r.csv ? '<button type="button" class="small" data-edit aria-expanded="' + r.edit + '">' + (r.edit ? 'Zwiń' : 'Popraw pola') + '</button>' : '') +
    (!r.csv || r.edit ? fields(r) : '') +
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
const conflict = r => !!r.takenNumber && r.number === r.takenNumber;
function paintFoot(){
  const foot = $('#impFoot', box); if (!foot) return;
  const n = picked().length;
  const waiting = rows.filter(r => !r.done);
  foot.hidden = !waiting.length;
  const b = $('[data-add]', foot);
  b.textContent = adding ? 'Dodaję ' + progress + '…' : n ? 'Dodaj zaznaczone (' + n + ')' : 'Zaznacz, co dodać';
  b.disabled = adding || !n || !!busy;
  const all = $('[data-all]', foot), free = waiting.filter(r => !conflict(r));
  all.closest('label').hidden = waiting.length < 3;
  all.checked = free.length > 0 && free.every(r => r.pick);
  all.disabled = adding || !free.length;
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
  $$('[data-photo], [data-csv], [data-read-text]', box).forEach(b => { b.disabled = !!busy || adding; });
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
  if (bad){ bad.error = 'Cena musi być liczbą, np. 149,90.'; bad.edit = true; paint(); $('[data-row="' + bad.key + '"]', box).scrollIntoView({block:'center'}); return host.toast('Popraw cenę w zaznaczonym zleceniu.'); }
  const mine = session;
  adding = true;
  let added = 0, failed = 0;
  for (const [i, r] of todo.entries()){
    if (mine !== session) return;
    progress = (i + 1) + ' z ' + todo.length;
    paintFoot();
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
    const origin = r.csv ? 'z importu' : 'z kartki';
    try {
      const data = await host.post('create', {
        number:oneLine(r.number), title:'', total:'',
        items:[{title:product || 'Zlecenie ' + origin, description:r.description.trim(), price, details:quantity ? [['Nakład', /^\d+$/.test(quantity) ? quantity + ' szt.' : quantity]] : []}],
        customer_name:oneLine(r.customer) || oneLine(r.phone) || 'Klient ' + origin, customer_phone:oneLine(r.phone), customer_email:r.email.trim(),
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
  const csvCard = '<div class="card"><h4>Z pliku CSV</h4><div class="row"><button type="button"' + (ocr ? '' : ' class="primary"') + ' data-csv>Wybierz plik CSV</button><button type="button" data-template>Pobierz wzór</button></div>' +
    '<p class="meta">Pierwszy wiersz to nazwy kolumn, każdy następny to jedno zlecenie. Wzór otworzysz w Excelu, Numbers albo Arkuszach Google.</p>' +
    '<input type="file" id="impCsv" accept=".csv,.tsv,.txt,text/csv,text/comma-separated-values,text/tab-separated-values,text/plain" hidden></div>';
  const textarea = '<label class="f">Tekst zleceń<textarea id="impText" rows="5" placeholder="26.12_001 Jan Kowalski 500 100 200&#10;ulotki A5 1000 szt 180 zł&#10;odbiór 04.12 godz. 14"></textarea></label>' +
    '<p class="meta">Możesz wkleić komórki z arkusza razem z nagłówkiem albo zwykły tekst, np. skopiowany ze zdjęcia na telefonie. W zwykłym tekście każde zlecenie zacznij numerem albo oddziel pustą linią.</p>' +
    '<div class="row"><button type="button" data-read-text>Odczytaj tekst</button></div>';
  const photoCard = '<div class="card"><h4>Ze zdjęcia</h4>' + (ocr
    ? '<div class="row"><button type="button" class="primary" data-photo>Zrób albo wybierz zdjęcie</button></div><p class="meta">Prosto z góry, w dobrym świetle, najlepiej jedna kartka na zdjęcie. Zdjęcie trafia do usługi Claude (Anthropic) w celu odczytania.</p><input type="file" id="impFile" accept="image/*" multiple hidden>'
    : '<p class="meta">Czytanie zdjęć nie jest jeszcze włączone. Administrator dodaje klucz API w pliku wp-config.php (opis w instrukcji).</p>') + '</div>';
  box.innerHTML = '<div class="d-top"><b>Import zleceń</b><button type="button" data-close data-k="close">Zamknij</button></div>' +
  '<div class="d-body" id="impBody">' +
    (ocr ? photoCard + csvCard + '<details class="card"><summary>Albo wklej tekst</summary>' + textarea + '</details>'
         : csvCard + '<div class="card"><h4>Z wklejonego tekstu</h4>' + textarea + '</div>' + photoCard) +
    '<p class="imp-busy" id="impBusy" role="status" hidden></p>' +
    '<div id="impList"></div>' +
    '<div class="imp-foot" id="impFoot" hidden><label class="check"><input type="checkbox" data-all>Wszystkie</label><button type="button" class="primary" data-add></button><span class="meta">Sprawdź pola przed dodaniem, odczyt może się mylić.</span></div>' +
  '</div>';
  paint();
  $('[data-close]', box).focus();
}

box.addEventListener('click', e => {
  if (host.openId() !== 'import') return;
  const b = e.target.closest('button'); if (!b || b.disabled) return;
  if (b.hasAttribute('data-photo')) $('#impFile', box).click();
  else if (b.hasAttribute('data-csv')) $('#impCsv', box).click();
  else if (b.hasAttribute('data-template')) template();
  else if (b.hasAttribute('data-edit')){
    const card = b.closest('[data-row]'), r = rows.find(x => x.key === Number(card.dataset.row));
    if (!r) return;
    r.edit = !r.edit;
    const key = r.key;
    card.outerHTML = rowHtml(r);
    $('[data-row="' + key + '"] [data-edit]', box).focus({preventScroll:true});
  }
  else if (b.hasAttribute('data-read-text')) readText();
  else if (b.hasAttribute('data-add')) addPicked();
  else if (b.hasAttribute('data-zoom')) b.closest('.imp-photo').classList.toggle('big');
});
box.addEventListener('change', e => {
  if (host.openId() !== 'import') return;
  const el = e.target;
  if (el.id === 'impFile'){ const files = [...el.files].slice(0, 20); el.value = ''; if (files.length) readPhotos(files); return; }
  if (el.id === 'impCsv'){ const file = el.files[0]; el.value = ''; if (file) readCsv(file); return; }
  if (el.hasAttribute('data-all')){ rows.forEach(r => { if (!r.done) r.pick = el.checked && !conflict(r); }); paint(); return; }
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
  rows = []; photos = []; busy = ''; progress = ''; adding = false;
}

return {render, reset, open, adding:() => adding};
};
