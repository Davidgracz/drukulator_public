<?php
// 0.26.58: analityka wg urządzenia (telefon / tablet / komputer): godziny, kategorie, wyszukiwania, kliknięcia w telefon i e-mail, sesje z kontaktem, aktualizacja bazy 2.3 → 2.4. Uruchamiany z tests/analytics_device_02658.py.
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
$mode = $argv[2] ?? 'fresh';
$cols = fn() => array_column($wpdb->pdo->query('PRAGMA table_info(wp_drukulator_analytics_sessions)')->fetchAll(PDO::FETCH_ASSOC), 'name');
$hour = (int) wp_date('H');

if ($mode === 'upgrade') {
    // Baza 2.3 (po 0.26.9): tabela sesji ma device i lang, ale nie ma contact_seen. Istniejące dane muszą zostać.
    $wpdb->pdo->exec("CREATE TABLE wp_drukulator_analytics_sessions (session_hash char(64) NOT NULL, started_at datetime NOT NULL, last_seen datetime NOT NULL, source varchar(16) NOT NULL DEFAULT 'direct', device varchar(8) NOT NULL DEFAULT '', lang varchar(4) NOT NULL DEFAULT '', price_seen tinyint(1) NOT NULL DEFAULT 0, quote_seen tinyint(1) NOT NULL DEFAULT 0, cart_seen tinyint(1) NOT NULL DEFAULT 0, checkout_seen tinyint(1) NOT NULL DEFAULT 0, order_seen tinyint(1) NOT NULL DEFAULT 0, PRIMARY KEY (session_hash))");
    $wpdb->pdo->exec("CREATE TABLE wp_drukulator_analytics_counts (day date NOT NULL, metric varchar(32) NOT NULL, dimension varchar(120) NOT NULL DEFAULT '', total bigint(20) NOT NULL DEFAULT 0, PRIMARY KEY (day,metric,dimension))");
    $wpdb->pdo->exec("CREATE TABLE wp_drukulator_analytics_sales (order_hash char(64) NOT NULL, day date NOT NULL, PRIMARY KEY (order_hash))");
    $wpdb->pdo->exec("INSERT INTO wp_drukulator_analytics_sessions (session_hash,started_at,last_seen,source,device,cart_seen) VALUES ('" . d24_h('e') . "','" . gmdate('Y-m-d H:i:s', time() - 3600) . "','" . gmdate('Y-m-d H:i:s', time() - 3000) . "','direct','mobile',1)");
    update_option('d24_analytics_db_version', '2.3');
    d24_analytics_add('sessions'); d24_analytics_add('device', 'mobile');
    ok(d24_analytics_install(), 'install po aktualizacji 2.3 → 2.4');
    eq(get_option('d24_analytics_db_version'), '2.4', 'wersja bazy podniesiona do 2.4');
    ok(in_array('contact_seen', $cols(), true), 'kolumna contact_seen dodana');
    $d = d24_analytics_dashboard(7);
    eq($d['segments']['device']['mobile'], array('sessions' => 1, 'price' => 0, 'quote' => 0, 'cart' => 1, 'checkout' => 0, 'orders' => 0, 'contact' => 0), 'stara sesja po aktualizacji: dane zostały, kontakt = 0');
    d24_analytics_browser_event('contact_click', array('kind' => 'phone', 'device' => 'mobile'), d24_h('f'));
    $d = d24_analytics_dashboard(7);
    eq($d['segments']['device']['mobile']['contact'], 1, 'nowa sesja z kliknięciem w telefon');
    echo "OK upgrade\n"; exit(0);
}

ok(d24_analytics_install(), 'install');
eq(get_option('d24_analytics_db_version'), '2.4', 'wersja bazy 2.4');
ok(in_array('contact_seen', $cols(), true), 'tabela sesji ma contact_seen');

// pusty raport ma stały kształt
$e = d24_analytics_dashboard(7)['device_view'];
eq($e['devices'], array('mobile', 'tablet', 'desktop'), 'lista urządzeń');
eq(array_keys($e['hours']), array('mobile', 'tablet', 'desktop'), 'godziny: klucze urządzeń'); eq(count($e['hours']['mobile']), 24, 'godziny: 24 pola');
eq($e['contact_clicks']['phone'], array('mobile' => 0, 'tablet' => 0, 'desktop' => 0, 'unknown' => 0), 'kontakt: pusty kształt');
eq(count($e['series']), 7, 'seria: 7 dni także bez danych');

$M1 = d24_h('1'); $M2 = d24_h('2'); $D1 = d24_h('3'); $T1 = d24_h('4'); $U1 = d24_h('5');
// Telefon 1: ogląda wizytówki, klika numer dwa razy i e-mail, zdarzenie z niedozwolonym rodzajem nie liczy się
d24_analytics_browser_event('page_view', array('page' => 'Wizytówki 24h', 'source' => 'direct', 'device' => 'mobile', 'lang' => 'pl'), $M1);
d24_analytics_browser_event('contact_click', array('kind' => 'phone', 'device' => 'mobile'), $M1);
d24_analytics_browser_event('contact_click', array('kind' => 'phone', 'device' => 'mobile'), $M1);
d24_analytics_browser_event('contact_click', array('kind' => 'email', 'device' => 'mobile'), $M1);
d24_analytics_browser_event('contact_click', array('kind' => 'sms', 'device' => 'mobile'), $M1);
// Telefon 2: tylko ogląda
d24_analytics_browser_event('page_view', array('page' => 'Wizytówki 24h', 'source' => 'search', 'device' => 'mobile', 'lang' => 'pl'), $M2);
d24_analytics_browser_event('page_view', array('page' => 'Start', 'source' => 'search', 'device' => 'mobile', 'lang' => 'pl'), $M2);
// Komputer: pełna ścieżka do koszyka, wyszukiwanie bez wyniku, klik w e-mail
d24_analytics_browser_event('page_view', array('page' => 'Plakaty 24h', 'source' => 'direct', 'device' => 'desktop', 'lang' => 'pl'), $D1);
d24_analytics_browser_event('price_seen', array('page' => 'Plakaty 24h', 'device' => 'desktop'), $D1);
d24_analytics_browser_event('add_to_cart', array('product' => 'Plakaty 24h', 'value' => 80, 'device' => 'desktop'), $D1);
d24_analytics_browser_event('search', array('query' => 'kubki', 'results' => 0, 'device' => 'desktop'), $D1);
d24_analytics_browser_event('search', array('query' => 'ulotki', 'results' => 4, 'device' => 'desktop'), $D1);
d24_analytics_browser_event('contact_click', array('kind' => 'email', 'device' => 'desktop'), $D1);
// Tablet i sesja bez urządzenia
d24_analytics_browser_event('page_view', array('page' => 'Ulotki 24h', 'source' => 'direct', 'device' => 'tablet', 'lang' => 'pl'), $T1);
d24_analytics_browser_event('contact_click', array('kind' => 'phone', 'device' => ''), $U1);

$d = d24_analytics_dashboard(7);
$v = $d['device_view'];
eq($d['totals']['sessions'], 5, 'sesje');
eq($d['totals']['stage_contact'], 3, 'sesje z kontaktem: telefon 1, komputer, sesja bez urządzenia (każda raz)');
eq($v['contact_clicks']['phone'], array('mobile' => 2, 'tablet' => 0, 'desktop' => 0, 'unknown' => 1), 'kliknięcia w telefon wg urządzenia (każde kliknięcie)');
eq($v['contact_clicks']['email'], array('mobile' => 1, 'tablet' => 0, 'desktop' => 1, 'unknown' => 0), 'kliknięcia w e-mail wg urządzenia; rodzaj „sms” pominięty');
eq($d['segments']['device']['mobile']['sessions'], 2, 'lejek: telefon — sesje'); eq($d['segments']['device']['mobile']['contact'], 1, 'lejek: telefon — sesje z kontaktem');
eq($d['segments']['device']['desktop']['contact'], 1, 'lejek: komputer — sesje z kontaktem');
eq($d['segments']['device']['unknown']['contact'], 1, 'lejek: nieznane urządzenie — sesje z kontaktem');
eq($v['hours']['mobile'][$hour], 2, 'godzina: telefon'); eq($v['hours']['desktop'][$hour], 1, 'godzina: komputer'); eq($v['hours']['tablet'][$hour], 1, 'godzina: tablet');
eq(array_sum($v['hours']['mobile']) + array_sum($v['hours']['desktop']) + array_sum($v['hours']['tablet']), 4, 'godziny wg urządzenia: tylko sesje ze znanym urządzeniem');
eq($v['pages']['mobile'], array('Wizytówki' => 2, 'Strona główna' => 1), 'kategorie oglądane na telefonie (malejąco)');
eq($v['pages']['desktop'], array('Plakaty' => 1), 'kategorie oglądane na komputerze');
eq($v['price_products']['desktop'], array('Plakaty' => 1), 'cena po konfiguracji wg urządzenia'); eq($v['cart_products']['desktop'], array('Plakaty' => 1), 'koszyk wg urządzenia');
eq($v['search']['desktop'], array('total' => 2, 'miss' => 1), 'wyszukiwania na komputerze'); eq($v['search']['mobile'], array('total' => 0, 'miss' => 0), 'wyszukiwania na telefonie');
$today = wp_date('Y-m-d');
$todayRow = array_values(array_filter($v['series'], fn($r) => $r['day'] === $today))[0];
eq($todayRow, array('day' => $today, 'mobile' => 2, 'tablet' => 1, 'desktop' => 1), 'seria: dziś wg urządzenia');
eq($v['since'], $today, 'data pierwszych danych wg urządzenia');
// zwykłe liczniki zostają bez zmian
eq($d['devices'], array('mobile' => 2, 'desktop' => 1, 'tablet' => 1), 'stary licznik urządzeń bez zmian'); eq($d['pages']['Wizytówki'], 2, 'stary licznik kategorii bez zmian');

// okres poprzedni: sesje wg urządzenia sprzed tygodnia
$weekAgo = wp_date('Y-m-d', time() - 7 * 86400); $old = wp_date('Y-m-d', time() - 30 * 86400);
foreach (array(array($weekAgo, 'device', 'mobile', 6), array($weekAgo, 'device', 'desktop', 2), array($old, 'device', 'mobile', 50), array($weekAgo, 'dev_hour', 'mobile|10', 9)) as $r) {
    $wpdb->query($wpdb->prepare('INSERT INTO ' . d24_analytics_counts_table() . ' (day,metric,dimension,total) VALUES (%s,%s,%s,%d) ON DUPLICATE KEY UPDATE total=total+VALUES(total)', $r[0], $r[1], $r[2], $r[3]));
}
$p = d24_analytics_dashboard(7)['device_view'];
eq($p['previous_sessions'], array('mobile' => 6, 'tablet' => 0, 'desktop' => 2), 'poprzedni okres: sesje wg urządzenia (bez wpisów sprzed 30 dni)');
eq(d24_analytics_dashboard(7)['device_view']['hours']['mobile'][10], 0, 'godziny z poprzedniego okresu nie wpadają do bieżącego');
// śmieci w wymiarach nie psują raportu
$wpdb->query($wpdb->prepare('INSERT INTO ' . d24_analytics_counts_table() . ' (day,metric,dimension,total) VALUES (%s,%s,%s,%d)', $today, 'dev_hour', 'mobile|99', 5));
$wpdb->query($wpdb->prepare('INSERT INTO ' . d24_analytics_counts_table() . ' (day,metric,dimension,total) VALUES (%s,%s,%s,%d)', $today, 'dev_page', 'toaster|Wizytówki', 5));
$g = d24_analytics_dashboard(7)['device_view'];
eq(array_sum($g['hours']['mobile']), 2, 'godzina spoza 0–23 pominięta'); eq(array_keys($g['pages']), array('mobile', 'tablet', 'desktop'), 'nieznane urządzenie nie tworzy nowego klucza');
// tylko 12 kategorii na urządzenie
for ($i = 1; $i <= 15; $i++) $wpdb->query($wpdb->prepare('INSERT INTO ' . d24_analytics_counts_table() . ' (day,metric,dimension,total) VALUES (%s,%s,%s,%d)', $today, 'dev_page', 'tablet|Kat' . $i, $i));
$g = d24_analytics_dashboard(7)['device_view'];
eq(count($g['pages']['tablet']), 12, 'najwyżej 12 kategorii na urządzenie'); eq(array_key_first($g['pages']['tablet']), 'Kat15', 'najczęstsza kategoria pierwsza');
echo "OK fresh\n";
