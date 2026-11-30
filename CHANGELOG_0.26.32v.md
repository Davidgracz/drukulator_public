# Drukulator 0.26.32v — poprawki w generatorze wizytówek

Zmiany tylko w generatorze wizytówek. Ceny, formularze, koszyk i `send-order.php` bez zmian.

1. **Gotowe wizytówki po trzy w rzędzie**, w takich samych kafelkach jak „Układ awersu” (miniatura pokazuje awers).
   Kliknięcie ustawia jak dotąd cały projekt, razem z rewersem.
2. **„Kolorowy nagłówek” → „Duży nagłówek”.**
3. **Usunięty przycisk „Wczytaj projekt z PDF”.** PDF z zamówienia nadal zawiera projekt, a funkcja odczytu została w kodzie
   (`Druk24CardSimple.importProjectFile`), więc przycisk można przywrócić. Z opisu zamówienia zniknęła dopiska o ponownym wczytaniu.
4. **Kolory w jednej linii**, jak w generatorze banerów: „Kolor: Tekst · Akcent · Tło · ↺”. Każdy przycisk otwiera pełny wybór koloru;
   „↺” (jeden zamiast trzech) wraca do kolorów zestawu.
5. **Cztery suwaki rozmiaru napisów:** imię i nazwisko, stanowisko, nazwa firmy, pozostałe dane (60–100%).
   Projekty zapisane wcześniej wyglądają jak dotąd (dawny suwak „pozostałych” ustawia trzy nowe).
6. **Usuwanie rewersu:** po „Dodaj rewers” w sekcji „Układ rewersu” jest „Usuń rewers (druk jednostronny)”.
   Przełącznik „Jednostronny / Dwustronny” u góry działa jak dotąd. Przy druku offsetowym wizytówka jest zawsze dwustronna
   i zamiast przycisku jest krótkie wyjaśnienie.

## Pliki

Zmienione: `js/card-generator.js`, `assets/card-generator.css`, `js/app.js` (numer wersji i opis projektu w zamówieniu),
`index.html` i 20 podstron (numer `?v=`), `README.md`.
Nowe: `tests/card_generator_02632_browser.py`, `CHANGELOG_0.26.32v.md`.
