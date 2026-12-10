<?php
/**
 * Plugin Name: Druk24 Cennik online
 * Description: Wstawia ceny ze sklepu online (plik data/prices.json) na strony oferty. Pojedyncza cena w tekście: [d24_cena k="ulotki|Cyfrowy|Standard|A6|100"]; gotowe tabele: [d24_cennik strona="ulotki-i-plakaty"].
 * Version: 1.2.0
 * Author: Druk24
 * License: GPLv2 or later
 */

if (!defined('ABSPATH')) {
    exit;
}

final class D24_Cennik
{
    const VERSION = '1.1.0';

    private static $data = null;
    private static $css_done = false;

    public static function init()
    {
        add_shortcode('d24_cennik', array(__CLASS__, 'shortcode'));
        add_shortcode('d24_cena', array(__CLASS__, 'price_shortcode'));
        add_action('drukulator_prices_saved', array(__CLASS__, 'purge_caches'));
        add_action('admin_menu', array(__CLASS__, 'admin_menu'));
    }

    /* ---------- dane ---------- */

    /** Ścieżki, w których szukamy prices.json (filtr d24_cennik_json_path pozwala je zmienić). */
    public static function paths()
    {
        $paths = array(ABSPATH . 'online/data/prices.json', ABSPATH . 'drukulator/data/prices.json');
        if (!empty($_SERVER['DOCUMENT_ROOT'])) {
            $paths[] = rtrim((string) $_SERVER['DOCUMENT_ROOT'], '/') . '/online/data/prices.json';
        }
        $filtered = apply_filters('d24_cennik_json_path', $paths);
        return is_array($filtered) ? $filtered : (array) $filtered;
    }

    public static function source_path()
    {
        foreach (self::paths() as $path) {
            if (is_string($path) && @is_file($path) && @is_readable($path)) {
                return $path;
            }
        }
        return '';
    }

    public static function data()
    {
        if (self::$data !== null) {
            return self::$data;
        }
        $json = '';
        $path = self::source_path();
        if ($path !== '') {
            $json = (string) @file_get_contents($path);
        }
        if ($json === '' && function_exists('wp_remote_get') && function_exists('home_url')) {
            // Awaryjnie: pobranie przez HTTP (z krótką pamięcią podręczną), gdy PHP nie widzi pliku
            $cached = function_exists('get_transient') ? get_transient('d24_cennik_http') : false;
            if (is_string($cached) && $cached !== '') {
                $json = $cached;
            } else {
                $response = wp_remote_get(home_url('/online/data/prices.json'), array('timeout' => 6));
                if (!is_wp_error($response) && (int) wp_remote_retrieve_response_code($response) === 200) {
                    $json = (string) wp_remote_retrieve_body($response);
                    if ($json !== '' && function_exists('set_transient')) {
                        set_transient('d24_cennik_http', $json, 300);
                    }
                }
            }
        }
        $parsed = $json !== '' ? json_decode($json, true) : null;
        self::$data = is_array($parsed) ? $parsed : array();
        return self::$data;
    }

    public static function reset()
    {
        self::$data = null;
    }

    private static function d($key)
    {
        $data = self::data();
        return isset($data[$key]) && is_array($data[$key]) ? $data[$key] : array();
    }

    /* ---------- formatowanie ---------- */

    private static function e($value)
    {
        return esc_html((string) $value);
    }

    private static function nb()
    {
        return "\xC2\xA0";
    }

    private static function money($value, $decimals)
    {
        return number_format((float) $value, $decimals, ',', self::nb()) . self::nb() . 'zł';
    }

    private static function money_auto($value)
    {
        return self::money($value, abs((float) $value - round((float) $value)) > 0.000001 ? 2 : 0);
    }

    private static function decimals_for(array $values)
    {
        foreach ($values as $v) {
            if (is_numeric($v) && abs((float) $v - round((float) $v)) > 0.000001) {
                return 2;
            }
        }
        return 0;
    }

    private static function sort_keys(array $keys)
    {
        usort($keys, function ($a, $b) {
            $x = (float) str_replace(',', '.', (string) $a);
            $y = (float) str_replace(',', '.', (string) $b);
            if ($x === $y) {
                return strcmp((string) $a, (string) $b);
            }
            return $x < $y ? -1 : 1;
        });
        return $keys;
    }

    private static function size_label($text)
    {
        $text = lcfirst(trim((string) $text));
        return preg_replace('/(\d)\s*[x×]\s*(\d)/u', '$1' . self::nb() . '×' . self::nb() . '$2', $text);
    }

    /** Etykiety progów ilościowych: 1 szt., 2–4 szt., od 5 szt. */
    private static function tier_labels(array $mins)
    {
        $mins = array_values(self::sort_keys(array_map('strval', $mins)));
        $out = array();
        foreach ($mins as $i => $min) {
            $next = isset($mins[$i + 1]) ? (int) $mins[$i + 1] : null;
            if ($next === null) {
                $out[$min] = ((int) $min === 1 && count($mins) === 1) ? '1 szt.' : 'od ' . (int) $min . ' szt.';
            } elseif ($next - (int) $min === 1) {
                $out[$min] = (int) $min . ' szt.';
            } else {
                $out[$min] = (int) $min . '–' . ($next - 1) . ' szt.';
            }
        }
        return $out;
    }

    /* ---------- klocki tabel ---------- */

    /** Tabela: wiersze to formaty, kolumny to nakłady (lub inne klucze). $rows: etykieta => array(klucz => cena). */
    private static function matrix($title, $corner, array $rows, array $opts = array())
    {
        $suffix = isset($opts['suffix']) ? $opts['suffix'] : ' szt.';
        if (!empty($opts['merge'])) {
            $rows = self::merge_rows($rows);
        }
        $cols = array();
        foreach ($rows as $row) {
            foreach ($row as $key => $v) {
                $cols[(string) $key] = true;
            }
        }
        $cols = self::sort_keys(array_keys($cols));
        if (!$rows || !$cols) {
            return null;
        }
        $labels = isset($opts['labels']) && is_array($opts['labels']) ? $opts['labels'] : array();
        $all = array();
        foreach ($rows as $row) {
            foreach ($row as $v) {
                $all[] = $v;
            }
        }
        $dec = self::decimals_for($all);
        $html = '<table class="d24c-t d24c-matrix"><thead><tr><th scope="col">' . self::e($corner) . '</th>';
        foreach ($cols as $c) {
            $html .= '<th scope="col">' . self::e(isset($labels[$c]) ? $labels[$c] : $c . $suffix) . '</th>';
        }
        $html .= '</tr></thead><tbody>';
        foreach ($rows as $label => $row) {
            $html .= '<tr><th scope="row">' . self::e($label) . '</th>';
            foreach ($cols as $c) {
                $has = array_key_exists($c, $row) && is_numeric($row[$c]);
                $html .= '<td>' . ($has ? self::money($row[$c], $dec) : (isset($opts['none']) ? self::e($opts['none']) : '<span class="d24c-none">—</span>')) . '</td>';
            }
            $html .= '</tr>';
        }
        $html .= '</tbody></table>';
        return array('title' => $title, 'body' => $html, 'note' => isset($opts['note']) ? $opts['note'] : '');
    }

    private static function merge_rows(array $rows)
    {
        $groups = array();
        foreach ($rows as $label => $row) {
            $key = json_encode($row);
            if (!isset($groups[$key])) {
                $groups[$key] = array('labels' => array(), 'row' => $row);
            }
            $groups[$key]['labels'][] = (string) $label;
        }
        $out = array();
        foreach ($groups as $g) {
            $out[implode(' / ', $g['labels'])] = $g['row'];
        }
        return $out;
    }

    /** Tabela progów ilościowych (cena za sztukę): $rows: etykieta => array(min_szt => cena). */
    private static function tiers($title, $corner, array $rows, $note = '')
    {
        $mins = array();
        foreach ($rows as $row) {
            foreach ($row as $min => $v) {
                $mins[(string) $min] = true;
            }
        }
        $labels = self::tier_labels(array_keys($mins));
        return self::matrix($title, $corner, $rows, array('labels' => $labels, 'note' => $note));
    }

    /** Prosta tabela: $head to nagłówki, $rows to wiersze komórek; komórka liczbowa jest formatowana jako cena. */
    private static function simple($title, array $head, array $rows, $note = '', $dec = null)
    {
        if (!$rows) {
            return null;
        }
        if ($dec === null) {
            $nums = array();
            foreach ($rows as $row) {
                foreach ($row as $i => $cell) {
                    if ($i > 0 && is_numeric($cell) && !is_string($cell)) {
                        $nums[] = $cell;
                    }
                }
            }
            $dec = self::decimals_for($nums);
        }
        $html = '<table class="d24c-t"><thead><tr>';
        foreach ($head as $h) {
            $html .= '<th scope="col">' . self::e($h) . '</th>';
        }
        $html .= '</tr></thead><tbody>';
        foreach ($rows as $row) {
            $html .= '<tr>';
            foreach (array_values($row) as $i => $cell) {
                if ($i === 0) {
                    $html .= '<th scope="row">' . self::e($cell) . '</th>';
                } elseif (is_int($cell) || is_float($cell)) {
                    $html .= '<td>' . self::money($cell, $dec) . '</td>';
                } else {
                    $html .= '<td>' . self::e($cell) . '</td>';
                }
            }
            $html .= '</tr>';
        }
        $html .= '</tbody></table>';
        return array('title' => $title, 'body' => $html, 'note' => $note);
    }

    private static function prices_of($map)
    {
        $out = array();
        if (is_array($map)) {
            foreach ($map as $k => $v) {
                if (is_numeric($v)) {
                    $out[(string) $k] = (float) $v;
                }
            }
        }
        return $out;
    }

    /* ---------- tabele ---------- */

    /** Zwraca listę tabel (title/body/note) dla identyfikatora; pusta, gdy w cenniku nie ma danych. */
    private static function build($id)
    {
        $out = array();
        switch ($id) {
            case 'ulotki-cyfrowe':
            case 'ulotki-skladane-cyfrowe':
            case 'ulotki-offset':
            case 'ulotki-skladane-offset':
                $print = strpos($id, 'cyfrowe') !== false ? 'Cyfrowy' : 'Offsetowy';
                $kind = strpos($id, 'skladane') !== false ? 'Składane' : 'Standard';
                $formats = self::d('ulotki');
                $formats = isset($formats[$print][$kind]) ? $formats[$print][$kind] : array();
                $rows = array();
                foreach ($formats as $format => $qty) {
                    $rows[$format] = self::prices_of($qty);
                }
                $title = ($kind === 'Składane' ? 'Ulotki składane' : 'Ulotki') . ' — druk ' . ($print === 'Cyfrowy' ? 'cyfrowy' : 'offsetowy') . ', 130 g, kolor, dwustronny';
                $out[] = self::matrix($title, 'Format', $rows);
                break;

            case 'plakaty-cyfrowe':
            case 'plakaty-offset':
                $plakaty = self::d('plakaty');
                $key = $id === 'plakaty-cyfrowe' ? 'Cyfrowy 24h' : 'Offsetowy';
                $rows = array();
                foreach ((isset($plakaty[$key]) ? $plakaty[$key] : array()) as $format => $qty) {
                    $rows[$format] = self::prices_of($qty);
                }
                $out[] = self::matrix($id === 'plakaty-cyfrowe' ? 'Plakaty — druk cyfrowy, papier 170 g, kolor, jednostronny' : 'Plakaty — druk offsetowy, kolor, jednostronny', 'Format', $rows);
                break;

            case 'plakaty-wielkoformatowe':
                $plakaty = self::d('plakaty');
                $rows = array();
                $dims = array('A2' => '42 × 59 cm', 'A1' => '59 × 84 cm', 'A0' => '84 × 120 cm', 'B2' => '50 × 70 cm', 'B1' => '70 × 100 cm', 'B0' => '100 × 140 cm');
                foreach ((isset($plakaty['Wielkoformatowy 24h']) ? $plakaty['Wielkoformatowy 24h'] : array()) as $format => $data) {
                    $row = array();
                    foreach ((isset($data['progi_ilosciowe']) ? $data['progi_ilosciowe'] : array()) as $tier) {
                        $row[(string) $tier['min_szt']] = (float) $tier['cena_sztuki'];
                    }
                    $label = isset($dims[$format]) ? $format . ' (' . str_replace(' ', self::nb(), $dims[$format]) . ')' : $format;
                    $rows[$label] = $row;
                }
                $out[] = self::tiers('Druk wielkoformatowy — papier satynowy 135 g (cena za 1 plakat)', 'Format', $rows);
                break;

            case 'wizytowki-cyfrowe':
            case 'wizytowki-cyfrowe-folia':
                $w = self::d('wizytowki');
                $key = $id === 'wizytowki-cyfrowe' ? 'standard' : 'folia_soft_touch_lub_blysk';
                $rows = array();
                foreach ((isset($w['cyfrowe'][$key]) ? $w['cyfrowe'][$key] : array()) as $qty => $sides) {
                    $rows[$qty . ' szt.'] = array('jednostronne' => isset($sides['jednostronne']) ? $sides['jednostronne'] : null, 'dwustronne' => isset($sides['dwustronne']) ? $sides['dwustronne'] : null);
                }
                $formats = isset($w['formaty']) && is_array($w['formaty']) ? implode(' lub ', array_map(array(__CLASS__, 'size_label'), $w['formaty'])) : '';
                $out[] = self::matrix(
                    $id === 'wizytowki-cyfrowe' ? 'Wizytówki — druk cyfrowy' : 'Wizytówki z folią soft touch lub błysk — druk cyfrowy',
                    'Nakład',
                    $rows,
                    array('suffix' => '', 'labels' => array('jednostronne' => 'Jednostronne', 'dwustronne' => 'Dwustronne'), 'note' => $formats !== '' ? 'Format: ' . $formats . '.' : '')
                );
                break;

            case 'wizytowki-offset':
                $w = self::d('wizytowki');
                $off = isset($w['offsetowe']) ? $w['offsetowe'] : array();
                $names = array(
                    'standard_dwustronne' => 'Standard, dwustronne',
                    'foliowane_blysk_lub_soft_touch' => 'Foliowane błysk lub soft touch',
                    'zlocenie_lub_srebrzenie_plus_soft_touch' => 'Złocenie lub srebrzenie (tylko jednostronnie) + soft touch',
                    'lakier_uv_3d_plus_soft_touch' => 'Lakier UV 3D (możliwy dwustronnie) + soft touch',
                );
                $qtys = array();
                foreach ($off as $finish => $qtyMap) {
                    foreach ((array) $qtyMap as $qty => $price) {
                        $qtys[(string) $qty] = true;
                    }
                }
                $rows = array();
                foreach (self::sort_keys(array_keys($qtys)) as $qty) {
                    $row = array();
                    foreach ($off as $finish => $qtyMap) {
                        if (isset($qtyMap[$qty])) {
                            $row[$finish] = $qtyMap[$qty];
                        }
                    }
                    $rows[$qty . ' szt.'] = $row;
                }
                $out[] = self::matrix('Wizytówki — druk offsetowy', 'Nakład', $rows, array('suffix' => '', 'labels' => $names));
                break;

            case 'papier-firmowy':
                $p = self::d('papier_firmowy');
                $p = isset($p['preprint_90g_kolor_jednostronny']) ? $p['preprint_90g_kolor_jednostronny'] : array();
                $rows = array();
                foreach ($p as $format => $qty) {
                    $rows[$format] = self::prices_of($qty);
                }
                $out[] = self::matrix('Papier firmowy — preprint 90 g, kolor jednostronny', 'Format', $rows);
                break;

            case 'notesy':
            case 'bloczki':
            case 'biuwary':
            case 'kalendarze':
            case 'teczki':
            case 'koperty':
            case 'restauracje':
                $out = self::catalog_tables($id);
                break;

            case 'naklejki':
                $out[] = self::stickers_table();
                break;

            case 'taxi':
                $n = self::d('naklejki');
                $rows = array();
                foreach ((isset($n['taxi']) ? $n['taxi'] : array()) as $name => $data) {
                    if (isset($data['cena_sztuki'])) {
                        $rows[] = array($name, (float) $data['cena_sztuki']);
                    }
                }
                $out[] = self::simple('Naklejki i magnesy taxi', array('Produkt', 'Cena'), $rows);
                break;

            case 'odziez':
                $out = self::apparel_tables();
                break;

            case 'banery':
                $out[] = self::banners_table();
                break;

            case 'pcv':
                $out[] = self::pvc_table();
                break;

            case 'pianka':
                $pvc = self::d('pvc');
                $rows = array();
                foreach ((isset($pvc['Plansza pianka 5 mm']['formaty']) ? $pvc['Plansza pianka 5 mm']['formaty'] : array()) as $format => $data) {
                    $row = array();
                    foreach ((isset($data['progi_ilosciowe']) ? $data['progi_ilosciowe'] : array()) as $tier) {
                        $row[(string) $tier['min_szt']] = (float) $tier['cena_sztuki'];
                    }
                    $rows[str_replace(' × ', self::nb() . '×' . self::nb(), $format)] = $row;
                }
                $out[] = self::tiers('Plansze z pianki 5 mm — cena za sztukę', 'Format', $rows);
                break;

            case 'plotno':
                $out[] = self::canvas_table();
                break;

            case 'rollup':
                $out[] = self::rollup_table();
                break;

            case 'druk-cyfrowy':
                $out = self::digital_tables();
                break;

            case 'oprawa':
                $o = self::d('oprawa_prac');
                foreach ((isset($o['rodzaje_opraw']) ? $o['rodzaje_opraw'] : array()) as $type => $sizes) {
                    $rows = array();
                    foreach ((array) $sizes as $size => $price) {
                        if (is_numeric($price)) {
                            $rows[] = array($size, (float) $price);
                        }
                    }
                    usort($rows, function ($a, $b) {
                        return (float) str_replace(',', '.', $a[0]) <=> (float) str_replace(',', '.', $b[0]);
                    });
                    $out[] = self::simple($type, array('Grubość', 'Cena za oprawę'), $rows, 'Format ' . (isset($o['format']) ? $o['format'] : 'A4') . '. Cena zależy od grubości, czyli od liczby kartek.', 2);
                }
                break;

            case 'laminowanie':
                $l = self::d('laminowanie');
                $rows = array();
                foreach ((isset($l['formaty']) ? $l['formaty'] : array()) as $format => $price) {
                    $rows[] = array($format, (float) $price);
                }
                $out[] = self::simple('Laminowanie — folia ' . (isset($l['folia_mikrony']) ? (int) $l['folia_mikrony'] : 80) . ' mikronów', array('Format dokumentu', 'Cena za sztukę'), $rows);
                break;

            case 'zaproszenia':
            case 'zaproszenia-skladane':
            case 'plan-stolow':
            case 'dekoracja-sali':
                $out = self::wedding_tables($id);
                break;
        }
        return array_values(array_filter($out));
    }

    private static function minimal_label($m2)
    {
        return str_replace('.', ',', (string) (0 + $m2)) . self::nb() . 'm²';
    }

    /** Strony katalogowe: rodzaj → wariant → format → nakład. Warianty o identycznych cenach są łączone w jedną tabelę. */
    private static function catalog_tables($id)
    {
        $root = array();
        $only = null;
        $skip = array();
        if ($id === 'notesy') {
            $root = self::d('notesy_i_bloczki');
            $only = array('Notesy klejone', 'Notesy spiralowane');
        } elseif ($id === 'bloczki') {
            $root = self::d('notesy_i_bloczki');
            $only = array('Bloczki samokopiujące');
        } elseif ($id === 'biuwary') {
            $root = self::d('kalendarze');
            $only = array('Biuwary');
        } elseif ($id === 'kalendarze') {
            $root = self::d('kalendarze');
            $skip = array('Biuwary');
        } elseif ($id === 'teczki') {
            $root = self::d('materialy_firmowe');
            $only = array('Teczki ofertowe');
        } elseif ($id === 'koperty') {
            $root = self::d('materialy_firmowe');
            $only = array('Koperty z nadrukiem');
        } elseif ($id === 'restauracje') {
            $root = self::d('restauracje_hotele');
        }
        $merge = in_array($id, array('teczki', 'koperty'), true);
        $out = array();
        foreach ($root as $type => $product) {
            if ($only !== null && !in_array($type, $only, true)) {
                continue;
            }
            if (in_array($type, $skip, true)) {
                continue;
            }
            $groups = array();
            foreach ((isset($product['warianty']) ? (array) $product['warianty'] : array()) as $variant => $data) {
                $formats = isset($data['formaty']) ? $data['formaty'] : array();
                $key = json_encode($formats);
                if (!isset($groups[$key])) {
                    $groups[$key] = array('variants' => array(), 'formats' => $formats, 'opis' => isset($data['opis']) ? (string) $data['opis'] : '');
                }
                $groups[$key]['variants'][] = (string) $variant;
            }
            foreach ($groups as $g) {
                $rows = array();
                foreach ($g['formats'] as $format => $qty) {
                    $rows[$format] = self::prices_of($qty);
                }
                $out[] = self::matrix($type . self::variant_title($g['variants']), 'Format', $rows, array('merge' => $merge, 'note' => count($g['variants']) > 1 ? '' : $g['opis']));
            }
        }
        return $out;
    }

    private static function variant_title(array $variants)
    {
        if (count($variants) === 1 && in_array($variants[0], array('Standard'), true)) {
            return '';
        }
        $heads = array();
        $tails = array();
        foreach ($variants as $v) {
            $parts = explode(' — ', $v, 2);
            $heads[] = $parts[0];
            $tails[] = isset($parts[1]) ? $parts[1] : '';
        }
        if (count($variants) > 1 && count(array_unique($heads)) === 1 && !in_array('', $tails, true)) {
            return ' — ' . $heads[0] . ' — ' . implode(' / ', $tails);
        }
        return ' — ' . implode(' / ', $variants);
    }

    private static function apparel_tables()
    {
        $o = self::d('odziez_z_nadrukiem');
        $products = isset($o['produkty']) ? $o['produkty'] : array();
        $printOnly = isset($products['Sam nadruk']['Nadruk na odzieży klienta']['ceny']) ? self::prices_of($products['Sam nadruk']['Nadruk na odzieży klienta']['ceny']) : array();
        $out = array();

        $names = array('Koszulki bawełniane' => 'Koszulka bawełniana', 'Koszulki poliestrowe' => 'Koszulka poliestrowa', 'Koszulki polo' => 'Polo', 'Bluzy' => 'Bluza');
        $rows = array();
        $labels = array();
        foreach ($printOnly as $size => $price) {
            $labels[$size] = self::size_label($size);
        }
        foreach ($products as $category => $items) {
            if (!isset($names[$category])) {
                continue;
            }
            foreach ((array) $items as $name => $data) {
                if (!isset($data['cena_odziezy'])) {
                    continue;
                }
                $row = array();
                foreach ($printOnly as $size => $price) {
                    $row[$size] = (float) $data['cena_odziezy'] + $price;
                }
                $rows[$names[$category] . ' — ' . $name] = $row;
            }
        }
        $out[] = self::matrix('Koszulki, polo i bluzy z nadrukiem — cena za sztukę', 'Produkt', $rows, array('labels' => $labels, 'suffix' => '', 'note' => 'Cena odzieży z jednym nadrukiem o podanym rozmiarze.'));

        $vestRows = array();
        $vestSizes = array();
        foreach ((isset($products['Kamizelki odblaskowe']) ? (array) $products['Kamizelki odblaskowe'] : array()) as $name => $data) {
            if (!isset($data['cena_odziezy'])) {
                continue;
            }
            $allowed = array();
            foreach (array('przod', 'tyl') as $side) {
                foreach ((isset($data['dostepne_nadruki'][$side]) ? (array) $data['dostepne_nadruki'][$side] : array()) as $size) {
                    $allowed[$size] = true;
                }
            }
            $row = array();
            foreach (array_keys($allowed) as $size) {
                if (isset($printOnly[$size])) {
                    $row[$size] = (float) $data['cena_odziezy'] + $printOnly[$size];
                    $vestSizes[$size] = self::size_label($size);
                }
            }
            $vestRows[$name] = $row;
        }
        if ($vestRows) {
            $out[] = self::matrix('Kamizelki odblaskowe z nadrukiem — cena za sztukę', 'Model', $vestRows, array('labels' => $vestSizes, 'suffix' => '', 'note' => 'Cena kamizelki z jednym nadrukiem o podanym rozmiarze.'));
        }

        $included = array();
        foreach (array('Czapki', 'Torby bawełniane', 'Worki bawełniane') as $category) {
            foreach ((isset($products[$category]) ? (array) $products[$category] : array()) as $name => $data) {
                if (empty($data['nadruk_w_cenie']) || empty($data['ceny'])) {
                    continue;
                }
                foreach ((array) $data['ceny'] as $print => $price) {
                    $included[] = array($name, $print, (float) $price);
                }
            }
        }
        if ($included) {
            $out[] = self::simple('Czapki, torby i worki z nadrukiem', array('Produkt', 'Nadruk', 'Cena za sztukę'), $included, 'Nadruk jest w cenie.');
        }

        $prints = array();
        foreach ($printOnly as $size => $price) {
            $prints[] = array(ucfirst(self::size_label($size)), $price);
        }
        $out[] = self::simple('Sam nadruk na odzieży klienta', array('Rozmiar nadruku', 'Cena'), $prints);

        $discounts = array();
        foreach ((isset($o['rabaty']['progi_ilosciowe']) ? $o['rabaty']['progi_ilosciowe'] : array()) as $tier) {
            $discounts[] = array('od ' . (int) $tier['min_szt'] . ' szt.', '−' . (int) $tier['rabat_proc'] . '%');
        }
        if ($discounts) {
            $out[] = self::simple('Rabaty ilościowe na odzież z nadrukiem', array('Ilość sztuk', 'Rabat'), $discounts, 'Rabat nie dotyczy samego nadruku na odzieży klienta.');
        }
        return $out;
    }

    /** Naklejki, etykiety, magnesy: cena za m² folii, w progach wg zużytej powierzchni (rolka 1 m = 1 m² na metr bieżący). */
    private static function stickers_table()
    {
        $n = self::d('naklejki');
        $items = isset($n['powierzchniowe']) ? (array) $n['powierzchniowe'] : array();
        if (!$items) {
            return null;
        }
        $html = '<table class="d24c-t d24c-grouped"><thead><tr><th scope="col">Produkt</th><th scope="col">Powierzchnia zamówienia</th><th scope="col">Cena za m²</th><th scope="col">Minimum</th></tr></thead><tbody>';
        foreach ($items as $name => $data) {
            $lines = array();
            $previous = null;
            foreach ((isset($data['progi_cenowe_mb']) ? (array) $data['progi_cenowe_mb'] : array()) as $tier) {
                $max = isset($tier['maks_mb']) ? $tier['maks_mb'] : null;
                if ($max === null) {
                    $label = 'powyżej ' . self::num_pl($previous) . self::nb() . 'm²';
                } elseif ($previous === null) {
                    $label = 'do ' . self::num_pl($max) . self::nb() . 'm²';
                } else {
                    $label = 'powyżej ' . self::num_pl($previous) . ' do ' . self::num_pl($max) . self::nb() . 'm²';
                }
                $previous = $max !== null ? $max : $previous;
                $lines[] = array($label, $tier['cena_mb']);
            }
            if (!$lines) {
                $lines[] = array('każda powierzchnia', isset($data['cena_m2']) ? $data['cena_m2'] : null);
            }
            $span = count($lines);
            foreach ($lines as $i => $line) {
                $html .= '<tr>';
                if ($i === 0) {
                    $html .= '<th scope="rowgroup" rowspan="' . $span . '">' . self::e($name) . '</th>';
                }
                $html .= '<td>' . self::e($line[0]) . '</td><td>' . ($line[1] === null ? '—' : self::money_auto($line[1])) . '</td>';
                if ($i === 0) {
                    $html .= '<td rowspan="' . $span . '">' . (isset($data['minimum_m2']) ? self::minimal_label($data['minimum_m2']) : '—') . '</td>';
                }
                $html .= '</tr>';
            }
        }
        $html .= '</tbody></table>';
        return array('title' => 'Naklejki, etykiety i magnesy — cena za metr kwadratowy', 'body' => $html, 'note' => 'Cena jest liczona od powierzchni zużytej folii. Minimum to najmniejsza rozliczana powierzchnia. Przy naklejkach i etykietach cena za m² spada wraz z wielkością zamówienia.');
    }

    private static function banner_labels()
    {
        return array(
            'Baner powlekany 510g' => 'Baner powlekany 510 g (frontlit)',
            'Baner siatka mesh' => 'Baner siatka mesh',
            'Folia mat' => 'Folia samoprzylepna mat',
            'Folia błysk' => 'Folia samoprzylepna błysk',
            'Folia + laminat' => 'Folia z laminatem',
            'Folia OWH' => 'Folia One Way Vision',
            'Folia transparentna' => 'Folia transparentna',
            'Folia do podświetleń' => 'Folia do podświetleń',
            'Folia podłogowa' => 'Folia podłogowa',
            'Folia z transferem' => 'Folia z transferem',
        );
    }

    private static function banners_table()
    {
        $banery = self::d('banery');
        if (!$banery) {
            return null;
        }
        $labels = self::banner_labels();
        $html = '<table class="d24c-t d24c-grouped"><thead><tr><th scope="col">Materiał</th><th scope="col">Powierzchnia</th><th scope="col">Cena za m²</th><th scope="col">Minimum</th></tr></thead><tbody>';
        $nums = array();
        foreach ($banery as $data) {
            $nums[] = isset($data['cena_m2']) ? $data['cena_m2'] : 0;
            foreach ((isset($data['progi_cenowe']) ? (array) $data['progi_cenowe'] : array()) as $tier) {
                $nums[] = $tier['cena_m2'];
            }
            $nums[] = isset($data['minimum_zamowienia']) ? $data['minimum_zamowienia'] : 0;
        }
        $dec = self::decimals_for($nums);
        foreach ($banery as $name => $data) {
            $tiers = isset($data['progi_cenowe']) ? (array) $data['progi_cenowe'] : array();
            $lines = array();
            if (!$tiers) {
                $lines[] = array('każda powierzchnia', isset($data['cena_m2']) ? $data['cena_m2'] : null);
            }
            $previous = null;
            foreach ($tiers as $tier) {
                $max = isset($tier['maks_m2']) ? $tier['maks_m2'] : null;
                if ($max === null) {
                    $label = 'powyżej ' . self::num_pl($previous) . self::nb() . 'm²';
                } elseif ($previous === null) {
                    $label = 'do ' . self::num_pl($max) . self::nb() . 'm²';
                } else {
                    $label = 'powyżej ' . self::num_pl($previous) . ' do ' . self::num_pl($max) . self::nb() . 'm²';
                }
                $previous = $max !== null ? $max : $previous;
                $lines[] = array($label, $tier['cena_m2']);
            }
            $label = isset($labels[$name]) ? $labels[$name] : $name;
            $span = count($lines);
            foreach ($lines as $i => $line) {
                $html .= '<tr>';
                if ($i === 0) {
                    $html .= '<th scope="rowgroup" rowspan="' . $span . '">' . self::e($label) . '</th>';
                }
                $html .= '<td>' . self::e($line[0]) . '</td><td>' . ($line[1] === null ? '—' : self::money($line[1], $dec)) . '</td>';
                if ($i === 0) {
                    $html .= '<td rowspan="' . $span . '">' . (isset($data['minimum_zamowienia']) ? self::money($data['minimum_zamowienia'], $dec) : '—') . '</td>';
                }
                $html .= '</tr>';
            }
        }
        $html .= '</tbody></table>';
        return array('title' => 'Banery i folie — cena za metr kwadratowy', 'body' => $html, 'note' => 'Cena za m² zależy od łącznej powierzchni zamówienia. Minimum to najniższa kwota zamówienia.');
    }

    private static function num_pl($value)
    {
        return str_replace('.', ',', (string) (0 + $value));
    }

    private static function pvc_table()
    {
        $pvc = self::d('pvc');
        $data = isset($pvc['Folia z nadrukiem + PCV']) ? $pvc['Folia z nadrukiem + PCV'] : array();
        if (empty($data['grubosci'])) {
            return null;
        }
        $html = '<table class="d24c-t d24c-grouped"><thead><tr><th scope="col">Płyta PCV</th><th scope="col">Powierzchnia</th><th scope="col">Cena za m²</th></tr></thead><tbody>';
        foreach ($data['grubosci'] as $thickness => $info) {
            $tiers = isset($info['progi_cenowe_m2']) ? (array) $info['progi_cenowe_m2'] : array();
            $previous = null;
            $lines = array();
            foreach ($tiers as $tier) {
                $max = isset($tier['maks_m2']) ? $tier['maks_m2'] : null;
                $inclusive = !isset($tier['maks_wlacznie']) || $tier['maks_wlacznie'] !== false;
                if ($max === null) {
                    $label = 'powyżej ' . self::num_pl($previous) . self::nb() . 'm²';
                } elseif ($previous === null) {
                    $label = ($inclusive ? 'do ' : 'poniżej ') . self::num_pl($max) . self::nb() . 'm²';
                } else {
                    $label = ($previous !== null ? 'od ' . self::num_pl($previous) . ' ' : '') . ($inclusive ? 'do ' : 'poniżej ') . self::num_pl($max) . self::nb() . 'm²';
                }
                $previous = $max !== null ? $max : $previous;
                $lines[] = array($label, $tier['cena_m2']);
            }
            foreach ($lines as $i => $line) {
                $html .= '<tr>';
                if ($i === 0) {
                    $html .= '<th scope="rowgroup" rowspan="' . count($lines) . '">' . self::e(str_replace(' mm', self::nb() . 'mm', $thickness)) . '</th>';
                }
                $html .= '<td>' . self::e($line[0]) . '</td><td>' . self::money_auto($line[1]) . '</td></tr>';
            }
        }
        $html .= '</tbody></table>';
        $note = isset($data['minimum_zamowienia']) ? 'Minimalne zamówienie: ' . self::money_auto($data['minimum_zamowienia']) . '.' : '';
        return array('title' => 'Folia z nadrukiem na płycie PCV — cena za metr kwadratowy', 'body' => $html, 'note' => $note);
    }

    private static function canvas_table()
    {
        $c = self::d('obrazy_na_plotnie');
        $formats = isset($c['formaty']) ? (array) $c['formaty'] : array();
        $rows = array();
        $heights = array();
        foreach ($formats as $key => $price) {
            if (!preg_match('/^(\d+)\s*x\s*(\d+)$/', (string) $key, $m)) {
                continue;
            }
            $rows[(int) $m[1]][(int) $m[2]] = (float) $price;
            $heights[(int) $m[2]] = true;
        }
        if (!$rows) {
            return null;
        }
        ksort($rows);
        $labelled = array();
        foreach ($rows as $w => $row) {
            ksort($row);
            $labelled[$w . ' cm'] = $row;
        }
        $labels = array();
        foreach (array_keys($heights) as $h) {
            $labels[$h] = $h . ' cm';
        }
        $note = '';
        if (isset($c['material'])) {
            $note = (string) $c['material'] . '.';
        }
        if (isset($c['minimalny_bok_cm'], $c['maksymalny_bok_cm'])) {
            $note .= ' Dopuszczalne boki: ' . (int) $c['minimalny_bok_cm'] . '–' . (int) $c['maksymalny_bok_cm'] . ' cm.';
        }
        return self::matrix('Obrazy na płótnie — cena za sztukę', 'Krótszy bok ↓ / dłuższy bok →', $labelled, array('labels' => $labels, 'none' => '', 'note' => trim($note . ' Format obrócony (np. 40 × 30 cm) kosztuje tyle samo co 30 × 40 cm.')));
    }

    private static function rollup_table()
    {
        $rollup = self::d('rollup');
        if (!$rollup) {
            return null;
        }
        $mins = array();
        foreach ($rollup as $product => $sizes) {
            foreach ((array) $sizes as $size => $data) {
                foreach ((isset($data['progi_ilosciowe']) ? (array) $data['progi_ilosciowe'] : array()) as $tier) {
                    $mins[(string) $tier['min_szt']] = true;
                }
            }
        }
        $mins = self::sort_keys(array_keys($mins));
        $labels = self::tier_labels($mins);
        $nums = array();
        foreach ($rollup as $sizes) {
            foreach ((array) $sizes as $data) {
                foreach ((isset($data['progi_ilosciowe']) ? (array) $data['progi_ilosciowe'] : array()) as $tier) {
                    $nums[] = $tier['cena_sztuki'];
                }
            }
        }
        $dec = self::decimals_for($nums);
        $html = '<table class="d24c-t d24c-grouped"><thead><tr><th scope="col">Produkt</th><th scope="col">Format</th>';
        foreach ($mins as $m) {
            $html .= '<th scope="col">' . self::e($labels[$m]) . '</th>';
        }
        $html .= '</tr></thead><tbody>';
        foreach ($rollup as $product => $sizes) {
            $first = true;
            $count = count((array) $sizes);
            foreach ((array) $sizes as $size => $data) {
                $byMin = array();
                foreach ((isset($data['progi_ilosciowe']) ? (array) $data['progi_ilosciowe'] : array()) as $tier) {
                    $byMin[(string) $tier['min_szt']] = $tier['cena_sztuki'];
                }
                $html .= '<tr>';
                if ($first) {
                    $html .= '<th scope="rowgroup" rowspan="' . $count . '">' . self::e($product) . '</th>';
                    $first = false;
                }
                $html .= '<td>' . self::e($size) . '</td>';
                foreach ($mins as $m) {
                    $html .= '<td>' . (isset($byMin[$m]) ? self::money($byMin[$m], $dec) : '—') . '</td>';
                }
                $html .= '</tr>';
            }
        }
        $html .= '</tbody></table>';
        return array('title' => 'Roll-upy i X-banery — cena za sztukę', 'body' => $html, 'note' => '');
    }

    private static function tier_key_label($key)
    {
        $key = (string) $key;
        if (preg_match('/^(\d+)\s*-\s*(\d+)$/', $key, $m)) {
            return $m[1] . '–' . $m[2] . ' str.';
        }
        if (preg_match('/^(\d+)\+$/', $key, $m)) {
            return 'od ' . $m[1] . ' str.';
        }
        return $key;
    }

    private static function digital_tables()
    {
        $d = self::d('druk_cyfrowy_i_ksero');
        $out = array();
        $modes = array('druk_cyfrowy' => 'Druk cyfrowy', 'ksero_i_druk' => 'Ksero i druk');
        foreach ($modes as $key => $name) {
            foreach ((isset($d[$key]) ? (array) $d[$key] : array()) as $color => $tiers) {
                $rows = array();
                foreach (self::sort_keys(array_keys((array) $tiers)) as $tier) {
                    $rows[] = array(self::tier_key_label($tier), (float) $tiers[$tier]);
                }
                $note = '';
                if ($key === 'druk_cyfrowy') {
                    $note = 'Cena za jedną stronę A4.';
                    if (isset($d['mnozniki_formatu']['A3'])) {
                        $note .= ' Strona A3 jest liczona jak ' . (int) $d['mnozniki_formatu']['A3'] . ' × A4.';
                    }
                    if (isset($d['mnozniki_zadruku']['Dwustronny'])) {
                        $note .= ' Dwustronny zadruk to ' . (int) $d['mnozniki_zadruku']['Dwustronny'] . ' strony.';
                    }
                } else {
                    $note = 'Cena za jedną stronę A4.';
                }
                $out[] = self::simple($name . ' — ' . mb_strtolower_safe($color), array('Liczba stron', 'Cena za stronę'), $rows, $note, 2);
            }
        }
        if (!empty($d['ksero_ksiazki'])) {
            $rows = array();
            foreach ((array) $d['ksero_ksiazki'] as $color => $price) {
                $rows[] = array($color, (float) $price);
            }
            $out[] = self::simple('Ksero książki', array('Rodzaj', 'Cena za stronę'), $rows, '', 2);
        }
        if (!empty($d['doplaty_do_papieru'])) {
            $rows = array();
            foreach ((array) $d['doplaty_do_papieru'] as $paper => $price) {
                $rows[] = array($paper, (float) $price > 0 ? (float) $price : 'bez dopłaty');
            }
            $out[] = self::simple('Papier do druku cyfrowego — dopłata za kartkę A4', array('Rodzaj papieru', 'Dopłata'), $rows, '', 2);
        }
        if (!empty($d['dla_studentow'])) {
            $formats = array();
            foreach ((array) $d['dla_studentow'] as $color => $row) {
                foreach ((array) $row as $format => $price) {
                    $formats[$format] = true;
                }
            }
            $rows = array();
            foreach ((array) $d['dla_studentow'] as $color => $row) {
                $line = array($color);
                foreach (array_keys($formats) as $format) {
                    $line[] = isset($row[$format]) ? (float) $row[$format] : '—';
                }
                $rows[] = $line;
            }
            $out[] = self::simple('Dla studentów — ksero i druk (nie dotyczy książek)', array_merge(array('Rodzaj'), array_keys($formats)), $rows, 'Cena za stronę.', 2);
        }
        if (!empty($d['skanowanie'])) {
            $rows = array();
            foreach ((array) $d['skanowanie'] as $mode => $price) {
                $rows[] = array('Skanowanie ' . mb_strtolower_safe($mode), (float) $price);
            }
            $out[] = self::simple('Skanowanie — czarno-białe i kolor', array('Rodzaj', 'Cena za stronę'), $rows, '', 2);
        }
        return $out;
    }

    private static function wedding_tables($id)
    {
        $s = self::d('sluby_wesela_imprezy');
        $map = array(
            'zaproszenia' => array('Zaproszenia', 'Zaproszenia składane', 'Zaproszenia z folią satynową'),
            'zaproszenia-skladane' => array('Zaproszenia składane', 'Zaproszenia z folią satynową'),
            'plan-stolow' => array('Plan stołów'),
            'dekoracja-sali' => array('Dekoracja sali'),
        );
        $out = array();
        foreach ($map[$id] as $type) {
            if (!isset($s[$type])) {
                continue;
            }
            $product = $s[$type];
            $packet = isset($product['tryb']) && $product['tryb'] === 'pakiet';
            foreach ((isset($product['warianty']) ? (array) $product['warianty'] : array()) as $variant => $formats) {
                $title = $type . ' — ' . $variant;
                if ($packet) {
                    $rows = array();
                    foreach ((array) $formats as $format => $qty) {
                        $rows[$format] = self::prices_of($qty);
                    }
                    $out[] = self::matrix($title, 'Format', $rows);
                } else {
                    $rows = array();
                    foreach ((array) $formats as $format => $price) {
                        $rows[] = array(str_replace(array(' ×', '× '), array(self::nb() . '×', '×' . self::nb()), (string) $format), (float) $price);
                    }
                    $out[] = self::simple($title, array('Wymiar', 'Cena za sztukę'), $rows);
                }
            }
        }
        return $out;
    }

    /* ---------- strony oferty ---------- */

    /** Strony oferty i tabele, które mają się na nich pojawić (w tej kolejności). */
    public static function pages()
    {
        return array(
            'ulotki-i-plakaty' => array('Ulotki i plakaty', array('ulotki-cyfrowe', 'ulotki-skladane-cyfrowe', 'ulotki-offset', 'ulotki-skladane-offset', 'plakaty-cyfrowe', 'plakaty-offset', 'plakaty-wielkoformatowe')),
            'wizytowkii-papier-firmowy' => array('Wizytówki i papier firmowy', array('wizytowki-cyfrowe', 'wizytowki-cyfrowe-folia', 'wizytowki-offset', 'papier-firmowy')),
            'notesy-biuwary-bloczki' => array('Notesy, biuwary, bloczki samokopiujące', array('notesy', 'biuwary', 'bloczki')),
            'etykiety-wlepki-i-magnesy' => array('Naklejki, etykiety, wlepki i magnesy', array('naklejki', 'taxi')),
            'koszulki-i-czapki-z-nadrukiem' => array('Odzież z nadrukiem', array('odziez')),
            'folie-i-banery' => array('Folie i banery', array('banery', 'pcv')),
            'obrazy-na-plotnie' => array('Obrazy na płótnie', array('plotno')),
            'rollupy-i-x-banery' => array('Rollupy i X-banery', array('rollup')),
            'druk-cyfrowy-i-ksero' => array('Druk cyfrowy, ksero, skanowanie', array('druk-cyfrowy')),
            'oprawa-prac-i-laminowanie' => array('Oprawa prac i laminowanie', array('oprawa', 'laminowanie')),
            'sluby-wesela-imprezy' => array('Śluby, wesela, imprezy', array('zaproszenia', 'plan-stolow', 'dekoracja-sali')),
            'inne' => array('Kalendarze, teczki, zaproszenia, koperty', array('kalendarze', 'pianka', 'teczki', 'zaproszenia-skladane', 'koperty')),
            'restauracje-i-hotele' => array('Restauracje i hotele (strona jeszcze nie istnieje w ofercie)', array('restauracje')),
        );
    }

    /** Wszystkie identyfikatory pojedynczych tabel. */
    public static function table_ids()
    {
        return array(
            'ulotki-cyfrowe', 'ulotki-skladane-cyfrowe', 'ulotki-offset', 'ulotki-skladane-offset', 'plakaty-cyfrowe', 'plakaty-offset', 'plakaty-wielkoformatowe',
            'wizytowki-cyfrowe', 'wizytowki-cyfrowe-folia', 'wizytowki-offset', 'papier-firmowy', 'notesy', 'biuwary', 'bloczki', 'naklejki', 'taxi', 'odziez',
            'banery', 'pcv', 'pianka', 'plotno', 'rollup', 'druk-cyfrowy', 'oprawa', 'laminowanie', 'zaproszenia', 'zaproszenia-skladane', 'plan-stolow', 'dekoracja-sali',
            'kalendarze', 'teczki', 'koperty', 'restauracje',
        );
    }

    /* ---------- shortcode ---------- */

    public static function shortcode($atts)
    {
        $a = shortcode_atts(array('strona' => '', 'tabela' => '', 'h' => '3', 'brutto' => ''), (array) $atts, 'd24_cennik');
        $ids = array();
        $problems = array();
        if (trim((string) $a['strona']) !== '') {
            $slug = sanitize_key((string) $a['strona']);
            if ($slug === 'wizytowki-i-papier-firmowy') {
                $slug = 'wizytowkii-papier-firmowy';
            }
            $pages = self::pages();
            if (isset($pages[$slug])) {
                $ids = array_merge($ids, $pages[$slug][1]);
            } else {
                $problems[] = 'Nieznana strona „' . $slug . '”.';
            }
        }
        if (trim((string) $a['tabela']) !== '') {
            foreach (preg_split('/[\s,;]+/', (string) $a['tabela'], -1, PREG_SPLIT_NO_EMPTY) as $id) {
                $id = sanitize_key($id);
                if (in_array($id, self::table_ids(), true)) {
                    $ids[] = $id;
                } else {
                    $problems[] = 'Nieznana tabela „' . $id . '”.';
                }
            }
        }
        if (!$ids && !$problems) {
            $problems[] = 'Podaj stronę lub tabelę, np. [d24_cennik strona="ulotki-i-plakaty"].';
        }
        $level = max(0, min(6, (int) $a['h']));
        $html = '';
        foreach ($ids as $id) {
            foreach (self::build($id) as $table) {
                $html .= self::wrap($id, $table, $level);
            }
        }
        if ($ids && $html === '') {
            $problems[] = 'W cenniku sklepu nie ma danych dla tej tabeli.';
        }
        if ($html !== '' && self::truthy($a['brutto'])) {
            $meta = self::d('meta');
            if (!empty($meta['ceny_brutto'])) {
                $html .= '<p class="d24c-brutto">Wszystkie podane ceny są cenami brutto.</p>';
            }
        }
        $prefix = '';
        if ($html !== '' && !self::$css_done) {
            self::$css_done = true;
            $prefix = self::css();
        }
        $note = '';
        if ($problems) {
            $text = implode(' ', $problems);
            if (function_exists('current_user_can') && current_user_can('edit_posts')) {
                $note = '<p class="d24c-warn"><strong>Cennik Druk24:</strong> ' . self::e($text) . '</p>';
            } else {
                $note = '<!-- d24_cennik: ' . self::e($text) . ' -->';
            }
        }
        if ($html === '' && $note !== '' && !self::data()) {
            $note .= '<p>Aktualny cennik znajdziesz w <a href="' . esc_url(home_url('/online/')) . '">sklepie online</a>.</p>';
        }
        return $prefix . $html . $note;
    }

    /**
     * Pojedyncza cena w zwykłym tekście strony: [d24_cena k="ulotki|Cyfrowy|Standard|A6|100"].
     * Klucz to ścieżka w prices.json rozdzielona znakiem |; element listy można wskazać przez min_szt=1.
     * Wynik to sama liczba i „ zł” (np. „90 zł”), więc reszta tekstu na stronie zostaje bez zmian.
     */
    public static function price_shortcode($atts)
    {
        $a = shortcode_atts(array('k' => '', 'zl' => 'tak'), (array) $atts, 'd24_cena');
        $path = trim((string) $a['k']);
        $value = $path === '' ? null : self::lookup($path);
        if ($value === null) {
            if (function_exists('current_user_can') && current_user_can('edit_posts')) {
                return '<span style="color:#c20d62;font-weight:600">[brak ceny: ' . self::e($path === '' ? 'nie podano klucza k' : $path) . ']</span>';
            }
            return '—';
        }
        $text = number_format($value, abs($value - round($value)) > 0.000001 ? 2 : 0, ',', '');
        return self::e($text) . (self::truthy_default($a['zl']) ? ' zł' : '');
    }

    /** Odczyt liczby z prices.json po ścieżce „a|b|c”; null, gdy nie ma jej w cenniku albo nie jest liczbą. */
    public static function lookup($path)
    {
        $node = self::data();
        foreach (explode('|', (string) $path) as $segment) {
            $segment = trim($segment);
            if ($segment === '' || !is_array($node)) {
                return null;
            }
            if (strpos($segment, '=') !== false && array_values($node) === $node) {
                list($field, $want) = array_map('trim', explode('=', $segment, 2));
                $found = null;
                foreach ($node as $item) {
                    if (is_array($item) && isset($item[$field]) && (string) $item[$field] === $want) {
                        $found = $item;
                        break;
                    }
                }
                if ($found === null) {
                    return null;
                }
                $node = $found;
            } elseif (array_key_exists($segment, $node)) {
                $node = $node[$segment];
            } else {
                return null;
            }
        }
        return (is_int($node) || is_float($node)) ? (float) $node : null;
    }

    private static function truthy_default($value)
    {
        return !in_array(strtolower(trim((string) $value)), array('0', 'nie', 'no', 'false'), true);
    }

    private static function truthy($value)
    {
        return in_array(strtolower(trim((string) $value)), array('1', 'tak', 'yes', 'true'), true);
    }

    private static function wrap($id, array $table, $level)
    {
        $html = '<div class="d24c" data-tabela="' . self::e($id) . '">';
        if ($level > 0 && $table['title'] !== '') {
            $html .= '<h' . $level . ' class="d24c-title">' . self::e($table['title']) . '</h' . $level . '>';
        }
        $html .= '<div class="d24c-scroll" tabindex="0" role="region" aria-label="' . self::e($table['title']) . '">' . $table['body'] . '</div>';
        if ($table['note'] !== '') {
            $html .= '<p class="d24c-note">' . self::e($table['note']) . '</p>';
        }
        return $html . '</div>';
    }

    private static function css()
    {
        return '<style id="d24-cennik-css">'
            . '.d24c{margin:0 0 1.75em}'
            . '.d24c-title{margin:0 0 .5em}'
            . '.d24c-scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}'
            . '.d24c-scroll:focus-visible{outline:2px solid currentColor;outline-offset:2px}'
            . '.d24c-t{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:.95em}'
            . '.d24c-t th,.d24c-t td{border:1px solid rgba(0,0,0,.14);padding:.5em .75em;text-align:right;white-space:nowrap}'
            . '.d24c-t thead th{background:rgba(0,0,0,.05);font-weight:600}'
            . '.d24c-t th:first-child,.d24c-t tbody th{text-align:left;font-weight:600}'
            . '.d24c-t tbody tr:nth-child(even) td,.d24c-t tbody tr:nth-child(even) th{background:rgba(0,0,0,.025)}'
            . '.d24c-grouped td:first-of-type{text-align:left}'
            . '.d24c-grouped th[rowspan]{vertical-align:top;background:rgba(0,0,0,.025)}'
            . '.d24c-none{opacity:.45}'
            . '.d24c-note,.d24c-brutto{margin:.5em 0 0;font-size:.9em;opacity:.75}'
            . '.d24c-warn{padding:.6em .8em;border-left:4px solid #c20d62;background:rgba(194,13,98,.08)}'
            . '.d24c-matrix tbody th:first-child{position:sticky;left:0;background:Canvas;z-index:1}'
            . '@media (max-width:600px){.d24c-t{font-size:.88em}.d24c-t th,.d24c-t td{padding:.4em .5em}'
            . '.d24c-matrix tbody th:first-child{white-space:normal;min-width:6.5em;max-width:9em}'
            . '.d24c-grouped th,.d24c-grouped td{white-space:normal}.d24c-grouped td{text-align:right}.d24c-grouped td:first-of-type{text-align:left}}'
            . '</style>';
    }

    /* ---------- pamięć podręczna stron ---------- */

    /** Po zapisie cennika w Drukulatorze czyści najpopularniejsze wtyczki pamięci podręcznej, żeby oferta od razu pokazała nowe ceny. */
    public static function purge_caches()
    {
        self::reset();
        if (function_exists('delete_transient')) {
            delete_transient('d24_cennik_http');
        }
        if (function_exists('rocket_clean_domain')) {
            rocket_clean_domain();
        }
        if (function_exists('wp_cache_clear_cache')) {
            wp_cache_clear_cache();
        }
        if (function_exists('w3tc_flush_all')) {
            w3tc_flush_all();
        }
        if (function_exists('wpfc_clear_all_cache')) {
            wpfc_clear_all_cache(true);
        }
        if (function_exists('sg_cachepress_purge_cache')) {
            sg_cachepress_purge_cache();
        }
        do_action('litespeed_purge_all');
        do_action('d24_cennik_purged');
    }

    /* ---------- strona w panelu ---------- */

    public static function admin_menu()
    {
        add_management_page('Cennik Druk24', 'Cennik Druk24', 'edit_pages', 'd24-cennik', array(__CLASS__, 'admin_page'));
    }

    public static function admin_page()
    {
        $path = self::source_path();
        echo '<div class="wrap"><h1>Cennik Druk24</h1>';
        if ($path !== '') {
            echo '<p>Ceny są czytane z pliku <code>' . self::e($path) . '</code> (ostatnia zmiana: ' . self::e(wp_date('d.m.Y H:i', (int) @filemtime($path))) . ').</p>';
        } elseif (self::data()) {
            echo '<p>PHP nie widzi pliku z cennikiem, więc ceny są pobierane przez HTTP z <code>/online/data/prices.json</code>.</p>';
        } else {
            echo '<div class="notice notice-error"><p>Nie znaleziono cennika. Sprawdź, czy istnieje <code>/online/data/prices.json</code>.</p></div>';
        }
        echo '<p>Na stronie oferty zamień starą tabelę z cenami na jeden z poniższych skrótów (blok „Skrót” albo „Shortcode” w edytorze). Pojedynczą tabelę wstawisz przez <code>[d24_cennik tabela="nazwa"]</code>.</p>';
        echo '<table class="widefat striped" style="max-width:980px"><thead><tr><th>Strona oferty</th><th>Skrót do wklejenia</th></tr></thead><tbody>';
        foreach (self::pages() as $slug => $page) {
            echo '<tr><td>' . self::e($page[0]) . '<br><small>/oferta/' . self::e($slug) . '/</small></td><td><code>[d24_cennik strona="' . self::e($slug) . '"]</code><br><small>tabele: ' . self::e(implode(', ', $page[1])) . '</small></td></tr>';
        }
        echo '</tbody></table>';
        echo '<p style="margin-top:1.5em">Dodatkowe opcje: <code>h="2"</code> zmienia poziom nagłówków tabel, <code>h="0"</code> je ukrywa (gdy strona ma własne), <code>brutto="tak"</code> dopisuje „Wszystkie podane ceny są cenami brutto”.</p>';
        echo '</div>';
    }
}

if (!function_exists('mb_strtolower_safe')) {
    function mb_strtolower_safe($text)
    {
        return function_exists('mb_strtolower') ? mb_strtolower((string) $text, 'UTF-8') : strtolower((string) $text);
    }
}

D24_Cennik::init();
