# Druk24 Cennik (wtyczka WordPress)

Wstawia na podstrony oferty (`/oferta/…`) tabele cen **prosto z cennika Drukulatora** (`/drukulator/data/prices.json`).
Zmieniasz cenę w panelu cennika → po zapisie strony oferty pokazują nową cenę. Nie trzeba już poprawiać oferty ręcznie.

## Instalacja

1. **Zainstaluj wtyczkę:** panel WordPressa → *Wtyczki → Dodaj nową → Wyślij wtyczkę na serwer* → wybierz `druk24-cennik.zip` → *Zainstaluj* → *Włącz*.
2. **Podmień plik `save-prices.php`** w katalogu `drukulator/` na serwerze na nową wersję (dostajesz ją obok wtyczki, jest też w repozytorium). Zmiana to kilka linijek: po zapisie cennika
   Drukulator wysyła do wtyczki sygnał „cennik się zmienił”, a wtyczka czyści pamięć podręczną stron (WP Rocket, WP Super Cache, W3 Total Cache,
   WP Fastest Cache, SiteGround, LiteSpeed). Bez tego kroku ceny też się zmienią, ale dopiero po wyczyszczeniu cache ręcznie lub po jego wygaśnięciu.
3. Sprawdź w *Narzędzia → Cennik Druk24*, że wtyczka widzi plik cennika (pokazuje ścieżkę i datę ostatniej zmiany) i zobacz listę skrótów.

## Jak użyć

Na podstronie oferty usuń starą, ręcznie wpisaną tabelę z cenami (sekcja „Cennik wydruków”) i w jej miejsce wstaw blok **Skrót** (Shortcode):

```
[d24_cennik strona="ulotki-i-plakaty"]
```

Pojedynczą tabelę wstawisz tak: `[d24_cennik tabela="rollup"]`, kilka naraz: `[d24_cennik tabela="taxi,naklejki"]`.

Opcje:

| Opcja | Działanie |
|---|---|
| `h="2"` | poziom nagłówków tabel (domyślnie `3`, jak „ULOTKI” na dzisiejszych stronach); `h="0"` — bez nagłówków |
| `brutto="tak"` | dopisuje pod tabelami „Wszystkie podane ceny są cenami brutto.” (tylko gdy w cenniku włączone są ceny brutto) |

## Który skrót na którą stronę

| Strona oferty | Skrót |
|---|---|
| `/oferta/ulotki-i-plakaty/` | `[d24_cennik strona="ulotki-i-plakaty"]` |
| `/oferta/wizytowkii-papier-firmowy/` | `[d24_cennik strona="wizytowkii-papier-firmowy"]` |
| `/oferta/notesy-biuwary-bloczki/` | `[d24_cennik strona="notesy-biuwary-bloczki"]` |
| `/oferta/etykiety-wlepki-i-magnesy/` | `[d24_cennik strona="etykiety-wlepki-i-magnesy"]` |
| `/oferta/koszulki-i-czapki-z-nadrukiem/` | `[d24_cennik strona="koszulki-i-czapki-z-nadrukiem"]` |
| `/oferta/folie-i-banery/` | `[d24_cennik strona="folie-i-banery"]` |
| `/oferta/obrazy-na-plotnie/` | `[d24_cennik strona="obrazy-na-plotnie"]` |
| `/oferta/rollupy-i-x-banery/` | `[d24_cennik strona="rollupy-i-x-banery"]` |
| `/oferta/druk-cyfrowy-i-ksero/` | `[d24_cennik strona="druk-cyfrowy-i-ksero"]` |
| `/oferta/oprawa-prac-i-laminowanie/` | `[d24_cennik strona="oprawa-prac-i-laminowanie"]` |
| `/oferta/sluby-wesela-imprezy/` | `[d24_cennik strona="sluby-wesela-imprezy"]` |
| `/oferta/inne/` | `[d24_cennik strona="inne"]` |
| (jeszcze nie ma strony) restauracje i hotele | `[d24_cennik strona="restauracje-i-hotele"]` |

Nazwy pojedynczych tabel (`tabela="…"`): `ulotki-cyfrowe`, `ulotki-skladane-cyfrowe`, `ulotki-offset`, `ulotki-skladane-offset`, `plakaty-cyfrowe`, `plakaty-offset`,
`plakaty-wielkoformatowe`, `wizytowki-cyfrowe`, `wizytowki-cyfrowe-folia`, `wizytowki-offset`, `papier-firmowy`, `notesy`, `biuwary`, `bloczki`, `naklejki`, `taxi`,
`odziez`, `banery`, `pcv`, `pianka`, `plotno`, `rollup`, `druk-cyfrowy`, `oprawa`, `laminowanie`, `zaproszenia`, `zaproszenia-skladane`, `plan-stolow`,
`dekoracja-sali`, `kalendarze`, `teczki`, `koperty`, `restauracje`.

## Czego wtyczka nie robi

- **Projektowanie graficzne** nie jest w Drukulatorze — ta strona zostaje ręczna.
- **Dekoracja stołów** (winietki, standy, etykiety) na stronie ślubnej też zostaje ręczna — nie ma jej w cenniku.
- Teksty opisowe i zdjęcia na stronach oferty zostają, jak są; wtyczka podmienia tylko tabele cen.
- Wtyczka pokazuje **to, co jest w Drukulatorze**. Rzeczy, których tam nie ma, znikną ze strony po podmianie, np. kalendarz na spirali A3/A4
  oraz ceny „z białymi kopertami” przy kalendarzach trójdzielnych na stronie `inne`. Jeśli mają zostać, dopisz je do cennika Drukulatora
  albo zostaw pod skrótem ręczny akapit.
- Zalecana kolejność: wstaw skrót na jednej stronie (np. `rollupy-i-x-banery`, ceny już się tam zgadzają), porównaj ze starą tabelą i dopiero potem podmieniaj kolejne.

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
