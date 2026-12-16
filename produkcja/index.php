<?php
/**
 * Druk24 Produkcja — tablica zleceń. Wejście tylko dla osób zalogowanych jak do panelu pracowniczego.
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
require_once __DIR__ . '/lib.php';

header('Content-Type: text/html; charset=utf-8');
header('Cache-Control: private, no-store, max-age=0');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: SAMEORIGIN');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: same-origin');

function d24_jobs_message_page(int $status, string $title, string $text, string $href, string $label): void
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
    // Ukrytej bramki panelu nie obchodzimy: formularz logowania pojawia się dopiero po jej otwarciu.
    if (d24_staff_gate_is_open()) {
        wp_safe_redirect(home_url('/' . basename(dirname(__DIR__)) . '/staff-login.php'));
        exit;
    }
    d24_jobs_message_page(401, 'Najpierw się zaloguj', 'Zaloguj się tak jak do panelu pracowniczego, a potem otwórz tę stronę jeszcze raz.', '../', 'Przejdź do sklepu');
}
if (!d24_jobs_perms($user)['view']) {
    d24_jobs_message_page(403, 'Brak dostępu do zleceń', 'Administrator może go włączyć w panelu, w zakładce Pracownicy (podgląd zleceń).', '../staff-panel.php', 'Wróć do panelu');
}

$version = (string) max(filemtime(__DIR__ . '/app.js'), filemtime(__DIR__ . '/import.js'), filemtime(__DIR__ . '/picker.js'), filemtime(__DIR__ . '/app.css'));
$calculators = dirname(__DIR__) . '/js/calculators.js';
$calculators_version = is_file($calculators) ? (string) filemtime($calculators) : '0';
?>
<!doctype html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="robots" content="noindex,nofollow">
  <title>Druk24 Produkcja</title>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&amp;display=swap">
  <link rel="stylesheet" href="app.css?v=<?php echo esc_attr($version); ?>">
</head>
<body>
<div class="banner offline" id="offline" role="status" hidden>Brak połączenia z serwerem. Widzisz ostatnio pobrane dane.</div>
<header>
  <div class="brand">
    <strong>Druk24 Produkcja</strong>
    <div class="cmyk" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
  </div>
  <input class="search" id="search" type="search" placeholder="Szukaj zlecenia lub klienta" aria-label="Szukaj zlecenia lub klienta">
  <div class="seg" id="filter" role="group" aria-label="Które zlecenia">
    <button data-f="all">Wszystkie</button><button data-f="mine">Moje</button><button data-f="free">Wolne</button>
  </div>
  <button id="importBtn" hidden>Importuj</button>
  <button class="primary" id="newBtn" hidden>Nowe zlecenie</button>
  <div class="who">
    <strong id="meName"></strong>
    <button class="plain" id="soundBtn">Dźwięk: wł.</button>
    <button class="plain" id="notifyBtn" hidden>Włącz powiadomienia</button>
    <button class="plain" id="settingsBtn" hidden>Ustawienia</button>
    <?php if (d24_jobs_proofs_available($user)) : ?><a href="../wizualki/">Wizualki</a><?php endif; ?>
    <a href="../staff-panel.php">Panel</a>
    <a href="../staff-logout.php">Wyloguj</a>
  </div>
</header>

<div class="alarms" id="alarms" role="alert" hidden></div>
<div class="banner" id="filesBanner" hidden></div>

<section class="day" aria-label="Terminy na dziś">
  <div class="day-head">
    <h1 id="dayTitle">Dziś</h1>
    <div class="tally" id="tally"></div>
    <span class="hint">Przeciągnij pasek, żeby zmienić godzinę</span>
  </div>
  <div class="axis-scroll" id="axisScroll"><div class="axis" id="axis"></div></div>
</section>

<section class="folders" id="folders" aria-label="Teczki" hidden></section>
<nav class="tabs" id="tabs" aria-label="Etapy"></nav>
<main class="board" id="board"><p class="empty">Wczytuję zlecenia…</p></main>
<div class="under">
  <button class="plain" id="archiveBtn">Wydane i anulowane</button>
  <button class="plain" id="selectBtn" hidden>Zaznacz i usuń zlecenia</button>
</div>
<div class="selbar" id="selbar" role="region" aria-label="Usuwanie zaznaczonych zleceń" hidden>
  <span id="selCount" aria-live="polite"></span>
  <span class="row">
    <button type="button" id="selAll">Zaznacz widoczne</button>
    <button type="button" id="selNone">Odznacz</button>
    <button type="button" class="danger" id="selDelete" disabled>Usuń zaznaczone…</button>
    <button type="button" class="primary" id="selDone">Gotowe</button>
  </span>
</div>

<div class="selbar foldsel" id="foldbar" role="region" aria-label="Łączenie zleceń w teczkę" hidden>
  <span id="foldCount" aria-live="polite"></span>
  <span class="row">
    <select id="foldTarget" aria-label="Do której teczki"></select>
    <input id="foldName" type="text" maxlength="60" placeholder="Nazwa teczki, np. nazwa klienta" aria-label="Nazwa nowej teczki" autocomplete="off">
    <button type="button" id="foldAll">Zaznacz widoczne</button>
    <button type="button" id="foldNone">Odznacz</button>
    <button type="button" class="primary" id="foldGo" disabled>Utwórz teczkę</button>
    <button type="button" id="foldDone">Anuluj</button>
  </span>
</div>

<div class="shade" id="shade" hidden></div>
<aside class="drawer" id="drawer" hidden role="dialog" aria-modal="true" aria-label="Karta zlecenia"></aside>
<div class="toasts" id="toasts" aria-live="polite"></div>
<input type="file" id="filePicker" multiple hidden>
<div class="session" id="session" hidden>
  <div><h2>Sesja wygasła</h2><p>Zaloguj się ponownie tak jak do panelu pracowniczego, potem odśwież tę stronę.</p>
  <p><a class="button primary" href="../" target="_blank" rel="noopener">Otwórz sklep online</a> <button id="reloadBtn">Odśwież</button></p></div>
</div>
<script src="../js/calculators.js?v=<?php echo esc_attr($calculators_version); ?>"></script>
<script src="picker.js?v=<?php echo esc_attr($version); ?>"></script>
<script src="import.js?v=<?php echo esc_attr($version); ?>"></script>
<script src="app.js?v=<?php echo esc_attr($version); ?>"></script>
</body>
</html>
