# Druk24 online 0.26.56

## Wizualki: maile do klientów z koszulki@druk24.szczecin.pl
- Mail z wizualizacją do akceptacji wychodzi teraz z adresu **koszulki@druk24.szczecin.pl** (pola „Od” i „Odpowiedz do”). Klienci odpowiadali na maila zamiast klikać „Wszystko OK” / „Mam uwagi”, więc ich odpowiedzi trafią od razu do skrzynki koszulek, a nie do biura.
- Adres nadawcy bierze funkcja `d24_proofs_sender_email()` w `wizualki-lib.php`. Domyślnie `koszulki@druk24.szczecin.pl`; można go zmienić stałą `D24_PROOFS_FROM_EMAIL` w `wp-config.php`. Pusta stała albo niepoprawny adres przywraca adres biura (`DRUKULATOR_CONTACT_EMAIL`).
- Bez zmian: ukryta kopia (Bcc) na koszulki@, mail z odpowiedzią klienta do biura (nadal z adresu biura, z „Odpowiedz do” ustawionym na klienta), maile o zamówieniach i statusach (nadal z adresu biura).
- Notka pod przyciskiem „Wyślij do klienta” w aplikacji Wizualki i `WIZUALKI.md` mają nową treść.
- Do wdrożenia po stronie poczty: skrzynka koszulki@druk24.szczecin.pl musi istnieć w az.pl, a serwer musi mieć prawo wysyłać jako ta skrzynka (SPF/DKIM tej samej domeny), inaczej część maili może trafiać do spamu.

## Testy
- Nowy: `tests/wizualki_sender_02656.py` (domyślny nadawca, zmiana stałą, pusta stała, niepoprawny adres).
- Rozszerzone: `tests/wizualki_e2e.py` i `tests/wizualki_zestaw_e2e.py` sprawdzają nagłówki „From” i „Reply-To” maila z wizualizacją (pojedynczej i zestawu).
