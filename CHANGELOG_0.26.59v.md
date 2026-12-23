# Druk24 online 0.26.59

## Nowe narzędzie: „Sprawdź plik”
- Klient wrzuca plik **PDF, JPG lub PNG** i dostaje checklistę przed drukiem. **Plik jest czytany wyłącznie w przeglądarce — nic nie jest wysyłane na serwer** (test sprawdza, że podczas kontroli nie idzie żadne żądanie z plikiem).
- Przycisk otwierający okno jest w trzech miejscach: **strona główna** (pasek „Masz gotowy plik do druku?” pod popularnymi produktami, więc nie spycha produktów na telefonie), **menu** (od 1240 px szerokości i w menu mobilnym) oraz **koszyk** (link w kroku „Plik do druku”).
- W oknie klient wybiera format wydruku (A7–A0, DL, dwie wizytówki, własne wymiary albo „rozpoznaj sam”) i rodzaj druku (mały format / duży format). Zmiana formatu lub rodzaju przelicza raport bez ponownego wczytywania pliku.
- Raport ma sześć grup jak w checkliście przed drukiem, każda pozycja ma status: **w porządku**, **uwaga**, **do poprawy**, **informacja** albo **sprawdź ręcznie**. Na górze werdykt (dobry / prawie gotowy / wymaga poprawek / nie do sprawdzenia) z licznikami. Przycisk **Kopiuj raport** wkleja wynik jako zwykły tekst (np. do maila lub czatu).
- Teksty są dwujęzyczne (PL/EN), napisane od zera na potrzeby sklepu.

### Co sprawdzamy automatycznie
- **Format i spady** (PDF): ramki TrimBox/BleedBox/CropBox/MediaBox, strona UserUnit i obrót; format netto vs wybrany format (tolerancja 1 mm, niezależnie od orientacji); spad ≥ 3 mm = w porządku, 1,5–3 mm = uwaga, brak = uwaga; bez ramek spad jest szacowany z wymiaru strony (format standardowy + 0–5 mm); ostrzeżenie, gdy strony mają różne rozmiary.
- **Kolory**: RGB / CMYK / skala szarości / kolory dodatkowe (Pantone) w obrazach, grafice wektorowej i tekście; czarny tekst w RGB; drobny tekst w czerni złożonej (C, M, Y i K naraz); profil docelowy PDF/X (OutputIntent, np. FOGRA39) i profile ICC osadzone w obrazach.
- **Obrazy**: rzeczywista rozdzielczość każdego obrazu w PDF (piksele ÷ rozmiar po przeskalowaniu na stronie, także w formularzach i obrazach osadzonych w treści). Mały format: ≥ 300 ppi ok, 150–299 uwaga, poniżej 150 do poprawy; duży format: ≥ 150 / 72–149 / poniżej 72. JPG i PNG: rozdzielczość na wybranym formacie ze spadem 3 mm, proporcje obrazu do formatu, tryb kolorów (RGB / CMYK / szarość), zapisane DPI i profil.
- **Tekst i fonty**: fonty nieosadzone (do poprawy), liczba osadzonych fontów, najmniejszy rozmiar tekstu (poniżej 6 pt uwaga, poniżej 5 pt do poprawy).
- **Ustawienia techniczne**: nadruk (overprint), osobno biały obiekt z nadrukiem (do poprawy), przezroczystości, informacja o wersji PDF i programie.
- **Nazwa pliku**: polskie znaki, spacje, znaki specjalne, kropki, zbyt długie i ogólne nazwy; propozycja poprawnej nazwy (np. `Ulotka_Firmy_Zolc_100.pdf`).
- **Pliki, których nie da się sprawdzić**: PDF zabezpieczony hasłem (do poprawy), uszkodzony PDF, DOCX / AI / PSD / CDR / TIFF i inne (informacja, że obejrzymy go w drukarni), pliki powyżej 150 MB.

### Czego nie sprawdzamy (oznaczone „sprawdź ręcznie”)
- bezpieczny margines 3–5 mm od linii cięcia, głęboka czerń na dużych polach, podgląd nadruku w Acrobacie; przy JPG/PNG także spady.
- Okno przypomina, że to szybka kontrola automatyczna, a nie gwarancja — plik jest oglądany także w drukarni.

## Pod spodem
- `js/file-checker.js` — silnik bez DOM (własny parser PDF: obiekty, strumienie `FlateDecode`/`ASCII85`/`ASCIIHex`/`RunLength`, strumienie obiektów PDF 1.5, drzewo stron, interpreter treści strony z formularzami do głębokości 6; limit 30 stron treści i 15 s). `js/file-checker-ui.js` — okno. `assets/file-checker.css` — style (jasny i ciemny motyw, telefon na cały ekran).
- Analiza przeszła na ok. 60 prawdziwych PDF-ach z dysku bez błędu; rozdzielczość obrazów zgadza się z `pdfimages`.
- Gdy przeglądarka nie potrafi rozpakować strumieni (starsza wersja) albo plik używa nietypowej kompresji, raport mówi to wprost i nie ocenia kolorów, obrazów ani fontów — zamiast udawać, że wszystko jest w porządku.
- Statystyki użycia narzędzia w panelu nie są jeszcze liczone.

## Testy
- Nowe: `tests/file_checker_02659.py` (73 sprawdzenia silnika na plikach budowanych w locie: PDF z ramkami, bez ramek, RGB, CMYK, FOGRA39/PDF/X, strumienie obiektów, zaszyfrowany, uszkodzony, nadruk, JPG/PNG, nazwy plików, PL/EN w każdej pozycji, przeglądarka bez dekompresji strumieni), `tests/file_checker_02659_browser.py` (77 sprawdzeń okna: trzy przyciski, formaty, przeliczanie, kopiowanie, upuszczanie pliku, angielski, telefon, ciemny motyw, szerokości menu, brak wysyłki pliku).
- Zmieniony: `tests/online_header_02637_browser.py` — menu ma teraz sześć pozycji (doszło „Sprawdź plik”).
