// Audyt cen na stronach /oferta/: wklej w konsoli przeglądarki na dowolnej stronie druk24.szczecin.pl.
// Dla każdej strony pokazuje: ile znaczników data-price ma strona, ile cen jest wpisanych „na sztywno” (bez znacznika),
// ile ścieżek nie istnieje w prices.json (taka cena nigdy się nie zmieni) i ile liczb zapasowych różni się od cennika.
(async () => {
  const slugs = ['ulotki-i-plakaty','wizytowkii-papier-firmowy','notesy-biuwary-bloczki','etykiety-wlepki-i-magnesy','koszulki-i-czapki-z-nadrukiem','folie-i-banery','obrazy-na-plotnie','rollupy-i-x-banery','druk-cyfrowy-i-ksero','oprawa-prac-i-laminowanie','sluby-wesela-imprezy','inne','projektowanie-graficzne'];
  const prices = await fetch('/drukulator/data/prices.json', {cache: 'no-store'}).then(r => r.json());
  const get = (o, p) => p.split('|').reduce((v, k) => v == null ? undefined : v[k], o);
  const rows = [];
  for (const slug of slugs) {
    const doc = new DOMParser().parseFromString(await fetch('/oferta/' + slug + '/', {cache: 'no-store'}).then(r => r.text()), 'text/html');
    const spans = [...doc.querySelectorAll('[data-price]')];
    const missing = spans.filter(s => !Number.isFinite(Number(get(prices, s.getAttribute('data-price')))));
    const stale = spans.filter(s => { const v = get(prices, s.getAttribute('data-price')); return Number.isFinite(Number(v)) && Number(v) !== Number(s.textContent.replace(/\s/g, '').replace(',', '.')); });
    const plain = [...doc.querySelectorAll('.prices_table')].map(c => { const d = c.cloneNode(true); d.querySelectorAll('[data-price]').forEach(x => x.replaceWith('')); return d.textContent; }).join(' ').match(/\d[\d\s]*(?:,\d+)?\s*zł/g) || [];
    rows.push({strona: slug, znaczniki: spans.length, bezZnacznika: plain.length, brakWCenniku: missing.length, starePrzyZapasowe: stale.length});
  }
  console.table(rows);
})();
