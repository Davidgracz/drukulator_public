# Druk24 online 0.26.57

## Strona główna na telefonie: banery z kodami na dole
- Banery „Online zawsze taniej” (DRUK10) i „W tym tygodniu” (WIZYT20) razem z gwiazdką o niełączeniu promocji stoją na telefonie (szerokość do 760 px) **na samym dole strony głównej**, pod produktami i paskiem informacji. Wcześniej wisiały na górze i spychały produkty poza pierwszy ekran.
- Na telefonie na górze jest więc od razu: koszyk, dane kontaktowe i lista „Od czego chcesz zacząć?”.
- Na komputerze i tablecie nic się nie zmienia (banery po prawej, jak w 0.26.54). Przycisk „Kopiuj kod”, konfiguracja `data/home-promos.json` i cotygodniowa wymiana drugiego banera działają tak samo.
- Zmiana jest tylko w CSS (`assets/order-experience-239.css`): w widoku telefonu kontener strony głównej jest kolumną, a blok z banerami ma `order: 99`. Gdyby baner miał na telefonie całkiem zniknąć, wystarczy tam `display: none` dla `.home-conversion-hero`.

## Testy
- `tests/home_promos_02654_browser.py` (52 sprawdzenia): na telefonie banery są pod paskiem informacji, produkty są na górze strony, brak poziomego przewijania; nowy zrzut `glowna-telefon-dol.png`.
