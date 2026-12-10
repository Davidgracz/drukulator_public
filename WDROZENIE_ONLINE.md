# Przejście z /drukulator/ na /online/ (az.pl)

1. W menedżerze plików wejdź do `/public_html/druk24.szczecin.pl/` i wgraj tam folder `online` (obok `drukulator`, `wp-content`).
2. Otwórz https://druk24.szczecin.pl/online/ i wyślij próbne zamówienie. Zaloguj się do panelu (trzeba zalogować się od nowa).
3. Gdy wszystko działa: zmień nazwę starego folderu `drukulator` na `drukulator-kopia`, utwórz pusty folder `drukulator`
   i wgraj do niego oba pliki z folderu `przekierowanie-drukulator` (`.htaccess` i plik weryfikacji Google).
   Stare linki, także te wysłane klientom w mailach, zaczną prowadzić do `/online/`.
   Po kilku dniach, gdy wszystko działa, usuń `drukulator-kopia`, bo da się ją otworzyć z internetu.
4. Cennik w paczce pochodzi z Twojego ZIP-a z 8.12. Jeśli od tego czasu zmieniałeś ceny lub hasła wyszukiwarki,
   skopiuj folder `data` ze starego folderu do `online`. Do przełączenia (punkt 3) nie zmieniaj cennika.
5. WordPress: w menu i na stronach zmień linki „Zamów online” z `/drukulator/` na `/online/` (do czasu zmiany działa przekierowanie).
6. Jeśli w az.pl jest zadanie cron wskazujące na `drukulator/monitor-cron.php`, ustaw je na `online/monitor-cron.php`.
7. Jeśli w poczcie jest filtr po temacie `[Drukulator]`, zmień go na `[Druk24 online]`.
8. Domena drukulator.pl (opcjonalnie): w az.pl ustaw „przekierowanie 301 na zewnętrzną domenę” na
   `https://druk24.szczecin.pl/online/` i włącz dla niej certyfikat SSL.
9. Google Search Console: zgłoś mapę `https://druk24.szczecin.pl/online/sitemap.xml`.
