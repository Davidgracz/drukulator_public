/* Druk24 Produkcja — tablica zleceń. Dane i uprawnienia pochodzą z api.php. */
(() => {
'use strict';

const API = 'api.php';
const STAGES = [['new','Do wzięcia'],['prep','Przygotowanie'],['print','Druk'],['finish','Wykończenie'],['ready','Gotowe']];
const STAGE_NAME = Object.assign(Object.fromEntries(STAGES), {done:'Wydane', cancelled:'Anulowane'});
const SHORT = {new:'Nowe', prep:'Przygot.', print:'Druk', finish:'Wykończ.', ready:'Gotowe'};
const NEXT_LABEL = {prep:'Do przygotowania', print:'Na druk', finish:'Na wykończenie', ready:'Gotowe'};
const HOLDS = ['','Czeka na pliki','Czeka na akceptację klienta','Czeka na materiał','Maszyna stoi'];
const PICKUPS = ['Odbiór osobisty','Dostawa na terenie Szczecina','Wysyłka kurierska (do ustalenia)'];
const SOURCES = ['Lada','Telefon','E-mail','Papier','Inne'];
const MIN = 60000, HOUR = 3600000;
const PROOF_STATUS = {draft:'Szkic', sent:'Czeka na klienta', approved:'Zaakceptowana', changes:'Klient prosi o poprawki'};
const PROOF_TAG = {draft:'Wizualka: szkic', sent:'Wizualka: czeka na klienta', approved:'Wizualka: klient OK', changes:'Wizualka: poprawki od klienta'};

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const oneLine = v => String(v ?? '').replace(/\s+/g, ' ').trim();

const store = {
  get(key, fallback){ try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch (e) { return fallback; } },
  set(key, value){ try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* tryb prywatny */ } }
};

const S = {me:null, csrf:'', staff:[], jobs:[], settings:{}, offset:0};
const badThumbs = new Set();   // pliki, z których serwer nie zrobił miniatury (to nie obraz albo za duży) — nie pytamy o nie przy każdym odświeżeniu
const ui = Object.assign({filter:'all', tab:'new', hideFilesBanner:false}, store.get('d24_board_ui', {}));
const saveUi = () => store.set('d24_board_ui', ui);

let query = '', openId = null, detail = null, view = null, dragging = false;
let pending = 0, version = 0, chain = Promise.resolve(), sessionOver = false;
let uploading = 0, uploadText = {}, newDirty = false, archiveQuery = '';
let pressing = false, paintLater = false, pressTimer = null;
let pickMode = false, pickKind = 'delete', archiveRows = [];
let openFolder = 0, renamingFolder = false, dissolveAsk = false;   // teczka otwarta na tablicy (filtr) i tryb zmiany jej nazwy
const picked = new Set(), archivePicked = new Set();
const box = $('#drawer');

const now = () => Date.now() + S.offset;
const byId = id => S.jobs.find(j => j.id === id);
const jobOf = id => (detail && detail.id === id ? detail : byId(id));

/* Nie przerysowujemy między naciśnięciem a puszczeniem przycisku — kliknięcie by przepadło. */
function released(){
  clearTimeout(pressTimer);
  if (!pressing) return;
  pressing = false;
  setTimeout(() => { if (paintLater){ paintLater = false; render(); paintDrawer(); } }, 0);
}
window.addEventListener('pointerdown', e => {
  if (e.target.closest('select, input')) return;   // natywne listy nie zawsze zgłaszają puszczenie
  pressing = true;
  clearTimeout(pressTimer); pressTimer = setTimeout(released, 4000);
}, true);
window.addEventListener('pointerup', released, true);
window.addEventListener('pointercancel', released, true);
window.addEventListener('blur', released);

/* ---------- połączenie z serwerem ---------- */
async function request(url, options){
  let res;
  try {
    res = await fetch(url, Object.assign({credentials:'same-origin', cache:'no-store'}, options));
  } catch (e) {
    $('#offline').hidden = false;
    throw Object.assign(new Error('Brak połączenia z serwerem. Zmiana nie została zapisana.'), {status:0});
  }
  $('#offline').hidden = true;
  let data = null;
  try { data = await res.json(); } catch (e) { /* np. strona błędu serwera */ }
  if (res.status === 401){ sessionOver = true; $('#session').hidden = false; }
  if (!res.ok || !data || !data.success){
    throw Object.assign(new Error((data && data.message) || 'Serwer odpowiedział błędem (' + res.status + ').'), {status:res.status, data});
  }
  return data;
}
const get = (action, params = {}) => request(API + '?' + new URLSearchParams(Object.assign({action}, params)));
async function renewCsrf(){ const data = await get('board'); S.csrf = data.csrf; }
async function post(action, body = {}){
  const send = () => request(API, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(Object.assign({}, body, {action, csrf:S.csrf}))});
  try { return await send(); }
  catch (e) {
    if (e.data && e.data.csrf_expired){ await renewCsrf(); return send(); }
    throw e;
  }
}

async function refresh(){
  const started = version;
  const data = await get('board');
  if (started !== version || pending || dragging) return;
  S.me = data.me; S.csrf = data.csrf; S.staff = data.staff; S.jobs = data.jobs; S.settings = data.settings;
  S.offset = data.server_time - Date.now();
  sessionOver = false; $('#session').hidden = true;
  render();
}
async function loadDetail(){
  const id = openId, started = version;
  if (!id || ['new','import','archive','settings'].includes(id)) return;
  const data = await get('job', {order_id:id});
  if (openId !== id || started !== version || pending) return;
  detail = data.job;
  paintDrawer();
}
async function sync(){
  try { await refresh(); await loadDetail(); }
  catch (e) { if (e.status === 404 && openId){ closeDrawer(true); toast(e.message); } }
}

/** Zapisy idą po kolei; po ostatnim pobieramy świeży stan. Zwraca odpowiedź albo null. */
function act(action, body, optimistic){
  version++; pending++;
  if (optimistic){ optimistic(); render(); }
  const run = chain.then(() => post(action, body));
  chain = run.catch(() => {});
  return run
    .catch(e => { toast(e.message, [], 9000); return null; })
    .then(async data => {
      pending--; version++;
      if (!pending) await sync();
      return data;
    });
}
function optimisticFor(id, mutate){
  return () => { const a = byId(id); if (a) mutate(a); if (detail && detail.id === id && detail !== a) mutate(detail); };
}

/* ---------- czas ---------- */
const pad = n => String(n).padStart(2, '0');
const hm = t => { const d = new Date(t); return d.getHours() + ':' + pad(d.getMinutes()); };
const dayDiff = t => { const a = new Date(now()); a.setHours(0,0,0,0); const b = new Date(t); b.setHours(0,0,0,0); return Math.round((b - a) / 86400000); };
function when(t){
  if (!t) return 'bez terminu';
  const d = dayDiff(t), x = new Date(t);
  const day = d === 0 ? 'dziś' : d === 1 ? 'jutro' : d === -1 ? 'wczoraj' : x.getDate() + '.' + pad(x.getMonth() + 1);
  return day + ' ' + hm(t);
}
function span(ms){
  const m = Math.max(0, Math.round(ms / MIN));
  if (m < 60) return m + ' min';
  if (m < 1440) return Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + pad(m % 60) + ' min' : '');
  const days = Math.floor(m / 1440);
  return days + (days === 1 ? ' dzień' : ' dni');
}
/* ---------- alarmy: progi zależą od nakładu (i ewentualnie produktu) ---------- */
const FALLBACK_RULE = {product:'', max_qty:0, yellow:120, orange:60, red:30};
const WAITING = ['new','prep','print','finish'];
const plain = v => String(v ?? '').toLowerCase().replace(/ł/g, 'l').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const firstNumber = v => { const m = String(v).match(/\d{1,3}(?:[ \u00a0]\d{3})+|\d+/); return m ? Number(m[0].replace(/\D/g, '')) : 0; };
function itemQty(item){
  const row = names => item.details.find(d => names.test(plain(d[0])) && firstNumber(d[1]));
  const named = row(/^(naklad|ilosc|liczba sztuk|liczba egz|liczba bloczkow)/);
  if (named) return firstNumber(named[1]);
  const text = [...(item.title + ' ' + item.description).matchAll(/(?:^|[^\p{L}\d])(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)\s*(?:szt|egz|kompl)/giu)];
  if (text.length) return firstNumber(text[text.length - 1][1]);
  const pages = row(/^liczba stron/);
  return pages ? firstNumber(pages[1]) : 0;
}
function itemRule(item, qty){
  const text = plain([item.title, item.description, ...item.details.map(d => d.join(' '))].join(' '));
  const fits = ((S.settings.alerts && S.settings.alerts.rules) || []).filter(r =>
    plain(r.product).split(/\s+/).filter(Boolean).every(w => text.includes(w)) && (!r.max_qty || !qty || qty <= r.max_qty));
  // najpierw reguła dla konkretnego produktu, potem najciaśniejszy próg nakładu
  fits.sort((a, b) => (!a.product - !b.product) || ((a.max_qty || Infinity) - (b.max_qty || Infinity)));
  return fits[0] || FALLBACK_RULE;
}
/* Przy kilku pozycjach liczy się najwcześniejsze ostrzeżenie. */
function limits(j){
  const items = j.items.length ? j.items : [{title:j.display_title, description:'', details:[]}];
  const out = {yellow:0, orange:0, red:0, qty:0};
  items.forEach(item => {
    const qty = itemQty(item), rule = itemRule(item, qty);
    ['yellow','orange','red'].forEach(k => { out[k] = Math.max(out[k], rule[k]); });
    out.qty = Math.max(out.qty, qty);
  });
  return out;
}
const pickupMs = () => ((S.settings.alerts && S.settings.alerts.pickup_minutes) || 15) * MIN;
function phase(j){
  if (!j.due || !WAITING.includes(j.stage)) return '';
  const left = j.due - now();
  if (left < -pickupMs()) return 'late';
  if (left <= 0) return 'pickup';
  const t = limits(j);
  return left <= t.red * MIN ? 'warn-red' : left <= t.orange * MIN ? 'warn-orange' : left <= t.yellow * MIN ? 'warn-yellow' : '';
}
function limitsNote(j){
  if (!WAITING.includes(j.stage)) return '';
  if (!j.due) return 'Ustaw godzinę odbioru, żeby alarmy działały.';
  const t = limits(j), len = m => span(m * MIN);
  return (t.qty ? 'Nakład ' + t.qty + ' szt.' : 'Nakład nieznany') + ': żółty ' + len(t.yellow) + ', pomarańczowy ' + len(t.orange) + ', czerwony ' + len(t.red) + ' przed odbiorem.';
}
function urgency(j){
  if (j.stage === 'cancelled') return {cls:'', big:'Anulowane', small:''};
  if (j.stage === 'ready' || j.stage === 'done') return {cls:'ready', big:j.stage === 'done' ? 'Wydane' : 'Gotowe', small:j.due ? 'termin ' + when(j.due) : ''};
  if (!j.due) return {cls:'', big:'—', small:'ustaw godzinę odbioru'};
  const diff = j.due - now(), cls = phase(j);
  if (cls === 'late') return {cls, big:span(-diff), small:'po terminie (' + when(j.due) + ')'};
  if (cls === 'pickup') return {cls, big:'Odbiór', small:'czas odbioru od ' + hm(j.due)};
  if (!cls && dayDiff(j.due) > 0 && diff > 6 * HOUR) return {cls, big:hm(j.due), small:when(j.due).replace(' ' + hm(j.due), '')};
  return {cls, big:span(diff), small:'do ' + (dayDiff(j.due) === 0 ? hm(j.due) : when(j.due))};
}
const worked = j => span((j.work_seconds * 1000) + (j.work_started ? now() - j.work_started : 0));
const toLocal = t => { if (!t) return ''; const d = new Date(t); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + 'T' + pad(d.getHours()) + ':' + pad(d.getMinutes()); };
function fromLocal(v){ const t = v ? new Date(v).getTime() : null; return t && new Date(t).getFullYear() >= 2000 ? t : null; }
const tomorrowAt = h => { const d = new Date(now()); d.setDate(d.getDate() + 1); d.setHours(h, 0, 0, 0); return d.getTime(); };

/* ---------- godziny otwarcia drukarni (Ustawienia tablicy): przyciski terminu nie wrzucają zleceń na dni wolne ani po zamknięciu ---------- */
const DAYS_PL = ['niedziela', 'poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota'];   // jak Date.getDay()
const DAYS_SHORT = ['Ndz', 'Pon', 'Wt', 'Śr', 'Czw', 'Pt', 'Sob'];
const hoursCfg = () => (S.settings && S.settings.hours) || null;
const dateKey = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
/** Godziny otwarcia w dniu podanego momentu: {start, end} w ms albo null, gdy zamknięte. Bez ustawień cały dzień jest otwarty. */
function openWindow(t){
  const day = new Date(t); day.setHours(0, 0, 0, 0);
  const cfg = hoursCfg();
  if (!cfg) return {start:day.getTime(), end:day.getTime() + 86400000};
  const rule = cfg.week[(day.getDay() + 6) % 7];
  if (!rule || !rule.open || cfg.closed.includes(dateKey(day))) return null;
  const at = text => { const x = new Date(day); x.setHours(+text.slice(0, 2), +text.slice(3, 5), 0, 0); return x.getTime(); };
  return {start:at(rule.from), end:at(rule.to)};
}
const inOpenHours = t => { const w = openWindow(t); return !!w && t >= w.start && t <= w.end; };
/** Najbliższy moment w godzinach otwarcia, nie wcześniejszy niż t. */
function nextOpen(t){
  for (let i = 0; i < 400; i++){
    const w = openWindow(t);
    if (w && t < w.end) return Math.max(t, w.start);
    const d = new Date(t); d.setDate(d.getDate() + 1); d.setHours(0, 0, 0, 0); t = d.getTime();
  }
  return t;
}
/** Dodaje czas pracy: godziny po zamknięciu i dni wolne się nie liczą (piątek 17:30 + 1 godz. = poniedziałek 8:30). */
function addOpenTime(t, ms){
  let at = nextOpen(t), left = ms;
  for (let i = 0; i < 400; i++){
    const w = openWindow(at); if (!w) break;
    if (left <= w.end - at) return at + left;
    left -= w.end - at; at = nextOpen(w.end);
  }
  return t + ms;
}
/** Następny dzień otwarty po dzisiejszym o danej godzinie (w godzinach otwarcia tego dnia). */
function nextDayAt(h){
  for (let i = 1; i < 400; i++){
    const d = new Date(now()); d.setDate(d.getDate() + i); d.setHours(h, 0, 0, 0);
    const w = openWindow(d.getTime());
    if (w) return Math.min(Math.max(d.getTime(), w.start), w.end);
  }
  return tomorrowAt(h);
}
function tomorrowLabel(){ const t = nextDayAt(10); return (dayDiff(t) === 1 ? 'Jutro' : DAYS_SHORT[new Date(t).getDay()]) + ' ' + hm(t); }
/** Podpowiedź przy ręcznie wpisanym terminie poza godzinami otwarcia (nic nie blokuje). */
function hoursNote(t){
  const cfg = hoursCfg();
  if (!t || !cfg || inOpenHours(t)) return '';
  const w = openWindow(t), d = new Date(t);
  if (!w) return 'Drukarnia jest wtedy zamknięta (' + (cfg.closed.includes(dateKey(d)) ? 'dzień wolny' : DAYS_PL[d.getDay()]) + ').';
  return 'Poza godzinami otwarcia (' + hm(w.start) + '–' + hm(w.end) + ').';
}
const amount = v => Number(v || 0).toFixed(2).replace('.', ',');
const money = v => Number(v || 0).toLocaleString('pl-PL', {minimumFractionDigits:2, maximumFractionDigits:2}) + ' zł';
const parseMoney = v => { const n = Number(String(v).replace(/\s|zł/g, '').replace(',', '.')); return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) / 100 : null; };
const fileSize = n => n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toLocaleString('pl-PL', {maximumFractionDigits:1}) + ' MB';

/* ---------- powiadomienia ---------- */
function toast(text, actions = [], ms = 7000){
  const el = document.createElement('div'); el.className = 'toast';
  el.innerHTML = '<span>' + esc(text) + '</span><span class="row"></span>';
  actions.forEach(([label, fn]) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.onclick = () => { el.remove(); fn(); }; el.lastChild.appendChild(b); });
  $('#toasts').appendChild(el);
  while ($('#toasts').children.length > 3) $('#toasts').firstChild.remove();
  setTimeout(() => el.remove(), ms);
}

/* ---------- działania na zleceniu ---------- */
const canMove = j => !!j && (j.can_edit || (j.assignee_id === null && j.can_take));
const label = j => (j.number ? j.number + ' ' : '') + (j.display_title.length > 40 ? j.display_title.slice(0, 38) + '…' : j.display_title);
const columnOf = (stage, except) => S.jobs.filter(x => x.stage === stage && x.id !== except).sort((a, b) => a.pos - b.pos);

async function undo(id, logId){
  const data = await act('undo', {order_id:id, log_id:logId});
  if (data) toast('Cofnięte.');
}
const undoAction = (id, data) => data && data.log_id ? [['Cofnij', () => undo(id, data.log_id)]] : [];

async function move(id, stage, beforeId = null){
  const j = jobOf(id); if (!j) return;
  if (!canMove(j)) return toast(j.assignee_name ? 'To zlecenie prowadzi ' + j.assignee_name + '. Przejmij je, żeby przesuwać.' : 'Nie masz uprawnień do tego zlecenia.');
  if (j.stage === stage){
    const column = columnOf(stage);
    const index = column.findIndex(x => x.id === id);
    if (index < 0 || (column[index + 1] ? column[index + 1].id : null) === beforeId) return;
  }
  const list = columnOf(stage, id);
  const i = beforeId ? list.findIndex(x => x.id === beforeId) : -1;
  const pos = i === -1 ? (list.length ? list[list.length - 1].pos + 1 : j.pos) : i === 0 ? list[0].pos - 1 : (list[i - 1].pos + list[i].pos) / 2;
  const takes = j.assignee_id === null && ['prep','print','finish'].includes(stage);
  const data = await act('move', {order_id:id, stage, before_id:beforeId || ''}, optimisticFor(id, x => {
    x.stage = stage; x.pos = pos;
    if (takes){ x.assignee_id = S.me.id; x.assignee_name = S.me.name; x.mine = true; x.can_edit = true; x.can_take = false; }
  }));
  if (!data) return;
  toast(label(j) + ': ' + data.message, undoAction(id, data));
  if (data.ask_mail){
    toast('Powiadomić klienta, że „' + label(j) + '” jest gotowe?', [['Wyślij maila', () => notifyReady(id)], ['Nie teraz', () => {}]], 30000);
  }
}
async function notifyReady(id){ const data = await act('notify_ready', {order_id:id}); if (data) toast(data.message); }

async function update(id, field, value, expect, mutate){
  const data = await act('update', {order_id:id, field, value, expect}, mutate ? optimisticFor(id, mutate) : null);
  return data;
}
async function setDue(id, t){
  const j = jobOf(id); if (!j || !j.can_edit || j.due === t) return;
  const old = j.due;
  const data = await update(id, 'due', t, old, x => { x.due = t; });
  if (data) toast(label(j) + ': termin ' + when(t), undoAction(id, data));
}
async function take(id){
  const j = jobOf(id); if (!j) return;
  const data = await act('take', {order_id:id}, optimisticFor(id, x => { x.assignee_id = S.me.id; x.assignee_name = S.me.name; x.mine = true; x.can_edit = true; x.can_take = false; }));
  if (data) toast(label(j) + ': zlecenie jest Twoje.', undoAction(id, data));
}

/* ---------- tablica ---------- */
function visible(){
  const q = query.trim().toLowerCase();
  return S.jobs
    .filter(j => ui.filter === 'mine' ? j.mine : ui.filter === 'free' ? j.assignee_id === null : true)
    .filter(j => !openFolder || j.folder === openFolder)
    .filter(j => !q || [j.number, j.id, j.display_title, j.customer_name, j.customer_phone, j.customer_email, j.assignee_name, j.folder_name].join(' ').toLowerCase().includes(q));
}
function detailValue(j, name){
  const item = j.items[0];
  const row = item && item.details.find(d => d[0] === name);
  return row ? row[1] : '';
}
function thumbHtml(id, cls){
  return id && !badThumbs.has(Number(id)) ? '<img class="' + cls + '" src="thumb.php?id=' + Number(id) + '" data-thumb="' + Number(id) + '" alt="" loading="lazy" draggable="false">' : '';
}
// 0.26.53: klient zamówił „plik doślę później” (send-order.php dopisuje tę linię do uwag). Znacznik gaśnie, gdy przy zleceniu są już pliki.
const FILE_LATER_NOTE = /^Plik: klient dośle plik później/m;
function waitsForFile(j){
  return FILE_LATER_NOTE.test(j.customer_notes || '') && !j.files_count && !j.file_path && j.stage !== 'done' && j.stage !== 'cancelled';
}
function ticket(j){
  const u = urgency(j);
  const index = STAGES.findIndex(s => s[0] === j.stage);
  const next = index > -1 && index < STAGES.length - 1 ? STAGES[index + 1][0] : null;
  const qty = j.items.length ? itemQty(j.items[0]) : 0;
  const meta = [j.customer_name, detailValue(j, 'Nakład') || (qty ? qty + ' szt.' : ''), detailValue(j, 'Format')].filter(Boolean).map(esc).join(', ');
  const tags = [
    j.priority === 'urgent' ? '<span class="tag">Pilne</span>' : '',
    j.priority === 'high' ? '<span class="tag">Wysoki priorytet</span>' : '',
    j.status === 'received' ? '<span class="tag confirm">Do potwierdzenia z klientem</span>' : '',
    j.hold ? '<span class="tag hold">' + esc(j.hold) + '</span>' : '',
    j.work_started ? '<span class="tag run">Licznik czasu działa</span>' : '',
    j.files_count ? '<span class="tag">Pliki: ' + j.files_count + '</span>' : '',
    waitsForFile(j) ? '<span class="tag file-wait">Czeka na plik</span>' : '',
    j.folder ? '<button type="button" class="tag folder" data-act="folder" aria-label="Pokaż teczkę ' + esc(j.folder_name) + '">' + FOLDER_ICON + esc(j.folder_name) + '</button>' : '',
    j.proof ? '<span class="tag proof ' + esc(j.proof.status) + '">' + esc(PROOF_TAG[j.proof.status] || 'Wizualka') + (j.proof.count > 1 ? ' (' + j.proof.count + ')' : '') + '</span>' : ''
  ].join('');
  const person = j.assignee_id !== null
    ? '<span class="person"><span class="dot ' + (j.mine ? 'me' : '') + '">' + esc((j.assignee_name || '?')[0].toUpperCase()) + '</span>' + esc(j.assignee_name) + '</span>'
    : j.can_take ? '<button data-act="take">Biorę to</button>' : '<span class="meta">Nikt</span>';
  const action = !canMove(j) ? '' : next ? '<button data-act="next" aria-label="Przesuń do etapu ' + esc(STAGE_NAME[next]) + '">' + NEXT_LABEL[next] + '</button>' : '<button data-act="done">Wydane</button>';
  const chosen = pickMode && picked.has(j.id);
  return '<article class="ticket ' + u.cls + (canMove(j) ? '' : ' fixed') + (pickMode ? ' selectable' : '') + (chosen ? ' picked' : '') + (j.folder ? ' in-folder' : '') + '" data-id="' + esc(j.id) + '"' + (j.folder ? ' data-folder-id="' + j.folder + '" style="--fh:' + folderHue(j.folder) + '"' : '') + '>' +
    (pickMode ? '<input type="checkbox" class="pick" aria-label="Zaznacz zlecenie ' + esc(j.number || j.display_title) + '"' + (chosen ? ' checked' : '') + '>' : '') +
    '<div class="clock"><b>' + esc(u.big) + '</b><small>' + esc(u.small) + '</small></div>' +
    '<div class="body"><div class="top"><div class="txt"><button class="name" data-act="open">' + (j.number ? '<span class="no">' + esc(j.number) + '</span> ' : '') + esc(j.display_title) + '</button>' +
    '<div class="meta">' + meta + '</div></div>' + thumbHtml(j.cover_id, 'cover') + '</div>' + (tags ? '<div class="flags">' + tags + '</div>' : '') +
    '<div class="foot">' + person + action + '</div></div></article>';
}
/* ---------- teczki: zlecenia połączone w grupę (0.26.51) ---------- */
const FOLDER_ICON = '<svg class="ficon" viewBox="0 0 20 16" width="15" height="12" aria-hidden="true" focusable="false"><path d="M1 2.5A1.5 1.5 0 0 1 2.5 1H7l2 2h8.5A1.5 1.5 0 0 1 19 4.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 1 13.5z" fill="currentColor"/></svg>';
const folderHue = id => (Number(id) * 67) % 360;
const orderWord = n => n === 1 ? 'zlecenie' : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14)) ? 'zlecenia' : 'zleceń';
function folders(){
  const map = new Map();
  S.jobs.forEach(j => {
    if (!j.folder) return;
    if (!map.has(j.folder)) map.set(j.folder, {id:j.folder, name:j.folder_name, jobs:[]});
    map.get(j.folder).jobs.push(j);
  });
  return [...map.values()].sort((a, b) => a.name.localeCompare(b.name, 'pl'));
}
function setFolder(id){
  openFolder = openFolder === id ? 0 : id;
  renamingFolder = dissolveAsk = false;
  render();
}
function folderBar(f){
  const total = f.jobs.reduce((sum, j) => sum + (Number(j.total) || 0), 0);
  const stages = STAGES.map(([id, name]) => [name, f.jobs.filter(j => j.stage === id).length]).filter(x => x[1]).map(x => x[0] + ' ' + x[1]).join(', ');
  const title = renamingFolder
    ? '<form class="fo-rename" data-fo-form><input type="text" maxlength="60" value="' + esc(f.name) + '" aria-label="Nowa nazwa teczki" data-fo-name><button type="submit" class="primary">Zapisz</button><button type="button" data-fo-cancel>Anuluj</button></form>'
    : '<strong class="fo-name">' + FOLDER_ICON + esc(f.name) + '</strong>';
  const can = S.me.can_act;
  return '<div class="fo-open" style="--fh:' + folderHue(f.id) + '" data-folder-open-bar="' + f.id + '"><div class="fo-head">' + title +
    '<span class="meta">' + f.jobs.length + ' ' + orderWord(f.jobs.length) + ' na tablicy' + (stages ? ' (' + esc(stages) + ')' : '') + ', razem ' + money(total) + '</span></div>' +
    '<div class="fo-actions">' + (can && !renamingFolder ? '<button type="button" data-fo-rename>Zmień nazwę</button>' : '') +
    (can ? '<label class="fo-move">Przesuń wszystkie na etap <select data-fo-stage aria-label="Etap dla całej teczki"><option value="">wybierz…</option>' + STAGES.map(([id, name]) => '<option value="' + id + '">' + esc(name) + '</option>').join('') + '<option value="done">Wydane</option></select></label>' +
      '<button type="button" data-fo-move disabled>Przesuń</button><button type="button" class="danger" data-fo-dissolve>' + (dissolveAsk ? 'Na pewno rozwiązać? Zlecenia zostają.' : 'Rozwiąż teczkę') + '</button>' : '') +
    '<button type="button" data-fo-close>Zamknij teczkę</button></div></div>';
}
function renderFolders(){
  const el = $('#folders');
  if (!el || !S.me) return;
  const list = folders();
  if (openFolder && !list.some(f => f.id === openFolder)){ openFolder = 0; renamingFolder = false; }
  const can = S.me.can_act;
  el.hidden = !list.length && !can;
  $('#folderBtn') && ($('#folderBtn').setAttribute('aria-pressed', String(pickMode && pickKind === 'folder')));
  const active = document.activeElement;
  if (active && el.contains(active) && /^(INPUT|SELECT)$/.test(active.tagName)) return;   // ktoś właśnie pisze albo wybiera: nie przerysowujemy
  const chips = list.map(f => '<button type="button" class="fchip" data-folder="' + f.id + '" style="--fh:' + folderHue(f.id) + '" aria-pressed="' + (openFolder === f.id) + '">' + FOLDER_ICON + '<span>' + esc(f.name) + '</span><b>' + f.jobs.length + '</b></button>').join('');
  const hint = list.length ? '' : '<span class="meta">Teczka łączy zlecenia jednego klienta albo jednej sprawy. Zlecenia zostają osobne i dalej idą po etapach.</span>';
  const current = list.find(f => f.id === openFolder);
  el.innerHTML = '<div class="f-row"><span class="f-label">Teczki</span>' + chips + hint +
    (can ? '<button type="button" class="plain" id="folderBtn" aria-pressed="' + (pickMode && pickKind === 'folder') + '">+ Połącz zlecenia w teczkę</button>' : '') + '</div>' + (current ? folderBar(current) : '');
  if (renamingFolder){ const input = $('[data-fo-name]', el); if (input){ input.focus(); input.select(); } }
}
function renderBoard(){
  const rows = visible();
  const board = $('#board');
  const left = board.scrollLeft;
  board.innerHTML = STAGES.map(([id, name]) => {
    const list = rows.filter(j => j.stage === id).sort((a, b) => a.pos - b.pos);
    const empty = query || ui.filter !== 'all' ? 'Nic nie pasuje do filtra.' : 'Pusto. Przeciągnij tu zlecenie.';
    return '<section class="lane ' + (ui.tab === id ? 'shown' : '') + '" data-stage="' + id + '" aria-label="' + name + '"><h3>' + name + '<span>' + list.length + '</span></h3><div class="stack">' + (list.map(ticket).join('') || '<div class="empty">' + empty + '</div>') + '</div></section>';
  }).join('');
  board.scrollLeft = left;
  $('#tabs').innerHTML = STAGES.map(([id, name]) => '<button data-stage="' + id + '" aria-pressed="' + (ui.tab === id) + '" aria-label="' + name + '"><b>' + rows.filter(j => j.stage === id).length + '</b>' + SHORT[id] + '</button>').join('');
}
function renderAxis(){
  const t0 = now();
  const at = h => { const d = new Date(t0); d.setHours(h, 0, 0, 0); return d.getTime(); };
  const floorH = t => { const d = new Date(t); d.setMinutes(0, 0, 0); return d.getTime(); };
  const start = floorH(Math.min(at(8), t0 - 2 * HOUR));
  const end = floorH(Math.max(at(18), t0 + 6 * HOUR)) + HOUR;
  const el = $('#axis'), scroller = $('#axisScroll');
  const width = Math.max(900, scroller.clientWidth);
  const lead = 8, tail = 150, flagW = 140;
  const x = t => (t - start) / (end - start) * (width - tail - lead) + lead;
  // Na osi: dzisiejsze, zaległe i najbliższe 24 godziny — reszta czeka na tablicy.
  const rows = visible().filter(j => j.due && (dayDiff(j.due) <= 0 || j.due - t0 < 24 * HOUR));
  const lanes = [];
  const placed = rows.slice().sort((a, b) => a.due - b.due).map(j => {
    const later = j.due > end, earlier = j.due < start;
    let left = later ? width - tail + 4 : earlier ? 2 : x(j.due);
    left = Math.min(left, width - flagW - 4);
    let lane = 0; while (lanes[lane] !== undefined && lanes[lane] > left - 3) lane++;
    lanes[lane] = left + flagW;
    return {j, left, lane, later};
  });
  const height = 26 + Math.max(3, lanes.length) * 32 + 20;
  let html = '';
  for (let t = start; t <= end; t += HOUR) html += '<div class="hour" style="left:' + x(t) + 'px">' + new Date(t).getHours() + ':00</div>';
  html += '<div class="zone" style="left:' + (width - tail) + 'px;width:' + tail + 'px">Później</div>';
  html += '<div class="now" style="left:' + x(t0) + 'px"><span>teraz ' + hm(t0) + '</span></div>';
  placed.forEach(p => {
    const u = urgency(p.j), text = p.later || dayDiff(p.j.due) !== 0 ? when(p.j.due) : hm(p.j.due);
    const name = (p.j.number ? p.j.number + ' ' : '') + p.j.display_title;
    html += '<div class="flag ' + u.cls + (p.j.can_edit ? '' : ' fixed') + '" tabindex="0" role="button" data-id="' + esc(p.j.id) + '" style="left:' + p.left + 'px;top:' + (24 + p.lane * 32) + 'px;width:' + flagW + 'px" aria-label="' + esc(name) + ', termin ' + when(p.j.due) + (p.j.can_edit ? '. Strzałki zmieniają godzinę, Enter otwiera.' : '') + '" title="' + esc(name + ', ' + when(p.j.due)) + '"><b>' + text + '</b><span>' + esc(name) + '</span></div>';
  });
  const left = scroller.scrollLeft;
  el.style.width = width + 'px'; el.style.height = height + 'px'; el.innerHTML = html;
  scroller.scrollLeft = left;
  view = {start, end, width, lead, tail};
}
function renderTally(){
  const open = S.jobs.filter(j => j.stage !== 'ready');
  const phases = open.map(phase);
  const free = open.filter(j => j.assignee_id === null).length;
  const undated = open.filter(j => !j.due).length;
  $('#tally').innerHTML = [['late','Po terminie'],['pickup','Czas odbioru'],['warn-red','Czerwone'],['warn-orange','Pomarańczowe'],['warn-yellow','Żółte']].map(([id, name]) => {
    const n = phases.filter(p => p === id).length;
    return n ? '<span><i class="sw ' + id + '"></i>' + name + ' <b>' + n + '</b></span>' : '';
  }).join('') + (undated ? '<span>Bez godziny odbioru <b>' + undated + '</b></span>' : '') + '<span>Bez osoby <b>' + free + '</b></span>';
  $('#dayTitle').textContent = 'Dziś, ' + new Date(now()).toLocaleDateString('pl-PL', {weekday:'long', day:'numeric', month:'long'});
}
function renderBanner(){
  const el = $('#filesBanner');
  const show = S.me && S.me.is_admin && !S.settings.keep_files && !ui.hideFilesBanner;
  el.hidden = !show;
  if (!show) return;
  el.innerHTML = S.settings.files_ok
    ? '<span>Pliki dołączone przez klientów idą dziś tylko mailem. Mogą też zostawać przy zleceniu.</span><button data-keep>Włącz zachowywanie plików</button><button class="plain" data-hide>Nie teraz</button>'
    : '<span>' + esc(S.settings.files_error) + '</span><button class="plain" data-hide>Ukryj</button>';
}
function render(){
  if (!S.me) return;
  renderAlarms();
  $('#meName').textContent = S.me.name;
  $('#newBtn').hidden = $('#importBtn').hidden = !S.me.can_act;
  $('#settingsBtn').hidden = !(S.me.is_admin || S.me.can_all);
  $('#selectBtn').hidden = !S.me.can_all;
  if (pickMode && !(pickKind === 'folder' ? S.me.can_act : S.me.can_all)) setPickMode(false);
  if (pickMode){ let gone = false; picked.forEach(id => { if (!byId(id)){ picked.delete(id); gone = true; } }); if (gone) pickBar(); }
  $$('#filter button').forEach(b => b.setAttribute('aria-pressed', b.dataset.f === ui.filter));
  if (dragging) return;
  if (pressing){ paintLater = true; return; }
  const f = document.activeElement;
  let again = '';
  if (f && f.closest && f.closest('#axis') && f.dataset.id) again = '.flag[data-id="' + f.dataset.id + '"]';
  else if (f && f.closest && f.closest('.ticket') && f.dataset.act) again = '.ticket[data-id="' + f.closest('.ticket').dataset.id + '"] [data-act="' + f.dataset.act + '"]';
  renderBanner(); renderTally(); renderFolders(); renderAxis(); renderBoard();
  if (pickMode && pickKind === 'folder') foldBar();
  if (again){ const el = $(again); if (el) el.focus({preventScroll:true}); }
}

/* ---------- pozycje zlecenia (wspólne dla karty i formularza) ---------- */
function detailRow(name = '', value = '', off = ''){
  return '<div class="detail-row"><input data-dl value="' + esc(name) + '" placeholder="Cecha" aria-label="Cecha"' + off + '><input data-dv value="' + esc(value) + '" placeholder="Wartość" aria-label="Wartość"' + off + '><button type="button" data-detail-remove aria-label="Usuń cechę"' + off + '>×</button></div>';
}
function itemHtml(item, off = '', pick = false){
  const qi = item.details.findIndex(d => d[0] === 'Nakład');
  const found = qi < 0 ? itemQty(item) : 0;
  return '<fieldset class="item" data-qi="' + qi + '">' + (pick && window.D24Pick ? D24Pick.boxHtml() : '') + '<div class="line"><label class="f">Produkt<input data-it="title" maxlength="190" value="' + esc(item.title) + '" placeholder="np. Ulotki A5"' + off + '></label>' +
    '<label class="f">Nakład<input data-it="qty" inputmode="numeric" maxlength="60" value="' + esc(qi < 0 ? '' : item.details[qi][1]) + '" placeholder="' + (found || 'szt.') + '"' + off + '></label>' +
    '<label class="f">Cena zł<input data-it="price" inputmode="decimal" value="' + (item.price ? amount(item.price) : '') + '"' + off + '></label></div>' +
    '<label class="f">Opis<textarea data-it="description" maxlength="2000"' + off + '>' + esc(item.description) + '</textarea></label>' +
    '<div data-details>' + item.details.filter((d, i) => i !== qi).map(d => detailRow(d[0], d[1], off)).join('') + '</div>' +
    (off ? '' : '<div class="row"><button type="button" class="small" data-detail-add>+ cecha</button><button type="button" class="plain" data-item-remove>Usuń pozycję</button></div>') +
    '</fieldset>';
}
const emptyItem = () => ({title:'', description:'', price:0, details:[['Nakład',''],['Format',''],['Materiał',''],['Wykończenie','']]});
/** Wpisuje do pozycji wynik wyboru z cennika (nazwa, nakład, cena, opis, cechy). Dalej wszystko można poprawić ręcznie. */
function fillItem(el, r){
  $('[data-it="title"]', el).value = r.title;
  $('[data-it="qty"]', el).value = r.qty || '';
  $('[data-it="description"]', el).value = r.description;
  el.dataset.qi = '0';
  $('[data-details]', el).innerHTML = r.details.filter(d => d[0] !== 'Nakład' && d[1] !== '').map(d => detailRow(d[0], d[1])).join('');
  const price = $('[data-it="price"]', el);
  price.value = r.price ? amount(r.price) : '';
  price.dataset.auto = price.value;
  price.dispatchEvent(new Event('input', {bubbles:true}));
}
/** Wybór z cennika nie ma ceny (zły wymiar, za duży nakład): znika tylko cena wpisana przez cennik, ręczna zostaje. */
function clearAutoPrice(el){
  const price = $('[data-it="price"]', el);
  if (price.dataset.auto === undefined || price.value !== price.dataset.auto) return;
  price.value = ''; delete price.dataset.auto;
  price.dispatchEvent(new Event('input', {bubbles:true}));
}
/** Zbiera pozycje z formularza; puste wiersze pomija. Zwraca null, gdy któraś cena jest błędna. */
function collectItems(root){
  const items = [];
  for (const el of $$('.item', root)){
    const title = oneLine($('[data-it="title"]', el).value);
    const description = $('[data-it="description"]', el).value.replace(/\r\n/g, '\n').trim();
    const rawPrice = $('[data-it="price"]', el).value.trim();
    const price = rawPrice === '' ? 0 : parseMoney(rawPrice);
    if (price === null) return null;
    const details = $$('.detail-row', el).map(r => [oneLine($('[data-dl]', r).value), oneLine($('[data-dv]', r).value)]).filter(d => d[1] !== '');
    let qty = oneLine($('[data-it="qty"]', el).value);
    if (/^\d+$/.test(qty)) qty += ' szt.';
    if (qty) details.splice(Math.max(0, Math.min(Number(el.dataset.qi), details.length)), 0, ['Nakład', qty]);
    if (!title && !description && !price && !details.length) continue;
    items.push({title:title || 'Produkt', description, price, details});
  }
  return items;
}

/* ---------- karta zlecenia ---------- */
const off = allowed => allowed ? '' : ' disabled';
const fieldValue = (j, field) => field === 'urgent' ? j.priority === 'urgent' : j[field];
const orig = (j, field) => ' data-field="' + field + '" data-k="' + field + '" data-orig="' + esc(JSON.stringify(fieldValue(j, field))) + '"';
function input(j, field, text, extra = ''){
  return '<label class="f">' + text + '<input' + orig(j, field) + ' value="' + esc(j[field]) + '"' + off(j.can_edit) + extra + '></label>';
}
function options(list, current){
  return list.map(([value, text]) => '<option value="' + esc(value) + '"' + (String(value) === String(current ?? '') ? ' selected' : '') + '>' + esc(text) + '</option>').join('');
}
function staffOptions(j){
  const list = [['', 'Nikt'], ...S.staff.map(s => [s.id, s.name])];
  const known = j.assignee_id === null || S.staff.some(s => s.id === j.assignee_id && (s.id !== 0 || s.name === j.assignee_name));
  if (!known) return options(list.filter(o => o[0] !== j.assignee_id), '__') + '<option value="' + j.assignee_id + '" selected>' + esc(j.assignee_name || 'Nieaktywny pracownik') + '</option>';
  return options(list, j.assignee_id ?? '');
}
function zoneClock(j){ const u = urgency(j), note = limitsNote(j); return '<div class="' + u.cls + '"><div class="clock"><b>' + esc(u.big) + '</b><small>' + esc(u.small) + '</small></div></div>' + (note ? '<p class="limits">' + esc(note) + '</p>' : ''); }
function zoneFirstDue(j){ return j.first_due && j.first_due !== j.due ? 'Pierwotny termin: ' + when(j.first_due) : ''; }
function zoneStages(j){ return STAGES.map(([id, n]) => '<button type="button" data-to="' + id + '" data-k="to-' + id + '" aria-pressed="' + (j.stage === id) + '"' + off(canMove(j)) + '>' + n + '</button>').join(''); }
function coverBar(j){
  if (!(j.files || []).some(f => f.image)) return '';
  const note = j.cover === 'none' ? 'Miniatura na tablicy: wyłączona.' : j.cover && j.cover_id === Number(j.cover) ? 'Miniatura na tablicy: wybrany plik.' : 'Miniatura na tablicy: pierwszy obraz z plików.';
  const can = j.can_add_files;
  return '<div class="row coverbar"><span class="meta">' + note + '</span>' +
    (can && j.cover !== '' ? '<button type="button" class="small" data-cover="auto" data-k="cv-auto">Automatycznie</button>' : '') +
    (can && j.cover !== 'none' ? '<button type="button" class="small" data-cover="none" data-k="cv-none">Bez miniatury</button>' : '') + '</div>';
}
function zoneFiles(j){
  const list = (j.files || []).map(f => {
    const current = j.cover_id === f.id;
    return '<li><div class="fl">' + (f.image ? thumbHtml(f.id, 'fthumb') : '') + '<div><a href="file.php?id=' + f.id + '">' + esc(f.name) + '</a><small>' + fileSize(f.size) + ', ' + (f.source === 'klient' ? 'od klienta' : 'dodał(a) ' + esc(f.added_by)) + (current ? ', <b>miniatura na tablicy</b>' : '') + '</small></div></div>' +
      '<div class="fact">' + (f.image && !current && j.can_add_files ? '<button type="button" class="small" data-cover="' + f.id + '" data-k="cv-' + f.id + '">Na tablicę</button>' : '') +
      (j.can_edit ? '<button type="button" class="small" data-file-remove="' + f.id + '" data-k="rm-' + f.id + '">Usuń</button>' : '') + '</div></li>';
  }).join('');
  return coverBar(j) + (list ? '<ul class="files">' + list + '</ul>' : '<p class="meta">Nie ma jeszcze plików.</p>') + (uploadText[j.id] ? '<p class="meta"><b>' + esc(uploadText[j.id]) + '</b></p>' : '');
}
function zoneProofs(j){
  const id = encodeURIComponent(j.id);
  const list = (j.proofs || []).map(p => '<li><div><a href="../wizualki/?id=' + p.id + '">' + esc(p.title) + '</a>' +
    '<small><span class="pill proof ' + esc(p.status) + '">' + esc(PROOF_STATUS[p.status] || p.status) + '</span> wersja ' + p.version + (p.unseen ? ', nowa odpowiedź klienta' : '') + ', ' + when(Date.parse(p.updated_at)) + '</small></div></li>').join('');
  return '<h4>Wizualizacje dla klienta</h4>' + (list ? '<ul class="files">' + list + '</ul>' : '<p class="meta">Nie ma jeszcze wizualizacji tego zlecenia.</p>') +
    '<div class="row"><a class="button" href="../wizualki/?order=' + id + '&new=tshirt">Nowa wizualizacja koszulek</a><a class="button" href="../wizualki/?order=' + id + '&new=image">Wgraj gotowy obraz</a></div>';
}
function zoneHistory(j){
  return '<div class="row" style="justify-content:space-between"><h4 style="margin:0">Historia</h4>' + (j.undo_id ? '<button type="button" data-undo="' + j.undo_id + '" data-k="undo">Cofnij ostatnią zmianę</button>' : '') + '</div>' +
    '<ul class="log" style="margin-top:10px">' + ((j.log || []).map(e => '<li><time>' + when(e.at) + '</time><b>' + esc(e.who) + '</b>: ' + esc(e.text) + '</li>').join('') || '<li class="meta">Brak zmian z tablicy.</li>') + '</ul>';
}
function zoneEnd(j){
  const closed = j.stage === 'done' || j.stage === 'cancelled';
  let html = '';
  if (j.can_edit && j.stage === 'ready' && j.customer_email) html += j.mailed ? '<span class="meta">Klient powiadomiony mailem.</span>' : '<button type="button" data-notify data-k="notify">Wyślij maila „gotowe”</button>';
  if (closed) html += canMove(j) ? '<button type="button" data-to="new" data-k="restore">Przywróć na tablicę</button>' : '';
  else {
    if (canMove(j)) html += '<button type="button" class="primary" data-to="done" data-k="done">Wydane klientowi</button>';
    if (j.can_edit) html += '<button type="button" class="danger" data-cancel data-k="cancel">Anuluj zlecenie</button>';
  }
  // 0.26.42: trwałe usunięcie (np. zlecenie próbne) — tylko administrator i pełny dostęp; znika też ze statystyk.
  if (S.me.can_all) html += '<button type="button" class="danger" data-purge data-k="purge">Usuń zlecenie…</button><span class="meta">Usunięcie jest na stałe: zlecenie, pliki i historia znikają, a zamówienie jest odejmowane ze statystyk.</span>';
  return html;
}
function zoneNotice(j){
  let html = '';
  if (!j.can_edit){
    const who = j.assignee_id !== null ? 'To zlecenie prowadzi ' + esc(j.assignee_name) + '.' : 'To zlecenie nie ma jeszcze osoby.';
    html += '<div class="notice"><span>' + who + (j.can_take ? ' Weź je, żeby zmieniać dane.' : ' Możesz je tylko oglądać.') + '</span>' + (j.can_take ? '<button type="button" class="primary" data-take data-k="take-top">' + (j.assignee_id === null ? 'Biorę to' : 'Przejmuję') + '</button>' : '') + '</div>';
  }
  if (j.status === 'received' && (j.can_edit || j.can_take)) html += '<div class="notice"><span>Zamówienie ze sklepu online czeka na potwierdzenie z klientem.</span><button type="button" data-confirm data-k="confirm">Potwierdzone</button></div>';
  return html;
}
function zoneFolder(j){
  const can = S.me.can_act;
  if (j.folder){
    const f = folders().find(x => x.id === j.folder);
    const n = f ? f.jobs.length : 1;
    return '<h4>Teczka</h4><p class="meta"><span class="fchip static" style="--fh:' + folderHue(j.folder) + '">' + FOLDER_ICON + '<span>' + esc(j.folder_name) + '</span></span> ' + n + ' ' + orderWord(n) + ' w tej teczce.</p>' +
      '<div class="row"><button type="button" data-folder-show="' + j.folder + '" data-k="folder-show">Pokaż teczkę na tablicy</button>' + (can ? '<button type="button" data-folder-leave data-k="folder-leave">Wyjmij z teczki</button>' : '') + '</div>';
  }
  if (!can) return '<h4>Teczka</h4><p class="meta">To zlecenie nie jest w żadnej teczce.</p>';
  const list = folders();
  return '<h4>Teczka</h4><p class="meta">Połącz to zlecenie z innymi, np. tego samego klienta. Zlecenia zostają osobne.</p>' +
    (list.length ? '<div class="row"><select data-folder-pick aria-label="Dodaj do istniejącej teczki"><option value="">Dodaj do teczki…</option>' + list.map(f => '<option value="' + f.id + '">' + esc(f.name) + ' (' + f.jobs.length + ')</option>').join('') + '</select><button type="button" data-folder-add data-k="folder-add">Dodaj</button></div>' : '') +
    '<div class="row"><input type="text" data-folder-new maxlength="60" value="' + esc(j.customer_name) + '" placeholder="Nazwa nowej teczki" aria-label="Nazwa nowej teczki"><button type="button" data-folder-create data-k="folder-create">Nowa teczka</button></div>';
}
function blurFolderZone(){   // patchDrawer() nie rusza pola, w którym ktoś jest — przed zmianą oddajemy fokus
  const a = document.activeElement;
  if (a && a.closest && a.closest('#zFolder')) a.blur();
}
function jobHtml(j){
  const closed = j.stage === 'done' || j.stage === 'cancelled';
  const edit = off(j.can_edit);
  const pickups = PICKUPS.includes(j.pickup) ? PICKUPS : [j.pickup, ...PICKUPS];
  return '<div class="d-top"><div><b class="no" id="zNumber">' + esc(j.number || j.id) + '</b> <small id="zStatus">' + esc(j.status_label) + ', źródło: ' + esc(j.source) + '</small></div><button type="button" data-close data-k="close">Zamknij</button></div>' +
  '<div class="d-body">' +
    '<div id="zNotice">' + zoneNotice(j) + '</div>' +
    '<div class="headline"><label class="f">Numer zlecenia<input class="title-input no"' + orig(j, 'number') + ' maxlength="20" value="' + esc(j.number) + '"' + edit + '></label>' +
    '<label class="f">Nazwa zlecenia<input class="title-input"' + orig(j, 'title') + ' maxlength="190" value="' + esc(j.title) + '" placeholder="' + esc(j.display_title) + '"' + edit + '></label></div>' +
    '<div class="due"><div id="zClock">' + zoneClock(j) + '</div><div class="inner">' +
      '<label class="f">Termin<input type="datetime-local"' + orig(j, 'due') + ' value="' + toLocal(j.due) + '"' + edit + '></label>' +
      '<div class="quick"><button type="button" data-plus="30" data-k="p30"' + edit + '>+30 min</button><button type="button" data-plus="60" data-k="p60"' + edit + '>+1 godz.</button><button type="button" data-plus="120" data-k="p120"' + edit + '>+2 godz.</button><button type="button" data-tomorrow data-k="tom"' + edit + '>' + tomorrowLabel() + '</button></div>' +
      '<div class="meta" id="zHoursNote">' + esc(hoursNote(j.due)) + '</div>' +
      '<div class="meta" id="zFirstDue">' + esc(zoneFirstDue(j)) + '</div></div></div>' +
    '<div class="card"><h4>Etap' + (closed ? ': ' + STAGE_NAME[j.stage].toLowerCase() : '') + '</h4><div class="stages" id="zStages">' + zoneStages(j) + '</div></div>' +
    '<div class="card" id="zFolder">' + zoneFolder(j) + '</div>' +
    '<div class="card"><h4>Kto robi</h4><div class="grid2">' +
      '<label class="f">Osoba<select' + orig(j, 'assignee_id') + off(j.can_edit || S.me.can_assign) + '>' + staffOptions(j) + '</select></label>' +
      '<label class="f">Wstrzymane<select' + orig(j, 'hold') + edit + '>' + options(HOLDS.map(h => [h, h || 'Nie']), j.hold) + '</select></label></div>' +
      '<div class="row" style="margin-top:10px"><label class="check"><input type="checkbox"' + orig(j, 'urgent') + (j.priority === 'urgent' ? ' checked' : '') + edit + '>Pilne</label>' +
      (j.mine ? '<button type="button" data-release data-k="release">Oddaję</button>' : j.can_take ? '<button type="button" data-take data-k="take">Biorę to</button>' : '') +
      (j.can_edit && !closed && j.stage !== 'ready' ? '<button type="button" data-timer data-k="timer" class="' + (j.work_started ? '' : 'primary') + '">' + (j.work_started ? 'Zatrzymaj czas' : 'Zacznij pracę') + '</button>' : '') +
      '<span class="meta">Czas pracy: <span id="zWork">' + worked(j) + '</span></span></div></div>' +
    '<div class="card"><h4>Pozycje</h4><div id="items">' + j.items.map(i => itemHtml(i, edit)).join('') + '</div>' +
      (j.can_edit ? '<button type="button" class="small" data-item-add data-k="item-add">+ Dodaj pozycję</button>' : '') +
      '<div class="sum"><label class="f">Razem do zapłaty, zł<input' + orig(j, 'total') + ' inputmode="decimal" value="' + amount(j.total) + '"' + edit + '></label>' +
      (j.discount > 0 ? '<span class="meta">Rabat ' + money(j.discount) + (j.promo_code ? ' (' + esc(j.promo_code) + ')' : '') + ' już odjęty.</span>' : '') + '</div></div>' +
    '<div class="card"><h4>Klient</h4><div class="grid2">' +
      input(j, 'customer_name', 'Imię i nazwisko lub firma') + input(j, 'customer_phone', 'Telefon', ' inputmode="tel"') + input(j, 'customer_email', 'E-mail', ' type="email"') +
      '<label class="f">Odbiór<select' + orig(j, 'pickup') + edit + '>' + options(pickups.map(p => [p, p || 'Nie podano']), j.pickup) + '</select></label></div>' +
      '<div class="row" style="margin-top:8px">' + (j.customer_phone ? '<a href="tel:' + esc(j.customer_phone.replace(/[^+\d]/g, '')) + '">Zadzwoń</a>' : '') + (j.customer_email ? '<a href="mailto:' + esc(j.customer_email) + '">Napisz</a>' : '') + '</div>' +
      (j.customer_notes ? '<p class="meta">Uwagi z zamówienia</p><p class="pre">' + esc(j.customer_notes) + '</p>' : '') + '</div>' +
    '<div class="card"><h4>Pliki</h4><div id="zFiles">' + zoneFiles(j) + '</div>' +
      (j.can_add_files ? '<button type="button" data-file-add data-k="file-add">Dodaj pliki</button>' : '') +
      '<label class="f" style="margin-top:10px">Ścieżka na dysku w sieci lub link<input' + orig(j, 'file_path') + ' maxlength="500" value="' + esc(j.file_path) + '" placeholder="np. \\\\serwer\\zlecenia\\' + esc(j.number || j.id) + '"' + edit + '></label></div>' +
    (j.proofs_can ? '<div class="card" id="zProofs">' + zoneProofs(j) + '</div>' : '') +
    '<div class="card"><h4>Notatka dla zespołu</h4><textarea' + orig(j, 'internal_note') + ' maxlength="4000" aria-label="Notatka dla zespołu"' + edit + '>' + esc(j.internal_note) + '</textarea></div>' +
    '<div class="card" id="zHist">' + zoneHistory(j) + '</div>' +
    '<div class="row" id="zEnd">' + zoneEnd(j) + '</div>' +
    '<p class="meta">Identyfikator zamówienia w sklepie online (ten widzi klient): ' + esc(j.id) + '</p>' +
  '</div>';
}
const isTyping = () => {
  const el = document.activeElement;
  if (!el || !box.contains(el)) return false;
  return el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || (el.tagName === 'INPUT' && !['checkbox','button','submit','file'].includes(el.type));
};
/** Pełne przerysowanie tylko wtedy, gdy nikt nie pisze — inaczej odświeżamy to, co nie przeszkadza. */
function paintDrawer(force = false){
  if (!detail || detail.id !== openId) return;
  if (pressing){ paintLater = true; return; }
  if ($('#items', box) && box.dataset.job === openId && !force && isTyping()) return patchDrawer();
  const focus = box.contains(document.activeElement) ? document.activeElement.dataset.k : null;
  const body = $('.d-body', box);
  const scroll = box.dataset.job === openId && body ? body.scrollTop : 0;
  box.innerHTML = jobHtml(detail);
  box.dataset.job = openId;
  const items = $('#items', box);
  items.dataset.base = JSON.stringify(detail.items);
  $('.d-body', box).scrollTop = scroll;
  const el = focus && $('[data-k="' + focus + '"]', box);
  if (el) el.focus({preventScroll:true});
}
function patchDrawer(){
  const j = detail;
  $$('[data-field]', box).forEach(el => {
    if (el === document.activeElement) return;
    const field = el.dataset.field, value = fieldValue(j, field);
    if (el.type === 'checkbox') el.checked = !!value;
    else if (field === 'due') el.value = toLocal(value);
    else if (field === 'total') el.value = amount(value);
    else el.value = value ?? '';
    el.dataset.orig = JSON.stringify(value);
  });
  $('#zClock', box).innerHTML = zoneClock(j);
  $('#zFirstDue', box).textContent = zoneFirstDue(j);
  $('#zHoursNote', box).textContent = hoursNote(j.due);
  $('#zStages', box).innerHTML = zoneStages(j);
  $('#zNotice', box).innerHTML = zoneNotice(j);
  $('#zWork', box).textContent = worked(j);
  const folderBox = $('#zFolder', box);
  if (folderBox && !folderBox.contains(document.activeElement)) folderBox.innerHTML = zoneFolder(j);
  $('#zFiles', box).innerHTML = zoneFiles(j);
  const proofs = $('#zProofs', box);
  if (proofs) proofs.innerHTML = zoneProofs(j);
  $('#zHist', box).innerHTML = zoneHistory(j);
  $('#zEnd', box).innerHTML = zoneEnd(j);
  $('#zStatus', box).textContent = j.status_label + ', źródło: ' + j.source;
  $('#zNumber', box).textContent = j.number || j.id;
}
function repaintAfter(){ if (detail && openId === detail.id && !isTyping()) paintDrawer(true); }

let dueTimer = null;
function commitField(el){
  const j = detail; if (!j || !el.isConnected) return;
  const field = el.dataset.field;
  let value;
  if (el.type === 'checkbox') value = el.checked;
  else if (field === 'due'){ value = fromLocal(el.value); if (el.value && value === null) return; }
  else if (field === 'total'){ value = parseMoney(el.value); if (value === null) return toast('Wpisz kwotę, np. 149,90.'); }
  else if (field === 'assignee_id') value = el.value === '' ? null : Number(el.value);
  else if (field === 'internal_note') value = el.value.replace(/\r\n/g, '\n').trim();
  else value = oneLine(el.value);
  const expect = JSON.parse(el.dataset.orig ?? 'null');
  if (value === expect) return;
  el.dataset.orig = JSON.stringify(value);
  const mutate = x => { if (field === 'urgent') x.priority = value ? 'urgent' : 'normal'; else if (field !== 'assignee_id') x[field] = value; };
  const id = j.id;
  update(id, field, value, expect, mutate).then(() => {
    if (el.tagName === 'SELECT' && document.activeElement === el) paintDrawer(true); else repaintAfter();
  });
}
function commitItems(){
  const root = $('#items', box); if (!root || !detail) return;
  const items = collectItems(root);
  if (items === null) return toast('Cena w pozycji musi być liczbą, np. 149,90.');
  if (!items.length) return toast('Zlecenie musi mieć przynajmniej jedną pozycję.');
  const base = JSON.parse(root.dataset.base);
  if (JSON.stringify(items) === JSON.stringify(base)) return;
  root.dataset.base = JSON.stringify(items);
  update(detail.id, 'items', items, base).then(data => { if (data) repaintAfter(); else paintDrawer(true); });
}

function openDrawer(id){
  openId = id; detail = null; newDirty = false; box.dataset.job = '';
  box.classList.toggle('modal', id === 'new' || id === 'import');   // dodawanie zleceń otwiera okienko na środku, reszta szufladę z boku
  box.classList.toggle('narrow', id === 'import');
  box.hidden = $('#shade').hidden = false;
  document.body.style.overflow = 'hidden';
  if (id === 'new') return renderNew();
  if (id === 'import'){ if (!importer.open()) importer.reset(); return importer.render(); }
  if (id === 'archive') return renderArchive();
  if (id === 'settings') return renderSettings();
  box.innerHTML = '<div class="d-top"><b>' + esc(byId(id)?.number || id) + '</b><button type="button" data-close data-k="close">Zamknij</button></div><div class="d-body"><p class="meta">Wczytuję zlecenie…</p></div>';
  $('[data-close]', box).focus();
  loadDetail().catch(e => { toast(e.message); closeDrawer(true); });
}
function closeDrawer(force = false){
  if (openId === 'new' && newDirty && !force) return toast('Zamknąć bez dodania zlecenia?', [['Odrzuć', () => closeDrawer(true)], ['Wróć do formularza', () => {}]], 10000);
  if (openId === 'import'){
    if (importer.adding()) return toast('Poczekaj, trwa dodawanie zleceń.');
    if (importer.open() && !force) return toast('Zamknąć i porzucić niedodane zlecenia z importu?', [['Porzuć', () => closeDrawer(true)], ['Zostań', () => {}]], 10000);
    importer.reset();
  }
  const el = document.activeElement;
  if (el && box.contains(el)) el.blur();   // zapisuje pole, które było w trakcie edycji
  const was = openId;
  openId = null; detail = null; newDirty = false; box.dataset.job = '';
  box.hidden = $('#shade').hidden = true;
  box.classList.remove('modal', 'narrow');
  box.innerHTML = '';
  document.body.style.overflow = '';
  const back = was && $('.ticket[data-id="' + was + '"] .name');
  if (back) back.focus();
}

/* ---------- pliki ---------- */
const randomId = () => [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join('');
async function uploadFile(orderId, file, progress){
  const uploadId = randomId();
  let offset = 0, chunk = 2 * 1048576, failures = 0;
  while (offset < file.size){
    const form = new FormData();
    Object.entries({action:'upload', csrf:S.csrf, order_id:orderId, upload_id:uploadId, name:file.name, size:file.size, offset}).forEach(([k, v]) => form.append(k, v));
    form.append('chunk', file.slice(offset, offset + chunk), 'chunk');
    try {
      const data = await request(API, {method:'POST', body:form});
      offset = data.received; failures = 0;
      progress(Math.floor(offset / file.size * 100));
    } catch (e) {
      if (++failures > 8) throw e;
      if (e.status === 413 && chunk > 65536) chunk = Math.floor(chunk / 2);
      else if (e.status === 409 && e.data && e.data.received !== undefined) offset = e.data.received;
      else if (e.data && e.data.csrf_expired) await renewCsrf();
      else if (e.status === 0) await new Promise(r => setTimeout(r, 1500));
      else throw e;
    }
  }
}
async function uploadFiles(orderId, files){
  uploading++;
  let added = 0;
  for (const file of files){
    const show = text => { uploadText[orderId] = text; const zone = openId === orderId && detail && $('#zFiles', box); if (zone) zone.innerHTML = zoneFiles(detail); };
    if (!file.size){ toast('Pominięty pusty plik: ' + file.name); continue; }
    try {
      show('Wysyłam ' + file.name + '…');
      await uploadFile(orderId, file, p => show('Wysyłam ' + file.name + ': ' + p + '%'));
      added++;
    } catch (e) {
      toast(file.name + ': ' + e.message, [], 12000);
    }
  }
  delete uploadText[orderId];
  uploading--;
  if (added) toast(added === 1 ? 'Plik dodany.' : 'Dodane pliki: ' + added + '.');
  await sync();
}
let pickTarget = null;
$('#filePicker').addEventListener('change', e => {
  const files = [...e.target.files];
  e.target.value = '';
  if (files.length && pickTarget) uploadFiles(pickTarget, files);
});
window.addEventListener('beforeunload', e => { if (uploading || pending || importer.open()){ e.preventDefault(); e.returnValue = ''; } });

/* ---------- zlecenia z kartki (import.js) ---------- */
const importer = window.D24Import({
  $, $$, esc, oneLine, box, toast, post, uploadFile, renewCsrf, parseMoney, fromLocal, sync,
  request: options => request(API, options),
  csrf: () => S.csrf,
  settings: () => S.settings,
  openId: () => openId,
  pickups: PICKUPS,
  today: () => toLocal(now()).slice(0, 10)
});

/* ---------- nowe zlecenie ---------- */
function cartItems(){
  const cart = store.get('drukulator_cart', []);
  if (!Array.isArray(cart)) return [];
  return cart.filter(c => c && typeof c === 'object').slice(0, 30).map(c => ({
    title:String(c.title || 'Produkt'),
    description:String(c.description || ''),
    price:Number(c.price) > 0 ? Math.round(Number(c.price) * 100) / 100 : 0,
    details:(Array.isArray(c.details) ? c.details : []).filter(d => Array.isArray(d) && d.length >= 2).map(d => [String(d[0] ?? ''), String(d[1] ?? '')])
  }));
}
const monthPrefix = () => { const d = toLocal(now()); return d.slice(2, 4) + '.' + d.slice(5, 7) + '_'; };
function renderNew(){
  const cart = cartItems().length;
  const people = [['', 'Nikt jeszcze'], ...S.staff.filter(s => S.me.can_assign || (s.id === S.me.id && s.name === S.me.name)).map(s => [s.id, s.name])];
  box.innerHTML = '<form class="modal-form" id="newForm" novalidate>' +
    '<div class="d-top"><b>Nowe zlecenie</b>' +
      '<label class="numchip" title="Numer nadaje się sam: następny po ostatnim w tym miesiącu. Zmień go tylko, gdy przepisujesz kartkę."><span class="lbl">Numer</span><span class="no-field"><b class="no no-prefix" id="numPrefix">' + monthPrefix() + '</b><input class="no" name="number" inputmode="numeric" maxlength="12" autocomplete="off" placeholder="sam" aria-label="Numer zlecenia (nadaje się sam)"></span></label>' +
      '<button type="button" data-close data-k="close">Zamknij ✕</button></div>' +
    '<div class="d-body modal-body">' +
      '<div class="col">' +
        '<div class="card"><h4>Klient</h4><div class="grid2">' +
          '<label class="f wide">Imię i nazwisko lub firma *<input name="customer_name" maxlength="190" required autocomplete="off"></label>' +
          '<label class="f">Telefon<input name="customer_phone" inputmode="tel"></label><label class="f">E-mail<input name="customer_email" type="email"></label>' +
          '<label class="f wide">Uwagi klienta<textarea name="customer_notes" maxlength="3000" rows="2"></textarea></label></div></div>' +
        '<div class="card"><h4>Termin i odbiór</h4><div class="grid2">' +
          '<label class="f wide">Termin wykonania<input type="datetime-local" name="due"></label>' +
          '<div class="quick wide"><button type="button" data-new-due="120">Za 2 godz.</button><button type="button" data-new-due="tomorrow">' + tomorrowLabel() + '</button></div>' +
          '<div class="meta wide" id="newHoursNote"></div>' +
          '<label class="f">Odbiór<select name="pickup">' + options(PICKUPS.map(p => [p, p]), PICKUPS[0]) + '</select></label>' +
          '<label class="check urgent"><input type="checkbox" name="urgent">Pilne</label></div></div>' +
      '</div>' +
      '<div class="col">' +
        '<div class="card"><h4>Co robimy</h4>' +
          '<div class="row" style="margin-bottom:10px"><button type="button" data-cart>Wczytaj z koszyka sklepu' + (cart ? ' (' + cart + ')' : '') + '</button><a href="../" target="_blank" rel="noopener">Wyceń w Drukulatorze</a></div>' +
          '<div id="newItems">' + itemHtml(emptyItem(), '', true) + '</div>' +
          '<button type="button" class="small" data-item-add>+ Dodaj pozycję</button></div>' +
        '<div class="card"><h4>Pliki i notatka</h4><div class="grid2">' +
          '<label class="f wide">Pliki do zlecenia<input type="file" name="files" multiple></label>' +
          '<label class="f wide">Notatka dla zespołu<textarea name="internal_note" maxlength="4000" rows="2"></textarea></label></div></div>' +
      '</div>' +
      '<details class="more"><summary>Więcej opcji: nazwa zlecenia, skąd przyszło, kto robi</summary><div class="grid2">' +
        '<label class="f wide">Nazwa zlecenia (opcjonalnie, inaczej bierze się z pierwszej pozycji)<input name="title" maxlength="190" placeholder="np. Ulotki dla Bistro Zielone"></label>' +
        '<label class="f">Skąd przyszło<select name="source">' + options(SOURCES.map(s => [s, s]), 'Lada') + '</select></label>' +
        '<label class="f">Kto robi<select name="assignee_id">' + options(people, '') + '</select></label></div></details>' +
    '</div>' +
    '<div class="modal-foot"><label class="f total">Razem do zapłaty, zł<input name="total" inputmode="decimal" placeholder="0,00"></label>' +
      '<span class="meta foot-note">Liczy się z pozycji. Możesz wpisać własną kwotę.</span>' +
      '<span class="row"><button type="button" class="plain" data-close>Anuluj</button><button class="primary big" type="submit">Dodaj zlecenie</button></span></div>' +
  '</form>';
  const form = $('#newForm');
  const items = $('#newItems');
  const total = form.elements.total;
  let totalTouched = false;
  const sum = () => {
    if (totalTouched) return;
    const value = $$('[data-it="price"]', items).reduce((s, el) => s + (parseMoney(el.value) || 0), 0);
    total.value = value ? amount(value) : '';
  };
  // Numer: rok i miesiąc na stałe, do wpisania tylko kolejny. Podpowiedź to następny wolny; nietknięta zostaje „sam”.
  let suggested = '', prefix = monthPrefix(), numberTouched = false;
  get('next_number').then(data => {
    if (openId !== 'new' || numberTouched || !data.next) return;
    prefix = data.next.prefix; suggested = data.next.suffix;
    $('#numPrefix').textContent = prefix;
    form.elements.number.value = suggested;
  }).catch(() => {});
  form.elements.number.addEventListener('input', e => { numberTouched = true; e.target.value = e.target.value.replace(/^\s*\d{2}\s*[.,]\s*\d{1,2}\s*_\s*/, '').replace(/\D+/g, '').slice(0, 4); });   // wklejony cały numer też działa
  const noteNewDue = () => { const el = $('#newHoursNote'); if (el) el.textContent = hoursNote(fromLocal(form.elements.due.value)); };
  form.addEventListener('input', e => { if (e.target === form.elements.due) noteNewDue(); });
  form.addEventListener('input', e => { if (e.target !== form.elements.number) newDirty = true; if (e.target === total) totalTouched = total.value !== ''; else sum(); });
  // Wybór z cennika Drukulatora: ceny liczy ten sam kod co w Drukulatorze (picker.js), pozycja wypełnia się sama
  if (window.D24Pick){
    form.addEventListener('change', e => { D24Pick.handle(e); });
    form.addEventListener('input', e => { D24Pick.handle(e); });
    form.addEventListener('pk-result', e => { const el = e.target.closest('.item'); if (el){ fillItem(el, e.detail); newDirty = true; } });
    form.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches && e.target.matches('[data-pk-n]')) e.preventDefault(); });   // Enter przy wymiarze nie wysyła zlecenia
    form.addEventListener('pk-clear', e => { const el = e.target.closest('.item'); if (el) clearAutoPrice(el); });
    D24Pick.load('../data/prices.json').then(() => D24Pick.fill(form), () => D24Pick.fill(form));
  }
  form.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b || b.type === 'submit') return;
    if (b.hasAttribute('data-cart')){
      const list = cartItems();
      if (!list.length) return toast('Koszyk w tej przeglądarce jest pusty. Dodaj produkty w sklepie online i spróbuj ponownie.', [], 9000);
      if (!collectItems(items)?.length) items.innerHTML = '';
      items.insertAdjacentHTML('beforeend', list.map(i => itemHtml(i, '', true)).join(''));
      if (window.D24Pick) D24Pick.fill(items);
      newDirty = true; totalTouched = false; sum();
      toast('Wczytane pozycje: ' + list.length + '. Koszyk w sklepie zostaje bez zmian.');
    }
    else if (b.hasAttribute('data-item-add')){ items.insertAdjacentHTML('beforeend', itemHtml(emptyItem(), '', true)); ($('.item:last-child [data-pk="product"]', items) || $('.item:last-child [data-it="title"]', items)).focus(); }
    else if (b.hasAttribute('data-item-remove')){ b.closest('.item').remove(); if (!$('.item', items)) items.innerHTML = itemHtml(emptyItem(), '', true); sum(); }
    else if (b.hasAttribute('data-detail-add')){ $('[data-details]', b.closest('.item')).insertAdjacentHTML('beforeend', detailRow()); }
    else if (b.hasAttribute('data-detail-remove')){ b.closest('.detail-row').remove(); }
    else if (b.dataset.newDue){
      const soon = addOpenTime(now(), 120 * MIN), rounded = Math.ceil(soon / (15 * MIN)) * 15 * MIN;
      form.elements.due.value = toLocal(b.dataset.newDue === 'tomorrow' ? nextDayAt(10) : (inOpenHours(rounded) ? rounded : soon));
      newDirty = true; noteNewDue();
    }
  });
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const f = form.elements;
    const list = collectItems(items);
    if (list === null) return toast('Cena w pozycji musi być liczbą, np. 149,90.');
    if (!list.length) return toast('Dodaj przynajmniej jedną pozycję.');
    if (!oneLine(f.customer_name.value)){ f.customer_name.focus(); return toast('Wpisz, dla kogo jest zlecenie.'); }
    if (f.customer_email.value && !f.customer_email.checkValidity()){ f.customer_email.focus(); return toast('Sprawdź adres e-mail.'); }
    if (total.value.trim() && parseMoney(total.value) === null){ total.focus(); return toast('Kwota razem musi być liczbą.'); }
    const submit = $('[type="submit"]', form);
    submit.disabled = true;
    const files = [...f.files.files];
    const data = await act('create', {
      number:f.number.value === '' || f.number.value === suggested ? '' : prefix + f.number.value.padStart(3, '0'), title:oneLine(f.title.value), items:list, total:total.value.trim() ? parseMoney(total.value) : '',
      customer_name:oneLine(f.customer_name.value), customer_phone:oneLine(f.customer_phone.value), customer_email:f.customer_email.value.trim(),
      pickup:f.pickup.value, customer_notes:f.customer_notes.value.trim(), due:fromLocal(f.due.value), source:f.source.value,
      assignee_id:f.assignee_id.value === '' ? '' : Number(f.assignee_id.value), internal_note:f.internal_note.value.trim(), urgent:f.urgent.checked
    });
    if (!data){ submit.disabled = false; return; }
    closeDrawer(true);
    ui.tab = 'new'; ui.filter = 'all'; saveUi(); query = ''; $('#search').value = ''; render();
    toast(data.message, [['Otwórz', () => openDrawer(data.order_id)]], 12000);
    if (files.length) uploadFiles(data.order_id, files);
  });
  form.elements.customer_name.focus();
}

/* ---------- archiwum i ustawienia ---------- */
let archiveTimer = null;
function archiveRow(j){
  const text = '<b>' + (j.number ? '<span class="no">' + esc(j.number) + '</span> ' : '') + esc(j.display_title) + '</b><div class="meta">' + esc([j.customer_name, j.folder_name ? 'teczka ' + j.folder_name : '', STAGE_NAME[j.stage].toLowerCase(), j.id].filter(Boolean).join(', ')) + '</div>';
  const left = S.me.can_all
    ? '<label class="apick"><input type="checkbox" data-apick="' + esc(j.id) + '"' + (archivePicked.has(j.id) ? ' checked' : '') + ' aria-label="Zaznacz zlecenie ' + esc(j.number || j.display_title) + '"><div>' + text + '</div></label>'
    : '<div>' + text + '</div>';
  return '<div class="card archive-row">' + left + '<button type="button" data-open="' + esc(j.id) + '">Otwórz</button></div>';
}
function archiveBar(){
  const count = $('#archCount'); if (!count) return;
  count.textContent = archivePicked.size ? 'Zaznaczono: ' + archivePicked.size : 'Zaznacz zlecenia, które chcesz usunąć na stałe';
  const del = $('[data-apick-delete]');
  del.disabled = !archivePicked.size;
  del.textContent = 'Usuń zaznaczone…';
  delete del.dataset.sure;
}
async function loadArchive(){
  const q = archiveQuery;
  try {
    const data = await get('archive', {q});
    const list = $('#archiveList');
    if (openId !== 'archive' || !list || q !== archiveQuery) return;
    archiveRows = data.jobs;
    [...archivePicked].forEach(id => { if (!data.jobs.some(r => r.id === id)) archivePicked.delete(id); });
    list.innerHTML = data.jobs.map(archiveRow).join('') ||
      '<p class="empty">' + (q ? 'Nic nie pasuje.' : 'Jeszcze nic tu nie ma. Zlecenia trafiają tu po kliknięciu „Wydane” lub „Anuluj”.') + '</p>';
    archiveBar();
  } catch (e) { toast(e.message); }
}
function renderArchive(){
  archiveQuery = ''; archivePicked.clear(); archiveRows = [];
  const tools = S.me.can_all ? '<div class="arch-tools"><span class="meta" id="archCount"></span><span class="row"><button type="button" data-apick-all>Zaznacz wszystkie</button><button type="button" data-apick-none>Odznacz</button><button type="button" class="danger" data-apick-delete disabled>Usuń zaznaczone…</button></span></div>' : '';
  box.innerHTML = '<div class="d-top"><b>Wydane i anulowane</b><button type="button" data-close data-k="close">Zamknij</button></div><div class="d-body"><input type="search" id="archiveSearch" placeholder="Numer (np. 26.12_010), nazwa, klient lub telefon" aria-label="Szukaj w archiwum">' + tools + '<div id="archiveList" style="display:flex;flex-direction:column;gap:8px"><p class="meta">Wczytuję…</p></div></div>';
  $('#archiveSearch').focus();
  loadArchive();
}
function ruleHtml(r){
  const field = (key, name, value, extra = ' inputmode="numeric"') => '<label class="f' + (key === 'product' ? ' wide' : '') + '">' + name + '<input data-r="' + key + '" value="' + esc(value) + '"' + extra + '></label>';
  return '<fieldset class="rule">' + field('product', 'Produkt zawiera (puste = każdy)', r.product, ' maxlength="60" placeholder="np. ulotki a6"') +
    field('max_qty', 'Nakład do (puste = bez limitu)', r.max_qty || '') + field('yellow', 'Żółty, min', r.yellow) + field('orange', 'Pomarańczowy, min', r.orange) + field('red', 'Czerwony, min', r.red) +
    '<button type="button" class="plain" data-rule-remove>Usuń próg</button></fieldset>';
}
function alertsCard(){
  const a = S.settings.alerts;
  return '<div class="card" id="alertsCard"><h4>Alarmy przed odbiorem</h4><p class="meta">Minuty przed godziną odbioru (120 = 2 godz.). Próg dla konkretnego produktu ma pierwszeństwo, potem decyduje nakład.</p>' +
    '<div id="rules">' + a.rules.map(ruleHtml).join('') + '</div><button type="button" class="small" data-rule-add>+ Dodaj próg</button>' +
    '<label class="f" style="margin-top:12px">Czas odbioru trwa tyle minut, potem „po terminie”<input id="pickupMinutes" inputmode="numeric" value="' + a.pickup_minutes + '"></label>' +
    '<div class="row" style="margin-top:10px"><button type="button" class="primary" data-rules-save>Zapisz progi</button></div></div>';
}
function bindAlertsCard(){
  const card = $('#alertsCard'); if (!card) return;
  card.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.hasAttribute('data-rule-add')) $('#rules', card).insertAdjacentHTML('beforeend', ruleHtml({product:'', max_qty:0, yellow:120, orange:60, red:30}));
    else if (b.hasAttribute('data-rule-remove')) b.closest('.rule').remove();
    else if (b.hasAttribute('data-rules-save')){
      const read = v => { v = v.trim(); return /^\d+$/.test(v) ? Number(v) : v; };
      const rules = $$('.rule', card).map(el => {
        const value = key => $('[data-r="' + key + '"]', el).value;
        return {product:oneLine(value('product')), max_qty:value('max_qty').trim() === '' ? 0 : read(value('max_qty')), yellow:read(value('yellow')), orange:read(value('orange')), red:read(value('red'))};
      });
      const data = await act('alerts', {rules, pickup_minutes:read($('#pickupMinutes', card).value)});
      if (data) toast(data.message);
    }
  });
}
function autoDueCard(){
  const a = S.settings.auto_due;
  return '<div class="card" id="autoDueCard"><h4>Termin wykonania sam</h4><p class="meta">Zamówienie bez terminu dostaje go od daty przyjęcia: cyfra (i wszystko, co nie jest offsetem) po pierwszej liczbie dni, offset po drugiej. Dni liczymy tylko otwarte (zob. godziny otwarcia niżej): zamówienie z piątku z terminem „1 dzień” dostaje poniedziałek. Termin widzi tylko zespół na tablicy: klient go nie widzi, nie ma go w e-mailach ani na stronie zamówienia. Dotyczy zamówień złożonych po włączeniu. Zmienisz go w karcie zlecenia.</p>' +
    '<label class="check"><input type="checkbox" id="autoDueOn"' + (a.on ? ' checked' : '') + '>Ustawiaj termin automatycznie</label>' +
    '<div class="row" style="margin-top:10px"><label class="f" style="width:150px">Cyfra, dni<input id="autoDueDigital" inputmode="numeric" maxlength="2" value="' + a.digital + '"></label>' +
    '<label class="f" style="width:150px">Offset, dni<input id="autoDueOffset" inputmode="numeric" maxlength="2" value="' + a.offset + '"></label>' +
    '<button type="button" data-auto-due-save>Zapisz</button></div></div>';
}
function bindAutoDueCard(){
  const card = $('#autoDueCard'); if (!card) return;
  card.addEventListener('click', async e => {
    if (!e.target.closest('[data-auto-due-save]')) return;
    const data = await act('auto_due', {on:$('#autoDueOn', card).checked, digital:$('#autoDueDigital', card).value.trim(), offset:$('#autoDueOffset', card).value.trim()});
    if (data){ toast(data.message); refresh(); }
  });
}
function hoursCard(){
  const h = S.settings.hours, today = dateKey(new Date());
  const rows = h.week.map((d, i) => '<div class="hrow' + (d.open ? '' : ' off') + '" data-day="' + i + '"><label class="check"><input type="checkbox" data-h="open"' + (d.open ? ' checked' : '') + '>' + DAYS_PL[(i + 1) % 7][0].toUpperCase() + DAYS_PL[(i + 1) % 7].slice(1) + '</label>' +
    '<input type="time" data-h="from" value="' + d.from + '"' + (d.open ? '' : ' disabled') + ' aria-label="Otwarcie, ' + DAYS_PL[(i + 1) % 7] + '"><span>–</span>' +
    '<input type="time" data-h="to" value="' + d.to + '"' + (d.open ? '' : ' disabled') + ' aria-label="Zamknięcie, ' + DAYS_PL[(i + 1) % 7] + '"></div>').join('');
  const closed = h.closed.filter(x => x >= today);
  return '<div class="card" id="hoursCard"><h4>Godziny otwarcia</h4><p class="meta">Termin ustawiany przez system (sam, „Za 2 godz.”, „Jutro”, „+1 godz.”) trzyma się tych dni i godzin: nic nie wpada na weekend ani po zamknięciu. Ręcznie wpisany termin zostaje taki, jaki wpiszesz, z podpowiedzią, że jest poza godzinami.</p>' +
    rows + '<h4 style="margin-top:14px">Dni wolne</h4><p class="meta">Święta i urlopy: te daty są traktowane jak zamknięte.</p>' +
    '<div class="row"><label class="f" style="width:180px">Data<input type="date" id="hoursClosedDate"></label><button type="button" data-hours-add>Dodaj dzień wolny</button></div>' +
    '<div class="chips" id="hoursClosed"></div>' +
    '<div class="row" style="margin-top:12px"><button type="button" class="primary" data-hours-save>Zapisz godziny</button></div></div>';
}
function bindHoursCard(){
  const card = $('#hoursCard'); if (!card) return;
  let closed = S.settings.hours.closed.filter(x => x >= dateKey(new Date()));
  const paint = () => {
    $('#hoursClosed', card).innerHTML = closed.map(x => '<span class="chip">' + x.slice(8) + '.' + x.slice(5, 7) + '.' + x.slice(0, 4) + '<button type="button" data-hours-del="' + x + '" aria-label="Usuń dzień wolny ' + x.slice(8) + '.' + x.slice(5, 7) + '.' + x.slice(0, 4) + '">×</button></span>').join('');
  };
  paint();
  card.addEventListener('change', e => {
    if (e.target.dataset.h !== 'open') return;
    const row = e.target.closest('.hrow');
    row.classList.toggle('off', !e.target.checked);
    $$('input[type=time]', row).forEach(el => { el.disabled = !e.target.checked; });
  });
  card.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.hasAttribute('data-hours-add')){
      const input = $('#hoursClosedDate', card), value = input.value;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return toast('Wybierz datę dnia wolnego.');
      if (!closed.includes(value)) closed = closed.concat(value).sort();
      input.value = '';
      paint();
    } else if (b.dataset.hoursDel){
      closed = closed.filter(x => x !== b.dataset.hoursDel);
      paint();
    } else if (b.hasAttribute('data-hours-save')){
      const week = $$('.hrow', card).map(row => ({open:$('[data-h="open"]', row).checked, from:$('[data-h="from"]', row).value, to:$('[data-h="to"]', row).value}));
      const data = await act('hours', {week, closed});
      if (data){ toast(data.message); refresh(); }
    }
  });
}
function numberCard(){
  return '<div class="card" id="numberCard"><h4>Numeracja zleceń</h4><p class="meta">Numer to rok.miesiąc_kolejny, jak na kartkach (np. 26.12_010). System bierze następny wolny w miesiącu. Jeśli dalej wypisujecie numerowane kartki, ustaw wyższy początek, np. 500, żeby numery się nie zderzały.</p>' +
    '<div class="row"><label class="f" style="width:150px">Numery z systemu od<input id="numberStart" inputmode="numeric" maxlength="4" value="' + S.settings.number_start + '"></label>' +
    '<button type="button" data-number-save>Zapisz</button></div></div>';
}
function bindNumberCard(){
  const card = $('#numberCard'); if (!card) return;
  card.addEventListener('click', async e => {
    if (!e.target.closest('[data-number-save]')) return;
    const data = await act('number_start', {start:$('#numberStart', card).value.trim()});
    if (data) toast(data.message);
  });
}
function renderSettings(){
  const head = '<div class="d-top"><b>Ustawienia tablicy</b><button type="button" data-close data-k="close">Zamknij</button></div><div class="d-body">' + (S.me.can_all ? numberCard() + autoDueCard() + hoursCard() + alertsCard() : '');
  if (!S.me.is_admin){
    box.innerHTML = head + '</div>';
    $('[data-close]', box).focus();
    bindNumberCard();
    bindAutoDueCard();
    bindHoursCard();
    return bindAlertsCard();
  }
  box.innerHTML = head + '<div class="card"><h4>Czytanie zleceń ze zdjęcia</h4><p class="meta">' + (S.settings.ocr
      ? 'Włączone. Każde zdjęcie jest wysyłane do usługi Claude (Anthropic) i płatne z konta API, którego klucz jest w wp-config.php. Dopisz tę usługę w polityce prywatności.'
      : 'Wyłączone. Żeby włączyć, dodaj w wp-config.php wiersz define(\'D24_ANTHROPIC_API_KEY\', \'twój klucz\'); (szczegóły w instrukcji).') + '</p></div>' +
    '<div class="card"><h4>Pliki od klientów</h4>' +
    '<label class="check"><input type="checkbox" id="keepFiles"' + (S.settings.keep_files ? ' checked' : '') + (S.settings.files_ok ? '' : ' disabled') + '>Zachowuj przy zleceniu pliki dołączone do zamówienia</label>' +
    '<p class="meta">Pliki leżą na serwerze poza stroną WWW, widzą je tylko zalogowani z dostępem do zleceń. Znikają 30 dni po wydaniu lub anulowaniu. Dopisz to w polityce prywatności.</p>' +
    (S.settings.files_ok ? '' : '<p class="notice">' + esc(S.settings.files_error) + '</p>') + '</div>' +
    '<div class="card"><h4>Kto może zmieniać zlecenia</h4><p class="meta">Osoba, która robi zlecenie, zmienia w nim wszystko. Żeby ktoś mógł zmieniać także cudze, włącz mu w panelu (zakładka Pracownicy) uprawnienie do terminów, priorytetów i czasu pracy.</p><a href="../staff-panel.php">Otwórz panel</a></div></div>';
  $('[data-close]', box).focus();
  bindNumberCard();
  bindAutoDueCard();
  bindHoursCard();
  bindAlertsCard();
  $('#keepFiles').addEventListener('change', async e => {
    const data = await act('settings', {keep_files:e.target.checked});
    if (data) toast(data.message); else e.target.checked = !e.target.checked;
  });
}

/* ---------- miniatury, których nie da się zrobić ---------- */
document.addEventListener('error', e => {
  const img = e.target;
  if (!img || img.tagName !== 'IMG' || !img.dataset.thumb) return;
  badThumbs.add(Number(img.dataset.thumb));
  img.remove();
}, true);

/* ---------- zdarzenia karty ---------- */
box.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b || b.disabled) return;
  if (b.hasAttribute('data-close')) return closeDrawer();
  if (b.dataset.open) return openDrawer(b.dataset.open);
  if (openId === 'archive' && S.me.can_all){
    if (b.hasAttribute('data-apick-all') || b.hasAttribute('data-apick-none')){
      if (b.hasAttribute('data-apick-all')) archiveRows.forEach(r => archivePicked.add(r.id)); else archivePicked.clear();
      $$('[data-apick]', box).forEach(c => { c.checked = archivePicked.has(c.dataset.apick); });
      return archiveBar();
    }
    if (b.hasAttribute('data-apick-delete')){
      if (!archivePicked.size) return;
      if (!b.dataset.sure){ b.dataset.sure = '1'; b.textContent = 'Na pewno usunąć ' + archivePicked.size + ' na stałe? Nie da się cofnąć.'; return; }
      b.disabled = true;
      purgeMany([...archivePicked]).then(() => { if (openId === 'archive') loadArchive(); archiveBar(); });
      return;
    }
  }
  const j = detail; if (!j || openId !== j.id) return;
  const id = j.id;
  if (b.dataset.plus) setDue(id, addOpenTime(j.due || Math.ceil(now() / (5 * MIN)) * 5 * MIN, b.dataset.plus * MIN)).then(repaintAfter);
  else if (b.hasAttribute('data-tomorrow')) setDue(id, nextDayAt(10)).then(repaintAfter);
  else if (b.dataset.to){ if (b.dataset.to !== j.stage) move(id, b.dataset.to).then(repaintAfter); }
  else if (b.hasAttribute('data-take')) take(id).then(repaintAfter);
  else if (b.hasAttribute('data-release')) act('release', {order_id:id}).then(data => { if (data) toast(data.message, undoAction(id, data)); repaintAfter(); });
  else if (b.hasAttribute('data-timer')) act('timer', {order_id:id, work_action:j.work_started ? 'pause' : 'start'}).then(repaintAfter);
  else if (b.hasAttribute('data-confirm')) act('confirm', {order_id:id}).then(repaintAfter);
  else if (b.hasAttribute('data-notify')){ b.disabled = true; notifyReady(id).then(repaintAfter); }
  else if (b.hasAttribute('data-cancel')){
    if (b.dataset.sure) move(id, 'cancelled').then(repaintAfter);
    else { b.dataset.sure = '1'; b.textContent = 'Na pewno anulować?'; }
  }
  else if (b.hasAttribute('data-purge')){
    if (!b.dataset.sure){ b.dataset.sure = '1'; b.textContent = 'Na pewno usunąć na stałe? Nie da się cofnąć.'; return; }
    b.disabled = true;
    closeDrawer(true);   // karta znika od razu, żeby odświeżanie nie szukało usuniętego zlecenia
    act('purge', {order_id:id}).then(data => { if (data) toast(data.message, [], 10000); });
  }
  else if (b.dataset.undo) undo(id, Number(b.dataset.undo)).then(repaintAfter);
  else if (b.dataset.folderShow){ const folder = Number(b.dataset.folderShow); closeDrawer(true); openFolder = folder; renamingFolder = false; render(); }
  else if (b.hasAttribute('data-folder-leave')) { blurFolderZone(); act('folder_remove', {order_ids:[id]}).then(data => { if (data) toast(data.message); repaintAfter(); }); }
  else if (b.hasAttribute('data-folder-add')){
    const pick = $('[data-folder-pick]', box);
    if (!pick || !pick.value) return toast('Wybierz teczkę z listy.');
    blurFolderZone();
    act('folder_add', {folder_id:Number(pick.value), order_ids:[id]}).then(data => { if (data) toast(data.message); repaintAfter(); });
  }
  else if (b.hasAttribute('data-folder-create')){
    const name = $('[data-folder-new]', box).value.trim();
    if (!name) return toast('Wpisz nazwę teczki.');
    blurFolderZone();
    act('folder_create', {name, order_ids:[id]}).then(data => { if (data) toast(data.message); repaintAfter(); });
  }
  else if (b.hasAttribute('data-file-add')){ pickTarget = id; $('#filePicker').click(); }
  else if (b.dataset.cover !== undefined) act('cover', {order_id:id, value:b.dataset.cover}).then(data => { if (data) toast(data.message, undoAction(id, data)); repaintAfter(); });
  else if (b.dataset.fileRemove){
    if (b.dataset.sure) act('file_remove', {file_id:Number(b.dataset.fileRemove)}).then(repaintAfter);
    else { b.dataset.sure = '1'; b.textContent = 'Na pewno?'; }
  }
  else if (b.hasAttribute('data-item-add')){
    $('#items', box).insertAdjacentHTML('beforeend', itemHtml(emptyItem()));
    $('#items .item:last-child [data-it="title"]', box).focus();
  }
  else if (b.hasAttribute('data-item-remove')){
    if ($$('#items .item', box).length < 2) return toast('Zlecenie musi mieć przynajmniej jedną pozycję.');
    b.closest('.item').remove(); commitItems();
  }
  else if (b.hasAttribute('data-detail-add')){
    const rows = $('[data-details]', b.closest('.item'));
    rows.insertAdjacentHTML('beforeend', detailRow());
    $('.detail-row:last-child [data-dl]', rows).focus();
  }
  else if (b.hasAttribute('data-detail-remove')){ b.closest('.detail-row').remove(); commitItems(); }
});
box.addEventListener('change', e => {
  const el = e.target;
  if (el.dataset && el.dataset.apick !== undefined){
    if (el.checked) archivePicked.add(el.dataset.apick); else archivePicked.delete(el.dataset.apick);
    return archiveBar();
  }
  if (!detail || openId !== detail.id) return;
  if (el.closest('#items')) return commitItems();
  if (!el.dataset.field) return;
  if (el.dataset.field === 'due'){
    // Pole daty zgłasza zmianę po każdym segmencie — czekamy, aż ktoś skończy wpisywać.
    clearTimeout(dueTimer);
    dueTimer = setTimeout(() => commitField(el), 1200);
    return;
  }
  commitField(el);
});
box.addEventListener('focusout', e => {
  if (e.target.dataset && e.target.dataset.field === 'due'){ clearTimeout(dueTimer); commitField(e.target); }
});
box.addEventListener('input', e => {
  if (e.target.id !== 'archiveSearch') return;
  archiveQuery = e.target.value.trim();
  clearTimeout(archiveTimer); archiveTimer = setTimeout(loadArchive, 300);
});
box.addEventListener('keydown', e => {
  if (e.key === 'Enter' && e.target.matches && e.target.matches('[data-folder-new]')){ e.preventDefault(); const create = $('[data-folder-create]', box); if (create) create.click(); return; }
  if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.closest('#items, .card, .title-input') && !e.target.closest('form')) e.target.blur(); });

/* ---------- teczki: łączenie zleceń i pasek teczki ---------- */
function foldBar(){
  const list = folders();
  const target = $('#foldTarget'), name = $('#foldName'), go = $('#foldGo');
  const keep = target.value;
  const options = '<option value="0">Nowa teczka</option>' + list.map(f => '<option value="' + f.id + '">' + esc(f.name) + ' (' + f.jobs.length + ')</option>').join('');
  if (target.dataset.sig !== options){ target.innerHTML = options; target.dataset.sig = options; target.value = list.some(f => String(f.id) === keep) ? keep : '0'; }
  const fresh = target.value === '0';
  name.hidden = !fresh;
  if (fresh && name.dataset.touched !== '1'){
    const first = [...picked].map(byId).find(Boolean);
    name.value = first ? (first.customer_name || '') : '';   // podpowiedź: klient pierwszego zaznaczonego zlecenia
  }
  $('#foldCount').textContent = picked.size ? 'Zaznaczono: ' + picked.size : 'Kliknij zlecenia, które mają trafić do teczki';
  go.textContent = fresh ? 'Utwórz teczkę' : 'Dodaj do teczki';
  go.disabled = !picked.size || (fresh && !name.value.trim());
}
$('#foldTarget').addEventListener('change', foldBar);
$('#foldName').addEventListener('input', e => { e.target.dataset.touched = '1'; foldBar(); });
$('#foldName').addEventListener('keydown', e => { if (e.key === 'Enter' && !$('#foldGo').disabled) $('#foldGo').click(); });
$('#foldDone').addEventListener('click', () => setPickMode(false));
$('#foldNone').addEventListener('click', () => { picked.clear(); pickBar(); $$('#board .ticket.picked').forEach(t => { t.classList.remove('picked'); $('.pick', t).checked = false; }); });
$('#foldAll').addEventListener('click', () => { $$('#board .ticket').filter(t => t.offsetParent).forEach(t => togglePick(t.dataset.id, t, true)); });
$('#foldGo').addEventListener('click', async e => {
  const ids = [...picked];
  if (!ids.length || e.currentTarget.disabled) return;
  const target = Number($('#foldTarget').value);
  e.currentTarget.disabled = true;
  const data = target ? await act('folder_add', {folder_id:target, order_ids:ids}) : await act('folder_create', {name:$('#foldName').value, order_ids:ids});
  if (!data) return foldBar();
  setPickMode(false);
  toast(data.message, data.folder_id ? [['Otwórz teczkę', () => { openFolder = data.folder_id; renamingFolder = false; render(); }]] : [], 10000);
});
$('#folders').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.id === 'folderBtn') return setPickMode(!(pickMode && pickKind === 'folder'), 'folder');
  if (b.dataset.folder) return setFolder(Number(b.dataset.folder));
  if (!openFolder) return;
  if (b.hasAttribute('data-fo-close')) return setFolder(openFolder);
  if (b.hasAttribute('data-fo-rename')){ renamingFolder = true; return renderFolders(); }
  if (b.hasAttribute('data-fo-cancel')){ renamingFolder = false; return renderFolders(); }
  if (b.hasAttribute('data-fo-move')){
    const stage = $('[data-fo-stage]', $('#folders')).value;
    if (!stage) return;
    b.disabled = true;
    act('folder_move', {folder_id:openFolder, stage}).then(data => { if (data) toast(data.message, [], 9000); renderFolders(); });
    return;
  }
  if (b.hasAttribute('data-fo-dissolve')){
    if (!dissolveAsk){ dissolveAsk = true; renderFolders(); setTimeout(() => { if (dissolveAsk){ dissolveAsk = false; renderFolders(); } }, 8000); return; }
    const id = openFolder;
    b.disabled = true;
    dissolveAsk = false;
    act('folder_dissolve', {folder_id:id}).then(data => { if (data){ openFolder = 0; renamingFolder = false; toast(data.message, [], 9000); } render(); });
  }
});
$('#folders').addEventListener('keydown', e => {
  if (e.key !== 'Escape' || !e.target.matches('[data-fo-name]')) return;
  e.target.blur(); renamingFolder = false; renderFolders();
});
$('#folders').addEventListener('change', e => {
  if (!e.target.matches('[data-fo-stage]')) return;
  const go = $('[data-fo-move]', $('#folders'));
  if (go) go.disabled = !e.target.value;
});
$('#folders').addEventListener('submit', e => {
  e.preventDefault();
  const input = $('[data-fo-name]', $('#folders'));
  if (!input || !openFolder) return;
  input.blur();   // inaczej renderFolders() pomija przerysowanie, bo w polu „ktoś pisze”
  const name = input.value, id = openFolder;
  renamingFolder = false;
  act('folder_rename', {folder_id:id, name}).then(data => {
    if (data) return toast(data.message);
    renamingFolder = true; renderFolders();   // odmowa (np. nazwa zajęta): zostajemy w polu, komunikat jest w toaście
  });
});

/* ---------- przeciąganie kart ---------- */
let drag = null, suppressClick = false;
const board = $('#board');
function startDrag(){
  const r = drag.el.getBoundingClientRect();
  drag.active = dragging = true;
  drag.ghost = drag.el.cloneNode(true);
  drag.ghost.classList.add('ghost');
  drag.ghost.style.width = r.width + 'px';
  document.body.appendChild(drag.ghost);
  drag.dx = drag.x - r.left; drag.dy = drag.y - r.top;
  drag.el.classList.add('src');
  placeGhost(drag.x, drag.y);
  if (drag.touch && navigator.vibrate) navigator.vibrate(15);
}
function placeGhost(x, y){ drag.ghost.style.left = (x - drag.dx) + 'px'; drag.ghost.style.top = (y - drag.dy) + 'px'; }
function clearMarks(){ $$('.drop-line').forEach(n => n.remove()); $$('.over').forEach(n => n.classList.remove('over')); }
function target(x, y){
  clearMarks(); drag.to = null;
  const hit = document.elementFromPoint(x, y); if (!hit) return;
  const tab = hit.closest('#tabs button');
  if (tab){ tab.classList.add('over'); drag.to = {stage:tab.dataset.stage, before:null}; return; }
  const lane = hit.closest('.lane'); if (!lane) return;
  lane.classList.add('over');
  const stack = $('.stack', lane);
  const before = $$('.ticket', stack).filter(c => c !== drag.el).find(c => { const r = c.getBoundingClientRect(); return y < r.top + r.height / 2; });
  const line = document.createElement('div'); line.className = 'drop-line';
  stack.insertBefore(line, before || null);
  drag.to = {stage:lane.dataset.stage, before:before ? before.dataset.id : null};
}
function endDrag(commit){
  if (!drag) return;
  clearTimeout(drag.timer);
  const d = drag; drag = null;
  if (!d.active) return;
  d.ghost.remove(); d.el.classList.remove('src'); clearMarks(); dragging = false;
  suppressClick = true; setTimeout(() => { suppressClick = false; }, 50);
  if (commit && d.to) move(d.id, d.to.stage, d.to.before); else render();
}
board.addEventListener('pointerdown', e => {
  const el = e.target.closest('.ticket');
  if (pickMode || !el || e.button !== 0 || e.target.closest('button:not(.name)') || !canMove(byId(el.dataset.id))) return;
  drag = {el, id:el.dataset.id, x:e.clientX, y:e.clientY, touch:e.pointerType !== 'mouse', active:false, to:null};
  if (drag.touch) drag.timer = setTimeout(() => { if (drag) startDrag(); }, 350);
});
window.addEventListener('pointermove', e => {
  if (!drag) return;
  if (!drag.active){
    if (!drag.el.isConnected){ drag = null; return; }   // tablica przerysowała się pod palcem
    const dist = Math.hypot(e.clientX - drag.x, e.clientY - drag.y);
    if (drag.touch){ if (dist > 10) endDrag(false); return; }
    if (dist < 6) return;
    startDrag();
  }
  placeGhost(e.clientX, e.clientY); target(e.clientX, e.clientY);
  if (e.clientX > innerWidth - 50) board.scrollLeft += 16; else if (e.clientX < 50) board.scrollLeft -= 16;
  if (e.clientY > innerHeight - 60) scrollBy(0, 12); else if (e.clientY < 60) scrollBy(0, -12);
});
window.addEventListener('pointerup', () => endDrag(true));
window.addEventListener('pointercancel', () => endDrag(false));
window.addEventListener('touchmove', e => { if (drag && drag.active) e.preventDefault(); }, {passive:false});
board.addEventListener('contextmenu', e => { if (drag) e.preventDefault(); });
board.addEventListener('click', e => {
  if (suppressClick) return;
  const el = e.target.closest('.ticket'); if (!el) return;
  if (pickMode){ if (e.target.classList.contains('pick')) togglePick(el.dataset.id, el, e.target.checked); else togglePick(el.dataset.id, el); return; }
  const id = el.dataset.id, button = e.target.closest('[data-act]');
  const action = button ? button.dataset.act : 'open';
  if (action === 'open') return openDrawer(id);
  if (action === 'take') return take(id);
  if (action === 'folder') return setFolder(Number(el.dataset.folderId));
  if (action === 'done') return move(id, 'done');
  const j = byId(id);
  const next = STAGES[STAGES.findIndex(s => s[0] === j.stage) + 1];
  if (action === 'next' && next) move(id, next[0]);
});

/* ---------- zaznaczanie i usuwanie wielu zleceń ---------- */
function purgeMany(ids){
  return act('purge_many', {order_ids:ids}).then(data => { if (data) toast(data.message, [], 12000); return data; });
}
function pickBar(){
  const deleting = pickMode && pickKind === 'delete', grouping = pickMode && pickKind === 'folder';
  $('#selbar').hidden = !deleting;
  $('#foldbar').hidden = !grouping;
  document.body.classList.toggle('selecting', pickMode);
  $('#selectBtn').setAttribute('aria-pressed', String(deleting));
  const folderButton = $('#folderBtn'); if (folderButton) folderButton.setAttribute('aria-pressed', String(grouping));
  if (grouping) foldBar();
  $('#selCount').textContent = picked.size ? 'Zaznaczono: ' + picked.size : 'Kliknij zlecenia, które chcesz usunąć';
  const del = $('#selDelete');
  del.disabled = !picked.size;
  del.textContent = 'Usuń zaznaczone…';
  delete del.dataset.sure;
}
function setPickMode(on, kind = 'delete'){
  pickKind = kind;
  pickMode = !!(on && S.me && (kind === 'folder' ? S.me.can_act : S.me.can_all));
  if (!pickMode) picked.clear();
  if (pickMode && kind === 'folder'){ const name = $('#foldName'); name.dataset.touched = ''; name.value = ''; }
  pickBar(); renderBoard(); renderFolders();
}
function togglePick(id, el, state){
  const on = state === undefined ? !picked.has(id) : state;
  if (on) picked.add(id); else picked.delete(id);
  if (el){ el.classList.toggle('picked', on); const c = $('.pick', el); if (c) c.checked = on; }
  pickBar();
}
$('#selectBtn').addEventListener('click', () => setPickMode(!(pickMode && pickKind === 'delete'), 'delete'));
$('#selDone').addEventListener('click', () => setPickMode(false));
$('#selNone').addEventListener('click', () => { picked.clear(); pickBar(); $$('#board .ticket.picked').forEach(t => { t.classList.remove('picked'); $('.pick', t).checked = false; }); });
$('#selAll').addEventListener('click', () => {
  $$('#board .ticket').filter(t => t.offsetParent).forEach(t => togglePick(t.dataset.id, t, true));   // tylko to, co widać (na telefonie: bieżący etap)
});
$('#selDelete').addEventListener('click', e => {
  const b = e.currentTarget;
  if (!picked.size || b.disabled) return;
  if (!b.dataset.sure){ b.dataset.sure = '1'; b.textContent = 'Na pewno usunąć ' + picked.size + ' na stałe? Nie da się cofnąć.'; return; }
  b.disabled = true;
  const ids = [...picked];
  purgeMany(ids).then(data => { if (data){ setPickMode(false); } else { pickBar(); } });
});

/* ---------- oś dnia ---------- */
const axis = $('#axis');
let flagDrag = null;
const timeAt = px => view.start + (px - view.lead) / (view.width - view.tail - view.lead) * (view.end - view.start);
axis.addEventListener('pointerdown', e => {
  const el = e.target.closest('.flag'); if (!el || e.button !== 0) return;
  const j = byId(el.dataset.id); if (!j) return;
  if (!j.can_edit) return;
  e.preventDefault();
  flagDrag = {el, id:j.id, x:e.clientX, left:parseFloat(el.style.left), moved:false, t:null};
  dragging = true;
  el.setPointerCapture(e.pointerId);
});
axis.addEventListener('pointermove', e => {
  if (!flagDrag) return;
  const dx = e.clientX - flagDrag.x;
  if (!flagDrag.moved && Math.abs(dx) < 5) return;
  flagDrag.moved = true; flagDrag.el.classList.add('dragging');
  const px = Math.max(view.lead, Math.min(view.width - view.tail, flagDrag.left + dx));
  flagDrag.t = Math.round(timeAt(px) / (15 * MIN)) * 15 * MIN;
  flagDrag.el.style.left = px + 'px';
  $('b', flagDrag.el).textContent = hm(flagDrag.t);
});
axis.addEventListener('pointerup', () => {
  if (!flagDrag) return;
  const d = flagDrag; flagDrag = null; dragging = false;
  if (!d.moved) return openDrawer(d.id);
  setDue(d.id, d.t);
  render();
});
axis.addEventListener('pointercancel', () => { flagDrag = null; dragging = false; render(); });
axis.addEventListener('click', e => {
  const el = e.target.closest('.flag');
  const j = el && byId(el.dataset.id);
  if (j && !j.can_edit) openDrawer(j.id);
});
axis.addEventListener('keydown', e => {
  const el = e.target.closest('.flag'); if (!el) return;
  const id = el.dataset.id, j = byId(id);
  if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); return openDrawer(id); }
  if (!j || !j.can_edit || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
  e.preventDefault();
  setDue(id, j.due + (e.key === 'ArrowRight' ? 15 : -15) * MIN);
});

/* ---------- ostrzeżenia: czas odbioru i po terminie ---------- */
const TITLE = document.title;
let acked = store.get('d24_board_acked', []);
const announced = new Set();
let audio = null, owedSound = null, alarmHtml = '';
const alarmKey = a => a.j.id + '|' + a.p + '|' + a.j.due;
function alarmList(){
  return S.jobs.map(j => ({j, p:phase(j)}))
    .filter(a => (a.p === 'pickup' || a.p === 'late') && !acked.includes(alarmKey(a)))
    .sort((a, b) => ((a.p === 'late') - (b.p === 'late')) || (b.j.due - a.j.due));
}
function beep(kind){
  if (ui.sound === false) return;
  if (!audio || audio.state !== 'running'){ owedSound = kind; return; }   // przeglądarka gra dopiero po pierwszym kliknięciu
  (kind === 'late' ? [392, 392, 392] : [660, 880, 660]).forEach((frequency, i) => {
    const osc = audio.createOscillator(), gain = audio.createGain(), at = audio.currentTime + i * .28;
    osc.frequency.value = frequency;
    gain.gain.setValueAtTime(.0001, at);
    gain.gain.exponentialRampToValueAtTime(.3, at + .02);
    gain.gain.exponentialRampToValueAtTime(.0001, at + .22);
    osc.connect(gain); gain.connect(audio.destination);
    osc.start(at); osc.stop(at + .25);
  });
}
function unlockAudio(){
  const Context = window.AudioContext || window.webkitAudioContext;
  if (!Context) return;
  if (!audio) audio = new Context();
  const play = () => { if (owedSound){ const kind = owedSound; owedSound = null; if (alarmList().length) beep(kind); } };
  if (audio.state === 'suspended') audio.resume().then(play).catch(() => {}); else play();
}
function notify(a){
  try {
    if (!window.Notification || Notification.permission !== 'granted' || !document.hidden) return;
    const note = new Notification(a.p === 'late' ? 'Po terminie' : 'Czas odbioru', {body:label(a.j) + ', ' + when(a.j.due), tag:alarmKey(a)});
    note.onclick = () => { window.focus(); openDrawer(a.j.id); note.close(); };
  } catch (e) { /* np. Android: powiadomienia tylko przez aplikację */ }
}
function renderAlarms(){
  if (!S.me) return;
  const list = alarmList();
  const fresh = list.filter(a => !announced.has(alarmKey(a)));
  fresh.forEach(a => { announced.add(alarmKey(a)); notify(a); });
  if (fresh.length) beep(fresh.some(a => a.p === 'pickup') ? 'pickup' : 'late');
  // Otwarta karta zasłania pasek alarmów, więc wtedy mówimy dymkiem.
  if (fresh.length && openId) toast((fresh[0].p === 'late' ? 'Po terminie: ' : 'Czas odbioru: ') + label(fresh[0].j) + (fresh.length > 1 ? ' (+' + (fresh.length - 1) + ')' : ''), [['Otwórz', () => openDrawer(fresh[0].j.id)]], 15000);
  document.title = list.length ? '(' + list.length + '!) ' + TITLE : TITLE;
  const html = list.slice(0, 3).map(a => '<div class="alarm ' + a.p + '" data-id="' + esc(a.j.id) + '"><strong>' + (a.p === 'late' ? 'Po terminie' : 'Czas odbioru!') + '</strong>' +
      '<span>' + esc([[a.j.number, a.j.display_title].filter(Boolean).join(' '), a.j.customer_name, when(a.j.due), STAGE_NAME[a.j.stage].toLowerCase()].filter(Boolean).join(', ')) + '</span>' +
      '<button type="button" data-alarm-open>Otwórz</button><button type="button" data-alarm-ok>Rozumiem</button></div>').join('') +
    (list.length > 3 ? '<div class="alarm more"><span>i jeszcze ' + (list.length - 3) + '</span><button type="button" data-alarm-all>Rozumiem wszystkie</button></div>' : '');
  const el = $('#alarms');
  el.hidden = !list.length;
  if (html !== alarmHtml){ alarmHtml = html; el.innerHTML = html; }   // bez zbędnego przerysowania, żeby nie gubić kliknięć
}
function acknowledge(list){
  acked = acked.concat(list.map(alarmKey)).slice(-500);
  store.set('d24_board_acked', acked);
  renderAlarms();
}
function renderSound(){
  $('#soundBtn').textContent = 'Dźwięk: ' + (ui.sound === false ? 'wył.' : 'wł.');
  $('#notifyBtn').hidden = !(window.Notification && Notification.permission === 'default' && window.isSecureContext);
}
$('#alarms').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.hasAttribute('data-alarm-all')) return acknowledge(alarmList());
  const id = b.closest('.alarm').dataset.id;
  if (b.hasAttribute('data-alarm-open')){ if (openId !== id) openDrawer(id); return; }
  acknowledge(alarmList().filter(a => a.j.id === id));
});
$('#soundBtn').addEventListener('click', () => {
  ui.sound = ui.sound === false; saveUi(); renderSound(); unlockAudio();
  if (ui.sound) setTimeout(() => beep('pickup'), 150);
});
$('#notifyBtn').addEventListener('click', () => { Promise.resolve(Notification.requestPermission()).then(renderSound, renderSound); });
document.addEventListener('pointerdown', unlockAudio, true);
document.addEventListener('keydown', unlockAudio, true);
renderSound();
setInterval(renderAlarms, 5000);
// W tle też pytamy serwer (rzadziej), żeby alarm nie dotyczył zlecenia, które ktoś już skończył.
setInterval(() => { if (document.hidden && S.me && !pending && !sessionOver) refresh().catch(() => {}); }, 60000);

/* ---------- reszta ---------- */
$('#tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; ui.tab = b.dataset.stage; saveUi(); renderBoard(); });
$('#filter').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; ui.filter = b.dataset.f; saveUi(); render(); });
$('#search').addEventListener('input', e => { query = e.target.value; render(); });
$('#newBtn').addEventListener('click', () => openDrawer('new'));
$('#importBtn').addEventListener('click', () => openDrawer('import'));
$('#archiveBtn').addEventListener('click', () => openDrawer('archive'));
$('#settingsBtn').addEventListener('click', () => openDrawer('settings'));
$('#filesBanner').addEventListener('click', async e => {
  if (e.target.closest('[data-hide]')){ ui.hideFilesBanner = true; saveUi(); renderBanner(); return; }
  if (e.target.closest('[data-keep]')){ const data = await act('settings', {keep_files:true}); if (data) toast(data.message + ' Pamiętaj o polityce prywatności.', [], 10000); }
});
$('#reloadBtn').addEventListener('click', () => location.reload());
$('#shade').addEventListener('click', () => closeDrawer());
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape') return;
  if (drag) return endDrag(false);
  if (openId) closeDrawer();
});
let resizeTimer;
window.addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => { if (!dragging && S.me) renderAxis(); }, 150); });

const poll = () => { if (!document.hidden && !pending && !dragging && !sessionOver) sync(); };
setInterval(poll, 12000);
setInterval(() => { render(); if (detail && openId === detail.id && $('#zWork', box)) { $('#zWork', box).textContent = worked(detail); $('#zClock', box).innerHTML = zoneClock(detail); } }, 30000);
document.addEventListener('visibilitychange', poll);

refresh().then(() => {
  const marker = $('.now');
  if (marker) $('#axisScroll').scrollLeft = Math.max(0, parseFloat(marker.style.left) - $('#axisScroll').clientWidth / 3);
  // ?order=… otwiera kartę zlecenia (np. z aplikacji Wizualki)
  const want = new URLSearchParams(location.search).get('order');
  if (want){
    history.replaceState(null, '', location.pathname);
    if (!['new','import','archive','settings'].includes(want)) openDrawer(want);
  }
}).catch(e => { $('#board').innerHTML = '<p class="empty">' + esc(e.message) + ' Odśwież stronę.</p>'; });
})();
