# Druk24 Produkcja (`produkcja/`)

Cyfrowa tablica zleceń drukarni pod adresem `/drukulator/produkcja/`. Logowanie i uprawnienia są te same co w panelu
pracowniczym, a zamówienia z Drukulatora pojawiają się na tablicy same (ta sama tabela w bazie).

## Wgranie na serwer

1. Skopiuj cały folder `produkcja/` oraz `send-order.php` i `staff-panel.php` do `/drukulator/`.
2. Nie nadpisuj `staff-auth-lib.php` ani `data/prices.json` wersją z repozytorium.
3. Otwórz `/drukulator/produkcja/` po zalogowaniu. Tabele w bazie utworzą się przy pierwszym wejściu.

Zrób wcześniej kopię plików i bazy.

## Numer zlecenia: rok.miesiąc_kolejny (np. `26.12_010`)

- Każde zlecenie dostaje kolejny wolny numer w miesiącu, w którym przyszło. Starsze zlecenia też (przy pierwszym wejściu).
- Numer można wpisać albo poprawić ręcznie (formularz i karta zlecenia). Szukajka i archiwum znajdują po numerze.
- Numer z kartki (źródło „Papier”) ma pierwszeństwo: jeśli system nadał go wcześniej innemu zleceniu, tamto dostaje następny wolny.
- Jeśli nadal wypisujecie numerowane kartki, ustaw w „Ustawieniach” **Numery z systemu od** np. 500, żeby się nie zderzały.
- Identyfikator `D24-…` zostaje bez zmian (widzi go klient na stronie statusu). Stary panel pokazuje tylko ten identyfikator.

## Przenoszenie z kartki („Ze zdjęcia”)

Czytane są rubryki formularza: numer, zamówienie, data przejęcia, data realizacji, dane klienta, materiał od klienta,
opis, wartość, rozliczenie, odbiór/dostawa. **Nic nie dodaje się samo**: najpierw sprawdzasz i poprawiasz pola.
Data realizacji bez godziny oznacza 17:00. Zdjęcie można zostawić przy zleceniu.

### Włączenie czytania zdjęć

Bez klucza działa tylko wklejanie tekstu (słabo radzi sobie z odręcznym pismem).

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

## Alarmy czasowe

Kolory przed godziną odbioru (żółty, pomarańczowy, czerwony), „czas odbioru” i „po terminie”. Progi zależą od nakładu
i produktu; zmienia je osoba z pełnym dostępem w „Ustawieniach”. Tablica musi być otwarta, a dźwięk rusza po pierwszym kliknięciu.

## Czego nie sprawdzono

Aplikacja była testowana na atrapie WordPressa z bazą SQLite, nie na prawdziwym WordPressie i MySQL.
Czytanie zdjęć sprawdzono z atrapą usługi, nie z prawdziwym API ani na prawdziwym odczycie pisma.
