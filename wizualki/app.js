/* Druk24 Wizualki — aplikacja: lista wizualizacji, szczegóły z odpowiedziami klientów, edytor i wysyłka. */
(function () {
  'use strict';

  var MAX_JPEG = 1800000;          // docelowy rozmiar JPG (wiele hostingów ma limit pliku 2 MB)
  var MAX_JPEG_RETRY = 900000;     // gdy serwer i tak odrzuci
  var MAX_SPEC = 3400000;
  var POLL_MS = 40000;
  var STATUS = { draft: 'Szkic', sent: 'Czeka na klienta', approved: 'Zaakceptowana', changes: 'Poprawki' };

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var state = { me: null, csrf: '', proofs: [], filter: 'all', q: '', current: null, viewVersion: 0, mode: 'empty', editor: null, editing: null, kind: 'tshirt', dirty: false, file: null, swatches: [], loaded: false };
  var view = $('#view'), layout = $('#layout'), plist = $('#plist');

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  function fmt(iso) {
    if (!iso) return '';
    var d = new Date(iso), now = new Date();
    var opt = { day: 'numeric', month: 'numeric', hour: '2-digit', minute: '2-digit' };
    if (d.getFullYear() !== now.getFullYear()) opt.year = 'numeric';
    return d.toLocaleString('pl-PL', opt);
  }

  function toast(message, isError) {
    var el = document.createElement('div');
    el.className = 'toast' + (isError ? ' err' : '');
    el.textContent = message;
    $('#toasts').appendChild(el);
    setTimeout(function () { el.remove(); }, isError ? 7000 : 3800);
  }

  function showBanner(html) {
    var b = $('#banner');
    b.innerHTML = html || '';
    b.hidden = !html;
  }

  // ---------- komunikacja z serwerem ----------
  function parse(response) {
    return response.json().catch(function () { return { success: false, message: 'Błąd serwera (' + response.status + ').' }; })
      .then(function (json) { json._status = response.status; return json; });
  }

  function get(action, params) {
    var qs = 'action=' + encodeURIComponent(action);
    Object.keys(params || {}).forEach(function (k) { qs += '&' + encodeURIComponent(k) + '=' + encodeURIComponent(params[k]); });
    return fetch('api.php?' + qs, { credentials: 'same-origin', cache: 'no-store' }).then(parse).then(function (json) {
      if (json._status === 401) sessionExpired();
      return json;
    }, function () { return { success: false, message: 'Brak połączenia z serwerem.' }; });
  }

  /** body: obiekt (JSON) albo FormData; token CSRF dokładamy sami i odnawiamy raz, gdy wygasł. */
  function post(body, retried) {
    var isForm = body instanceof FormData;
    if (isForm) body.set('csrf', state.csrf); else body.csrf = state.csrf;
    return fetch('api.php', {
      method: 'POST', credentials: 'same-origin',
      headers: isForm ? undefined : { 'Content-Type': 'application/json' },
      body: isForm ? body : JSON.stringify(body)
    }).then(parse, function () { return { success: false, message: 'Brak połączenia z serwerem.' }; }).then(function (json) {
      if (json._status === 401) sessionExpired();
      if (json.csrf_expired && !retried) {
        return loadList(true).then(function () { return post(body, true); });
      }
      return json;
    });
  }

  function sessionExpired() {
    showBanner('Sesja wygasła. <a href="../staff-login.php">Zaloguj się ponownie</a> i odśwież tę stronę.');
  }

  // ---------- lista ----------
  function visibleProofs() {
    var q = state.q.trim().toLowerCase();
    return state.proofs.filter(function (p) {
      if (state.filter === 'draft' && p.status !== 'draft') return false;
      if (state.filter === 'sent' && p.status !== 'sent') return false;
      if (state.filter === 'answered' && p.status !== 'approved' && p.status !== 'changes') return false;
      if (!q) return true;
      return [p.title, p.customer_name, p.customer_email, p.order_ref].join(' ').toLowerCase().indexOf(q) >= 0;
    });
  }

  function renderList() {
    var list = visibleProofs();
    if (!list.length) {
      plist.innerHTML = '<li class="empty">' + (state.proofs.length ? 'Nic nie pasuje do filtra.' : 'Nie ma jeszcze żadnej wizualizacji. Zacznij od „Nowa wizualizacja koszulek”.') + '</li>';
      return;
    }
    var currentId = state.current ? state.current.id : 0;
    plist.innerHTML = list.map(function (p) {
      var who = p.customer_name || p.customer_email || 'bez klienta';
      var when = p.status === 'draft' ? p.updated_at : (p.responded_at || p.sent_at || p.updated_at);
      return '<li><button class="item" data-id="' + p.id + '"' + (p.id === currentId && state.mode !== 'empty' ? ' aria-current="true"' : '') + '>'
        + '<img class="thumb" loading="lazy" alt="" src="image.php?id=' + p.id + '&v=' + p.version + '">'
        + '<span><div class="t">' + (p.unseen ? '<i class="dot" title="Nowa odpowiedź klienta"></i>' : '') + esc(p.title) + '</div>'
        + '<div class="s">' + esc(who) + '</div>'
        + '<div><span class="pill st-' + esc(p.status) + '">' + esc(STATUS[p.status] || p.status) + '</span> <span class="s">' + esc(fmt(when)) + '</span></div></span></button></li>';
    }).join('');
  }

  function updateTitle() {
    var n = state.proofs.filter(function (p) { return p.unseen; }).length;
    document.title = (n ? '(' + n + ') ' : '') + 'Druk24 Wizualki';
  }

  function loadList(quiet) {
    return get('list').then(function (json) {
      if (!json.success) {
        if (!quiet && json._status !== 401) showBanner(esc(json.message));
        return;
      }
      var before = {};
      state.proofs.forEach(function (p) { before[p.id] = p.unseen; });
      state.me = json.me;
      state.csrf = json.csrf;
      state.proofs = json.proofs;
      $('#meName').textContent = json.me.name;
      showBanner(json.files_ok ? '' : esc(json.files_error));
      if (state.loaded) {
        json.proofs.forEach(function (p) {
          if (p.unseen && !before[p.id] && !(state.current && state.current.id === p.id && state.mode === 'detail')) {
            toast('Klient odpowiedział: ' + p.title + (p.status === 'approved' ? ' (zaakceptowano)' : ' (uwagi)'));
          }
        });
      }
      state.loaded = true;
      renderList();
      updateTitle();
    });
  }

  // ---------- szczegóły ----------
  function setMode(mode) {
    state.mode = mode;
    layout.dataset.view = mode === 'empty' ? 'list' : 'view';
  }

  function showEmpty() {
    destroyEditor();
    state.current = null;
    setMode('empty');
    view.innerHTML = '<div class="panel empty"><p>Wybierz wizualizację z listy albo utwórz nową.</p></div>';
    history.replaceState(null, '', location.pathname);
    renderList();
  }

  function openProof(id) {
    return get('detail', { id: id }).then(function (json) {
      if (!json.success) {
        toast(json.message || 'Nie udało się otworzyć wizualizacji.', true);
        return;
      }
      destroyEditor();
      state.current = json.proof;
      state.viewVersion = json.proof.version;
      var row = state.proofs.filter(function (p) { return p.id === id; })[0];
      if (row) row.unseen = false;
      setMode('detail');
      renderDetail();
      renderList();
      updateTitle();
      history.replaceState(null, '', '?id=' + id);
    });
  }

  function latestVersion(p) {
    return p.versions[p.versions.length - 1];
  }

  function renderDetail() {
    var p = state.current;
    var last = latestVersion(p);
    var shown = p.versions.filter(function (v) { return v.version === state.viewVersion; })[0] || last;
    var answer = '';
    if (last.response) {
      var ok = last.response === 'ok';
      answer = '<div class="answer' + (ok ? '' : ' changes') + '"><strong>' + (ok ? 'Klient zaakceptował wersję ' + last.version : 'Klient prosi o poprawki (wersja ' + last.version + ')') + '</strong>'
        + esc(fmt(last.responded_at)) + (last.response_name ? ' · podpisał(a): ' + esc(last.response_name) : '')
        + (last.response_comment ? '<div class="quote">' + esc(last.response_comment) + '</div>' : '') + '</div>';
    } else if (p.status === 'sent') {
      answer = '<div class="answer changes"><strong>Czeka na odpowiedź klienta</strong>Wysłano ' + esc(fmt(last.sent_at)) + (last.send_count > 1 ? ' (' + last.send_count + '×)' : '') + '.</div>';
    }
    var canSend = !last.response && p.customer_email !== '';
    var sendLabel = last.sent_at ? 'Wyślij ponownie' : 'Wyślij do klienta';
    var versions = p.versions.slice().reverse().map(function (v) {
      var status = !v.sent_at ? 'szkic, nie wysłano' : 'wysłano ' + fmt(v.sent_at) + (v.send_count > 1 ? ' (' + v.send_count + '×)' : '');
      var reply = v.response ? '<br><strong>' + (v.response === 'ok' ? 'Zaakceptowana' : 'Uwagi klienta') + '</strong> · ' + esc(fmt(v.responded_at))
        + (v.response_comment ? '<div class="q">' + esc(v.response_comment) + '</div>' : '') : '';
      var history = v.log && v.log.length > 1 ? '<div class="muted">Odpowiedź zmieniana ' + (v.log.length - 1) + '×</div>' : '';
      return '<li' + (v.version === shown.version ? ' aria-current="true"' : '') + '><img data-ver="' + v.version + '" alt="Wersja ' + v.version + '" loading="lazy" src="image.php?id=' + p.id + '&v=' + v.version + '">'
        + '<div><strong>Wersja ' + v.version + '</strong> · ' + esc(v.created_by || '') + ' · ' + esc(status) + reply + history + '</div></li>';
    }).join('');
    view.innerHTML = '<div class="panel">'
      + '<div class="dhead"><button class="back plain" data-act="back">← Lista</button><h1>' + esc(p.title) + '</h1><span class="pill st-' + esc(p.status) + '">' + esc(STATUS[p.status] || p.status) + '</span></div>'
      + '<p class="dmeta">' + (p.customer_name || p.customer_email ? 'Klient: ' + esc(p.customer_name) + (p.customer_email ? ' &lt;' + esc(p.customer_email) + '&gt;' : '') : 'Klient: nie podano')
      + (p.order_ref ? ' · Zlecenie: ' + esc(p.order_ref) : '') + ' · wersja ' + shown.version + ' z ' + p.versions.length + '</p>'
      + answer
      + '<a class="dimg" href="image.php?id=' + p.id + '&v=' + shown.version + '" target="_blank" rel="noopener"><img alt="Wizualizacja, wersja ' + shown.version + '" src="image.php?id=' + p.id + '&v=' + shown.version + '"></a>'
      + '<div class="dactions">'
      + '<button class="primary" data-act="send"' + (canSend ? '' : ' disabled') + ' title="' + (last.response ? 'Klient już odpowiedział. Zapisz nową wersję, żeby wysłać ją ponownie.' : (p.customer_email ? '' : 'Najpierw wpisz adres e-mail klienta (Edytuj)')) + '">' + sendLabel + '</button>'
      + '<button data-act="edit">' + (last.sent_at ? 'Popraw (nowa wersja)' : 'Edytuj') + '</button>'
      + '<button data-act="copy">Kopiuj link dla klienta</button>'
      + '<a class="button" style="border:1px solid var(--rule)" href="image.php?id=' + p.id + '&v=' + shown.version + '&dl=1">Pobierz JPG</a>'
      + '<button class="danger" data-act="delete">Usuń</button></div>'
      + '<h2>Wersje</h2><ul class="vers">' + versions + '</ul></div>';
  }

  // ---------- edytor ----------
  function destroyEditor() {
    if (state.editor) {
      state.editor.destroy();
      state.editor = null;
    }
    state.file = null;
    state.dirty = false;
  }

  function confirmLeave() {
    return state.mode !== 'editor' || !state.dirty || confirm('Masz niezapisane zmiany w wizualizacji. Porzucić je?');
  }

  function fieldVal(id) { return $('#' + id).value.trim(); }

  function openEditor(kind, proof) {
    destroyEditor();
    state.kind = proof ? proof.kind : kind;
    state.editing = proof || null;
    state.dirty = !proof;
    setMode('editor');
    var last = proof ? latestVersion(proof) : null;
    var heading = proof ? (last.sent_at ? 'Nowa wersja: ' + proof.title : 'Edycja: ' + proof.title) : (state.kind === 'tshirt' ? 'Nowa wizualizacja koszulek' : 'Nowa wizualizacja z gotowego obrazu');
    view.innerHTML = '<div class="panel"><div class="dhead"><button class="back plain" data-act="back">← Lista</button><h1>' + esc(heading) + '</h1></div>'
      + '<div class="fields">'
      + '<label>Nazwa wizualizacji<input id="fTitle" maxlength="190" placeholder="np. Koszulki Kinderland" value="' + esc(proof ? proof.title : '') + '"></label>'
      + '<label>Klient (imię lub firma)<input id="fName" maxlength="120" value="' + esc(proof ? proof.customer_name : '') + '"></label>'
      + '<label>E-mail klienta<input id="fEmail" type="email" maxlength="190" value="' + esc(proof ? proof.customer_email : '') + '"></label>'
      + '<label>Numer zlecenia (nieobowiązkowo)<input id="fRef" maxlength="64" value="' + esc(proof ? proof.order_ref : '') + '"></label></div>'
      + (state.kind === 'tshirt'
        ? '<div id="edHost"></div>'
        : '<div class="drop" id="dropImg"><p>' + (proof ? 'Aktualny obraz zostanie zastąpiony nową wersją, jeśli wybierzesz plik.' : 'Wybierz gotową wizualizację (JPG, PNG lub WebP).') + '</p><img id="imgPreview" alt="" hidden><button type="button" data-act="pick">Wybierz plik</button><input type="file" id="imgFile" accept="image/*" hidden></div>')
      + '<div class="eactions"><button class="primary" data-act="save">Zapisz</button><button data-act="saveSend">Zapisz i wyślij…</button><button class="plain" data-act="cancel">Anuluj</button><span class="status" id="eStatus"></span></div></div>';
    if (state.kind === 'tshirt') {
      state.editor = D24Editor.create({
        root: $('#edHost'), assetBase: 'assets/', swatches: state.swatches,
        onChange: function () { state.dirty = true; },
        onError: function (e) { toast(e.message || String(e), true); }
      });
      if (proof && proof.spec) {
        try { state.editor.load(JSON.parse(proof.spec)); } catch (e) { toast('Nie udało się wczytać nadruku do edycji. Zaczynasz od pustej koszulki.', true); }
      }
      state.dirty = !proof;
      if (!proof) $('#fTitle').focus();
    }
    renderList();
  }

  function setStatus(text) {
    var el = $('#eStatus');
    if (el) el.textContent = text || '';
  }

  function buildForm(imageBlob, specJson) {
    var fd = new FormData();
    fd.append('action', 'save');
    fd.append('id', state.editing ? String(state.editing.id) : '0');
    fd.append('title', fieldVal('fTitle'));
    fd.append('customer_name', fieldVal('fName'));
    fd.append('customer_email', fieldVal('fEmail'));
    fd.append('order_ref', fieldVal('fRef'));
    fd.append('kind', state.kind);
    if (specJson) fd.append('spec', specJson);
    if (imageBlob) fd.append('image', imageBlob, 'wizualizacja.jpg');
    return fd;
  }

  function makeImage(maxBytes) {
    if (state.kind === 'tshirt') {
      return state.editor.exportBlob(maxBytes).then(function (blob) {
        return { blob: blob, spec: JSON.stringify(state.editor.getSpec()) };
      });
    }
    return D24Editor.imageToBlob(state.file, maxBytes).then(function (blob) { return { blob: blob, spec: '' }; });
  }

  function save(thenSend) {
    if (!fieldVal('fTitle')) {
      toast('Wpisz nazwę wizualizacji.', true);
      $('#fTitle').focus();
      return;
    }
    var needImage = !state.editing || state.dirty;
    if (state.kind === 'image' && needImage && !state.file) {
      if (!state.editing) { toast('Wybierz plik z wizualizacją.', true); return; }
      needImage = false;
    }
    if (state.kind === 'tshirt' && needImage && !state.editor.hasContent() && !confirm('Na koszulkach nie ma jeszcze żadnego nadruku. Zapisać mimo to?')) return;
    if (state.kind === 'tshirt' && needImage && state.editor.specBytes() > MAX_SPEC) {
      toast('Wgrane grafiki są razem zbyt duże. Usuń największe albo zmniejsz je.', true);
      return;
    }
    var buttons = view.querySelectorAll('.eactions button');
    buttons.forEach(function (b) { b.disabled = true; });
    setStatus(needImage ? 'Przygotowuję obraz…' : 'Zapisuję…');
    var attempt = function (maxBytes, retry) {
      var prepared = needImage ? makeImage(maxBytes) : Promise.resolve({ blob: null, spec: '' });
      return prepared.then(function (img) {
        if (img.blob && img.blob.size > 11500000) throw new Error('Obraz jest za duży nawet po kompresji.');
        setStatus('Zapisuję…');
        return post(buildForm(img.blob, img.spec));
      }).then(function (json) {
        if (!json.success && json._status === 413 && needImage && !retry) return attempt(MAX_JPEG_RETRY, true);
        return json;
      });
    };
    attempt(MAX_JPEG, false).then(function (json) {
      if (!json.success) throw new Error(json.message || 'Nie udało się zapisać.');
      state.dirty = false;
      toast(json.message || 'Zapisano.');
      return loadList(true).then(function () { return openProof(json.id); }).then(function () { if (thenSend) openSend(); });
    }).catch(function (error) {
      toast(error.message || 'Nie udało się zapisać.', true);
      buttons.forEach(function (b) { b.disabled = false; });
      setStatus('');
    });
  }

  // ---------- wysyłka ----------
  var dlg = $('#sendDlg');

  function defaultMessage(p) {
    var last = latestVersion(p);
    var noun = p.kind === 'tshirt' ? 'wizualizację koszulek' : 'wizualizację';
    var intro = last.version > 1 ? 'Przesyłam poprawioną ' + noun + ' do akceptacji, proszę o potwierdzenie.' : 'Przesyłam ' + noun + ' do akceptacji, proszę o potwierdzenie.';
    return 'Dzień dobry,\n\n' + intro + '\n\nPozdrawiam,\n' + (state.me ? state.me.name : '');
  }

  function openSend() {
    var p = state.current;
    if (!p) return;
    var last = latestVersion(p);
    $('#sendTo').value = p.customer_email || '';
    $('#sendSubject').value = last.subject || ('Wizualizacja do akceptacji – ' + p.title);
    $('#sendMessage').value = last.message || defaultMessage(p);
    $('#sendThumb').src = 'image.php?id=' + p.id + '&v=' + last.version;
    $('#sendError').hidden = true;
    $('#sendGo').disabled = false;
    $('#sendGo').textContent = last.sent_at ? 'Wyślij ponownie' : 'Wyślij';
    if (typeof dlg.showModal === 'function') dlg.showModal(); else dlg.setAttribute('open', '');
    $('#sendTo').focus();
  }

  function closeSend() {
    if (typeof dlg.close === 'function') dlg.close(); else dlg.removeAttribute('open');
  }

  function sendError(message) {
    var el = $('#sendError');
    el.textContent = message;
    el.hidden = false;
    $('#sendGo').disabled = false;
  }

  $('#sendCancel').addEventListener('click', closeSend);
  $('#sendForm').addEventListener('submit', function (e) {
    e.preventDefault();
    var p = state.current;
    if (!p) return;
    var email = $('#sendTo').value.trim();
    $('#sendGo').disabled = true;
    $('#sendError').hidden = true;
    var prep = email === p.customer_email ? Promise.resolve({ success: true }) : post({ action: 'save', id: p.id, title: p.title, customer_name: p.customer_name, customer_email: email, order_ref: p.order_ref, kind: p.kind });
    prep.then(function (json) {
      if (!json.success) throw new Error(json.message);
      return post({ action: 'send', id: p.id, subject: $('#sendSubject').value, message: $('#sendMessage').value });
    }).then(function (json) {
      if (!json.success) throw new Error(json.message);
      closeSend();
      toast(json.message);
      return loadList(true).then(function () { return openProof(p.id); });
    }).catch(function (error) { sendError(error.message || 'Nie udało się wysłać.'); });
  });

  // ---------- zdarzenia ----------
  view.addEventListener('click', function (e) {
    var t = e.target.closest('[data-act]');
    var img = e.target.closest('[data-ver]');
    if (img && state.current) {
      state.viewVersion = Number(img.dataset.ver);
      renderDetail();
      return;
    }
    if (!t) return;
    var act = t.dataset.act;
    var p = state.current;
    if (act === 'back') {
      if (!confirmLeave()) return;
      showEmpty();
    } else if (act === 'send') {
      openSend();
    } else if (act === 'edit') {
      openEditor(p.kind, p);
    } else if (act === 'copy') {
      var done = function () { toast('Link skopiowany.'); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(p.url).then(done, function () { prompt('Skopiuj link:', p.url); });
      else prompt('Skopiuj link:', p.url);
    } else if (act === 'delete') {
      if (!confirm('Usunąć wizualizację „' + p.title + '” razem ze wszystkimi wersjami? Tego nie da się cofnąć.')) return;
      post({ action: 'delete', id: p.id }).then(function (json) {
        toast(json.message, !json.success);
        if (json.success) loadList(true).then(showEmpty);
      });
    } else if (act === 'save') {
      save(false);
    } else if (act === 'saveSend') {
      if (!fieldVal('fEmail')) { toast('Wpisz adres e-mail klienta, żeby wysłać wizualizację.', true); $('#fEmail').focus(); return; }
      save(true);
    } else if (act === 'cancel') {
      if (!confirmLeave()) return;
      if (state.editing) openProof(state.editing.id); else showEmpty();
    } else if (act === 'pick') {
      $('#imgFile').click();
    }
  });

  view.addEventListener('change', function (e) {
    if (e.target.id !== 'imgFile' || !e.target.files.length) return;
    var file = e.target.files[0];
    if (!/^image\//.test(file.type)) { toast('To nie jest plik graficzny.', true); return; }
    state.file = file;
    state.dirty = true;
    var preview = $('#imgPreview');
    preview.src = URL.createObjectURL(file);
    preview.hidden = false;
  });

  plist.addEventListener('click', function (e) {
    var item = e.target.closest('.item');
    if (!item || !confirmLeave()) return;
    openProof(Number(item.dataset.id));
  });

  $('#search').addEventListener('input', function (e) { state.q = e.target.value; renderList(); });
  $('#filter').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    state.filter = b.dataset.f;
    Array.prototype.forEach.call($('#filter').children, function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    renderList();
  });
  $('#newTshirt').addEventListener('click', function () { if (confirmLeave()) openEditor('tshirt', null); });
  $('#newImage').addEventListener('click', function () { if (confirmLeave()) openEditor('image', null); });
  window.addEventListener('beforeunload', function (e) {
    if (state.mode === 'editor' && state.dirty) { e.preventDefault(); e.returnValue = ''; }
  });

  // ---------- start ----------
  fetch('swatches.json', { cache: 'no-cache' }).then(function (r) { return r.json(); }).catch(function () { return []; }).then(function (list) {
    state.swatches = list;
    return loadList(false);
  }).then(function () {
    var id = Number(new URLSearchParams(location.search).get('id'));
    if (id) openProof(id); else showEmpty();
    setInterval(function () {
      if (document.visibilityState === 'visible' && state.mode !== 'editor') loadList(true);
    }, POLL_MS);
  });
})();
