<?php
// 0.26.42: test odejmowania zamówienia ze statystyk (usunięcie zlecenia). Oparty na atrapie z testu 0.26.9: test rozszerzonej analityki (okres poprzedni, godziny, urządzenia, język, wartość wg kategorii, lejek wg segmentów) na atrapie WordPressa (SQLite). Uruchamiany z tests/analytics_v2_0269.py.
declare(strict_types=1);
$stub = sys_get_temp_dir() . '/d24_wp_stub_' . getmypid() . '/';
@mkdir($stub . 'wp-admin/includes', 0777, true);
file_put_contents($stub . 'wp-admin/includes/upgrade.php', "<?php\n");   // dbDelta() jest atrapą poniżej
define('ABSPATH', $stub);
const DAY_IN_SECONDS = 86400; const HOUR_IN_SECONDS = 3600; const ARRAY_A = 'ARRAY_A';
date_default_timezone_set('UTC');
$GLOBALS['d24_opts'] = array(); $GLOBALS['d24_transients'] = array();
function get_option($k, $d = false) { return $GLOBALS['d24_opts'][$k] ?? $d; }
function update_option($k, $v, $autoload = null) { $GLOBALS['d24_opts'][$k] = $v; return true; }
function get_transient($k) { return $GLOBALS['d24_transients'][$k] ?? false; }
function set_transient($k, $v, $ttl = 0) { $GLOBALS['d24_transients'][$k] = $v; return true; }
function wp_salt($s = 'auth') { return 'test-salt-' . $s; }
function wp_timezone() { return new DateTimeZone('Europe/Warsaw'); }
function wp_date($format, $ts = null) { return (new DateTimeImmutable('@' . ($ts ?? time())))->setTimezone(wp_timezone())->format($format); }
function current_time($type, $gmt = 0) { return gmdate('Y-m-d H:i:s'); }
function sanitize_text_field($s) { return trim(strip_tags((string) $s)); }
function wp_json_encode($v, $f = 0) { return json_encode($v, $f); }
class FakeWpdb {
    public string $prefix = 'wp_'; public PDO $pdo;
    function __construct() { $this->pdo = new PDO('sqlite::memory:'); $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION); }
    function get_charset_collate() { return ''; }
    function prepare($sql, ...$args) {
        $i = 0;
        return preg_replace_callback('/%[sd]/', function ($m) use (&$i, $args) {
            $v = $args[$i++];
            return $m[0] === '%d' ? (string) (int) $v : $this->pdo->quote((string) $v);
        }, $sql);
    }
    private function tr(string $sql): string {
        $sql = preg_replace('/^\s*INSERT\s+IGNORE\s+INTO/i', 'INSERT OR IGNORE INTO', $sql);
        return str_replace('ON DUPLICATE KEY UPDATE total=total+VALUES(total)', 'ON CONFLICT(day,metric,dimension) DO UPDATE SET total=total+excluded.total', $sql);
    }
    function query($sql) { return $this->pdo->exec($this->tr((string) $sql)); }
    function get_var($sql) {
        if (preg_match("/^SHOW TABLES LIKE '(.+)'$/", (string) $sql, $m)) {
            $r = $this->pdo->query("SELECT name FROM sqlite_master WHERE type='table' AND name=" . $this->pdo->quote($m[1]))->fetchColumn();
            return $r === false ? null : $r;
        }
        $r = $this->pdo->query($this->tr((string) $sql))->fetchColumn();
        return $r === false ? null : $r;
    }
    function get_results($sql, $mode = null) { return $this->pdo->query($this->tr((string) $sql))->fetchAll(PDO::FETCH_ASSOC); }
}
$wpdb = new FakeWpdb();
// dbDelta: tworzy tabelę albo dodaje brakujące kolumny (jak prawdziwy dbDelta dla istniejącej tabeli).
function dbDelta($sql) {
    global $wpdb;
    if (!preg_match('/CREATE TABLE (\S+) \((.*)\)\s*;?\s*$/s', $sql, $m)) throw new Exception('dbDelta: nie rozpoznano ' . $sql);
    $table = $m[1]; $columns = array(); $keys = array();
    foreach (preg_split('/,\s*\n/', trim($m[2])) as $line) {
        $line = trim($line);
        if ($line === '') continue;
        if (preg_match('/^PRIMARY KEY\s+\((.+)\)$/i', $line, $k)) { $keys[] = 'PRIMARY KEY (' . $k[1] . ')'; continue; }
        if (preg_match('/^KEY\s/i', $line)) continue;
        $line = preg_replace('/\s+unsigned\b/i', '', $line);   // SQLite nie zna „unsigned”
        preg_match('/^(\w+)\s+(.*)$/', $line, $c); $columns[$c[1]] = $line;
    }
    $exists = $wpdb->pdo->query("SELECT name FROM sqlite_master WHERE type='table' AND name=" . $wpdb->pdo->quote($table))->fetchColumn();
    if (!$exists) { $wpdb->pdo->exec("CREATE TABLE {$table} (" . implode(', ', array_merge(array_values($columns), $keys)) . ')'); return; }
    $have = array_column($wpdb->pdo->query("PRAGMA table_info({$table})")->fetchAll(PDO::FETCH_ASSOC), 'name');
    foreach ($columns as $name => $def) if (!in_array($name, $have, true)) $wpdb->pdo->exec("ALTER TABLE {$table} ADD COLUMN {$def}");
}
function d24_h(string $n): string { return str_repeat($n, 32); }   // 32 znaki hex
function ok(bool $c, string $msg): void { if (!$c) { fwrite(STDERR, "FAIL: $msg\n"); exit(1); } }
function eq($a, $b, string $msg): void { if ($a !== $b) { fwrite(STDERR, "FAIL: $msg\n  jest:   " . json_encode($a, JSON_UNESCAPED_UNICODE) . "\n  oczek.: " . json_encode($b, JSON_UNESCAPED_UNICODE) . "\n"); exit(1); } }


require_once $argv[1] . '/analytics-v2-lib.php';
d24_analytics_install();
/** Liczniki zależne od zamówień. Wejścia (sesje, godziny, źródła) zostają: wizyta klienta się odbyła, nawet gdy zamówienie usunięto. */
function counts(): array {
    global $wpdb; $out = array();
    foreach ($wpdb->get_results("SELECT day,metric,dimension,total FROM wp_drukulator_analytics_counts WHERE total > 0 AND metric IN ('orders_verified','orders_value_cents','product_order','product_order_value','stage_order') ORDER BY day,metric,dimension", ARRAY_A) as $r) $out[$r['day'] . '|' . $r['metric'] . '|' . $r['dimension']] = (int) $r['total'];
    return $out;
}
function sales(): int { global $wpdb; return (int) $wpdb->get_var('SELECT COUNT(*) FROM wp_drukulator_analytics_sales'); }
$cartA = array(array('title' => 'Wizytówki 90x50', 'price' => 120.5), array('title' => 'Plakat A2', 'price' => 80));
$cartB = array(array('title' => 'Ulotki A5', 'price' => 45.99));
$today = wp_date('Y-m-d');

// B zostaje w statystykach; A (próbne) zostanie usunięte
d24_analytics_verified_order('D24-B', 45.99, $cartB, d24_h('b'));
$onlyB = counts();
d24_analytics_verified_order('D24-A', 200.5, $cartA, d24_h('a'));
$both = counts();
ok($both !== $onlyB, 'dwa zamówienia dają inne liczniki niż jedno');
eq($both[$today . '|orders_verified|'], 2, 'dwa przyjęte zapytania');
eq($both[$today . '|orders_value_cents|'], 4599 + 20050, 'wartość obu zamówień w groszach');
eq($both[$today . '|stage_order|'], 2, 'dwie sesje doszły do zamówienia');

ok(d24_analytics_forget_order('D24-A', array()) === true, 'usunięcie policzonego zamówienia zwraca true');
eq(counts(), $onlyB, 'po usunięciu A liczniki zamówień są jak przed jego złożeniem (zamówienia, wartość, produkty, sesje z zamówieniem)');
eq(sales(), 1, 'wiersz sprzedaży A usunięty, B zostaje');
ok(d24_analytics_forget_order('D24-A', array()) === false, 'drugie usunięcie tego samego nic nie robi');
eq(counts(), $onlyB, 'drugie usunięcie nie zmienia liczników');
ok(d24_analytics_forget_order('D24-NIE-MA', array()) === false, 'zamówienie, którego nie liczono, zwraca false');
eq(counts(), $onlyB, 'nieznane zamówienie nie zmienia liczników');
$hashA = hash_hmac('sha256', 'D24-A', wp_salt('auth'));
eq((int) $wpdb->get_var("SELECT order_seen FROM wp_drukulator_analytics_sessions WHERE session_hash = '" . d24_analytics_token_hash(d24_h('a')) . "'"), 0, 'sesja A nie jest już oznaczona jako „zamówiła”');
eq((int) $wpdb->get_var("SELECT order_seen FROM wp_drukulator_analytics_sessions WHERE session_hash = '" . d24_analytics_token_hash(d24_h('b')) . "'"), 1, 'sesja B nadal „zamówiła”');

// Starsze zamówienie (przed 0.26.42): wiersz sprzedaży bez zapisu — liczymy z danych zlecenia
$before = counts();
$wpdb->query("INSERT INTO wp_drukulator_analytics_sales (order_hash,day) VALUES ('" . hash_hmac('sha256', 'D24-STARE', wp_salt('auth')) . "','$today')");
d24_analytics_add('orders_verified'); d24_analytics_add('orders_value_cents', '', 15000);
d24_analytics_add('product_order', 'Wizytówki'); d24_analytics_add('product_order_value', 'Wizytówki', 15000);
$old = array('total' => 150.0, 'items' => json_encode(array(array('title' => 'Wizytówki 90x50', 'price' => 150))));
ok(d24_analytics_forget_order('D24-STARE', $old) === true, 'starsze zamówienie: usunięte na podstawie danych zlecenia');
eq(counts(), $before, 'starsze zamówienie: liczniki wracają do stanu sprzed niego');

// Dwa zamówienia z jednej sesji: sesja przestaje „zamawiać” dopiero po usunięciu obu
d24_analytics_verified_order('D24-S1', 10.0, array(array('title' => 'Naklejki', 'price' => 10)), d24_h('c'));
d24_analytics_verified_order('D24-S2', 20.0, array(array('title' => 'Naklejki', 'price' => 20)), d24_h('c'));
$sessC = d24_analytics_token_hash(d24_h('c'));
$stageBefore = counts()[$today . '|stage_order|'];
d24_analytics_forget_order('D24-S1', array());
eq((int) $wpdb->get_var("SELECT order_seen FROM wp_drukulator_analytics_sessions WHERE session_hash = '$sessC'"), 1, 'sesja z dwoma zamówieniami: po usunięciu jednego nadal „zamówiła”');
eq(counts()[$today . '|stage_order|'], $stageBefore, 'sesja z dwoma zamówieniami: licznik sesji bez zmian');
d24_analytics_forget_order('D24-S2', array());
eq((int) $wpdb->get_var("SELECT order_seen FROM wp_drukulator_analytics_sessions WHERE session_hash = '$sessC'"), 0, 'po usunięciu obu sesja nie „zamawia”');
eq(counts()[$today . '|stage_order|'], $stageBefore - 1, 'licznik sesji zmniejszony o jedną');
eq(counts()[$today . '|orders_verified|'], 1, 'zostało jedno zamówienie (B)');

// Licznik nigdy nie schodzi poniżej zera
$wpdb->query("INSERT INTO wp_drukulator_analytics_sales (order_hash,day,detail) VALUES ('" . hash_hmac('sha256', 'D24-ZERO', wp_salt('auth')) . "','2020-01-01','" . '{"cents":99999,"items":[["Nieistniejące",5000]]}' . "')");
ok(d24_analytics_forget_order('D24-ZERO', array()) === true, 'zamówienie z dnia bez liczników');
ok(min(counts()) >= 0 && !array_key_exists('2020-01-01|orders_verified|', counts()), 'brak ujemnych i fałszywych liczników');
echo "OK forget\n";
