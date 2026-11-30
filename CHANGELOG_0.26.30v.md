# Drukulator 0.26.30v — własny adres każdego produktu

**Dla klienta**
- wszystkie 18 produktów ma własny adres, np. `/drukulator/ulotki/`, `/drukulator/banery-i-folie/`; pod kalkulatorem jest krótki opis;
- w stopce nowa lista „Kalkulatory online” (zastępuje link „Kalkulator wizytówek online”);
- kliknięcie w tę listę i w „Zobacz też” zmienia produkt bez przeładowania strony.

**Dla Google**
- osobny tytuł, opis, nagłówek i `canonical` dla każdej podstrony; `sitemap.xml` z 19 adresami;
- strona główna Drukulatora linkuje do wszystkich podstron.

**Zmiany techniczne**
- nowe: `tools/build_seo_pages.py` (teksty i generator), `js/seo-routes.js` (generowany), `assets/seo-pages.css`, 17 folderów z `index.html`;
- `js/app.js`: lista adresów z `js/seo-routes.js` (bez tego pliku adres w pasku się nie zmienia), obsługa linków `data-route-link`;
- `js/i18n.js`: „Kalkulatory online”; `index.html`, `wizytowki/index.html`, `sitemap.xml`, `README.md`, wersja 0.26.30v.

Ceny, `data/`, pliki `.php` i sposób liczenia bez zmian.

**Po zmianach w `index.html` lub tekstach** uruchom `python3 tools/build_seo_pages.py` i wgraj podstrony ponownie.
Teksty nie aktualizują się z cennika: po zmianie formatów, nakładów, terminów lub danych kontaktowych popraw je w skrypcie (cen w nich nie ma).

**Testy:** `tests/seo_pages_02630_browser.py` zastępuje `tests/seo_wizytowki_02629_browser.py` (stary można usunąć);
w `tests/banner_generator_02614_browser.py` poprawione włączanie starego generatora po odświeżeniu na podstronie.

Paczka zawiera tylko pliki zmienione od 0.26.29v.
