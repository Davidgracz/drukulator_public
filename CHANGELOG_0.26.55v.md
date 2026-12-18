# Druk24 online 0.26.55

## Druk cyfrowy 24h: foliowanie od 5 sztuk
- Foliowanie wydruków jest dostępne dopiero od **5 sztuk** (pole „Ilość sztuk”). Klienci zamawiali foliowanie po jednej sztuce, a tego nie wykonujemy.
- Przy 1–4 sztukach sekcja „Foliowanie” jest przygaszona, w nagłówku stoi „Od 5 sztuk”, a pod polem jest komunikat „Foliowanie robimy od 5 sztuk. Zwiększ ilość sztuk, żeby wybrać folię.”. Gdy papier jest cieńszy niż kreda 250 g, nadal ma pierwszeństwo komunikat o papierze.
- Zamówienie bez folii liczy się dokładnie jak dotąd (ceny i progi bez zmian).
- Wybór folii nie ginie przy wpisywaniu ilości (np. zmiana „10” na „20”): poniżej 5 sztuk folia po prostu nie jest doliczana, a wybór wraca na „Brak” dopiero po zatwierdzeniu ilości mniejszej niż 5. Kafelki z cenami też liczą folię tylko od 5 sztuk.
- Kalkulator (`calculateDigitalPrint`) rzuca czytelny błąd „Foliowanie jest dostępne od 5 sztuk.”, gdyby folia przyszła z innego miejsca niż formularz.
- Opis pod formularzem i etykieta w panelu cennika („Foliowanie wydruków … od 5 sztuk”) mają nową treść; teksty po angielsku (EN).
- Minimum 5 jest w jednym miejscu w kodzie: `DIGITAL_FOIL_MIN_SETS` w `js/calculators.js`. Serwer (`send-order.php`) nie sprawdza folii w druku cyfrowym, więc tam nic nie trzeba zmieniać.

## Testy
- Nowy: `tests/digital_foil_min_02655_browser.py` (51 sprawdzeń: 1–4 sztuki przygaszone, 5 aktywne, wycena z folią i bez, wpisywanie bez gubienia wyboru, zerowanie po zatwierdzeniu, pierwszeństwo komunikatu o papierze, EN, telefon, błąd kalkulatora).
- Zmienione: `tests/digital_pages_0261.test.cjs` i `tests/digital_sets_0262.test.cjs` (obliczenia z folią robione dla 5 sztuk, nowy test progu 5 sztuk).
