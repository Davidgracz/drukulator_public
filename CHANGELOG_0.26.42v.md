# 0.26.42v – trwałe usuwanie zleceń (np. próbnych) razem ze statystykami

- **Produkcja:** karta zlecenia ma na dole przycisk **„Usuń zlecenie…”**. Widzi go tylko administrator i osoba z pełnym dostępem do zleceń. Przycisk działa na dwa kliknięcia: pierwsze pyta „Na pewno usunąć na stałe?”, drugie usuwa. Zlecenia nie da się przywrócić.
- Usunięcie kasuje zamówienie, zlecenie, numer, historię, wpisy produkcji i pliki zlecenia z dysku. Kod rabatowy użyty w zamówieniu wraca do puli.
- **Statystyki:** zamówienie jest odejmowane od liczby zamówień, wartości sprzedaży, podziału na produkty i od licznika „doszło do zamówienia” (sesja klienta liczy się znów jako niezamawiająca, jeśli nie miała innych zamówień). Odwiedziny, godziny i źródła ruchu zostają, bo odwiedziny faktycznie się odbyły. Zlecenia dodane ręcznie w produkcji nigdy nie były w statystykach sklepu, więc nic nie jest odejmowane.
- Od tej wersji statystyki zapisują przy każdym zamówieniu, ile dołożyło do liczników (tabela sprzedaży dostaje kolumny `session_hash` i `detail`, baza 2.3; dopisują się same przy pierwszym użyciu statystyk). Zamówienia sprzed tej wersji są odejmowane według aktualnych danych zamówienia, więc jeśli ktoś po złożeniu zmienił w produkcji cenę albo pozycje, odjęta kwota może się różnić od tej, która została doliczona.
- Do dziennika monitoringu trafia wpis `order_deleted` (kto i które zlecenie). Dziennik wysyłek maili zostaje bez zmian. Wizualizacje klienta powiązane ze zleceniem nie są usuwane.
- Nie ma usuwania zbiorczego ani przycisku na starej liście zamówień w panelu pracownika; usuwa się z karty zlecenia w produkcji (zlecenia wydane i anulowane otwiera się przez „Wydane i anulowane”).
- Nowy test: `tests/produkcja_usuwanie_e2e.py`, `tests/analytics_forget_02642_harness.php`.
