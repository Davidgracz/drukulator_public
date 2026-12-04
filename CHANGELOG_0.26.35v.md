# Drukulator 0.26.35v — kody rabatowe na wybrane produkty

## Kody rabatowe

1. W panelu pracowniczym, w formularzu kodu, jest nowe pole **Produkty objęte kodem**: „Wszystkie produkty” (jak dotąd)
   albo „Tylko wybrane produkty” z listą kategorii takich jak w menu kalkulatora (Wizytówki 24h, Ulotki 24h, Plakaty 24h …,
   pogrupowane jak w menu), z przyciskami „Zaznacz wszystkie” i „Wyczyść”. Karta kodu na liście pokazuje, czego dotyczy.
2. Kod na wybrane produkty liczy zniżkę **tylko od pozycji z zaznaczonych kategorii**. Kod kwotowy nie przekroczy wartości
   tych pozycji. „Min. wartość produktów” też liczy się tylko od nich.
3. Klient w koszyku widzi, czego dotyczy kod i od jakiej kwoty liczy się zniżka („Zniżka liczy się od 200,00 zł (koszyk: 300,00 zł)”).
   Jeśli w koszyku nie ma pasującego produktu albo wartość jest poniżej minimum, dostaje podpowiedź zamiast zniżki.
   Zapamiętany kod nie jest usuwany tylko dlatego, że koszyk chwilowo nie pasuje.
4. Serwer sprawdza zakres od nowa przy wysyłce zamówienia (kategoria każdej pozycji idzie w `meta.page`), więc zniżki nie da się
   wymusić w przeglądarce. W mailu do drukarni, przy kodzie na wybrane produkty, jest dopisek „KOD OBOWIĄZUJE TYLKO NA: …”.
5. Zaznaczenie wszystkich kategorii zapisuje się jako „wszystkie produkty”, więc nowa kategoria w menu też jest objęta takim kodem.
   Gdyby kategoria zniknęła albo zmieniła nazwę, kod ograniczony do niej przestaje działać (nie zamienia się po cichu w kod na wszystko).

## Dla wdrażającego

- Baza kodów dostaje kolumnę `products` (wersja bazy 1.1) przy pierwszym użyciu; istniejące kody zostają „na wszystkie produkty”.
- Pozycje dodane do koszyka przed tą wersją nie mają kategorii: kod na wybrane produkty ich nie obejmie (kody na wszystko działają jak dotąd).
- Lista kategorii jest w `promo-lib.php` (`d24_promo_product_groups`); `tests/promo_0260.py` pilnuje, żeby zgadzała się z menu w `js/app.js`.
- Testy: `tests/promo_0260.py`, `tests/promo_products_02635_browser.py` (koszyk), `tests/promo_products_staff_02635_browser.py` (panel).
  W testach przeglądarkowych koszyka pole wyszukiwania na stronie głównej jest na telefonie ukryte, więc czekają teraz tylko na jego obecność.

## Pliki

`promo-lib.php`, `promo-validate.php`, `send-order.php`, `staff-api.php`, `staff-panel.php`, `js/app.js`, `js/i18n.js`,
`index.html` i wygenerowane podstrony (tylko numer wersji). Ceny i reszta logiki bez zmian.
