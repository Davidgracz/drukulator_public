/* Druk24 online 0.26.59 — „Sprawdź plik”: okno z kontrolą pliku do druku (PDF / JPG / PNG).
 * Plik jest czytany wyłącznie w przeglądarce (nic nie jest wysyłane na serwer). Silnik: js/file-checker.js.
 * Przyciski otwierające okno: każdy element z atrybutem data-open-file-checker (strona główna, menu, koszyk). */
(function () {
  "use strict";
  const Engine = window.Druk24FileChecker;
  if (!Engine) return;

  const FORMATS = [
    { id: "auto", pl: "Nie wiem / rozpoznaj sam", en: "Not sure / detect automatically", w: 0, h: 0 },
    { id: "a7", pl: "A7 (74 × 105 mm)", en: "A7 (74 × 105 mm)", w: 74, h: 105 },
    { id: "a6", pl: "A6 (105 × 148 mm)", en: "A6 (105 × 148 mm)", w: 105, h: 148 },
    { id: "a5", pl: "A5 (148 × 210 mm)", en: "A5 (148 × 210 mm)", w: 148, h: 210 },
    { id: "a4", pl: "A4 (210 × 297 mm)", en: "A4 (210 × 297 mm)", w: 210, h: 297 },
    { id: "a3", pl: "A3 (297 × 420 mm)", en: "A3 (297 × 420 mm)", w: 297, h: 420 },
    { id: "a2", pl: "A2 (420 × 594 mm)", en: "A2 (420 × 594 mm)", w: 420, h: 594 },
    { id: "a1", pl: "A1 (594 × 841 mm)", en: "A1 (594 × 841 mm)", w: 594, h: 841 },
    { id: "a0", pl: "A0 (841 × 1189 mm)", en: "A0 (841 × 1189 mm)", w: 841, h: 1189 },
    { id: "dl", pl: "DL (99 × 210 mm)", en: "DL (99 × 210 mm)", w: 99, h: 210 },
    { id: "card90", pl: "Wizytówka 90 × 50 mm", en: "Business card 90 × 50 mm", w: 50, h: 90 },
    { id: "card85", pl: "Wizytówka 85 × 55 mm", en: "Business card 85 × 55 mm", w: 55, h: 85 },
    { id: "custom", pl: "Inny format (wpiszę wymiary)…", en: "Other size (enter dimensions)…", w: 0, h: 0 }
  ];
  const STATUS = {
    ok: { icon: "✓", pl: "W porządku", en: "OK" },
    warn: { icon: "!", pl: "Uwaga", en: "Warning" },
    fail: { icon: "✕", pl: "Do poprawy", en: "Needs fixing" },
    info: { icon: "i", pl: "Informacja", en: "Info" },
    manual: { icon: "☞", pl: "Sprawdź ręcznie", en: "Check manually" }
  };
  const GROUPS = {
    1: { pl: "1. Format, spady i marginesy", en: "1. Size, bleed and margins" },
    2: { pl: "2. Kolory", en: "2. Colours" },
    3: { pl: "3. Obrazy i grafika", en: "3. Images and graphics" },
    4: { pl: "4. Tekst i fonty", en: "4. Text and fonts" },
    5: { pl: "5. Ustawienia techniczne", en: "5. Technical settings" },
    6: { pl: "6. Nazwa pliku", en: "6. File name" }
  };

  let dialog = null, state = null;

  const lang = () => {
    try { return window.DrukulatorI18n?.getLanguage?.() === "en" ? "en" : "pl"; } catch (error) { return "pl"; }
  };
  const L = (pair) => (pair && typeof pair === "object" ? pair[lang()] || pair.pl : pair);
  const tr = (pl, en) => (lang() === "en" ? en : pl);
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));

  function build() {
    const root = document.createElement("dialog");
    root.className = "d24fc-dialog";
    root.setAttribute("aria-labelledby", "d24fcTitle");
    root.setAttribute("data-no-translate", "");
    root.innerHTML = `
      <div class="d24fc" data-fc-root>
        <header class="d24fc-head">
          <div><span class="d24fc-kicker" data-t="kicker"></span><h2 id="d24fcTitle" data-t="title"></h2></div>
          <button type="button" class="d24fc-close" data-fc-close aria-label=""></button>
        </header>
        <p class="d24fc-privacy" data-t="privacy"></p>
        <div class="d24fc-body">
          <section class="d24fc-setup" aria-label="">
            <label class="d24fc-field"><span data-t="formatLabel"></span>
              <select data-fc-format></select>
            </label>
            <div class="d24fc-custom" data-fc-custom hidden>
              <label class="d24fc-field"><span data-t="width"></span><input type="number" inputmode="decimal" min="10" max="5000" step="0.1" data-fc-w placeholder="148"></label>
              <span class="d24fc-times" aria-hidden="true">×</span>
              <label class="d24fc-field"><span data-t="height"></span><input type="number" inputmode="decimal" min="10" max="5000" step="0.1" data-fc-h placeholder="210"></label>
            </div>
            <fieldset class="d24fc-kind">
              <legend data-t="kindLabel"></legend>
              <label><input type="radio" name="d24fcKind" value="small" checked> <span data-t="kindSmall"></span></label>
              <label><input type="radio" name="d24fcKind" value="large"> <span data-t="kindLarge"></span></label>
            </fieldset>
          </section>
          <section class="d24fc-drop" data-fc-drop tabindex="0" role="button">
            <input type="file" data-fc-input accept=".pdf,.jpg,.jpeg,.png,.tif,.tiff,.ai,.psd,.cdr,.eps,.svg,.doc,.docx,.ppt,.pptx,application/pdf,image/jpeg,image/png" hidden>
            <span class="d24fc-drop__icon" aria-hidden="true">⇪</span>
            <strong data-t="dropTitle"></strong>
            <span data-t="dropHint"></span>
            <span class="d24fc-drop__btn" data-t="pick"></span>
          </section>
          <div class="d24fc-busy" data-fc-busy hidden role="status" aria-live="polite"><i></i><span data-t="busy"></span></div>
          <section class="d24fc-result" data-fc-result hidden aria-live="polite"></section>
        </div>
        <footer class="d24fc-foot"><small data-t="disclaimer"></small></footer>
      </div>`;
    document.body.appendChild(root);
    const q = sel => root.querySelector(sel);
    const select = q("[data-fc-format]");
    FORMATS.forEach(format => { const o = document.createElement("option"); o.value = format.id; select.appendChild(o); });

    q("[data-fc-close]").addEventListener("click", () => root.close());
    root.addEventListener("click", event => { if (event.target === root) root.close(); });
    select.addEventListener("change", () => { updateCustomVisibility(); rerender(); });
    q("[data-fc-w]").addEventListener("input", rerender);
    q("[data-fc-h]").addEventListener("input", rerender);
    root.querySelectorAll('input[name="d24fcKind"]').forEach(r => r.addEventListener("change", rerender));

    const drop = q("[data-fc-drop]"), input = q("[data-fc-input]");
    const pick = () => input.click();
    drop.addEventListener("click", pick);
    drop.addEventListener("keydown", event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); pick(); } });
    input.addEventListener("change", () => { if (input.files && input.files[0]) handleFile(input.files[0]); input.value = ""; });
    ["dragenter", "dragover"].forEach(name => drop.addEventListener(name, event => { event.preventDefault(); drop.classList.add("is-over"); }));
    ["dragleave", "drop"].forEach(name => drop.addEventListener(name, event => { event.preventDefault(); drop.classList.remove("is-over"); }));
    drop.addEventListener("drop", event => { const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0]; if (file) handleFile(file); });
    document.addEventListener("drukulator:languagechange", () => { if (dialog && dialog.open) { applyTexts(); rerender(); } });

    state = { analysis: null, report: null, file: null, token: 0 };
    return root;
  }

  function applyTexts() {
    const t = {
      kicker: tr("Bezpłatne narzędzie", "Free tool"),
      title: tr("Sprawdź plik przed drukiem", "Check your file before printing"),
      privacy: tr("Plik jest sprawdzany w Twojej przeglądarce i nigdzie nie jest wysyłany. To szybka kontrola automatyczna — przed drukiem każdy plik oglądamy też w drukarni.", "Your file is checked in your browser and is not uploaded anywhere. This is a quick automatic check — we also review every file at the print shop before printing."),
      formatLabel: tr("Format wydruku (po przycięciu)", "Print size (after trimming)"),
      width: tr("Szerokość, mm", "Width, mm"),
      height: tr("Wysokość, mm", "Height, mm"),
      kindLabel: tr("Rodzaj druku", "Type of print"),
      kindSmall: tr("Mały format — ulotki, wizytówki, plakaty do A3", "Small format — flyers, business cards, posters up to A3"),
      kindLarge: tr("Duży format — plakaty, banery, kasetony", "Large format — posters, banners, signs"),
      dropTitle: tr("Upuść plik tutaj", "Drop your file here"),
      dropHint: tr("PDF, JPG lub PNG (do 150 MB)", "PDF, JPG or PNG (up to 150 MB)"),
      pick: tr("Wybierz plik", "Choose file"),
      busy: tr("Sprawdzam plik…", "Checking the file…"),
      disclaimer: tr("Wynik jest wskazówką, a nie gwarancją. Drukarnia może poprosić o poprawki albo sama je zaproponować.", "The result is guidance, not a guarantee. The print shop may ask for corrections or suggest them.")
    };
    dialog.querySelectorAll("[data-t]").forEach(el => { el.textContent = t[el.getAttribute("data-t")] || ""; });
    dialog.querySelector("[data-fc-close]").setAttribute("aria-label", tr("Zamknij", "Close"));
    dialog.querySelector("[data-fc-close]").textContent = "✕";
    const select = dialog.querySelector("[data-fc-format]");
    [...select.options].forEach((option, index) => { option.textContent = L(FORMATS[index]); });
  }

  function updateCustomVisibility() {
    dialog.querySelector("[data-fc-custom]").hidden = dialog.querySelector("[data-fc-format]").value !== "custom";
  }

  function currentOptions() {
    const id = dialog.querySelector("[data-fc-format]").value;
    let format = null;
    if (id === "custom") {
      const w = Number(String(dialog.querySelector("[data-fc-w]").value).replace(",", ".")), h = Number(String(dialog.querySelector("[data-fc-h]").value).replace(",", "."));
      if (w >= 10 && h >= 10) format = { w, h };
    } else {
      const found = FORMATS.find(f => f.id === id);
      if (found && found.w > 0) format = { w: found.w, h: found.h };
    }
    const kind = (dialog.querySelector('input[name="d24fcKind"]:checked') || {}).value === "large" ? "large" : "small";
    return { format, kind, bleedMm: 3 };
  }

  async function handleFile(file) {
    const token = ++state.token;
    const busy = dialog.querySelector("[data-fc-busy]"), result = dialog.querySelector("[data-fc-result]");
    result.hidden = true; busy.hidden = false;
    state.file = { name: file.name, size: file.size };
    try {
      let bytes = null;
      if (file.size <= 150 * 1024 * 1024) bytes = new Uint8Array(await file.arrayBuffer());
      const analysis = bytes ? await Engine.analyzeFile(bytes, file.name) : { kind: "toolarge", name: file.name, size: file.size, nameCheck: Engine.checkFileName(file.name) };
      if (token !== state.token) return;
      state.analysis = analysis;
    } catch (error) {
      if (token !== state.token) return;
      state.analysis = { kind: "error", name: file.name, size: file.size, error: String(error && error.message || error), nameCheck: Engine.checkFileName(file.name) };
    }
    busy.hidden = true;
    rerender();
    const target = dialog.querySelector("[data-fc-result]");
    try { target.scrollIntoView({ block: "start", behavior: "smooth" }); } catch (error) { /* starsze przeglądarki */ }
  }

  function reportText(report) {
    const lines = [];
    lines.push(`${tr("Sprawdzenie pliku", "File check")}: ${report.analysis.name}`);
    lines.push(`${tr("Wynik", "Result")}: ${L({ pl: verdictTitle(report.verdict).pl, en: verdictTitle(report.verdict).en })}`);
    let current = 0;
    for (const item of report.items) {
      if (item.group !== current) { current = item.group; lines.push("", L(GROUPS[current])); }
      lines.push(`[${L(STATUS[item.status])}] ${L(item.title)} — ${L(item.text)}`);
    }
    lines.push("", tr("Wygenerowano przez Druk24 online — Sprawdź plik (kontrola w przeglądarce, plik nie został wysłany).", "Generated by Druk24 online — File check (done in the browser, the file was not uploaded)."));
    return lines.join("\n");
  }

  function verdictTitle(verdict) {
    if (verdict === "fail") return { pl: "Plik wymaga poprawek", en: "The file needs fixes" };
    if (verdict === "warn") return { pl: "Plik jest prawie gotowy — kilka uwag", en: "The file is nearly ready — a few remarks" };
    if (verdict === "info") return { pl: "Tego pliku nie sprawdzimy automatycznie", en: "We cannot check this file automatically" };
    return { pl: "Plik wygląda dobrze do druku", en: "The file looks good for print" };
  }
  function verdictLead(report) {
    const c = report.counts;
    if (report.verdict === "info") return { pl: "Możesz mimo to dodać go do zamówienia — obejrzymy go w drukarni.", en: "You can still add it to your order — we will review it at the print shop." };
    const parts = { pl: [], en: [] };
    if (c.fail) { parts.pl.push(`do poprawy: ${c.fail}`); parts.en.push(`to fix: ${c.fail}`); }
    if (c.warn) { parts.pl.push(`uwagi: ${c.warn}`); parts.en.push(`remarks: ${c.warn}`); }
    if (c.manual) { parts.pl.push(`do sprawdzenia ręcznie: ${c.manual}`); parts.en.push(`to check manually: ${c.manual}`); }
    parts.pl.push(`w porządku: ${c.ok}`); parts.en.push(`OK: ${c.ok}`);
    return { pl: parts.pl.join(" · "), en: parts.en.join(" · ") };
  }

  function rerender() {
    if (!dialog || !state || !state.analysis) return;
    const result = dialog.querySelector("[data-fc-result]");
    const report = Engine.buildReport(state.analysis, currentOptions());
    state.report = report;
    const title = verdictTitle(report.verdict), lead = verdictLead(report);
    let html = `<div class="d24fc-verdict d24fc-verdict--${esc(report.verdict)}">
        <span class="d24fc-verdict__icon" aria-hidden="true">${report.verdict === "ok" ? "✓" : report.verdict === "fail" ? "✕" : report.verdict === "info" ? "i" : "!"}</span>
        <div><strong>${esc(L(title))}</strong><span>${esc(L(lead))}</span><small>${esc(state.file ? state.file.name : "")}</small></div>
      </div>`;
    if (report.info.length) html += `<ul class="d24fc-info">${report.info.map(i => `<li>${esc(L(i))}</li>`).join("")}</ul>`;
    let current = 0;
    for (const item of report.items) {
      if (item.group !== current) {
        if (current) html += "</ul></section>";
        current = item.group;
        html += `<section class="d24fc-group"><h3>${esc(L(GROUPS[current]))}</h3><ul>`;
      }
      html += `<li class="d24fc-item d24fc-item--${esc(item.status)}">
          <span class="d24fc-badge" title="${esc(L(STATUS[item.status]))}" aria-hidden="true">${STATUS[item.status].icon}</span>
          <div><strong>${esc(L(item.title))}</strong><span class="d24fc-sr">(${esc(L(STATUS[item.status]))})</span><p>${esc(L(item.text))}</p></div>
        </li>`;
    }
    if (current) html += "</ul></section>";
    html += `<div class="d24fc-actions">
        <button type="button" class="d24fc-btn" data-fc-copy>${esc(tr("Kopiuj raport", "Copy report"))}</button>
        <button type="button" class="d24fc-btn d24fc-btn--ghost" data-fc-again>${esc(tr("Sprawdź inny plik", "Check another file"))}</button>
        <button type="button" class="d24fc-btn d24fc-btn--primary" data-fc-done>${esc(tr("Gotowe", "Done"))}</button>
        <span class="d24fc-copied" data-fc-copied hidden role="status">${esc(tr("Skopiowano", "Copied"))}</span>
      </div>`;
    result.innerHTML = html;
    result.hidden = false;
    dialog.querySelector("[data-fc-root]").classList.add("has-result");
    result.querySelector("[data-fc-again]").addEventListener("click", () => { dialog.querySelector("[data-fc-input]").click(); });
    result.querySelector("[data-fc-done]").addEventListener("click", () => dialog.close());
    result.querySelector("[data-fc-copy]").addEventListener("click", async () => {
      const text = reportText(state.report);
      let ok = false;
      try { await navigator.clipboard.writeText(text); ok = true; } catch (error) {
        try { const area = document.createElement("textarea"); area.value = text; area.style.position = "fixed"; area.style.opacity = "0"; dialog.appendChild(area); area.select(); ok = document.execCommand("copy"); area.remove(); } catch (inner) { ok = false; }
      }
      const badge = result.querySelector("[data-fc-copied]");
      badge.textContent = ok ? tr("Skopiowano", "Copied") : tr("Nie udało się skopiować", "Could not copy");
      badge.hidden = false;
      setTimeout(() => { badge.hidden = true; }, 2500);
    });
  }

  function open() {
    if (!dialog) { dialog = build(); }
    applyTexts();
    updateCustomVisibility();
    if (!dialog.open) dialog.showModal();
    if (window.matchMedia && matchMedia("(pointer: coarse)").matches && document.activeElement && /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) document.activeElement.blur();
    return dialog;
  }

  document.addEventListener("click", event => {
    const trigger = event.target instanceof Element ? event.target.closest("[data-open-file-checker]") : null;
    if (!trigger) return;
    event.preventDefault();
    open();
  });

  window.Druk24FileCheckerUI = { open };
})();
