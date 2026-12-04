<?php
/** Obraz wersji wizualizacji dla zalogowanych z uprawnieniem „proofs_manage” (także szkice, których klient jeszcze nie widzi). */

declare(strict_types=1);

ini_set('display_errors', '0');
header('Cache-Control: private, no-store, max-age=0');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: no-referrer');

function d24_proofs_image_stop(int $status, string $message): void
{
    http_response_code($status);
    header('Content-Type: text/plain; charset=utf-8');
    echo $message;
    exit;
}

$wp_load = dirname(__DIR__, 2) . '/wp-load.php';
if (!is_file($wp_load)) {
    d24_proofs_image_stop(500, 'Nie znaleziono WordPressa.');
}
require_once $wp_load;
require_once dirname(__DIR__) . '/staff-auth-lib.php';
require_once dirname(__DIR__) . '/wizualki-lib.php';

d24_staff_install();
$user = d24_staff_current_user();
if (!$user) {
    d24_proofs_image_stop(401, 'Zaloguj się.');
}
if (!d24_proofs_can($user) || !d24_proofs_install()) {
    d24_proofs_image_stop(403, 'Brak dostępu.');
}

$path = '';
try {
    $version = d24_proofs_version_row((int) ($_GET['id'] ?? 0), (int) ($_GET['v'] ?? 0));
    if ($version && !empty($_GET['x'])) {   // obraz dodatkowy tej wersji
        $extra = d24_proofs_extra_row((int) $_GET['id'], (int) $_GET['x']);
        $version = $extra && (int) $extra['version'] === (int) $version['version'] ? $extra : null;
    }
    $path = $version ? d24_proofs_file_path($version) : '';
} catch (RuntimeException $error) {
    $path = '';
}
if ($path === '' || !is_file($path)) {
    d24_proofs_image_stop(404, 'Nie ma takiego obrazu.');
}
header('Content-Type: image/jpeg');
header('Content-Length: ' . (string) filesize($path));
header('Content-Security-Policy: sandbox');
if (!empty($_GET['dl'])) {
    $proof = d24_proofs_get((int) $_GET['id']);
    $slug = strtolower(trim((string) preg_replace('/[^a-zA-Z0-9]+/', '-', remove_accents_safe((string) ($proof['title'] ?? ''))), '-'));
    header('Content-Disposition: attachment; filename="druk24-' . ($slug !== '' ? $slug : 'wizualizacja') . '-v' . (int) $_GET['v'] . (!empty($_GET['x']) ? '-' . (int) $_GET['x'] : '') . '.jpg"');
}
while (ob_get_level() > 0) {
    ob_end_clean();
}
readfile($path);
