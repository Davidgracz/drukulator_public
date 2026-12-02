# Druk24 Cennik (wtyczka WordPress)

> **Uwaga (2 grudnia 2026):** strony oferty mają już własny mechanizm podmiany cen — skrypt na stronie czyta `/drukulator/data/prices.json`
> i wpisuje cenę w każdy znacznik `<span data-price="ścieżka|w|prices.json">liczba</span>`. Do podpinania cen na stronach używaj właśnie jego
> (narzędzia w `../tools/`). Ta wtyczka jest **opcjonalna**: przydaje się tylko wtedy, gdy ceny mają być widoczne także bez JavaScriptu
> (skróty `[d24_cena]`, `[d24_cennik]`) albo gdy chcesz gotowe tabele.

Wstawia na podstrony oferty (`/oferta/…`) ceny **prosto z cennika Drukulatora** (`/drukulator/data/prices.json`).
Zmieniasz cenę w panelu cennika → po zapisie strony oferty pokazują nową cenę. Nie trzeba już poprawiać oferty ręcznie.

## Instalacja

1. **Zainstaluj wtyczkę:** panel WordPressa → *Wtyczki → Dodaj nową → Wyślij wtyczkę na serwer* → wybierz `druk24-cennik.zip` → *Zainstaluj* → *Włącz*.
2. **Podmień plik `save-prices.php`** w katalogu `drukulator/` na serwerze na nową wersję (dostajesz ją obok wtyczki, jest też w repozytorium). Zmiana to kilka linijek: po zapisie cennika
   Drukulator wysyła do wtyczki sygnał „cennik się zmienił”, a wtyczka czyści pamięć podręczną stron (WP Rocket, WP Super Cache, W3 Total Cache,
   WP Fastest Cache, SiteGround, LiteSpeed). Bez tego kroku ceny też się zmienią, ale dopiero po wyczyszczeniu cache ręcznie lub po jego wygaśnięciu.
3. Sprawdź w *Narzędzia → Cennik Druk24*, że wtyczka widzi plik cennika (pokazuje ścieżkę i datę ostatniej zmiany).

## Jak użyć

Są dwa sposoby. Podstawowy zachowuje wygląd strony dokładnie taki, jaki jest, i podmienia tylko same ceny.

### 1. Cena w tekście strony (skrót po stronie serwera)

W miejscu każdej liczby przed „zł” stoi skrót, który przy wyświetleniu strony czyta cenę z cennika:

```
A6 – 100 sztuk - [d24_cena k="ulotki|Cyfrowy|Standard|A6|100"]
```

Na stronie widać `A6 – 100 sztuk - 90 zł`, a po zmianie ceny w panelu cennika tekst sam pokaże nową wartość.
Klucz `k` to ścieżka w `prices.json` rozdzielona znakiem `|`; element listy wskazuje się przez `min_szt=1`.
Opcja `zl="nie"` daje samą liczbę, bez „ zł” (gdy w tekście strony po cenie stoi np. „zł brutto”).
Gdy ceny nie ma w cenniku, odwiedzający widzi „—”, a zalogowany redaktor czerwoną informację, której ceny brakuje.

W edytorze wizualnym zamiast cen widać same skróty — to normalne, nie trzeba ich ruszać.

### 2. Gotowe tabele (opcjonalnie, nowy wygląd)

Cała sekcja cen jako tabele zamiast zwykłego tekstu, np. `[d24_cennik strona="ulotki-i-plakaty"]`; pojedyncza tabela: `[d24_cennik tabela="rollup"]`,
kilka naraz: `[d24_cennik tabela="taxi,naklejki"]`.

| Opcja | Działanie |
|---|---|
| `h="2"` | poziom nagłówków tabel (domyślnie `3`); `h="0"` — bez nagłówków |
| `brutto="tak"` | dopisuje pod tabelami „Wszystkie podane ceny są cenami brutto.” (tylko gdy w cenniku włączone są ceny brutto) |

Strony: `ulotki-i-plakaty`, `wizytowkii-papier-firmowy`, `notesy-biuwary-bloczki`, `etykiety-wlepki-i-magnesy`, `koszulki-i-czapki-z-nadrukiem`,
`folie-i-banery`, `obrazy-na-plotnie`, `rollupy-i-x-banery`, `druk-cyfrowy-i-ksero`, `oprawa-prac-i-laminowanie`, `sluby-wesela-imprezy`, `inne`,
`restauracje-i-hotele` (strony jeszcze nie ma). Tabele mają własny prosty styl, który może się różnić od reszty serwisu.

Nazwy pojedynczych tabel (`tabela="…"`): `ulotki-cyfrowe`, `ulotki-skladane-cyfrowe`, `ulotki-offset`, `ulotki-skladane-offset`, `plakaty-cyfrowe`, `plakaty-offset`,
`plakaty-wielkoformatowe`, `wizytowki-cyfrowe`, `wizytowki-cyfrowe-folia`, `wizytowki-offset`, `papier-firmowy`, `notesy`, `biuwary`, `bloczki`, `naklejki`, `taxi`,
`odziez`, `banery`, `pcv`, `pianka`, `plotno`, `rollup`, `druk-cyfrowy`, `oprawa`, `laminowanie`, `zaproszenia`, `zaproszenia-skladane`, `plan-stolow`,
`dekoracja-sali`, `kalendarze`, `teczki`, `koperty`, `restauracje`.

## Czego wtyczka nie robi

- **Projektowanie graficzne** nie jest w Drukulatorze — ta strona zostaje ręczna.
- **Dekoracja stołów** (winietki, standy, etykiety) na stronie ślubnej też zostaje ręczna — nie ma jej w cenniku.
- Teksty opisowe i zdjęcia na stronach oferty zostają, jak są. Przy sposobie 1 (cena w tekście) wtyczka nie dodaje ani nie usuwa wierszy:
  nowy nakład dopisany w cenniku trzeba dopisać na stronie ręcznie (albo użyć gotowych tabel, sposób 2).
- Gotowe tabele (sposób 2) pokazują **to, co jest w Drukulatorze**. Rzeczy, których tam nie ma, znikną ze strony po podmianie, np. kalendarz na spirali A3/A4
  oraz ceny „z białymi kopertami” przy kalendarzach trójdzielnych na stronie `inne`. Jeśli mają zostać, dopisz je do cennika Drukulatora
  albo zostaw pod skrótem ręczny akapit.
- Zalecana kolejność: najpierw jedna strona, sprawdź ją na telefonie i komputerze, dopiero potem kolejne.

## Skąd wtyczka bierze ceny

1. `<katalog WordPressa>/drukulator/data/prices.json` (zwykle `ABSPATH . 'drukulator/data/prices.json'`),
2. `<katalog główny serwisu>/drukulator/data/prices.json`,
3. awaryjnie pobranie przez HTTP z `/drukulator/data/prices.json` (zapamiętane na 5 minut).

Inną ścieżkę ustawisz filtrem `d24_cennik_json_path` (dla programisty). Gdy cennika nie da się odczytać, strona pokazuje
link do Drukulatora, a zalogowany redaktor widzi czerwone ostrzeżenie z powodem (np. literówka w nazwie strony).

## Wyłączenie

Po wyłączeniu wtyczki skróty `[d24_cennik …]` pokażą się na stronach jako zwykły tekst. Dlatego stare tabele zachowaj (np. w wersji roboczej strony),
dopóki nowe nie sprawdzą się na żywo.

## Testy

`sh wtyczka-cennik/tests/run.sh` sprawdza na prawdziwym `data/prices.json`, że każda liczba w tabelach zgadza się z cennikiem i stoi we właściwym wierszu i kolumnie (wymaga `php` i `python3`).
