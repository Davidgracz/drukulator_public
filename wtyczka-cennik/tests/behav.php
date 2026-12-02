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
// --- [d24_cena]: pojedyncze ceny w tekście ---
putenv('D24_ADMIN=0');
$p = function ($k, $extra = []) { return call_user_func($GLOBALS['sc']['d24_cena'], array_merge(['k' => $k], $extra)); };
t($p('ulotki|Cyfrowy|Standard|A6|100') === '90 zł', 'd24_cena: zwykła cena → „90 zł”');
t($p('plakaty|Wielkoformatowy 24h|A2|progi_ilosciowe|min_szt=1|cena_sztuki') === '30 zł', 'd24_cena: wybór progu przez min_szt=1');
t($p('plakaty|Cyfrowy 24h|A4|5') === '17,50 zł', 'd24_cena: grosze z przecinkiem');
t($p('ulotki|Cyfrowy|Standard|A6|100', ['zl' => 'nie']) === '90', 'd24_cena: zl="nie" daje samą liczbę');
t($p('ulotki|Cyfrowy|Standard|A6|99999') === '—', 'd24_cena: brak ceny → „—” dla odwiedzającego');
t($p('ulotki|Cyfrowy') === '—', 'd24_cena: klucz wskazujący nie na liczbę → „—”');
putenv('D24_ADMIN=1');
t(strpos($p('ulotki|Cyfrowy|Standard|A6|99999'), 'brak ceny') !== false, 'd24_cena: edytor widzi, której ceny brakuje');
t(strpos($p('x"><script>'), '<script>') === false, 'd24_cena: klucz jest escapowany');
