#!/usr/bin/env python3
"""Buduje podstrony produktów i generatorów Drukulatora (dla wyszukiwarek).

Uruchomienie z folderu drukulator:   python3 tools/build_seo_pages.py

Z index.html i list PAGES oraz TOOLS poniżej powstają:
  <adres>/index.html  – podstrona każdego produktu i generatora (własny tytuł, opis i tekst),
  js/seo-routes.js    – adresy i tytuły używane przez aplikację,
  sitemap.xml         – mapa strony dla Google,
  lista „Kalkulatory online” w stopce index.html (między znacznikami).

Po każdej zmianie index.html (np. nowy numer wersji) trzeba uruchomić skrypt ponownie.
Teksty NIE aktualizują się z cennika – gdy zmienią się formaty, nakłady albo terminy,
popraw je tutaj. Cen w tekstach celowo nie ma.

Tego folderu (tools/) nie trzeba wgrywać na serwer.
"""
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://druk24.szczecin.pl/drukulator/"
APP_PATH = "/drukulator/"
LASTMOD = "2026-12-07"

ORDER_NOTE = "Dodaj produkt do koszyka i wyślij zamówienie z tej samej strony – ostateczną cenę i termin potwierdzi drukarnia."

# Kolejność = kolejność listy w stopce i w sitemap.xml.
PAGES = [
    {
        "page": "Wizytówki 24h",
        "slug": "wizytowki",
        "title": "Wizytówki Szczecin – kalkulator cen i zamówienie online | Druk24",
        "description": "Wizytówki 90×50 i 85×55 mm, druk cyfrowy lub offsetowy. Cena online. Odbiór w Szczecinie, al. Wojska Polskiego 39a, lub dowóz gratis od 300 zł.",
        "h1": "Wizytówki w Szczecinie – cena i zamówienie online",
        "lead": "Wybierz format, rodzaj druku, wykończenie i nakład – cenę brutto zobaczysz od razu. Dodaj wizytówki do koszyka i wyślij zamówienie z tej samej strony; ostateczną cenę i termin potwierdzi drukarnia.",
        "sections": [
            ("Formaty i druk wizytówek", [
                "Formaty: 90 × 50 mm oraz 85 × 55 mm.",
                "Druk cyfrowy: od 50 do 500 sztuk, jedno- lub dwustronnie, standard albo folia soft touch lub błysk. Orientacyjnie 24–48 h.",
                "Druk offsetowy: od 250 do 2500 sztuk, dwustronnie; także folia, złocenie lub srebrzenie i lakier UV 3D. Dostępne nakłady zależą od wykończenia. Orientacyjnie 3–5 dni roboczych.",
            ]),
            ("Projekt wizytówki", "Wizytówkę możesz zaprojektować w generatorze na tej stronie albo dołączyć do zamówienia własny plik."),
        ],
        "offer": ("/oferta/wizytowkii-papier-firmowy/", "Wizytówki i papier firmowy – zobacz ofertę"),
        "related": ["tool:wizytowka", "Ulotki 24h", "Koperty, teczki i papier firmowy"],
    },
    {
        "page": "Ulotki 24h",
        "slug": "ulotki",
        "title": "Ulotki Szczecin – cena online i zamówienie | Druk24",
        "description": "Ulotki płaskie i składane, 130 g, od 100 sztuk, druk cyfrowy lub offset. Cena online. Odbiór w centrum Szczecina lub dowóz gratis od 300 zł.",
        "h1": "Ulotki w Szczecinie – cena i zamówienie online",
        "lead": "Ulotki drukujemy dwustronnie w kolorze na papierze 130 g. Wybierz rodzaj druku, format i nakład, a kalkulator od razu pokaże cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Ulotki z druku cyfrowego", [
                "Płaskie A6, A5 i DL: 100, 200, 500 lub 1000 sztuk.",
                "Składane (A5 do A6, A4 do A5, A4 do DL): 100, 200 lub 500 sztuk.",
                "Orientacyjnie 24–48 h.",
            ]),
            ("Ulotki offsetowe", [
                "Płaskie A7, A6, A5 i DL: 500, 1000, 2500 lub 5000 sztuk.",
                "Składane (A5 do A6, A4 do A5, A4 do DL): 500, 1000 lub 2500 sztuk.",
                "Orientacyjnie 3–5 dni roboczych.",
            ]),
            ("Plik do druku", "Gotowy projekt ulotki dołączysz do formularza zamówienia."),
        ],
        "offer": ("/oferta/ulotki-i-plakaty/", "Ulotki i plakaty – zobacz ofertę"),
        "related": ["Plakaty 24h", "Wizytówki 24h", "Druk cyfrowy i ksero 24h"],
    },
    {
        "page": "Plakaty 24h",
        "slug": "plakaty",
        "title": "Druk plakatów Szczecin – cena online | Druk24",
        "description": "Plakaty od A4 do B0: cyfrowe, offsetowe i wielkoformatowe od 1 sztuki. Cena online. Odbiór w centrum Szczecina lub dowóz gratis od 300 zł.",
        "h1": "Druk plakatów w Szczecinie – cena online",
        "lead": "Od pojedynczej sztuki w dużym formacie po nakłady offsetowe. Wybierz rodzaj druku, format i liczbę sztuk – cena brutto pojawia się od razu. " + ORDER_NOTE,
        "sections": [
            ("Plakaty cyfrowe 24h", [
                "Formaty A4 i A3: 5, 10, 20 lub 50 sztuk.",
                "Papier 170 g, jednostronnie w kolorze.",
            ]),
            ("Plakaty wielkoformatowe 24h", [
                "Formaty A2, A1, A0, B2, B1 i B0 na papierze satynowym 135 g, już od 1 sztuki.",
                "Można wpisać własny rozmiar – liczony jest jak najmniejszy format standardowy, w którym się mieści.",
            ]),
            ("Plakaty offsetowe", [
                "A3: 100, 250 lub 500 sztuk; A2, A1, B2 i B1: 50, 100 lub 250 sztuk.",
                "Papier 170 g, jednostronnie w kolorze. Orientacyjnie 3–5 dni roboczych.",
            ]),
        ],
        "offer": ("/oferta/ulotki-i-plakaty/", "Ulotki i plakaty – zobacz ofertę"),
        "related": ["Ulotki 24h", "Roll-upy i X-banery", "Folie i banery 24h"],
    },
    {
        "page": "Druk cyfrowy i ksero 24h",
        "slug": "druk-cyfrowy-ksero",
        "title": "Ksero i druk cyfrowy Szczecin – cena online | Druk24",
        "description": "Druk cyfrowy i ksero A4 oraz A3, czarno-białe i kolorowe, skanowanie, oprawa. Cena online. Odbiór w centrum Szczecina lub dowóz od 300 zł gratis.",
        "h1": "Ksero i druk cyfrowy w Szczecinie – policz cenę online",
        "lead": "Druk i kopie czarno-białe lub kolorowe w formatach A4 i A3, jedno- albo dwustronnie. Ustaw liczbę stron i kopii, a cenę brutto zobaczysz od razu. " + ORDER_NOTE,
        "sections": [
            ("Usługi w kalkulatorze", [
                "Druk cyfrowy 24h oraz ksero i druk.",
                "Ksero książek, liczone od strony.",
                "Dla studentów 24h.",
                "Skanowanie automatyczne lub ręczne.",
                "Arkuszowanie 24h: spad 3 mm i margines arkusza 3 mm, porównanie arkuszy SRA4 i SRA3, papier kredowy 130–300 g.",
            ]),
            ("Papier i wykończenie", [
                "Papier 80 g albo kredowy 130, 170, 250, 300 i 350 g.",
                "Foliowanie: satyna, błysk lub mat.",
                "Oprawa wydruków na papierze 80 g.",
            ]),
        ],
        "related": ["Oprawa prac", "Laminowanie", "Ulotki 24h"],
    },
    {
        "page": "Folie i banery 24h",
        "slug": "banery-i-folie",
        "title": "Banery i folie z nadrukiem Szczecin – cena online | Druk24",
        "description": "Baner 510 g, siatka mesh, folie samoprzylepne i OWH na wymiar. Cena online. Odbiór w centrum Szczecina lub dowóz gratis od 300 zł.",
        "h1": "Banery i folie z nadrukiem w Szczecinie – cena na wymiar",
        "lead": "Wpisz szerokość i wysokość w centymetrach, wybierz materiał i liczbę sztuk – kalkulator od razu pokaże cenę brutto. Realizacja standardowa: 24h. " + ORDER_NOTE,
        "sections": [
            ("Materiały", [
                "Baner powlekany 510 g i baner siatka mesh – z oczkami w standardzie.",
                "Folia mat, folia błysk i folia z laminatem.",
                "Folia OWH na szyby, folia transparentna, do podświetleń, podłogowa oraz folia z transferem.",
            ]),
            ("Wymiary", [
                "Krótszy bok do 160 cm (folia z laminatem do 135 cm), dłuższy do 1000 cm.",
                "Najkrótszy bok banera: 30 cm.",
            ]),
            ("Projekt banera", "Prosty baner z tekstem zaprojektujesz w generatorze na tej stronie (dla banera powlekanego i siatki mesh) albo dołączysz do zamówienia własny plik."),
        ],
        "offer": ("/oferta/folie-i-banery/", "Folie i banery – zobacz ofertę"),
        "related": ["tool:baner", "Roll-upy i X-banery", "PCV i pianki", "Naklejki, etykiety i magnesy"],
    },
    {
        "page": "Naklejki, etykiety i magnesy",
        "slug": "naklejki-etykiety-magnesy",
        "title": "Naklejki, etykiety i magnesy Szczecin – cena online | Druk24",
        "description": "Naklejki, etykiety, magnesy reklamowe i oznakowanie taxi, od 20×20 do 500×500 mm. Cena online. Odbiór w Szczecinie lub dowóz od 300 zł gratis.",
        "h1": "Naklejki, etykiety i magnesy w Szczecinie – cena online",
        "lead": "Podaj rozmiar w milimetrach i liczbę sztuk, a kalkulator policzy cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Co możesz wycenić", [
                "Naklejki i etykiety, także laminowane.",
                "Magnesy reklamowe.",
                "Rozmiary od 20 × 20 mm do 500 × 500 mm.",
            ]),
            ("Dla taksówek", [
                "Komplet naklejek taxi oraz komplet magnesów z naklejkami.",
                "Cennik taxi (2 sztuki) i identyfikator taxi.",
            ]),
        ],
        "offer": ("/oferta/etykiety-wlepki-i-magnesy/", "Etykiety, wlepki i magnesy – zobacz ofertę"),
        "related": ["Folie i banery 24h", "Wizytówki 24h"],
    },
    {
        "page": "Roll-upy i X-banery",
        "slug": "roll-upy-x-banery",
        "title": "Roll-upy i X-banery Szczecin – cena online | Druk24",
        "description": "Roll-upy Standard i Exclusive 85–150 cm oraz X-banery 60×160 i 80×180 cm. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Roll-upy i X-banery w Szczecinie – cena online",
        "lead": "Wybierz model, rozmiar i liczbę sztuk, żeby od razu zobaczyć cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Roll-upy", [
                "Roll-up Standard i Roll-up Exclusive („łezka”).",
                "Wymiana wkładu (nowa grafika) w roll-upie.",
                "Szerokości 85, 100, 120 i 150 cm, wysokość 200 cm.",
            ]),
            ("X-banery", ["Rozmiary 60 × 160 cm i 80 × 180 cm."]),
        ],
        "offer": ("/oferta/rollupy-i-x-banery/", "Roll-upy i X-banery – zobacz ofertę"),
        "related": ["Plakaty 24h", "Folie i banery 24h", "PCV i pianki"],
    },
    {
        "page": "PCV i pianki",
        "slug": "tablice-pcv-i-pianki",
        "title": "Tablice PCV i plansze z pianki Szczecin – cena | Druk24",
        "description": "Tablice PCV z nadrukiem i plansze z pianki 5 mm, A3–B0 lub na wymiar. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Tablice PCV i plansze z pianki w Szczecinie",
        "lead": "Tablice reklamowe i informacyjne oraz lekkie plansze prezentacyjne. Wybierz materiał, wymiar i ilość – cena brutto pojawia się od razu. " + ORDER_NOTE,
        "sections": [
            ("Folia z nadrukiem na PCV", [
                "Płyty PCV o grubości 2/3 mm lub 4/5 mm.",
                "Wymiar na zamówienie do 160 × 300 cm; cięcie ręczne jest doliczane automatycznie.",
            ]),
            ("Plansza z pianki 5 mm", [
                "Formaty A3, A2, A1, B2, B1 i B0.",
                "Własny wymiar do 100 × 140 cm, ilość od 1 do 100 sztuk.",
            ]),
        ],
        "related": ["Folie i banery 24h", "Roll-upy i X-banery", "Nieruchomości"],
    },
    {
        "page": "Koszulki i odzież",
        "slug": "koszulki-z-nadrukiem",
        "title": "Koszulki z nadrukiem Szczecin – cena online | Druk24",
        "description": "Koszulki, polo, bluzy, czapki i torby z nadrukiem, rabaty od 6 sztuk. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Koszulki i odzież z nadrukiem w Szczecinie",
        "lead": "Wybierz produkt, nadruk i liczbę sztuk, a cenę brutto zobaczysz od razu. Rabaty ilościowe zaczynają się od 6 sztuk. " + ORDER_NOTE,
        "sections": [
            ("Odzież i dodatki", [
                "Koszulki bawełniane i poliestrowe oraz koszulki polo.",
                "Bluzy i kamizelki odblaskowe.",
                "Czapki z daszkiem, torby bawełniane i worko-plecaki.",
                "Sam nadruk na odzieży dostarczonej przez klienta.",
            ]),
            ("Nadruk", [
                "Wielkości nadruku do 10 × 15, 20 × 30 i 35 × 40 cm (zależnie od produktu), z przodu i z tyłu.",
                "Rozmiary odzieży XS–3XL; rozmiary dziecięce można podać w uwagach.",
            ]),
        ],
        "related": ["Naklejki, etykiety i magnesy", "Roll-upy i X-banery"],
    },
    {
        "page": "Notesy i bloczki",
        "slug": "notesy-i-bloczki",
        "title": "Notesy i bloczki z nadrukiem Szczecin – cena | Druk24",
        "description": "Notesy klejone i spiralowane A4–DL oraz bloczki samokopiujące z nadrukiem. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Notesy i bloczki z nadrukiem w Szczecinie",
        "lead": "Notesy firmowe i bloczki samokopiujące w formatach A4, A5, A6 i DL. Wybierz rodzaj, format i nakład, żeby zobaczyć cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Notesy", [
                "Klejone – z okładką kredową 170 g albo bez okładki.",
                "Spiralowane – z okładką kredową 170 g.",
                "50 kart, papier offsetowy 80 g, druk jednostronny; nakłady 50, 100 i 200 sztuk.",
            ]),
            ("Bloczki samokopiujące", [
                "Oryginał i jedna kopia, 50 kompletów w bloczku.",
                "Nakłady 5, 10 i 20 sztuk.",
            ]),
        ],
        "related": ["Koperty, teczki i papier firmowy", "Kalendarze"],
    },
    {
        "page": "Koperty, teczki i papier firmowy",
        "slug": "koperty-teczki-papier-firmowy",
        "title": "Koperty, teczki i papier firmowy Szczecin | Druk24",
        "description": "Koperty z nadrukiem DL, C5, C6, teczki ofertowe i papier firmowy A4 i A5. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Koperty, teczki ofertowe i papier firmowy",
        "lead": "Komplet druków firmowych z jednego kalkulatora. Wybierz produkt, format i nakład – cenę brutto zobaczysz od razu. " + ORDER_NOTE,
        "sections": [
            ("Koperty z nadrukiem", [
                "DL (110 × 220 mm), C5 (162 × 229 mm) i C6 (114 × 162 mm).",
                "Papier offsetowy 80 g, nadruk jednostronny; od 100 do 500 sztuk.",
            ]),
            ("Teczki ofertowe", [
                "Jedno- lub dwubigowe, druk 4/0, bez folii albo foliowane.",
                "Nakłady 100, 250 i 500 sztuk.",
            ]),
            ("Papier firmowy", [
                "A4 i A5, preprint 90 g, jednostronnie w kolorze.",
                "Nakłady 500, 1000 i 2500 sztuk.",
            ]),
        ],
        "offer": ("/oferta/wizytowkii-papier-firmowy/", "Wizytówki i papier firmowy – zobacz ofertę"),
        "related": ["Wizytówki 24h", "Notesy i bloczki", "Kalendarze"],
    },
    {
        "page": "Kalendarze",
        "slug": "kalendarze",
        "title": "Kalendarze firmowe z nadrukiem Szczecin – cena | Druk24",
        "description": "Kalendarze trójdzielne, jednodzielne, plakatowe, biuwary i biurkowe z nadrukiem. Cena online. Odbiór w Szczecinie lub dowóz od 300 zł gratis.",
        "h1": "Kalendarze firmowe z nadrukiem w Szczecinie",
        "lead": "Wybierz rodzaj kalendarza, wariant i nakład, a kalkulator pokaże cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Rodzaje kalendarzy", [
                "Trójdzielne i jednodzielne: główka płaska albo wypukła z folią soft skin, matową lub błyszczącą; 50, 100 i 150 sztuk.",
                "Plakatowe listwowane: A1 i B1 (30, 50, 100 sztuk) oraz A2 (10, 30, 50 sztuk).",
                "Biuwary A2 i B2: 52 karty, offset 80 g; 10, 50 i 100 sztuk.",
                "Biurkowe piramidki spiralowane A5 i DL: 10, 50 i 100 sztuk.",
            ]),
        ],
        "related": ["Notesy i bloczki", "Koperty, teczki i papier firmowy"],
    },
    {
        "page": "Restauracje, hotele",
        "slug": "dla-restauracji-i-hoteli",
        "title": "Menu i podkładki dla restauracji i hoteli Szczecin | Druk24",
        "description": "Menu drukowane i laminowane, podkładki na tacę, stojaki, notesy kelnerskie. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Druk dla restauracji i hoteli w Szczecinie",
        "lead": "Materiały na stoły i dla obsługi w jednym kalkulatorze. Wybierz produkt, format i nakład, żeby zobaczyć cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Menu i stoły", [
                "Podkładki na tacę 40 × 30 cm, offset 80 g: 500, 1000 i 2500 sztuk.",
                "Menu offsetowe A3 i A4 na preprincie 90 g, jedno- lub dwustronne: 500, 1000 i 2500 sztuk.",
                "Menu laminowane A3 i A4, dwustronne: 10, 20 i 30 sztuk.",
                "Prezenter trójkątny (stojak) DL i A6: 5, 10 i 20 sztuk.",
            ]),
            ("Dla obsługi", [
                "Notesy kelnerskie A5, A6 i DL, klejone lub spiralowane.",
                "Bloczki samokopiujące A5, A6 i DL.",
            ]),
        ],
        "related": ["Wizytówki 24h", "Ulotki 24h", "Laminowanie"],
    },
    {
        "page": "Nieruchomości",
        "slug": "dla-nieruchomosci",
        "title": "Druk dla biur nieruchomości Szczecin | Druk24",
        "description": "Wizytówki, tablice, banery, folia OWH, teczki i ulotki dla biur nieruchomości i deweloperów. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Materiały dla biur nieruchomości i deweloperów",
        "lead": "Zebraliśmy w jednym miejscu to, co najczęściej zamawia branża nieruchomości. Każdy produkt ma cenę ze swojego kalkulatora, a wszystko możesz dodać do jednego zamówienia.",
        "sections": [
            ("Co przygotujesz", [
                "Wizytówki dla agentów, pośredników i biur sprzedaży.",
                "Tablice PCV, plansze i banery na sprzedaż lub wynajem.",
                "Folię OWH i grafikę na witryny.",
                "Teczki ofertowe, ulotki i papier firmowy.",
            ]),
        ],
        "related": ["PCV i pianki", "Folie i banery 24h", "Wizytówki 24h", "Koperty, teczki i papier firmowy"],
    },
    {
        "page": "Oprawa prac",
        "slug": "oprawa-prac",
        "title": "Druk i oprawa prac Szczecin – bindowanie, cena | Druk24",
        "description": "Druk A4 z oprawą: kanałowa, zaciskowa, spirala. Prace dyplomowe i dokumenty, cena online. Odbiór w centrum Szczecina lub dowóz od 300 zł gratis.",
        "h1": "Druk i oprawa prac w Szczecinie",
        "lead": "Prace dyplomowe, magisterskie i dokumenty: druk A4 razem z oprawą. Podaj liczbę stron i egzemplarzy, wybierz oprawę i zobacz cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Rodzaje opraw", [
                "Kanałowa twarda: 5–16 mm.",
                "Miękka zaciskowa: 5–16 mm.",
                "Spirala plastikowa: 12,5–51 mm.",
                "Spirala metalowa: 4–14,3 mm.",
            ]),
            ("Druk", "Jednostronny lub dwustronny, w formacie A4. Plik z pracą dołączysz do formularza zamówienia."),
        ],
        "related": ["Druk cyfrowy i ksero 24h", "Laminowanie"],
    },
    {
        "page": "Laminowanie",
        "slug": "laminowanie",
        "title": "Laminowanie dokumentów Szczecin – cena online | Druk24",
        "description": "Laminowanie dokumentów folią 80 mikronów: A6, A5, A4, A3. Cena online. Odbiór w centrum Szczecina, al. Wojska Polskiego 39a, lub dowóz.",
        "h1": "Laminowanie dokumentów w Szczecinie",
        "lead": "Laminujemy folią 80 mikronów. Wybierz format i liczbę sztuk, a kalkulator pokaże cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Formaty", ["A6 i mniejsze, A5, A4 oraz A3."]),
        ],
        "related": ["Druk cyfrowy i ksero 24h", "Oprawa prac"],
    },
    {
        "page": "Obrazy na płótnie",
        "slug": "obrazy-na-plotnie",
        "title": "Obrazy na płótnie ze zdjęcia Szczecin – cena | Druk24",
        "description": "Obraz ze zdjęcia na płótnie i drewnianym blejtramie, boki 30–150 cm. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Obrazy na płótnie ze zdjęcia w Szczecinie",
        "lead": "Drukujemy na grubym płótnie poliestrowym naciągniętym na drewniany blejtram. Wybierz rozmiar i zobacz cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Rozmiary", [
                "Boki od 30 do 150 cm.",
                "Gotowy format, własny wymiar albo dopasowanie do proporcji zdjęcia.",
                "Przyjmowane pliki: PDF, JPG, PNG, WebP i TIFF.",
            ]),
        ],
        "offer": ("/oferta/obrazy-na-plotnie/", "Obrazy na płótnie – zobacz ofertę"),
        "related": ["Plakaty 24h", "Śluby, wesela i imprezy"],
    },
    {
        "page": "Śluby, wesela i imprezy",
        "slug": "sluby-i-wesela",
        "title": "Zaproszenia ślubne i dekoracje weselne Szczecin | Druk24",
        "description": "Zaproszenia A5 i DL od 20 sztuk, plany stołów i dekoracje sali. Cena online. Odbiór w Szczecinie lub dowóz gratis od 300 zł.",
        "h1": "Zaproszenia, plany stołów i dekoracje weselne",
        "lead": "Druki i dekoracje na ślub, wesele i inne przyjęcia. Wybierz produkt, format i ilość, żeby zobaczyć cenę brutto. " + ORDER_NOTE,
        "sections": [
            ("Zaproszenia", [
                "A5 i DL na papierze kredowym 300 g, także z satyną.",
                "Składane i z folią satynową (A5 do A6, 2×DL do DL).",
                "Nakłady 20, 50 i 100 sztuk.",
            ]),
            ("Plan stołów i dekoracja sali", [
                "Plan stołów: plakat satynowy, folia na PCV 4 mm albo pianka 5 mm.",
                "Dekoracja sali: zdjęcie na PCV, obraz na płótnie, plansza z pianki lub X-baner.",
                "Standy, winietki, etykiety na alkohol i zawieszki wyceniamy indywidualnie.",
            ]),
        ],
        "offer": ("/oferta/sluby-wesela-imprezy/", "Śluby, wesela i imprezy – zobacz ofertę"),
        "related": ["Obrazy na płótnie", "Wizytówki 24h"],
    },
]

BY_PAGE = {entry["page"]: entry for entry in PAGES}

# Zasady dostawy (20 zł, bezpłatnie od 300 zł) są te same co w js/app.js i send-order.php: zmieniając je tam, zmień też tutaj.
# Akapit z kwotami ma data-policy – testy SEO pomijają go przy sprawdzaniu, że w tekstach nie ma cen z cennika.
CONTACT = """    <h2>Odbiór osobisty i dowóz na terenie Szczecina</h2>
    <p><strong>Odbiór osobisty w centrum Szczecina:</strong> gotowe wydruki odbierzesz bezpłatnie w siedzibie Druk24 przy al. Wojska Polskiego 39a, 70-473 Szczecin (wejście koło Fitness Universum), od poniedziałku do piątku w godz. 8:00–18:00.</p>
    <p data-policy="dostawa"><strong>Dostawa na terenie Szczecina:</strong> 20 zł, a przy wartości produktów od 300 zł brutto bezpłatnie, pod wskazany adres w całym mieście.</p>
    <p><strong>Weryfikacja plików:</strong> przed drukiem sprawdzamy spady, wymiary i rozdzielczość pliku, a ostateczną cenę i termin realizacji potwierdzamy po złożeniu zamówienia.</p>
    <p><strong>Kontakt z drukarnią:</strong> pytania o projekt lub termin? Zadzwoń: <a href="tel:+48918314747">+48 91 831 47 47</a>, <a href="tel:+48572379445">+48 572 379 445</a> lub napisz na <a href="mailto:biuro@druk24.szczecin.pl">biuro@druk24.szczecin.pl</a>.</p>
"""


# Generatory mają własne adresy; po wejściu na taki adres otwiera się od razu okno generatora.
# "tool" to identyfikator używany w js/app.js, "page" to produkt, na którym generator działa.
TOOLS = [
    {
        "tool": "baner",
        "page": "Folie i banery 24h",
        "slug": "generator-banerow",
        "label": "Generator banerów",
        "title": "Generator banerów online – zaprojektuj baner | Druk24 Szczecin",
        "description": "Zaprojektuj baner online: wymiary, kolory, napisy i podgląd w skali. Dołącz projekt do zamówienia. Odbiór w Szczecinie lub dowóz od 300 zł gratis.",
        "h1": "Generator banerów online – zaprojektuj baner i zamów druk",
        "lead": "Podaj wymiary, wpisz treść i wybierz kolory, a zobaczysz podgląd banera w skali. Kalkulator pokazuje cenę brutto dla wybranego rozmiaru. " + ORDER_NOTE,
        "sections": [
            ("Jak zaprojektować baner", [
                "Podaj szerokość i wysokość w centymetrach – te same wymiary trafiają do formularza i ceny.",
                "Wpisz nagłówek, opis lub hasło i kontakt. Możesz też dodać przycisk z własnym tekstem.",
                "Wybierz kolor tła, tekstu i przycisku spośród 12 kolorów.",
                "Ustaw rozmiar napisów i wyrównanie.",
                "Kliknij „Użyj w zamówieniu” – projekt dołączy się do zamówienia jako plik PDF w rozmiarze banera.",
            ]),
            ("Podgląd i czytelność", "Pod podglądem widzisz wymiary banera, orientacyjną odległość, z której da się przeczytać nagłówek, oraz ocenę czytelności."),
            ("Dla jakich materiałów", "Generator działa dla banera powlekanego 510 g i banera siatka mesh. Do folii dołącz do zamówienia własny plik."),
            ("Dobrze wiedzieć", "Projekt służy do zamówienia druku w Druk24 – generator nie ma pobierania pliku PDF ani JPG. Jeśli masz gotowy projekt, dołącz go do formularza zamówienia."),
        ],
        "offer": ("/oferta/folie-i-banery/", "Folie i banery – zobacz ofertę"),
        "related": ["Folie i banery 24h", "Roll-upy i X-banery", "tool:wizytowka"],
    },
    {
        "tool": "wizytowka",
        "page": "Wizytówki 24h",
        "slug": "generator-wizytowek",
        "label": "Generator wizytówek",
        "title": "Generator wizytówek online – zaprojektuj wizytówkę | Druk24",
        "description": "Zaprojektuj wizytówkę online: wzory branżowe, logo, kolory, rewers z kodem QR. Odbiór w Szczecinie lub dowóz od 300 zł gratis.",
        "h1": "Generator wizytówek online – zaprojektuj i zamów druk",
        "lead": "Wybierz gotowy wzór albo własny układ, wpisz dane i wgraj logo. Zobaczysz awers i rewers z linią cięcia, a gotowy projekt dołączysz do zamówienia. " + ORDER_NOTE,
        "sections": [
            ("Co możesz ustawić", [
                "Format 90 × 50 albo 85 × 55 mm, poziomo lub pionowo, druk jedno- lub dwustronny – te ustawienia zmieniają też formularz i cenę.",
                "12 gotowych wzorów branżowych, m.in. dla salonu urody, firmy remontowej, kancelarii, restauracji i biura nieruchomości.",
                "12 układów awersu, gotowe zestawy kolorów albo własne kolory i cztery kroje pisma.",
                "Logo, dane kontaktowe, hasło i kod QR.",
                "Przy druku dwustronnym 7 układów rewersu, w tym lista usług i miejsce na notatki.",
            ]),
            ("Wizytówki dla zespołu", "Wpisz do 12 osób – powstanie jeden plik z kartą każdej z nich, a cena liczona jest za każdą osobę."),
            ("Od projektu do druku", "Po kliknięciu „Użyj w zamówieniu” projekt dołącza się do zamówienia jako plik PDF ze spadem 1,5 mm. Generator nie ma pobierania PDF ani JPG – projekt służy do zamówienia druku w Druk24."),
        ],
        "offer": ("/oferta/wizytowkii-papier-firmowy/", "Wizytówki i papier firmowy – zobacz ofertę"),
        "related": ["Wizytówki 24h", "Koperty, teczki i papier firmowy", "tool:baner"],
    },
]

BY_TOOL = {entry["tool"]: entry for entry in TOOLS}


def text(value):
    return escape(value, quote=False)


def tool_link(tool, label=None):
    entry = BY_TOOL[tool]
    return f'<a href="{APP_PATH}{entry["slug"]}/" data-route-tool="{tool}">{text(label or entry["label"])}</a>'


def related_link(name):
    return tool_link(name[5:]) if name.startswith("tool:") else route_link(name)


def route_link(page_name, label=None):
    entry = BY_PAGE[page_name]
    return f'<a href="{APP_PATH}{entry["slug"]}/" data-route-link="{escape(page_name)}">{text(label or page_name)}</a>'


def intro(entry):
    key = f'tool:{entry["tool"]}' if "tool" in entry else entry["page"]
    out = [
        f'  <section class="route-intro" data-route-intro="{escape(key)}" data-no-translate aria-labelledby="routeIntroTitle">\n',
        f'    <h1 id="routeIntroTitle">{text(entry["h1"])}</h1>\n',
        f'    <p>{text(entry["lead"])}</p>\n\n',
    ]
    for heading, body in entry["sections"]:
        out.append(f"    <h2>{text(heading)}</h2>\n")
        if isinstance(body, list):
            out.append("    <ul>\n" + "".join(f"      <li>{text(item)}</li>\n" for item in body) + "    </ul>\n\n")
        else:
            out.append(f"    <p>{text(body)}</p>\n\n")
    out.append(CONTACT)
    out.append("    <p>Zobacz też: " + ", ".join(related_link(name) for name in entry["related"]) + ".</p>\n")
    if "offer" in entry:
        href, label = entry["offer"]
        out.append(f'    <p><a href="{href}">{text(label)}</a></p>\n')
    out.append("  </section>\n\n")
    return "".join(out)


def replace_once(html, pattern, replacement):
    result, count = re.subn(pattern, lambda _match: replacement, html)
    if count != 1:
        raise SystemExit(f"index.html: oczekiwano jednego wystąpienia {pattern!r}, jest {count}")
    return result


def subpage(template, entry):
    url = f"{SITE}{entry['slug']}/"
    tool = f' data-start-tool="{entry["tool"]}"' if "tool" in entry else ""
    html = replace_once(template, r'<html lang="pl">', f'<html lang="pl" data-start-page="{escape(entry["page"])}"{tool}>')
    html = replace_once(html, r'<meta charset="utf-8">',
                        '<meta charset="utf-8">\n  <!-- Podstrona z tools/build_seo_pages.py – nie edytuj ręcznie. Pliki aplikacji są piętro wyżej. -->\n  <base href="../">')
    html = replace_once(html, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{escape(entry["description"])}">')
    html = replace_once(html, r"<title>[^<]*</title>", f"<title>{text(entry['title'])}</title>")
    html = replace_once(html, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">')
    html = replace_once(html, r'<body class="is-home-page">', "<body>")
    html = replace_once(html, r'<a class="skip-link" href="#content">', f'<a class="skip-link" href="{entry["slug"]}/#content">')
    return replace_once(html, r'  <footer class="druk24-site-footer">', intro(entry) + '  <footer class="druk24-site-footer">')


def footer_block():
    links = [route_link(entry["page"]) for entry in PAGES] + [tool_link(entry["tool"]) for entry in TOOLS]
    items = "".join(f"        <li>{link}</li>\n" for link in links)
    return (
        "<!-- kalkulatory:start (lista z tools/build_seo_pages.py) -->\n"
        '    <nav class="druk24-footer-calculators" aria-label="Kalkulatory online">\n'
        "      <h2>Kalkulatory online</h2>\n"
        "      <ul>\n" + items + "      </ul>\n"
        "    </nav>\n"
        "    <!-- kalkulatory:koniec -->"
    )


def js_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


DRUKULATOR_PL = "https://drukulator.pl/"

# Pliki dla przyszłej domeny drukulator.pl. NIE są wgrywane razem z kalkulatorem:
# trafią na serwer dopiero wtedy, gdy domena faktycznie wyświetla kalkulator (opis: SEO_DRUKULATOR_PL.md).
ROBOTS_DRUKULATOR_PL = """User-agent: *
Allow: /

# Panel pracowniczy, wizualki, endpointy zamówień i narzędzia – nie są stronami dla wyszukiwarki
Disallow: /produkcja/
Disallow: /wizualki/
Disallow: /wizualka.php
Disallow: /staff-
Disallow: /admin-auth.php
Disallow: /analytics-
Disallow: /send-order.php
Disallow: /upload-files.php
Disallow: /download-file.php
Disallow: /status.php
Disallow: /save-prices.php
Disallow: /quote-share.php
Disallow: /promo-validate.php
Disallow: /health.php
Disallow: /monitor-cron.php
Disallow: /data/
Disallow: /tests/
Disallow: /tools/

# Uwaga: nie blokujemy adresów z "?" – pliki js/css są ładowane z ?v=..., a Google musi je pobrać, żeby wyrenderować kalkulator.

Sitemap: https://drukulator.pl/sitemap.xml
"""


def write_drukulator_pl():
    folder = ROOT / "tools" / "drukulator-pl"
    folder.mkdir(exist_ok=True)
    urls = [DRUKULATOR_PL] + [f"{DRUKULATOR_PL}{e['slug']}/" for e in PAGES + TOOLS]
    (folder / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{url}</loc><lastmod>{LASTMOD}</lastmod></url>\n" for url in urls)
        + "</urlset>\n",
        encoding="utf-8", newline="\n")
    (folder / "robots.txt").write_text(ROBOTS_DRUKULATOR_PL, encoding="utf-8", newline="\n")


def main():
    index_path = ROOT / "index.html"
    index = index_path.read_text(encoding="utf-8")
    index = replace_once(index, r"<!-- kalkulatory:start[\s\S]*?<!-- kalkulatory:koniec -->", footer_block())
    index_path.write_text(index, encoding="utf-8", newline="\n")

    for entry in PAGES + TOOLS:
        folder = ROOT / entry["slug"]
        folder.mkdir(exist_ok=True)
        (folder / "index.html").write_text(subpage(index, entry), encoding="utf-8", newline="\n")

    routes = ",\n".join(
        f"  {js_string(e['page'])}: {{ path: {js_string(e['slug'] + '/')}, title: {js_string(e['title'])} }}" for e in PAGES
    )
    tools = ",\n".join(
        f"  {js_string(e['tool'])}: {{ page: {js_string(e['page'])}, path: {js_string(e['slug'] + '/')}, title: {js_string(e['title'])} }}" for e in TOOLS
    )
    (ROOT / "js" / "seo-routes.js").write_text(
        "// Plik tworzony przez tools/build_seo_pages.py – nie edytuj ręcznie.\n"
        "window.D24_PAGE_ROUTES = {\n" + routes + "\n};\n"
        "window.D24_TOOL_ROUTES = {\n" + tools + "\n};\n",
        encoding="utf-8", newline="\n")

    urls = [SITE] + [f"{SITE}{e['slug']}/" for e in PAGES + TOOLS]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{url}</loc><lastmod>{LASTMOD}</lastmod></url>\n" for url in urls)
        + "</urlset>\n",
        encoding="utf-8", newline="\n")
    write_drukulator_pl()
    print(f"Gotowe. Podstrony produktów: {len(PAGES)}, generatorów: {len(TOOLS)}; js/seo-routes.js, sitemap.xml, tools/drukulator-pl/")


if __name__ == "__main__":
    main()
