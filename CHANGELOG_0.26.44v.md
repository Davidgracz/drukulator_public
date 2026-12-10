# 0.26.44v – „Nowe zlecenie” w okienku na środku ekranu

- **Nowe zlecenie** otwiera się jako okienko na środku ekranu (na telefonie na cały ekran), a nie jako panel z boku. Tło za okienkiem jest przyciemnione, a kliknięcie w tło albo Esc zamyka je tak jak wcześniej (z pytaniem o odrzucenie, jeśli coś wpisano).
- Nowy układ formularza: po lewej **Klient** (imię i nazwisko lub firma, telefon, e-mail, uwagi) oraz **Termin i odbiór** (termin z przyciskami „Za 2 godz.” i „Jutro”, odbiór, „Pilne”), po prawej **Co robimy** (wybór z cennika, wczytanie z koszyka, pozycje) oraz **Pliki i notatka**. Pole „Imię i nazwisko lub firma” jest od razu aktywne.
- Na dole okienka zawsze widać **Razem do zapłaty** i duży przycisk **Dodaj zlecenie** (oraz „Anuluj”), także przy długim formularzu, który przewija się w środku okienka.
- Numer zlecenia jest małym polem w nagłówku okienka (nadaje się sam). Nazwa zlecenia, „Skąd przyszło” i „Kto robi” są w zwijanym „Więcej opcji”.
- **Import zleceń** też otwiera się okienkiem na środku. Karta istniejącego zlecenia, archiwum i ustawienia zostają panelem z boku.
- Nic w zapisie zleceń się nie zmieniło: te same pola, ta sama walidacja, te same przyciski terminu.
- Nowy test: `tests/produkcja_nowe_okno_e2e.py`. W `tests/produkcja_cover_e2e.py` test czeka na przerysowanie karty (wcześniej rzadko zdarzał się fałszywy błąd).
