(function () {
  "use strict";

  const STORAGE_KEY = "drukulator_language";
  const supported = new Set(["pl", "en", "brainrot"]);
  const persistentLanguages = new Set(["pl", "en"]);
  let language = "pl";
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (persistentLanguages.has(saved)) language = saved;
  } catch {}

  const exact = new Map(Object.entries({
    "Poznaj nas – 30 lat doświadczenia w świecie druku!": "Get to know us – 30 years of experience in the world of print!",
    "Druk to nasza pasja i specjalność od ponad 30 lat. Przez ten czas zdobyliśmy doświadczenie, które dziś przekładamy na jakość, profesjonalną obsługę i szeroką ofertę usług poligraficznych. Wiemy, jak ważny jest dobry projekt, staranne wykonanie i terminowa realizacja każdego zamówienia.": "Printing has been our passion and speciality for more than 30 years. Over that time we have gained experience that today shows in our quality, professional service and wide range of printing services. We know how much a good design, careful workmanship and on-time delivery of every order matter.",
    "Idąc z duchem czasu, w sierpniu uruchomiliśmy nasz nowoczesny serwis internetowy Druk24 online, dzięki któremu zamawianie druku jest jeszcze prostsze, szybsze i wygodniejsze. Bez wychodzenia z domu lub biura możesz wybrać interesujący Cię produkt, przygotować zamówienie i zlecić jego realizację online.": "Moving with the times, in August we launched our modern website, Druk24 online, which makes ordering print even simpler, faster and more convenient. Without leaving your home or office you can choose the product you need, prepare your order and send it for production online.",
    "Co więcej, udostępniamy bezpłatne narzędzia do samodzielnego projektowania prostych wizytówek i banerów. Nie musisz być grafikiem, aby przygotować własny projekt – wystarczy kilka kliknięć!": "What is more, we offer free tools for designing simple business cards and banners yourself. You do not need to be a graphic designer to prepare your own design – a few clicks are enough!",
    "Stawiamy na szybkość i wygodę. Większość naszych zamówień realizujemy już w ciągu 24 godzin. Na terenie Szczecina gotowe zlecenia dostarczamy własnym transportem, dbając o to, aby zamówiony druk dotarł do Ciebie sprawnie i bezproblemowo.": "We focus on speed and convenience. We complete most orders within just 24 hours. Within Szczecin we deliver finished orders with our own transport, making sure your prints reach you quickly and without any trouble.",
    "Łączymy 30 lat poligraficznego doświadczenia z nowoczesnymi możliwościami zamawiania online. Niezależnie od tego, czy potrzebujesz wizytówek, ulotek, plakatów, banerów czy innych materiałów reklamowych – jesteśmy po to, aby Twój pomysł nabrał drukowanej formy.": "We combine 30 years of printing experience with modern online ordering. Whether you need business cards, flyers, posters, banners or other advertising materials – we are here to put your idea into print.",
    "Drukujemy z doświadczeniem. Zamawiasz wygodnie. Otrzymujesz na czas.": "We print with experience. You order with ease. You receive on time.",
    "Zapraszamy na Druk24 online": "Welcome to Druk24 online",
    "Status zlecenia": "Order status",
    "Sprawdź plik": "Check your file",
    "Masz gotowy plik do druku?": "Have a print-ready file?",
    "Sprawdź go przed zamówieniem: format i spady, kolory CMYK, rozdzielczość, fonty i nazwę pliku. Plik zostaje w Twojej przeglądarce.": "Check it before ordering: size and bleed, CMYK colours, resolution, fonts and file name. The file stays in your browser.",
    "Sprawdź plik przed wysłaniem": "Check your file before sending",
    "Zapytaj o status swojego zlecenia:": "Ask about the status of your order:",
    "Druk24 online — start": "Druk24 online — home",
    "Wszystko, co u nas zamówisz, od A do Z.": "Everything you can order from us, from A to Z.",
    "zapytaj o cenę": "ask for a price",
    "Broszury, katalogi i foldery": "Brochures, catalogues and folders",
    "Druk CAD": "CAD printing",
    "Druk foto": "Photo printing",
    "Masz pytanie o projekt, cenę albo termin? Zadzwoń, napisz lub przyjdź do nas.": "Questions about a design, price or deadline? Call, write or visit us.",
    "Pracujemy dla Ciebie": "We work for you",
    "poniedziałek–piątek": "Monday–Friday",
    "Przyjmujemy zlecenia": "We take orders",
    "na dobę": "a day",
    "Adres": "Address",
    "Dane firmy": "Company details",
    "wejście koło Fitness Universum": "entrance next to Fitness Universum",
    "wyceny, terminy i pliki do druku": "quotes, deadlines and print files",
    "adres zapasowy": "backup address",
    "Wyznacz trasę": "Get directions",
    "Mapa dojazdu do Druk24": "Map showing how to reach Druk24",
    "Poznaj naszą drukarnię stacjonarną w Szczecinie": "Visit our print shop in Szczecin",
    "Arkuszowanie": "Sheet cutting",
    "Banery powlekane i siatka mesh": "Coated and mesh banners",
    "Bindowanie": "Comb binding",
    "Bluzy z nadrukiem": "Printed sweatshirts",
    "Czapki z nadrukiem": "Printed caps",
    "Dekoracje sali weselnej": "Wedding hall decorations",
    "Etykiety": "Labels",
    "Folie z nadrukiem": "Printed films",
    "Generator banerów": "Banner generator",
    "Generator wizytówek": "Business card generator",
    "Kalendarze firmowe": "Company calendars",
    "Koszulki z nadrukiem": "Printed T-shirts",
    "Ksero": "Copying",
    "Ksero książek": "Book copying",
    "Materiały dla nieruchomości": "Real estate materials",
    "Menu dla restauracji i hoteli": "Menus for restaurants and hotels",
    "Naklejki": "Stickers",
    "Naklejki i magnesy taxi": "Taxi stickers and magnets",
    "Notesy": "Notepads",
    "Plansze z pianki": "Foam boards",
    "Prezentery trójkątne na stół": "Triangular table tents",
    "Projektowanie graficzne": "Graphic design",
    "Roll-upy": "Roll-ups",
    "Tablice PCV": "PVC boards",
    "Torby i worki bawełniane": "Cotton bags and drawstring bags",
    "X-banery": "X-banners",
    "Zaproszenia ślubne": "Wedding invitations",
    "Przejdź do cennika online": "Skip to online price list",
    "Ta aplikacja wymaga włączonego JavaScript.": "This application requires JavaScript to be enabled.",
    "Druk24 Szczecin — strona główna": "Druk24 Szczecin — home page",
    "Włącz tryb ciemny": "Enable dark mode",
    "Włącz tryb jasny": "Enable light mode",
    "Tryb ciemny": "Dark mode",
    "Tryb jasny": "Light mode",
    "Otwórz menu strony": "Open site menu",
    "Otwórz menu produktów": "Open product menu",
    "Menu główne": "Main menu",
    "Produkty": "Products",
    "Start": "Home",
    "Cennik": "Price list",
    "Cennik online": "Online price list",
    "O nas": "About us",
    "Dojazd i kontakt": "Directions and contact",
    "Kontakt i dojazd": "Contact and directions",
    "Kontakt": "Contact",
    "Oferta": "Services",
    "Drukarnia": "Print shop",
    "Informacje": "Information",
    "Polityka prywatności": "Privacy policy",
    "Regulamin": "Terms and conditions",
    "Poniedziałek–piątek:": "Monday–Friday:",
    "Ulotki i plakaty": "Flyers and posters",
    "Ulotki": "Flyers",
    "Plakaty": "Posters",
    "Wizytówki": "Business cards",
    "Naklejki, etykiety i magnesy": "Stickers, labels and magnets",
    "Folie i banery": "Films and banners",
    "Roll-upy i X-banery": "Roll-ups and X-banners",
    "Obrazy na płótnie": "Canvas prints",
    "Opisz, czego potrzebujesz": "Describe what you need",
    "Np. wizytówki, wlepki, winietki...": "E.g. business cards, stickers, place cards...",
    "Możesz wpisać nazwę produktu albo krótko opisać zamówienie.": "Enter a product name or briefly describe your order.",
    "Nie znaleziono kategorii": "No category found",
    "Najlepsze dopasowanie:": "Best match:",

    "Szybka wycena online": "Quick online quote",
    "Wypróbuj kreator wyceny": "Try the quote wizard",
    "Bez AI — dopyta tylko o brakujące parametry": "No AI — it only asks for missing details",
    "Kreator wyceny": "Quote wizard",
    "Opisz zamówienie po swojemu": "Describe your order in your own words",
    "Zacznij od nowa": "Start over",
    "Opisz, czego potrzebujesz…": "Describe what you need…",
    "Wyślij →": "Send →",
    "To nie jest AI. Kreator działa na prostych regułach, słowniku produktów i aktualnym cenniku Druk24. Nie wysyła opisu zamówienia do żadnego modelu AI ani usługi generatywnej. Jeśli czegoś nie da się ustalić jednoznacznie, nie zgaduje — otwiera właściwy kalkulator.": "This is not AI. The quote wizard uses simple rules, the product vocabulary and the current Druk24 price list. It does not send your order description to any AI model or generative service. If something cannot be determined unambiguously, it does not guess — it opens the correct calculator.",
    "Cześć! Pomogę Ci zrobić wycenę.": "Hi! I will help you prepare a quote.",
    "Napisz normalnie, czego potrzebujesz — np. „potrzebuję 1500 ulotek A5” albo „200 wizytówek dwustronnych”. Dopytam tylko o brakujące rzeczy.": "Just describe what you need — for example “I need 1500 A5 flyers” or “200 double-sided business cards”. I will only ask for missing details.",
    "Co chcesz wycenić? Możesz napisać normalnym zdaniem.": "What would you like to quote? You can write it as a normal sentence.",
    "Nie rozpoznałem jeszcze produktu. Wybierz kategorię albo dopisz, czego potrzebujesz.": "I have not recognized the product yet. Choose a category or add what you need.",
    "Ile sztuk potrzebujesz?": "How many do you need?",
    "Jaki format ulotki?": "What flyer size do you need?",
    "Jaki format plakatu?": "What poster size do you need?",
    "Jaki format wydruku?": "What print size do you need?",
    "Jaki format wizytówki?": "What business card size do you need?",
    "Druk jednostronny czy dwustronny?": "Single-sided or double-sided printing?",
    "Jakie mają być wymiary jednej sztuki?": "What should the dimensions of one item be?",
    "Podaj szerokość i wysokość.": "Enter the width and height.",
    "Jakiej folii potrzebujesz?": "What type of film do you need?",
    "Kolor czy czarno-biały?": "Colour or black and white?",
    "Wydruk jednostronny czy dwustronny?": "Single-sided or double-sided printing?",
    "Wydruk dwustronny czy jednostronny?": "Double-sided or single-sided printing?",
    "Dwustronny lub jednostronny": "Double-sided or single-sided",
    "Wydruk jednostronny czy dwustronny?": "Single-sided or double-sided printing?",
    "Jednostronny lub dwustronny": "Single-sided or double-sided",
    "Druk dwustronny: minimum 2 strony.": "Double-sided printing: minimum 2 pages.",
    "Druk jednostronny: minimum 1 strona.": "Single-sided printing: minimum 1 page.",
    "Przy druku dwustronnym minimalna liczba stron to 2.": "For double-sided printing the minimum is 2 pages.",
    "Przy druku jednostronnym minimalna liczba stron to 1.": "For single-sided printing the minimum is 1 page.",
    "Jaki rodzaj?": "What type?",
    "Jaki rodzaj kalendarza?": "What type of calendar?",
    "Co z materiałów firmowych?": "Which company material do you need?",
    "Co dokładnie chcesz przygotować dla nieruchomości?": "What exactly would you like to prepare for real estate?",
    "Mam komplet ✓": "I have everything ✓",
    "Sprawdzę jeszcze wszystkie ustawienia w kalkulatorze przed pokazaniem ceny.": "I will verify all calculator settings before showing the price.",
    "Policz i pokaż cenę →": "Calculate and show price →",
    "Otwórz właściwy kalkulator →": "Open the correct calculator →",
    "Sprawdź cenę druku": "Check your print price",
    "w mniej niż minutę": "in less than a minute",
    "Bez logowania, bez płatności i bez zobowiązań. Wybierz produkt, podaj podstawowe parametry i od razu zobacz cenę brutto.": "No login, no payment and no commitment. Choose a product, enter the basic parameters and see the gross price instantly.",
    "✓ Cena brutto od razu": "✓ Gross price instantly",
    "✓ Bez obowiązku zakupu": "✓ No obligation to buy",
    "✓ Kontakt zwykle do 15 min": "✓ Usually contacted within 15 min",
    "Co chcesz wydrukować? np. 500 ulotek A5": "What would you like to print? e.g. 500 A5 flyers",
    "Nie musisz znać technologii druku — wpisz po prostu czego potrzebujesz.": "You do not need to know printing technology — just describe what you need.",
    "Promocje i kody rabatowe": "Promotions and discount codes",
    "Online zawsze taniej": "Always cheaper online",
    "W tym tygodniu": "This week",
    "rabatu": "off",
    "na wszystko": "on everything",
    "na wizytówki": "on business cards",
    "Tylko z kodem*": "Only with code*",
    "Kopiuj kod": "Copy code",
    "✓ Skopiowano": "✓ Copied",
    "Zaznacz i skopiuj kod": "Select and copy the code",
    "* Promocje nie łączą się ze sobą — w koszyku działa jeden kod rabatowy.": "* Promotions cannot be combined — the cart accepts one discount code.",
    "To naprawdę proste": "It is really simple",
    "albo wpisz go w wyszukiwarkę": "or type it into the search box",
    "Ustaw parametry": "Set the parameters",
    "format, ilość i wariant": "format, quantity and variant",
    "Zobacz cenę": "See the price",
    "i dopiero wtedy zdecyduj, co dalej": "and only then decide what to do next",
    "To nie jest zakup.": "This is not a purchase.",
    "Wysłanie wyceny oznacza tylko zapytanie do drukarni.": "Sending the quote only submits an enquiry to the print shop.",
    "Najczęściej wybierane": "Most popular",
    "Od czego chcesz zacząć?": "What would you like to start with?",
    "Pokaż wszystkie pozostałe usługi ↓": "Show all remaining services ↓",
    "Wszystkie pozostałe usługi": "All remaining services",
    "Nie wiesz, co wybrać?": "Not sure what to choose?",
    "Nie musisz zgadywać": "You do not have to guess",
    "Opisz krótko czego potrzebujesz albo skontaktuj się z nami. Pomożemy dobrać odpowiednią opcję.": "Briefly describe what you need or contact us. We will help you choose the right option.",
    "Napisz e-mail": "Send an email",
    "Zadzwoń": "Call us",
    "Zadzwoń: 91 831 47 47": "Call: 91 831 47 47",
    "Od razu widzisz końcową cenę wyceny": "You immediately see the final quote price",
    "Możesz dołączyć je przed wysłaniem": "You can attach them before sending",
    "Wysyłasz zapytanie, nie zakup": "You are sending an enquiry, not making a purchase",
    "Twoja wycena": "Your quote",
    "Twoja wycena jest pusta.": "Your quote is empty.",
    "Dodaj do wyceny": "Add to quote",
    "Dodano do wyceny": "Added to quote",
    "Dodano do wyceny wraz z plikiem": "Added to quote with the file",
    "Pobierz wycenę CSV": "Download quote CSV",
    "Wyczyść wycenę": "Clear quote",
    "Wycena": "Quote",
    "Kalkulator druku – cennik druku online": "Print calculator – online print price list",
    "Wersja statyczna działająca na HTTP": "Static version running over HTTP",
    "Wybierz produkt i od razu przejdź do wyceny": "Choose a product and go straight to the quote",
    "Wybierz produkt": "Choose a product",
    "Najpopularniejsze usługi masz od razu pod ręką. Możesz też skorzystać z menu po lewej stronie.": "Your most popular services are immediately available below. You can also use the menu on the left.",
    "Otwórz kalkulator": "Open calculator",
    "14 kalkulatorów": "14 calculators",
    "15 kalkulatorów": "15 calculators",
    "Wybierz produkt z menu. Wszystkie obliczenia wykonywane są lokalnie w przeglądarce, na podstawie pliku data/prices.json.": "Choose a product from the menu. All calculations are performed locally in your browser using the data/prices.json file.",
    "Kalkulatory": "Calculators",
    "Ceny": "Prices",
    "Brutto": "Gross",
    "Razem brutto": "Total incl. VAT",
    "Razem brutto z dostawą": "Total incl. VAT and delivery",
    "Razem — brutto": "Total incl. VAT",
    "Razem z dostawą — brutto": "Total incl. VAT and delivery",
    "Kontakt i dostawa": "Contact and delivery",
    "Pliki i szczegóły (nieobowiązkowe)": "Files and details (optional)",
    "Wyślij zamówienie": "Send order",
    "Wyślij zamówienie do Druk24": "Send order to Druk24",
    "Masz kod rabatowy?": "Do you have a discount code?",
    "Zastosuj": "Apply",
    "Wpisz kod": "Enter code",
    "Kod rabatowy": "Discount code",
    "Usuń kod rabatowy": "Remove discount code",
    "KOD": "CODE",
    "Produkty brutto": "Products incl. VAT",
    "Produkty po zniżce": "Products after discount",
    "Wpisz kod rabatowy.": "Enter a discount code.",
    "Sprawdzam kod…": "Checking the code…",
    "Kod rabatowy jest nieprawidłowy lub nieaktualny.": "The discount code is invalid or no longer valid.",
    "Nie udało się zastosować kodu. Spróbuj ponownie.": "Could not apply the code. Please try again.",
    "Nie udało się sprawdzić kodu. Spróbuj ponownie.": "Could not check the code. Please try again.",
    "Zbyt wiele prób. Spróbuj ponownie za kilka minut.": "Too many attempts. Please try again in a few minutes.",
    "Zastosowano kod rabatowy": "Discount code applied",
    "Usunięto kod rabatowy": "Discount code removed",
    "Kod rabatowy nie jest już ważny — usunięto go z zamówienia": "The discount code is no longer valid — it was removed from the order",
    "Wersja": "Version",
    "Informacja o wysyłaniu zapytania": "Information about sending an enquiry",
    "Po dodaniu produktów do koszyka możesz wypełnić formularz i wysłać zapytanie bezpośrednio do Druk24. Nie jest to klasyczne zamówienie z obowiązkiem zapłaty, lecz pytanie o możliwość produkcji, czas realizacji zlecenia lub ewentualne zmiany w projekcie.": "After adding products to the cart, you can complete the form and send an enquiry directly to Druk24. This is not a binding order with an obligation to pay, but a request about production availability, turnaround time, or possible artwork changes.",
    "Po otrzymaniu zapytania skontaktujemy się z Tobą tak szybko, jak będzie to możliwe — w godzinach pracy drukarni najczęściej w ciągu 15 minut od otrzymania maila ze wstępnym zamówieniem.": "We will contact you as soon as possible after receiving your enquiry—during opening hours, usually within 15 minutes of receiving the preliminary order email.",
    "Uzupełnij parametry i oblicz cenę brutto": "Enter the parameters and calculate the gross price",
    "Zaproszenia, plany stołów i dekoracje – ceny brutto": "Invitations, seating plans and decorations – gross prices",

    "Wizytówki 24h": "Business cards 24h",
    "Ulotki 24h": "Flyers 24h",
    "Plakaty 24h": "Posters 24h",
    "Druk cyfrowy i ksero 24h": "Digital printing and copying 24h",
    "Folie i banery 24h": "Films and banners 24h",
    "Naklejki, etykiety i magnesy": "Stickers, labels and magnets",
    "Roll-upy i X-banery": "Roll-ups and X-banners",
    "PCV i pianki": "PVC and foam boards",
    "Koszulki i odzież": "T-shirts and apparel",
    "Koszulki, odzież, torby i nadruki": "T-shirts, apparel, bags and prints",
    "Wybierz produkt, nadruk i liczbę sztuk. Cenę brutto zobaczysz od razu.": "Choose a product, print and quantity. You will see the gross price right away.",
    "Nadruk z tyłu (nieobowiązkowy)": "Back print (optional)",
    "Dodatkowy opis (nieobowiązkowy)": "Additional description (optional)",
    "PODGLĄD PRODUKTU": "PRODUCT PREVIEW",
    "Wizualizacja poglądowa produktu": "Illustrative product visual",
    "Indywidualne zamówienie": "Custom order",
    "Podaj ilość sztuk i ewentualne uwagi. Rozmiary, kolor, dostępność i ostateczną cenę potwierdzimy mailowo.": "Enter the quantity and any notes. We will confirm sizes, colour, availability and the final price by email.",
    "100% bawełna*": "100% cotton*",
    "100% bawełna": "100% cotton",
    "65% bawełna, 35% poliester": "65% cotton, 35% polyester",
    "65% bawełna, 35% poliester*": "65% cotton, 35% polyester*",
    "100% poliester": "100% polyester",
    "100% poliester z recyklingu (GRS)": "100% recycled polyester (GRS)",
    "100% poliester, pasy odblaskowe": "100% polyester, reflective strips",
    "Notesy i bloczki": "Notepads and pads",
    "Restauracje, hotele": "Restaurants and hotels",
    "Nieruchomości": "Real estate",
    "Oprawa prac": "Document binding",
    "Laminowanie": "Lamination",
    "Edycja cen": "Price editor",
    "Edycja wyszukiwarki": "Search editor",
    "Śluby, wesela i imprezy": "Weddings and events",
    "Zaproszenia": "Invitations",
    "Zaproszenia składane": "Folded invitations",
    "Zaproszenia z folią satynową": "Invitations with satin lamination",
    "Plan stołów": "Seating plan",
    "Dekoracja sali": "Venue decoration",
    "Pełna oferta ślubna": "Full wedding offer",
    "Wariant": "Variant",
    // 0.25.7: nazwy produktów i wariantów w działach katalogowych (materiały firmowe, kalendarze, restauracje).
    "Koperty z nadrukiem": "Printed envelopes",
    "Teczki ofertowe": "Presentation folders",
    "Papier firmowy": "Letterhead paper",
    "Jednobigowe": "Single-crease",
    "Dwubigowe": "Double-crease",
    "Standardowe 4/0": "Standard 4/0",
    "Standardowe foliowane 4/0": "Standard laminated 4/0",
    "Kalendarze trójdzielne": "Three-panel wall calendars",
    "Kalendarze jednodzielne": "Single-panel wall calendars",
    "Kalendarze listwowane plakatowe": "Strip-bound poster calendars",
    "Kalendarz biurkowy piramidka spiralowany": "Spiral-bound pyramid desk calendar",
    "Płaska główka": "Flat head",
    "Główka wypukła — folia soft skin": "Convex head — soft-skin laminate",
    "Główka wypukła — folia mat": "Convex head — matt laminate",
    "Główka wypukła — folia błysk": "Convex head — gloss laminate",
    "52 karty, offset 80 g, jednostronnie": "52 sheets, 80 gsm offset, single-sided",
    "Jednostronnie": "Single-sided",
    "Dwustronnie": "Double-sided",
    "Papier kreda 300 g": "300 gsm coated paper",
    "Papier kreda 300 g + satyna": "300 gsm coated paper + satin lamination",
    "Plakat papier satynowy 135 g": "135 gsm satin poster paper",
    "Folia + PCV 4 mm": "Printed film + 4 mm PVC",
    "Plansza Pianka 5 mm": "5 mm foam board",
    "Zdjęcie na PCV 4 mm": "Photo on 4 mm PVC",
    "Cena dotyczy całego wybranego nakładu.": "The price covers the entire selected quantity.",
    "Cena z cennika dotyczy 1 sztuki i jest mnożona przez podaną ilość.": "The listed price is per item and is multiplied by the quantity.",
    "Dekoracja stołów: standy, winietki, etykiety na wódkę i wino oraz zawieszki na alkohol są wyceniane indywidualnie.": "Table decorations such as stands, place cards, alcohol labels and bottle tags are quoted individually.",
    "Cena za sztukę w pakiecie": "Price per item in the package",
    "Druki i materiały dla gastronomii oraz hoteli": "Print products and materials for restaurants and hotels",
    "Komplet materiałów dla biur nieruchomości, pośredników i deweloperów": "A complete print set for real estate agencies, agents and developers",
    "Podkładki na tackę": "Tray liners",
    "Offset 80 g, jednostronnie": "80 gsm offset, single-sided",
    "Papier offsetowy 80 g, druk jednostronny, format 40 × 30 cm": "80 gsm offset paper, single-sided printing, 40 × 30 cm format",
    "Menu A3 offset preprint 90 g": "A3 menu, 90 gsm offset preprint",
    "Menu offset preprint 90 g": "Menu, 90 gsm offset preprint",
    "Formaty A3 i A4, papier offset preprint 90 g, druk jednostronny": "A3 and A4 formats, 90 gsm offset preprint paper, single-sided printing",
    "Formaty A3 i A4, papier offset preprint 90 g, druk dwustronny": "A3 and A4 formats, 90 gsm offset preprint paper, double-sided printing",
    "Papier firmowy w formacie A4 lub A5, preprint 90 g, druk kolorowy jednostronny.": "Letterhead paper in A4 or A5, 90 gsm preprint, single-sided colour printing.",
    "Format A3, papier offset preprint 90 g, druk jednostronny": "A3 format, 90 gsm offset preprint paper, single-sided printing",
    "Format A3, papier offset preprint 90 g, druk dwustronny": "A3 format, 90 gsm offset preprint paper, double-sided printing",
    "Menu A3 laminowane": "Laminated A3 menu",
    "Menu laminowane": "Laminated menu",
    "Formaty A3 i A4, menu laminowane, druk dwustronny": "A3 and A4 formats, laminated menu, double-sided printing",
    "Format A3, menu laminowane, druk dwustronny": "A3 format, laminated menu, double-sided printing",
    "Prezenter trójkątny – stojak": "Triangular table presenter",
    "Prezenter trójkątny, stojak stołowy": "Triangular tabletop presenter",
    "Notesy kelnerskie": "Waiter notepads",
    "Klejone — Z okładką kredową 170 g": "Glued — with 170 gsm coated cover",
    "Klejone — Bez okładki": "Glued — without cover",
    "Spiralowane — Z okładką kredową 170 g": "Spiral-bound — with 170 gsm coated cover",

    "Format": "Format",
    "Własny wymiar": "Custom size",
    "Szerokość plakatu [cm]": "Poster width [cm]",
    "Wysokość plakatu [cm]": "Poster height [cm]",
    "Szerokość plakatu": "Poster width",
    "Wysokość plakatu": "Poster height",
    "Szerokość i wysokość plakatu muszą być większe od zera.": "The poster width and height must be greater than zero.",
    "Brak cennika dla wybranego plakatu.": "No price list is available for the selected poster.",
    "Brak cennika dla wybranego rodzaju plakatu.": "No price list is available for the selected poster printing method.",
    "Podany wymiar plakatu nie mieści się w żadnym formacie dostępnym dla wybranego rodzaju druku.": "The entered poster size does not fit any format available for the selected printing method.",
    "Własny wymiar jest liczony jak najmniejszy standardowy format, w którym mieści się cały plakat, również po obróceniu.": "A custom size is billed as the smallest standard format that contains the entire poster, including when rotated.",
    "Rodzaj druku": "Print type",
    "Wykończenie": "Finish",
    "Zadruk": "Printing sides",
    "Nakład": "Quantity",
    "Oblicz cenę": "Calculate price",
    "Cyfrowy 24h": "Digital 24h",
    "Cyfrowy": "Digital",
    "Offsetowy": "Offset",
    "Jednostronne": "Single-sided",
    "Dwustronne": "Double-sided",
    "Jednostronny": "Single-sided",
    "Dwustronny": "Double-sided",
    "Papier 130 g, kolor dwustronny": "130 gsm paper, full colour on both sides",
    "Rodzaj ulotki": "Flyer type",
    "Realizacja standardowa: 24h": "Standard turnaround: 24h",
    "Materiał": "Material",
    "Materiały": "Materials",
    "Materiały reklamowe": "Advertising materials",
    "Szerokość [cm]": "Width [cm]",
    "Wysokość [cm]": "Height [cm]",
    "Ilość sztuk": "Quantity",
    "Krój": "Cut",
    "Cena brutto za sztukę": "Gross price per piece",
    "Wartość zmienia się co 10 cm. Wpisaną liczbę zaokrąglamy w górę do pełnych 10 cm.": "The value changes in 10 cm steps. A number you type is rounded up to the next full 10 cm.",
    "Wybierz krój": "Choose a cut",
    "Męska": "Men's",
    "Damska": "Women's",
    "Dziecięca": "Children's",
    "Norma": "Standard",
    "Zobacz produkt w katalogu Polstar": "View the product in the Polstar catalogue",
    "Kamizelka odblaskowa": "High-visibility vest",
    "Kamizelka odblaskowa Brixton Flash (żółta lub pomarańczowa), rozmiary S–3XL.": "Brixton Flash high-visibility vest (yellow or orange), sizes S–3XL.",
    "Kamizelka odblaskowa Malfini Rimeck HV Bright (żółta lub pomarańczowa), dostępna tylko w rozmiarach M i 2XL.": "Malfini Rimeck HV Bright high-visibility vest (yellow or orange), available only in sizes M and 2XL.",
    "Progi cenowe materiału": "Material price tiers",
    "Powierzchnia": "Area",
    "Cena": "Price",
    "Każda powierzchnia": "Any area",
    "✓ Oczka w standardzie": "✓ Eyelets included",
    "Łączna powierzchnia": "Total area",
    "Cena za m²": "Price per m²",
    "Minimum zamówienia": "Minimum order",
    "Cena bez cięcia": "Price before cutting",
    "Cena jednostkowa bez cięcia": "Unit price before cutting",
    "Łączny obwód cięcia": "Total cutting perimeter",
    "Stawka cięcia ręcznego": "Manual cutting rate",
    "Koszt cięcia ręcznego": "Manual cutting cost",
    "Cięcie ręczne [zł/mb]": "Manual cutting [PLN/linear m]",
    "Doliczaj cięcie ręczne": "Add manual cutting",
    "Cena materiału": "Material price",
    "Cięcie ręczne nie jest doliczane do ceny.": "Manual cutting is not added to the price.",
    "Rodzaj produktu": "Product type",
    "Szerokość jednej sztuki [mm]": "Width of one item [mm]",
    "Wysokość jednej sztuki [mm]": "Height of one item [mm]",
    "Minimalna liczba naklejek": "Minimum number of stickers",
    "Ilość kompletów / sztuk": "Number of sets / items",
    "Progi cenowe": "Price tiers",
    "Długość rozliczeniowa": "Billable length",
    "Naklejek w rzędzie": "Stickers per row",
    "Liczba rzędów": "Number of rows",
    "Łącznie wykonanych naklejek": "Total stickers produced",
    "Dodatkowych naklejek": "Extra stickers",
    "Długość przed zaokrągleniem": "Length before rounding",
    "Cena za mb": "Price per linear metre",
    "Wymiar produkcyjny": "Production size",
    "Cena jednostkowa": "Unit price",
    "Notesy klejone, spiralowane oraz bloczki samokopiujące": "Glued and spiral notepads and NCR pads",
    "Wariant": "Variant",
    "Cennik wybranego wariantu": "Price list for the selected variant",
    "Specyfikacja": "Specification",
    "Liczba bloczków": "Number of pads",
    "Nakład notesów": "Notepad quantity",
    "Papier satynowy 135 g": "135 gsm satin paper",
    "Papier 170 g, kolor jednostronny": "170 gsm paper, full colour on one side",
    "Cena jednostkowa": "Unit price",
    "Roll-up i X-bannery": "Roll-ups and X-banners",
    "Szerokość / format": "Width / format",
    "Cennik brutto za sztukę": "Gross price list per item",
    "Format jest określony w wybranym wariancie.": "The format is specified by the selected variant.",
    "Wysokość roll-upu i wkładu: 200 cm.": "Roll-up and insert height: 200 cm.",
    "Próg ilościowy": "Quantity tier",
    "Od 5 sztuk": "5 or more items",
    "2–4 sztuki": "2–4 items",
    "1 sztuka": "1 item",
    "Grubość płyty": "Board thickness",
    "Sposób wyboru wymiaru": "Size selection method",
    "Format z cennika": "Price-list format",
    "Inny wymiar": "Custom size",
    "Szerokość planszy [cm]": "Board width [cm]",
    "Wysokość planszy [cm]": "Board height [cm]",
    "Cennik plansz z pianki 5 mm": "5 mm foam board price list",
    "Cena brutto": "Gross price",
    "Grubość": "Thickness",
    "Format rozliczeniowy": "Billing format",
    "Sposób rozliczenia": "Billing method",

    "Rodzaj usługi": "Service type",
    "Arkuszowanie 24h": "Imposition 24h",
    "Druk cyfrowy 24h": "Digital printing 24h",
    "Druk cyfrowy": "Digital printing",
    "Ksero i druk": "Copying and printing",
    "Ksero książki": "Book copying",
    "Dla studentów 24h": "For students 24h",
    "Dla studentów": "For students",
    "Skanowanie": "Scanning",
    "Szerokość netto [mm]": "Finished width [mm]",
    "Wysokość netto [mm]": "Finished height [mm]",
    "Liczba gotowych sztuk": "Number of finished items",
    "Papier": "Paper",
    "Arkusz": "Sheet",
    "Automatycznie": "Automatically",
    "Rodzaj papieru": "Paper type",
    "Liczba arkuszy": "Number of sheets",
    "Liczba kartek": "Number of sheets",
    "Liczba kopii": "Number of copies",
    "Liczba stron": "Number of pages",
    "Rodzaj skanowania": "Scan type",
    "Liczba skanowanych stron": "Number of scanned pages",
    "Kolorowy": "Colour",
    "Czarno-biały": "Black and white",
    "Standardowy 80 g": "Standard 80 gsm",
    "Papier kredowy 130 g": "130 gsm coated paper",
    "Papier kredowy 170 g": "170 gsm coated paper",
    "Papier kredowy 250 g": "250 gsm coated paper",
    "Papier kredowy 300 g": "300 gsm coated paper",
    "Papier kredowy 350 g": "350 gsm coated paper",
    "Porównanie SRA4 i SRA3": "SRA4 and SRA3 comparison",
    "Użytków/ark.": "Items/sheet",
    "Arkuszy": "Sheets",
    "Wymiar netto": "Finished size",
    "Wymiar ze spadem": "Size with bleed",
    "Spad": "Bleed",
    "Pole zadruku": "Printable area",
    "Układ": "Layout",
    "Użytków na arkuszu": "Items per sheet",
    "Potrzebne arkusze": "Required sheets",
    "Łącznie wykonanych sztuk": "Total items produced",
    "Dodatkowych sztuk": "Extra items",
    "Próg cenowy druku": "Print price tier",
    "Cena za zamówioną sztukę": "Price per ordered item",
    "Ilość": "Quantity",

    "Koszulki i odzież z nadrukiem": "Printed T-shirts and apparel",
    "Kategoria produktu": "Product category",
    "Model": "Model",
    "Rozmiar produktu": "Product size",
    "Wybierz rozmiar": "Select a size",
    "Wybierz rozmiar produktu.": "Select a product size.",
    "Dostępność wybranego rozmiaru i koloru potwierdzimy po wysłaniu zapytania.": "We will confirm availability of the selected size and colour after receiving your enquiry.",
    "Dziecięcy — podaj w uwagach": "Child size — specify in the notes",
    "Inny — podaj w uwagach": "Other — specify in the notes",
    "Różne rozmiary — podaj w uwagach": "Mixed sizes — specify in the notes",
    "Uniwersalny": "One size",
    "Rozmiar nadruku z przodu": "Front print size",
    "Rozmiar nadruku z tyłu": "Back print size",
    "Rabaty ilościowe": "Quantity discounts",
    "Same nadruki nie podlegają rabatom ilościowym.": "Print-only orders are not eligible for quantity discounts.",
    "Kolory i specyfikacja produktu ↗": "Product colours and specifications ↗",
    "Cena pierwszego nadruku": "First print price",
    "Cena bazowa za sztukę": "Base price per item",
    "Dopłata za drugi nadruk": "Additional charge for second print",
    "Łączna wartość": "Total value",
    "Rabat ilościowy": "Quantity discount",
    "Nie nalicza się": "Not applied",
    "Cena jednostkowa przed rabatem": "Unit price before discount",
    "Wartość przed rabatem": "Value before discount",
    "Rabat": "Discount",
    "Drugi nadruk rozliczony jako": "Second print billed as",
    "Brak nadruku": "No print",
    "Przód": "Front",
    "Tył": "Back",

    "Druk i oprawa prac": "Printing and document binding",
    "Druk cyfrowy A4 oraz oprawa dokumentu": "A4 digital printing and document binding",
    "Tryb druku": "Print mode",
    "Sposób zadruku": "Printing method",
    "Liczba stron jednego dokumentu": "Pages per document",
    "Liczba egzemplarzy": "Number of copies",
    "Rodzaj oprawy": "Binding type",
    "Rozmiar oprawy / spirali": "Binding / coil size",
    "Łączna liczba drukowanych stron": "Total printed pages",
    "Łączna liczba arkuszy": "Total sheets",
    "Koszt druku": "Printing cost",
    "Koszt opraw": "Binding cost",
    "Cena jednego egzemplarza": "Price per copy",
    "Format dokumentu": "Document format",
    "Cennik brutto": "Gross price list",
    "Laminowanie dokumentów folią": "Document lamination with",

    "Sposób wyboru rozmiaru": "Size selection method",
    "Wybierz format z cennika": "Choose a price-list format",
    "Wpisz własny wymiar": "Enter a custom size",
    "Dopasuj do zdjęcia": "Fit to an image or PDF",
    "Ilość obrazów": "Number of canvas prints",
    "Format obrazu": "Canvas size",
    "Proponowany format": "Suggested size",
    "Który bok podajesz?": "Which side are you entering?",
    "Szerokość": "Width",
    "Wysokość": "Height",
    "Wartość boku [cm]": "Side length [cm]",
    "Wybierz zdjęcie, aby dopasować format.": "Select an image to match a size.",
    "Podgląd": "Preview",
    "Dopasowanie rozmiaru": "Size fitting",
    "Proponowane formaty": "Suggested sizes",
    "Podaj jeden bok": "Enter one side",
    "Wybierz plik JPG / PNG / WebP": "Select a JPG / PNG / WebP file",
    "Wybierz plik PDF / JPG / PNG / WebP": "Select a PDF / JPG / PNG / WebP file",
    "Wybierz zdjęcie lub plik PDF, aby dopasować format.": "Select an image or PDF to match a size.",
    "Rozmiar pierwszej strony PDF": "First PDF page size",
    "Szerokość strony PDF [mm]": "PDF page width [mm]",
    "Wysokość strony PDF [mm]": "PDF page height [mm]",
    "Dodano do koszyka wraz z plikiem": "Added to cart with the file",
    "Format cennikowy": "Price-list format",
    "Wymiar rozliczeniowy": "Billing size",
    "Różnica proporcji": "Aspect-ratio difference",
    "Rozdzielczość pliku": "File resolution",

    "Koszyk": "Cart",
    "Koszyk jest pusty.": "Your cart is empty.",
    "Usuń": "Remove",
    "Oblicz ponownie": "Recalculate",
    "Pozycja ze starszej wersji kalkulatora — wymaga ponownego obliczenia.": "Item from an older version of the calculator — it needs to be recalculated.",
    "Jedna pozycja pochodzi ze starszej wersji kalkulatora.": "One item comes from an older version of the calculator.",
    "Część pozycji pochodzi ze starszej wersji kalkulatora.": "Some items come from an older version of the calculator.",
    "Takiej pozycji nie da się wysłać w zamówieniu. Kliknij „Oblicz ponownie” przy oznaczonej pozycji — usuniemy ją z koszyka i otworzymy produkt, żeby wycenić go jeszcze raz.": "An item like this cannot be sent with the order. Click “Recalculate” next to the marked item — we will remove it from the cart and open the product so you can price it again.",
    "Nie można wysłać zamówienia: w koszyku jest pozycja ze starszej wersji kalkulatora. Przy oznaczonej pozycji kliknij „Oblicz ponownie”.": "The order cannot be sent: the cart contains an item from an older version of the calculator. Click “Recalculate” next to the marked item.",
    "Przelicz ponownie pozycję:": "Please recalculate the item:",
    "Usunięto starą pozycję — dodaj produkt ponownie": "Old item removed — please add the product again",
    "Razem brutto": "Gross total",
    "Pobierz koszyk CSV": "Download cart CSV",
    "Wyczyść koszyk": "Clear cart",
    "Formularz zamówienia": "Order enquiry form",
    "Uzupełnij dane i wyślij zapytanie bezpośrednio do Druk24.": "Enter your details and send an enquiry directly to Druk24.",
    "Imię i nazwisko / firma *": "Full name / company *",
    "np. Jan Kowalski / Firma ABC": "e.g. John Smith / ABC Ltd",
    "E-mail *": "Email *",
    "Przed wysłaniem sprawdzimy format adresu i działanie jego domeny pocztowej.": "Before sending, we will check the address format and whether its email domain is working.",
    "Telefon": "Phone",
    "Sposób odbioru": "Collection method",
    "Odbiór osobisty": "Collection in person",
    "Do ustalenia": "To be arranged",
    "Uwagi": "Notes",
    "Termin, sposób pakowania, dodatkowe informacje...": "Deadline, packaging method, additional information...",
    "Załączniki": "Attachments",
    "Dodaj pliki do zapytania": "Add files to the enquiry",
    "PDF, grafiki i pliki projektowe. Maksymalnie 5 plików i 50 MB łącznie, bez limitu rozmiaru pojedynczego pliku.": "PDFs, images and artwork files. Up to 5 files and 50 MB in total, with no per-file size limit.",
    "Nie wybrano plików.": "No files selected.",
    "Usuń plik": "Remove file",
    "Strona internetowa": "Website",
    "Zapoznałem/am się z": "I have read the",
    "polityką prywatności": "privacy policy",
    "i zgadzam się na kontakt w sprawie tej wyceny. *": "and agree to be contacted about this quote. *",
    "Wyślij zamówienie do Druk24": "Send enquiry to Druk24",
    "Tekst wiadomości do ręcznego skopiowania": "Message text for manual copying",
    "Temat wiadomości": "Message subject",
    "Treść wiadomości": "Message body",
    "Kopiuj": "Copy",
    "Dodaj do koszyka": "Add to cart",
    "Dodano do koszyka": "Added to cart",
    "Wysyłanie…": "Sending…",
    "Sprawdzanie adresu e-mail i wysyłanie wiadomości…": "Checking the email address and sending the message…",
    "Wysłano zamówienie": "Enquiry sent",
    "Skopiowano do schowka": "Copied to clipboard",

    "Edycja cen": "Price editor",
    "Zapis cen bezpośrednio na serwerze": "Save prices directly to the server",
    "Panel administracyjny": "Administration panel",
    "Hasło": "Password",
    "Otwórz edycję cen": "Open price editor",
    "Otwórz edycję wyszukiwarki": "Open search editor",
    "Nieprawidłowe hasło.": "Incorrect password.",
    "Wyszukaj kategorię lub cenę": "Search for a category or price",
    "Wyszukaj kategorię": "Search for a category",
    "Zapisz ceny na serwerze": "Save prices to server",
    "Zastosuj tylko w tej przeglądarce": "Apply only in this browser",
    "Pobierz prices.json": "Download prices.json",
    "Wczytaj prices.json": "Load prices.json",
    "Wczytaj aktualne ceny z serwera": "Load current prices from server",
    "Zablokuj panel": "Lock panel",
    "Dodawaj własne frazy i określenia klientów": "Add your own customer phrases and terms",
    "Zapisz i zastosuj": "Save and apply",
    "Pobierz search-terms.json": "Download search-terms.json",
    "Wczytaj search-terms.json": "Load search-terms.json",
    "Przywróć słownik z serwera": "Restore dictionary from server",
    "Jedna fraza w każdym wierszu. Możesz dodawać nazwy potoczne, odmiany i typowe literówki.": "Enter one phrase per line. You may add colloquial names, inflections and common misspellings.",

    "Sekret Druk24": "Druk24 secret",
    "Skrzynka zniżek Druk24": "Druk24 discount case",
    "Otwieranie działa jak losowanie skrzynki. Każda próba zużywa 1 klucz, a wylosowana nagroda zwiększa Twoją zniżkę.": "Opening works like a case draw. Each attempt uses 1 key and the prize increases your discount.",
    "Stan gry": "Game status",
    "Klucze": "Keys",
    "1 otwarcie = 1 klucz": "1 opening = 1 key",
    "Zdobyta zniżka": "Discount won",
    "Losowanie nagrody": "Prize draw",
    "Użyj klucza": "Use a key",
    "Nowa runda — 5 kluczy": "New round — 5 keys",
    "Masz 5 kluczy. Otwórz pierwszą skrzynkę.": "You have 5 keys. Open the first case.",
    "Kopiuj wynik": "Copy result",
    "Wylosowano": "You won",
    "Grafiki, nazwy, zniżki i szanse ustawisz w": "Set images, names, discounts and odds in",
    "Wynik easter egga wymaga potwierdzenia przy składaniu zamówienia.": "The easter egg result must be confirmed when placing the order.",
    "Zamknij skrzynkę": "Close case",
    "Skrzynka się otwiera...": "The case is opening...",

    "Baner powlekany 510g": "510 gsm coated banner",
    "Baner siatka mesh": "Mesh banner",
    "Folia mat": "Matte self-adhesive film",
    "Folia błysk": "Gloss self-adhesive film",
    "Folia + laminat": "Film + laminate",
    "Folia OWH": "One Way Vision film",
    "Folia transparentna": "Transparent film",
    "Folia do podświetleń": "Backlit film",
    "Folia podłogowa": "Floor film",
    "Folia z transferem": "Film with transfer tape",
    "Folia z nadrukiem + PCV": "Printed film + PVC",
    "Plansza pianka 5 mm": "5 mm foam board",
    "Naklejki, etykiety": "Stickers and labels",
    "Naklejki laminowane": "Laminated stickers",
    "Magnesy reklamowe": "Advertising magnets",
    "Komplet naklejek taxi": "Taxi sticker set",
    "Komplet magnesy + naklejki taxi": "Taxi magnets + sticker set",
    "Identyfikator taxi": "Taxi identification sticker",
    "Cennik taxi – 2 sztuki": "Taxi price list – 2 items",
    "Notesy klejone": "Glued notepads",
    "Notesy spiralowane": "Spiral notepads",
    "Bloczki samokopiujące": "NCR pads",
    "Biuwary": "Desk pads",
    "Bez okładki": "Without cover",
    "Z okładką kredową 170 g": "With 170 gsm coated cover",
    "Oryginał + 1 kopia": "Original + 1 copy",
    "Roll-up Standard": "Roll-up Standard",
    "Roll-up Standard Black": "Roll-up Standard Black",
    "Roll-up Exclusive („łezka”)": "Roll-up Exclusive (teardrop)",
    "Wkład z wymianą": "Replacement insert with fitting",
    "X-baner": "X-banner",
    "Wielkoformatowy 24h": "Large-format 24h",
    "Sam nadruk": "Print only",
    "Koszulki bawełniane": "Cotton T-shirts",
    "Koszulki poliestrowe": "Polyester T-shirts",
    "Koszulki polo": "Polo shirts",
    "Bluzy": "Sweatshirts",
    "Torby bawełniane": "Cotton bags",
    "Worki bawełniane": "Cotton drawstring bags",
    "Czapki": "Caps",
    "Kamizelki odblaskowe": "High-visibility vests",
    "Nadruk na odzieży klienta": "Printing on customer-supplied apparel",
    "Cena samego nadruku bez odzieży": "Print price without apparel",
    "Brak": "None",
    "Nadruk standardowy": "Standard print",
    "Do 10x15 cm": "Up to 10×15 cm",
    "Do 20x30 cm": "Up to 20×30 cm",
    "Do 35x40 cm": "Up to 35×40 cm",
    "Nadruk 20x30 cm": "20×30 cm print",
    "Bindowanie – spirala metalowa": "Wire coil binding",
    "Bindowanie – spirala plastikowa": "Plastic coil binding",
    "Oprawa kanałowa twarda A4": "A4 hard channel binding",
    "Oprawa miękka zaciskowa": "Soft clamp binding",
    "Płótno": "Canvas",
    "Grube płótno poliestrowe na drewnianym blejtramie": "Heavy polyester canvas on a wooden stretcher frame",
    "Automatyczne": "Automatic",
    "Ręczne": "Manual",
    "Folia Soft Touch lub błysk": "Soft Touch or gloss lamination",
    "Foliowane błysk lub Soft Touch": "Gloss or Soft Touch laminated",
    "Złocenie lub srebrzenie + Soft Touch": "Gold or silver foil + Soft Touch",
    "Składane": "Folded",
    "Sztuka to jeden egzemplarz całego dokumentu. Cena druku liczona jest od łącznej liczby stron (strony × sztuki), druk dwustronny mieści 2 strony na jednym arkuszu. Papier i foliowanie liczone są od liczby arkuszy, a każda sztuka dostaje własną oprawę. Bindowanie i foliowanie rozwijasz poniżej: bindowanie jest dostępne tylko dla papieru 80 g (rozmiar oprawy dobieramy automatycznie do liczby kartek w jednej sztuce), foliowanie tylko dla papieru od 250 g i od 5 sztuk. Format A3 kosztuje 2 razy więcej niż A4.": "One piece is one copy of the whole document. The print price is based on the total number of pages (pages × pieces); double-sided printing puts 2 pages on one sheet. Paper and lamination are based on the number of sheets, and every piece gets its own binding. Expand binding and lamination below: binding is available only for 80 gsm paper (the binding size is chosen automatically from the number of sheets in one piece), lamination only for paper from 250 g and from 5 pieces. A3 costs twice as much as A4.",
    "Łącznie stron": "Total pages",
    "Sztuka to jeden egzemplarz całego dokumentu.": "One piece is one copy of the whole document.",
    "Każda sztuka dostaje własną oprawę.": "Every piece gets its own binding.",
    "Najpierw wybierz rodzaj oprawy.": "Choose the binding type first.",
    "Foliowanie": "Lamination",
    "Foliowanie – cena": "Lamination price",
    "Rodzaj folii": "Lamination type",
    "Mat": "Matte",
    "Tylko kreda od 250 g": "Coated paper 250 g and up only",
    "Od 5 sztuk": "From 5 pieces",
    "Foliowanie robimy od 5 sztuk. Zwiększ ilość sztuk, żeby wybrać folię.": "We laminate from 5 pieces. Increase the quantity to choose a film.",
    "Foliowanie jest dostępne od 5 sztuk.": "Lamination is available from 5 pieces.",
    "Tylko dla papieru od 250 g": "Only for paper from 250 g",
    "Tylko dla papieru 80 g": "Only for 80 gsm paper",
    "Foliowanie jest dostępne tylko dla papieru od 250 g.": "Lamination is available only for paper from 250 g.",
    "Bindowanie i oprawy są dostępne tylko dla papieru 80 g.": "Binding is available only for 80 gsm paper.",
    "Dostępne tylko dla papieru 80 g.": "Available only for 80 gsm paper.",
    "Wpisz liczbę stron.": "Enter the number of pages.",
    "Foliowanie jest dostępne tylko dla papieru kredowego 250 g i grubszego.": "Lamination is available only for coated paper of 250 g and heavier.",
    "Satyna": "Satin",
    "Z folią soft skin": "With soft-skin film",
    "Z folią błysk": "With gloss film",
    "Z folią mat": "With matt film",
    "z folią soft skin": "with soft-skin film",
    "z folią błysk": "with gloss film",
    "z folią mat": "with matt film",
    "Błysk": "Gloss",
    "Bindowanie i oprawy": "Binding",
    "Oprawa – cena": "Binding price",
    "Druk i papier": "Print and paper",
    "Ile stron potrzebujesz?": "How many pages do you need?",
    "Np. 40 str.": "E.g. 40 pages",
    "Szerokość jednej sztuki [cm]": "Width of one item [cm]",
    "Wysokość jednej sztuki [cm]": "Height of one item [cm]",
    "Maksymalny wymiar: 160 × 300 cm, również po obróceniu.": "Maximum size: 160 × 300 cm, including when rotated.",
    "Maksymalny wymiar: 100 × 140 cm, również po obróceniu.": "Maximum size: 100 × 140 cm, including when rotated.",
    "Maksymalny wymiar pianki to 100 × 140 cm, również po obróceniu.": "The maximum foam board size is 100 × 140 cm, including when rotated.",
    "Maksymalny wymiar PCV to 160 × 300 cm, również po obróceniu.": "The maximum PVC board size is 160 × 300 cm, including when rotated.",
    "Maksymalna szerokość: 160 cm.": "Maximum width: 160 cm.",
    "Minimalna szerokość baneru to 30 cm.": "The minimum banner width is 30 cm.",
    "Maksymalna szerokość baneru lub folii to 160 cm.": "The maximum banner or film width is 160 cm.",
    "Cennik dla grubości": "Price list for thickness",
    "A6 i mniejsze": "A6 and smaller",
    "100% bawełna 145 g, dopasowany krój ze szwami bocznymi, wykończenie silikonowe, krój męski, damski i dziecięcy.": "100% cotton, 145 gsm, fitted cut with side seams, silicone finish, men's, women's and children's styles.",
    "100% bawełna 160 g, bez szwów bocznych, wykończenie silikonowe, krój męski, damski i dziecięcy.": "100% cotton, 160 gsm, tubular construction, silicone finish, men's, women's and children's styles.",
    "100% bawełna 180 g, ze szwami bocznymi, wykończenie silikonowe, krój slim-fit z dekoltem w serek, damski i męski.": "100% cotton, 180 gsm, side seams, silicone finish, slim fit with V-neck, women's and men's styles.",
    "100% bawełna 200 g, bez szwów bocznych, wykończenie silikonowe, krój unisex oversize.": "100% cotton, 200 gsm, tubular construction, silicone finish, unisex oversized cut.",
    "100% bawełna, 170 g, rozporki na końcach bocznych szwów, krój męski i damski.": "100% cotton, 170 gsm, side slits, men's and women's styles.",
    "100% bawełna, 180 g, krój z bocznymi szwami, krój męski i damski.": "100% cotton, 180 gsm, side-seam construction, men's and women's styles.",
    "100% mikropoliester 140 g, ze szwami bocznymi, szybkoschnący materiał, krój męski i damski.": "100% micro-polyester, 140 gsm, side seams, quick-drying fabric, men's and women's styles.",
    "100% poliester 130 g, ze szwami bocznymi, gładki i szybkoschnący materiał, luźniejszy krój unisex.": "100% polyester, 130 gsm, side seams, smooth quick-drying fabric, relaxed unisex cut.",
    "100% poliester 150 g, ze szwami bocznymi, szybkoschnący materiał, krój męski, damski i dziecięcy.": "100% polyester, 150 gsm, side seams, quick-drying fabric, men's, women's and children's styles.",
    "65% bawełna, 35% poliester, 200 g, z bocznymi szwami, wykończenie silikonowe, krój męski, damski i dziecięcy.": "65% cotton, 35% polyester, 200 gsm, side seams, silicone finish, men's, women's and children's styles.",
    "Okładka kredowa 170 g, środek offset 80 g, druk jednostronny, 50 kart": "170 gsm coated cover, 80 gsm offset-paper inner pages, single-sided printing, 50 sheets",
    "Bez okładki, środek offset 80 g, druk jednostronny, 50 kart": "No cover, 80 gsm offset-paper inner pages, single-sided printing, 50 sheets",
    "Oryginał + 1 kopia, 50 kompletów w bloczku": "Original + 1 copy, 50 sets per pad",
    "Kalendarz biurkowy z podkładką kartonową, 52 karty, papier offsetowy 80 g, druk jednostronny": "Desk calendar with cardboard backing, 52 sheets, 80 gsm offset paper, single-sided printing",
    "Grube płótno poliestrowe na drewnianym blejtramie": "Heavy polyester canvas on a wooden stretcher frame",
    "Laminowanie dokumentów folią": "Document lamination with",
    "zakres boków:": "side range:",
    "również po obróceniu": "including when rotated",
    "Zamówienie z kalkulatora Druk24": "Enquiry from the Druk24 calculator",
    "Dzień dobry,": "Hello,",
    "proszę o realizację poniższego zamówienia:": "please review the following order enquiry:",
    "Dane zamawiającego:": "Customer details:",
    "Imię i nazwisko / firma:": "Full name / company:",
    "Sposób odbioru:": "Collection method:",
    "Uwagi do zamówienia:": "Order notes:",
    "Proszę o potwierdzenie ceny, terminu realizacji oraz sposobu przekazania plików.": "Please confirm the price, turnaround time and file delivery method.",
    "Pozdrawiam,": "Kind regards,",
    "RAZEM BRUTTO:": "GROSS TOTAL:",
    "Bawełniany worko-plecak z nadrukiem około 20x30 cm": "Cotton drawstring backpack with an approximately 20×30 cm print",
    "Czapka typu bejsbolówka lub raperka": "Baseball or trucker cap",
    "Czapka raperka Malfini RAP 5P (snapback, płaski daszek). Szczegóły i kolor uzgodnimy mailowo.": "Malfini RAP 5P rapper-style snapback cap (flat peak). We will confirm details and colour by email.",
    "Czapka raperka (snapback)": "Rapper-style cap (snapback)",
    "Czapka dziecięca z daszkiem, fason klasyczny (bejsbolówka), Malfini 6P Kids. Szczegóły i kolor uzgodnimy mailowo.": "Children's peaked cap, classic baseball style, Malfini 6P Kids. We will confirm details and colour by email.",
    "Czapka z daszkiem, fason klasyczny (bejsbolówka). Szczegóły i kolor uzgodnimy mailowo.": "Peaked cap, classic baseball style. We will confirm details and colour by email.",
    "Czerwień purpurowa": "Magenta red",
    "Siwoszary melanż": "Grey marl",
    "Gruba bluza unisex z mieszanki bawełny i poliestru": "Heavy unisex cotton-polyester sweatshirt",
    "Kolor żółty lub pomarańczowy, rozmiary S-3XL": "Yellow or orange, sizes S–3XL",
    "Wybierz nadruk z przodu, z tyłu lub po obu stronach.": "Choose a front print, back print, or printing on both sides.",
    "Papier satynowy 135 g. Maksymalny nakład wielkoformatowy: 30 sztuk.": "135 gsm satin paper. Maximum large-format quantity: 30 items.",
    "Pianki są rozliczane wyłącznie na pełne sztuki.": "Foam boards are billed as complete items only.",
    "Pianki są rozliczane wyłącznie na pełne sztuki, a cena za sztukę zależy od liczby zamówionych plansz (cennik poniżej).": "Foam boards are billed in whole pieces only, and the price per piece depends on the number of boards ordered (see the price list below).",
    "Własny wymiar jest liczony jak najmniejszy format z cennika, w którym mieści się cała plansza, również po obróceniu; większe wymiary wymagają kontaktu.": "A custom size is billed as the smallest price-list format that contains the entire board, including when rotated; larger sizes require contacting us.",
    "Własny nakład: od 1 do 100 sztuk.": "Custom quantity: from 1 to 100 items.",
    "Wpisz liczbę plansz": "Enter the number of boards",
    "Wpisz poprawną ilość": "Enter a valid quantity",
    "Inne wymiary mieszczące się w formatach cennikowych są rozliczane według najmniejszego pasującego formatu; większe wymagają kontaktu.": "Other sizes fitting within listed formats are billed using the smallest matching format; larger sizes require direct contact.",
    "Kalkulator dodaje 3 mm spadu z każdej strony, uwzględnia 3 mm marginesu arkusza i porównuje układ na SRA4 oraz SRA3. Cena korzysta z aktualnego cennika druku cyfrowego.": "The calculator adds 3 mm bleed on each side, includes a 3 mm sheet margin, and compares layouts on SRA4 and SRA3. The price uses the current digital printing price list.",
    "Cena jest naliczana za każdą kopiowaną stronę.": "The price is calculated for every copied page.",
    "Cena jest taka sama dla skanów czarno-białych i kolorowych.": "The price is the same for black-and-white and colour scans.",
    "Frazy zapisane w panelu działają od razu w tej przeglądarce. Aby opublikować je dla wszystkich, pobierz search-terms.json i podmień plik data/search-terms.json na serwerze lub GitHubie.": "Phrases saved in the panel work immediately in this browser. To publish them for everyone, download search-terms.json and replace data/search-terms.json on the server or GitHub.",
    "Używany jest słownik z serwera": "The server dictionary is in use",
    "Używany jest słownik zapisany w tej przeglądarce": "The dictionary saved in this browser is in use",
    "Z okładką kredową 170 g": "With a 170 gsm coated cover",
    "Kolor dwustronny": "Full colour, double-sided",
    "Próg cenowy": "Price tier",
    "Cennik:": "Price list:",
    "Najlepsze dopasowanie": "Best match",
    "Szybko · druk cyfrowy": "Fast · digital printing",
    "Ekonomicznie · druk offsetowy": "Economical · offset printing",
    "Orientacyjnie 24–48 h": "Approx. 24–48 h",
    "Orientacyjnie 3–5 dni roboczych": "Approx. 3–5 business days",
    "Druk wielkoformatowy": "Large-format printing",
    "Formaty A2–B0 · już od 1 szt.": "Formats A2–B0 · from 1 pc",
    "+ Własna ilość": "+ Custom quantity",
    "✓ Własna ilość": "✓ Custom quantity",
    "Dostępność wybranego rozmiaru i koloru potwierdzimy po wysłaniu zamówienia.": "We confirm the availability of the selected size and colour after you send the order.",
  }));

  // 0.26.5v: uzupełnienia i poprawki tłumaczenia angielskiego — strona startowa, koszyk i formularz zamówienia, działy katalogowe,
  // opisy produktów. Brakujące wcześniej teksty wpadały do zamiany pojedynczych słów i wychodziły pomieszane (np. „Zamów printing”).
  Object.entries({
    "Koperty, teczki i papier firmowy": "Envelopes, folders and letterhead paper",
    "Kalendarze": "Calendars",
    "Banery": "Banners",
    "Koszulki": "T-shirts",
    "Naklejki": "Stickers",
    "PCV i plansze": "PVC and boards",
    "BEZ AI": "NO AI",
    "ZAMÓWIENIA ONLINE": "ONLINE ORDERS",
    "Zamów druk": "Order printing",
    "Zamów online": "Order online",
    "Kalkulatory online": "Online price calculators",
    "Generator banerów": "Banner generator",
    "Generator wizytówek": "Business card generator",
    "Dobierz produkt według zastosowania": "Pick a product by how you will use it",
    "Dobierz produkt do zastosowania": "Pick a product by how you will use it",
    "Nie wiem, czego potrzebuję": "I'm not sure what I need",
    "Uruchom asystenta zamówień": "Start the order assistant",
    "Albo wpisz wszystko jednym zdaniem": "Or describe everything in one sentence",
    "Wpisz produkt, np. ulotki, wizytówki, plakaty…": "Enter a product, e.g. flyers, business cards, posters…",
    "Wpisz produkt lub do czego go potrzebujesz…": "Enter a product or what you need it for…",
    "Wyszukaj produkt po nazwie. Jeśli nie znasz parametrów, skorzystaj z asystenta na dole strony.": "Search for a product by name. If you are not sure about the options, use the assistant at the bottom of the page.",
    "Wybierz produkt, sprawdź cenę i dodaj go do koszyka. Jeśli potrzebujesz pomocy z parametrami, skorzystaj z asystenta.": "Choose a product, check the price and add it to your cart. If you need help with the options, use the assistant.",
    "Od razu widzisz wyliczoną cenę, do potwierdzenia przez drukarnię": "You see the calculated price right away; the print shop confirms it",
    "Zamówienie wymaga akceptacji drukarni": "The order needs the print shop's approval",
    "Przesłanie zamówienia nie jest zakupem ani rozpoczęciem produkcji. Drukarnia potwierdzi cenę i termin realizacji.": "Submitting an order is not a purchase and does not start production. The print shop will confirm the price and lead time.",
    "Bez obowiązku zapłaty": "No obligation to pay",
    "Weryfikacja przez drukarnię": "Checked by the print shop",
    "Ceny brutto": "Gross prices",
    "Szybki dostęp": "Quick access",
    "Najważniejsze informacje": "Key information",
    "W godzinach pracy drukarni": "During print shop opening hours",
    "Wymaga potwierdzenia drukarni.": "Needs confirmation from the print shop.",
    "Dla firm": "For business",
    "Branżowe": "Industry",
    "Branżowe i wydarzenia": "Industry and events",
    "Reklama i wielki format": "Advertising and large format",
    "A4–B0, także wielki format": "A4–B0, including large format",
    "A6, A5, DL i składane": "A6, A5, DL and folded",
    "Oprawy kanałowe, miękkie i bindowanie": "Channel, softcover and spiral binding",
    "Ścienne, listwowane, biuwary i piramidki": "Wall, strip-bound, desk pad and pyramid calendars",
    "Kalendarze ścienne, listwowane, biuwary i piramidki": "Wall, strip-bound, desk pad and pyramid calendars",
    "Menu, podkładki, prezentery i notesy": "Menus, tray liners, table presenters and notepads",
    "Zaproszenia, plany stołów i dekoracje": "Invitations, seating plans and decorations",
    "Systemy wystawiennicze i wymiana wkładów": "Display systems and replacement graphics",
    "Komplet materiałów dla biur, agentów i deweloperów": "A full set of materials for offices, agents and developers",
    "Materiały firmowe, korespondencja i prezentacja ofert": "Company materials, correspondence and presentation of offers",
    "A4/A3, kolor, mono i arkuszowanie": "A4/A3, colour, mono and sheet layouts",
    "Notesy klejone, spiralowane i NCR": "Glued and spiral notepads and NCR pads",
    "Koszulki, polo, bluzy i sam nadruk": "T-shirts, polo shirts, hoodies and print only",
    "Naklejki, etykiety i magnesy reklamowe": "Stickers, labels and promotional magnets",
    "Sztywne plansze reklamowe i ekspozycyjne": "Rigid advertising and display boards",
    "Banery, folie, laminat i OWH": "Banners, films, laminate and OWH",
    "Tablice PCV, plansze i banery": "PVC boards, display boards and banners",
    "Gotowe formaty i własny wymiar": "Standard formats and custom size",
    "Wizytówki cyfrowe i offsetowe": "Digital and offset business cards",
    "Druk cyfrowy i ksero": "Digital printing and copying",
    "Folia i OWH": "Film and OWH",
    "Technologia druku": "Printing technology",
    "szybko i wygodnie": "quick and convenient",
    "Obraz na płótnie": "Canvas print",
    "np. „200 ulotek A5”": "e.g. “200 A5 flyers”",
    "BRANŻOWE · NIERUCHOMOŚCI": "INDUSTRY · REAL ESTATE",
    "Wszystko, czego potrzebujesz do prezentacji i oznakowania ofert": "Everything you need to present and promote your listings",
    "Ta kategoria zbiera w jednym miejscu najczęściej zamawiane materiały dla branży nieruchomości. Ceny są pobierane z tych samych kalkulatorów co w pozostałych częściach sklepu online.": "This category brings together, in one place, the materials the real-estate industry orders most often. Prices come from the same calculators as in the rest of the the online shop.",
    "Dodaj wybrane produkty do jednego zamówienia. Nie tworzę osobnego cennika dla branży nieruchomości — każda pozycja korzysta z aktualnej ceny właściwego kalkulatora.": "Add the selected products to a single order. There is no separate price list for the real-estate industry — every item uses the current price from the relevant calculator.",
    "Dla agentów, pośredników, biur sprzedaży i deweloperów.": "For agents, brokers, sales offices and developers.",
    "Oferty mieszkań, inwestycji, dni otwarte, skup i sprzedaż nieruchomości.": "Flat listings, developments, open days, property purchase and sale.",
    "Oznakowanie ofert, inwestycji, lokali i nieruchomości na sprzedaż lub wynajem.": "Signage for listings, developments, premises and properties for sale or rent.",
    "Spójna korespondencja firmowa, oferty, pisma i dokumenty dla klientów.": "Consistent company correspondence, offers, letters and client documents.",
    "Do przekazywania ofert, umów, prezentacji inwestycji i dokumentów klienta.": "For handing over offers, contracts, project presentations and client documents.",
    "Grafika na witryny biur, szyby i powierzchnie reklamowe.": "Graphics for office windows, glass and advertising surfaces.",
    "Wybierz teczki": "Choose folders",
    "Wybierz ulotki": "Choose flyers",
    "Wybierz wizytówki": "Choose business cards",
    "Wybierz folię OWH": "Choose OWH film",
    "Wybierz papier firmowy": "Choose letterhead paper",
    "✓ Aktualne ceny brutto": "✓ Current gross prices",
    "✓ Jedno wspólne zamówienie": "✓ One shared order",
    "✓ Możesz łączyć kilka produktów": "✓ You can combine several products",
    "Twoje zamówienie": "Your order",
    "Twoje zamówienie i formularz zapytania": "Your order and enquiry form",
    "Podsumowanie Twojego zamówienia": "Summary of your order",
    "Dodaj produkt, aby przygotować zapytanie": "Add a product to prepare your enquiry",
    "Zobacz koszyk": "View cart",
    "Przejdź do koszyka": "Go to cart",
    "Wybrane produkty": "Selected products",
    "Produkty w zamówieniu": "Products in the order",
    "Pliki do zapytania": "Files for the enquiry",
    "Wyczyść zamówienie": "Clear order",
    "Zapisz na później": "Save for later",
    "Udostępnij to zamówienie": "Share this order",
    "Utwórz link do zamówienia": "Create an order link",
    "Utwórz prywatny link do tej konfiguracji. Link nie zawiera danych kontaktowych ani załączników.": "Create a private link to this configuration. The link does not contain contact details or attachments.",
    "Nie udało się utworzyć linku do koszyka.": "Could not create a link to the cart.",
    "Podsumowanie kosztów": "Cost summary",
    "PODSUMOWANIE ZAMÓWIENIA": "ORDER SUMMARY",
    "Sprawdź produkty i prześlij zamówienie do drukarni. Realizacja wymaga jej potwierdzenia wraz z terminem.": "Check your products and send the order to the print shop. Production needs its confirmation together with the lead time.",
    "RAZEM BRUTTO": "TOTAL INCL. VAT",
    "Aktualna cena brutto": "Current gross price",
    "Podaj kontakt, żebyśmy mogli potwierdzić termin, dostępność i realizację.": "Give us your contact details so we can confirm the lead time, availability and fulfilment.",
    "Podaj dane kontaktowe, opcjonalnie dodaj pliki i prześlij zamówienie do Druk24.": "Enter your contact details, optionally add files and send the order to Druk24.",
    "Na ten adres wyślemy potwierdzenie otrzymania zapytania.": "We will send a confirmation that we received your enquiry to this address.",
    "np. kontakt@firma.pl": "e.g. contact@company.com",
    "Ulica, numer budynku/lokalu, Szczecin": "Street, building/flat number, Szczecin",
    "Adres dostawy w Szczecinie *": "Delivery address in Szczecin *",
    "Adres dostawy:": "Delivery address:",
    "Dostawa:": "Delivery:",
    "Sposób odbioru / dostawy": "Collection / delivery method",
    "Dostawa na terenie Szczecina": "Delivery within Szczecin",
    "Dostawa w Szczecinie — GRATIS": "Delivery in Szczecin — FREE",
    "Wysyłka kurierska (do ustalenia)": "Courier shipping (to be agreed)",
    "Dostawa na terenie Szczecina: 20 zł, bezpłatnie przy wartości produktów od 300 zł. Wysyłka kurierska możliwa po uzgodnieniu kosztów z drukarnią.": "Delivery within Szczecin: PLN 20, free for products worth PLN 300 or more. Courier shipping is possible once the cost is agreed with the print shop.",
    "Darmowa dostawa obowiązuje od 300 zł wartości produktów.": "Free delivery applies to products worth PLN 300 or more.",
    "Cena i termin wymagają potwierdzenia drukarni.": "The price and lead time need confirmation from the print shop.",
    "Ostateczna cena i termin po potwierdzeniu przez drukarnię.": "The final price and lead time are confirmed by the print shop.",
    "Termin realizacji do potwierdzenia przez drukarnię.": "Lead time to be confirmed by the print shop.",
    "To nie jest zakup. Realizacja rozpocznie się dopiero po potwierdzeniu ceny i terminu przez drukarnię oraz Twojej akceptacji.": "This is not a purchase. Production starts only after the print shop confirms the price and lead time and you accept them.",
    "Samo wysłanie nie powoduje obowiązku zapłaty. Drukarnia potwierdzi cenę i termin przed realizacją.": "Sending the order does not oblige you to pay. The print shop will confirm the price and lead time before production.",
    "Etapy przesyłania zamówienia": "Order submission steps",
    "Wykorzystanie limitu załączników": "Attachment limit used",
    "Wybierz pliki lub przeciągnij je tutaj": "Choose files or drag them here",
    "lub ZIP. Możesz wybrać kilka plików jednocześnie.": "or ZIP. You can choose several files at once.",
    "Limit: 5 plików, łącznie do 50 MB. Miniatury i kontrola zdjęć działają lokalnie — wysyłka nastąpi dopiero po kliknięciu „Wyślij zamówienie”.": "Limit: 5 files, 50 MB in total. Thumbnails and image checks run locally — nothing is sent until you click “Send order”.",
    "Nie dodano plików. Nie masz pliku pod ręką? Wybierz „Zamów teraz, pliki doślesz później”.": "No files added. Do not have the file at hand? Choose “Order now, send the files later”.",
    "Dodaj plik teraz": "Add the file now",
    "Sprawdzimy go bezpłatnie przed drukiem.": "We will check it for free before printing.",
    "Zamów teraz, pliki doślesz później": "Order now, send the files later",
    "Plik wyślesz e-mailem po złożeniu zamówienia.": "You will email the file after placing the order.",
    "Dodane wcześniej pliki nie zostaną wysłane z tym zamówieniem. Wybierz „Dodaj plik teraz”, jeśli chcesz je wysłać.": "Files added earlier will not be sent with this order. Choose “Add the file now” if you want to send them.",
    "Możesz dodać projekt, ale nie jest to wymagane do przesłania zamówienia.": "You can add your artwork, but it is not required to submit the order.",
    "Plik do druku (teraz lub później)": "Print file (now or later)",
    "Plik do druku": "Print file",
    "Plik nie jest potrzebny do złożenia zamówienia. Możesz dodać go teraz albo dosłać później.": "A file is not needed to place the order. You can add it now or send it later.",
    "Kiedy przekażesz plik?": "When will you send the file?",
    "Nie musisz dodawać pliku teraz. Każdy plik bezpłatnie sprawdzimy przed drukiem.": "You do not have to add a file now. We check every file for free before printing.",
    "Podaj dane kontaktowe i prześlij zamówienie do Druk24. Plik możesz dodać teraz albo dosłać później, a każdy plik bezpłatnie sprawdzimy przed drukiem.": "Enter your contact details and send the order to Druk24. You can add the file now or send it later, and we check every file for free before printing.",
    "Plik do druku: dośle później.": "Print file: will be sent later.",
    "Proszę o potwierdzenie ceny i terminu realizacji oraz o bezpłatne sprawdzenie plików przed drukiem.": "Please confirm the price and turnaround time and check the files for free before printing.",
    "Proszę o potwierdzenie ceny i terminu realizacji. Plik prześlę później, proszę o bezpłatne sprawdzenie go przed drukiem.": "Please confirm the price and turnaround time. I will send the file later; please check it for free before printing.",
    "Plik prześlij później: odpowiedz na e-mail z potwierdzeniem i podaj numer zgłoszenia. Bezpłatnie sprawdzimy go przed drukiem.": "Send the file later: reply to the confirmation email and include the order number. We will check it for free before printing.",
    "Przesłane pliki bezpłatnie sprawdzimy przed drukiem.": "We will check the files you sent for free before printing.",
    "i zgadzam się na kontakt w sprawie tego zamówienia. *": "and I agree to be contacted about this order. *",
    "Wróć na stronę główną sklepu online": "Back to the online shop home page",
    "Zamówienie do potwierdzenia — Druk24": "Order for confirmation — Druk24",
    "przesyłam zamówienie do weryfikacji w drukarni Druk24:": "I am sending an order for verification by the Druk24 print shop:",
    "PRODUKTY BRUTTO:": "PRODUCTS (GROSS):",
    "RAZEM Z DOSTAWĄ:": "TOTAL WITH DELIVERY:",
    "Pobierz CSV": "Download CSV",
    "Sprawdzanie…": "Checking…",
    "Opis zamówienia do kreatora zamówienia": "Order description for the order assistant",
    "Wyślij do kreatora": "Send to the assistant",
    "Asystent zamówień": "Order assistant",
    "Cześć! Pomogę Ci zrobić zamówienie.": "Hi! I'll help you put your order together.",
    "Podobne określenie lub literówka": "Similar term or typo",
    "Brak dopasowania. Wpisz nazwę produktu albo wybierz kategorię poniżej.": "No match. Enter a product name or choose a category below.",
    "Gotowe — kliknij przycisk powyżej albo zacznij od nowa.": "Done — click the button above or start over.",
    "WARTO ROZWAŻYĆ": "WORTH CONSIDERING",
    "Sprawdź większy nakład": "Check a larger quantity",
    "Grubszy / inny papier:": "Thicker / different paper:",
    "Więcej miejsca na treść:": "More room for content:",
    "Wpisz liczbę plakatów": "Enter the number of posters",
    "Podaj ilość potrzebnych naklejek lub etykiet.": "Enter how many stickers or labels you need.",
    "Uzupełnij parametry": "Complete the options",
    "Zobacz konfigurację": "View configuration",
    "Wycena szczegółowa · rozwiń konfigurację": "Detailed quote · expand configuration",
    "Pokaż ten wariant —": "Show this option —",
    "sprawdź parametry": "check the options",
    "za całe zamówienie": "for the whole order",
    "(obecnie ": "(currently ",
    "Cena jednostkowa spada o około": "The unit price drops by about",
    "rz. obróconych 90°": "rows rotated 90°",
    "Wybrany układ:": "Selected layout:",
    "Własny wymiar jest rozliczany według najbliższego większego formatu z cennika. Przyciski − i + zmieniają wymiar co 10 cm, a w polu możesz wpisać dowolną wartość.": "A custom size is billed as the next larger format in the price list. The − and + buttons change the size in 10 cm steps, and you can type any value in the field.",
    "Wybierz sposób produkcji. Ceny pochodzą z rzeczywistego cennika; termin potwierdzi drukarnia.": "Choose the production method. Prices come from the actual price list; the print shop will confirm the lead time.",
    "Maksymalny krótszy bok:": "Maximum shorter side:",
    "dłuższy: do": "longer side: up to",
    "(niezależnie od orientacji)": "(regardless of orientation)",
    "Minimalny krótszy bok baneru:": "Minimum shorter side of the banner:",
    "W sprawie zlecenia wykraczającego poza kalkulator skontaktuj się z": "For orders outside the scope of the calculator, please contact",
    "Minimalny wymiar:": "Minimum size:",
    "Maksymalny wymiar:": "Maximum size:",
    "Minimalne zamówienie:": "Minimum order:",
    "Szerokość folii:": "Film width:",
    "Do wymiaru produkcyjnego dodawane są 3 mm.": "3 mm is added to the production size.",
    "Papier satynowy 135 g.": "135 gsm satin paper.",
    "Możesz zamówić już od 1 sztuki; własny nakład od 1 do 30 sztuk.": "You can order from just 1 piece; a custom quantity is available from 1 to 30 pieces.",
    "Kalendarz trójdzielny z płaską główką.": "Three-panel calendar with a flat head.",
    "Kalendarz jednodzielny z płaską główką.": "Single-panel calendar with a flat head.",
    "Kalendarz trójdzielny z główką wypukłą.": "Three-panel calendar with a convex head.",
    "Kalendarz jednodzielny z główką wypukłą.": "Single-panel calendar with a convex head.",
    "Foliowanie główki folią matową.": "The head is laminated with matt film.",
    "Foliowanie główki folią soft skin.": "The head is laminated with soft-skin film.",
    "Foliowanie główki folią błyszczącą.": "The head is laminated with gloss film.",
    "Kalendarz listwowany plakatowy.": "Strip-bound poster calendar.",
    "Kalendarz biurkowy typu piramidka, spiralowany.": "Spiral-bound pyramid desk calendar.",
    "Koperty DL, C5 lub C6, papier offsetowy 80 g, nadruk jednostronny.": "DL, C5 or C6 envelopes, 80 gsm offset paper, single-sided print.",
    "Teczki ofertowe jedno- lub dwubigowe, druk 4/0, foliowane.": "Presentation folders, single- or double-crease, 4/0 printing, laminated.",
    "Teczki ofertowe jedno- lub dwubigowe, druk 4/0.": "Presentation folders, single- or double-crease, 4/0 printing.",
    "Lakier UV 3D + Soft Touch": "3D UV varnish + Soft Touch",
    "druk offsetowy": "offset printing",
    "druk cyfrowy 24h": "digital printing 24h",
    "druk cyfrowy": "digital printing",
    "druk wielkoformatowy": "large-format printing",
    "Przejdź do zamówień online": "Go to online ordering",
    "NETTO": "NET",
    "Okruszki": "Breadcrumb",
    "OSTATNI KROK": "LAST STEP",
    "NAJKORZYSTNIEJ": "BEST VALUE",
    "Tworzenie linku…": "Creating link…",
    "Reklama i ekspozycja": "Advertising and display",
    "Popularne:": "Popular:",
    "Pasuje do wyszukiwania": "Matches your search",
    "Dokumenty od A6 do A3": "Documents from A6 to A3",
    "Materiały firmowe i korespondencja": "Company materials and correspondence",
    "Cennik online Druk24": "Druk24 online price list",
    "Druk dwustronny": "Double-sided printing",
    "Druk jednostronny": "Single-sided printing",
    "druk dwustronny": "double-sided printing",
    "druk jednostronny": "single-sided printing",
    "Laminowanie dokumentów folią": "Document lamination with film"
  }).forEach(([pl, en]) => exact.set(pl, en));

  // Szablony zdań z liczbami (liczba mnoga, jednostki) — całe zdanie, bez zamiany pojedynczych słów.
  const plural = (n, one, many) => Number(n) === 1 ? one : many;
  const patterns = [
    [/^(\d+) produkt(?:y|ów)? w zapytaniu$/, (m, n) => `${n} ${plural(n, "product", "products")} in your order`],
    [/^(\d+) produkt(?:y|ów)?$/, (m, n) => `${n} ${plural(n, "product", "products")}`],
    [/^(\d+) pozycj(?:a|e|i)( • .+)?$/, (m, n, rest) => `${n} ${plural(n, "item", "items")}${rest ? translateString(rest) : ""}`],
    [/^(\d+) usług[ia]?$/, (m, n) => `${n} ${plural(n, "service", "services")}`],
    [/^Wybierz (\d+) szt\.$/, (m, n) => `Choose ${n} pcs`],
    [/^Wybierz (\d+) egz\.$/, (m, n) => `Choose ${n} ${plural(n, "copy", "copies")}`],
    [/^(\d+) \/ (\d+) plików$/, (m, a, b) => `${a} / ${b} files`],
    [/^Kartek w jednej sztuce: (\d+)\. Rozmiar oprawy dobieramy automatycznie\.$/, (m, n) => `Sheets in one piece: ${n}. The binding size is chosen automatically.`],
    [/^Kartek w jednej sztuce \((\d+)\) jest więcej niż mieści ta oprawa \(maks\. (\d+)\)\. Wybierz inną oprawę albo skontaktuj się z nami\.$/, (m, n, max) => `There are ${n} sheets in one piece, more than this binding holds (max. ${max}). Choose another binding or contact us.`],
    [/^Liczba kartek w jednej sztuce \((\d+)\) jest większa niż pojemność oprawy „(.+)” \(maks\. (\d+)\)\. Wybierz inną oprawę albo skontaktuj się z nami\.$/, (m, n, type, max) => `The number of sheets in one piece (${n}) exceeds the capacity of the binding “${translateString(type)}” (max. ${max}). Choose another binding or contact us.`],
    [/^Laminowanie dokumentów folią (\d+) mikronów$/, (m, n) => `Document lamination with ${n}-micron film`],
    [/^(\d+) (szt\.|egz\.) za ([\d\s.,]+) zł zamiast (\d+) (szt\.|egz\.) za ([\d\s.,]+) zł$/, (m, n1, u1, p1, n2, u2, p2) => {
      const unit = (n, u) => u === "egz." ? plural(n, "copy", "copies") : plural(n, "pc", "pcs");
      return `${n1} ${unit(n1, u1)} for PLN ${p1} instead of ${n2} ${unit(n2, u2)} for PLN ${p2}`;
    }]
  ];
  // Słowa, których nie rozpozna \b (polskie litery) albo które zepsułaby zamiana fragmentów.
  const wordPatterns = [
    [/(?<![\p{L}\d])brutto(?![\p{L}])/gu, "gross"],
    [/(?<![\p{L}\d])netto(?![\p{L}])/gu, "net"],
    [/(?<![\p{L}\d])plików(?![\p{L}])/gu, "files"],
    [/(?<![\p{L}\d])pliki(?![\p{L}])/gu, "files"],
    [/(?<![\p{L}\d])plik(?![\p{L}])/gu, "file"],
    [/szt\.\/kompletów/g, "pcs/sets"],
    [/, po (\d+) stron/g, ", $1 pages each"],
    [/(?<![\p{L}\d])do (\d+) kartek(?![\p{L}])/gu, "up to $1 sheets"],
    [/(?<![\p{L}\d])do (\d+),(\d+) mm(?![\p{L}])/gu, "up to $1.$2 mm"],
    [/(?<![\p{L}\d])do (\d+) mm(?![\p{L}])/gu, "up to $1 mm"],
    [/, za dużo kartek/g, ", too many sheets"]
  ];
  // Liczba pojedyncza po zamianie jednostek: „1 pcs” → „1 pc”.
  const singulars = [[/(?<![\d.,])1 pcs(?![\w])/g, "1 pc"], [/(?<![\d.,])1 pages(?![\w])/g, "1 page"], [/(?<![\d.,])1 copies(?![\w])/g, "1 copy"],
    [/(?<![\d.,])1 items(?![\w])/g, "1 item"], [/(?<![\d.,])1 sheets(?![\w])/g, "1 sheet"], [/(?<![\d.,])1 sets(?![\w])/g, "1 set"], [/(?<![\d.,])1 rows(?![\w])/g, "1 row"]];
  // Tekst, który już jest po angielsku (np. z tr() w kodzie), nie przechodzi przez zamianę polskich słów — „do not” nie może zamienić się w „to not”.
  const looksEnglish = text => !/[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]/.test(text) && /\b(the|and|with|for|your|you|not|will|this|that|are|of)\b/i.test(text);

  const phrases = [
    ["Podgląd ma charakter poglądowy — część ujęć może pochodzić ze zdjęć katalogowych, a część z wizualizacji.", "The preview is illustrative; some views may come from catalogue photos and others from visualisations."],
    ["Wybrany kolor zapisujemy jako preferencję, bez potwierdzania stanu magazynowego.", "We save the chosen colour as a preference, without confirming stock."],
    ["* Skład może się nieznacznie różnić w wybranych kolorach (np. melanżach).", "* The composition may differ slightly in some colours (e.g. melanges)."],
    ["Dostępne kroje:", "Available cuts:"],
    ["męski, damski i dziecięcy", "men's, women's and children's"],
    ["męski i damski", "men's and women's"],
    ["PODGLĄD ·", "PREVIEW ·"],
    ["Koszulka bawełniana, dekolt w serek", "Cotton T-shirt, V-neck"],
    ["Koszulka bawełniana oversize", "Oversize cotton T-shirt"],
    ["Koszulka bawełniana", "Cotton T-shirt"],
    ["Koszulka polo", "Polo shirt"],
    ["Koszulka sportowa", "Sports T-shirt"],
    ["Bluza rozpinana z kapturem", "Zip-up hoodie"],
    ["Bluza z kapturem", "Hoodie"],
    ["Czapka bejsbolówka", "Baseball cap"],
    ["Czapka dziecięca", "Children's cap"],
    ["Kamizelka odblaskowa", "Reflective vest"],
    ["Torba bawełniana", "Cotton tote bag"],
    ["Worek bawełniany", "Cotton drawstring bag"],
    ["Ten kod obowiązuje przy wartości produktów od", "This code applies to a product value from"],
    ["Ten kod obowiązuje przy wartości produktów objętych kodem od", "This code applies when the value of the products it covers is from"],
    ["Ten kod obowiązuje tylko na:", "This code applies only to:"],
    ["Dodaj taki produkt, a zniżka naliczy się automatycznie.", "Add such a product and the discount will be applied automatically."],
    ["W koszyku nie ma takich produktów.", "There are no such products in the cart."],
    ["Kod dotyczy:", "The code applies to:"],
    ["Dotyczy:", "Applies to:"],
    ["Zniżka liczy się od", "The discount is based on"],
    ["(koszyk:", "(cart:"],
    ["na wybrane produkty", "on selected products"],
    ["Dodaj produkty, a zniżka naliczy się automatycznie.", "Add products and the discount will be applied automatically."],
    ["Darmowa dostawa obowiązuje od 300 zł wartości produktów po zniżce.", "Free delivery applies from PLN 300 of products after the discount."],
    ["Usunęliśmy kod z zamówienia — sprawdź nową kwotę i wyślij zamówienie ponownie.", "We removed the code from the order — check the new amount and send the order again."],
    ["Kod rabatowy przestał obowiązywać lub osiągnął limit użyć. Usuń go z koszyka albo wpisz inny.", "The discount code is no longer valid or has reached its usage limit. Remove it from the cart or enter another one."],
    ["na produkty", "on products"],
    ["ważny do", "valid until"],
    ["Zastosowano kod rabatowy", "Discount code applied:"],
    ["Kod rabatowy jest nieprawidłowy lub nieaktualny.", "The discount code is invalid or no longer valid."],
    ["Kod rabatowy nie jest już ważny", "The discount code is no longer valid"],
    ["Kod rabatowy", "Discount code"],
    ["Ustaw parametry jeszcze raz i dodaj produkt do koszyka.", "Set the parameters again and add the product to the cart."],
    ["Pokaż wszystkie formaty i ceny", "Show all formats and prices"],
    ["Wpisz sumę wszystkich zamawianych sztuk (razem: rozmiary, kolory i kroje tego modelu).", "Enter the total number of all pieces you are ordering (all sizes, colours and cuts of this model together)."],
    ["Rabat naliczymy automatycznie.", "We apply the discount automatically."],
    ["Rabat przy tej ilości:", "Discount at this quantity:"],
    ["Następny próg:", "Next tier:"],
    ["Pierwszy rabat: od", "First discount from"],
    ["(najwyższy próg)", "(highest tier)"],
    ["W cenie: 1 nadruk z przodu", "Included: 1 front print"],
    ["Cennik:", "Price list:"],
    ["mm po rozłożeniu", "mm unfolded"],
    ["Ilość:", "Quantity:"],
    ["Telefon:", "Phone:"],
    ["szt./stron", "items/pages"],
    ["na komplet", "per set"],
    ["na sztukę", "per piece"],
    ["kompl.", "sets"],
    ["Satyna · +", "Satin · +"],
    ["Błysk · +", "Gloss · +"],
    ["Mat · +", "Matte · +"],
    ["foliowanie satyna", "satin lamination"],
    ["foliowanie błysk", "gloss lamination"],
    ["foliowanie mat", "matte lamination"],
    ["satyna", "satin"],
    ["błysk", "gloss"],
    ["str.", "pages"],
    ["Własny wymiar ", "Custom size "],
    ["zostanie rozliczony jako pełny format", "will be billed as the full format"],
    ["Wpisz pełną liczbę sztuk od 1 do", "Enter a whole number of items from 1 to"],
    ["Cena zostanie obliczona z aktualnego cennika.", "The price will be calculated from the current price list."],
    ["Cena za sztukę:", "Price per piece:"],
    ["(próg:", "(tier:"],
    ["Wybrano ", "Selected "],
    ["Wybierz produkt z menu. Wszystkie obliczenia wykonywane są lokalnie w przeglądarce, na podstawie pliku", "Choose a product from the menu. All calculations are performed locally in your browser using the file"],
    ["Wybierz produkt z menu. Wszystkie obliczenia wykonywane są lokalnie w przeglądarce, na podstawie pliku data/prices.json.", "Choose a product from the menu. All calculations are performed locally in your browser using the data/prices.json file."],
    ["Grube płótno poliestrowe na drewnianym blejtramie", "Heavy polyester canvas on a wooden stretcher frame"],
    ["Laminowanie dokumentów folią", "Document lamination with"],
    ["Cennik dla grubości", "Price list for thickness"],
    ["również po obróceniu", "including when rotated"],
    ["zakres boków:", "side range:"],
    ["mikronów", "microns"],
    ["szt.", "pcs"],
    ["zł", "PLN"],
    ["W sprawie zlecenia wykraczającego poza kalkulator skontaktuj się z", "For orders outside the calculator's scope, contact"],
    ["Maksymalna wartość zamówienia przez kalkulator to", "The maximum order value through the calculator is"],
    ["Maksymalnie 10 jednakowych obrazów w jednym zamówieniu.", "A maximum of 10 identical canvas prints may be included in one order."],
    ["Minimalny wymiar:", "Minimum size:"],
    ["Maksymalny wymiar:", "Maximum size:"],
    ["Minimalne zamówienie:", "Minimum order:"],
    ["Szerokość folii:", "Film width:"],
    ["Do wymiaru produkcyjnego dodawane są 3 mm.", "3 mm is added to the production size."],
    ["Szerokość: 30–160 cm.", "Width: 30–160 cm."],
    ["Maksymalna szerokość: 160 cm.", "Maximum width: 160 cm."],
    ["Maksymalna wysokość: 10 m.", "Maximum height: 10 m."],
    ["Cena brutto:", "Gross price:"],
    ["Cena jest naliczana", "The price is calculated"],
    ["Cena jest taka sama", "The price is the same"],
    ["Cena druku", "Print price"],
    ["Koszt papieru", "Paper cost"],
    ["Format A3 kosztuje 2 razy więcej niż format A4.", "A3 costs twice as much as A4."],
    ["Cennik studencki nie dotyczy kopiowania książek.", "The student price list does not apply to book copying."],
    ["Kalkulator dodaje", "The calculator adds"],
    ["spadu z każdej strony", "bleed on each side"],
    ["marginesu arkusza", "sheet margin"],
    ["i porównuje układ na SRA4 oraz SRA3.", "and compares the layout on SRA4 and SRA3."],
    ["Cena korzysta z aktualnego cennika druku cyfrowego.", "The price uses the current digital printing price list."],
    ["Wybrany układ:", "Selected layout:"],
    ["Format polecany na podstawie ceny i liczby arkuszy:", "Recommended format based on price and sheet count:"],
    ["polecany", "recommended"],
    ["z każdej strony", "on each side"],
    ["różnica proporcji", "aspect-ratio difference"],
    ["Rozmiar z zachowaniem proporcji:", "Proportional size:"],
    ["Własny wymiar jest rozliczany według najbliższego większego formatu z cennika.", "A custom size is billed according to the next larger size in the price list."],
    ["Przyciski − i + zmieniają wymiar co 10 cm, a w polu możesz wpisać dowolną wartość.", "The − and + buttons change the size in 10 cm steps; you can type any value in the field."],
    ["Plik zostanie automatycznie dodany do załączników po dodaniu produktu do koszyka.", "The file will be attached to the order automatically when you add the product to the cart."],
    ["Pokazujemy go też w podglądzie produktu poniżej — nie trzeba go wgrywać drugi raz.", "We also show it in the product preview below — no need to upload it again."],
    ["zostanie rozliczony jako pełny format", "will be billed as the full format"],
    ["własny wymiar", "custom size"],
    ["rozliczenie jak", "billed as"],
    ["Nie można odczytać tego pliku obrazu.", "This image file could not be read."],
    ["Najpierw wybierz zdjęcie.", "Select an image first."],
    ["Najpierw wybierz zdjęcie lub plik PDF.", "Select an image or PDF first."],
    ["Wybrany plik nie jest prawidłowym plikiem PDF.", "The selected file is not a valid PDF."],
    ["Odczytywanie rozmiaru pierwszej strony PDF…", "Reading the first PDF page size…"],
    ["Nie udało się automatycznie odczytać rozmiaru strony PDF.", "The PDF page size could not be detected automatically."],
    ["Podaj rozmiar pierwszej strony", "Enter the first-page size"],
    ["domyślnie ustawiono A4.", "A4 has been selected by default."],
    ["PDF zostanie automatycznie dodany do załączników po dodaniu wyceny do koszyka.", "The PDF will be added to the attachments automatically when the quote is added to the cart."],
    ["Plik zostanie automatycznie dodany do załączników po dodaniu wyceny do koszyka.", "The file will be added to the attachments automatically when the quote is added to the cart."],
    ["Rozmiar pierwszej strony:", "First-page size:"],
    ["Obsługiwane są pliki PDF, JPG, PNG, WebP i TIFF.", "Supported formats are PDF, JPG, PNG, WebP and TIFF."],
    ["Nie udało się wybrać proponowanego formatu.", "A suggested size could not be selected."],
    ["Można dołączyć maksymalnie", "You can attach up to"],
    ["Ten typ pliku nie jest obsługiwany:", "This file type is not supported:"],
    ["Nie można odczytać rozmiaru pliku:", "The file size could not be read:"],
    ["Łączny rozmiar załączników może wynosić maksymalnie 50 MB.", "The total attachment size may not exceed 50 MB."],
    ["Podaj imię i nazwisko albo nazwę firmy.", "Enter your full name or company name."],
    ["Podaj poprawny adres e-mail.", "Enter a valid email address."],
    ["Zaznacz potwierdzenie zapoznania się z polityką prywatności.", "Confirm that you have read the privacy policy."],
    ["Serwer zwrócił nieprawidłową odpowiedź.", "The server returned an invalid response."],
    ["Nie udało się wysłać wiadomości.", "The message could not be sent."],
    ["Wiadomość została wysłana. Numer zgłoszenia:", "The message has been sent. Enquiry number:"],
    ["Potwierdzenie zostało wysłane również na podany adres e-mail.", "A confirmation was also sent to the provided email address."],
    ["Zamówienie dotarło do Druk24, ale automatyczne potwierdzenie dla klienta nie zostało wysłane. Sprawdź poprawność adresu lub skontaktuj się z nami.", "The enquiry reached Druk24, but the automatic customer confirmation was not sent. Check the email address or contact us."],
    ["Możesz nadal skopiować tekst wiadomości poniżej.", "You can still copy the message text below."],
    ["Nieobsługiwany rodzaj", "Unsupported type of"],
    ["Nie znaleziono", "Could not find"],
    ["Brak ceny dla", "No price is available for"],
    ["Brak cennika dla", "No price list is available for"],
    ["Cięcie ręczne jest doliczane automatycznie:", "Manual cutting is added automatically:"],
    ["obwód każdej sztuki × ilość ×", "perimeter of each item × quantity ×"],
    ["musi być większa od zera.", "must be greater than zero."],
    ["musi być podana w pełnych sztukach.", "must be a whole number."],
    ["Maksymalny", "Maximum"],
    ["Minimalny", "Minimum"],
    ["Maksymalna", "Maximum"],
    ["Minimalna", "Minimum"],
    ["maksymalnie", "up to"],
    ["Maksymalnie", "Up to"],
    ["powyżej", "over"],
    ["Powyżej", "Over"],
    ["Poniżej", "Below"],
    ["zł/szt.", "PLN/pc"],
    ["zł/m²", "PLN/m²"],
    ["zł/mb", "PLN/linear m"]
  ].sort((a, b) => b[0].length - a[0].length);


  const brainrotExact = new Map(Object.entries({
    "Skip to calculator": "YEET YOURSELF STRAIGHT INTO THE RIZZULATOR 🗿",
    "This application requires JavaScript to be enabled.": "JavaScript rage-quit and took the site's aura with it. Turn it on, unc, or the rizzulator stays cooked 💀",
    "Druk24 Szczecin — home page": "Druk24 Szczecin — THE MAIN CHARACTER SPAWN LOBBY 🔥",
    "Enable dark mode": "ENTER THE OHIO SHADOW REALM 🌑",
    "Enable light mode": "ESCAPE THE BASEMENT AND TOUCH DIGITAL GRASS ☀️",
    "Dark mode": "Ohio shadow realm",
    "Light mode": "Retina flashbang mode",
    "Open site menu": "Unseal the forbidden lore menu",
    "Open product menu": "Open the legendary loot wheel",
    "Main menu": "Main-character command centre",
    "Products": "Obtainable loot",
    "Home": "Main-character spawn",
    "Price list": "Financial damage leaderboard",
    "Print Calculator": "THE RIZZULATOR 67 PRO MAX",
    "About us": "Ancient squad lore",
    "Directions and contact": "Locate the print-dungeon coordinates",
    "Contact and directions": "Summon the squad or find the dungeon",
    "Contact": "Slide into the print-dungeon DMs",
    "Services": "Certified aura-farming methods",
    "Print shop": "The industrial ink dungeon",
    "Information": "Forbidden lore dump",
    "Privacy policy": "Data-hoarding lore scroll",
    "Terms and conditions": "The sacred anti-NPC commandments",
    "Online quote calculator": "Online financial-damage rizzulator 67",
    "Monday–Friday:": "Grindset Monday–Friday:",
    "Flyers and posters": "Aura leaflets and wall-mounted sigma propaganda",
    "Flyers": "Disposable aura scrolls",
    "Posters": "Wall-mounted sigma propaganda",
    "Business cards": "Pocket-sized rizz licences",
    "Stickers and labels": "Peelable aura buffs and loot tags",
    "Films and banners": "Skibidi adhesive skins and boss-size wall capes",
    "Roll-ups and X-banners": "Standing rizz totems and X-shaped aura traps",
    "Canvas prints": "Museum-grade aura farming",
    "Describe what you need": "DROP THE SIDE QUEST, UNC — LET THE SQUAD COOK",
    "E.g. business cards, stickers, place cards...": "E.g. rizz licences, aura slaps, wedding NPC nameplates...",
    "Enter a product name or briefly describe your order.": "Name the loot or explain the side quest before your attention span respawns.",
    "No category found": "BRO SEARCHED THE ENTIRE OHIO DATABASE AND FOUND NEGATIVE AURA 💀",
    "Best match:": "Highest-aura lock-on:",
    "Static version running over HTTP": "Serverless sigma build running on pure browser delusion",
    "Choose a product from the menu. All calculations are performed locally in your browser using the data/prices.json file.": "Choose your legendary loot. Your browser cooks every number locally from data/prices.json — no NPC server, no cloud wizard, just raw client-side aura.",
    "Calculators": "Rizzulators and damage simulators",
    "Prices": "Financial damage",
    "Gross": "Damage after the government Fanum tax",
    "Version": "Patch-note lore",
    "Information about sending an enquiry": "MANDATORY SIDE-QUEST LORE — READ BEFORE YOLO",
    "After adding products to the cart, you can complete the form and send an enquiry directly to Druk24. This is not a binding order with an obligation to pay, but a request about production availability, turnaround time, or possible artwork changes.": "After yoinking loot into the vault, drop your main-character lore and launch the side quest at Druk24. This is not the final boss purchase contract — it only asks whether the squad can cook it, how long the grind takes, and whether your artwork needs an aura transplant.",
    "We will contact you as soon as possible after receiving your enquiry—during opening hours, usually within 15 minutes of receiving the preliminary order email.": "Once the side quest lands, the print-dungeon squad will slide back ASAP. During grind hours this usually happens before your attention span reboots — around 15 minutes after the preliminary loot email.",
    "Enter the parameters and calculate the gross price": "FEED THE BUILD STATS AND COOK THE FINAL-BOSS DAMAGE",
    "Business cards 24h": "Pocket rizz licences 24h speedrun",
    "Flyers 24h": "Disposable aura scrolls 24h speedrun",
    "Posters 24h": "Sigma propaganda posters 24h speedrun",
    "Digital printing and copying 24h": "NPC paper-cloning factory 24h speedrun",
    "Films and banners 24h": "Skibidi skins and giant wall capes 24h speedrun",
    "Stickers": "Peelable aura buffs",
    "Roll-up": "Standing rizz totem",
    "PVC and foam boards": "Rigid sigma slabs and lightweight aura boards",
    "T-shirts and apparel": "Wearable drip-forging station",
    "Notepads and pads": "External brain storage and NPC paperwork",
    "Document binding": "Thesis armour and lore containment",
    "Lamination": "Paper force-field deployment",
    "Price editor": "Forbidden financial-damage control room",
    "Search editor": "Search-algorithm lore surgery",
    "Custom size": "Built-different aura dimensions",
    "Poster width [cm]": "Sigma-propaganda gyatt span [cm]",
    "Poster height [cm]": "Vertical rizz elevation [cm]",
    "Poster width": "Sigma-propaganda gyatt span",
    "Poster height": "Vertical rizz elevation",
    "The poster width and height must be greater than zero.": "The poster cannot have zero or negative aura dimensions, unc 💀",
    "No price list is available for the selected poster.": "This sigma poster has escaped the financial-damage database.",
    "No price list is available for the selected poster printing method.": "That ink-cooking build has no damage stats in the sacred chart.",
    "The entered poster size does not fit any format available for the selected printing method.": "That poster is too built different for every available paper arena. Reduce the gyatt span or summon the squad.",
    "A custom size is billed as the smallest standard format that contains the entire poster, including when rotated.": "A built-different poster gets Fanum-taxed as the smallest NPC format that can contain its full aura, even after the rotation jutsu.",
    "Calculate price": "COOK THE FINANCIAL DAMAGE 🔥",
    "Add to cart": "YOINK THIS LOOT INTO THE VAULT",
    "Cart": "Legendary loot vault",
    "Cart is empty.": "The legendary loot vault contains absolutely zero aura.",
    "Your cart is empty.": "Your loot vault is so empty it echoes across Ohio 💀",
    "Remove": "YEET FROM REALITY",
    "Clear cart": "NUKE THE ENTIRE LOOT TIMELINE",
    "Download cart CSV": "Yoink the sacred loot spreadsheet",
    "Order form": "Secure-the-bag side-quest portal",
    "Send enquiry": "LAUNCH THE SIDE QUEST 🚀",
    "Copy": "Yoink the forbidden text",
    "Gross price:": "Final-boss financial damage:",
    "Gross price": "Final-boss financial damage",
    "Total gross": "TOTAL DAMAGE AFTER THE FANUM TAX",
    "Total": "Final-boss damage",
    "Quantity": "Loot stack count",
    "Format": "Aura container format",
    "Material": "Crafting loot material",
    "Width [cm]": "Gyatt span [cm]",
    "Height [cm]": "Vertical rizz [cm]",
    "Width": "Gyatt span",
    "Height": "Vertical rizz",
    "Area": "Aura footprint",
    "Finish": "Final drip enchantment",
    "Print type": "Ink-cooking class",
    "Printing sides": "Number of printable faces",
    "Paper": "Processed tree loot",
    "Colour": "Chromatic aura build",
    "Price": "Financial damage",
    "Unit price": "Damage per loot unit",
    "Minimum order": "Minimum grind requirement",
    "Price tiers": "Financial-damage evolution stages",
    "Specification": "Legendary build stats",
    "Digital 24h": "Pixelmaxxed 24h speedrun",
    "Digital": "Pixelmaxxed ink cooking",
    "Offset": "Ancient offset ink ritual",
    "Single-sided": "One-faced sigma build",
    "Double-sided": "Two-faced final-boss build",
    "130 gsm paper, full colour on both sides": "130 gsm tree loot with maximum chromatic aura on both faces",
    "Flyer type": "Aura-scroll species",
    "Standard turnaround: 24h": "NPC-default grind time: 24h speedrun",
    "Material price tiers": "Crafting-loot damage brackets",
    "Any area": "Any aura footprint",
    "✓ Eyelets included": "✓ Free metal rizz holes installed",
    "Total area": "Combined aura footprint",
    "Price per m²": "Damage per square-metre aura tile",
    "Price before cutting": "Damage before the hand-slice tax",
    "Unit price before cutting": "Unit damage before the hand-slice tax",
    "Total cutting perimeter": "Combined edge-lore length",
    "Manual cutting rate": "Hand-slice tax rate",
    "Manual cutting cost": "Hand-slice financial damage",
    "Manual cutting [PLN/linear m]": "Hand-slice Fanum tax [PLN/linear m]",
    "Product type": "Loot species",
    "Width of one item [mm]": "Single loot gyatt span [mm]",
    "Height of one item [mm]": "Single loot vertical rizz [mm]",
    "Minimum number of stickers": "Minimum aura-slap swarm",
    "Number of sets / items": "Loot-pack / unit stack count",
    "Billable length": "Fanum-taxed material length",
    "Stickers per row": "Aura slaps per mewing lane",
    "Number of rows": "Mewing-lane count",
    "Total stickers produced": "Total aura slaps spawned",
    "Extra stickers": "Bonus aura slaps from the overcook",
    "Length before rounding": "Uncooked length before rounding jutsu",
    "Price per linear metre": "Damage per linear-metre grind",
    "Production size": "Factory final-form dimensions",
    "Glued and spiral notepads and NCR pads": "Glue-maxxed brain-storage slabs, spiral lore books and self-cloning NPC forms",
    "Variant": "Loot evolution",
    "Price list for the selected variant": "Damage chart for the chosen evolution",
    "Number of pads": "Brain-storage slab count",
    "Notepad quantity": "External-memory stack count",
    "135 gsm satin paper": "135 gsm satin tree loot with suspicious aura",
    "170 gsm paper, full colour on one side": "170 gsm tree loot with maximum chromatic aura on one face",
    "Width / format": "Gyatt span / aura container",
    "Gross price list per item": "Final-damage chart per loot unit",
    "The format is specified by the selected variant.": "The chosen evolution already locked the aura container. No reroll, unc.",
    "Roll-up and insert height: 200 cm.": "Standing-rizz totem and scroll elevation: 200 cm of pure vertical aura.",
    "Quantity tier": "Stack-count evolution stage",
    "5 or more items": "5+ loot units — squad buff active",
    "2–4 items": "2–4 loot units — duo/trio arc",
    "1 item": "1 lonely main-character unit",
    "Board thickness": "Sigma-slab thickness lore",
    "Size selection method": "Aura-dimension summoning method",
    "Price-list format": "NPC damage-chart format",
    "Board width [cm]": "Sigma-slab gyatt span [cm]",
    "Board height [cm]": "Sigma-slab vertical rizz [cm]",
    "5 mm foam board price list": "5 mm lightweight sigma-slab damage leaderboard",
    "Thickness": "Chunkiness level",
    "Billing format": "Fanum-tax aura container",
    "Billing method": "Financial-damage ritual",
    "Service type": "Chosen grindset class",
    "Imposition 24h": "Sheet-Tetris maxxing 24h speedrun",
    "Digital printing 24h": "Pixel ink-cooking 24h speedrun",
    "Digital printing": "Pixel ink-cooking ritual",
    "Copying and printing": "NPC paper-clone forge",
    "Book copying": "Forbidden lore duplication",
    "For students 24h": "Academic survival mode 24h",
    "For students": "Academic survival mode",
    "Scanning": "Paper-to-pixel necromancy",
    "Finished width [mm]": "Final-form gyatt span [mm]",
    "Finished height [mm]": "Final-form vertical rizz [mm]",
    "Number of finished items": "Final-form loot stack count",
    "Sheet": "Paper slab",
    "Automatically": "Let the algorithm cook",
    "Paper type": "Tree-loot species",
    "Number of sheets": "Paper-slab stack count",
    "Number of copies": "NPC clone count",
    "Number of pages": "Lore-page count",
    "Scan type": "Pixel-necromancy build",
    "Number of scanned pages": "Digitised lore-page count",
    "Black and white": "No-aura grayscale build",
    "Standard 80 gsm": "NPC-default 80 gsm tree loot",
    "Coloured paper": "Chromatic tree loot",
    "Label paper": "Loot-tag tree loot",
    "130 gsm coated paper": "130 gsm coated aura paper",
    "170 gsm coated paper": "170 gsm coated aura paper",
    "250 gsm coated paper": "250 gsm chunky coated paper",
    "300 gsm coated paper": "300 gsm boss-tier coated paper",
    "350 gsm coated paper": "350 gsm absolute-unit coated paper",
    "SRA4 and SRA3 comparison": "SRA4 vs SRA3 PAPER-ARENA DEATHMATCH",
    "Items/sheet": "Loot units per paper slab",
    "Sheets": "Paper slabs",
    "Finished size": "Final-form dimensions",
    "Size with bleed": "Dimensions after the edge sacrifice",
    "Bleed": "Edge-sacrifice zone",
    "Printable area": "Inkable aura territory",
    "Layout": "Sheet-Tetris formation",
    "Items per sheet": "Loot units spawned per paper slab",
    "Required sheets": "Paper slabs demanded by the grind",
    "Total items produced": "Total loot units spawned",
    "Extra items": "Bonus loot from the overcook",
    "Print price tier": "Ink-damage evolution stage",
    "Price per ordered item": "Damage per requested loot unit",
    "Printed T-shirts and apparel": "Wearable aura-forging and drip production",
    "Product category": "Drip class",
    "Product size": "Wearable hitbox class",
    "Select a size": "Choose the correct drip hitbox",
    "Select a product size.": "Pick a wearable hitbox before cooking the financial damage, unc 💀",
    "We will confirm availability of the selected size and colour after receiving your enquiry.": "The print-dungeon squad will verify whether that size-and-colour skin is actually in the loot pool after your enquiry lands.",
    "Child size — specify in the notes": "Mini-NPC size — drop the stats in notes",
    "Other — specify in the notes": "Built-different size — explain in notes",
    "Mixed sizes — specify in the notes": "Squad-size combo — list the hitboxes in notes",
    "One size": "Universal aura fit",
    "Model": "Chosen character skin",
    "Front print size": "Front-facing aura stamp size",
    "Back print size": "Rear aura stamp size",
    "Quantity discounts": "Stacking-W discount buffs",
    "Print-only orders are not eligible for quantity discounts.": "Ink-only side quests receive no stacking-W buff. The economy said skill issue.",
    "Product colours and specifications ↗": "Character skins, chromatic aura and build stats ↗",
    "First print price": "First aura-stamp damage",
    "Base price per item": "Base character-skin damage per unit",
    "Additional charge for second print": "Second aura-stamp Fanum tax",
    "Total value": "Combined financial destruction",
    "Quantity discount": "Stacking-W buff",
    "Not applied": "Buff denied — zero stack aura",
    "Unit price before discount": "Unit damage before the W buff",
    "Value before discount": "Timeline damage before the W buff",
    "Discount": "Aura-preservation buff",
    "Second print billed as": "Second aura stamp gets Fanum-taxed as",
    "No print": "No ink aura",
    "Front": "Front-facing aura",
    "Back": "Rear-facing aura",
    "Printing and document binding": "Ink cooking plus thesis-armour installation",
    "A4 digital printing and document binding": "A4 pixel ink cooking plus academic boss armour",
    "Print mode": "Ink-cooking stance",
    "Printing method": "Chosen ink ritual",
    "Pages per document": "Lore pages per thesis boss",
    "Binding type": "Thesis-armour class",
    "Binding / coil size": "Armour / spine upgrade size",
    "Total printed pages": "Total cooked lore pages",
    "Total sheets": "Total paper slabs sacrificed",
    "Printing cost": "Ink-cooking financial damage",
    "Binding cost": "Thesis-armour financial damage",
    "Price per copy": "Damage per NPC clone",
    "Document format": "Lore-scroll format",
    "Gross price list": "Final-boss damage chart",
    "Document lamination with": "Deploy paper force field using",
    "Choose a price-list format": "Choose an NPC format from the damage chart",
    "Enter a custom size": "Drop built-different aura dimensions",
    "Fit to an image or PDF": "Let the pixels or PDF choose their fighter",
    "Number of canvas prints": "Museum-aura clone count",
    "Canvas size": "Museum-aura dimensions",
    "Suggested size": "Algorithm-approved aura dimensions",
    "Which side are you entering?": "Which dimension is getting the main-character treatment?",
    "Side length [cm]": "Main-character side length [cm]",
    "Select an image to match a size.": "Feed the machine an image so it can perform aspect-ratio divination.",
    "Preview": "Pre-flight aura check",
    "Size fitting": "Pixel-to-canvas rizz alignment",
    "Suggested sizes": "Algorithm-certified aura containers",
    "Enter one side": "Drop one dimension and let the pixels cook",
    "Select a JPG / PNG / WebP file": "Summon a JPG / PNG / WebP pixel relic",
    "Select a PDF / JPG / PNG / WebP file": "Summon a PDF or pixel relic",
    "Select an image or PDF to match a size.": "Feed the machine an image or PDF for aspect-ratio divination.",
    "First PDF page size": "First PDF scroll dimensions",
    "PDF page width [mm]": "PDF scroll width [mm]",
    "PDF page height [mm]": "PDF scroll height [mm]",
    "Added to cart with the file": "Loot and its pixel relic secured",
    "Billing size": "Fanum-taxed canvas dimensions",
    "Aspect-ratio difference": "Pixel-rizz mismatch",
    "File resolution": "Pixel aura density",
    "Gross total": "FINAL-BOSS DAMAGE TOTAL",
    "Order enquiry form": "SECURE-THE-BAG SIDE-QUEST PORTAL",
    "Enter your details and send an enquiry directly to Druk24.": "Drop your main-character lore and fire the side quest directly into the Druk24 print dungeon.",
    "Full name / company *": "Main character / guild name *",
    "e.g. John Smith / ABC Ltd": "e.g. Sigma John / Ohio Aura Holdings",
    "Email *": "Digital pigeon address *",
    "Before sending, we will check the address format and whether its email domain is working.": "Before launch, the rizzulator checks whether your digital pigeon address has functioning aura and a real domain.",
    "Phone": "Summoning number",
    "Collection method": "Loot extraction method",
    "Collection in person": "Pull up IRL and collect the loot",
    "To be arranged": "The squad will freestyle the extraction",
    "Notes": "Extra side-quest lore",
    "Deadline, packaging method, additional information...": "Final-boss deadline, loot wrapping ritual, cursed requirements...",
    "Attachments": "Side-quest evidence and pixel relics",
    "Add files to the enquiry": "Feed artwork relics into the quest portal",
    "PDFs, images and artwork files. Up to 5 files and 50 MB in total, with no per-file size limit.": "PDFs, pixel relics and artwork artefacts. Max 5 summons and 50 MB total; one relic may consume the whole portal.",
    "No files selected.": "No pixel relics summoned. The portal is giving zero aura.",
    "Remove file": "Banish the pixel relic",
    "Website": "Anti-bot NPC trap",
    "I have read the": "My remaining brain cell has consumed the",
    "privacy policy": "data-hoarding lore scroll",
    "and agree to be contacted about this quote. *": "and permits the print-dungeon squad to summon me about this damage estimate. *",
    "Send enquiry to Druk24": "LAUNCH SIDE QUEST AT DRUK24 🚀",
    "Message text for manual copying": "Emergency carrier-pigeon message text",
    "Message subject": "Quest-scroll title",
    "Message body": "Full side-quest lore",
    "Added to cart": "MASSIVE W — loot yoinked into the vault",
    "Sending…": "The digital pigeon is locked in…",
    "Checking the email address and sending the message…": "Aura-checking the digital pigeon address and launching the quest…",
    "Enquiry sent": "SIDE QUEST DELIVERED — MASSIVE W",
    "Copied to clipboard": "Forbidden text yoinked into the shadow clipboard",
    "Save prices directly to the server": "Seal financial-damage lore directly into the NPC server",
    "Administration panel": "FORBIDDEN SIGMA CONTROL ROOM",
    "Password": "Sacred access glyph",
    "Open price editor": "Unseal the financial-damage laboratory",
    "Open search editor": "Unseal the search-lore laboratory",
    "Incorrect password.": "Wrong sacred glyph. Door said skill issue 💀",
    "Search for a category or price": "Hunt for loot or financial damage",
    "Search for a category": "Hunt for a loot class",
    "Save prices to server": "Engrave damage stats into the server monolith",
    "Apply only in this browser": "Apply only inside this local Ohio timeline",
    "Download prices.json": "Yoink the sacred prices.json damage scroll",
    "Load prices.json": "Summon a prices.json damage scroll",
    "Load current prices from server": "Summon current damage lore from the NPC server",
    "Lock panel": "Reseal the forbidden control room",
    "Add your own customer phrases and terms": "Teach the search goblin new customer dialects",
    "Save and apply": "Seal the lore and deploy the buff",
    "Download search-terms.json": "Yoink the search-goblin dictionary scroll",
    "Load search-terms.json": "Summon a search-goblin dictionary scroll",
    "Restore dictionary from server": "Resurrect the canonical server dictionary",
    "Enter one phrase per line. You may add colloquial names, inflections and common misspellings.": "Feed one incantation per line. Slang, cursed grammar and customer typos are valid search-goblin nutrition.",
    "Druk24 secret": "CLASSIFIED DRUK24 OHIO LORE",
    "Druk24 discount case": "DRUK24 COUNTER-RIZZ LOOT CRATE",
    "Opening works like a case draw. Each attempt uses 1 key and the prize increases your discount.": "Burn one sacred key, watch the loot train edge past the marker and farm wallet-protection aura.",
    "Game status": "Loot-crate aura status",
    "Keys": "Sacred crate keys",
    "1 opening = 1 key": "1 key gets sacrificed per summon",
    "Discount won": "Wallet shield acquired",
    "Prize draw": "Counter-rizz loot roll",
    "Use a key": "UNBOX THE AURA",
    "New round — 5 keys": "Respawn with 5 sacred keys",
    "You have 5 keys. Open the first case.": "Five sacred keys spawned. Unbox the first aura relic.",
    "Copy result": "Yoink the loot prophecy",
    "You won": "Loot acquired",
    "Set images, names, discounts and odds in": "Mod the skins, names, buffs and drop-rate lore in",
    "The easter egg result must be confirmed when placing the order.": "The loot prophecy is not canon until the Druk24 squad confirms it during checkout.",
    "Close case": "Escape the loot-crate dimension",
    "The case is opening...": "The loot train is edging past the sacred marker…",
    "510 gsm coated banner": "510 gsm boss-tier wall cape",
    "Matte self-adhesive film": "Matte skibidi adhesive skin",
    "Gloss self-adhesive film": "Shiny aura-maxxed adhesive skin",
    "Film + laminate": "Skibidi skin with force-field enchantment",
    "One Way Vision film": "NPC-proof one-way window camouflage",
    "Transparent film": "Ghost-mode skibidi adhesive skin",
    "Backlit film": "Glow-up film for maximum night aura",
    "Film with transfer tape": "Rizz-transfer ritual film",
    "Printed film + PVC": "Skibidi skin permanently fused to a sigma slab",
    "5 mm foam board": "5 mm lightweight sigma slab",
    "Laminated stickers": "Armoured peelable aura buffs",
    "Advertising magnets": "Magnetic advertising rizz artefacts",
    "Taxi sticker set": "Taxi side-quest aura-slap bundle",
    "Taxi magnets + sticker set": "Taxi magnetic-rizz and aura-slap mega bundle",
    "Taxi identification sticker": "Taxi identification aura passport",
    "Taxi price list – 2 items": "Taxi damage chart — 2-piece NPC compliance set",
    "Glued notepads": "Glue-maxxed external brain storage",
    "Spiral notepads": "Spiral-bound brain-extension devices",
    "NCR pads": "Self-cloning NPC paperwork slabs",
    "Desk pads": "Desk-sized weekly grind planners",
    "Without cover": "Raw-dogged without protective lore armour",
    "With a 170 gsm coated cover": "With 170 gsm coated boss armour",
    "Original + 1 copy": "Main lore scroll + one NPC clone",
    "Standard": "NPC-default evolution",
    "Standard Black": "Shadow-realm NPC evolution",
    "Exclusive (teardrop)": "Final-boss teardrop evolution",
    "Replacement insert with fitting": "Respawn scroll with installation ritual",
    "X-banner": "X-shaped aura trap",
    "Large-format 24h": "Gigachad-format 24h speedrun",
    "Print only": "Ink cooking only — bring your own drip",
    "Cotton T-shirts": "Cotton aura skins",
    "Polyester T-shirts": "Quick-dry sigma skins",
    "Polo shirts": "Corporate rizz armour",
    "Sweatshirts": "Cold-weather grindset armour",
    "Cotton bags": "Cotton loot sacks",
    "Cotton drawstring bags": "Cotton gym-arc loot sacks",
    "Caps": "Cranium drip upgrades",
    "High-visibility vests": "Construction-core glowing aura armour",
    "Printing on customer-supplied apparel": "Bring-your-own-drip ink ritual",
    "Print price without apparel": "Ink damage without the character skin",
    "None": "No aura selected",
    "Standard print": "NPC-default aura stamp",
    "Up to 10×15 cm": "Tiny aura stamp up to 10×15 cm",
    "Up to 20×30 cm": "Mid aura stamp up to 20×30 cm",
    "Up to 35×40 cm": "Boss aura stamp up to 35×40 cm",
    "20×30 cm print": "20×30 cm chest-aura stamp",
    "Wire coil binding": "Metal-spine thesis upgrade",
    "Plastic coil binding": "Budget plastic-spine upgrade",
    "A4 hard channel binding": "A4 academic final-boss armour",
    "Soft clamp binding": "Soft-lock lore containment",
    "Canvas": "Museum-aura cloth",
    "Heavy polyester canvas on a wooden stretcher frame": "Chunky polyester museum-aura cloth stretched over a wooden sigma skeleton",
    "Automatic": "Algorithm cooks unattended",
    "Manual": "Hands-on unc mode",
    "Soft Touch or gloss lamination": "Soft-Touch aura coating or shiny force field",
    "Gloss or Soft Touch laminated": "Shiny or Soft-Touch paper force field deployed",
    "Gold or silver foil + Soft Touch": "Gold/silver legendary skin plus Soft-Touch aura shield",
    "Folded": "Origami-maxxed",
    "Double-sided printing: print price × 2. The paper cost is added only once.": "Two-faced ink cooking doubles the ink damage. The tree-loot Fanum tax only hits once — rare economy W.",
    "Width of one item [cm]": "Single loot gyatt span [cm]",
    "Height of one item [cm]": "Single loot vertical rizz [cm]",
    "Maximum size: 160 × 300 cm, including when rotated.": "MAX GYATT DIMENSIONS: 160 × 300 cm, rotation jutsu accepted.",
    "Maximum size: 100 × 140 cm, including when rotated.": "MAX FOAM-SIGMA DIMENSIONS: 100 × 140 cm, rotation jutsu accepted.",
    "The maximum foam board size is 100 × 140 cm, including when rotated.": "The lightweight sigma slab caps at 100 × 140 cm. Rotation jutsu is legal; exceeding it is negative aura.",
    "The maximum PVC board size is 160 × 300 cm, including when rotated.": "The rigid sigma slab caps at 160 × 300 cm. Rotation jutsu is legal; beyond that, summon the squad.",
    "Maximum width: 160 cm.": "MAX GYATT SPAN: 160 cm.",
    "The minimum banner width is 30 cm.": "A wall cape skinnier than 30 cm has insufficient aura and gets rejected.",
    "The maximum banner or film width is 160 cm.": "Wall capes and skibidi skins cannot exceed 160 cm gyatt span.",
    "Price list for thickness": "Financial-damage chart for this chunkiness level",
    "A6 and smaller": "A6 and microscopic NPC formats",
    "side range:": "wearable skin-size range:",
    "including when rotated": "rotation jutsu included",
    "Enquiry from the Druk24 calculator": "SIDE QUEST FROM THE DRUK24 RIZZULATOR 67",
    "Hello,": "YO, PRINT WIZARDS,",
    "please review the following order enquiry:": "the main character has dropped the following legendary side quest:",
    "Customer details:": "MAIN-CHARACTER LORE:",
    "Full name / company:": "Main character / guild:",
    "Collection method:": "Loot extraction method:",
    "Order notes:": "Bonus quest lore:",
    "Please confirm the price, turnaround time and file delivery method.": "Please verify the financial damage, grind time and pixel-relic delivery ritual before the timeline gets cooked.",
    "Kind regards,": "Stay locked in and keep the aura,",
    "GROSS TOTAL:": "FINAL-BOSS DAMAGE AFTER FANUM TAX:",
    "Foam boards are billed as complete items only.": "Lightweight sigma slabs are Fanum-taxed as whole loot units only. No fractional slab rizz.",
    "Other sizes fitting within listed formats are billed using the smallest matching format; larger sizes require direct contact.": "Built-different dimensions that fit an NPC format inherit the smallest matching damage tier. Gigachad dimensions must summon the squad directly.",
    "The calculator adds 3 mm bleed on each side, includes a 3 mm sheet margin, and compares layouts on SRA4 and SRA3. The price uses the current digital printing price list.": "The rizzulator sacrifices 3 mm at every edge, respects a 3 mm paper-slab safety zone and forces SRA4 against SRA3 in a sheet-Tetris deathmatch. Damage comes from the current pixel-ink chart.",
    "The price is calculated for every copied page.": "Every duplicated lore page receives its own financial-damage stack.",
    "The price is the same for black-and-white and colour scans.": "No-aura grayscale and chromatic scans deal identical wallet damage. Rare balance patch.",
    "Phrases saved in the panel work immediately in this browser. To publish them for everyone, download search-terms.json and replace data/search-terms.json on the server or GitHub.": "Search-goblin phrases deploy instantly in this browser timeline. For global canon, yoink search-terms.json and replace data/search-terms.json on the server or GitHub monolith.",
    "The server dictionary is in use": "Canonical server search-goblin is currently cooking",
    "The dictionary saved in this browser is in use": "Local browser search-goblin has seized control",
    "Full colour, double-sided": "Maximum chromatic aura on both faces",
    "Price tier": "Financial-damage evolution stage",
    "Price list:": "Damage leaderboard:",
    "Best match": "HIGHEST-AURA LOCK-ON",
    "Brainrot mode activated 💀": "OHIO PROTOCOL 67 DEPLOYED — RIZZULATOR OVERCLOCKED, SKIBIDI CORE ONLINE, AURA IN CRITICAL CONDITION, UNC 💀🗿🔥",
    "100% cotton, 145 gsm, fitted cut with side seams, silicone finish, men's, women's and children's styles.": "100% cotton sigma weave, 145 gsm lightweight aura, fitted side-seam build, silicone glow-up finish — skins for men, women and the junior squad.",
    "100% cotton, 160 gsm, tubular construction, silicone finish, men's, women's and children's styles.": "100% cotton sigma weave, 160 gsm NPC-proof tube build, silicone glow-up finish — character skins for the whole squad.",
    "100% cotton, 180 gsm, side seams, silicone finish, slim fit with V-neck, women's and men's styles.": "100% cotton sigma weave, 180 gsm chunky aura, side-seam architecture, silicone glow-up and a V-neck mewing cut for the squad.",
    "100% cotton, 200 gsm, tubular construction, silicone finish, unisex oversized cut.": "100% cotton absolute-unit weave, 200 gsm boss armour, tubular build, silicone glow-up and oversized unisex main-character proportions.",
    "100% cotton, 170 gsm, side slits, men's and women's styles.": "100% cotton corporate-rizz weave, 170 gsm, side-slit mobility buff and character skins for men and women.",
    "100% cotton, 180 gsm, side-seam construction, men's and women's styles.": "100% cotton sigma weave, 180 gsm, reinforced side-seam lore and drip variants for men and women.",
    "100% micro-polyester, 140 gsm, side seams, quick-drying fabric, men's and women's styles.": "100% micro-polyester gym-arc tech, 140 gsm, side-seam build, sweat-deleting fabric and athlete skins for men and women.",
    "100% polyester, 130 gsm, side seams, smooth quick-drying fabric, relaxed unisex cut.": "100% polyester speedrun fabric, 130 gsm, side-seam lore, smooth sweat-evaporation buff and relaxed unisex sigma cut.",
    "100% polyester, 150 gsm, side seams, quick-drying fabric, men's, women's and children's styles.": "100% polyester gym-arc armour, 150 gsm, side-seam build, quick-dry aura and character skins for the entire squad.",
    "65% cotton, 35% polyester, 200 gsm, side seams, silicone finish, men's, women's and children's styles.": "65% cotton + 35% polyester corporate-rizz fusion, 200 gsm boss-tier weight, side seams, silicone glow-up and skins for the whole squad.",
    "Cotton drawstring backpack with an approximately 20×30 cm print": "Cotton gym-arc loot sack with an approximately 20×30 cm back-mounted aura stamp",
    "Baseball or trucker cap": "Baseball or trucker cranium-drip upgrade",
    "Heavy unisex cotton-polyester sweatshirt": "Heavy unisex cotton-polyester winter-grind boss armour",
    "Yellow or orange, sizes S–3XL": "Construction-core yellow or orange glow aura, character sizes S–3XL"
}));

  const brainrotPhrases = [
    [
        "After adding products to the cart",
        "After yoinking legendary loot into the vault"
    ],
    [
        "send an enquiry directly to Druk24",
        "launch the side quest straight into the Druk24 print dungeon"
    ],
    [
        "We will contact you as soon as possible",
        "The print-dungeon squad will slide back before the timeline gets cooked"
    ],
    [
        "during opening hours",
        "while the industrial grindset portal is open"
    ],
    [
        "usually within 15 minutes",
        "usually before your attention span respawns"
    ],
    [
        "full colour on both sides",
        "maximum chromatic aura on both faces"
    ],
    [
        "full colour on one side",
        "maximum chromatic aura on one face"
    ],
    [
        "full colour",
        "maximum chromatic aura"
    ],
    [
        "single-sided printing",
        "one-faced ink cooking"
    ],
    [
        "double-sided printing",
        "two-faced final-boss ink cooking"
    ],
    [
        "single-sided",
        "one-faced sigma build"
    ],
    [
        "double-sided",
        "two-faced final-boss build"
    ],
    [
        "custom size",
        "built-different aura dimensions"
    ],
    [
        "custom dimensions",
        "built-different aura dimensions"
    ],
    [
        "price-list format",
        "NPC damage-chart format"
    ],
    [
        "price list",
        "financial-damage leaderboard"
    ],
    [
        "turnaround time",
        "grindset completion time"
    ],
    [
        "turnaround",
        "grindset completion"
    ],
    [
        "production availability",
        "whether the cooking ritual is available"
    ],
    [
        "production",
        "industrial aura cooking"
    ],
    [
        "artwork changes",
        "pixel-relic aura surgery"
    ],
    [
        "customer-supplied",
        "bring-your-own-drip"
    ],
    [
        "customer",
        "main character"
    ],
    [
        "preliminary order",
        "beta-version side quest"
    ],
    [
        "order enquiry",
        "legendary side quest"
    ],
    [
        "order",
        "quest timeline"
    ],
    [
        "enquiry",
        "side quest"
    ],
    [
        "calculator",
        "rizzulator 67"
    ],
    [
        "printing method",
        "ink-cooking ritual"
    ],
    [
        "printing",
        "ink cooking"
    ],
    [
        "Print",
        "Cook"
    ],
    [
        "price before discount",
        "damage before the aura-preservation buff"
    ],
    [
        "price per",
        "financial damage per"
    ],
    [
        "price",
        "financial damage"
    ],
    [
        "Price",
        "Financial damage"
    ],
    [
        "gross total",
        "final-boss damage total"
    ],
    [
        "gross price",
        "final-boss financial damage"
    ],
    [
        "Gross",
        "Damage after Fanum tax"
    ],
    [
        "quantity discount",
        "stacking-W discount buff"
    ],
    [
        "quantity",
        "loot stack count"
    ],
    [
        "Quantity",
        "Loot stack count"
    ],
    [
        "total",
        "final-boss damage"
    ],
    [
        "Total",
        "Final-boss damage"
    ],
    [
        "minimum order",
        "minimum grind requirement"
    ],
    [
        "minimum",
        "minimum aura threshold"
    ],
    [
        "Minimum",
        "Minimum aura threshold"
    ],
    [
        "Maximum size",
        "MAX GYATT DIMENSIONS"
    ],
    [
        "maximum size",
        "max gyatt dimensions"
    ],
    [
        "Maximum width",
        "MAX GYATT SPAN"
    ],
    [
        "maximum width",
        "max gyatt span"
    ],
    [
        "Maximum",
        "Max aura cap"
    ],
    [
        "maximum",
        "max aura cap"
    ],
    [
        "required sheets",
        "paper slabs demanded by the grind"
    ],
    [
        "required",
        "mandatory or the aura collapses"
    ],
    [
        "Select an image",
        "Summon a pixel relic"
    ],
    [
        "Select",
        "Choose your fighter:"
    ],
    [
        "Choose",
        "Choose your fighter:"
    ],
    [
        "Enter",
        "Drop"
    ],
    [
        "No price list",
        "The sacred financial-damage leaderboard is missing"
    ],
    [
        "No price",
        "No financial-damage lore"
    ],
    [
        "No files",
        "Zero pixel relics"
    ],
    [
        "Could not find",
        "Bro searched Ohio and still could not find"
    ],
    [
        "does not fit",
        "is too built different for"
    ],
    [
        "must be greater than zero",
        "needs positive aura, not zero or debt"
    ],
    [
        "must be a whole number",
        "must be a whole loot unit — no fractional NPCs"
    ],
    [
        "not supported",
        "rejected by the sacred lore engine"
    ],
    [
        "Error",
        "MASSIVE SKILL ISSUE"
    ],
    [
        "Successfully",
        "CERTIFIED MASSIVE W:"
    ],
    [
        "Saved",
        "Lore sealed into canon"
    ],
    [
        "Save",
        "Seal into canon"
    ],
    [
        "Download",
        "Yoink"
    ],
    [
        "Upload",
        "Feed the machine"
    ],
    [
        "Delete",
        "Banish from the timeline"
    ],
    [
        "Remove",
        "Yeet from reality"
    ],
    [
        "Copied",
        "Yoinked"
    ],
    [
        "Sending",
        "Launching the digital pigeon"
    ],
    [
        "items produced",
        "loot units spawned"
    ],
    [
        "finished items",
        "final-form loot units"
    ],
    [
        "items per sheet",
        "loot units per paper slab"
    ],
    [
        "items",
        "loot units"
    ],
    [
        "item",
        "loot unit"
    ],
    [
        "copies",
        "NPC clones"
    ],
    [
        "copy",
        "NPC clone"
    ],
    [
        "pages",
        "lore pages"
    ],
    [
        "page",
        "lore page"
    ],
    [
        "sheets",
        "paper slabs"
    ],
    [
        "sheet",
        "paper slab"
    ],
    [
        "perimeter",
        "edge-lore length"
    ],
    [
        "cutting",
        "hand-slice edging ritual"
    ],
    [
        "board",
        "sigma slab"
    ],
    [
        "film",
        "skibidi adhesive skin"
    ],
    [
        "stickers",
        "peelable aura buffs"
    ],
    [
        "sticker",
        "peelable aura buff"
    ],
    [
        "poster",
        "sigma propaganda poster"
    ],
    [
        "flyer",
        "disposable aura scroll"
    ],
    [
        "business card",
        "pocket rizz licence"
    ],
    [
        "notepad",
        "external brain-storage slab"
    ],
    [
        "binding",
        "thesis armour"
    ],
    [
        "lamination",
        "paper force field"
    ],
    [
        "canvas",
        "museum-aura cloth"
    ],
    [
        "material",
        "crafting loot material"
    ],
    [
        "format",
        "aura container format"
    ],
    [
        "width",
        "gyatt span"
    ],
    [
        "height",
        "vertical rizz"
    ],
    [
        "area",
        "aura footprint"
    ],
    [
        "colour",
        "chromatic aura"
    ],
    [
        "color",
        "chromatic aura"
    ],
    [
        "discount",
        "aura-preservation buff"
    ],
    [
        "standard",
        "NPC-default"
    ],
    [
        "automatic",
        "algorithm-cooked"
    ],
    [
        "manual",
        "hands-on unc"
    ],
    [
        "server",
        "NPC server monolith"
    ],
    [
        "browser",
        "local Ohio timeline"
    ],
    [
        "file",
        "pixel relic"
    ],
    [
        "email",
        "digital pigeon message"
    ],
    [
        "phone",
        "summoning number"
    ],
    [
        "password",
        "sacred access glyph"
    ],
    [
        "PLN",
        "PLN aura coins"
    ]
].sort((a, b) => b[0].length - a[0].length);

  // 0.26.5v: jednowyrazowe wpisy (np. „Materiał”) nie mogą psuć odmienionych form („Materiały” → „Materialy”) — dopasowanie tylko całego wyrazu
  const compoundExact = [...exact.entries()]
    .filter(([key]) => key.length >= 8 || /[\s,;+\/()–—-]/.test(key))
    .sort((a, b) => b[0].length - a[0].length)
    .map(([from, to]) => [from, to, /^\p{L}+$/u.test(from) ? new RegExp(`(?<![\\p{L}\\d])${from}(?![\\p{L}\\d])`, "gu") : null]);

  const originalText = new WeakMap();
  const originalAttributes = new WeakMap();
  const originalValues = new WeakMap();
  let translating = false;
  let queued = false;

  function getLocale() {
    if (language === "en") return "en-GB";
    if (language === "brainrot") return "en-US";
    return "pl-PL";
  }

  function translateString(value) {
    const input = String(value ?? "");
    if (language !== "en" || !input) return input;
    if (input.includes("\n")) return input.split("\n").map(line => translateString(line)).join("\n");
    const leading = input.match(/^\s*/)?.[0] || "";
    const trailing = input.match(/\s*$/)?.[0] || "";
    const core = input.slice(leading.length, input.length - trailing.length || input.length);
    if (!core) return input;
    if (exact.has(core)) return leading + exact.get(core) + trailing;
    for (const [pattern, build] of patterns) {
      const match = core.match(pattern);
      if (match) return leading + build(...match) + trailing;
    }
    if (looksEnglish(core)) return input;
    let output = core;
    for (const [from, to, wholeWord] of compoundExact) output = wholeWord ? output.replace(wholeWord, () => to) : output.split(from).join(to);
    for (const [pattern, to] of wordPatterns) output = output.replace(pattern, to);
    for (const [from, to] of phrases) output = output.split(from).join(to);
    output = output
      .replace(/\b(\d+)\s+rz\.\b/g, "$1 rows")
      .replace(/\b(\d+)\s+kol\.\b/g, "$1 cols")
      .replace(/\b(\d+)\s+kart\b/g, "$1 sheets")
      .replace(/\b(\d+)\s+kompletów\b/g, "$1 sets")
      .replace(/\b(\d+)\s+kopii\b/g, "$1 copies")
      .replace(/\b(\d+)\s+arkuszy\b/g, "$1 sheets")
      .replace(/\bCena\b/g, "Price")
      .replace(/(?<![\p{L}\d])Ilość(?![\p{L}\d])/gu, "Quantity")
      .replace(/\bWariant\b/g, "Variant")
      .replace(/\bPapier\b/g, "Paper")
      .replace(/(?<![\p{L}\d])Materiał(?![\p{L}\d])/gu, "Material")
      .replace(/(?<![\p{L}\d])Szerokość(?![\p{L}\d])/gu, "Width")
      .replace(/(?<![\p{L}\d])Wysokość(?![\p{L}\d])/gu, "Height")
      .replace(/(?<![\p{L}\d])Łącznie(?![\p{L}\d])/gu, "Total")
      .replace(/\bDodatkowych\b/g, "Extra")
      .replace(/\bWymiar\b/g, "Size")
      .replace(/\bRozmiar\b/g, "Size")
      .replace(/\bKolor\b/g, "Colour")
      .replace(/\bCzas realizacji\b/g, "Turnaround time")
      .replace(/\bOd\b/g, "From")
      .replace(/\bod\b/g, "from")
      .replace(/\bdo\b/g, "to")
      .replace(/\bsztuk\b/g, "items")
      .replace(/\bsztuki\b/g, "items")
      .replace(/\bsztuka\b/g, "item")
      .replace(/\bszt\.\b/g, "pcs")
      .replace(/(?<![\p{L}\d])zł(?![\p{L}\d])/gu, "PLN")
      .replace(/\bmb\b/g, "linear m")
      .replace(/\bDruk\b/g, "Printing")
      .replace(/\bdruk\b/g, "printing")
      .replace(/\bplik\b/g, "file")
      .replace(/\bfolia\b/g, "film")
      .replace(/\bpłyta\b/g, "board")
      .replace(/\bkolor\b/g, "colour")
      .replace(/stron(?=\s|$|[,.])/g, "pages")
      .replace(/egz\./g, "copies")
      .replace(/\bpo\b/g, "with")
      .replace(/\bCyfrowy\b/g, "Digital")
      .replace(/\bcyfrowy\b/g, "digital")
      .replace(/\bKolorowy\b/g, "Colour")
      .replace(/\bkolorowy\b/g, "colour")
      .replace(/\bJednostronny\b/g, "Single-sided")
      .replace(/\bjednostronny\b/g, "single-sided")
      .replace(/\bJednostronne\b/g, "Single-sided")
      .replace(/\bjednostronne\b/g, "single-sided")
      .replace(/\bDwustronny\b/g, "Double-sided")
      .replace(/\bdwustronny\b/g, "double-sided")
      .replace(/\bDwustronne\b/g, "Double-sided")
      .replace(/\bdwustronne\b/g, "double-sided")
      .replace(/\bNakład\b/g, "Quantity")
      .replace(/\bZadruk\b/g, "Printing sides")
      .replace(/(?<![\p{L}\d])Materiał(?![\p{L}\d])/gu, "Material")
      .replace(/(?<![\p{L}\d])Łączna powierzchnia(?![\p{L}\d])/gu, "Total area")
      .replace(/\bMinimum zamówienia\b/g, "Minimum order")
      .replace(/\bPróg cenowy\b/g, "Price tier");
    for (const [pattern, to] of singulars) output = output.replace(pattern, to);
    return leading + output + trailing;
  }

  function shouldSkipElement(element) {
    if (!element) return true;
    return Boolean(element.closest("script, style, code, pre, [data-no-translate]"));
  }

  function translateTextNode(node) {
    if (!node || shouldSkipElement(node.parentElement)) return;
    const current = node.nodeValue || "";
    let source = originalText.get(node);
    if (source == null) {
      source = current;
      originalText.set(node, source);
    } else if (language !== "pl" && current !== translateForLanguage(source) && current !== source) {
      source = current;
      originalText.set(node, source);
    }
    const target = translateForLanguage(source);
    if (node.nodeValue !== target) node.nodeValue = target;
  }

  function translateFromSource(source) {
    const previous = language;
    language = "en";
    const result = translateString(source);
    language = previous;
    return result;
  }

  function translateBrainrotFromSource(source) {
    const english = translateFromSource(source);
    const input = String(english ?? "");
    if (!input) return input;
    if (input.includes("\n")) return input.split("\n").map(line => translateBrainrotFromSource(line)).join("\n");
    const leading = input.match(/^\s*/)?.[0] || "";
    const trailing = input.match(/\s*$/)?.[0] || "";
    const core = input.slice(leading.length, input.length - trailing.length || input.length);
    if (!core) return input;
    if (brainrotExact.has(core)) return leading + brainrotExact.get(core) + trailing;
    let output = core;
    for (const [from, to] of brainrotPhrases) output = output.split(from).join(to);
    return leading + output + trailing;
  }

  function translateForLanguage(source, targetLanguage = language) {
    if (targetLanguage === "en") return translateFromSource(source);
    if (targetLanguage === "brainrot") return translateBrainrotFromSource(source);
    return String(source ?? "");
  }


  function translateAttributes(element) {
    if (!element || shouldSkipElement(element)) return;
    const names = ["placeholder", "aria-label", "title", "alt"];
    let stored = originalAttributes.get(element);
    if (!stored) {
      stored = {};
      originalAttributes.set(element, stored);
    }
    names.forEach(name => {
      if (!element.hasAttribute(name)) return;
      const current = element.getAttribute(name) || "";
      if (!(name in stored)) stored[name] = current;
      else if (language !== "pl" && current !== translateForLanguage(stored[name]) && current !== stored[name]) stored[name] = current;
      const target = translateForLanguage(stored[name]);
      if (element.getAttribute(name) !== target) element.setAttribute(name, target);
    });
  }

  function translateReadonlyValue(element) {
    if (!(element instanceof HTMLInputElement || element instanceof HTMLTextAreaElement)) return;
    if (!element.readOnly) return;
    const current = element.value || "";
    let source = originalValues.get(element);
    if (source == null || (current !== translateForLanguage(source) && current !== source)) {
      source = current;
      originalValues.set(element, source);
    }
    const target = translateForLanguage(source);
    if (element.value !== target) element.value = target;
  }

  function translateTree(root) {
    if (!root) return;
    translating = true;
    try {
      if (root.nodeType === Node.TEXT_NODE) translateTextNode(root);
      if (root.nodeType === Node.ELEMENT_NODE) {
        translateAttributes(root);
        translateReadonlyValue(root);
      }
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
      let node;
      while ((node = walker.nextNode())) {
        if (node.nodeType === Node.TEXT_NODE) translateTextNode(node);
        else {
          translateAttributes(node);
          translateReadonlyValue(node);
        }
      }
    } finally {
      translating = false;
    }
  }

  function queueTranslate() {
    if (queued) return;
    queued = true;
    queueMicrotask(() => {
      queued = false;
      translateTree(document.body);
      updateToggle();
    });
  }

  function updateToggle() {
    const button = document.getElementById("languageToggle");
    if (!button) return;
    const label = language === "pl" ? "EN" : "PL";
    const ariaLabel = language === "pl" ? "Switch language to English" : "Przełącz język na polski";
    const title = language === "pl" ? "English" : "Polski";
    if (button.textContent !== label) button.textContent = label;
    if (button.getAttribute("aria-label") !== ariaLabel) button.setAttribute("aria-label", ariaLabel);
    if (button.getAttribute("title") !== title) button.setAttribute("title", title);
  }

  function setLanguage(next, persist = true) {
    language = supported.has(next) ? next : "pl";
    document.documentElement.lang = language === "pl" ? "pl" : "en";
    document.documentElement.dataset.language = language;
    if (persist && persistentLanguages.has(language)) {
      try { localStorage.setItem(STORAGE_KEY, language); } catch {}
    }
    translateTree(document.body);
    updateToggle();
    document.dispatchEvent(new CustomEvent("drukulator:languagechange", { detail: { language } }));
  }

  function setup() {
    document.documentElement.lang = language === "pl" ? "pl" : "en";
    document.documentElement.dataset.language = language;
    const button = document.getElementById("languageToggle");
    if (button) button.addEventListener("click", () => setLanguage(language === "pl" ? "en" : "pl"));
    updateToggle();
    translateTree(document.body);

    const observer = new MutationObserver(mutations => {
      if (translating) return;
      for (const mutation of mutations) {
        if (mutation.type === "characterData") translateTextNode(mutation.target);
        mutation.addedNodes.forEach(node => translateTree(node));
      }
      updateToggle();
    });
    observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: false });
    document.addEventListener("input", queueTranslate, true);
    document.addEventListener("change", queueTranslate, true);

    const nativeAlert = window.alert.bind(window);
    const nativeConfirm = window.confirm.bind(window);
    window.alert = message => nativeAlert(translateForLanguage(String(message)));
    window.confirm = message => nativeConfirm(translateForLanguage(String(message)));
  }

  window.DrukulatorI18n = {
    getLanguage: () => language,
    getLocale,
    translate: value => translateForLanguage(String(value ?? "")),
    setLanguage,
    refresh: queueTranslate
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", setup, { once: true });
  else setup();
})();
