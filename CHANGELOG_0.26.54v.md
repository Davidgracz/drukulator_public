# Druk24 online 0.26.54

## Koszyk: prostszy krok „Plik do druku”
- Usunięty niebieski baner „Bezpłatnie sprawdzimy Twój plik przed drukiem…” z kroku 2. Zostają krótkie wzmianki: podpowiedź w podsumowaniu koszyka, zdanie we wstępie i podpis przy wyborze.
- Wybory nazywają się teraz **„Dodaj plik teraz”** i **„Zamów teraz, pliki doślesz później”**.
- Po wybraniu „Zamów teraz, pliki doślesz później” znika pole na załączniki i **nie pojawia się** ramka „Jak dosłać plik?” — w koszyku jest czysto. Instrukcja (odpowiedz na e-mail z potwierdzeniem i podaj numer zgłoszenia) jest w e-mailu do klienta i w karcie po wysłaniu zamówienia. Pozostaje tylko mała uwaga, gdy klient dodał już pliki, a potem wybrał „doślesz później” (te pliki nie pojadą z zamówieniem).
- Po wysłaniu zamówienia znika wybór pliku i dodawanie załączników.

## Strona główna: banery promocyjne zamiast „To naprawdę proste”
- Po prawej stronie pierwszej strony kalkulatora są teraz dwa banery jeden pod drugim:
  1. **Online zawsze taniej** — 10% rabatu na wszystko — tylko z kodem **DRUK10**,
  2. **W tym tygodniu** — 20% rabatu na wizytówki — tylko z kodem **WIZYT20**.
- Przy każdym kodzie jest przycisk **„Kopiuj kod”**: najechanie podświetla kod, jedno kliknięcie (albo Enter) kopiuje go do schowka i pokazuje „✓ Skopiowano”. Działa też na telefonie; gdy przeglądarka blokuje schowek, kopiowanie idzie drogą awaryjną.
- Gwiazdka przy „Tylko z kodem*” i przypis pod banerami: „* Promocje nie łączą się ze sobą — w koszyku działa jeden kod rabatowy.”
- Układ: na komputerze banery stoją w prawej kolumnie obok bloku powitalnego; na tablecie pod blokiem powitalnym, obok siebie; na telefonie (gdzie blok powitalny jest schowany) są widoczne jeden pod drugim, na całą szerokość. Jasny i ciemny motyw, teksty po angielsku (EN).
- Zniknęły: lista „To naprawdę proste” (3 kroki) i ramka „Wymaga potwierdzenia drukarni…” z bloku powitalnego (informacja „to nie jest zakup” zostaje w koszyku).

### Jak zmieniać baner co tydzień
Treść banerów jest w pliku `data/home-promos.json` na serwerze (folder `data/` obok `prices.json`). Zmieniasz tylko drugi wpis (`"id": "week"`):

```json
{ "id": "week", "kicker": "W tym tygodniu", "offer": "20% rabatu", "scope": "na wizytówki", "code": "WIZYT20" }
```

- `kicker` — mała etykieta nad liczbą, `offer` — „liczba% rabatu” (pierwsze słowo wyświetla się dużo większe), `scope` — czego dotyczy, `code` — kod (duże litery, cyfry, myślnik).
- Opcjonalnie `"from"` i `"until"` (RRRR-MM-DD) włączają i wyłączają baner same, np. `"until": "2026-12-27"`.
- `"banners": []` chowa wszystkie banery; brak pliku lub lista `banners` = banery domyślne (DRUK10 i WIZYT20).
- **Kod musi istnieć w panelu pracowniczym** (Kody rabatowe). **WIZYT20 trzeba tam założyć:** 20%, zakres „Tylko wybrane produkty” → wizytówki. Baner sam niczego nie tworzy — tylko pokazuje i kopiuje kod.
- Plik jest wczytywany bez pamięci podręcznej, więc zmiana jest widoczna od razu po wgraniu.

## Testy
- Nowy: `tests/home_promos_02654_browser.py` (50 sprawdzeń: dwa banery jeden pod drugim, treści, gwiazdka, kopiowanie myszą i klawiaturą, kopiowanie awaryjne, konfiguracja z pliku — podmiana, `from`/`until`, pusta lista, zabezpieczenie przed wstrzyknięciem HTML, tablet, telefon, EN, tryb ciemny).
- Zmieniony: `tests/order_file_choice_02653_browser.py` (nowe etykiety, brak niebieskiego baneru i ramki „Jak dosłać plik?”, znikanie załączników po wysłaniu).
