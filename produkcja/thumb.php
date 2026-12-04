<?php
/** Miniatura obrazu ze zlecenia (kafelek na tablicy i karta) — tylko dla zalogowanych z dostępem do zleceń. */

declare(strict_types=1);

ini_set('display_errors', '0');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: no-referrer');
header('Content-Security-Policy: sandbox');

function d24_jobs_thumb_stop(int $status, string $message): void
{
    http_response_code($status);
    header('Cache-Control: private, no-store, max-age=0');
    header('Content-Type: text/plain; charset=utf-8');
    echo $message;
    exit;
}

$wp_load = dirname(__DIR__, 2) . '/wp-load.php';
if (!is_file($wp_load)) {
    d24_jobs_thumb_stop(500, 'Nie znaleziono WordPressa.');
}
require_once $wp_load;
require_once dirname(__DIR__) . '/staff-auth-lib.php';
require_once __DIR__ . '/lib.php';

d24_staff_install();
$user = d24_staff_current_user();
if (!$user) {
    d24_jobs_thumb_stop(401, 'Zaloguj się.');
}
if (!d24_jobs_perms($user)['view'] || !d24_jobs_install()) {
    d24_jobs_thumb_stop(403, 'Brak dostępu.');
}

try {
    $file = d24_jobs_file((int) ($_GET['id'] ?? 0));
    if (!$file) {
        d24_jobs_thumb_stop(404, 'Pliku już nie ma.');
    }
    // Plik o danym id nigdy się nie zmienia, więc przeglądarka może trzymać miniaturę i nie pytać o nią przy każdym odświeżeniu tablicy.
    $etag = '"d24t-' . (int) $file['id'] . '"';
    if (trim((string) ($_SERVER['HTTP_IF_NONE_MATCH'] ?? '')) === $etag) {
        header('ETag: ' . $etag);
        header('Cache-Control: private, max-age=86400');
        http_response_code(304);
        exit;
    }
    $thumb = d24_jobs_thumb($file);
} catch (RuntimeException $error) {
    d24_jobs_thumb_stop(404, 'Pliku już nie ma.');
}
if (!$thumb) {
    d24_jobs_thumb_stop(415, 'To nie jest obraz, który da się pokazać jako miniatura.');
}

header('Content-Type: ' . $thumb['type']);
header('Content-Length: ' . (string) strlen($thumb['data']));
header('ETag: ' . $etag);
header('Cache-Control: private, max-age=86400');
echo $thumb['data'];
