# Drukulator 0.26.33v — telefon bez bloku powitalnego; nowa aplikacja „Druk24 Produkcja”

## Strona

- Na telefonie nie ma bloku powitalnego. Okno asystenta pojawia się dopiero, gdy coś je otworzy
  (`assets/frontend-refresh.css`).
- Plik weryfikacji Google Search Console (`googlee573166d378eb763.html`) trafił do repozytorium.

## Druk24 Produkcja (nowy folder `produkcja/`, opis w `PRODUKCJA.md`)

- Tablica zleceń z etapami, przeciąganiem, osią dnia, historią i cofaniem; zlecenia z Drukulatora i dodawane ręcznie.
- Alarmy przed godziną odbioru zależne od nakładu.
- Numery zleceń rok.miesiąc_kolejny (np. 26.12_010).
- Przenoszenie zleceń z kartki: ze zdjęcia (wymaga klucza API w `wp-config.php`) albo z wklejonego tekstu.

## Zmiany w istniejących plikach

- `send-order.php`: pliki klientów mogą zostawać przy zleceniu (domyślnie wyłączone).
- `staff-panel.php`: link do tablicy produkcji.
- Ceny i logika liczenia bez zmian.
