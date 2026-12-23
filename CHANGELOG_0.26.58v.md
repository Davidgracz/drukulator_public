# Druk24 online 0.26.58

## Panel: analityka telefonów i komputerów osobno
- Nowa zakładka **„Telefon i komputer”** w Analityce (obok Przeglądu, Lejka, Produktów, Ruchu i Dni). Lejek główny w zakładce „Lejek” zostaje bez zmian.
- Tabela **ścieżki klienta wg urządzenia** (telefon, komputer, tablet): sesje, cena po konfiguracji, wycena, koszyk, formularz, przyjęte zapytania i kliknięcia w kontakt; przy każdym etapie udział sesji danego urządzenia. Pod tabelą: zmiana liczby sesji względem poprzedniego okresu, zapytania na 100 sesji i kontakt na 100 sesji.
- **Najważniejsze różnice** liczone automatycznie (udział telefonów i komputerów, kto częściej dzwoni lub pisze, kto częściej wysyła zapytanie z formularza). Przy mniej niż 50 sesjach panel zaznacza, że wnioski są orientacyjne.
- **Kontakt: telefon i e-mail**: liczba kliknięć w numer telefonu i adres e-mail osobno dla telefonów, komputerów i tabletów.
- **Wejścia wg godziny** osobno dla telefonu i komputera, **kategorie** (oglądane i dodane do koszyka) osobno dla każdego urządzenia, **wyszukiwania w sklepie** wg urządzenia oraz **sesje dzień po dniu** z paskiem udziału telefonów.
- Eksport „CSV (szczegóły)” zawiera nowe sekcje: sesje z kontaktem, kliknięcia w telefon i e-mail, godziny, kategorie oglądane i w koszyku wg urządzenia.

## Sklep: liczenie kliknięć w telefon i e-mail
- Kliknięcie w dowolny numer telefonu (`tel:`) lub adres e-mail (`mailto:`) w sklepie wysyła do analityki zdarzenie `contact_click`. Zapisujemy **tylko rodzaj kliknięcia i klasę urządzenia**, nigdy sam numer ani adres. Sesja z kontaktem liczy się raz (nowa kolumna `contact_seen` w tabeli sesji, baza 2.3 → 2.4 aktualizuje się sama przy pierwszym wejściu do panelu).
- Serwer zapisuje dodatkowo liczniki wg urządzenia (godziny wejść, kategorie, cena po konfiguracji, koszyk, wyszukiwania); stare liczniki i raporty działają jak dotąd.

## Co jest od kiedy
- Sesje i lejek wg urządzenia są zbierane od 0.26.9, więc w tabeli i w „Sesjach dzień po dniu” są dane za cały okres.
- Godziny, kategorie, wyszukiwania i kliknięcia w kontakt wg urządzenia zbieramy dopiero od tej wersji; panel pisze, od kiedy są pierwsze dane.
- Kliknięcie w telefon lub e-mail nie znaczy, że rozmowa albo wiadomość doszła do skutku; to wskaźnik zamiaru kontaktu.

## Testy
- Nowe: `tests/analytics_device_02658.py` (+ `…_harness.php`: liczniki wg urządzenia, kontakt, godziny, kategorie, poprzedni okres, odporność na błędne wartości, aktualizacja bazy 2.3 → 2.4), `tests/staff_analytics_02658_browser.py` (zakładka w panelu na 1300 i 390 px, pusty okres, starszy serwer bez `device_view`, eksport CSV), `tests/contact_click_02658_browser.py` (zdarzenie `contact_click` bez numeru i adresu).
- Zmienione: testy analityki 0.25.5 i 0.26.9 oczekują bazy 2.4 i nowej zakładki.
