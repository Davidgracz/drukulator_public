# Druk24 Produkcja (`produkcja/`)

Cyfrowa tablica zleceń drukarni pod adresem `/drukulator/produkcja/`. Logowanie i uprawnienia są te same co w panelu
pracowniczym, a zamówienia z Drukulatora pojawiają się na tablicy same (ta sama tabela w bazie).

## Wgranie na serwer

1. Skopiuj cały folder `produkcja/` (jest w nim też `picker.js`, `thumb.php` i `thumb-lib.php`) oraz `send-order.php` i `staff-panel.php` do `/drukulator/`.
2. Nie nadpisuj `staff-auth-lib.php` ani `data/prices.json` wersją z repozytorium.
3. Otwórz `/drukulator/produkcja/` po zalogowaniu. Tabele w bazie utworzą się przy pierwszym wejściu.

Zrób wcześniej kopię plików i bazy.

## Gdzie leżą pliki zleceń

Pliki dołączone do zleceń (także zdjęcia kartek) trafiają do folderu `drukulator-pliki-zlecen`. Pobiera je tylko zalogowany
pracownik, przez `file.php`; nazwy plików na dysku są losowe.

1. **Poza stroną** (najlepiej): folder obok katalogu strony, np. obok `public_html`. Dzieje się to samo, jeśli serwer pozwala.
2. **Własny folder**: `define('D24_JOBS_FILES_DIR', '/pełna/ścieżka');` w `wp-config.php` (folder zapisywalny dla PHP).
3. **Gdy hosting nie pozwala pisać poza stroną** (albo pokazuje stronę jako cały dysk, wtedy w Zdrowiu witryny ścieżki
   zaczynają się od `//`): folder powstaje w `wp-content/drukulator-pliki-zlecen`, z blokadą w `.htaccess`. Aplikacja raz
   sprawdza, czy z internetu da się go otworzyć, i jeśli tak, nie zapisuje plików, tylko pokazuje komunikat.

## Numer zlecenia: rok.miesiąc_kolejny (np. `26.12_010`)

- Każde zlecenie dostaje kolejny wolny numer w miesiącu, w którym przyszło. Starsze zlecenia też (przy pierwszym wejściu).
- Numer można wpisać albo poprawić ręcznie (formularz i karta zlecenia). Szukajka i archiwum znajdują po numerze.
- W formularzu „Nowe zlecenie” rok i miesiąc są na stałe (np. `26.12_`), a obok wpisana jest propozycja: największy numer w tym
  miesiącu + 1 (po `26.12_101` będzie `102`). Zostaw ją, a system nada pierwszy wolny numer także wtedy, gdy ktoś zdążył
  zająć ten sam. Zmień tylko, gdy przepisujesz kartkę: wystarczy cyfra (`7` to `26.12_007`). Numery z innych miesięcy
  wpisuje się w imporcie albo w karcie zlecenia.
- Numer z kartki (źródło „Papier”) ma pierwszeństwo: jeśli system nadał go wcześniej innemu zleceniu, tamto dostaje następny wolny.
- Jeśli nadal wypisujecie numerowane kartki, ustaw w „Ustawieniach” **Numery z systemu od** np. 500, żeby się nie zderzały.
- Identyfikator `D24-…` zostaje bez zmian (widzi go klient na stronie statusu). Stary panel pokazuje tylko ten identyfikator.

## Termin wykonania ustawiany sam

Zamówienie bez terminu dostaje go przy pierwszym pokazaniu na tablicy: **data przyjęcia + 1 dzień otwarty dla cyfry, + 7 dni otwartych dla offsetu**
(jak funkcja WORKDAY w Excelu: piątek + 1 = poniedziałek; zamówienie z soboty też dostaje poniedziałek), o godzinie 17:00
albo o zamknięciu, gdy drukarnia zamyka wcześniej (zob. „Godziny otwarcia”). Zlecenie dodane ręcznie albo z importu bez „Daty realizacji” też.

- **Offset** to zamówienie, w którego nazwie, opisie albo szczegółach stoi „offsetowy” jako rodzaj druku (ulotki, plakaty,
  wizytówki). „Papier offsetowy 80 g” albo „Offset 80 g” to papier i liczy się jako cyfra. Wszystko, co nie jest offsetem
  (także wielki format), dostaje termin jak cyfra. Gdy w zamówieniu jest choć jedna pozycja offsetowa, liczy się 7 dni.
- Dni zmienisz w „Ustawieniach” (karta „Termin wykonania sam”), tam też wyłączysz funkcję. Zakres 1–60.
- **Klient go nie widzi.** Termin leży tylko w danych tablicy i starego panelu pracowniczego; nie ma go w e-mailach,
  historii zamówienia ani na stronie statusu. Pierwszy ręczny zmieniony termin zostaje zapisany jako „pierwotny”,
  a wyliczony automatycznie nie.
- Dotyczy zamówień złożonych **po** pierwszym otwarciu tablicy z tą wersją. Starsze zostają bez terminu.
- Zamówienia gotowe i anulowane nie dostają terminu. Dni liczą się tylko otwarte: weekendy i dni wolne są pomijane.
- Dopisek „Termin ustawiony automatycznie” jest w historii zlecenia.

## Godziny otwarcia

W „Ustawieniach” (karta „Godziny otwarcia”, dla osób z pełnym dostępem) ustawiasz dla każdego dnia tygodnia, czy drukarnia jest
otwarta i od której do której, oraz **dni wolne** (święta, urlopy: lista dat). Na start jest poniedziałek–piątek 8:00–18:00,
jak na stronie. Co z tego wynika:

- Termin automatyczny liczy tylko dni otwarte i dostaje godzinę mieszczącą się w godzinach pracy tego dnia (17:00, ale nie
  później niż zamknięcie). Termin z samą datą (np. z importu) też dostaje godzinę w godzinach pracy, o ile dzień jest otwarty.
- Przyciski terminu liczą czas pracy, a nie zegarowy: „Za 2 godz.” w piątek o 17:30 daje poniedziałek ok. 9:30, „+1 godz.” w karcie
  zlecenia idzie tak samo, a „Jutro 10:00” pokazuje następny dzień otwarty (np. „Pon 10:00”, a godzina 10:00 jest dopasowana do
  godzin otwarcia tego dnia).
- **Termin wpisany ręcznie** (pole daty, przeciągnięcie na osi, strzałki) zostaje taki, jaki podasz, bo człowiek ma ostatnie słowo.
  Gdy wypada poza godzinami albo w dzień zamknięty, pod polem pojawia się podpowiedź („Drukarnia jest wtedy zamknięta (sobota)”).
- Zmiana godzin nie przestawia terminów, które już są na tablicy. Dotyczy kolejnych zamówień i kliknięć.
- Godziny widzą wszyscy z dostępem do tablicy (potrzebują ich przyciski), zmienia tylko pełny dostęp.
- Automatycznych świąt państwowych nie ma; dni wolne wpisujesz sam (np. 24–26.12).

## Import zleceń (przycisk „Importuj”)

Zlecenia można wczytać z pliku CSV, ze zdjęcia kartki albo z wklejonego tekstu. **Nic nie dodaje się samo**: najpierw
sprawdzasz listę i klikasz „Dodaj zaznaczone”. Data realizacji bez godziny oznacza 17:00.

### Z pliku CSV

1. „Pobierz wzór” zapisuje plik `wzor-zlecen.csv` z nazwami kolumn. Wypełnij go (jeden wiersz to jedno zlecenie).
   Możesz też użyć własnego arkusza, jeśli pierwszy wiersz nazywa kolumny.
2. Zapisz jako CSV (w Excelu najlepiej „CSV UTF-8”). Działają też średnik, przecinek, tabulator i kodowanie Windows-1250.
3. „Wybierz plik CSV”, przejrzyj listę, w razie potrzeby „Popraw pola”, potem dodaj.

| Kolumna | Przykłady wartości |
| --- | --- |
| Numer | `26.12_030`; puste: system nada sam |
| Klient, Telefon, E-mail | nazwisko albo firma |
| Zamówienie (lub Produkt), Opis | tekst |
| Nakład (lub Ilość) | `1000`, `1 000 szt.`; inne zapisy trafiają do opisu |
| Cena (lub Wartość) | `304`, `1 234,50 zł` |
| Data przyjęcia, Data realizacji (lub Termin) | `04.12`, `04.12.2026`, `2026-12-04` |
| Godzina | `14`, `14:00` |
| Materiał od klienta, Rozliczenie, Dostawa, Uwagi | tekst |

- Potrzebne są co najmniej dwie kolumny o znanych nazwach. Nieznane kolumny i nieczytelne wartości trafiają do uwag.
- Numer, który ma już inne zlecenie z kartki albo który powtarza się w pliku, jest odznaczony. Dzięki temu ponowny import
  nie dubluje zleceń **z numerami**. Wiersze bez numeru dodadzą się drugi raz.
- Do 300 zleceń w jednym pliku. Pliki `.xlsx` i `.numbers` zapisz najpierw jako CSV.
- Zlecenia z terminem w przeszłości od razu pokażą się jako „po terminie”. Załatwionych nie importuj.

### Z kartki (zdjęcie)

Czytane są rubryki formularza: numer, zamówienie, data przejęcia, data realizacji, dane klienta, materiał od klienta,
opis, wartość, rozliczenie, odbiór/dostawa. Zdjęcie można zostawić przy zleceniu.

#### Włączenie czytania zdjęć

Bez klucza działa import CSV i wklejanie tekstu.

1. Załóż klucz API w konsoli Claude (<https://platform.claude.com>) i doładuj konto. Odczyty są płatne.
2. W `wp-config.php` na serwerze, nad wierszem „That's all, stop editing”, dodaj:

   ```php
   define('D24_ANTHROPIC_API_KEY', 'tu-wklej-klucz');
   // define('D24_AI_MODEL', 'claude-sonnet-5-5'); // opcjonalnie inny model
   ```

3. Klucza nie wpisuj w żadnym pliku Drukulatora ani w repozytorium.

Koszt jednego zdjęcia to szacunkowo kilka–kilkanaście groszy (sprawdź zużycie w konsoli po pierwszych próbach).
Limit w kodzie: 200 zdjęć na dobę. Zdjęcia z danymi klientów są wysyłane do firmy Anthropic, więc
**dopisz to w polityce prywatności** i sprawdź warunki przetwarzania danych.

## Wybór produktu z cennika w „Nowe zlecenie”

W każdej pozycji nowego zlecenia nad polami jest lista **„Wybierz z cennika”**. Wybierasz produkt, a potem z list: rodzaj druku,
wariant, format, nakład. Nazwa, opis, nakład, cechy i **cena** wpisują się same. Wszystko można potem poprawić ręcznie, a ręczny
wpis zostaje, dopóki nie wybierzesz czegoś innego. Pole „Razem do zapłaty” przelicza się z pozycji.

- Ceny liczy ten sam kod co w Drukulatorze (`js/calculators.js`) z tego samego pliku `data/prices.json`. Zmiana cennika w panelu
  działa tu po odświeżeniu strony. Nic w cenach ani w kalkulatorze nie zostało zmienione.
- Pokryte: wizytówki, ulotki, plakaty (formaty standardowe, także wielkoformatowe), notesy i bloczki, koperty / teczki / papier firmowy,
  kalendarze, restauracje i hotele, roll-upy i X-banery, banery i folie (wpisujesz wymiar w cm), naklejki / etykiety / magnesy
  (wymiar w mm) i taxi, laminowanie.
- Nie ma jeszcze: druku cyfrowego i ksero, oprawy, plakatu na własny wymiar, odzieży z nadrukiem, płótna, PVC i pianki, ślubów.
  Te pozycje wpisujesz ręcznie albo wczytujesz z koszyka Drukulatora, tak jak dotąd.
- Gdy nakład lub wymiar wykracza poza kalkulator (np. baner powyżej 160 cm krótszego boku), pod listą pojawia się komunikat
  i cena zostaje pusta. Wpisujesz ją ręcznie.
- Opis „Offsetowy” (ulotki, wizytówki, plakaty) sprawia, że termin ustawia się o 7 dni, reszta dostaje 1 dzień.
- Do działania potrzebne są na serwerze `/drukulator/js/calculators.js` i `/drukulator/data/prices.json` (są już w Drukulatorze).
  Bez nich lista pokazuje „Cennik niedostępny”, a formularz działa jak wcześniej.

## Miniatura zlecenia na tablicy

Kafelek zlecenia pokazuje po prawej małą miniaturę obrazu, żeby od razu było widać, czego dotyczy zlecenie.

- **Automatycznie** bierze pierwszy obraz spośród plików zlecenia (JPG, PNG, WebP, GIF, SVG; najpierw te od klienta, bo dodano je jako pierwsze). PDF-y i pliki z programów graficznych nie dostają miniatury.
- **Ręcznie**: w karcie zlecenia, w sekcji „Pliki”, przy każdym obrazie jest przycisk „Na tablicę”. „Bez miniatury” wyłącza obrazek na kafelku, „Automatycznie” wraca do pierwszego obrazu. Wybór zapisuje się w historii zlecenia i da się go cofnąć. Ustawia go ten, kto robi zlecenie, albo osoba z pełnym dostępem.
- Jeśli wybrany plik zostanie usunięty, kafelek wraca do automatu.
- Miniatury (dłuższy bok 240 px, z uwzględnieniem obrotu ze zdjęć z telefonu) powstają przy pierwszym wyświetleniu i leżą w podfolderze `_thumbs` obok plików zleceń. Znikają razem z plikiem. Przeglądarka trzyma je do doby, więc odświeżanie tablicy ich nie pobiera na nowo.
- Zdjęcie, którego serwer nie zmniejszy (za duże dla limitu pamięci PHP, uszkodzone, fałszywe rozszerzenie), po prostu nie dostaje miniatury; reszta tablicy działa. Przy `memory_limit` 128 MB dotyczy to zdjęć powyżej ok. 18 megapikseli.
- Miniatury są tylko dla plików, które Produkcja zachowuje (ustawienie „Zachowuj przy zleceniu pliki dołączone do zamówienia” w Ustawieniach).
- Baza: przy pierwszym wejściu po aktualizacji do tabeli zleceń dopisuje się kolumna `cover` (wersja bazy 1.2); istniejące zlecenia dostają miniaturę automatyczną.

## Alarmy czasowe

Kolory przed godziną odbioru (żółty, pomarańczowy, czerwony), „czas odbioru” i „po terminie”. Progi zależą od nakładu
i produktu; zmienia je osoba z pełnym dostępem w „Ustawieniach”. Tablica musi być otwarta, a dźwięk rusza po pierwszym kliknięciu.

## Wizualizacje dla klienta (Wizualki)

Jeśli konto ma uprawnienie „Wizualizacje dla klientów”, karta zlecenia ma sekcję **Wizualizacje dla klienta** (lista z
statusem i przyciski „Nowa wizualizacja koszulek” oraz „Wgraj gotowy obraz”), kafelek na tablicy ma znacznik „Wizualka: …”,
a w nagłówku jest link do Wizualek. Adres `produkcja/?order=<id zlecenia>` otwiera kartę zlecenia (tak wracają użytkownicy
z Wizualek). Pliki zlecenia można w Wizualkach wstawiać do wizualizacji; szczegóły w `WIZUALKI.md`. Bez tego uprawnienia
(albo bez plików Wizualek na serwerze) nic z tego nie jest widoczne.

## Nowe zlecenie (okienko)

„Nowe zlecenie” i „Importuj” otwierają okienko na środku ekranu (na telefonie na cały ekran). Lewa kolumna: klient oraz termin i
odbiór. Prawa: co robimy (cennik, koszyk, pozycje) oraz pliki i notatka. Na dole zawsze widać kwotę razem i „Dodaj zlecenie”.
Numer (nadaje się sam) jest w nagłówku, a nazwa zlecenia, źródło i „Kto robi” w zwijanym „Więcej opcji”. Karta zlecenia, archiwum i
ustawienia zostają panelem z boku.

## Usuwanie zlecenia (np. próbnego)

Na dole karty zlecenia jest przycisk **„Usuń zlecenie…”** (tylko administrator i pełny dostęp; drugie kliknięcie potwierdza).
Usuwa zamówienie, zlecenie, numer, historię, wpisy produkcji i pliki z dysku, zwraca kod rabatowy do puli i **odejmuje zamówienie
od statystyk sklepu** (zamówienia, wartość, produkty, „doszło do zamówienia”). Odwiedziny, godziny i źródła ruchu zostają.
Zlecenia dodane ręcznie nie były w statystykach, więc nic się nie odejmuje. Zamówienia z wersji starszych niż 0.26.42 odejmuje się
według aktualnych danych zamówienia (przy zmienionej cenie kwota może się różnić). Nie da się cofnąć.

**Kilka naraz:** przycisk „Zaznacz i usuń zlecenia” pod tablicą włącza tryb zaznaczania (karta zaznacza się kliknięciem, pasek na dole
ma „Zaznacz widoczne”, „Odznacz”, „Usuń zaznaczone…”, „Gotowe”). W archiwum („Wydane i anulowane”) każdy wiersz ma pole wyboru.
Usunięcie wymaga drugiego kliknięcia, naraz najwyżej 200 zleceń.

**W panelu pracowniczym (`staff-panel.php`, zakładka „Zlecenia”):** to samo, dla administratora i osoby z uprawnieniem „Produkcja”.
Karta zlecenia ma na dole sekcję „Usuń zlecenie”, a lista przycisk „Zaznacz kilka zleceń” (zaznaczanie, „Zaznacz widoczne”, „Odznacz”,
„Usuń zaznaczone…”, „Gotowe”). Panel woła `staff-api.php` (akcje `order_purge` i `order_purge_many`), a ta korzysta z `produkcja/lib.php`.

## Znacznik „Czeka na plik” (od 0.26.53)

W koszyku klient wybiera „Dodaj plik teraz” albo „Zamów teraz, pliki doślesz później”. Przy zamówieniu bez pliku `send-order.php` dopisuje do uwag zlecenia
linię „Plik: klient dośle plik później …” (przy dołączonych plikach: „Plik: dołączono N …”). Zlecenie z tą pierwszą linią dostaje na tablicy znacznik
**„Czeka na plik”**; znika, gdy przy zleceniu są już pliki klienta albo wpisana ścieżka do pliku, oraz po wydaniu i anulowaniu. Treść linii widać w karcie zlecenia
w „Uwagach z zamówienia”. Początek tej linii jest wpisany w `send-order.php` i w `produkcja/app.js` (`FILE_LATER_NOTE`), więc zmieniając go, zmień oba miejsca.
Klient dosyła plik odpowiedzią na e-mail z potwierdzeniem (trafia na adres biura), a plik dodaje się do zlecenia jak każdy inny.

## Teczki (łączenie zleceń w grupy, od 0.26.51)

Teczka to nazwana grupa zleceń, np. wszystko jednego klienta albo jedna sprawa. **Zlecenia zostają osobne**: każde ma własny numer,
termin, osobę i etap, nic się nie scala i nie zmienia w statystykach sklepu. Teczka tylko je trzyma razem na tablicy.

- **Utworzenie:** pod osią czasu przycisk „+ Połącz zlecenia w teczkę” włącza tryb zaznaczania (klik w kartę zaznacza). Na dole pasek:
  lista „Nowa teczka” albo istniejąca teczka (wtedy „Dodaj do teczki”), nazwa (podpowiada klienta pierwszego zaznaczonego zlecenia),
  „Zaznacz widoczne”, „Odznacz”, „Utwórz teczkę”, „Anuluj”. Można też w karcie zlecenia, w sekcji „Teczka”.
- **Na tablicy:** zlecenie w teczce ma kolorowy pasek z lewej i znacznik z nazwą; ten sam kolor ma chip teczki pod osią. Klik w chip
  (albo w znacznik) pokazuje na tablicy tylko zlecenia tej teczki, drugi klik wraca do wszystkich. Szukajka znajduje też po nazwie teczki.
- **Pasek otwartej teczki:** „Zmień nazwę”, „Przesuń wszystkie na etap” (przesuwa każde zlecenie, które nie jest już na tym etapie;
  pomija te przypisane komuś innemu, jeśli nie masz pełnego dostępu; komunikat mówi, ile pominięto), „Rozwiąż teczkę” (drugie kliknięcie
  potwierdza; zlecenia zostają, tylko bez grupy), „Zamknij teczkę”.
- **Karta zlecenia:** „Pokaż teczkę na tablicy”, „Wyjmij z teczki”, dodanie do istniejącej albo założenie nowej.
- **Uprawnienia:** zakładanie, dodawanie, wyjmowanie, zmiana nazwy, przesuwanie i rozwiązywanie wymaga uprawnienia do zmiany etapów
  (to samo, co przesuwanie kart). Osoba tylko z podglądem widzi teczki, ale niczego w nich nie zmienia.
- **Historia:** dodanie i wyjęcie zapisują się w historii zlecenia i da się je cofnąć ostatnim wpisem; rozwiązanie teczki zapisuje wpis bez cofania.
  Teczka, z której wyjęto ostatnie zlecenie, znika sama. Zlecenia w teczce po wydaniu trafiają do archiwum, a archiwum szuka też po nazwie teczki.
- **Nazwy** nie mogą się powtarzać (bez względu na wielkość liter), najwyżej 80 znaków. W jednej akcji najwyżej 100 zleceń.
- **Baza:** kolumna `folder_id` w tabeli zleceń i tabela `drukulator_job_folders` (wersja bazy 1.3) dopisują się same przy pierwszym wejściu
  do panelu po wgraniu 0.26.51 (dbDelta).

## Testy

`python3 tests/produkcja_godziny_e2e.py` (prawdziwy PHP, atrapa WordPressa, zamrożony zegar serwera): zapis i walidację godzin,
termin automatyczny w dniach otwartych (weekend, dni wolne, wcześniejsze zamknięcie, otwarta sobota), przyciski terminu
w piątek wieczorem, w sobotę i w zwykły dzień, podpowiedź przy ręcznym terminie oraz kartę godzin na komputerze i telefonie.
`python3 tests/produkcja_cover_e2e.py` sprawdza miniatury zleceń. `python3 tests/produkcja_usuwanie_e2e.py` i `tests/produkcja_usuwanie_wiele_e2e.py` sprawdzają usuwanie zleceń (uprawnienia, pliki, tabele, karta i tryb zaznaczania z potwierdzeniem, archiwum, telefon). `tests/produkcja_nowe_okno_e2e.py` sprawdza okienko dodawania zlecenia (środek ekranu, telefon, wysyłanie formularza, zamykanie). `tests/staff_panel_usuwanie_e2e.py` sprawdza usuwanie w panelu pracowniczym (API, karta, zaznaczanie). `tests/produkcja_teczki_e2e.py` sprawdza teczki (API, uprawnienia, historia i cofanie, archiwum, tablica, karta zlecenia, telefon). Używają atrapy z `tests/wizualki_stub/`.

## Czego nie sprawdzono

Aplikacja była testowana na atrapie WordPressa z bazą SQLite, nie na prawdziwym WordPressie i MySQL.
Dopisanie kolumny `cover` oraz kolumny `folder_id` i tabeli teczek sprawdzono na SQLite, nie na prawdziwym dbDelta w MySQL.
Czytanie zdjęć sprawdzono z atrapą usługi, nie z prawdziwym API ani na prawdziwym odczycie pisma.
