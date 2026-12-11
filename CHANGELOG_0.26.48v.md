# 0.26.48v – kalkulatory na telefonie

Poprawki obsługi i czytelności wszystkich kalkulatorów, generatorów i koszyka na ekranach do 760 px. Komputer wygląda i działa jak dotąd (sprawdza to test).

- **Cena i „Dodaj do koszyka” zawsze pod kciukiem.** Na każdym kalkulatorze przycisk z aktualną ceną w podpisie jest przyklejony nad paskiem koszyka, więc nie trzeba przewijać do końca formularza. Na końcu formularza wraca na swoje miejsce.
- **Menu produktów** ma podpis „☰ Produkty” i stoi w pierwszym wierszu strony. Wcześniej mała „☰” wisiała nad treścią i zasłaniała nagłówki. Przy otwartym menu przycisk zostaje na ekranie, a menu leży nad przyklejonymi paskami.
- **Komunikat „Dodano do koszyka”** pojawia się nad paskami na dole, a nie na pasku koszyka.
- **Pola 16 px** w kalkulatorach, wyszukiwarce, generatorach i formularzu zamówienia (iPhone nie powiększa już strony po dotknięciu pola).
- **Okna generatorów** (wizytówki, baner) nie wysuwają klawiatury od razu po otwarciu.
- **Nakład nie jest pokazany dwa razy:** szybkie przyciski pod kafelkami nakładu są ukryte tam, gdzie są kafelki (na telefonie).
- **Większe pola trafienia:** przyciski porównania wariantów, obrotu podglądu, paska 3D, „Wyczyść projekt”, pola wyboru, rozwijane „Progi cenowe”, „Zobacz konfigurację”, „Masz kod rabatowy?” oraz odnośniki w stopce.
- **Czytelność:** teksty pomocnicze, podpisy kroków, nadtytuły i opisy w podglądzie mają co najmniej 12 px (wcześniej 9–11 px); komunikaty informacyjne 14 px z normalnym odstępem wierszy. Kroki „Ustaw parametry / Sprawdź cenę / Dodaj do koszyka” mieszczą się w jednym wierszu.
- Wszystko w `assets/online.css` (blok `@media (max-width: 760px)` na końcu pliku), plus podpis przycisku menu w `index.html` i `js/banner-generator-simple.js`, `js/card-generator.js` (klawiatura).
- Nowy test: `tests/phone_calculators_02648_browser.py` (17 kalkulatorów, start, generatory, koszyk i formularz zamówienia na emulowanym telefonie oraz kontrola, że komputer się nie zmienił).
