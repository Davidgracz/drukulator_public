# 0.26.37v – sklep „Druk24 online” pod adresem druk24.szczecin.pl/online/

- Nowe logo tekstowe „Druk24 online” (czcionka Archivo jak w panelu zleceń).
- Górne menu: Start, Oferta, Status zlecenia (telefon i e-mail), O nas, Kontakt.
- Oferta (od A do Z), O nas i Kontakt (godziny, dane, mapa) otwierają się wewnątrz sklepu, bez utraty koszyka.
  Tekst „O nas” jest tymczasowy (ze strony głównej), do podmiany.
- Usunięte: blok „Cennik online” z drukarką i „Start” w lewym menu oraz „Start” nad nazwą produktu.
- Linki do kalkulatorów są względne, PHP nie zależy od nazwy folderu; canonical i sitemap wskazują `/online/`.
- W widocznych tekstach i mailach „Drukulator” zastąpiony przez „Druk24 online” (temat maila: `[Druk24 online] Nowe zamówienie …`).
  Bez zmian wewnętrzne nazwy: tabele i opcje w bazie, pamięć przeglądarki, folder `drukulator-pliki-zlecen`.
- Na telefonie górne menu nie zamyka się już samo zaraz po otwarciu kalkulatora.

Wdrożenie: patrz `WDROZENIE_ONLINE.md`.
