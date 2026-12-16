# Druk24 online 0.26.53

## Koszyk: plik teraz albo później, bezpłatna weryfikacja przed drukiem
- Krok 2 formularza zamówienia nazywa się teraz „Plik do druku” i mówi wprost, że **pliku nie trzeba dodawać, żeby złożyć zamówienie**.
- Wyraźna ramka „Bezpłatnie sprawdzimy Twój plik przed drukiem” (format, rozdzielczość, spady; damy znać, jeśli coś wymaga poprawki, zanim zaczniemy drukować). Ta sama informacja jest w podsumowaniu koszyka, we wstępie do ostatniego kroku i w komunikacie po wysłaniu.
- Dwa wybory: **„Dodam plik teraz”** (pole na pliki jak dotąd) oraz **„Zamów teraz, plik doślę później”** (zamiast pola na pliki instrukcja: odpowiedz na e-mail z potwierdzeniem, dołączając plik, albo wyślij go na adres biura; produkcja ruszy po otrzymaniu pliku).
- Wybór „później” oznacza zamówienie bez plików; pliki dodane wcześniej nie jadą (jest o tym ostrzeżenie). Wybór „teraz” bez dodanego pliku przełącza się przy wysyłce na „doślę później”. Plik dodany z generatora ustawia „dodam plik teraz”. Wybór jest zapamiętywany w przeglądarce.
- Teksty po angielsku (EN).

## E-maile
- Mail do klienta, gdy nie było pliku: ramka „Plik do druku możesz dosłać później” zaraz pod statusem zamówienia (odpowiedz na tę wiadomość, podaj numer zgłoszenia, sprawdzimy bezpłatnie). Gdy pliki są: zdanie o bezpłatnym sprawdzeniu pod listą plików.
- Mail do drukarni: na górze „BRAK PLIKU: klient dośle plik później…” albo „PLIKI: N w załączniku…”; w temacie dopisek „(plik później)”, gdy brak pliku. Ta sama informacja trafia do uwag zlecenia.

## Panel produkcji
- Znacznik **„Czeka na plik”** na kartach zleceń z „plik doślę później”; znika po dodaniu plików lub ścieżki do pliku, po wydaniu i anulowaniu.

## Testy
- Nowe: `tests/order_file_choice_02653_browser.py` (39 sprawdzeń: treści, przełączanie, zapamiętanie, to, co jedzie na serwer, EN, telefon i tryb ciemny), `tests/produkcja_plik_pozniej_e2e.py` (znacznik na tablicy). Rozszerzony `tests/order_mail_02612.py` (oba maile, notatka zlecenia). Zmieniona etykieta kroku 2 w `tests/home_checkout_02316_browser.py`.
