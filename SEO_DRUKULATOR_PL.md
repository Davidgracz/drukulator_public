# SEO lokalne i domena drukulator.pl

> **Nieaktualne od 0.26.37v (8.12.2026):** sklep zostaje na `druk24.szczecin.pl/online/` pod nazwą Druk24 online.
> Domena drukulator.pl może tam jedynie przekierowywać (patrz `WDROZENIE_ONLINE.md`). Poniżej archiwalny plan.

Stan na 2026-12-07. Kalkulator nadal działa pod `https://druk24.szczecin.pl/drukulator/`.
Ten dokument opisuje, co z planu „lokalne SEO dla drukulator.pl” już jest w kodzie,
co zostało świadomie pominięte i co trzeba zrobić przed przełączeniem domeny.

## 1. Co jest już wdrożone (działa niezależnie od domeny)

- Pod każdym kalkulatorem (18 stron produktów, 2 generatory) blok **„Odbiór osobisty i dowóz na terenie Szczecina”**:
  odbiór w al. Wojska Polskiego 39a (pon–pt 8:00–18:00), dostawa po Szczecinie 20 zł i bezpłatnie od 300 zł brutto,
  weryfikacja plików, telefony i e-mail. Źródło: stała `CONTACT` w `tools/build_seo_pages.py`.
- Nowe opisy meta (description) wszystkich 20 podstron z odbiorem i dowozem, 124–146 znaków, unikalne.
- Opis strony głównej (`index.html`) z odbiorem i dowozem.
- Link w stopce „Poznaj naszą drukarnię stacjonarną w Szczecinie” do `https://druk24.szczecin.pl/`.
- `sitemap.xml` z datą 2026-12-07.
- Gotowe pliki dla przyszłej domeny: `tools/drukulator-pl/robots.txt` i `tools/drukulator-pl/sitemap.xml`
  (prawdziwe adresy, 21 pozycji). Tworzy je generator, **nie wgrywaj ich**, dopóki domena nie wyświetla kalkulatora.

Zasady dostawy (20 zł, od 300 zł) muszą zgadzać się z `js/app.js` i `send-order.php`.
Zmieniasz je tam, zmień też `CONTACT` w generatorze i uruchom `python3 tools/build_seo_pages.py`.

Tytuły i nagłówki H1 zostały bez zmian: już zawierają „Szczecin”. Tytuły z dopiskiem „Drukulator.pl”
i hasłem „24h” z przesłanego planu zmienimy dopiero przy przełączeniu domeny, w jednym miejscu (generator),
a „24h” tylko przy produktach, które faktycznie są robione w 24 godziny.

## 2. Czego z przesłanego planu NIE użyto i dlaczego

**Reguły 301 (Apache, Nginx, Cloudflare) – nie wdrażać.** W tej postaci:
- wszystko z `/drukulator/…` trafia na stronę główną drukulator.pl, bo w regule nie ma `$1` ani ścieżki,
- przekierowanie obejmuje też Produkcję, Wizualki, panel pracowniczy, `send-order.php`, `status.php`, pobieranie plików,
  więc przestałyby działać linki z już wysłanych maili (wizualki, statusy zamówień) i wysyłanie zamówień,
- w Cloudflare `substring(http.request.uri.path, 12)` ucina o jeden znak za dużo (ścieżka „/drukulator” ma 11 znaków),
  więc z `/drukulator/wizytowki/` powstaje `https://drukulator.plwizytowki/`.

**Sitemap z planu** ma we wszystkich 21 wpisach ten sam adres `https://drukulator.pl` i ucięty znacznik
`xmlns="http://sitemaps.org"`, więc jest nieprawidłowa. Użyj `tools/drukulator-pl/sitemap.xml`.

**Adresy podstron w planie** nie zgadzają się z prawdziwymi, np. `druk-cyfrowy/`, `folie-i-banery/`, `roll-upy-i-x-banery/`,
`pcv-i-pianki/`, `koszulki-i-odziez/`, `restauracje-hotele/`, `nieruchomosci/`, `sluby-wesela-imprezy/`.
Prawdziwe: `druk-cyfrowy-ksero`, `banery-i-folie`, `roll-upy-x-banery`, `tablice-pcv-i-pianki`,
`koszulki-z-nadrukiem`, `dla-restauracji-i-hoteli`, `dla-nieruchomosci`, `sluby-i-wesela`.

**robots.txt z planu** blokuje ścieżki, których w tej aplikacji nie ma (`/koszyk`, `/zamowienie`, `/konto`, `/api/`),
a nie blokuje tych, które są (`/produkcja/`, `/wizualki/`, `/staff-*.php`). Do tego `Disallow: /*?` zablokowałoby
pliki js/css ładowane jako `app.js?v=0.26.35`, przez co Google nie wyrenderowałby kalkulatora.
Użyj `tools/drukulator-pl/robots.txt`.

**Tekst „brak wysyłki poza miasto”** pominięty: aplikacja dopuszcza wysyłkę kurierską po uzgodnieniu kosztów.
W planie jest też „powyżej 300 zł”, a w aplikacji bezpłatnie jest **od** 300 zł (`>= 300`), więc użyto „od”.

## 3. Co trzeba zmienić, zanim drukulator.pl zacznie wyświetlać kalkulator

Dziś kalkulator jest w podkatalogu `/drukulator/` WordPressa. Przeniesienie go na korzeń nowej domeny to zmiana w kodzie, nie tylko w DNS.

1. **Sprawdzanie hosta w PHP.** `send-order.php`, `save-prices.php` i `promo-validate.php` odrzucają żądania, których `Origin`
   lub `Referer` nie jest hostem z `home_url('/')` (odpowiedź 403 „Żądanie pochodzi z niedozwolonej strony.”).
   `upload-files.php`, `quote-share.php` i `analytics-track.php` też porównują host z `home_url('/')`.
   Jeśli drukulator.pl to alias tego samego WordPressa, zamówienia z nowej domeny przestaną przechodzić.
   Potrzebna lista dozwolonych hostów (druk24.szczecin.pl i drukulator.pl) we wszystkich sześciu plikach.
2. **Adresy `/drukulator/…` na stałe w HTML** (strona główna, 20 podstron, stopka, linki „Zobacz też”) na korzeniu domeny dadzą 404.
   Trzeba albo przepisać je w generatorze, albo mapować `/drukulator/…` → `/…` na serwerze.
3. **Linki `/oferta/…` i logo `/wp-content/…`** to adresy WordPressa druk24; na drukulator.pl muszą być bezwzględne
   (`https://druk24.szczecin.pl/oferta/…`).
4. **Linki w mailach i panelu** (`home_url('/drukulator/…')` w `wizualki-lib.php`, `order-status-lib.php`, `quote-share.php`,
   `alerting-lib.php`): zostają na druk24 razem z Produkcją, Wizualkami i panelem. To dobre rozwiązanie, trzeba je tylko świadomie przyjąć.
5. **Canonical, `sitemap.xml`, `js/seo-routes.js`** wskazują dziś na `druk24.szczecin.pl/drukulator/`.
   Przy przełączeniu zmienia się `SITE` i `APP_PATH` w generatorze (jedno uruchomienie). Dwie domeny z tą samą treścią
   i canonical na jedną z nich to jedyny bezpieczny układ; bez tego powstaje duplikat treści.
6. Ciasteczka i logowanie panelu zostają na druk24.szczecin.pl.

## 4. Poprawione przekierowania (użyć dopiero po punkcie 3 i po sprawdzeniu, że drukulator.pl działa)

Tylko publiczne strony kalkulatora, ze ścieżką i parametrami (`?q=` z udostępnionych wycen). Nic poza nimi.

Apache (`.htaccess` na druk24.szczecin.pl, na górze; mod_rewrite sam dokleja oryginalny `?query`):

```apache
<IfModule mod_rewrite.c>
RewriteEngine On
RewriteRule ^drukulator/?$ https://drukulator.pl/ [R=301,L]
RewriteRule ^drukulator/(wizytowki|ulotki|plakaty|druk-cyfrowy-ksero|banery-i-folie|naklejki-etykiety-magnesy|roll-upy-x-banery|tablice-pcv-i-pianki|koszulki-z-nadrukiem|notesy-i-bloczki|koperty-teczki-papier-firmowy|kalendarze|dla-restauracji-i-hoteli|dla-nieruchomosci|oprawa-prac|laminowanie|obrazy-na-plotnie|sluby-i-wesela|generator-banerow|generator-wizytowek)/?$ https://drukulator.pl/$1/ [R=301,L]
</IfModule>
```

Nginx:

```nginx
location = /drukulator/ { return 301 https://drukulator.pl/$is_args$args; }
location ~ ^/drukulator/(wizytowki|ulotki|plakaty|druk-cyfrowy-ksero|banery-i-folie|naklejki-etykiety-magnesy|roll-upy-x-banery|tablice-pcv-i-pianki|koszulki-z-nadrukiem|notesy-i-bloczki|koperty-teczki-papier-firmowy|kalendarze|dla-restauracji-i-hoteli|dla-nieruchomosci|oprawa-prac|laminowanie|obrazy-na-plotnie|sluby-i-wesela|generator-banerow|generator-wizytowek)/?$ {
    return 301 https://drukulator.pl/$1/$is_args$args;
}
```

Cloudflare (Redirect Rules, włącz „Preserve query string”):
- Warunek: `http.host eq "druk24.szczecin.pl" and (http.request.uri.path eq "/drukulator/" or http.request.uri.path matches "^/drukulator/(wizytowki|ulotki|plakaty|druk-cyfrowy-ksero|banery-i-folie|naklejki-etykiety-magnesy|roll-upy-x-banery|tablice-pcv-i-pianki|koszulki-z-nadrukiem|notesy-i-bloczki|koperty-teczki-papier-firmowy|kalendarze|dla-restauracji-i-hoteli|dla-nieruchomosci|oprawa-prac|laminowanie|obrazy-na-plotnie|sluby-i-wesela|generator-banerow|generator-wizytowek)/?$")`
- Przekierowanie dynamiczne: `concat("https://drukulator.pl", substring(http.request.uri.path, 11))`, kod 301.
  (Reguła `matches` wymaga w Cloudflare planu z wyrażeniami regularnymi; na darmowym użyj listy `in {…}` z 21 pełnymi ścieżkami.)

Najpierw przekierowanie 302 na próbę. Dopiero po sprawdzeniu zamówienia testowego, linku `?q=` i podglądu w Google Search Console zmień na 301.

## 5. Kolejność wdrożenia

1. Wgrać zmiany z tego commita (tekst o odbiorze, opisy, stopka) – bezpieczne od razu.
2. Ustalić, jak skonfigurowano drukulator.pl: alias tej samej instalacji WordPress czy osobna witryna.
3. Zrobić zmiany z punktu 3 (hosty w PHP, adresy, canonical), wgrać `robots.txt` i `sitemap.xml` z `tools/drukulator-pl/`.
4. Zamówienie testowe z drukulator.pl, wysłanie wizualki, link `?q=`.
5. Redirect 302, potem 301 (punkt 4). Dodać drukulator.pl w Google Search Console i wysłać sitemapę.
6. Opcjonalnie: dane strukturalne Schema.org `LocalBusiness` na drukulator.pl i zakładka „Dostawa i odbiór”.

## 6. Podział fraz między domenami

Bez zmian względem przesłanego planu, bo jest rozsądny: druk24.szczecin.pl – frazy usługowe i wizerunkowe
(„drukarnia Szczecin”, „ksero Szczecin”) oraz opinie w Profilu Firmy w Google; drukulator.pl – frazy cenowe i produktowe
(„wizytówki Szczecin cena”, „kalkulator druku Szczecin”). Link zwrotny w stopce do druk24 jest już dodany.
