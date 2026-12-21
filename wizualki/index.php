<?php
/**
 * Druk24 Wizualki — wizualizacje dla klientów (np. koszulki z nadrukiem). Wejście tylko dla osób z uprawnieniem „proofs_manage”.
 */

declare(strict_types=1);

ini_set('display_errors', '0');

$wp_load = dirname(__DIR__, 2) . '/wp-load.php';
if (!is_file($wp_load)) {
    http_response_code(500);
    exit('Nie znaleziono WordPressa.');
}
require_once $wp_load;
require_once dirname(__DIR__) . '/staff-auth-lib.php';
require_once dirname(__DIR__) . '/wizualki-lib.php';

header('Content-Type: text/html; charset=utf-8');
header('Cache-Control: private, no-store, max-age=0');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: SAMEORIGIN');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: same-origin');

function d24_proofs_message_page(int $status, string $title, string $text, string $href, string $label): void
{
    http_response_code($status);
    echo '<!doctype html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">';
    echo '<title>' . esc_html($title) . '</title><link rel="stylesheet" href="app.css?v=1"></head><body><main class="message"><h1>' . esc_html($title) . '</h1><p>' . esc_html($text) . '</p>';
    echo '<p><a class="button primary" href="' . esc_attr($href) . '">' . esc_html($label) . '</a></p></main></body></html>';
    exit;
}

d24_staff_install();
$user = d24_staff_current_user();
if (!$user) {
    if (d24_staff_gate_is_open()) {
        wp_safe_redirect(home_url('/' . basename(dirname(__DIR__)) . '/staff-login.php'));
        exit;
    }
    d24_proofs_message_page(401, 'Najpierw się zaloguj', 'Zaloguj się tak jak do panelu pracowniczego, a potem otwórz tę stronę jeszcze raz.', '../', 'Przejdź do sklepu');
}
if (!d24_proofs_can($user)) {
    d24_proofs_message_page(403, 'Brak dostępu do wizualizacji', 'Administrator może go włączyć w panelu, w zakładce Pracownicy (uprawnienie „Wizualizacje dla klientów”).', '../staff-panel.php', 'Wróć do panelu');
}

$version = (string) max(filemtime(__DIR__ . '/app.js'), filemtime(__DIR__ . '/editor.js'), filemtime(__DIR__ . '/app.css'), filemtime(__DIR__ . '/swatches.json'));
?>
<!doctype html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="robots" content="noindex,nofollow">
  <title>Druk24 Wizualki</title>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&amp;display=swap">
  <link rel="stylesheet" href="app.css?v=<?php echo esc_attr($version); ?>">
</head>
<body>
<header>
  <div class="brand">
    <strong>Druk24 Wizualki</strong>
    <div class="cmyk" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
  </div>
  <div class="newbar">
    <button class="primary" id="newTshirt">Nowa wizualizacja koszulek</button>
    <button id="newImage">Wgraj gotowy obraz</button>
  </div>
  <div class="who">
    <strong id="meName"></strong>
    <a href="../produkcja/">Produkcja</a>
    <a href="../staff-panel.php">Panel</a>
    <a href="../staff-logout.php">Wyloguj</a>
  </div>
</header>
<div class="banner" id="banner" hidden></div>
<div class="layout" id="layout" data-view="list">
  <aside class="listcol" aria-label="Lista wizualizacji">
    <input type="search" id="search" placeholder="Szukaj: nazwa, klient, e-mail" aria-label="Szukaj wizualizacji">
    <div class="seg" id="filter" role="group" aria-label="Filtr">
      <button data-f="all" aria-pressed="true">Wszystkie</button><button data-f="draft" aria-pressed="false">Szkice</button><button data-f="sent" aria-pressed="false">Czekają</button><button data-f="answered" aria-pressed="false">Odpowiedzi</button>
    </div>
    <ul class="plist" id="plist"><li class="empty">Wczytuję…</li></ul>
  </aside>
  <section class="viewcol" id="view" aria-live="polite"></section>
</div>
<dialog id="sendDlg">
  <form method="dialog" id="sendForm">
    <h2>Wyślij do klienta</h2>
    <div id="sendThumbs" class="sthumbs one"></div>
    <p class="note" id="sendSetNote"></p>
    <label for="sendTo">Adres e-mail klienta</label>
    <input type="email" id="sendTo" required autocomplete="off">
    <label for="sendSubject">Temat</label>
    <input type="text" id="sendSubject" maxlength="190" required>
    <label for="sendMessage">Treść wiadomości</label>
    <textarea id="sendMessage" rows="8" maxlength="4000" required></textarea>
    <p class="note" id="sendNote">Klient dostanie maila z wizualizacją w załączniku i przyciskami „Wszystko OK” oraz „Mam uwagi”. Mail wychodzi z koszulki@druk24.szczecin.pl, tam też trafią odpowiedzi klienta na maila; ukryta kopia idzie na ten sam adres.</p>
    <p class="error" id="sendError" role="alert" hidden></p>
    <div class="row">
      <button type="button" id="sendCancel">Anuluj</button>
      <button type="submit" class="primary" id="sendGo">Wyślij</button>
    </div>
  </form>
</dialog>
<dialog id="attachDlg">
  <h2>Dołącz wizualizacje z edytora</h2>
  <input type="search" id="attachQ" placeholder="Nazwa, klient, e-mail albo zlecenie" aria-label="Szukaj wizualizacji do dołączenia" autocomplete="off">
  <ul class="alist" id="attachList"></ul>
  <p class="note">Do wysyłki trafia aktualny obraz wybranej wizualizacji (kopia). Tamta wizualizacja zostaje osobno na liście i niczego w niej to nie zmienia.</p>
  <p class="error" id="attachError" role="alert" hidden></p>
  <div class="row"><button type="button" id="attachCancel">Anuluj</button><button type="button" class="primary" id="attachGo" disabled>Dołącz zaznaczone</button></div>
</dialog>
<dialog id="orderDlg">
  <h2>Wybierz zlecenie z Produkcji</h2>
  <input type="search" id="orderQ" placeholder="Numer, nazwa albo klient" aria-label="Szukaj zlecenia" autocomplete="off">
  <ul class="olist" id="orderList"></ul>
  <p class="note">Bez frazy widać zlecenia z tablicy, od najnowszych. Wpisz numer lub nazwisko, żeby znaleźć też zakończone.</p>
  <div class="row"><button type="button" id="orderCancel">Anuluj</button></div>
</dialog>
<div class="toasts" id="toasts" aria-live="polite"></div>
<script src="editor.js?v=<?php echo esc_attr($version); ?>"></script>
<script src="app.js?v=<?php echo esc_attr($version); ?>"></script>
</body>
</html>
