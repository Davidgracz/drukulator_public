# Domena druk24.online → Druk24 online

Cel: kto wpisze `druk24.online` (albo `www.druk24.online`), ma trafić na `https://druk24.szczecin.pl/online/`.
Przekierowanie ma być **stałe (301)**, żeby Google przenosiło wartość adresu na właściwą stronę, a nie indeksowało dwóch.

## Sposób 1 (najprostszy): panel az.pl
1. Panel az.pl → domeny → `druk24.online` → przekierowanie (nazwy pozycji w panelu mogą się nieco różnić).
2. Adres docelowy: `https://druk24.szczecin.pl/online/`, typ: **301 (stałe)**.
3. Zrób to samo dla `www.druk24.online`, jeśli panel traktuje je osobno.
4. Włącz dla domeny certyfikat SSL (Let's Encrypt w az.pl). Bez niego `https://druk24.online` pokaże przeglądarce ostrzeżenie, zanim przekierowanie zdąży zadziałać.

## Sposób 2: plik .htaccess w katalogu domeny
Jeśli domena ma w az.pl własny katalog (np. `/public_html/druk24.online`), wgraj tam plik `.htaccess`:

```apache
RewriteEngine On
RewriteCond %{HTTP_HOST} ^(www\.)?druk24\.online$ [NC]
RewriteRule ^ https://druk24.szczecin.pl/online/ [R=301,L]
```

Jeśli domena jest podpięta do katalogu `druk24.szczecin.pl` (ten sam katalog co WordPress), ta sama reguła ma trafić do głównego `.htaccess` WordPressa, **nad** blokiem `# BEGIN WordPress`.

## Sprawdzenie
- `https://druk24.online` i `https://www.druk24.online` kończą na `https://druk24.szczecin.pl/online/`,
- w narzędziach deweloperskich (zakładka Sieć) pierwsza odpowiedź ma kod **301**, a nie 302.
