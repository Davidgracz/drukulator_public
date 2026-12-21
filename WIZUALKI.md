# Druk24 Wizualki (`wizualki/`)

Proste narzędzie w panelu pracowniczym do wizualizacji dla klientów: pracownik składa wizualizację koszulek (albo wgrywa
gotowy obraz), program wysyła ją klientowi mailem, a klient na stronie z linku klika **Wszystko OK** albo opisuje poprawki.
Odpowiedź wraca do biura mailem i na listę w aplikacji. Każda poprawka to nowa wersja, a historia zostaje.

Adres aplikacji: `/drukulator/wizualki/` (link „Wizualki ↗” w panelu pracowniczym, z licznikiem nowych odpowiedzi).
Strona klienta: `/drukulator/wizualka.php?t=<długi losowy token>`.

## Jak to działa

1. **Nowa wizualizacja koszulek**: nazwa, klient, e-mail, kolor z palety Malfini (46 kolorów z pliku `.aco`), na przodzie
   i tyle grafiki (PNG, JPG, WebP, SVG) oraz napisy. Grafikę można przeciągnąć, rogiem zmienić rozmiar, uchwytem obrócić;
   pliki można upuścić na podgląd albo wkleić (Ctrl+V). Obraz wychodzi tak jak dotychczasowe wizualki: 2576×1449, logo Druk24,
   podpisy PRZÓD i TYŁ, kontur koszulki.
2. **Wgraj gotowy obraz**: wizualizacja zrobiona gdzie indziej (np. w Photoshopie), do wysłania tą samą drogą.
3. **Wyślij do klienta**: okno z adresem, tematem i treścią. Domyślna treść jest taka, jak w dotychczasowych mailach:
   „Dzień dobry, / Przesyłam wizualizację koszulek do akceptacji, proszę o potwierdzenie. / Pozdrawiam, <imię pracownika>”
   (przy kolejnej wersji: „poprawioną wizualizację”). Mail ma obraz w załączniku, podgląd w treści i dwa przyciski:
   „Wszystko OK” i „Mam uwagi”. Przyciski tylko otwierają stronę klienta; **sam odczyt maila niczego nie zatwierdza**.
   Mail wychodzi z **koszulki@druk24.szczecin.pl** (nadawca i adres do odpowiedzi), bo klienci odpowiadają na maila zamiast
   klikać przyciski; ich odpowiedzi trafiają więc do skrzynki koszulek, a nie do biura. Adres nadawcy zmienisz stałą
   `D24_PROOFS_FROM_EMAIL` w `wp-config.php`; pusta stała (`''`) przywraca adres biura (`DRUKULATOR_CONTACT_EMAIL`).
   Ukryta kopia (Bcc, niewidoczna dla klienta) idzie na **koszulki@druk24.szczecin.pl**, nie na skrzynkę biura. Adres
   zmienisz stałą `D24_PROOFS_COPY_EMAIL` w `wp-config.php`; pusta stała (`''`) wyłącza kopię. Ślad wysyłki (wersja, data,
   status) zostaje też w aplikacji, a przy wizualizacji podpiętej do zlecenia w jego historii.
4. **Klient** na stronie widzi obraz, może go powiększyć, potwierdza akceptację (z podpisem, nieobowiązkowo) albo pisze,
   co poprawić. Może zmienić odpowiedź do 10 razy na jedną wersję; biuro dostaje mail przy każdej zmianie.
5. **Biuro**: mail „Wizualizacja zaakceptowana” albo „Uwagi do wizualizacji” (Reply-To to klient), na liście kropka przy nowej
   odpowiedzi, w panelu licznik. Po uwagach przycisk **Popraw (nowa wersja)** otwiera edytor z poprzednim nadrukiem.
   Wersja, której klient jeszcze nie dostał, jest poprawiana na miejscu; wysłana zostaje w historii.

## Strony w edytorze (wiele koszulek za jednym zamachem)

Nad podglądem koszulki jest pasek stron: **Strona 1, Strona 2…**. Każda strona to osobna, pełna wizualizacja (własny kolor koszulki,
przód i tył, własne grafiki i napisy). Dzięki temu np. ten sam nadruk w trzech kolorach robisz w jednym edytorze, bez zapisywania
trzech wizualizacji i doklejania ich do wysyłki.

- **+ Dodaj stronę**: pusta koszulka w kolorze bieżącej strony. **Powiel stronę**: kopia bieżącej strony z całym nadrukiem (zwykle
  wystarczy potem zmienić kolor). **◀ ▶**: kolejność stron. **Usuń stronę**: pyta o potwierdzenie, jeśli strona ma nadruk.
- **Nazwa strony** (nieobowiązkowa, np. „Granatowe”) jest też opisem obrazu w wysyłce. Bez nazwy obraz nazywa się „Strona 2”, „Strona 3”.
- Limit to **8 stron** (tyle obrazów mieści wysyłka). Pliki dodane ręcznie („Dodaj pliki…”, dołączone wizualizacje) zajmują miejsce
  w wysyłce, więc stron może być odpowiednio mniej (edytor pokazuje aktualny limit).
- **Zapis**: strona 1 jest obrazem głównym wersji, strony 2, 3… trafiają do tej samej wysyłki jako obrazy dodatkowe (kolumna `page`
  w tabeli obrazów; 0 = obraz dodany ręcznie). Przy każdym zapisie serwer usuwa stare obrazy ze stron i aplikacja wgrywa je od nowa
  z aktualnego opisu, więc zestaw zawsze odpowiada edytorowi. Strony stoją w zestawie przed plikami dodanymi ręcznie.
- Wszystko dalej działa jak w zestawie: jeden mail z załącznikami, jedna odpowiedź klienta na całość, zmiany do odpowiedzi klienta.
  Po odpowiedzi klienta „Popraw (nowa wersja)” otwiera edytor ze wszystkimi stronami; nowa wersja dostaje strony narysowane od nowa
  i odziedzicza tylko obrazy ręczne.
- Jeśli zapis strony 1 się uda, a któraś z kolejnych nie, aplikacja zostaje w edytorze i prosi o ponowne kliknięcie „Zapisz”
  (poprawia tę samą wizualizację, nie tworzy drugiej).
- Opis edytora: jedna strona zapisuje się jak dawniej (`{v:1, color, front, back}`), kilka stron jako `{v:2, pages:[…], images:{…}}`
  ze wspólną pulą grafik, żeby ta sama grafika na kilku stronach nie powiększała opisu (limit 3,5 MB). Stare wizualizacje otwierają się bez zmian.

## Obsługa na telefonie

Edytor jest używalny na telefonie (układ przełącza się przy szerokości do 600 px):

- **Pasek stron i podgląd są przyklejone u góry ekranu.** Przewijasz kolory i właściwości, a koszulka cały czas jest widoczna. Podgląd
  pokazuje powiększoną **jedną stronę koszulki** (przód albo tył) z przełącznikiem „Przód / Tył” w rogu; na komputerze zostaje widok obu stron.
- Zakładki stron mieszczą się w jednym wierszu i przewijają się w bok (wybrana zakładka sama wjeżdża w widok). Przyciski stron
  (+ Strona, Powiel, ◀ ▶, Usuń) są w jednym rzędzie z krótkimi podpisami, minimum 40 px wysokości.
- Gdy piszesz w polu tekstowym (napis, nazwa strony), podgląd zmniejsza się, żeby klawiatura go nie zasłaniała.
- Pola mają 16 px (iPhone nie powiększa wtedy strony po dotknięciu), próbki kolorów są większe, a uchwyty zaznaczonej warstwy
  (rozmiar, obrót) mają większy obszar dotyku i są lepiej widoczne. Przeciąganie palcem nie przewija strony; suwaki Rozmiar i Obrót
  działają zawsze jako zapasowa metoda.
- Miniatury w liście obrazów zestawu nie nachodzą już na podpisy na wąskich ekranach.

## Kilka wizualizacji w jednej wysyłce

Gdy klient ma dostać np. 3 propozycje naraz, nie trzeba wysyłać 3 maili. W szczegółach wizualizacji jest sekcja **Obrazy w tej
wysyłce**: obraz główny (ten, który widać u góry) i obrazy dodatkowe.

- **Dodaj pliki…**: zaznacz kilka plików naraz (JPG, PNG, WebP); każdy jest zmniejszany tak jak obraz główny. W „Wgraj gotowy
  obraz” też można zaznaczyć kilka plików: pierwszy jest obrazem głównym, reszta idzie w tej samej wysyłce.
- **Dołącz wizualizację z edytora…**: lista innych wizualizacji (najpierw te z tego samego zlecenia albo klienta, jest
  wyszukiwarka). Do wysyłki trafia **kopia** aktualnego obrazu; tamta wizualizacja zostaje osobno i niczego w niej to nie zmienia.
- Limity: do 8 obrazów i 20 MB razem. Przy próbie przekroczenia aplikacja mówi, co usunąć.
- Mail ma wszystkie obrazy w załącznikach (`druk24-<nazwa>-v1-1.jpg`, `-2`, …), podgląd każdego w treści z numerem „Obraz n z N”
  i pytanie w liczbie mnogiej. Domyślna treść zmienia się na „Przesyłam wizualizacje (3 obrazy) do akceptacji, proszę o potwierdzenie
  albo wskazanie wybranej”. W oknie wysyłki widać miniatury całego zestawu i link „Zmień zestaw”.
- **Klient odpowiada raz, na całość**: jedno „Wszystko OK” albo jedne uwagi. Jeśli wybiera jedną z propozycji, pisze to w uwagach
  (strona prosi o numer obrazu). Biuro dostaje zwykły mail o odpowiedzi z dopiskiem, że wysyłka miała N obrazów.
- Zestaw można zmieniać do chwili odpowiedzi klienta (także po wysłaniu, jeśli klient jeszcze nie odpowiedział; zmiana dotyczy
  tego, co klient zobaczy po odświeżeniu strony, ale mail już wysłany się nie zmienia, więc po zmianach wyślij ponownie). Po
  odpowiedzi klienta zestaw jest zablokowany.
- Nowa wersja (np. po uwagach) dziedziczy cały zestaw; pliki są kopiowane, więc poprzednia wersja zostaje taka, jak ją klient widział.
  Usunięcie wizualizacji kasuje też wszystkie jej obrazy dodatkowe.

## Powiązanie ze zleceniami z Produkcji

Wizualizację można podpiąć pod konkretne zlecenie, a aplikacje Produkcja i Wizualki przenoszą się wzajemnie do siebie.
Potrzebne jest do tego konto z uprawnieniem do wizualizacji **i** do podglądu zleceń („Podgląd zleceń” w panelu, zakładka
Pracownicy). Kto ma tylko jedno z nich, używa Wizualek po staremu (z wolnym polem „numer zlecenia”).

- **Z Produkcji do wizualki**: w karcie zlecenia jest sekcja **Wizualizacje dla klienta**: lista wizualizacji tego zlecenia
  (status, wersja, kiedy zmieniona; link otwiera ją w Wizualkach) oraz przyciski „Nowa wizualizacja koszulek” i „Wgraj gotowy
  obraz”. Nowa wizualizacja otwiera się od razu z nazwą, klientem i e-mailem ze zlecenia.
- **Grafiki ze zlecenia**: w edytorze, pod polami, jest panel **Grafiki ze zlecenia** z miniaturami plików, które klient dołączył
  do zamówienia albo dodał zespół. „Dodaj na koszulkę” wstawia grafikę na wybraną teraz stronę (przód albo tył); przy gotowym
  obrazie „Użyj jako wizualizacji” ustawia plik jako obraz do wysłania. Edytor pokazuje PNG, JPG, WebP, GIF i SVG do 40 MB;
  PDF, AI, PSD i podobne są wyszarzone (wyeksportuj je do PNG i dodaj do zlecenia).
- **Z Wizualek do zlecenia**: numer zlecenia w szczegółach wizualizacji jest linkiem, jest też przycisk „Otwórz zlecenie
  w Produkcji”; w edytorze link „Otwórz w Produkcji” obok powiązanego zlecenia.
- **Wybór zlecenia w edytorze**: przycisk „Wybierz zlecenie z Produkcji” pokazuje zlecenia z tablicy (od najnowszych),
  a po wpisaniu frazy (numer, nazwa, klient) także zakończone. Wybranie zlecenia uzupełnia **tylko puste** pola (nazwa, klient,
  e-mail); „Odepnij” wraca do wolnego pola z numerem.
- **Tablica Produkcji**: kafelek zlecenia z wizualizacją ma znacznik „Wizualka: …” (szkic, czeka na klienta, klient OK,
  poprawki od klienta; przy kilku wizualizacjach liczy się najpilniejsza).
- **Historia zlecenia**: w karcie zlecenia (Historia) pojawiają się wpisy: wizualizacja przypisana lub odpięta, wysłana do klienta
  (z numerem wersji), klient zaakceptował albo prosi o poprawki (autor: „Klient”), wizualizacja usunięta.
  Aplikacja **nie zmienia** etapu ani statusu „Wstrzymane” zlecenia; to zostaje decyzją pracownika.
- **Adresy**: `produkcja/?order=<id zlecenia>` otwiera kartę zlecenia; `wizualki/?order=<id>&new=tshirt|image` otwiera nową
  wizualizację dla zlecenia (bez `new`: istniejącą, a gdy jej nie ma, nową). Adres jest po wejściu czyszczony.
- Gdy zlecenie zniknie z Produkcji, wizualizacja zostaje i da się ją zapisywać; edytor zaznacza, że zlecenia już nie ma.

## Wgranie na serwer

1. Wgraj cały folder `wizualki/` (razem z `assets/` i `swatches.json`) oraz pliki `wizualka.php` i `wizualki-lib.php` do `/drukulator/`.
2. Wgraj `staff-panel.php` (link i licznik) i `mail-audit-lib.php` (nowe rodzaje wiadomości w historii poczty).
   Do powiązania ze zleceniami wgraj też zaktualizowane `produkcja/lib.php`, `produkcja/app.js`, `produkcja/app.css` i
   `produkcja/index.php`. Wizualki działają bez nich, ale wtedy nie ma przejść między aplikacjami.
3. Nowe uprawnienie: w `staff-auth-lib.php`, w funkcji `d24_staff_permissions_catalog()`, dopisz linię
   `'proofs_manage' => 'Wizualizacje dla klientów (tworzenie, wysyłka)',` (albo wgraj plik z repozytorium, jeśli na serwerze
   nie ma w nim własnych zmian). Potem w panelu, w zakładce **Pracownicy**, zaznacz je osobom, które mają robić wizualizacje.
   Administrator WordPressa ma dostęp od razu.
4. Wejdź na `/drukulator/wizualki/` po zalogowaniu. Tabele w bazie (`drukulator_proofs`, `drukulator_proof_versions`,
   `drukulator_proof_images`) utworzą się same; starsza instalacja sama dostaje nową kolumnę `order_id` (powiązanie ze zleceniem)
   i tabelę obrazów dodatkowych, istniejące wizualizacje zostają bez zmian.

Pliki obrazów leżą w podfolderze `wizualki` tego samego folderu poza stroną, co pliki zleceń z Produkcji
(zob. `PRODUKCJA.md`, „Gdzie leżą pliki zleceń”). Klient widzi obraz tylko przez swój token, pracownik przez `wizualki/image.php`.

## Dobrze wiedzieć

- Wizualizacje bez zmian od 12 miesięcy są usuwane razem z plikami (sprzątanie przy wejściu do aplikacji, raz na 6 godzin).
- Obraz jest zmniejszany do ok. 1,8 MB (limit plików wielu hostingów to 2 MB); jeśli serwer i tak odrzuci, aplikacja sama próbuje
  mniejszego pliku. Opis edytora (grafiki, napisy) ma limit 3,5 MB razem.
- Opis edytora trzymają trzy ostatnie wersje; starsze zostają jako sam obraz.
- „Wysłano” oznacza, że WordPress przyjął wiadomość (tak samo jak w historii poczty w panelu), nie że klient ją odebrał.
  Link do strony klienta można też skopiować z karty wizualizacji i wysłać innym kanałem.
- Aplikacja generuje na razie koszulki (przód i tył, na kilku stronach). Inne produkty przechodzą przez „Wgraj gotowy obraz”.
- Miniatury grafik ze zlecenia robi serwer biblioteką GD (jest na większości hostingów). Bez GD, dla bardzo dużych obrazów
  albo gdy brakuje pamięci PHP kafelek pokazuje „brak podglądu”, ale plik nadal można dodać do edytora.
- Typ pliku ze zlecenia jest rozpoznawany po zawartości, nie po rozszerzeniu; plik „.png”, który nie jest obrazem, zostanie odrzucony.

## Palety i szablon

- Kolory: `python3 tools/aco_to_json.py paleta.aco wizualki/swatches.json` (paleta z Photoshopa, tylko kolory RGB).
- Szablon koszulki (`wizualki/assets/*_fill.png`, `*_line.png`, `logo.png`) został wycięty z przykładowej wizualki
  skryptem `tools/build_wizualki_templates.py`; nowy kształt koszulki wymaga nowych warstw w tych samych wymiarach.

## Testy

`python3 tests/wizualki_e2e.py` uruchamia prawdziwy PHP (`php -S`) z atrapą WordPressa (`tests/wizualki_stub/`: SQLite, poczta
zapisywana do pliku) i przechodzi cały obieg w Chromium: uprawnienia, edytor, zapis, wysyłkę, stronę klienta, odpowiedzi,
nowe wersje, błąd poczty, usuwanie i sprzątanie. Zmienna `D24_SAMPLE_BLUE=/ścieżka/wizualka.jpg` dodaje porównanie rysunku
z prawdziwą wizualką, a `D24_OUT=/katalog` zapisuje zrzuty ekranu.

`python3 tests/wizualki_produkcja_e2e.py` sprawdza powiązanie ze zleceniami na **prawdziwym kodzie Produkcji** (atrapą jest tylko
WordPress, poczta i logowanie): uprawnienia do wizualek i zleceń, wyszukiwanie zleceń, pliki zlecenia (miniatury, obrót EXIF,
rozpoznawanie po zawartości), zapis z powiązaniem, wpisy w historii zlecenia, sekcję w karcie zlecenia, znacznik na tablicy,
wejścia `?order=` w obu aplikacjach, wybór zlecenia w edytorze, usunięte zlecenie i aktualizację bazy z wersji 1.0.

`python3 tests/wizualki_zestaw_e2e.py` sprawdza wysyłkę kilku obrazów naraz: aktualizację bazy z wersji 1.1, dodawanie plików i dołączanie
innych wizualizacji (limity, błędy, blokada po odpowiedzi klienta), usuwanie, mail z wieloma załącznikami, stronę klienta
(dostęp tylko do wysłanych obrazów), jedną odpowiedź na całość, dziedziczenie zestawu przez nową wersję, sprzątanie plików oraz
obsługę w aplikacji (wiele plików naraz, okno dołączania, okno wysyłki).

`python3 tests/wizualki_strony_e2e.py` sprawdza strony w edytorze: pasek stron w przeglądarce (dodaj, powiel, nazwa, kolejność,
usuwanie, limity), zapis jako zestaw (kolory na obrazach, wspólna pula grafik w opisie), ponowne otwarcie i poprawkę w miejscu,
kolejność z plikami ręcznymi, mail i stronę klienta, nową wersję po uwagach, API (numer strony, zastępowanie, blokada po odpowiedzi)
oraz aktualizację bazy z wersji 1.2 i zgodność ze starym opisem jednej koszulki.

`python3 tests/wizualki_telefon_e2e.py` sprawdza obsługę na telefonie (emulacja 390 px z dotykiem): brak przewijania w bok, pola 16 px,
zakładki i przyciski w jednym rzędzie, powiększony podgląd jednej strony i przełącznik Przód/Tył, przyklejony pasek i podgląd
podczas przewijania, zmniejszanie podglądu przy pisaniu, 8 stron i limit, dotykowe zaznaczanie warstwy oraz przeciąganie uchwytów
rozmiaru i obrotu, miniatury zestawu bez nakładania. Zrzuty ekranu (`telefon-*.png`) trafiają do `D24_OUT`.
