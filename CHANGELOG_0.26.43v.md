# 0.26.43v – usuwanie wielu zleceń naraz

- **Tablica produkcji:** pod tablicą jest przycisk **„Zaznacz i usuń zlecenia”** (tylko administrator i pełny dostęp). Włącza tryb zaznaczania: kliknięcie karty (albo jej pola wyboru) zaznacza ją zamiast otwierać, a przeciąganie jest wyłączone. Pasek na dole pokazuje liczbę zaznaczonych i ma przyciski „Zaznacz widoczne” (tylko karty widoczne na ekranie, na telefonie bieżący etap), „Odznacz”, „Usuń zaznaczone…” i „Gotowe”. Usuwanie wymaga drugiego kliknięcia („Na pewno usunąć N na stałe?”); zmiana zaznaczenia cofa to potwierdzenie.
- **Archiwum („Wydane i anulowane”):** każdy wiersz ma pole wyboru, a nad listą są „Zaznacz wszystkie”, „Odznacz” i „Usuń zaznaczone…” (też z drugim kliknięciem). Po usunięciu lista odświeża się sama, szuflada zostaje otwarta.
- Każde zlecenie jest usuwane tak samo jak pojedynczo w 0.26.42 (z plikami, historią, zwrotem kodu rabatowego i odjęciem od statystyk sklepu). Jedno nieudane nie wstrzymuje reszty; komunikat podaje, ile usunięto, ile odjęto ze statystyk i ile się nie udało. Naraz można usunąć do 200 zleceń.
- Nowy test: `tests/produkcja_usuwanie_wiele_e2e.py`.
