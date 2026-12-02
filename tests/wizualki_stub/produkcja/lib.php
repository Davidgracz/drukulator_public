<?php
// Atrapa produkcja/lib.php: tylko katalog na pliki.
if (!defined('ABSPATH')) { exit; }
function d24_jobs_files_root(): string
{
    $dir = getenv('D24_STUB_DIR') . '/files';
    if (!is_dir($dir)) { mkdir($dir, 0700, true); }
    return $dir;
}
