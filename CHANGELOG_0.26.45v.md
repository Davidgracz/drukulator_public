# 0.26.45v – usuwanie zleceń w panelu pracowniczym (staff-panel.php)

- **Karta zlecenia** w panelu pracowniczym (zakładka „Zlecenia”) ma na dole sekcję **„Usuń zlecenie”**. Przycisk działa na dwa kliknięcia („Na pewno usunąć na stałe? Kliknij jeszcze raz.”).
- **Lista zleceń** ma przycisk **„Zaznacz kilka zleceń”**: kliknięcie zlecenia je zaznacza (karta się nie otwiera), a pasek nad listą pokazuje liczbę zaznaczonych oraz przyciski „Zaznacz widoczne” (zgodnie z wyszukiwarką i filtrami), „Odznacz”, „Usuń zaznaczone…” (też dwa kliknięcia) i „Gotowe”.
- Opcje widzi tylko administrator i osoba z uprawnieniem „Produkcja” (pełny dostęp do zleceń). Reszta panelu nie zmienia się.
- Usuwanie działa tak samo jak w aplikacji Produkcja (0.26.42–0.26.43): kasuje zamówienie, zlecenie, historię, numer, wpisy produkcji i pliki z dysku, zwraca kod rabatowy i odejmuje zamówienie od statystyk sklepu (odwiedziny i źródła ruchu zostają). Nie da się cofnąć. Komunikat po usunięciu zostaje na ekranie dłużej (9 s).
- Serwer: nowe akcje `order_purge` i `order_purge_many` w `staff-api.php` (wymagają tokenu sesji i uprawnienia `orders_production`); korzystają z `produkcja/lib.php`, więc folder `produkcja/` musi być na serwerze (jest w paczce).
- Nowy test: `tests/staff_panel_usuwanie_e2e.py` (prawdziwy `staff-api.php` i prawdziwy skrypt panelu na atrapie WordPressa). Atrapa logowania w testach dostała `d24_staff_can`.
