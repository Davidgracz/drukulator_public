# 0.26.47v – Wizualki na telefonie

Poprawki obsługi i czytelności edytora oraz listy obrazów na telefonie (ekrany do 600 px); komputer wygląda i działa jak dotąd.

- **Przyklejony pasek stron i podgląd.** Przy przewijaniu kolorów i właściwości koszulka jest cały czas widoczna u góry ekranu.
- **Powiększony podgląd jednej strony koszulki** (ok. 250 px zamiast 150 px) z przełącznikiem „Przód / Tył” w rogu podglądu. Na komputerze zostają obie strony obok siebie.
- **Zakładki stron w jednym wierszu** z przewijaniem w bok (wybrana zakładka sama wjeżdża w widok), przyciski stron w jednym rzędzie z krótkimi podpisami (min. 40 px wysokości). Komunikat o limicie 8 stron nadal widać.
- **Pisanie z klawiaturą:** gdy piszesz w polu tekstowym, podgląd zmniejsza się, żeby go nie zasłaniała.
- **Pola 16 px**, dzięki czemu iPhone nie powiększa strony po dotknięciu pola; większe próbki kolorów.
- **Uchwyty rozmiaru i obrotu** zaznaczonej warstwy mają większy obszar dotyku i są wyraźniejsze na telefonie (palec nie musi trafiać w 6 px). Suwaki Rozmiar i Obrót zostają jako zapasowa metoda.
- **Lista obrazów zestawu:** miniatury nie nachodzą na podpisy na wąskich ekranach (błąd sprzed tej wersji).
- Pod spodem: kontener podglądu nie używa już atrybutu `data-side`, który przełącznik Przód/Tył w panelu traktował jako własny (kliknięcie w podgląd odznaczało warstwę); dodano test, że po kliknięciu i przeciągnięciu warstwa zostaje zaznaczona.
- Nowy test: `tests/wizualki_telefon_e2e.py` (emulowany telefon z dotykiem).
