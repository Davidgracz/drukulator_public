# Drukulator 0.26.31v — menu jako linki i adresy generatorów

Dalszy ciąg prac pod wyszukiwarki. Ceny, formularze, koszyk i `send-order.php` bez zmian.

## 1. Menu i kafelki to zwykłe linki

- Pozycje menu bocznego i kafelki na stronie startowej mają prawdziwe adresy (`<a href>`), więc wyszukiwarka może po nich przejść.
- Wyglądają i działają jak dotąd: zwykłe kliknięcie przełącza produkt bez przeładowania strony.
- Nowe zachowanie: Ctrl/⌘ + kliknięcie albo środkowy przycisk myszy otwiera produkt w nowej karcie.

## 2. Generatory mają własne adresy

| Adres | Co się otwiera |
|---|---|
| `drukulator/generator-banerow/` | Folie i banery + okno generatora banera |
| `drukulator/generator-wizytowek/` | Wizytówki + okno generatora wizytówek |

- Każdy ma własny tytuł, opis, adres kanoniczny i tekst o generatorze pod kalkulatorem.
- Okno generatora otwiera się samo po wejściu na adres i po kliknięciu linku „Generator banerów” / „Generator wizytówek”
  (stopka, „Zobacz też”). Po zamknięciu zostaje zwykły kalkulator.
- Link do generatora kliknięty na stronie tego samego produktu nie czyści wpisanych wartości.
- Przyciski „Wstecz” / „Dalej” zamykają otwarte okno generatora, żeby nie zostało nad inną stroną.
- Obie podstrony są w `sitemap.xml` (razem 21 adresów).

## Pliki

Zmienione: `js/app.js`, `js/frontend-refresh.js` (menu to linki), `js/i18n.js` (2 nowe napisy), `js/seo-routes.js`,
`assets/seo-pages.css`, `index.html`, 18 podstron produktów, `sitemap.xml`, `tools/build_seo_pages.py`, `README.md`,
starsze testy (selektory menu: `button[data-page]` → `[data-page]`).
Nowe: `generator-banerow/index.html`, `generator-wizytowek/index.html`, `tests/seo_links_02631_browser.py`, `CHANGELOG_0.26.31v.md`.
