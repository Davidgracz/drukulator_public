# Druk24 online (dawniej Drukulator)

Kalkulator cen druku online dla Druk24 Szczecin: wizytówki, ulotki, plakaty, banery, naklejki, roll-upy, PCV i pianki,
obrazy na płótnie, odzież z nadrukiem i inne. Aplikacja działa w przeglądarce (czysty HTML/CSS/JS; jedyny krok budowania to podstrony produktów, niżej)
i jest osadzona w WordPressie pod adresem `/online/`; zamówienia, wgrywanie plików i panel pracowników obsługują pliki PHP.

**Bieżąca wersja: 0.26.55v** — zobacz `CHANGELOG_0.26.55v.md` (każde wydanie ma własny plik `CHANGELOG_*.md`).

## Struktura

| Ścieżka | Zawartość |
|---|---|
| `index.html` | Strona aplikacji; zasoby mają `?v=<wersja>` do odświeżania pamięci podręcznej |
| `<produkt>/index.html` | 18 podstron produktów i 2 generatorów dla Google (np. `wizytowki/`, `ulotki/`, `generator-banerow/`, `generator-wizytowek/`). **Nie edytuj ręcznie** — tworzy je `tools/build_seo_pages.py` |
| `tools/build_seo_pages.py` | Teksty, tytuły i adresy podstron; generuje podstrony, `js/seo-routes.js`, `sitemap.xml` i listę linków w stopce (nie wgrywać na serwer) |
| `sitemap.xml` | Mapa sklepu do Google Search Console |
| `js/app.js` | Główna logika: strony produktów, koszyk, zamówienie |
| `js/calculators.js` | Reguły liczenia cen (wszystkie ceny pochodzą z `data/prices.json`) |
| `js/*.js` | Nakładki: formularze, podgląd produktu, podgląd 3D wizytówek (`card-3d-preview.js`), generator banerów (`banner-gen-*.js`, `banner-generator.js`), odzież Malfini, konfigurator, tłumaczenia (`i18n.js`) |
| `data/prices.json` | **Cennik** — źródło wszystkich cen i progów rabatowych |
| `data/search-terms.json`, `data/case-items.json` | Słownik wyszukiwarki, przykłady |
| `data/home-promos.json` | **Banery promocyjne na stronie głównej** (kody DRUK10 i drugi baner „W tym tygodniu”) — co tydzień podmieniasz tylko drugi baner; opis w `CHANGELOG_0.26.54v.md`. Plik leży na serwerze w `data/` i nie jest nadpisywany przez kolejne paczki |
| `assets/` | Style, grafiki, instrukcje zdjęć produktów |
| `produkcja/` | **Druk24 Produkcja** — tablica zleceń drukarni (numery, alarmy, godziny otwarcia i dni wolne w terminach, import z kartki, miniatury zleceń); opis w `PRODUKCJA.md` |
| `wizualki/`, `wizualka.php`, `wizualki-lib.php` | **Druk24 Wizualki** — wizualizacje koszulek dla klientów z wysyłką mailem i akceptacją online, powiązane ze zleceniami z Produkcji (grafiki ze zlecenia, przejścia w obie strony), z możliwością wysłania kilku obrazów jednym mailem i jedną odpowiedzią klienta; opis w `WIZUALKI.md` |
| `oferta/`, `o-nas/`, `kontakt/` | Strony informacyjne sklepu (treść w `js/app.js`, adresy i tytuły w generatorze); wdrożenie nowego adresu opisuje `WDROZENIE_ONLINE.md` |
| `wtyczka-cennik/` | Narzędzia do cen na podstronach `/oferta/`: `tools/` — skrypty podpinające ceny pod znaczniki `data-price` (podmienia je skrypt strony z `data/prices.json`) i audyt oferty; `druk24-cennik/` — opcjonalna wtyczka WordPressa (skróty `[d24_cena]`, `[d24_cennik]`). Nie wgrywać do `/online/` |
| `*.php` | Backend (WordPress): `send-order.php`, `upload-files.php`, `save-prices.php`, panel pracowników, monitoring |
| `tests/` | Testy (Playwright/Python i Node) |

## Podstrony produktów

Po każdej zmianie `index.html` (także samego numeru `?v=`) albo tekstów:

```bash
python3 tools/build_seo_pages.py
```

Potem wgraj na serwer `index.html`, wszystkie foldery podstron (także `oferta/`, `o-nas/`, `kontakt/`), `js/seo-routes.js` i `sitemap.xml`. Świeżość podstron sprawdza
`tests/seo_pages_02630_browser.py`, a menu, kafelki i adresy generatorów `tests/seo_links_02631_browser.py`.

- Menu boczne i kafelki strony startowej to zwykłe linki (`<a href>`): zwykłe kliknięcie przełącza produkt bez przeładowania,
  Ctrl/⌘ lub środkowy przycisk myszy otwiera nową kartę.
- Generatory (`generator-banerow/`, `generator-wizytowek/`) są opisane na liście `TOOLS` w `tools/build_seo_pages.py`. Po wejściu na
  taki adres okno generatora otwiera się samo.

## Testy

```bash
python3 tests/foam_caps_0243_browser.py          # przykład: test z Playwright (wymaga chromium)
node tests/apparel_02318.test.cjs                # przykład: test Node
```

Część starszych testów (`browser_smoke_mocked`, `compact-choices-browser`, `configurator-browser`, `configurator-regression`,
`malfini_preview_browser`) ma nieaktualne selektory i nie przechodzi także na wersji 0.23.27.

## Uwagi

- **Plik `staff-auth-lib.php` w tym repozytorium ma usunięty domyślny hash „bramki” panelu pracowników**
  (`D24_STAFF_DEFAULT_GATE_HASH = ''`). **Nie nadpisuj nim pliku na serwerze** — zostaw wersję wdrożoną; w repo pozostaje
  tylko wersja bez sekretu.
- Zdjęcia produktów Malfini i Polstar są ładowane bezpośrednio z serwisów dostawców — patrz `assets/malfini/README.md`
  (prawa do zdjęć, lokalne kopie zapasowe).
- Klucz API do czytania zdjęć (`D24_ANTHROPIC_API_KEY`) trzymaj tylko w `wp-config.php` na serwerze, nigdy w repozytorium.
- `data/backups/` i `data/.prices.lock` powstają na serwerze i nie są częścią repozytorium.
- Ceny i logika liczenia zmieniane są wyłącznie po uzgodnieniu; plik `data/prices.json` jest źródłem prawdy.
- Repozytorium nie ma pliku licencji — wszystkie prawa zastrzeżone, dopóki właściciel nie wybierze licencji.
