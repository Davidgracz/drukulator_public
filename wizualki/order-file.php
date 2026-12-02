<?php
/**
 * Grafika ze zlecenia z Produkcji dla edytora wizualek: oryginał albo miniatura (?thumb=1).
 * Wejście ma tylko ktoś, kto ma zarówno uprawnienie „proofs_manage”, jak i dostęp do zleceń.
 */

declare(strict_types=1);

ini_set('display_errors', '0');
header('Cache-Control: private, max-age=600');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: no-referrer');
header('Content-Security-Policy: sandbox');

function d24_proofs_order_file_stop(int $status, string $message): void
{
    http_response_code($status);
    header('Cache-Control: private, no-store, max-age=0');
    header('Content-Type: text/plain; charset=utf-8');
    echo $message;
    exit;
}

$wp_load = dirname(__DIR__, 2) . '/wp-load.php';
if (!is_file($wp_load)) {
    d24_proofs_order_file_stop(500, 'Nie znaleziono WordPressa.');
}
require_once $wp_load;
require_once dirname(__DIR__) . '/staff-auth-lib.php';
require_once dirname(__DIR__) . '/wizualki-lib.php';

d24_staff_install();
$user = d24_staff_current_user();
if (!$user) {
    d24_proofs_order_file_stop(401, 'Zaloguj się.');
}
if (!d24_proofs_can($user) || !d24_proofs_can_orders($user)) {
    d24_proofs_order_file_stop(403, 'Brak dostępu.');
}

try {
    $file = d24_proofs_order_file((int) ($_GET['id'] ?? 0));
} catch (RuntimeException $error) {
    $file = null;
}
if (!$file) {
    d24_proofs_order_file_stop(404, 'Pliku już nie ma.');
}
$path = (string) $file['path'];
$size = (int) filesize($path);
if ($size > D24_PROOFS_ORDER_IMAGE_MAX) {
    d24_proofs_order_file_stop(413, 'Ten plik jest za duży na wizualizację.');
}
$type = d24_proofs_sniff_image($path);
if ($type === '') {
    d24_proofs_order_file_stop(415, 'To nie jest obraz, który da się wstawić do edytora.');
}

while (ob_get_level() > 0) {
    ob_end_clean();
}
if (!empty($_GET['thumb'])) {
    $thumb = d24_proofs_thumbnail($path, $type);
    if ($thumb) {
        header('Content-Type: ' . $thumb['type']);
        header('Content-Length: ' . (string) strlen($thumb['data']));
        echo $thumb['data'];
        exit;
    }
    if ($type !== 'image/svg+xml' || $size > 2097152) {
        d24_proofs_order_file_stop(404, 'Brak miniatury.');
    }
}
header('Content-Type: ' . $type);
header('Content-Length: ' . (string) $size);
readfile($path);
