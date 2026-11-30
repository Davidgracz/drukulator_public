# Drukulator 0.26.28v

## Generator wizytówek — projekt zapisany w PDF oraz wizytówki dla całego zespołu

### 1. Projekt wizytówki jest w pliku PDF (do poprawek przez obsługę i klienta)

Do zamówienia nadal dołącza się **jeden plik PDF** — ale teraz niesie on w środku cały projekt z generatora (układ, kolory, krój, rewers, teksty, kod QR, logo, a także format
i zadruk z formularza). Nie ma dodatkowego pliku, więc nie trzeba zmieniać listy dozwolonych rozszerzeń na serwerze; projekt siedzi w osobnym strumieniu `/D24Project` w katalogu PDF
(niewidoczny dla przeglądarek PDF i programów do impozycji, plik przechodzi `qpdf --check`).

- W oknie generatora, w sekcji „Gotowe wizytówki”: **„Wczytaj projekt z PDF”**. Wskazujesz PDF z zamówienia (albo własny, wcześniej zapisany) i projekt wraca do edycji:
  poprawiasz literówkę, zmieniasz kolor, dopisujesz osobę i znów „Użyj w zamówieniu”.
- Wczytanie przywraca też logo (jeśli nie przekracza ok. 900 kB; większe jest pomijane, a komunikat prosi o ponowne wgranie) oraz ustawia format i zadruk w formularzu.
- Obcy PDF, uszkodzony projekt albo projekt innej aplikacji kończą się komunikatem i **nie zmieniają** aktualnego projektu. Wczytane wartości przechodzą tę samą walidację co zapis
  z przeglądarki (nieznane układy, kolory i adresy logo są odrzucane).
- W wycenie i koszyku pojawia się wiersz „Projekt: z generatora wizytówek (PDF można wczytać ponownie w generatorze)”, żeby obsługa wiedziała, że plik da się otworzyć.

### 2. Wizytówki dla zespołu

W sekcji „Dane na wizytówce” nowe pole **„Wizytówki dla kilku osób (zespół)”**:
- lista osób, każda w nowej linii: `imię i nazwisko; stanowisko; telefon; e-mail` (średnik albo tabulator — można wkleić kolumny z Excela). Do **12 osób**;
- firma, strona, adres, logo oraz cały projekt (układ, kolory, rewers) są wspólne; osoba bez telefonu albo e-maila dostaje dane firmy z pól powyżej (np. numer biura);
- w trybie zespołu pola „Imię i nazwisko” i „Stanowisko” są wyszarzone (dane osób są na liście); nad podglądem są strzałki „Osoba 1 z 3: …” do przeglądania kart;
- **PDF** ma kartę każdej osoby po kolei: awers i rewers pierwszej osoby, potem drugiej itd. (3 osoby dwustronnie = 6 stron; jednostronnie = 3 strony); nazwa pliku
  `wizytowka-90x50mm-dwustronna-zespol-3-osob.pdf`; 12 osób dwustronnie to ok. 3,5 MB i mniej niż sekunda;
- ocena „najmniejszy tekst” liczy się po wszystkich osobach (najdłuższe nazwisko decyduje); „Użyj w zamówieniu” jest blokowane dla przykładowej listy osób, pustej listy,
  linii bez imienia i listy dłuższej niż 12 osób;
- **cena = liczba osób × cena nakładu z formularza**: pole „Ilość sztuk” oznacza nakład na każdą osobę. Wycena pokazuje „Nakład: 100 szt. × 3 os. = 300 szt.” i wiersz „Zespół”;
  tak samo liczą się podpowiedzi cen opcji i propozycje ulepszeń. Mnożenie działa tylko wtedy, gdy PDF zespołu jest dołączony do zamówienia i aktualny.

**Zmiany techniczne**
- `js/banner-gen-pdf.js`: `fromJpegPages({ …, project })` — opcjonalny strumień `/D24Project` w katalogu;
- `js/card-generator.js`: `teamPeople()`, `contentNow(osoba)`, `renderSide(…, { person })`, ocena po osobach, `buildPdf()` (strony po osobach, `project`), `projectPayload()`, `readProjectFile()`,
  `loadProject()`, `importProject()`; API: `getAttachPersons()`, `getPeople()`, `exportProject()`, `importProjectFile()`, `loadProject()`, `render(canvas, side, osoba)`; nowe pola stanu `teamOn`, `team`;
- `js/app.js`: `cardPersons()`, `cardTeamPrice()` (wycena, podpowiedzi cen, propozycje ulepszeń), wiersze „Zespół” i „Projekt” w wycenie;
- `assets/card-generator.css`: lista osób, przełącznik osób, przycisk wczytania projektu;
- `index.html`, `js/app.js`, `README.md`: wersja 0.26.28v.

**Testy:** `tests/card_generator_02627_browser.py` → `tests/card_generator_02628_browser.py` (273 sprawdzenia; nowe: parsowanie listy osób, zapasowe dane firmy, przełącznik osób, ocena po wszystkich osobach,
limity i komunikaty, PDF zespołu (strony, nazwa, spad), cena = osoby × nakład, koszyk, projekt w PDF (odczyt, wczytanie, poprawka i ponowny zapis, logo, obce / uszkodzone / hostylne pliki), EN).
Regresja: `banner_generator_02619`, `card_3d_02613`, `merge_0250`, `english_0265`, `digital_defaults_0266`, `home_checkout_02316`, `option_prices_0248`, `cart_product_type_0253`.

Paczka zawiera tylko pliki zmienione od 0.26.27v.
