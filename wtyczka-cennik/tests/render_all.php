<?php
require __DIR__ . '/stubs.php';
require __DIR__ . '/../druk24-cennik/druk24-cennik.php';
$out = getenv('D24_OUT') ?: __DIR__ . '/out'; @mkdir($out);
$ids = D24_Cennik::table_ids();
foreach ($ids as $id) {
    D24_Cennik::reset();
    $html = do_sc('d24_cennik', ['tabela' => $id]);
    file_put_contents("$out/t_$id.html", $html);
    printf("%-26s %6d B  tables=%d\n", $id, strlen($html), substr_count($html, '<table'));
}
foreach (D24_Cennik::pages() as $slug => $p) {
    $html = do_sc('d24_cennik', ['strona' => $slug]);
    file_put_contents("$out/p_$slug.html", $html);
    printf("PAGE %-32s %6d B  tables=%d\n", $slug, strlen($html), substr_count($html, '<table'));
}
