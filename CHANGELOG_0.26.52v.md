# Druk24 online 0.26.52

## Statystyki: sesje przechowywane 90 dni
- Sesje analityki (losowy token, na serwerze tylko jego skrót) są trzymane **90 dni zamiast 45**. Dzięki temu „Koszyki porzucone” oraz lejki wg urządzenia, źródła ruchu i języka obejmują pełny okres 90 dni, a nie tylko ostatnie 45.
- Panel pokazuje czas przechowywania z raportu (`session_retention_days`), więc napis „obejmuje ostatnie 45 dni” znika; opis „Sesja” w słowniczku mówi „do 90 dni”.
- Liczniki dzienne (180 dni) bez zmian. Nadal wyłącznie dane zbiorcze: brak adresów IP, imion, e-maili i telefonów.
- Sesje starsze niż 45 dni, które serwer już usunął, nie wrócą. Pełne 90 dni uzbiera się więc stopniowo, w ciągu 90 dni od wgrania tej wersji.

## Testy
- `tests/analytics_v2_0269_harness.php`: okno 90 dni dla okresu 90 dni, czas przechowywania w raporcie, czyszczenie (sesje 60 i 89 dni zostają, 100-dniowa znika).
