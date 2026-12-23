/* Druk24 online 0.26.59 — „Sprawdź plik”: szybka kontrola pliku do druku w przeglądarce (silnik bez DOM).
 *
 * Plik NIGDY nie jest wysyłany na serwer: czytamy go lokalnie (PDF, JPG, PNG) i sprawdzamy to, co da się ustalić automatycznie:
 * format i spady, tryb kolorów (RGB / CMYK), profil wyjściowy, rozdzielczość obrazów, fonty, drobny tekst, nadruk i nazwę pliku.
 * Reszta checklisty (np. bezpieczny margines, podgląd nadruku) jest oznaczona jako „sprawdź ręcznie”.
 *
 * API: Druk24FileChecker.analyzeFile(bytes, name, {inflate}) -> analiza; buildReport(analysis, {format, kind, lang}) -> raport z checklistą.
 * W Node (testy) moduł ładuje się przez require(); w przeglądarce jest dostępny jako window.Druk24FileChecker.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Druk24FileChecker = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const VERSION = "0.26.59";
  const PT_MM = 25.4 / 72;
  const MAX_BYTES = 150 * 1024 * 1024;      // większych plików nie czytamy w przeglądarce
  const MAX_PAGES_ANALYZED = 30;            // treść stron analizujemy dla pierwszych 30 (rozmiary — dla wszystkich)
  const MAX_CONTENT_BYTES = 80 * 1024 * 1024;
  const TIME_BUDGET_MS = 15000;

  // Standardowe formaty (mm, w pionie). Służą do rozpoznania formatu i spadu, gdy plik nie ma ramki TrimBox.
  const STANDARD_FORMATS = [
    ["A7", 74, 105], ["A6", 105, 148], ["A5", 148, 210], ["A4", 210, 297], ["A3", 297, 420], ["A2", 420, 594], ["A1", 594, 841], ["A0", 841, 1189],
    ["DL", 99, 210], ["Wizytówka 90×50", 50, 90], ["Wizytówka 85×55", 55, 85], ["B5", 176, 250], ["B4", 250, 353], ["B2", 500, 707], ["B1", 707, 1000],
    ["Pocztówka 100×150", 100, 150], ["Roll-up 85×200", 850, 2000]
  ];

  const sleep = () => new Promise(resolve => setTimeout(resolve, 0));
  const round1 = value => Math.round(value * 10) / 10;

  // ---------------------------------------------------------------------------------------------------------------------------
  // Bajty → tekst binarny (1 bajt = 1 znak), dzięki czemu przesunięcia w tekście są przesunięciami w pliku.
  function toBinaryString(bytes, start = 0, end = bytes.length) {
    const chunk = 0x8000;
    const parts = [];
    for (let i = start; i < end; i += chunk) parts.push(String.fromCharCode.apply(null, bytes.subarray(i, Math.min(end, i + chunk))));
    return parts.join("");
  }
  function fromBinaryString(text) {
    const out = new Uint8Array(text.length);
    for (let i = 0; i < text.length; i++) out[i] = text.charCodeAt(i) & 255;
    return out;
  }

  async function defaultInflate(bytes) {
    if (typeof DecompressionStream !== "function" || typeof Response !== "function" || typeof Blob !== "function") return null;
    const run = async (format, data) => {
      const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream(format));
      return new Uint8Array(await new Response(stream).arrayBuffer());
    };
    try { return await run("deflate", bytes); } catch (error) { /* uszkodzony koniec strumienia — próbujemy bez nagłówka zlib */ }
    try { return bytes.length > 2 ? await run("deflate-raw", bytes.subarray(2)) : null; } catch (error) { return null; }
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Parser obiektów PDF. Reprezentacja: nazwy = "/Nazwa" (string), napisy = {s}, odwołania = {ref}, słowniki = zwykłe obiekty, tablice = tablice.
  const WS = new Set([" ", "\t", "\r", "\n", "\f", "\0"]);
  const DELIMS = new Set(["(", ")", "<", ">", "[", "]", "{", "}", "/", "%"]);
  const REF_RE = /(\d+)[ \t\r\n]+(\d+)[ \t\r\n]+R(?![A-Za-z0-9])/y;
  const NUM_RE = /[+-]?(?:\d+\.?\d*|\.\d+)/y;

  function skipWs(s, i) {
    for (;;) {
      const c = s[i];
      if (c === undefined) return i;
      if (WS.has(c)) { i++; continue; }
      if (c === "%") { while (i < s.length && s[i] !== "\n" && s[i] !== "\r") i++; continue; }
      return i;
    }
  }
  function readName(s, i) {            // s[i] === "/"
    let j = i + 1, out = "/";
    while (j < s.length && !WS.has(s[j]) && !DELIMS.has(s[j])) {
      if (s[j] === "#" && /^[0-9a-fA-F]{2}$/.test(s.substr(j + 1, 2))) { out += String.fromCharCode(parseInt(s.substr(j + 1, 2), 16)); j += 3; }
      else out += s[j++];
    }
    return [out, j];
  }
  function readLiteralString(s, i) {   // s[i] === "("
    let depth = 1, j = i + 1, out = "";
    while (j < s.length && depth > 0) {
      const c = s[j];
      if (c === "\\") {
        const n = s[j + 1];
        if (n === "n") out += "\n"; else if (n === "r") out += "\r"; else if (n === "t") out += "\t"; else if (n === "b") out += "\b"; else if (n === "f") out += "\f";
        else if (n >= "0" && n <= "7") { const m = /^[0-7]{1,3}/.exec(s.substr(j + 1, 3)); out += String.fromCharCode(parseInt(m[0], 8) & 255); j += m[0].length - 1; }
        else if (n === "\r") { if (s[j + 2] === "\n") j++; } else if (n === "\n") { /* łączenie linii */ } else if (n !== undefined) out += n;
        j += 2; continue;
      }
      if (c === "(") depth++;
      else if (c === ")") { depth--; if (depth === 0) { j++; break; } }
      out += c; j++;
    }
    return [out, j];
  }
  function parseValue(s, i, depth = 0) {
    if (depth > 40) throw new Error("zbyt głębokie zagnieżdżenie");
    i = skipWs(s, i);
    const c = s[i];
    if (c === undefined) throw new Error("koniec danych");
    if (c === "<" && s[i + 1] === "<") {
      const dict = {};
      i += 2;
      for (;;) {
        i = skipWs(s, i);
        if (s[i] === ">" && s[i + 1] === ">") { i += 2; break; }
        if (s[i] !== "/") throw new Error("oczekiwano nazwy w słowniku");
        let key;
        [key, i] = readName(s, i);
        let value;
        [value, i] = parseValue(s, i, depth + 1);
        dict[key.slice(1)] = value;
      }
      return [dict, i];
    }
    if (c === "<") {
      const end = s.indexOf(">", i);
      if (end < 0) throw new Error("nieskończony napis szesnastkowy");
      const hex = s.slice(i + 1, end).replace(/[^0-9a-fA-F]/g, "");
      let out = "";
      for (let k = 0; k < hex.length; k += 2) out += String.fromCharCode(parseInt((hex.substr(k, 2) + "0").slice(0, 2), 16));
      return [{ s: out }, end + 1];
    }
    if (c === "[") {
      const list = [];
      i++;
      for (;;) {
        i = skipWs(s, i);
        if (s[i] === "]") { i++; break; }
        if (i >= s.length) throw new Error("nieskończona tablica");
        let value;
        [value, i] = parseValue(s, i, depth + 1);
        list.push(value);
      }
      return [list, i];
    }
    if (c === "/") return readName(s, i);
    if (c === "(") { const [text, next] = readLiteralString(s, i); return [{ s: text }, next]; }
    if (c === "t" && s.startsWith("true", i)) return [true, i + 4];
    if (c === "f" && s.startsWith("false", i)) return [false, i + 5];
    if (c === "n" && s.startsWith("null", i)) return [null, i + 4];
    REF_RE.lastIndex = i;
    const ref = REF_RE.exec(s);
    if (ref) return [{ ref: Number(ref[1]) }, REF_RE.lastIndex];
    NUM_RE.lastIndex = i;
    const num = NUM_RE.exec(s);
    if (num) return [Number(num[0]), NUM_RE.lastIndex];
    throw new Error("nieznany token w pozycji " + i);
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Dokument PDF: tablica obiektów, strumienie dekodowane na żądanie.
  class PdfDocument {
    constructor(bytes, options = {}) {
      this.bytes = bytes;
      this.text = toBinaryString(bytes);
      this.inflate = options.inflate || defaultInflate;
      this.objects = new Map();
      this.streamCache = new Map();
      this.trailers = [];
      this.encrypted = false;
      this.warnings = [];
    }

    async load() {
      const s = this.text;
      const objRe = /(?:^|[\s>\]\)])(\d+)[ \t\r\n]+(\d+)[ \t\r\n]+obj\b/g;
      const objectStreams = [];
      let m;
      while ((m = objRe.exec(s))) {
        const num = Number(m[1]);
        const bodyStart = objRe.lastIndex;
        let value = null, stream = null, end = bodyStart;
        try {
          let pos;
          [value, pos] = parseValue(s, bodyStart);
          end = pos;
          const after = skipWs(s, pos);
          if (s.startsWith("stream", after)) {
            let dataStart = after + 6;
            if (s[dataStart] === "\r" && s[dataStart + 1] === "\n") dataStart += 2;
            else if (s[dataStart] === "\n" || s[dataStart] === "\r") dataStart += 1;
            let dataEnd = -1;
            const declared = value && typeof value === "object" && !Array.isArray(value) ? value.Length : undefined;
            if (typeof declared === "number" && declared >= 0) {
              const probe = skipWs(s, dataStart + declared);
              if (s.startsWith("endstream", probe)) dataEnd = dataStart + declared;
            }
            if (dataEnd < 0) {
              const marker = s.indexOf("endstream", dataStart);
              dataEnd = marker < 0 ? s.length : marker;
              if (s[dataEnd - 1] === "\n") dataEnd--;          // jedna przerwa linii przed „endstream” nie należy do danych
              if (s[dataEnd - 1] === "\r") dataEnd--;
              if (dataEnd < dataStart) dataEnd = dataStart;
            }
            stream = { start: dataStart, end: dataEnd };
            end = dataEnd;
          }
        } catch (error) {
          this.warnings.push(`obiekt ${num}: ${error.message}`);
          const marker = s.indexOf("endobj", bodyStart);
          end = marker < 0 ? s.length : marker;
          value = null;
        }
        this.objects.set(num, { value, stream, num });
        if (value && value.Type === "/ObjStm" && stream) objectStreams.push(num);
        if (value && value.Type === "/XRef") this.trailers.push(value);
        objRe.lastIndex = Math.max(objRe.lastIndex, end);
      }
      // klasyczne trailery
      const trailerRe = /trailer[\s]*<</g;
      while ((m = trailerRe.exec(s))) {
        try { const [dict] = parseValue(s, m.index + 7); this.trailers.push(dict); } catch (error) { /* pomijamy */ }
      }
      if (this.trailers.some(t => t && t.Encrypt)) this.encrypted = true;
      // obiekty skompresowane w strumieniach obiektów
      for (const num of objectStreams) {
        try { await this.unpackObjectStream(num); } catch (error) { this.warnings.push(`strumień obiektów ${num}: ${error.message}`); }
      }
      return this;
    }

    async unpackObjectStream(num) {
      const holder = this.objects.get(num);
      const data = await this.streamBytes(holder);
      if (!data) throw new Error("nie udało się rozpakować");
      const text = toBinaryString(data);
      const n = Number(holder.value.N), first = Number(holder.value.First);
      if (!(n > 0) || !(first >= 0)) return;
      const header = text.slice(0, first).trim().split(/\s+/).map(Number);
      for (let k = 0; k < n; k++) {
        const objNum = header[2 * k], offset = header[2 * k + 1];
        if (!Number.isFinite(objNum) || !Number.isFinite(offset)) continue;
        try {
          const [value] = parseValue(text, first + offset);
          if (!this.objects.has(objNum) || this.objects.get(objNum).fromStream) this.objects.set(objNum, { value, stream: null, num: objNum, fromStream: true });
        } catch (error) { this.warnings.push(`obiekt ${objNum} w strumieniu: ${error.message}`); }
      }
    }

    deref(value, depth = 0) {
      while (value && typeof value === "object" && !Array.isArray(value) && value.ref !== undefined && depth++ < 20) {
        const entry = this.objects.get(value.ref);
        value = entry ? entry.value : null;
      }
      return value;
    }
    get(dict, key) {
      const d = this.deref(dict);
      return d && typeof d === "object" && !Array.isArray(d) ? this.deref(d[key]) : undefined;
    }
    entry(value) {
      return value && typeof value === "object" && value.ref !== undefined ? this.objects.get(value.ref) : null;
    }

    async streamBytes(entry) {
      if (!entry || !entry.stream) return null;
      if (this.streamCache.has(entry.num)) return this.streamCache.get(entry.num);
      let data = this.bytes.subarray(entry.stream.start, entry.stream.end);
      const dict = entry.value || {};
      let filters = this.deref(dict.Filter);
      filters = filters === undefined || filters === null ? [] : Array.isArray(filters) ? filters.map(f => this.deref(f)) : [filters];
      for (const filter of filters) {
        if (filter === "/FlateDecode" || filter === "/Fl") {
          data = await this.inflate(data);
          if (!data) break;
          const parms = this.deref(Array.isArray(dict.DecodeParms) ? dict.DecodeParms[0] : dict.DecodeParms);
          if (parms && Number(this.deref(parms.Predictor)) >= 10) data = pngPredictor(data, parms, this);
        } else if (filter === "/ASCIIHexDecode" || filter === "/AHx") {
          data = fromBinaryString(toBinaryString(data).replace(/[^0-9a-fA-F]/g, "").replace(/(..)/g, (_, h) => String.fromCharCode(parseInt(h, 16))));
        } else if (filter === "/ASCII85Decode" || filter === "/A85") {
          data = ascii85(data);
        } else if (filter === "/RunLengthDecode" || filter === "/RL") {
          data = runLength(data);
        } else { data = null; break; }          // inne filtry (DCT, JPX, LZW…) — nie dekodujemy
      }
      this.streamCache.set(entry.num, data);
      return data;
    }

    rootDictionary() {
      for (let i = this.trailers.length - 1; i >= 0; i--) {
        const t = this.trailers[i];
        if (t && t.Root) { const root = this.deref(t.Root); if (root && root.Pages) return root; }
      }
      for (const entry of this.objects.values()) {
        if (entry.value && entry.value.Type === "/Catalog" && entry.value.Pages) return entry.value;
      }
      return null;
    }
    infoDictionary() {
      for (let i = this.trailers.length - 1; i >= 0; i--) {
        const t = this.trailers[i];
        if (t && t.Info) { const info = this.deref(t.Info); if (info) return info; }
      }
      return null;
    }
    pageList() {
      const root = this.rootDictionary();
      const pages = [];
      if (!root) return pages;
      const visit = (node, inherited, depth, seen) => {
        node = this.deref(node);
        if (!node || typeof node !== "object" || depth > 40) return;
        const inh = { ...inherited };
        for (const key of ["MediaBox", "CropBox", "Resources", "Rotate"]) if (node[key] !== undefined) inh[key] = node[key];
        if (node.Type === "/Pages" || Array.isArray(node.Kids)) {
          for (const kid of node.Kids || []) {
            const id = kid && kid.ref;
            if (id !== undefined) { if (seen.has(id)) continue; seen.add(id); }
            visit(kid, inh, depth + 1, seen);
          }
        } else {
          pages.push({ node, inherited: inh });
        }
      };
      visit(root.Pages, {}, 0, new Set());
      return pages;
    }
  }

  function ascii85(data) {
    const out = [];
    let group = [], i = 0;
    const text = toBinaryString(data);
    if (text.startsWith("<~")) i = 2;
    for (; i < text.length; i++) {
      const c = text[i];
      if (c === "~") break;
      if (WS.has(c)) continue;
      if (c === "z" && group.length === 0) { out.push(0, 0, 0, 0); continue; }
      const code = c.charCodeAt(0) - 33;
      if (code < 0 || code > 84) continue;
      group.push(code);
      if (group.length === 5) {
        let value = 0;
        for (const g of group) value = value * 85 + g;
        out.push((value >>> 24) & 255, (value >>> 16) & 255, (value >>> 8) & 255, value & 255);
        group = [];
      }
    }
    if (group.length > 1) {
      const n = group.length;
      while (group.length < 5) group.push(84);
      let value = 0;
      for (const g of group) value = value * 85 + g;
      const bytes = [(value >>> 24) & 255, (value >>> 16) & 255, (value >>> 8) & 255, value & 255];
      out.push(...bytes.slice(0, n - 1));
    }
    return Uint8Array.from(out);
  }
  function runLength(data) {
    const out = [];
    for (let i = 0; i < data.length;) {
      const n = data[i++];
      if (n === 128) break;
      if (n < 128) { for (let k = 0; k <= n && i < data.length; k++) out.push(data[i++]); }
      else { const v = data[i++]; for (let k = 0; k < 257 - n; k++) out.push(v); }
    }
    return Uint8Array.from(out);
  }

  function pngPredictor(data, parms, doc) {
    const columns = Number(doc.deref(parms.Columns)) || 1, colors = Number(doc.deref(parms.Colors)) || 1, bpc = Number(doc.deref(parms.BitsPerComponent)) || 8;
    const bpp = Math.max(1, Math.ceil(colors * bpc / 8)), rowBytes = Math.ceil(colors * bpc * columns / 8);
    const rows = Math.floor(data.length / (rowBytes + 1));
    const out = new Uint8Array(rows * rowBytes);
    for (let r = 0; r < rows; r++) {
      const filter = data[r * (rowBytes + 1)], src = r * (rowBytes + 1) + 1, dst = r * rowBytes;
      for (let i = 0; i < rowBytes; i++) {
        const raw = data[src + i];
        const left = i >= bpp ? out[dst + i - bpp] : 0, up = r > 0 ? out[dst - rowBytes + i] : 0, upLeft = r > 0 && i >= bpp ? out[dst - rowBytes + i - bpp] : 0;
        let value = raw;
        if (filter === 1) value = raw + left;
        else if (filter === 2) value = raw + up;
        else if (filter === 3) value = raw + ((left + up) >> 1);
        else if (filter === 4) {
          const p = left + up - upLeft, pa = Math.abs(p - left), pb = Math.abs(p - up), pc = Math.abs(p - upLeft);
          value = raw + (pa <= pb && pa <= pc ? left : pb <= pc ? up : upLeft);
        }
        out[dst + i] = value & 255;
      }
    }
    return out;
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Macierze i ramki
  const mul = (m, n) => [
    m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3],
    m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
    m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5]
  ];
  const IDENTITY = [1, 0, 0, 1, 0, 0];
  const areaScale = m => Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2]));

  function readBox(doc, value) {
    const list = doc.deref(value);
    if (!Array.isArray(list) || list.length < 4) return null;
    const n = list.slice(0, 4).map(v => Number(doc.deref(v)));
    if (n.some(v => !Number.isFinite(v))) return null;
    return { x0: Math.min(n[0], n[2]), y0: Math.min(n[1], n[3]), x1: Math.max(n[0], n[2]), y1: Math.max(n[1], n[3]) };
  }
  const boxMm = (box, unit) => box ? { w: (box.x1 - box.x0) * PT_MM * unit, h: (box.y1 - box.y0) * PT_MM * unit } : null;

  // ---------------------------------------------------------------------------------------------------------------------------
  // Kolory
  function iccDescription(bytes) {
    try {
      if (!bytes || bytes.length < 132) return null;
      const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
      const space = String.fromCharCode(...bytes.subarray(16, 20)).trim();
      const count = view.getUint32(128);
      for (let k = 0; k < Math.min(count, 100); k++) {
        const base = 132 + k * 12;
        if (String.fromCharCode(...bytes.subarray(base, base + 4)) !== "desc") continue;
        const offset = view.getUint32(base + 4), size = view.getUint32(base + 8);
        const type = String.fromCharCode(...bytes.subarray(offset, offset + 4));
        let name = "";
        if (type === "desc") {
          const length = view.getUint32(offset + 8);
          name = String.fromCharCode(...bytes.subarray(offset + 12, offset + 12 + Math.max(0, length - 1)));
        } else if (type === "mluc") {
          const recordLength = view.getUint32(offset + 20), recordOffset = view.getUint32(offset + 24);
          for (let p = offset + recordOffset; p < offset + recordOffset + recordLength && p + 1 < bytes.length; p += 2) name += String.fromCharCode(view.getUint16(p));
        }
        name = name.replace(/\0/g, "").trim();
        if (/[^\x20-\x7e\u00a0-\u024f]/.test(name)) name = "";
        return { space, name: name.slice(0, 80), size };
      }
      return { space, name: "", size: 0 };
    } catch (error) { return null; }
  }

  async function colorFamily(doc, cs, resources, ctx, depth = 0) {
    cs = doc.deref(cs);
    if (cs === undefined || cs === null || depth > 6) return "Unknown";
    if (typeof cs === "string") {
      if (cs === "/DeviceRGB" || cs === "/RGB" || cs === "/CalRGB") return "RGB";
      if (cs === "/DeviceCMYK" || cs === "/CMYK") return "CMYK";
      if (cs === "/DeviceGray" || cs === "/G" || cs === "/CalGray") return "Gray";
      if (cs === "/Pattern") return "Pattern";
      const named = resources ? doc.get(doc.get(resources, "ColorSpace"), cs.slice(1)) : undefined;
      return named !== undefined ? colorFamily(doc, named, resources, ctx, depth + 1) : "Unknown";
    }
    if (Array.isArray(cs) && cs.length) {
      const kind = doc.deref(cs[0]);
      if (kind === "/ICCBased") {
        const entry = doc.entry(cs[1]);
        const n = entry && entry.value ? Number(doc.deref(entry.value.N)) : 0;
        if (ctx && entry && !ctx.iccSeen.has(entry.num)) {
          ctx.iccSeen.add(entry.num);
          const data = await doc.streamBytes(entry);
          const info = iccDescription(data);
          if (info) ctx.iccProfiles.push({ ...info, components: n });
        }
        return n === 4 ? "CMYK" : n === 1 ? "Gray" : n === 3 ? "RGB" : "Unknown";
      }
      if (kind === "/CalRGB") return "RGB";
      if (kind === "/CalGray") return "Gray";
      if (kind === "/Lab") return "Lab";
      if (kind === "/Pattern") return "Pattern";
      if (kind === "/Indexed" || kind === "/I") return colorFamily(doc, cs[1], resources, ctx, depth + 1);
      if (kind === "/Separation") {
        const name = doc.deref(cs[1]);
        if (ctx && typeof name === "string" && name !== "/All" && name !== "/None") ctx.spotNames.add(name.slice(1));
        return name === "/All" || name === "/None" ? "Gray" : "Spot";
      }
      if (kind === "/DeviceN") {
        const names = (doc.deref(cs[1]) || []).map(n => doc.deref(n));
        const process = new Set(["/Cyan", "/Magenta", "/Yellow", "/Black"]);
        if (names.length && names.every(n => process.has(n))) return "CMYK";
        if (ctx) names.forEach(n => { if (typeof n === "string" && !process.has(n) && n !== "/None") ctx.spotNames.add(n.slice(1)); });
        return "Spot";
      }
    }
    return "Unknown";
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Tokenizer strumienia treści strony
  function* contentTokens(s) {
    let i = 0;
    const n = s.length;
    while (i < n) {
      i = skipWs(s, i);
      if (i >= n) return;
      const c = s[i];
      if (c === "/") { const [name, next] = readName(s, i); i = next; yield { t: "name", v: name }; continue; }
      if (c === "(") { const [text, next] = readLiteralString(s, i); i = next; yield { t: "str", v: text }; continue; }
      if (c === "<" && s[i + 1] === "<") {
        let depth = 0, j = i;
        while (j < n) { if (s[j] === "<" && s[j + 1] === "<") { depth++; j += 2; } else if (s[j] === ">" && s[j + 1] === ">") { depth--; j += 2; if (depth === 0) break; } else j++; }
        let dict = {};
        try { dict = parseValue(s, i)[0]; } catch (error) { /* słownik w treści traktujemy jako pusty */ }
        i = j; yield { t: "dict", v: dict }; continue;
      }
      if (c === "<") { const end = s.indexOf(">", i); const next = end < 0 ? n : end + 1; const hex = s.slice(i + 1, end < 0 ? n : end).replace(/[^0-9a-fA-F]/g, ""); i = next; yield { t: "str", v: hex.length >= 2 ? "x" : "" }; continue; }
      if (c === "[") {
        const items = [];
        i++;
        while (i < n) {
          i = skipWs(s, i);
          if (s[i] === "]") { i++; break; }
          if (s[i] === "(") { const [text, next] = readLiteralString(s, i); i = next; items.push({ t: "str", v: text }); }
          else if (s[i] === "<") { const end = s.indexOf(">", i); const hex = s.slice(i + 1, end < 0 ? n : end).replace(/[^0-9a-fA-F]/g, ""); i = end < 0 ? n : end + 1; items.push({ t: "str", v: hex.length >= 2 ? "x" : "" }); }
          else if (s[i] === "/") { const [name, next] = readName(s, i); i = next; items.push({ t: "name", v: name }); }
          else { NUM_RE.lastIndex = i; const m = NUM_RE.exec(s); if (m) { items.push({ t: "num", v: Number(m[0]) }); i = NUM_RE.lastIndex; } else i++; }
        }
        yield { t: "array", v: items }; continue;
      }
      if (c === "]" || c === ">" || c === ")" || c === "{" || c === "}") { i++; continue; }
      NUM_RE.lastIndex = i;
      const num = NUM_RE.exec(s);
      if (num && (i + num[0].length >= n || WS.has(s[i + num[0].length]) || DELIMS.has(s[i + num[0].length]))) { i += num[0].length; yield { t: "num", v: Number(num[0]) }; continue; }
      let j = i;
      while (j < n && !WS.has(s[j]) && !DELIMS.has(s[j])) j++;
      if (j === i) j = i + 1;
      const op = s.slice(i, j);
      i = j;
      if (op === "BI") {
        // obraz osadzony w treści: słownik do ID, dane binarne do EI
        const idPos = s.indexOf("ID", i);
        let dict = {};
        if (idPos > 0) {
          const inner = s.slice(i, idPos);
          try { dict = parseValue("<<" + inner + ">>", 0)[0]; } catch (error) { /* puste */ }
          let dataStart = idPos + 2;
          if (WS.has(s[dataStart])) dataStart++;
          let ei = dataStart;
          for (;;) {
            ei = s.indexOf("EI", ei);
            if (ei < 0) { ei = n; break; }
            if (WS.has(s[ei - 1] || " ") && (ei + 2 >= n || WS.has(s[ei + 2]))) break;
            ei += 2;
          }
          i = Math.min(n, ei + 2);
        }
        yield { t: "inline-image", v: dict };
        continue;
      }
      yield { t: "op", v: op };
    }
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Interpreter treści strony: zbiera kolory, obrazy (z faktyczną rozdzielczością), fonty, rozmiary tekstu i ustawienia nadruku.
  async function scanContent(doc, text, resources, startMatrix, unit, ctx, depth) {
    const stack = [];
    let ctm = startMatrix.slice();
    let fill = { family: "Gray", v: [0] }, stroke = { family: "Gray", v: [0] };
    let fillCS = "Gray", strokeCS = "Gray";
    let font = null, fontSize = 0, tm = IDENTITY, renderMode = 0, overprintFill = false, overprintStroke = false;
    let operands = [];
    const fontsRes = doc.get(resources, "Font"), xobjects = doc.get(resources, "XObject"), extg = doc.get(resources, "ExtGState");
    const fontCache = new Map();

    const paint = (color, kind) => { ctx.vector[color.family] = (ctx.vector[color.family] || 0) + 1; if (kind === "fill" && overprintFill && isWhite(color)) ctx.whiteOverprint++; };
    const showText = async (hasGlyphs) => {
      if (renderMode === 3 || !hasGlyphs) return;
      const size = Math.abs(fontSize) * areaScale(mul(tm, ctm)) * unit;
      if (!(size > 0)) return;
      ctx.textRuns++;
      ctx.vector[fill.family] = (ctx.vector[fill.family] || 0) + 1;
      if (font) ctx.fontsUsed.set(font.key, font);
      const label = font ? font.name : "?";
      if (!ctx.minText || size < ctx.minText.size) ctx.minText = { size, font: label };
      if (fill.family === "CMYK" && fill.v.length === 4) {
        const [c, m, y, k] = fill.v;
        if (k >= 0.8 && c + m + y > 0.15 && size < 14) ctx.richBlackSmall++;
      }
      if (fill.family === "RGB") ctx.rgbText++;
    };
    const fontFor = async (name) => {
      if (fontCache.has(name)) return fontCache.get(name);
      const ref = fontsRes && fontsRes[name.slice(1)];
      const info = await describeFont(doc, ref, ctx);
      fontCache.set(name, info);
      return info;
    };

    for (const token of contentTokens(text)) {
      if (ctx.deadline && Date.now() > ctx.deadline) { ctx.truncated = true; break; }
      if (token.t === "inline-image") {
        const d = token.v || {};
        const w = Number(d.W ?? d.Width), h = Number(d.H ?? d.Height);
        if (w > 0 && h > 0) {
          const family = d.IM === true || d.ImageMask === true ? "Gray" : await colorFamily(doc, d.CS ?? d.ColorSpace, resources, ctx);
          addImage(ctx, { w, h, family, ctm, unit, inline: true, mask: d.IM === true || d.ImageMask === true });
        }
        operands = []; continue;
      }
      if (token.t !== "op") { operands.push(token); if (operands.length > 64) operands.shift(); continue; }
      const op = token.v;
      const nums = operands.filter(o => o.t === "num").map(o => o.v);
      const last = operands[operands.length - 1];
      switch (op) {
        case "q": stack.push({ ctm, fill, stroke, fillCS, strokeCS, font, fontSize, tm, renderMode, overprintFill, overprintStroke }); break;
        case "Q": { const st = stack.pop(); if (st) ({ ctm, fill, stroke, fillCS, strokeCS, font, fontSize, tm, renderMode, overprintFill, overprintStroke } = st); break; }
        case "cm": if (nums.length >= 6) ctm = mul(nums.slice(-6), ctm); break;
        case "gs": {
          const gs = last && last.t === "name" && extg ? doc.deref(extg[last.v.slice(1)]) : null;
          if (gs && typeof gs === "object") {
            if (doc.deref(gs.op) === true) overprintFill = true; else if (gs.op !== undefined) overprintFill = false;
            if (doc.deref(gs.OP) === true) overprintStroke = true; else if (gs.OP !== undefined) overprintStroke = false;
            if (overprintFill || overprintStroke) ctx.overprint = true;
            const ca = Number(doc.deref(gs.ca)), CA = Number(doc.deref(gs.CA));
            if ((Number.isFinite(ca) && ca < 1) || (Number.isFinite(CA) && CA < 1) || (doc.deref(gs.SMask) && doc.deref(gs.SMask) !== "/None") || (doc.deref(gs.BM) && !["/Normal", "/Compatible"].includes(doc.deref(gs.BM)))) ctx.transparency = true;
          }
          break;
        }
        case "g": if (nums.length >= 1) { fill = { family: "Gray", v: nums.slice(-1) }; fillCS = "Gray"; } break;
        case "G": if (nums.length >= 1) { stroke = { family: "Gray", v: nums.slice(-1) }; strokeCS = "Gray"; } break;
        case "rg": if (nums.length >= 3) { fill = { family: "RGB", v: nums.slice(-3) }; fillCS = "RGB"; } break;
        case "RG": if (nums.length >= 3) { stroke = { family: "RGB", v: nums.slice(-3) }; strokeCS = "RGB"; } break;
        case "k": if (nums.length >= 4) { fill = { family: "CMYK", v: nums.slice(-4) }; fillCS = "CMYK"; } break;
        case "K": if (nums.length >= 4) { stroke = { family: "CMYK", v: nums.slice(-4) }; strokeCS = "CMYK"; } break;
        case "cs": if (last && last.t === "name") { fillCS = await colorFamily(doc, last.v, resources, ctx); fill = { family: fillCS, v: [] }; } break;
        case "CS": if (last && last.t === "name") { strokeCS = await colorFamily(doc, last.v, resources, ctx); stroke = { family: strokeCS, v: [] }; } break;
        case "sc": case "scn": fill = { family: last && last.t === "name" ? "Pattern" : fillCS, v: nums }; break;
        case "SC": case "SCN": stroke = { family: last && last.t === "name" ? "Pattern" : strokeCS, v: nums }; break;
        case "f": case "F": case "f*": paint(fill, "fill"); break;
        case "S": case "s": paint(stroke, "stroke"); break;
        case "B": case "B*": case "b": case "b*": paint(fill, "fill"); paint(stroke, "stroke"); break;
        case "sh": {
          const shadings = doc.get(resources, "Shading");
          const sh = last && last.t === "name" && shadings ? doc.deref(shadings[last.v.slice(1)]) : null;
          if (sh && typeof sh === "object") { const family = await colorFamily(doc, sh.ColorSpace, resources, ctx); ctx.vector[family] = (ctx.vector[family] || 0) + 1; }
          break;
        }
        case "BT": tm = IDENTITY; break;
        case "Tf": if (last && operands.length >= 2) { const nameToken = operands[operands.length - 2]; if (nameToken.t === "name") { font = await fontFor(nameToken.v); } fontSize = Number(last.v) || 0; } break;
        case "Tm": if (nums.length >= 6) tm = nums.slice(-6); break;
        case "Tr": if (nums.length >= 1) renderMode = nums[nums.length - 1]; break;
        case "Tj": case "'": case '"': await showText(!!(last && last.t === "str" && last.v.length)); break;
        case "TJ": await showText(!!(last && last.t === "array" && last.v.some(item => item.t === "str" && item.v.length))); break;
        case "Do": {
          const name = last && last.t === "name" ? last.v.slice(1) : "";
          const ref = xobjects ? xobjects[name] : null;
          const entry = doc.entry(ref);
          const xo = entry ? entry.value : doc.deref(ref);
          if (!xo || typeof xo !== "object") break;
          const subtype = doc.deref(xo.Subtype);
          if (subtype === "/Image") {
            const w = Number(doc.deref(xo.Width)), h = Number(doc.deref(xo.Height));
            const isMask = doc.deref(xo.ImageMask) === true;
            const family = isMask ? "Gray" : await colorFamily(doc, xo.ColorSpace, resources, ctx);
            const filter = doc.deref(xo.Filter);
            const filterName = Array.isArray(filter) ? doc.deref(filter[filter.length - 1]) : filter;
            addImage(ctx, { w, h, family, ctm, unit, mask: isMask, jpeg: filterName === "/DCTDecode", id: entry ? entry.num : null });
          } else if (subtype === "/Form" && depth < 6 && ctx.formCalls < 4000) {
            ctx.formCalls++;
            const matrix = (doc.deref(xo.Matrix) || IDENTITY).map(v => Number(doc.deref(v)) || 0);
            const bytes = await doc.streamBytes(entry);
            if (bytes && ctx.contentBytes + bytes.length < MAX_CONTENT_BYTES) {
              ctx.contentBytes += bytes.length;
              const formResources = doc.deref(xo.Resources) || resources;
              await scanContent(doc, toBinaryString(bytes), formResources, mul(matrix.length === 6 ? matrix : IDENTITY, ctm), unit, ctx, depth + 1);
            }
          }
          break;
        }
        default: break;
      }
      operands = [];
    }
  }

  function isWhite(color) {
    if (color.family === "Gray") return color.v[0] >= 0.99;
    if (color.family === "RGB") return color.v.length === 3 && color.v.every(c => c >= 0.99);
    if (color.family === "CMYK") return color.v.length === 4 && color.v.every(c => c <= 0.01);
    return false;
  }

  function addImage(ctx, image) {
    const { w, h, family, ctm, unit } = image;
    if (!(w > 0) || !(h > 0)) return;
    if (!image.mask) ctx.images[family] = (ctx.images[family] || 0) + 1;
    const widthIn = Math.hypot(ctm[0], ctm[1]) * unit / 72, heightIn = Math.hypot(ctm[2], ctm[3]) * unit / 72;
    if (!(widthIn > 0) || !(heightIn > 0)) return;
    const ppi = Math.min(w / widthIn, h / heightIn);
    const tiny = widthIn * 25.4 < 3 && heightIn * 25.4 < 3;      // znaczniki, kropki — pomijamy
    ctx.imageList.push({ w, h, ppi, widthMm: widthIn * 25.4, heightMm: heightIn * 25.4, family, mask: !!image.mask, tiny, jpeg: !!image.jpeg });
  }

  async function describeFont(doc, ref, ctx) {
    const font = doc.deref(ref);
    const entry = doc.entry(ref);
    if (!font || typeof font !== "object") return { key: "?", name: "?", embedded: true, unknown: true };
    const subtype = doc.deref(font.Subtype);
    let base = String(doc.deref(font.BaseFont) || "").replace(/^\//, "");
    let embedded = false;
    if (subtype === "/Type3") embedded = true;
    else {
      let descriptor = null;
      if (subtype === "/Type0") {
        const desc = doc.deref((doc.deref(font.DescendantFonts) || [])[0]);
        descriptor = desc ? doc.deref(desc.FontDescriptor) : null;
        if (!base && desc) base = String(doc.deref(desc.BaseFont) || "").replace(/^\//, "");
      } else descriptor = doc.deref(font.FontDescriptor);
      embedded = !!(descriptor && (descriptor.FontFile || descriptor.FontFile2 || descriptor.FontFile3));
    }
    const name = base.replace(/^[A-Z]{6}\+/, "") || "?";
    return { key: (entry ? "o" + entry.num : "n" + name) + ":" + name, name, embedded, type3: subtype === "/Type3" };
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Analiza PDF
  async function analyzePdf(bytes, options = {}) {
    const doc = await new PdfDocument(bytes, options).load();
    const header = /%PDF-(\d\.\d)/.exec(doc.text.slice(0, 1024));
    const result = { kind: "pdf", version: header ? header[1] : "", encrypted: doc.encrypted, pages: [], warnings: doc.warnings.slice(0, 5) };
    if (doc.encrypted) return result;
    const info = doc.infoDictionary();
    if (info) {
      const text = value => { const v = doc.deref(value); return v && typeof v === "object" && typeof v.s === "string" ? v.s.replace(/[^\x20-\x7e\u00a0-\u00ff]/g, "").slice(0, 80) : ""; };
      result.producer = text(info.Producer); result.creator = text(info.Creator); result.title = text(info.Title);
      result.pdfx = info.GTS_PDFXVersion !== undefined ? (text(info.GTS_PDFXVersion) || "tak") : "";
    }
    const root = doc.rootDictionary();
    const pageNodes = doc.pageList();
    result.pageCount = pageNodes.length;
    if (!pageNodes.length) { result.unreadable = true; return result; }

    const ctx = {
      vector: {}, images: {}, imageList: [], spotNames: new Set(), iccSeen: new Set(), iccProfiles: [], fontsUsed: new Map(),
      minText: null, textRuns: 0, richBlackSmall: 0, rgbText: 0, overprint: false, whiteOverprint: 0, transparency: false,
      formCalls: 0, contentBytes: 0, truncated: false, deadline: Date.now() + (options.timeBudgetMs || TIME_BUDGET_MS)
    };

    // OutputIntent (np. FOGRA39)
    const intents = doc.deref(root && root.OutputIntents);
    result.outputIntents = [];
    if (Array.isArray(intents)) {
      for (const ref of intents) {
        const oi = doc.deref(ref);
        if (!oi || typeof oi !== "object") continue;
        const read = key => { const v = doc.deref(oi[key]); return v && typeof v === "object" && typeof v.s === "string" ? v.s.replace(/[^\x20-\x7e]/g, "").trim() : ""; };
        let profile = null;
        const profileEntry = doc.entry(oi.DestOutputProfile);
        if (profileEntry) profile = iccDescription(await doc.streamBytes(profileEntry));
        result.outputIntents.push({ id: read("OutputConditionIdentifier"), condition: read("OutputCondition"), registry: read("RegistryName"), subtype: doc.deref(oi.S) || "", profile });
      }
    }

    let analyzed = 0, undecoded = 0;
    for (let index = 0; index < pageNodes.length; index++) {
      const { node, inherited } = pageNodes[index];
      const unit = Number(doc.deref(node.UserUnit)) || 1;
      const media = readBox(doc, inherited.MediaBox);
      const crop = readBox(doc, inherited.CropBox);
      const trim = readBox(doc, node.TrimBox), bleed = readBox(doc, node.BleedBox), art = readBox(doc, node.ArtBox);
      const rotate = Number(doc.deref(inherited.Rotate)) || 0;
      const page = { index: index + 1, unit, rotate, media, crop, trim, bleed, art, mediaMm: boxMm(media, unit), trimMm: boxMm(trim, unit) };
      if (media) {
        const outer = bleed || crop || media;
        page.outerMm = boxMm(outer, unit);
        if (trim) {
          page.bleedMm = {
            left: (trim.x0 - outer.x0) * PT_MM * unit, right: (outer.x1 - trim.x1) * PT_MM * unit,
            bottom: (trim.y0 - outer.y0) * PT_MM * unit, top: (outer.y1 - trim.y1) * PT_MM * unit
          };
        }
      }
      result.pages.push(page);
      if (index < MAX_PAGES_ANALYZED && !ctx.truncated) {
        try {
          const contents = doc.deref(node.Contents);
          const refs = Array.isArray(contents) ? contents : (node.Contents ? [node.Contents] : []);
          const resources = doc.deref(inherited.Resources) || {};
          const parts = [];
          let size = 0;
          for (const ref of refs) {
            const data = await doc.streamBytes(doc.entry(ref));
            if (data) { parts.push(toBinaryString(data)); size += data.length; }
            else if (doc.entry(ref) && doc.entry(ref).stream) undecoded++;
          }
          if (size && ctx.contentBytes + size < MAX_CONTENT_BYTES) {
            ctx.contentBytes += size;
            await scanContent(doc, parts.join("\n"), resources, IDENTITY, unit, ctx, 0);
          }
          // kolory ustawione tylko w zasobach strony (np. obrazy tła ustawione w formularzach)
          analyzed++;
        } catch (error) { result.warnings.push(`strona ${index + 1}: ${error.message}`); }
        if (index % 3 === 2) await sleep();
      }
    }
    result.pagesAnalyzed = analyzed;
    result.contentUnreadable = undecoded > 0 && ctx.contentBytes === 0;   // np. przeglądarka bez DecompressionStream albo nietypowy filtr — nie udajemy, że treść jest czysta
    result.truncated = ctx.truncated || pageNodes.length > MAX_PAGES_ANALYZED;
    result.colors = { vector: ctx.vector, images: ctx.images, spotNames: [...ctx.spotNames].slice(0, 8), iccProfiles: dedupeProfiles(ctx.iccProfiles) };
    result.images = ctx.imageList.filter(image => !image.tiny);
    result.fonts = [...ctx.fontsUsed.values()].map(f => ({ name: f.name, embedded: f.embedded, type3: !!f.type3 }));
    result.text = { runs: ctx.textRuns, minSizePt: ctx.minText ? ctx.minText.size : null, minFont: ctx.minText ? ctx.minText.font : "", richBlackSmall: ctx.richBlackSmall, rgbText: ctx.rgbText };
    result.overprint = { used: ctx.overprint, whiteOverprint: ctx.whiteOverprint };
    result.transparency = ctx.transparency;
    return result;
  }
  function dedupeProfiles(list) {
    const seen = new Set(), out = [];
    for (const p of list) { const key = p.space + "|" + p.name; if (!seen.has(key)) { seen.add(key); out.push(p); } }
    return out.slice(0, 6);
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Analiza JPG i PNG
  function analyzeJpeg(bytes) {
    const result = { kind: "image", format: "JPEG", w: 0, h: 0, family: "RGB", dpi: null, icc: null };
    if (bytes[0] !== 0xff || bytes[1] !== 0xd8) { result.invalid = true; return result; }
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let i = 2, adobe = false;
    const iccChunks = [];
    while (i + 4 <= bytes.length) {
      if (bytes[i] !== 0xff) { i++; continue; }
      let marker = bytes[i + 1];
      if (marker === 0xff) { i++; continue; }
      if (marker === 0xd8 || (marker >= 0xd0 && marker <= 0xd7) || marker === 0x01) { i += 2; continue; }
      if (marker === 0xd9 || marker === 0xda) break;
      const length = view.getUint16(i + 2);
      const body = i + 4;
      if (marker === 0xe0 && length >= 14 && String.fromCharCode(...bytes.subarray(body, body + 4)) === "JFIF") {
        const units = bytes[body + 7], xd = view.getUint16(body + 8), yd = view.getUint16(body + 10);
        if (units === 1 && xd > 0 && yd > 0) result.dpi = { x: xd, y: yd, source: "JFIF" };
        else if (units === 2 && xd > 0 && yd > 0) result.dpi = { x: xd * 2.54, y: yd * 2.54, source: "JFIF" };
      } else if (marker === 0xe1 && String.fromCharCode(...bytes.subarray(body, body + 4)) === "Exif" && !result.dpi) {
        const exif = exifResolution(bytes, body + 6, length - 8);
        if (exif) result.dpi = { ...exif, source: "EXIF" };
      } else if (marker === 0xe2 && String.fromCharCode(...bytes.subarray(body, body + 11)) === "ICC_PROFILE") {
        iccChunks.push({ seq: bytes[body + 12], data: bytes.subarray(body + 14, i + 2 + length) });
      } else if (marker === 0xee && String.fromCharCode(...bytes.subarray(body, body + 5)) === "Adobe") {
        adobe = true;
      } else if ([0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf].includes(marker)) {
        result.h = view.getUint16(body + 1); result.w = view.getUint16(body + 3); result.components = bytes[body + 5];
      }
      i += 2 + length;
    }
    result.family = result.components === 4 ? "CMYK" : result.components === 1 ? "Gray" : "RGB";
    if (iccChunks.length) {
      iccChunks.sort((a, b) => a.seq - b.seq);
      const total = iccChunks.reduce((s, c) => s + c.data.length, 0), joined = new Uint8Array(total);
      let offset = 0;
      for (const c of iccChunks) { joined.set(c.data, offset); offset += c.data.length; }
      result.icc = iccDescription(joined) || { space: "", name: "" };
    }
    result.adobe = adobe;
    if (!result.w || !result.h) result.invalid = true;
    return result;
  }
  function exifResolution(bytes, start, length) {
    try {
      const view = new DataView(bytes.buffer, bytes.byteOffset + start, Math.max(8, length));
      const little = view.getUint16(0) === 0x4949;
      const u16 = o => view.getUint16(o, little), u32 = o => view.getUint32(o, little);
      let ifd = u32(4), x = 0, y = 0, unit = 2;
      const count = u16(ifd);
      for (let k = 0; k < Math.min(count, 60); k++) {
        const e = ifd + 2 + k * 12, tag = u16(e);
        if (tag === 0x011a || tag === 0x011b) { const off = u32(e + 8), value = u32(off) / (u32(off + 4) || 1); if (tag === 0x011a) x = value; else y = value; }
        else if (tag === 0x0128) unit = u16(e + 8);
      }
      if (x > 0 && y > 0) return unit === 3 ? { x: x * 2.54, y: y * 2.54 } : { x, y };
    } catch (error) { /* brak EXIF */ }
    return null;
  }
  function analyzePng(bytes) {
    const result = { kind: "image", format: "PNG", w: 0, h: 0, family: "RGB", dpi: null, icc: null, alpha: false };
    const sig = [137, 80, 78, 71, 13, 10, 26, 10];
    if (sig.some((b, k) => bytes[k] !== b)) { result.invalid = true; return result; }
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let i = 8;
    while (i + 12 <= bytes.length) {
      const length = view.getUint32(i), type = String.fromCharCode(...bytes.subarray(i + 4, i + 8)), body = i + 8;
      if (type === "IHDR") {
        result.w = view.getUint32(body); result.h = view.getUint32(body + 4);
        const colorType = bytes[body + 9];
        result.family = colorType === 0 || colorType === 4 ? "Gray" : "RGB";
        result.alpha = colorType === 4 || colorType === 6;
      } else if (type === "pHYs" && bytes[body + 8] === 1) {
        const px = view.getUint32(body), py = view.getUint32(body + 4);
        if (px > 0 && py > 0) result.dpi = { x: px * 0.0254, y: py * 0.0254, source: "PNG" };
      } else if (type === "iCCP") {
        let end = body; while (end < body + 80 && bytes[end] !== 0) end++;
        result.icc = { space: "RGB", name: String.fromCharCode(...bytes.subarray(body, end)) };
      } else if (type === "sRGB" && !result.icc) result.icc = { space: "RGB", name: "sRGB" };
      else if (type === "IDAT") break;
      i += 12 + length;
    }
    if (!result.w || !result.h) result.invalid = true;
    return result;
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Nazwa pliku
  const POLISH = { "ą": "a", "ć": "c", "ę": "e", "ł": "l", "ń": "n", "ó": "o", "ś": "s", "ź": "z", "ż": "z", "Ą": "A", "Ć": "C", "Ę": "E", "Ł": "L", "Ń": "N", "Ó": "O", "Ś": "S", "Ź": "Z", "Ż": "Z" };
  function suggestFileName(name) {
    const dot = name.lastIndexOf(".");
    const base = dot > 0 ? name.slice(0, dot) : name, ext = dot > 0 ? name.slice(dot).toLowerCase() : "";
    let clean = base.replace(/[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]/g, ch => POLISH[ch] || ch).normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    clean = clean.replace(/[^A-Za-z0-9._-]+/g, "_").replace(/\.+/g, "_").replace(/_{2,}/g, "_").replace(/^[_.-]+|[_.-]+$/g, "");
    return (clean || "plik").slice(0, 60) + ext;
  }
  function checkFileName(name) {
    const problems = [];
    if (/[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]/.test(name)) problems.push("diacritics");
    else if (/[^\x00-\x7f]/.test(name)) problems.push("nonascii");
    if (/\s/.test(name)) problems.push("spaces");
    if (/[^\x00-\x7f\sA-Za-z0-9._-]/.test(name.replace(/[^\x00-\x7f]/g, "")) ) problems.push("special");
    const dot = name.lastIndexOf(".");
    if ((dot > 0 ? name.slice(0, dot) : name).includes(".")) problems.push("dots");
    if (name.length > 80) problems.push("long");
    if (/^(plik|file|document|dokument|bez nazwy|untitled|nowy|new|scan|img|image|dsc)[\s_-]*\(?\d*\)?\./i.test(name)) problems.push("generic");
    return { ok: problems.length === 0, problems, suggestion: suggestFileName(name) };
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Punkt wejścia
  async function analyzeFile(bytes, name, options = {}) {
    if (!(bytes instanceof Uint8Array)) bytes = new Uint8Array(bytes);
    const out = { name: String(name || ""), size: bytes.length, nameCheck: checkFileName(String(name || "")) };
    if (bytes.length > MAX_BYTES) { out.kind = "toolarge"; return out; }
    if (bytes.length === 0) { out.kind = "empty"; return out; }
    const head = toBinaryString(bytes, 0, Math.min(bytes.length, 1024));
    try {
      if (head.includes("%PDF-")) Object.assign(out, await analyzePdf(bytes, options));
      else if (bytes[0] === 0xff && bytes[1] === 0xd8) Object.assign(out, analyzeJpeg(bytes));
      else if (bytes[0] === 137 && bytes[1] === 80 && bytes[2] === 78 && bytes[3] === 71) Object.assign(out, analyzePng(bytes));
      else out.kind = "unsupported";
    } catch (error) {
      out.kind = "error"; out.error = String(error && error.message || error);
    }
    return out;
  }

  // ---------------------------------------------------------------------------------------------------------------------------
  // Raport: checklista z wynikami po polsku i angielsku
  function matchStandard(wMm, hMm, tol) {
    for (const [name, a, b] of STANDARD_FORMATS) {
      if ((Math.abs(wMm - a) <= tol && Math.abs(hMm - b) <= tol) || (Math.abs(wMm - b) <= tol && Math.abs(hMm - a) <= tol)) return name;
    }
    return "";
  }
  function inferBleed(outerW, outerH, format) {
    // zwraca spad (mm na stronę), jeśli rozmiar zewnętrzny = format + 2×spad w obu wymiarach (z dowolną orientacją)
    for (const [fw, fh] of [[format.w, format.h], [format.h, format.w]]) {
      const dw = outerW - fw, dh = outerH - fh;
      if (dw >= -0.8 && dh >= -0.8 && Math.abs(dw - dh) <= 1.2 && dw <= 25) return Math.max(0, (dw + dh) / 4);
    }
    return null;
  }
  function detectBleedWithoutTrim(outerW, outerH) {
    // preferujemy kolejno: brak spadu, 3 mm, 5 mm, 2 mm, 1,5 mm, 4 mm
    for (const bleed of [0, 3, 5, 2, 1.5, 4]) {
      for (const [name, a, b] of STANDARD_FORMATS) {
        for (const [fw, fh] of [[a, b], [b, a]]) {
          if (Math.abs(outerW - (fw + 2 * bleed)) <= 0.8 && Math.abs(outerH - (fh + 2 * bleed)) <= 0.8) return { name, bleed, w: fw, h: fh };
        }
      }
    }
    return null;
  }

  const fmt = n => (Math.round(n * 10) / 10).toLocaleString("pl-PL", { maximumFractionDigits: 1 });
  const sizeText = (bytes, locale) => bytes >= 1048576 ? `${(bytes / 1048576).toLocaleString(locale, { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(bytes / 1024)).toLocaleString(locale)} KB`;
  const fmtEn = n => (Math.round(n * 10) / 10).toLocaleString("en-GB", { maximumFractionDigits: 1 });
  // Tekst dwujęzyczny: t(pl, en)
  const T = (pl, en) => ({ pl, en });

  function buildReport(analysis, options = {}) {
    const kind = options.kind === "large" ? "large" : "small";
    const format = options.format && options.format.w > 0 && options.format.h > 0 ? options.format : null;
    const requiredBleed = Number.isFinite(options.bleedMm) ? options.bleedMm : 3;
    const items = [];
    const add = (group, id, status, title, text) => items.push({ group, id, status, title, text });
    const group = { size: 1, color: 2, image: 3, text: 4, tech: 5, name: 6 };
    const info = [];

    if (analysis.kind === "toolarge") {
      add(group.size, "file", "info", T("Plik jest za duży do sprawdzenia w przeglądarce", "The file is too large to check in the browser"), T("Sprawdzamy w przeglądarce pliki do 150 MB. Większy plik możesz mimo to dodać do zamówienia — przejrzymy go w drukarni.", "We check files up to 150 MB in the browser. You can still add a larger file to your order — we will review it at the print shop."));
    } else if (analysis.kind === "empty") {
      add(group.size, "file", "fail", T("Plik jest pusty", "The file is empty"), T("Wybrany plik nie zawiera danych. Zapisz go ponownie i spróbuj jeszcze raz.", "The selected file has no data. Save it again and retry."));
    } else if (analysis.kind === "unsupported") {
      add(group.size, "file", "info", T("Tego typu pliku nie sprawdzimy automatycznie", "We cannot check this file type automatically"), T("Automatycznie sprawdzamy PDF, JPG i PNG. Do druku najlepszy jest PDF z osadzonymi fontami i spadami (3 mm). Plik możesz dodać do zamówienia, a my go obejrzymy.", "We check PDF, JPG and PNG automatically. PDF with embedded fonts and 3 mm bleed is best for print. You can still add the file to your order and we will review it."));
    } else if (analysis.kind === "error") {
      add(group.size, "file", "warn", T("Nie udało się odczytać pliku", "The file could not be read"), T("Plik może być uszkodzony albo zapisany w nietypowy sposób. Zapisz go ponownie jako PDF i spróbuj jeszcze raz.", "The file may be damaged or saved in an unusual way. Save it again as PDF and retry."));
    } else if (analysis.kind === "pdf") {
      buildPdf(analysis, { kind, format, requiredBleed, add, group, info });
    } else if (analysis.kind === "image") {
      buildImage(analysis, { kind, format, requiredBleed, add, group, info });
    }

    // nazwa pliku (dla każdego typu)
    if (analysis.nameCheck) {
      const nc = analysis.nameCheck;
      if (nc.ok) add(group.name, "name", "ok", T("Nazwa pliku jest czytelna", "The file name is clean"), T(`„${analysis.name}” nie ma polskich znaków, spacji ani znaków specjalnych.`, `“${analysis.name}” has no accented characters, spaces or special characters.`));
      else {
        const pl = [], en = [];
        if (nc.problems.includes("diacritics")) { pl.push("polskie znaki"); en.push("Polish letters"); }
        if (nc.problems.includes("nonascii")) { pl.push("znaki spoza alfabetu łacińskiego"); en.push("non-Latin characters"); }
        if (nc.problems.includes("spaces")) { pl.push("spacje"); en.push("spaces"); }
        if (nc.problems.includes("special")) { pl.push("znaki specjalne"); en.push("special characters"); }
        if (nc.problems.includes("dots")) { pl.push("kropki w nazwie"); en.push("dots inside the name"); }
        if (nc.problems.includes("long")) { pl.push("zbyt długą nazwę"); en.push("a very long name"); }
        if (nc.problems.includes("generic")) { pl.push("ogólną nazwę, po której trudno rozpoznać plik"); en.push("a generic name that is hard to recognise"); }
        add(group.name, "name", "warn", T("Nazwę pliku warto poprawić", "The file name could be better"), T(`Nazwa zawiera: ${pl.join(", ")}. Zalecamy np. „${nc.suggestion}” — najlepiej w stylu Ulotka_FirmaXYZ_A5_CMYK.pdf.`, `The name contains: ${en.join(", ")}. We suggest e.g. “${nc.suggestion}” — ideally like Flyer_CompanyXYZ_A5_CMYK.pdf.`));
      }
    }

    // pozycje do sprawdzenia ręcznie (zawsze)
    if (["pdf", "image"].includes(analysis.kind)) {
      add(group.size, "safe-margin", "manual", T("Bezpieczny margines: sprawdź ręcznie", "Safe margin: check manually"), T("Ważne teksty i logo powinny leżeć co najmniej 3–5 mm od linii cięcia. Tego nie da się wiarygodnie ocenić automatycznie.", "Important text and logos should sit at least 3–5 mm from the trim line. This cannot be judged reliably by software."));
      if (analysis.kind === "pdf") add(group.tech, "overprint-preview", "manual", T("Podgląd nadruku: sprawdź ręcznie", "Overprint preview: check manually"), T("W Acrobacie włącz „Podgląd nadruku” (Overprint Preview) i upewnij się, że nic nie znika ani się nie nadrukowuje przypadkiem.", "In Acrobat turn on Overprint Preview and make sure nothing disappears or overprints by accident."));
      if (analysis.kind === "pdf") add(group.color, "rich-black", analysis.text && analysis.text.richBlackSmall ? "warn" : "manual", T("Głęboka czerń: sprawdź ręcznie", "Rich black: check manually"), T("Duże czarne tła mogą mieć czerń złożoną (rich black), ale mały czarny tekst powinien być tylko 100% K.", "Large black backgrounds may use rich black, but small black text should be 100% K only."));
    }

    const counts = { ok: 0, warn: 0, fail: 0, info: 0, manual: 0 };
    items.forEach(item => { counts[item.status]++; });
    let verdict = "ok";
    if (counts.fail) verdict = "fail"; else if (counts.warn) verdict = "warn";
    if (["unsupported", "toolarge"].includes(analysis.kind)) verdict = "info";
    items.sort((x, y) => x.group - y.group);
    return { verdict, counts, items, info, analysis: { kind: analysis.kind, name: analysis.name, size: analysis.size } };
  }

  function buildPdf(a, { kind, format, requiredBleed, add, group, info }) {
    if (a.encrypted) { add(group.size, "file", "fail", T("Plik PDF jest zabezpieczony hasłem", "The PDF is password-protected"), T("Nie możemy go sprawdzić ani wydrukować. Zapisz PDF bez hasła i bez ograniczeń edycji, a potem sprawdź go ponownie.", "We cannot check or print it. Save the PDF without a password or restrictions and check it again.")); return; }
    if (a.unreadable || !a.pages.length) { add(group.size, "file", "warn", T("Nie udało się odczytać stron PDF", "The PDF pages could not be read"), T("Plik może być uszkodzony. Zapisz go ponownie (np. Eksport do PDF) i spróbuj jeszcze raz.", "The file may be damaged. Save it again (e.g. Export to PDF) and retry.")); return; }

    info.push(T(`Stron: ${a.pageCount}`, `Pages: ${a.pageCount}`));
    if (a.version) info.push(T(`Wersja PDF: ${a.version}${a.pdfx ? " (PDF/X)" : ""}`, `PDF version: ${a.version}${a.pdfx ? " (PDF/X)" : ""}`));
    if (a.producer || a.creator) info.push(T(`Program: ${[a.creator, a.producer].filter(Boolean).join(" / ")}`, `Created with: ${[a.creator, a.producer].filter(Boolean).join(" / ")}`));
    info.push(T(`Rozmiar pliku: ${sizeText(a.size, "pl-PL")}`, `File size: ${sizeText(a.size, "en-GB")}`));
    if (a.truncated) info.push(T(`Analiza treści objęła pierwsze ${a.pagesAnalyzed} stron.`, `Content analysis covered the first ${a.pagesAnalyzed} pages.`));

    // --- format i spady
    const first = a.pages[0];
    const sizes = new Map();
    a.pages.forEach(p => { const m = p.trimMm || p.outerMm || p.mediaMm; if (m) { const key = `${Math.round(Math.min(m.w, m.h))}×${Math.round(Math.max(m.w, m.h))}`; sizes.set(key, (sizes.get(key) || 0) + 1); } });
    const hasTrim = !!first.trim;
    let netW = 0, netH = 0, bleedMin = null, bleedKnown = false, recognised = "";
    const outer = first.outerMm || first.mediaMm;
    if (hasTrim) {
      netW = first.trimMm.w; netH = first.trimMm.h;
      const b = first.bleedMm;
      if (b) { bleedMin = Math.min(b.left, b.right, b.top, b.bottom); bleedKnown = true; }
    } else if (outer) {
      if (format) {
        const bleed = inferBleed(outer.w, outer.h, format);
        if (bleed !== null) { netW = format.w; netH = format.h; bleedMin = bleed; bleedKnown = true; }
        else { netW = outer.w; netH = outer.h; }
      } else {
        const guess = detectBleedWithoutTrim(outer.w, outer.h);
        if (guess) { netW = guess.w; netH = guess.h; bleedMin = guess.bleed; bleedKnown = true; recognised = guess.name; }
        else { netW = outer.w; netH = outer.h; }
      }
    }
    const nameOfSize = matchStandard(netW, netH, 1.2);
    const sizeLabel = `${fmt(netW)} × ${fmt(netH)} mm`, sizeLabelEn = `${fmtEn(netW)} × ${fmtEn(netH)} mm`;
    if (format) {
      const ok = (Math.abs(netW - format.w) <= 1 && Math.abs(netH - format.h) <= 1) || (Math.abs(netW - format.h) <= 1 && Math.abs(netH - format.w) <= 1);
      if (ok) add(group.size, "size", "ok", T("Format netto zgadza się z wybranym", "Trimmed size matches your choice"), T(`Plik ma ${sizeLabel}${hasTrim ? " po przycięciu" : ""} — tyle, ile wybrano (${fmt(format.w)} × ${fmt(format.h)} mm).`, `The file is ${sizeLabelEn}${hasTrim ? " after trimming" : ""} — as selected (${fmtEn(format.w)} × ${fmtEn(format.h)} mm).`));
      else add(group.size, "size", "fail", T("Format netto różni się od wybranego", "Trimmed size differs from your choice"), T(`Wybrano ${fmt(format.w)} × ${fmt(format.h)} mm, a plik ma ${sizeLabel}${hasTrim ? " (ramka cięcia)" : " (wymiar strony)"}. Popraw format dokumentu albo wybierz właściwy format w sklepie.`, `You selected ${fmtEn(format.w)} × ${fmtEn(format.h)} mm but the file is ${sizeLabelEn}${hasTrim ? " (trim box)" : " (page size)"}. Fix the document size or pick the correct size in the shop.`));
    } else if (recognised) {
      add(group.size, "size", "ok", T(`Rozpoznano format ${recognised}`, `Recognised size ${recognised}`), T(`Plik ma ${sizeLabel} netto${bleedMin > 0.15 ? ` (strona ${fmt(outer.w)} × ${fmt(outer.h)} mm ze spadem)` : ""}. Wybierz format w oknie, żeby porównać go z zamówieniem.`, `The file is ${sizeLabelEn} trimmed${bleedMin > 0.15 ? ` (page ${fmtEn(outer.w)} × ${fmtEn(outer.h)} mm including bleed)` : ""}. Select a size above to compare it with your order.`));
    } else {
      add(group.size, "size", "info", T(`Wymiar strony: ${sizeLabel}${nameOfSize ? ` (${nameOfSize})` : ""}`, `Page size: ${sizeLabelEn}${nameOfSize ? ` (${nameOfSize})` : ""}`), hasTrim ? T("Wybierz format wydruku, a sprawdzimy, czy zgadza się z plikiem.", "Select the print size and we will check that it matches the file.") : T("Wybierz format wydruku, a porównamy go z plikiem i oszacujemy spady.", "Select the print size and we will compare it with the file and estimate the bleed."));
    }
    if (sizes.size > 1) add(group.size, "sizes", "warn", T("Strony mają różne rozmiary", "Pages have different sizes"), T(`W pliku są strony o rozmiarach: ${[...sizes.entries()].map(([k, n]) => `${k} mm (${n}×)`).join(", ")}. Zwykle wszystkie strony powinny mieć ten sam format.`, `The file has pages of different sizes: ${[...sizes.entries()].map(([k, n]) => `${k} mm (${n}×)`).join(", ")}. Normally all pages should share one size.`));

    if (bleedKnown) {
      const b = bleedMin;
      if (b >= requiredBleed - 0.15) add(group.size, "bleed", "ok", T(`Spady: ok. ${fmt(b)} mm z każdej strony`, `Bleed: ${fmtEn(b)} mm on every side`), T(`Plik ma spad co najmniej ${fmt(requiredBleed)} mm z każdej strony${hasTrim ? "" : " (oszacowany z wymiaru strony)"}. Pamiętaj, żeby tło i zdjęcia faktycznie wychodziły aż do krawędzi spadu.`, `The file has at least ${fmtEn(requiredBleed)} mm of bleed on every side${hasTrim ? "" : " (estimated from the page size)"}. Make sure backgrounds and photos really extend to the bleed edge.`));
      else if (b >= 1.4) add(group.size, "bleed", "warn", T(`Spady: tylko ${fmt(b)} mm`, `Bleed: only ${fmtEn(b)} mm`), T(`Zalecamy ${fmt(requiredBleed)} mm. Przy zadrukach pełnych (tło do krawędzi) przy cięciu może wyjść biała kreska.`, `We recommend ${fmtEn(requiredBleed)} mm. With full-bleed backgrounds a white sliver may show after cutting.`));
      else add(group.size, "bleed", "warn", T(b <= 0.15 ? "Brak spadów" : `Spady: tylko ${fmt(b)} mm`, b <= 0.15 ? "No bleed" : `Bleed: only ${fmtEn(b)} mm`), T(`Tło i grafiki, które sięgają krawędzi, muszą wychodzić ${fmt(requiredBleed)} mm poza linię cięcia. Bez tego po przycięciu mogą zostać białe krawędzie. Jeśli w projekcie nie ma tła do krawędzi, spady nie są potrzebne.`, `Backgrounds and images that touch the edge must extend ${fmtEn(requiredBleed)} mm beyond the trim line. Otherwise white edges may remain after cutting. If nothing touches the edge, bleed is not required.`));
    } else {
      add(group.size, "bleed", "manual", T("Spady: nie udało się ocenić", "Bleed: could not be determined"), T(`Plik nie ma ramki cięcia, a jego wymiar nie pasuje do znanego formatu. Wybierz format w oknie albo upewnij się, że tło wychodzi ${fmt(requiredBleed)} mm poza linię cięcia.`, `The file has no trim box and its size matches no known format. Select a size above or make sure backgrounds extend ${fmtEn(requiredBleed)} mm beyond the trim line.`));
    }

    if (a.contentUnreadable) {
      add(group.color, "content", "info", T("Nie udało się odczytać zawartości stron", "The page contents could not be read"), T("Format i spady sprawdziliśmy, ale kolorów, obrazów, fontów i tekstu nie dało się ocenić (plik używa nietypowej kompresji albo przeglądarka jej nie obsługuje). Sprawdź je ręcznie w Acrobacie albo zapisz PDF ponownie jako PDF/X-4 i spróbuj jeszcze raz.", "We checked size and bleed, but colours, images, fonts and text could not be assessed (the file uses an unusual compression or your browser does not support it). Check them manually in Acrobat or save the PDF again as PDF/X-4 and retry."));
      return;
    }

    // --- kolory
    const vec = a.colors.vector, img = a.colors.images;
    const rgbVec = vec.RGB || 0, rgbImg = img.RGB || 0, cmykAny = (vec.CMYK || 0) + (img.CMYK || 0), grayAny = (vec.Gray || 0) + (img.Gray || 0);
    const spotAny = (vec.Spot || 0) + (img.Spot || 0);
    if (rgbVec || rgbImg) {
      const partsPl = [], partsEn = [];
      if (rgbImg) { partsPl.push(`obrazy RGB: ${rgbImg}`); partsEn.push(`RGB images: ${rgbImg}`); }
      if (rgbVec) { partsPl.push(`elementy wektorowe lub tekst w RGB: ${rgbVec}`); partsEn.push(`RGB vector shapes or text: ${rgbVec}`); }
      add(group.color, "color", "warn", T("W pliku są kolory RGB", "The file contains RGB colours"), T(`Drukarnia drukuje w CMYK, więc kolory RGB zostaną przeliczone i mogą wyglądać mniej intensywnie (zwłaszcza neony i nasycone błękity). Znaleziono: ${partsPl.join("; ")}. Zalecamy eksport do PDF w CMYK.`, `The press prints in CMYK, so RGB colours will be converted and may look duller (especially neons and saturated blues). Found: ${partsEn.join("; ")}. We recommend exporting a CMYK PDF.`));
    } else if (cmykAny || grayAny) {
      add(group.color, "color", "ok", cmykAny ? T("Kolory w CMYK", "Colours are CMYK") : T("Plik jest w odcieniach szarości", "The file is greyscale"), cmykAny ? T("Nie znaleźliśmy elementów w RGB.", "We found no RGB elements.") : T("Nie znaleźliśmy elementów w RGB — to dobre do druku czarno-białego.", "We found no RGB elements — fine for black-and-white printing."));
    } else {
      add(group.color, "color", "info", T("Nie wykryto kolorowych elementów", "No coloured elements detected"), T("Plik wygląda na pusty albo zawiera tylko elementy, których nie umiemy odczytać. Obejrzyj go w Acrobacie.", "The file looks empty or only contains elements we cannot read. Open it in Acrobat to double-check."));
    }
    if (spotAny) add(group.color, "spot", "info", T("Są kolory dodatkowe (np. Pantone)", "Spot colours present"), T(`Wykryto kolory dodatkowe${a.colors.spotNames.length ? `: ${a.colors.spotNames.join(", ")}` : ""}. W druku cyfrowym zostaną zamienione na CMYK; jeśli zależy Ci na konkretnym kolorze, napisz do nas.`, `Spot colours detected${a.colors.spotNames.length ? `: ${a.colors.spotNames.join(", ")}` : ""}. In digital printing they are converted to CMYK; if an exact colour matters, contact us.`));
    if (a.text.rgbText) add(group.color, "rgb-text", "warn", T("Tekst w kolorze RGB", "Text in RGB colour"), T(`Tekst ustawiony w RGB (${a.text.rgbText}×). Czarny tekst powinien mieć 100% K w CMYK, inaczej przy druku może się „rozjeżdżać”.`, `Text set in RGB (${a.text.rgbText}×). Black text should be 100% K in CMYK, otherwise it may look fuzzy in print.`));
    if (a.text.richBlackSmall) add(group.color, "rich-black-small", "warn", T("Drobny tekst w czerni złożonej", "Small text in rich black"), T(`Wykryto ${a.text.richBlackSmall}× drobny tekst złożony z kilku farb (C, M, Y i K). Przy małych literach najlepsza jest czerń 100% K — mniejsze ryzyko przesunięcia kolorów na krawędziach liter.`, `Found ${a.text.richBlackSmall}× small text mixed from several inks (C, M, Y and K). For small type use 100% K black — less risk of colour fringing.`));
    const oi = a.outputIntents && a.outputIntents[0];
    const cmykProfile = (a.colors.iccProfiles || []).find(p => p.space === "CMYK" && p.name);
    const profileText = oi ? [oi.id, oi.condition, oi.profile && oi.profile.name].filter(Boolean)[0] || "" : (cmykProfile ? cmykProfile.name : "");
    if (oi || cmykProfile) {
      const good = /fogra|pso|iso coated|coated v2|swop|gracol/i.test(profileText);
      add(group.color, "icc", good ? "ok" : "info", T(`Profil kolorów: ${profileText || "osadzony"}`, `Colour profile: ${profileText || "embedded"}`), good ? T("Plik ma osadzony profil CMYK typowy dla druku offsetowego i cyfrowego (np. FOGRA39).", "The file has an embedded CMYK profile typical for print (e.g. FOGRA39).") : T("Plik ma osadzony profil kolorów. Sprawdź, czy jest zgodny z wymaganiami drukarni (zwykle FOGRA39 / PSO Coated v3).", "The file has an embedded colour profile. Check it matches the printer's requirements (usually FOGRA39 / PSO Coated v3)."));
    } else if (cmykAny) {
      add(group.color, "icc", "info", T("Brak osadzonego profilu kolorów", "No embedded colour profile"), T("To normalne dla plików „prosto z programu”. Jeśli kolory są dla Ciebie krytyczne, wyeksportuj PDF/X-1a lub PDF/X-4 z profilem FOGRA39.", "This is common for files straight from design software. If colours are critical, export PDF/X-1a or PDF/X-4 with the FOGRA39 profile."));
    }

    // --- obrazy
    const imgs = a.images || [];
    const bitmap = imgs.filter(i => !i.mask);
    const limits = kind === "large" ? { ok: 150, warn: 72 } : { ok: 300, warn: 150 };
    if (!bitmap.length) {
      add(group.image, "dpi", "ok", T("Brak obrazów rastrowych", "No raster images"), T("Plik zawiera tylko grafikę wektorową i tekst — nie ma tu problemu z rozdzielczością.", "The file only contains vector graphics and text — resolution is not an issue."));
    } else {
      const lowest = bitmap.reduce((m, i) => i.ppi < m.ppi ? i : m, bitmap[0]);
      const below = bitmap.filter(i => i.ppi < limits.ok);
      const ppi = Math.round(lowest.ppi);
      if (lowest.ppi >= limits.ok * 0.95) add(group.image, "dpi", "ok", T(`Rozdzielczość obrazów: od ${ppi} ppi`, `Image resolution: from ${ppi} ppi`), T(`Najniższa rozdzielczość w pliku (obrazów: ${bitmap.length}) to ${ppi} ppi przy docelowym rozmiarze — wystarczająco dla ${kind === "large" ? "dużego formatu" : "małego formatu"}.`, `The lowest resolution in the file (${bitmap.length} images) is ${ppi} ppi at final size — enough for ${kind === "large" ? "large format" : "small format"}.`));
      else if (lowest.ppi >= limits.warn) add(group.image, "dpi", "warn", T(`Rozdzielczość obrazów: nawet ${ppi} ppi`, `Image resolution: as low as ${ppi} ppi`), T(`Obrazy poniżej ${limits.ok} ppi przy docelowym rozmiarze: ${below.length} z ${bitmap.length}. ${kind === "large" ? "Dla dużego formatu to jeszcze akceptowalne, ale detale mogą być miękkie." : "Dla małego formatu zalecamy 300 ppi — zdjęcia mogą wyjść mało ostre."} Użyj większych plików źródłowych.`, `Images below ${limits.ok} ppi at final size: ${below.length} of ${bitmap.length}. ${kind === "large" ? "Acceptable for large format, but fine detail may look soft." : "For small formats we recommend 300 ppi — photos may look soft."} Use larger source files.`));
      else add(group.image, "dpi", "fail", T(`Za niska rozdzielczość obrazu: ${ppi} ppi`, `Image resolution too low: ${ppi} ppi`), T(`Obrazy poniżej ${limits.warn} ppi przy docelowym rozmiarze: ${bitmap.filter(i => i.ppi < limits.warn).length} z ${bitmap.length} (najniższy: ${ppi} ppi, ${fmt(lowest.widthMm)} × ${fmt(lowest.heightMm)} mm). Będą wyraźnie rozpikselowane. Podmień je na większe.`, `Images below ${limits.warn} ppi at final size: ${bitmap.filter(i => i.ppi < limits.warn).length} of ${bitmap.length} (lowest: ${ppi} ppi, ${fmtEn(lowest.widthMm)} × ${fmtEn(lowest.heightMm)} mm). They will look clearly pixelated. Replace them with larger ones.`));
    }

    // --- tekst i fonty
    const fonts = a.fonts || [];
    const missing = fonts.filter(f => !f.embedded);
    if (missing.length) add(group.text, "fonts", "fail", T("Fonty nie są osadzone w pliku", "Fonts are not embedded"), T(`Brakujące fonty: ${missing.map(f => f.name).slice(0, 6).join(", ")}. Drukarnia nie będzie miała tych fontów, więc tekst może się zmienić. Zamień tekst na krzywe albo wyeksportuj PDF z osadzonymi fontami.`, `Missing fonts: ${missing.map(f => f.name).slice(0, 6).join(", ")}. The printer will not have them, so text may change. Convert text to outlines or export the PDF with fonts embedded.`));
    else if (fonts.length) add(group.text, "fonts", "ok", T("Fonty są osadzone", "Fonts are embedded"), T(`Wszystkie fonty w pliku (${fonts.length}) są osadzone, więc tekst nie zmieni się w drukarni. Zamiana na krzywe nie jest konieczna.`, `All fonts in the file (${fonts.length}) are embedded, so text will not change at the printer. Converting to outlines is not required.`));
    else add(group.text, "fonts", "ok", T("Brak fontów w pliku", "No fonts in the file"), T("Plik nie ma tekstu do wydrukowania albo tekst został zamieniony na krzywe — w obu przypadkach nic się nie zmieni w drukarni.", "The file has no live text or the text was converted to outlines — either way nothing will change at the printer."));
    if (a.text.minSizePt !== null && a.text.minSizePt !== undefined) {
      const size = a.text.minSizePt;
      if (size < 5) add(group.text, "min-size", "fail", T(`Bardzo drobny tekst: ${fmt(size)} pt`, `Very small text: ${fmtEn(size)} pt`), T(`Najmniejszy napis ma około ${fmt(size)} pt${a.text.minFont ? ` (${a.text.minFont})` : ""}. Poniżej 6 pt litery mogą się zlewać — zalecamy co najmniej 6–7 pt.`, `The smallest text is about ${fmtEn(size)} pt${a.text.minFont ? ` (${a.text.minFont})` : ""}. Below 6 pt letters may blur together — we recommend at least 6–7 pt.`));
      else if (size < 6) add(group.text, "min-size", "warn", T(`Drobny tekst: ${fmt(size)} pt`, `Small text: ${fmtEn(size)} pt`), T(`Najmniejszy napis ma około ${fmt(size)} pt. Zalecamy co najmniej 6–7 pt, a dla jasnego tekstu na ciemnym tle więcej.`, `The smallest text is about ${fmtEn(size)} pt. We recommend at least 6–7 pt, and more for light text on dark backgrounds.`));
      else add(group.text, "min-size", "ok", T(`Najmniejszy tekst: ${fmt(size)} pt`, `Smallest text: ${fmtEn(size)} pt`), T("Rozmiar najmniejszego napisu jest bezpieczny do druku.", "The smallest text size is safe for print."));
    }

    // --- ustawienia techniczne
    if (a.overprint.whiteOverprint) add(group.tech, "overprint", "fail", T("Biały obiekt z nadrukiem", "White object set to overprint"), T(`Wykryto ${a.overprint.whiteOverprint}× biały element z włączonym nadrukiem (overprint). Taki element może zniknąć w druku. Wyłącz nadruk dla białych obiektów.`, `Found ${a.overprint.whiteOverprint}× white elements with overprint enabled. Such elements can disappear in print. Turn overprint off for white objects.`));
    else if (a.overprint.used) add(group.tech, "overprint", "warn", T("W pliku jest włączony nadruk (overprint)", "Overprint is enabled in the file"), T("Nadruk jest czasem potrzebny (np. czarny tekst), ale może dać nieoczekiwane kolory. Włącz podgląd nadruku w Acrobacie i sprawdź plik.", "Overprint is sometimes intentional (e.g. black text) but can give unexpected colours. Turn on overprint preview in Acrobat and check the file."));
    else add(group.tech, "overprint", "ok", T("Nie wykryto ustawień nadruku", "No overprint settings detected"), T("Plik nie ma włączonego nadruku (overprint).", "The file has no overprint enabled."));
    if (a.transparency) info.push(T("W pliku są przezroczystości lub cienie — zwykle to nie problem, ale pomaga eksport PDF/X-4.", "The file uses transparency or shadows — usually fine; a PDF/X-4 export helps."));
    if (a.warnings && a.warnings.length) info.push(T("Część struktury pliku była nietypowa — wynik może być niepełny.", "Part of the file structure was unusual — the result may be incomplete."));
  }

  function buildImage(a, { kind, format, requiredBleed, add, group, info }) {
    if (a.invalid) { add(group.size, "file", "warn", T("Nie udało się odczytać obrazu", "The image could not be read"), T("Plik wygląda na uszkodzony. Zapisz go ponownie i spróbuj jeszcze raz.", "The file looks damaged. Save it again and retry.")); return; }
    info.push(T(`Format: ${a.format}, ${a.w} × ${a.h} px`, `Format: ${a.format}, ${a.w} × ${a.h} px`));
    if (a.dpi) info.push(T(`Zapisana rozdzielczość: ${Math.round(a.dpi.x)} dpi (${a.dpi.source})`, `Stored resolution: ${Math.round(a.dpi.x)} dpi (${a.dpi.source})`));
    info.push(T(`Rozmiar pliku: ${sizeText(a.size, "pl-PL")}`, `File size: ${sizeText(a.size, "en-GB")}`));
    const limits = kind === "large" ? { ok: 150, warn: 72 } : { ok: 300, warn: 150 };
    const at300 = { w: a.w / 300 * 25.4, h: a.h / 300 * 25.4 };
    if (format) {
      const fw = format.w + 2 * requiredBleed, fh = format.h + 2 * requiredBleed;
      const portraitImg = a.h >= a.w, portraitFmt = fh >= fw;
      const [tw, th] = portraitImg === portraitFmt ? [fw, fh] : [fh, fw];
      const ppi = Math.min(a.w / (tw / 25.4), a.h / (th / 25.4));
      const ratioImg = a.w / a.h, ratioFmt = tw / th;
      const ratioOff = Math.abs(ratioImg - ratioFmt) / ratioFmt;
      if (ppi >= limits.ok * 0.95) add(group.image, "dpi", "ok", T(`Rozdzielczość: ok. ${Math.round(ppi)} ppi na wybranym formacie`, `Resolution: about ${Math.round(ppi)} ppi at the selected size`), T(`Obraz ${a.w} × ${a.h} px rozciągnięty na ${fmt(format.w)} × ${fmt(format.h)} mm ze spadem ma około ${Math.round(ppi)} ppi — wystarczająco.`, `The ${a.w} × ${a.h} px image stretched over ${fmtEn(format.w)} × ${fmtEn(format.h)} mm with bleed gives about ${Math.round(ppi)} ppi — enough.`));
      else if (ppi >= limits.warn) add(group.image, "dpi", "warn", T(`Rozdzielczość: ok. ${Math.round(ppi)} ppi`, `Resolution: about ${Math.round(ppi)} ppi`), T(`Na wybranym formacie obraz ma około ${Math.round(ppi)} ppi. Zalecamy ${limits.ok} ppi${kind === "large" ? "" : " — zdjęcia mogą wyjść mało ostre"}. Użyj większego pliku źródłowego.`, `At the selected size the image is about ${Math.round(ppi)} ppi. We recommend ${limits.ok} ppi${kind === "large" ? "" : " — photos may look soft"}. Use a larger source file.`));
      else add(group.image, "dpi", "fail", T(`Za niska rozdzielczość: ok. ${Math.round(ppi)} ppi`, `Resolution too low: about ${Math.round(ppi)} ppi`), T(`Na wybranym formacie obraz ma tylko około ${Math.round(ppi)} ppi i będzie rozpikselowany. Potrzebny jest plik co najmniej ${Math.ceil(tw / 25.4 * limits.ok)} × ${Math.ceil(th / 25.4 * limits.ok)} px.`, `At the selected size the image is only about ${Math.round(ppi)} ppi and will look pixelated. You need at least ${Math.ceil(tw / 25.4 * limits.ok)} × ${Math.ceil(th / 25.4 * limits.ok)} px.`));
      if (ratioOff > 0.03) add(group.size, "size", "warn", T("Proporcje obrazu różnią się od formatu", "Image proportions differ from the format"), T("Obraz ma inne proporcje niż wybrany format, więc zostanie przycięty albo będzie miał puste pasy. Przygotuj plik w proporcjach formatu.", "The image has different proportions than the selected size, so it will be cropped or have empty bands. Prepare the file at the format's proportions."));
      else add(group.size, "size", "ok", T("Proporcje obrazu pasują do formatu", "Image proportions fit the format"), T("Obraz ma proporcje zbliżone do formatu ze spadem.", "The image has proportions close to the format with bleed."));
    } else {
      add(group.image, "dpi", "info", T(`Przy 300 ppi: ${fmt(at300.w)} × ${fmt(at300.h)} mm`, `At 300 ppi: ${fmtEn(at300.w)} × ${fmtEn(at300.h)} mm`), T(`Obraz ${a.w} × ${a.h} px wydrukuje się ostro (300 ppi) w rozmiarze do ${fmt(at300.w)} × ${fmt(at300.h)} mm. Wybierz format w oknie, a porównamy to z zamówieniem.`, `The ${a.w} × ${a.h} px image prints sharp (300 ppi) up to ${fmtEn(at300.w)} × ${fmtEn(at300.h)} mm. Select a size above and we will compare it with your order.`));
    }
    add(group.size, "bleed", "manual", T("Spady: sprawdź ręcznie", "Bleed: check manually"), T(`W pliku graficznym nie da się odczytać spadów. Obraz powinien sięgać ${fmt(requiredBleed)} mm poza linię cięcia. Najlepiej złożyć projekt w PDF.`, `Bleed cannot be read from an image file. The image should extend ${fmtEn(requiredBleed)} mm beyond the trim line. Ideally build the design as a PDF.`));
    if (a.family === "CMYK") add(group.color, "color", "ok", T("Obraz w CMYK", "Image is CMYK"), T("Plik zapisany w CMYK — kolory zostaną wydrukowane tak, jak je widać w programie z profilem.", "The file is saved in CMYK."));
    else if (a.family === "Gray") add(group.color, "color", "ok", T("Obraz w odcieniach szarości", "Image is greyscale"), T("Dobry do druku czarno-białego.", "Good for black-and-white printing."));
    else add(group.color, "color", "warn", T(`Obraz ${a.format} jest w RGB`, `${a.format} image is RGB`), T("Pliki JPG i PNG są w RGB. Drukarnia drukuje w CMYK, więc kolory zostaną przeliczone i mogą być mniej intensywne. Dla dokładnych kolorów złóż projekt w PDF w CMYK.", "JPG and PNG files are RGB. The press prints in CMYK so colours will be converted and may look duller. For exact colours build a CMYK PDF."));
    if (a.icc) add(group.color, "icc", "info", T(`Profil kolorów: ${a.icc.name || "osadzony"}`, `Colour profile: ${a.icc.name || "embedded"}`), T("Obraz ma osadzony profil kolorów.", "The image has an embedded colour profile."));
    if (a.alpha) info.push(T("Obraz ma przezroczystość (kanał alfa) — w druku przezroczyste miejsca będą białe.", "The image has transparency (alpha) — transparent areas print white."));
    add(group.text, "fonts", "info", T("Tekst w obrazie jest zamieniony na piksele", "Text in the image is pixels"), T("Tekst w JPG/PNG nie ma fontów, ale jest zrasteryzowany — małe litery mogą być nieostre. Dla ostrego tekstu użyj PDF.", "Text in JPG/PNG has no fonts but is rasterised — small letters may look soft. Use PDF for sharp text."));
  }

  return {
    VERSION, STANDARD_FORMATS, analyzeFile, analyzePdf, analyzeJpeg, analyzePng, buildReport, checkFileName, suggestFileName,
    _internals: { PdfDocument, parseValue, contentTokens, iccDescription, defaultInflate, toBinaryString }
  };
});
