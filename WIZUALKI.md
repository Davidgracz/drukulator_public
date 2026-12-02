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
   Kopia (Bcc) trafia do skrzynki biura.
4. **Klient** na stronie widzi obraz, może go powiększyć, potwierdza akceptację (z podpisem, nieobowiązkowo) albo pisze,
   co poprawić. Może zmienić odpowiedź do 10 razy na jedną wersję; biuro dostaje mail przy każdej zmianie.
5. **Biuro**: mail „Wizualizacja zaakceptowana” albo „Uwagi do wizualizacji” (Reply-To to klient), na liście kropka przy nowej
   odpowiedzi, w panelu licznik. Po uwagach przycisk **Popraw (nowa wersja)** otwiera edytor z poprzednim nadrukiem.
   Wersja, której klient jeszcze nie dostał, jest poprawiana na miejscu; wysłana zostaje w historii.

## Wgranie na serwer

1. Wgraj cały folder `wizualki/` (razem z `assets/` i `swatches.json`) oraz pliki `wizualka.php` i `wizualki-lib.php` do `/drukulator/`.
2. Wgraj `staff-panel.php` (link i licznik) i `mail-audit-lib.php` (nowe rodzaje wiadomości w historii poczty).
3. Nowe uprawnienie: w `staff-auth-lib.php`, w funkcji `d24_staff_permissions_catalog()`, dopisz linię
   `'proofs_manage' => 'Wizualizacje dla klientów (tworzenie, wysyłka)',` (albo wgraj plik z repozytorium, jeśli na serwerze
   nie ma w nim własnych zmian). Potem w panelu, w zakładce **Pracownicy**, zaznacz je osobom, które mają robić wizualizacje.
   Administrator WordPressa ma dostęp od razu.
4. Wejdź na `/drukulator/wizualki/` po zalogowaniu. Tabele w bazie (`drukulator_proofs`, `drukulator_proof_versions`) utworzą się same.

Pliki obrazów leżą w podfolderze `wizualki` tego samego folderu poza stroną, co pliki zleceń z Produkcji
(zob. `PRODUKCJA.md`, „Gdzie leżą pliki zleceń”). Klient widzi obraz tylko przez swój token, pracownik przez `wizualki/image.php`.

## Dobrze wiedzieć

- Wizualizacje bez zmian od 12 miesięcy są usuwane razem z plikami (sprzątanie przy wejściu do aplikacji, raz na 6 godzin).
- Obraz jest zmniejszany do ok. 1,8 MB (limit plików wielu hostingów to 2 MB); jeśli serwer i tak odrzuci, aplikacja sama próbuje
  mniejszego pliku. Opis edytora (grafiki, napisy) ma limit 3,5 MB razem.
- Opis edytora trzymają trzy ostatnie wersje; starsze zostają jako sam obraz.
- „Wysłano” oznacza, że WordPress przyjął wiadomość (tak samo jak w historii poczty w panelu), nie że klient ją odebrał.
  Link do strony klienta można też skopiować z karty wizualizacji i wysłać innym kanałem.
- Aplikacja generuje na razie koszulki (przód i tył). Inne produkty przechodzą przez „Wgraj gotowy obraz”.

## Palety i szablon

- Kolory: `python3 tools/aco_to_json.py paleta.aco wizualki/swatches.json` (paleta z Photoshopa, tylko kolory RGB).
- Szablon koszulki (`wizualki/assets/*_fill.png`, `*_line.png`, `logo.png`) został wycięty z przykładowej wizualki
  skryptem `tools/build_wizualki_templates.py`; nowy kształt koszulki wymaga nowych warstw w tych samych wymiarach.

## Testy

`python3 tests/wizualki_e2e.py` uruchamia prawdziwy PHP (`php -S`) z atrapą WordPressa (`tests/wizualki_stub/`: SQLite, poczta
zapisywana do pliku) i przechodzi cały obieg w Chromium: uprawnienia, edytor, zapis, wysyłkę, stronę klienta, odpowiedzi,
nowe wersje, błąd poczty, usuwanie i sprzątanie. Zmienna `D24_SAMPLE_BLUE=/ścieżka/wizualka.jpg` dodaje porównanie rysunku
z prawdziwą wizualką, a `D24_OUT=/katalog` zapisuje zrzuty ekranu.
