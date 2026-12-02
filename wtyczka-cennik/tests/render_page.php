<?php
// Użycie: php render_page.php kod_strony.txt  — zamienia skróty [d24_cena …] na wartości z cennika (jak zrobi to WordPress).
require __DIR__ . '/stubs.php';
require __DIR__ . '/../druk24-cennik/druk24-cennik.php';
$html = file_get_contents($argv[1]);
echo preg_replace_callback('/\[d24_cena k="([^"]*)"\]/u', function ($m) {
    return call_user_func($GLOBALS['sc']['d24_cena'], array('k' => html_entity_decode($m[1])));
}, $html);
