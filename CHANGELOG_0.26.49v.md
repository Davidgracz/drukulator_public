# 0.26.49v – „Koszulki i odzież” w lewym menu

- Pozycja **Koszulki i odzież** jest teraz w lewym menu produktów, w grupie „Reklama i wielki format” (adres `koszulki-z-nadrukiem/`). Strona istniała od dawna i była na liście w stopce, ale w menu jej brakowało.
- Przy okazji działa skrót „Koszulki” na stronie startowej: wcześniej szukał pozycji w menu i nic nie robił.
- Test `tests/phone_calculators_02648_browser.py` sprawdza pozycję w menu, adres i skrót ze strony startowej; strona koszulek przechodzi też kontrolę telefonu (teksty min. 12 px, brak przewijania w bok). Etykieta zdjęć w galerii koszulek ma 12 px.
- Strona koszulek po angielsku: dopisane tłumaczenia (nagłówek, pola nadruku, podgląd produktu, rodzaje odzieży, składy, kroje, opisy). Wcześniej część tekstów wychodziła pomieszana z polskim, bo strona nie była w menu i nikt jej nie przeglądał w wersji EN. Sprawdza to test `tests/english_0265_browser.py`.
