<?php
// Atrapa WordPressa do testów Wizualek (php -S): baza SQLite w pliku, opcje w tabeli, kilka funkcji pomocniczych.
// Konfiguracja przez zmienną środowiskową D24_STUB_DIR (katalog z bazą, plikami i dziennikiem maili).
declare(strict_types=1);
$stub_dir = (string) getenv('D24_STUB_DIR');
define('ABSPATH', $stub_dir . '/abspath/');
define('D24_JOBS_FILES_DIR', $stub_dir . '/files');   // pliki zleceń i wizualek leżą poza stroną (jak w produkcji)
const ARRAY_A = 'ARRAY_A';
const DAY_IN_SECONDS = 86400;
date_default_timezone_set('UTC');

function d24_stub_pdo(): PDO
{
    static $pdo = null;
    if (!$pdo) {
        $pdo = new PDO('sqlite:' . getenv('D24_STUB_DIR') . '/db.sqlite');
        $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $pdo->exec('CREATE TABLE IF NOT EXISTS opts (k TEXT PRIMARY KEY, v TEXT)');
        $pdo->exec('PRAGMA busy_timeout = 5000');
    }
    return $pdo;
}
function get_option($k, $d = false) { $r = d24_stub_pdo()->query('SELECT v FROM opts WHERE k = ' . d24_stub_pdo()->quote('o_' . $k))->fetchColumn(); if ($r === false) { return $d; } return is_string($r) && strncmp($r, 'a:', 2) === 0 ? unserialize($r) : $r; }
function update_option($k, $v, $autoload = null) { d24_stub_pdo()->exec('INSERT OR REPLACE INTO opts (k, v) VALUES (' . d24_stub_pdo()->quote('o_' . $k) . ', ' . d24_stub_pdo()->quote(is_array($v) ? serialize($v) : (string) $v) . ')'); return true; }
function get_transient($k) { $r = d24_stub_pdo()->query('SELECT v FROM opts WHERE k = ' . d24_stub_pdo()->quote('t_' . $k))->fetchColumn(); return $r === false ? false : $r; }
function set_transient($k, $v, $ttl = 0) { d24_stub_pdo()->exec('INSERT OR REPLACE INTO opts (k, v) VALUES (' . d24_stub_pdo()->quote('t_' . $k) . ', ' . d24_stub_pdo()->quote((string) $v) . ')'); return true; }
function wp_salt($s = 'auth') { return 'test-salt-' . $s; }
function sanitize_text_field($s) { return trim(preg_replace('/\s+/', ' ', strip_tags((string) $s))); }
function sanitize_textarea_field($s) { return trim(strip_tags((string) $s)); }
function sanitize_email($s) { $s = trim((string) $s); return filter_var($s, FILTER_VALIDATE_EMAIL) ? $s : ''; }
function is_email($s) { return (bool) filter_var((string) $s, FILTER_VALIDATE_EMAIL); }
function wp_unslash($v) { return $v; }
function esc_html($s) { return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8'); }
function esc_attr($s) { return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8'); }
function esc_url($s) { return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8'); }
function esc_textarea($s) { return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8'); }
function home_url($p = '/') { return 'http://' . ($_SERVER['HTTP_HOST'] ?? '127.0.0.1') . $p; }
function wp_date($f, $ts = null) { return (new DateTimeImmutable('@' . ($ts ?? time())))->setTimezone(new DateTimeZone('Europe/Warsaw'))->format($f); }
function wp_json_encode($v, $flags = 0) { return json_encode($v, $flags); }
function wp_safe_redirect($url, $status = 302) { header('Location: ' . $url, true, 303); return true; }
function get_temp_dir() { return sys_get_temp_dir() . '/'; }
function current_time($t, $gmt = 0) { $f = getenv('D24_STUB_DIR') . '/now.txt'; return is_file($f) ? trim((string) file_get_contents($f)) : gmdate('Y-m-d H:i:s'); }   // now.txt: zamrożony czas lokalny w testach
function wp_generate_password($len = 12, $special = true, $extra = false) { $c = 'abcdefghijklmnopqrstuvwxyz0123456789'; $o = ''; for ($i = 0; $i < $len; $i++) { $o .= $c[random_int(0, strlen($c) - 1)]; } return $o; }
function sanitize_file_name($s) { return preg_replace('/[^A-Za-z0-9._ -]/', '-', basename((string) $s)); }
function sanitize_key($s) { return strtolower(preg_replace('/[^a-zA-Z0-9_\-]/', '', (string) $s)); }
function wp_parse_url($u, $c = -1) { return parse_url((string) $u, $c); }
function wp_timezone() { return new DateTimeZone('Europe/Warsaw'); }
function wp_timezone_string() { return 'Europe/Warsaw'; }
function delete_option($k) { d24_stub_pdo()->exec('DELETE FROM opts WHERE k = ' . d24_stub_pdo()->quote('o_' . $k)); return true; }
function delete_transient($k) { d24_stub_pdo()->exec('DELETE FROM opts WHERE k = ' . d24_stub_pdo()->quote('t_' . $k)); return true; }

class D24StubWpdb
{
    public string $prefix = 'wp_';
    public $insert_id = 0;
    public PDO $pdo;
    public function __construct() { $this->pdo = d24_stub_pdo(); }
    public function get_charset_collate() { return ''; }
    public function prepare($sql, ...$args)
    {
        if (count($args) === 1 && is_array($args[0])) { $args = $args[0]; }
        $i = 0;
        return preg_replace_callback('/%[sdf]/', function ($m) use (&$i, $args) {
            if (!array_key_exists($i, $args)) { throw new Exception('prepare: za mało argumentów w ' . $sql); }
            $v = $args[$i++];
            if ($m[0] === '%d') { return (string) (int) $v; }
            if ($m[0] === '%f') { return (string) (float) $v; }
            return $this->pdo->quote((string) $v);
        }, $sql);
    }
    private function fmt_value($fmt, $value) { return $value === null ? 'NULL' : $this->prepare($fmt ?: '%s', $value); }
    public function insert($table, $data, $formats = null)
    {
        $formats = array_values((array) $formats); $cols = array(); $vals = array(); $i = 0;
        foreach ($data as $field => $value) { $cols[] = $field; $vals[] = $this->fmt_value($formats[$i++] ?? '%s', $value); }
        $n = $this->pdo->exec("INSERT INTO {$table} (" . implode(', ', $cols) . ') VALUES (' . implode(', ', $vals) . ')');
        $this->insert_id = (int) $this->pdo->lastInsertId();
        return $n;
    }
    public function update($table, $data, $where, $formats = null, $where_formats = null)
    {
        $formats = array_values((array) $formats); $wf = array_values((array) $where_formats); $set = array(); $i = 0;
        foreach ($data as $field => $value) { $set[] = $field . ' = ' . $this->fmt_value($formats[$i++] ?? '%s', $value); }
        $cond = array(); $j = 0;
        foreach ($where as $field => $value) { $cond[] = $field . ' = ' . $this->fmt_value($wf[$j++] ?? '%s', $value); }
        return $this->pdo->exec("UPDATE {$table} SET " . implode(', ', $set) . ' WHERE ' . implode(' AND ', $cond));
    }
    public function delete($table, $where, $where_formats = null)
    {
        $wf = array_values((array) $where_formats); $cond = array(); $j = 0;
        foreach ($where as $field => $value) { $cond[] = $field . ' = ' . $this->fmt_value($wf[$j++] ?? '%s', $value); }
        return $this->pdo->exec("DELETE FROM {$table} WHERE " . implode(' AND ', $cond));
    }
    public function esc_like($text) { return addcslashes((string) $text, '_%\\'); }
    public function query($sql) { return $this->pdo->exec((string) $sql); }
    public function get_var($sql)
    {
        if (preg_match("/^SHOW TABLES LIKE '(.+)'$/", (string) $sql, $m)) {
            $r = $this->pdo->query("SELECT name FROM sqlite_master WHERE type='table' AND name=" . $this->pdo->quote($m[1]))->fetchColumn();
            return $r === false ? null : $r;
        }
        if (preg_match("/^SHOW COLUMNS FROM (\S+) LIKE '(.+)'$/", (string) $sql, $m)) {
            foreach ($this->pdo->query("PRAGMA table_info({$m[1]})")->fetchAll(PDO::FETCH_ASSOC) as $column) {
                if ($column['name'] === $m[2]) { return $column['name']; }
            }
            return null;
        }
        $r = $this->pdo->query((string) $sql)->fetchColumn();
        return $r === false ? null : $r;
    }
    public function get_row($sql, $mode = null) { $r = $this->pdo->query((string) $sql)->fetch(PDO::FETCH_ASSOC); return $r === false ? null : $r; }
    public function get_results($sql, $mode = null) { return $this->pdo->query((string) $sql)->fetchAll(PDO::FETCH_ASSOC); }
}
$wpdb = new D24StubWpdb();

/** dbDelta: tworzy tabelę z definicji MySQL (SQLite zamiast MySQL). */
function dbDelta($sql)
{
    global $wpdb;
    if (!preg_match('/CREATE TABLE (\S+) \((.*)\)\s*;?\s*$/s', $sql, $m)) { throw new Exception('dbDelta: nie rozpoznano ' . $sql); }
    $table = $m[1]; $columns = array(); $keys = array(); $unique = array(); $auto = false;
    foreach (preg_split('/,\s*\n/', trim($m[2])) as $line) {
        $line = trim($line);
        if ($line === '') { continue; }
        if (preg_match('/^PRIMARY KEY\s+\((.+)\)$/i', $line, $k)) { $keys[] = 'PRIMARY KEY (' . $k[1] . ')'; continue; }
        if (preg_match('/^UNIQUE KEY\s+(\w+)\s+\((.+)\)$/i', $line, $k)) { $unique[] = array($k[1], $k[2]); continue; }
        if (preg_match('/^KEY\s/i', $line)) { continue; }
        $line = preg_replace('/\s+unsigned\b/i', '', $line);
        if (stripos($line, 'AUTO_INCREMENT') !== false) { preg_match('/^(\w+)\s/', $line, $c); $columns[$c[1]] = $c[1] . ' INTEGER PRIMARY KEY AUTOINCREMENT'; $auto = true; continue; }
        preg_match('/^(\w+)\s+(.*)$/', $line, $c); $columns[$c[1]] = $line;
    }
    if ($auto) { $keys = array_values(array_filter($keys, fn($k) => stripos($k, 'PRIMARY KEY') !== 0)); }
    $exists = $wpdb->pdo->query("SELECT name FROM sqlite_master WHERE type='table' AND name=" . $wpdb->pdo->quote($table))->fetchColumn();
    if (!$exists) { $wpdb->pdo->exec("CREATE TABLE {$table} (" . implode(', ', array_merge(array_values($columns), $keys)) . ')'); }
    else {   // jak prawdziwy dbDelta: dopisuje brakujące kolumny do istniejącej tabeli
        $have = array_column($wpdb->pdo->query("PRAGMA table_info({$table})")->fetchAll(PDO::FETCH_ASSOC), 'name');
        foreach ($columns as $name => $definition) {
            if (!in_array($name, $have, true)) { $wpdb->pdo->exec("ALTER TABLE {$table} ADD COLUMN {$definition}"); }
        }
    }
    foreach ($unique as [$name, $cols]) { $wpdb->pdo->exec("CREATE UNIQUE INDEX IF NOT EXISTS ux_{$table}_{$name} ON {$table} ({$cols})"); }
}
