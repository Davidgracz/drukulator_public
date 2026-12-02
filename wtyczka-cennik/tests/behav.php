<?php
require __DIR__ . '/stubs.php';
require __DIR__ . '/../druk24-cennik/druk24-cennik.php';
function t($ok, $m) { echo ($ok ? 'ok   ' : 'FAIL ') . $m . "\n"; }
$a = do_sc('d24_cennik', ['tabela' => 'rollup', 'h' => '2']);
t(strpos($a, '<style id="d24-cennik-css">') === 0, 'CSS wypisany przy pierwszym użyciu');
t(strpos($a, '<h2 class="d24c-title">') !== false, 'h="2" daje nagłówek h2');
$b = do_sc('d24_cennik', ['tabela' => 'laminowanie']);
t(strpos($b, '<style') === false, 'CSS tylko raz na stronę');
t(strpos($b, '<h3 class="d24c-title">') !== false, 'domyślny nagłówek h3');
$c = do_sc('d24_cennik', ['tabela' => 'laminowanie', 'h' => '0']);
t(strpos($c, 'd24c-title') === false, 'h="0" ukrywa nagłówek');
$d = do_sc('d24_cennik', ['strona' => 'nie-ma-takiej']);
t(strpos($d, '<!-- d24_cennik: Nieznana strona') !== false && strpos($d, 'd24c-warn') === false, 'odwiedzający widzi tylko komentarz HTML przy błędzie');
putenv('D24_ADMIN=1');
$e = do_sc('d24_cennik', ['strona' => 'nie-ma-takiej']);
t(strpos($e, 'd24c-warn') !== false, 'zalogowany edytor widzi ostrzeżenie');
$f = do_sc('d24_cennik', []);
t(strpos($f, 'd24c-warn') !== false, 'puste wywołanie → podpowiedź dla edytora');
$g = do_sc('d24_cennik', ['tabela' => 'taxi,naklejki']);
t(substr_count($g, '<table') === 2, 'lista tabel po przecinku');
$h = do_sc('d24_cennik', ['tabela' => 'laminowanie', 'brutto' => 'tak']);
t(strpos($h, 'cenami brutto') !== false, 'brutto="tak" dopisuje zdanie');
$i = do_sc('d24_cennik', ['strona' => 'wizytowki-i-papier-firmowy']);
t(substr_count($i, '<table') === 4, 'alias strony wizytowki-i-papier-firmowy działa');
// XSS: tytuł/opis z cennika są escapowane
$x = do_sc('d24_cennik', ['tabela' => '<script>alert(1)</script>']);
t(strpos($x, '<script>alert') === false, 'nieprawidłowa nazwa tabeli nie przechodzi do HTML');
// purge hook
$GLOBALS['purged'] = 0; add_action('d24_cennik_purged', function () { $GLOBALS['purged']++; });
do_action('drukulator_prices_saved');
t($GLOBALS['purged'] === 1, 'hak drukulator_prices_saved czyści cache');
