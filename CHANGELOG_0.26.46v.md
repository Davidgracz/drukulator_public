# 0.26.46v – strony w edytorze Wizualek (wiele koszulek w jednej wysyłce)

- **Pasek stron nad edytorem**: Strona 1, Strona 2… Każda strona to osobna wizualizacja koszulki (własny kolor, przód i tył, własny nadruk). Wszystkie robisz w jednym edytorze i jednym „Zapisz”; do klienta idą jednym mailem i jedną odpowiedzią. Nie trzeba już zapisywać każdej wizualizacji osobno i dopiero potem doklejać ich do wysyłki.
- Przyciski: **+ Dodaj stronę** (pusta koszulka), **Powiel stronę** (kopia z nadrukiem, potem zmieniasz np. kolor), **◀ ▶** (kolejność), **Usuń stronę** (pyta, gdy strona ma nadruk). Każda strona ma nieobowiązkową **nazwę** (np. „Granatowe”), która jest też opisem obrazu w wysyłce.
- Limit: 8 stron (tyle obrazów mieści wysyłka); gdy w wysyłce są pliki dodane ręcznie, stron może być odpowiednio mniej, a edytor to pokazuje.
- Zapis: strona 1 jest obrazem głównym, strony 2, 3… obrazami dodatkowymi (nowa kolumna `page` w tabeli obrazów, baza 1.3 aktualizuje się sama; istniejące obrazy zostają jako dodane ręcznie). Strony stoją w zestawie przed plikami dodanymi ręcznie. Przy każdym zapisie strony są odrysowywane od nowa, więc zestaw zawsze odpowiada edytorowi.
- „Edytuj” i „Popraw (nowa wersja)” otwierają edytor ze wszystkimi stronami. Nowa wersja po uwagach klienta odziedzicza pliki ręczne, a strony rysuje od nowa. Gdy któraś strona nie zapisze się na serwerze, aplikacja zostaje w edytorze i kolejny „Zapisz” poprawia tę samą wizualizację.
- Opis edytora: jedna strona zapisuje się jak dawniej, kilka stron ze wspólną pulą grafik (ta sama grafika na trzech kolorach nie waży trzy razy). Stare wizualizacje otwierają się bez zmian.
- W szczegółach wizualizacji strony z edytora są oznaczone, a podpowiedź przy zestawie kieruje do edytora.
- Serwer: `extra_add` przyjmuje `page` (2–8; ponowny zapis tej samej strony zastępuje obraz), `save` przyjmuje `pages` (ile stron ma edytor; serwer usuwa wtedy dawne strony z edytora). Bez tych pól wszystko działa jak dotąd.
- Nowy test: `tests/wizualki_strony_e2e.py`. Atrapa WordPressa dostała `SHOW COLUMNS`; test aktualizacji bazy z wersji 1.0 oczekuje teraz wersji 1.3.
