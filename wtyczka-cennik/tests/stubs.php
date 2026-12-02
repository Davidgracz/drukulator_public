<?php
define('ABSPATH', getenv('D24_ABSPATH') ?: sys_get_temp_dir() . '/d24-no-wp/');
$GLOBALS['sc'] = []; $GLOBALS['hooks'] = [];
function add_shortcode($n, $cb) { $GLOBALS['sc'][$n] = $cb; }
function add_action($n, $cb) { $GLOBALS['hooks'][$n][] = $cb; }
function do_action($n) { foreach ($GLOBALS['hooks'][$n] ?? [] as $cb) { call_user_func($cb); } }
function apply_filters($n, $v) { return $v; }
function add_management_page() {}
function esc_html($s) { return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8'); }
function esc_url($s) { return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8'); }
function sanitize_key($k) { return preg_replace('/[^a-z0-9_\-]/', '', strtolower((string)$k)); }
function shortcode_atts($d, $a, $s = '') { $o = $d; foreach ($a as $k => $v) { if (array_key_exists($k, $d)) { $o[$k] = $v; } } return $o; }
function home_url($p = '') { return 'https://druk24.szczecin.pl' . $p; }
function current_user_can($c) { return getenv('D24_ADMIN') === '1'; }
function wp_date($f, $t) { return date($f, $t); }
function do_sc($tag, $atts) { return call_user_func($GLOBALS['sc']['d24_cennik'], $atts); }
