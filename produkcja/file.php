<?php
/** Pobieranie pliku zlecenia — tylko dla zalogowanych z dostępem do zleceń. */

declare(strict_types=1);

ini_set('display_errors', '0');
header('Cache-Control: private, no-store, max-age=0');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: no-referrer');

function d24_jobs_file_stop(int $status, string $message): void
{
    http_response_code($status);
    header('Content-Type: text/plain; charset=utf-8');
    echo $message;
    exit;
}

$wp_load = dirname(__DIR__, 2) . '/wp-load.php';
if (!is_file($wp_load)) {
    d24_jobs_file_stop(500, 'Nie znaleziono WordPressa.');
}
require_once $wp_load;
require_once dirname(__DIR__) . '/staff-auth-lib.php';
require_once __DIR__ . '/lib.php';

d24_staff_install();
$user = d24_staff_current_user();
if (!$user) {
    d24_jobs_file_stop(401, 'Zaloguj się, aby pobrać plik.');
}
if (!d24_jobs_perms($user)['view'] || !d24_jobs_install()) {
    d24_jobs_file_stop(403, 'Brak dostępu.');
}

try {
    $file = d24_jobs_file((int) ($_GET['id'] ?? 0));
    $path = $file ? d24_jobs_file_path($file) : '';
    $stream = $path !== '' && is_file($path) ? fopen($path, 'rb') : false;
} catch (RuntimeException $error) {
    $stream = false;
}
if (empty($stream)) {
    d24_jobs_file_stop(404, 'Pliku już nie ma.');
}

header('Content-Type: application/octet-stream');
header('Content-Disposition: attachment; filename="plik"; filename*=UTF-8\'\'' . rawurlencode((string) $file['original_name']));
header('Content-Length: ' . (string) filesize($path));
header('Content-Security-Policy: sandbox');
while (ob_get_level() > 0) {
    ob_end_clean();
}
while (!feof($stream) && !connection_aborted()) {
    echo fread($stream, 1048576);
    flush();
}
fclose($stream);
