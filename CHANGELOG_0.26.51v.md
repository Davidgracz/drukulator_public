# Druk24 online 0.26.51

## Panel produkcji: teczki
- Zlecenia można łączyć w **teczki** (foldery): nazwana grupa np. jednego klienta. Zlecenia zostają osobne, każde ma własny numer, termin, osobę i etap; teczka trzyma je razem na tablicy.
- Pod osią czasu pasek „Teczki”: chip każdej teczki z liczbą zleceń i przycisk „+ Połącz zlecenia w teczkę” (tryb zaznaczania z paskiem na dole). Klik w chip albo znacznik na kafelku pokazuje tylko zlecenia tej teczki.
- Pasek otwartej teczki: zmiana nazwy, przesunięcie całej teczki na wybrany etap jednym kliknięciem, rozwiązanie teczki (z potwierdzeniem, zlecenia zostają).
- Karta zlecenia ma sekcję „Teczka”: pokaż, wyjmij, dodaj do istniejącej, załóż nową.
- Uprawnienia jak przy przesuwaniu kart; osoba tylko z podglądem widzi teczki, ale ich nie zmienia. Dodanie i wyjęcie są w historii zlecenia i dają się cofnąć. Szukajka i archiwum znajdują zlecenia po nazwie teczki.
- Baza: kolumna `folder_id` i tabela `drukulator_job_folders` dopisują się same przy pierwszym wejściu do panelu (dbDelta). Cennik i hasło pracownicze bez zmian.

## Testy
- Nowy `tests/produkcja_teczki_e2e.py` (76 sprawdzeń): API (uprawnienia, walidacja, duplikaty nazw, historia i cofanie, przesuwanie z pomijaniem cudzych, archiwum, rozwiązywanie) i interfejs na komputerze i telefonie.
