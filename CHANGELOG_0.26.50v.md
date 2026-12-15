# Druk24 online 0.26.50

## Kontakt
- Kafelki godzin stoją w tych samych kolumnach co dane kontaktowe i mapa pod nimi. „Przyjmujemy zlecenia” (białe tło, 24 h na dobę) jest po lewej nad adresem i telefonami, „Pracujemy dla Ciebie” (niebieskie tło, 08:00–18:00) po prawej nad mapą. Krawędzie kafelków pokrywają się z kartami poniżej co do piksela, oba mają równą wysokość.
- Na telefonie i wąskim ekranie (kontakt w jednej kolumnie) kafelki stoją obok siebie, niebieski pierwszy; poniżej 380 px jeden pod drugim.

## Logo
- Logo w lewym górnym rogu jest linkiem w całości do strony głównej kalkulatora: klika się sam odnośnik z zapasem 8 px wokół znaku, a obrazek nie przechwytuje kliknięć, więc nie ma miejsc, w które klik „nie wchodzi” (napis, przerwy między literami, kółko).
- Pliki logo SVG mają teraz własny wymiar (`width`/`height` obok `viewBox`), dzięki czemu przeglądarki, które bez tego zwracają zerową szerokość obrazka, nie przełączają logo na tekstowy zapas.

## Domena
- `DOMENA_DRUK24_ONLINE.md`: dwa sposoby przekierowania `druk24.online` na `https://druk24.szczecin.pl/online/` (panel az.pl albo `.htaccess`), z kodem 301 i uwagą o certyfikacie SSL.

## Testy
- Nowy `tests/contact_logo_02650_browser.py` (120 sprawdzeń): kolory i kolumny kafelków przy 1366, 1024, 820 i 390 px, wysokość, brak poziomego przewijania, logo klikalne w pięciu punktach i kliknięcie w napis prowadzące na stronę główną z podstron.
