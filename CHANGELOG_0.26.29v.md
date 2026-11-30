# Drukulator 0.26.29v — pierwsza podstrona dla Google: wizytówki

**Dla klienta**
- nowy adres `/drukulator/wizytowki/` otwiera od razu kalkulator wizytówek, a pod nim jest krótki opis (formaty, druk, adres drukarni);
- po wybraniu „Wizytówki” w menu adres w pasku zmienia się na ten sam; działają „Wstecz” i „Dalej”;
- w stopce link „Kalkulator wizytówek online”.

**Dla Google**
- nowy tytuł, opis i `canonical` strony głównej Drukulatora; osobne dla wizytówek;
- `sitemap.xml` z dwoma adresami.

**Zmiany techniczne**
- `js/app.js`: `PAGE_ROUTES`, `syncAddress()` (History API), obsługa „Wstecz”, start z `data-start-page`; katalog aplikacji zapisywany w `<base>`,
  żeby `data/*.json` i pliki `.php` nie były szukane w podfolderze;
- `js/i18n.js`: tłumaczenie nowego linku;
- `index.html`, `wizytowki/index.html`, `sitemap.xml`, `README.md`: jak wyżej, wersja 0.26.29v.

**Kolejne produkty:** wpis w `PAGE_ROUTES`, folder z `index.html`, link w stopce, adres w `sitemap.xml`.

**Uwaga:** tekst na podstronie jest wpisany na stałe (bez cen). Po zmianie formatów, nakładów, terminów lub danych kontaktowych trzeba go poprawić ręcznie.

**Testy:** nowy `tests/seo_wizytowki_02629_browser.py` (serwer lokalny, pliki PHP udawane).

Paczka zawiera tylko pliki zmienione od 0.26.28v.
