<?php
/** Druk24 0.22.8 (0.25.5: krok „cena po konfiguracji”, wartość koszyków, błędy wysyłki; 0.26.9: porównanie okresów, godziny, urządzenia, język, wartość zapytań wg kategorii) - aggregate analytics; no IP addresses, names or email addresses. */
declare(strict_types=1);
if (!defined('ABSPATH')) { exit; }

// 0.25.5: wersja 2.1 dodaje do tabeli sesji kolumnę price_seen (dbDelta uzupełnia ją w istniejącej tabeli).
// 0.26.9: wersja 2.2 dodaje do tabeli sesji kolumny device (klasa urządzenia) i lang (język strony) — tylko ogólne kategorie, bez User-Agenta i IP.
// 0.26.58: wersja 2.4 dodaje kolumnę contact_seen (sesja kliknęła numer telefonu albo adres e-mail); liczniki wg urządzenia (dev_*) nie wymagają zmian w tabelach.
const D24_ANALYTICS_DB_VERSION = '2.4';
const D24_ANALYTICS_DEVICES = array('mobile', 'tablet', 'desktop');
const D24_ANALYTICS_PERIODS = array(1, 7, 14, 30, 90);
const D24_ANALYTICS_SESSION_RETENTION_DAYS = 90;   // 0.26.52: było 45; tyle, ile najdłuższy okres raportu
const D24_ANALYTICS_TOTAL_RETENTION_DAYS = 180;

function d24_analytics_session_table(): string {
    global $wpdb;
    return $wpdb->prefix . 'drukulator_analytics_sessions';
}
function d24_analytics_counts_table(): string {
    global $wpdb;
    return $wpdb->prefix . 'drukulator_analytics_counts';
}
function d24_analytics_sales_table(): string {
    global $wpdb;
    return $wpdb->prefix . 'drukulator_analytics_sales';
}
function d24_analytics_install(): bool {
    if (get_option('d24_analytics_db_version') === D24_ANALYTICS_DB_VERSION) return true;
    global $wpdb;
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    $charset = $wpdb->get_charset_collate();
    $sessions = d24_analytics_session_table();
    $counts = d24_analytics_counts_table();
    $sales = d24_analytics_sales_table();
    dbDelta("CREATE TABLE {$sessions} (
        session_hash char(64) NOT NULL,
        started_at datetime NOT NULL,
        last_seen datetime NOT NULL,
        source varchar(16) NOT NULL DEFAULT 'direct',
        device varchar(8) NOT NULL DEFAULT '',
        lang varchar(4) NOT NULL DEFAULT '',
        price_seen tinyint(1) NOT NULL DEFAULT 0,
        quote_seen tinyint(1) NOT NULL DEFAULT 0,
        cart_seen tinyint(1) NOT NULL DEFAULT 0,
        checkout_seen tinyint(1) NOT NULL DEFAULT 0,
        order_seen tinyint(1) NOT NULL DEFAULT 0,
        contact_seen tinyint(1) NOT NULL DEFAULT 0,
        PRIMARY KEY  (session_hash),
        KEY started_at (started_at),
        KEY last_seen (last_seen)
    ) {$charset};");
    dbDelta("CREATE TABLE {$counts} (
        day date NOT NULL,
        metric varchar(32) NOT NULL,
        dimension varchar(120) NOT NULL DEFAULT '',
        total bigint(20) unsigned NOT NULL DEFAULT 0,
        PRIMARY KEY  (day,metric,dimension),
        KEY metric_day (metric,day)
    ) {$charset};");
    dbDelta("CREATE TABLE {$sales} (
        order_hash char(64) NOT NULL,
        day date NOT NULL,
        session_hash char(64) NOT NULL DEFAULT '',
        detail text NULL,
        PRIMARY KEY  (order_hash),
        KEY day (day),
        KEY session_hash (session_hash)
    ) {$charset};");
    $ok = $wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $sessions)) === $sessions
        && $wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $counts)) === $counts
        && $wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $sales)) === $sales;
    if ($ok) update_option('d24_analytics_db_version', D24_ANALYTICS_DB_VERSION, false);
    return $ok;
}
function d24_analytics_token_hash($token): string {
    if (!is_string($token) || !preg_match('/^[a-f0-9]{32}$/D', $token)) return '';
    return hash_hmac('sha256', $token, wp_salt('auth'));
}
function d24_analytics_clean_dimension($input, int $max = 100): string {
    $value = trim(sanitize_text_field((string) $input));
    if (strpos($value, '@') !== false || preg_match('/\+?\d[\d\s().-]{6,}\d/', $value)) return '';
    $value = preg_replace('/\s+/u', ' ', $value) ?: '';
    return function_exists('mb_substr') ? mb_substr($value, 0, $max, 'UTF-8') : substr($value, 0, $max);
}
/** Bucket arbitrary product names into a fixed set; prevents storing customer-written text. */
function d24_analytics_product_bucket($input): string {
    $name = d24_analytics_clean_dimension($input, 120);
    $name = function_exists('mb_strtolower') ? mb_strtolower($name, 'UTF-8') : strtolower($name);
    $name = strtr($name, array('ą'=>'a','ć'=>'c','ę'=>'e','ł'=>'l','ń'=>'n','ó'=>'o','ś'=>'s','ź'=>'z','ż'=>'z'));
    $categories = array(
        'wizytow' => 'Wizytówki', 'ulotk' => 'Ulotki', 'plakat' => 'Plakaty',
        'cyfrow' => 'Druk cyfrowy', 'ksero' => 'Druk cyfrowy i ksero',
        'naklejk' => 'Naklejki i etykiety', 'etykiet' => 'Naklejki i etykiety',
        'magnes' => 'Magnesy', 'baner' => 'Banery', 'foli' => 'Folie',
        'roll-up' => 'Roll-upy i X-banery', 'x-banner' => 'Roll-upy i X-banery',
        'pcv' => 'Płyty PCV', 'piank' => 'Pianki', 'obrazy' => 'Obrazy', 'obraz' => 'Obrazy',
        'canvas' => 'Obrazy', 'kalendarz' => 'Kalendarze', 'biuwar' => 'Biuwary',
        'notes' => 'Notesy', 'bloczk' => 'Bloczki', 'teczk' => 'Teczki',
        'papier firmow' => 'Papier firmowy', 'kopert' => 'Koperty',
        'koszulk' => 'Odzież z nadrukiem', 'odziez' => 'Odzież z nadrukiem',
        'zaproszen' => 'Zaproszenia', 'slub' => 'Materiały ślubne',
        'pieczat' => 'Pieczątki', 'lamin' => 'Laminowanie',
        'szyld' => 'Tablice i szyldy', 'druk 3d' => 'Druk 3D',
    );
    foreach ($categories as $part => $label) {
        if (strpos($name, $part) !== false) return $label;
    }
    return 'Inne produkty';
}
/** 0.25.5: przyczyny nieudanej wysyłki zamówienia — stały zestaw, żadnego tekstu wpisanego przez klienta. */
function d24_analytics_order_error_reason($reason): string {
    $reason = (string) $reason;
    return in_array($reason, array('stale_item', 'limit', 'validation', 'files', 'network', 'server'), true) ? $reason : 'server';
}
function d24_analytics_source($source): string {
    $source = (string) $source;
    return in_array($source, array('direct','search','social','referral'), true) ? $source : 'direct';
}
/** 0.26.9: klasa urządzenia z szerokości ekranu (liczona w przeglądarce); nic poza trzema wartościami nie jest zapisywane. */
function d24_analytics_device($device): string {
    $device = (string) $device;
    return in_array($device, array('mobile','tablet','desktop'), true) ? $device : '';
}
/** 0.26.9: język strony w chwili wejścia (pl / en); inne wartości (np. żartobliwe wersje językowe) trafiają do „other”. */
function d24_analytics_lang($lang): string {
    $lang = (string) $lang;
    if ($lang === '') return '';
    return in_array($lang, array('pl','en'), true) ? $lang : 'other';
}
function d24_analytics_add(string $metric, string $dimension = '', int $delta = 1): void {
    if ($delta <= 0 || $delta > 50000000) return;
    global $wpdb;
    $table = d24_analytics_counts_table();
    $wpdb->query($wpdb->prepare(
        "INSERT INTO {$table} (day,metric,dimension,total) VALUES (%s,%s,%s,%d) ON DUPLICATE KEY UPDATE total=total+VALUES(total)",
        wp_date('Y-m-d'), $metric, $dimension, $delta
    ));
}
/** Insert anonymous browser-session identity once; returns hash or '' if analytics unavailable. */
function d24_analytics_touch($token, $source = 'direct', $device = '', $lang = ''): string {
    $hash = d24_analytics_token_hash($token);
    if ($hash === '' || !d24_analytics_install()) return '';
    global $wpdb;
    $table = d24_analytics_session_table();
    $now = current_time('mysql', true);
    $source = d24_analytics_source($source);
    $device = d24_analytics_device($device);
    $lang = d24_analytics_lang($lang);
    $inserted = $wpdb->query($wpdb->prepare(
        "INSERT IGNORE INTO {$table} (session_hash,started_at,last_seen,source,device,lang) VALUES (%s,%s,%s,%s,%s,%s)",
        $hash, $now, $now, $source, $device, $lang
    ));
    if ($inserted === 1) {
        d24_analytics_add('sessions');
        d24_analytics_add('source', $source);
        // 0.26.9: godzina wejścia (czas strony), urządzenie i język — tylko liczniki zbiorcze.
        d24_analytics_add('hour', wp_date('H'));
        if ($device !== '') {
            d24_analytics_add('device', $device);
            d24_analytics_add('dev_hour', $device . '|' . wp_date('H'));   // 0.26.58: godzina wejścia osobno dla telefonu, tabletu i komputera
        }
        if ($lang !== '') d24_analytics_add('lang', $lang);
    } else {
        $wpdb->query($wpdb->prepare("UPDATE {$table} SET last_seen=%s WHERE session_hash=%s", $now, $hash));
    }
    return $hash;
}
/** First occurrence of funnel stage per visit. Atomic database update prevents double counting. */
function d24_analytics_stage(string $hash, string $stage): void {
    $fields = array('price' => 'price_seen', 'quote' => 'quote_seen', 'cart' => 'cart_seen', 'checkout' => 'checkout_seen', 'order' => 'order_seen', 'contact' => 'contact_seen');
    if ($hash === '' || !isset($fields[$stage])) return;
    global $wpdb;
    $table = d24_analytics_session_table();
    $field = $fields[$stage]; // Strict hardcoded column allowlist.
    $updated = $wpdb->query($wpdb->prepare(
        "UPDATE {$table} SET {$field}=1,last_seen=%s WHERE session_hash=%s AND {$field}=0",
        current_time('mysql', true), $hash
    ));
    if ($updated === 1) d24_analytics_add('stage_' . $stage);
}
function d24_analytics_browser_event(string $event, array $data, $session): void {
    try {
        $hash = d24_analytics_touch($session, $data['source'] ?? 'direct', $data['device'] ?? '', $data['lang'] ?? '');
        if ($hash === '') return;
        $device = d24_analytics_device($data['device'] ?? '');   // 0.26.58: liczniki wg urządzenia (puste = nie liczymy)
        if ($event === 'quote_view') d24_analytics_stage($hash, 'quote');
        // 0.26.58: kliknięcie numeru telefonu albo adresu e-mail (tylko rodzaj, nigdy sam numer czy adres).
        if ($event === 'contact_click') {
            $kind = (string) ($data['kind'] ?? '');
            if (in_array($kind, array('phone', 'email'), true)) {
                d24_analytics_stage($hash, 'contact');
                d24_analytics_add('contact_click', $kind . '|' . ($device !== '' ? $device : 'unknown'));
            }
        }
        // 0.25.5: klient zmienił parametry i zobaczył cenę (sama cena domyślna po wejściu na stronę się nie liczy).
        if ($event === 'price_seen') {
            d24_analytics_stage($hash, 'price');
            $priceBucket = d24_analytics_product_bucket($data['page'] ?? '');
            d24_analytics_add('product_price', $priceBucket);
            if ($device !== '') d24_analytics_add('dev_price', $device . '|' . $priceBucket);
        }
        if ($event === 'order_error') d24_analytics_add('order_error', d24_analytics_order_error_reason($data['reason'] ?? ''));
        if ($event === 'add_to_cart') {
            d24_analytics_stage($hash, 'cart');
            $product = d24_analytics_product_bucket($data['product'] ?? '');
            d24_analytics_add('product_cart', $product);
            if ($device !== '') d24_analytics_add('dev_cart', $device . '|' . $product);
            // 0.25.5: wartość pozycji dodanej do koszyka (tylko poprawne kwoty do limitu zamówienia 5000 zł).
            $cartValue = (float) ($data['value'] ?? 0);
            if (is_finite($cartValue) && $cartValue > 0 && $cartValue <= 5000) {
                d24_analytics_add('cart_items');
                $cartCents = (int) round($cartValue * 100);
                if ($cartCents > 0) d24_analytics_add('cart_value_cents', '', $cartCents);
            }
        }
        if ($event === 'checkout_view') d24_analytics_stage($hash, 'checkout');
        if ($event === 'page_view') {
            $page = d24_analytics_clean_dimension($data['page'] ?? '');
            if ($page !== '') {
                $pageBucket = preg_match('/^(home|start|glowna|strona glowna)$/i', $page) ? 'Strona główna' : d24_analytics_product_bucket($page);
                d24_analytics_add('page', $pageBucket);
                if ($device !== '') d24_analytics_add('dev_page', $device . '|' . $pageBucket);
            }
        }
        if ($event === 'search') {
            d24_analytics_add('search');
            if ($device !== '') d24_analytics_add('dev_search', $device);
            if ((int) ($data['results'] ?? 0) === 0) {
                d24_analytics_add('search_miss');
                if ($device !== '') d24_analytics_add('dev_search_miss', $device);
            }
        }
        d24_analytics_prune();
    } catch (Throwable $ignored) { /* Analytics must never interrupt the calculator. */ }
}
/**
 * 0.26.42: ile zamówienie dokłada do statystyk — kwota razem (w groszach) i pozycje w podziale na kategorie.
 * Ta sama funkcja liczy przy przyjęciu zamówienia i przy odejmowaniu go (usunięcie zlecenia), żeby wyszło dokładnie to samo.
 */
function d24_analytics_order_footprint(float $gross, array $cart): array {
    $cents = (int) round(max(0.0, min(5000.0, $gross)) * 100);
    $items = array();
    foreach (array_slice($cart, 0, 30) as $item) {
        if (!is_array($item)) continue;
        $itemPrice = isset($item['price']) && is_numeric($item['price']) ? (float) $item['price'] : 0.0;
        $items[] = array(d24_analytics_product_bucket($item['title'] ?? ''), (int) round(max(0.0, min(5000.0, $itemPrice)) * 100));
    }
    return array('cents' => $cents, 'items' => $items);
}
/** Called only after server accepted the actual shop e-mail, never from unauthenticated tracking. */
function d24_analytics_verified_order(string $order_id, float $gross, array $cart, $session = null): void {
    try {
        if (!d24_analytics_install()) return;
        global $wpdb;
        $table = d24_analytics_sales_table();
        $hash = hash_hmac('sha256', $order_id, wp_salt('auth'));
        $footprint = d24_analytics_order_footprint($gross, $cart);
        // 0.26.42: zapamiętujemy, co zamówienie dołożyło do liczników (i z której sesji było), żeby dało się je później dokładnie odjąć.
        $inserted = $wpdb->query($wpdb->prepare(
            "INSERT IGNORE INTO {$table} (order_hash,day,session_hash,detail) VALUES (%s,%s,%s,%s)",
            $hash, wp_date('Y-m-d'), d24_analytics_token_hash($session), wp_json_encode($footprint)
        ));
        if ($inserted !== 1) return; // Idempotent.
        d24_analytics_add('orders_verified');
        if ($footprint['cents'] > 0) d24_analytics_add('orders_value_cents', '', $footprint['cents']);
        foreach ($footprint['items'] as $row) {
            d24_analytics_add('product_order', $row[0]);
            // 0.26.9: wartość pozycji w przyjętym zapytaniu, w podziale na kategorię (do tabeli produktów w panelu).
            if ($row[1] > 0) d24_analytics_add('product_order_value', $row[0], $row[1]);
        }
        $sessionHash = d24_analytics_touch($session);
        if ($sessionHash !== '') d24_analytics_stage($sessionHash, 'order');
        d24_analytics_prune();
    } catch (Throwable $ignored) { /* Accepted order remains successful even if statistics fail. */ }
}
/** 0.26.42: odejmuje od licznika danego dnia (nie schodzi poniżej zera). */
function d24_analytics_subtract(string $day, string $metric, string $dimension, int $delta): void {
    if ($delta <= 0) return;
    global $wpdb;
    $table = d24_analytics_counts_table();
    $wpdb->query($wpdb->prepare(
        "UPDATE {$table} SET total = CASE WHEN total > %d THEN total - %d ELSE 0 END WHERE day=%s AND metric=%s AND dimension=%s",
        $delta, $delta, $day, $metric, $dimension
    ));
}
/**
 * 0.26.42: usuwa zamówienie ze statystyk (przy trwałym usunięciu zlecenia). Zwraca true, gdy zamówienie było policzone.
 * Odejmuje dokładnie to, co dołożyło przy przyjęciu. Dla zamówień policzonych przed 0.26.42 nie ma tego zapisu,
 * więc kwoty i pozycje wyliczane są z aktualnych danych zlecenia ($order) — jeśli ktoś zmienił cenę po przyjęciu, odejmie się nowa.
 */
function d24_analytics_forget_order(string $order_id, array $order = array()): bool {
    try {
        if (!d24_analytics_install()) return false;
        global $wpdb;
        $sales = d24_analytics_sales_table();
        $hash = hash_hmac('sha256', $order_id, wp_salt('auth'));
        $rows = $wpdb->get_results($wpdb->prepare("SELECT day,session_hash,detail FROM {$sales} WHERE order_hash=%s", $hash), ARRAY_A);
        if (!is_array($rows) || !$rows) return false;
        $row = $rows[0];
        $day = (string) $row['day'];
        $footprint = json_decode((string) ($row['detail'] ?? ''), true);
        if (!is_array($footprint) || !isset($footprint['cents'], $footprint['items']) || !is_array($footprint['items'])) {
            $items = $order['items'] ?? array();
            if (is_string($items)) $items = json_decode($items, true);
            $footprint = d24_analytics_order_footprint((float) ($order['total'] ?? 0), is_array($items) ? $items : array());
        }
        $wpdb->query($wpdb->prepare("DELETE FROM {$sales} WHERE order_hash=%s", $hash));
        d24_analytics_subtract($day, 'orders_verified', '', 1);
        d24_analytics_subtract($day, 'orders_value_cents', '', (int) $footprint['cents']);
        foreach ($footprint['items'] as $item) {
            if (!is_array($item) || count($item) < 2) continue;
            d24_analytics_subtract($day, 'product_order', (string) $item[0], 1);
            d24_analytics_subtract($day, 'product_order_value', (string) $item[0], (int) $item[1]);
        }
        // Sesja klienta przestaje liczyć się jako „doszła do zamówienia”, o ile nie złożyła w niej innego, które zostaje.
        $session = (string) ($row['session_hash'] ?? '');
        if ($session !== '') {
            $others = (int) $wpdb->get_var($wpdb->prepare("SELECT COUNT(*) FROM {$sales} WHERE session_hash=%s", $session));
            if ($others === 0) {
                $reset = $wpdb->query($wpdb->prepare("UPDATE " . d24_analytics_session_table() . " SET order_seen=0 WHERE session_hash=%s AND order_seen=1", $session));
                if ($reset === 1) d24_analytics_subtract($day, 'stage_order', '', 1);
            }
        }
        return true;
    } catch (Throwable $ignored) {
        return false;
    }
}
function d24_analytics_prune(): void {
    if (get_transient('d24_analytics_prune_lock')) return;
    set_transient('d24_analytics_prune_lock', 1, DAY_IN_SECONDS);
    global $wpdb;
    $sessionCutoff = gmdate('Y-m-d H:i:s', time() - D24_ANALYTICS_SESSION_RETENTION_DAYS * DAY_IN_SECONDS);
    $totalCutoff = wp_date('Y-m-d', time() - D24_ANALYTICS_TOTAL_RETENTION_DAYS * DAY_IN_SECONDS);
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_analytics_session_table() . ' WHERE last_seen < %s', $sessionCutoff));
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_analytics_counts_table() . ' WHERE day < %s', $totalCutoff));
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_analytics_sales_table() . ' WHERE day < %s', $totalCutoff));
}
/** 0.26.9: hasła wyszukiwania ze starszego licznika v1 (zbiorczo od początku jego zbierania, bez podziału na dni; hasła z adresami e-mail i numerami są już odfiltrowane przy zapisie). */
function d24_analytics_search_terms(int $limit = 12): array {
    $v1 = get_option('drukulator_analytics_v1', array());
    if (!is_array($v1)) $v1 = array();
    $clean = function ($values) use ($limit) {
        $values = is_array($values) ? $values : array();
        arsort($values, SORT_NUMERIC);
        $out = array();
        foreach (array_slice($values, 0, $limit, true) as $term => $count) {
            $term = d24_analytics_clean_dimension((string) $term, 60);
            if ($term !== '') $out[$term] = max(0, (int) $count);
        }
        return $out;
    };
    return array(
        'since' => isset($v1['started_at']) ? substr((string) $v1['started_at'], 0, 10) : '',
        'terms' => $clean($v1['search_terms'] ?? array()),
        'misses' => $clean($v1['search_terms_no_results'] ?? array()),
    );
}
function d24_analytics_total_keys(): array {
    return array('sessions','stage_price','stage_quote','stage_cart','stage_checkout','stage_order',
        'orders_verified','orders_value_cents','search','search_miss','cart_items','cart_value_cents','order_error','stage_contact');
}
function d24_analytics_series_row(string $date): array {
    return array('day' => $date, 'sessions' => 0, 'prices' => 0, 'quotes' => 0,
        'carts' => 0, 'checkouts' => 0, 'orders' => 0, 'value_cents' => 0,
        'cart_items' => 0, 'cart_value_cents' => 0, 'order_errors' => 0);
}
/** 0.26.58: pusty widok „telefon / komputer” (kształt odpowiedzi jest stały, także bez danych). */
function d24_analytics_device_view_empty(): array {
    $perDevice = function ($value) {
        $out = array();
        foreach (D24_ANALYTICS_DEVICES as $device) $out[$device] = $value;
        return $out;
    };
    return array(
        'devices' => D24_ANALYTICS_DEVICES,
        'series' => array(),                                   // [{day, mobile, tablet, desktop}] — sesje dzień po dniu (od 0.26.9)
        'previous_sessions' => $perDevice(0),
        'hours' => $perDevice(array_fill(0, 24, 0)),           // od 0.26.58
        'pages' => $perDevice(array()),
        'price_products' => $perDevice(array()),
        'cart_products' => $perDevice(array()),
        'search' => $perDevice(array('total' => 0, 'miss' => 0)),
        'contact_clicks' => array('phone' => $perDevice(0) + array('unknown' => 0), 'email' => $perDevice(0) + array('unknown' => 0)),
        'since' => '',                                         // od kiedy są dane godzinowe/kategorii/kontaktu (pierwszy dzień z licznikiem)
    );
}
/** Aggregated dashboard for staff with analytics permission. */
function d24_analytics_dashboard(int $days = 7): array {
    $days = in_array($days, D24_ANALYTICS_PERIODS, true) ? $days : 7;
    $base = array('period_days' => $days, 'ready' => false, 'totals' => array(), 'series' => array(),
        'sources' => array(), 'pages' => array(), 'price_products' => array(), 'cart_products' => array(), 'ordered_products' => array(),
        'ordered_value_cents' => array(), 'devices' => array(), 'langs' => array(),
        'hours' => array_fill(0, 24, 0), 'weekday_hours' => array_fill(0, 7, array_fill(0, 24, 0)),
        'segments' => array('source' => array(), 'device' => array(), 'lang' => array()), 'segment_window_days' => 0, 'session_retention_days' => D24_ANALYTICS_SESSION_RETENTION_DAYS,
        'previous' => array('totals' => array(), 'series' => array(), 'hours' => array_fill(0, 24, 0), 'start' => '', 'end' => ''),
        'search' => array('since' => '', 'terms' => array(), 'misses' => array()),
        'order_errors' => array(),
        'device_view' => d24_analytics_device_view_empty(),
        'abandoned' => 0, 'abandoned_definition' => 'Sesje z koszykiem, bez potwierdzonego zapytania, nieaktywne przez minimum 24 godziny.',
        'data_start' => wp_date('Y-m-d'), 'data_end' => wp_date('Y-m-d'), 'generated_at' => wp_date('c'),
        'note' => 'Dane dostępne od wdrożenia 0.22.8v; nie są płatnościami ani sprzedażą zrealizowaną.');
    if (!d24_analytics_install()) return $base;
    global $wpdb;
    $today = new DateTimeImmutable('today', wp_timezone());
    $start = $today->modify('-' . ($days - 1) . ' days')->format('Y-m-d');
    $end = $today->format('Y-m-d');
    // 0.26.9: okres poprzedni o tej samej długości (do porównań „vs poprzednie 7 dni”); liczniki są trzymane 180 dni, więc 2 × 90 dni się mieści.
    $prevStart = $today->modify('-' . (2 * $days - 1) . ' days')->format('Y-m-d');
    $prevEnd = $today->modify('-' . $days . ' days')->format('Y-m-d');
    $table = d24_analytics_counts_table();
    $rows = $wpdb->get_results($wpdb->prepare(
        "SELECT day,metric,dimension,total FROM {$table} WHERE day >= %s AND day <= %s", $prevStart, $end
    ), ARRAY_A);
    $totals = array_fill_keys(d24_analytics_total_keys(), 0);
    $prevTotals = $totals;
    $series = array(); $prevSeries = array();
    for ($i = $days - 1; $i >= 0; $i--) {
        $date = $today->modify('-' . $i . ' days')->format('Y-m-d');
        $series[$date] = d24_analytics_series_row($date);
        $prevDate = $today->modify('-' . ($i + $days) . ' days')->format('Y-m-d');
        $prevSeries[$prevDate] = d24_analytics_series_row($prevDate);
    }
    $grouped = array('source'=>array(), 'page'=>array(), 'product_price'=>array(), 'product_cart'=>array(), 'product_order'=>array(),
        'product_order_value'=>array(), 'order_error'=>array(), 'device'=>array(), 'lang'=>array());
    $hours = array_fill(0, 24, 0); $prevHours = array_fill(0, 24, 0);
    $deviceView = d24_analytics_device_view_empty();
    $deviceDays = array();   // day => device => sesje
    foreach (array_keys($series) as $date) $deviceDays[$date] = array_fill_keys(D24_ANALYTICS_DEVICES, 0);
    $deviceSince = '';
    $weekdayHours = array_fill(0, 7, array_fill(0, 24, 0));
    $map = array('sessions'=>'sessions','stage_price'=>'prices','stage_quote'=>'quotes','stage_cart'=>'carts',
        'stage_checkout'=>'checkouts','orders_verified'=>'orders','orders_value_cents'=>'value_cents',
        'cart_items'=>'cart_items','cart_value_cents'=>'cart_value_cents','order_error'=>'order_errors');
    foreach ((array) $rows as $r) {
        $metric = (string) $r['metric'];
        $dimension = (string) $r['dimension'];
        $value = max(0, (int) $r['total']);
        $day = (string) $r['day'];
        $isCurrent = $day >= $start && $day <= $end;
        $isPrevious = $day >= $prevStart && $day <= $prevEnd;
        if (!$isCurrent && !$isPrevious) continue;
        if ($metric === 'hour') {
            $hour = (int) $dimension;
            if (preg_match('/^\d{1,2}$/', $dimension) && $hour >= 0 && $hour <= 23) {
                if ($isCurrent) {
                    $hours[$hour] += $value;
                    $weekday = (int) (new DateTimeImmutable($day))->format('N') - 1;   // 0 = poniedziałek … 6 = niedziela
                    $weekdayHours[$weekday][$hour] += $value;
                } else {
                    $prevHours[$hour] += $value;
                }
            }
            continue;
        }
        // 0.26.58: liczniki wg urządzenia (dimension = „urządzenie|wartość”); liczymy je tylko dla bieżącego okresu.
        if ($isCurrent && (substr($metric, 0, 4) === 'dev_' || $metric === 'contact_click')) {
            $parts = explode('|', $dimension, 2);
            $dev = $parts[0];
            $rest = $parts[1] ?? '';
            if ($metric === 'contact_click') {
                // dimension = „rodzaj|urządzenie”
                $kind = $parts[0]; $dev = $rest;
                if (isset($deviceView['contact_clicks'][$kind]) && isset($deviceView['contact_clicks'][$kind][$dev])) $deviceView['contact_clicks'][$kind][$dev] += $value;
            } elseif (in_array($dev, D24_ANALYTICS_DEVICES, true)) {
                if ($metric === 'dev_hour' && preg_match('/^\d{1,2}$/', $rest) && (int) $rest <= 23) $deviceView['hours'][$dev][(int) $rest] += $value;
                elseif ($metric === 'dev_page') $deviceView['pages'][$dev][$rest] = ($deviceView['pages'][$dev][$rest] ?? 0) + $value;
                elseif ($metric === 'dev_price') $deviceView['price_products'][$dev][$rest] = ($deviceView['price_products'][$dev][$rest] ?? 0) + $value;
                elseif ($metric === 'dev_cart') $deviceView['cart_products'][$dev][$rest] = ($deviceView['cart_products'][$dev][$rest] ?? 0) + $value;
                elseif ($metric === 'dev_search') $deviceView['search'][$dev]['total'] += $value;
                elseif ($metric === 'dev_search_miss') $deviceView['search'][$dev]['miss'] += $value;
            }
            if ($value > 0 && ($deviceSince === '' || $day < $deviceSince)) $deviceSince = $day;
            continue;
        }
        if ($metric === 'device' && in_array($dimension, D24_ANALYTICS_DEVICES, true)) {
            if ($isCurrent && isset($deviceDays[$day])) $deviceDays[$day][$dimension] += $value;
            if ($isPrevious) $deviceView['previous_sessions'][$dimension] += $value;
        }
        if ($isPrevious) {
            if (array_key_exists($metric, $prevTotals)) $prevTotals[$metric] += $value;
            if (isset($map[$metric], $prevSeries[$day])) $prevSeries[$day][$map[$metric]] += $value;
            continue;
        }
        if (array_key_exists($metric, $totals)) $totals[$metric] += $value;
        if (isset($grouped[$metric])) $grouped[$metric][$dimension] = ($grouped[$metric][$dimension] ?? 0) + $value;
        if (isset($series[$day], $map[$metric])) $series[$day][$map[$metric]] += $value;
    }
    // 0.25.5: kategorie produktów to stały, krótki zestaw — do eksportu potrzebna jest pełna lista, nie tylko 12 pierwszych.
    foreach ($grouped as &$values) { arsort($values, SORT_NUMERIC); $values = array_slice($values, 0, 40, true); }
    unset($values);
    // Abandonment is calculated over sessions, not by subtracting unrelated counters.
    // Excludes sessions active in the last 24 hours, and sessions with a server-verified order.
    $sessionTable = d24_analytics_session_table();
    $utcZone = new DateTimeZone('UTC');
    $fromUtc = $today->modify('-' . ($days - 1) . ' days')->setTimezone($utcZone)->format('Y-m-d H:i:s');
    $toUtc = $today->modify('+1 day')->setTimezone($utcZone)->format('Y-m-d H:i:s');
    $abandoned = (int) $wpdb->get_var($wpdb->prepare(
        "SELECT COUNT(*) FROM {$sessionTable} WHERE cart_seen=1 AND order_seen=0 AND started_at >= %s AND started_at < %s AND last_seen < %s",
        $fromUtc, $toUtc, gmdate('Y-m-d H:i:s', time() - DAY_IN_SECONDS)
    ));
    // 0.26.9: lejek sesji w podziale na źródło, urządzenie i język. Sesje są trzymane D24_ANALYTICS_SESSION_RETENTION_DAYS dni (od 0.26.52 równo z najdłuższym okresem raportu); gdyby okres był dłuższy, okno się skraca.
    $segmentWindow = min($days, D24_ANALYTICS_SESSION_RETENTION_DAYS);
    $segFromUtc = $today->modify('-' . ($segmentWindow - 1) . ' days')->setTimezone($utcZone)->format('Y-m-d H:i:s');
    $segments = array('source' => array(), 'device' => array(), 'lang' => array());
    foreach (array('source', 'device', 'lang') as $column) {   // nazwy kolumn z twardej listy
        $segRows = $wpdb->get_results($wpdb->prepare(
            "SELECT {$column} AS segment, COUNT(*) AS sessions, SUM(price_seen) AS price, SUM(quote_seen) AS quote, SUM(cart_seen) AS cart, SUM(checkout_seen) AS checkout, SUM(order_seen) AS orders, SUM(contact_seen) AS contact FROM {$sessionTable} WHERE started_at >= %s AND started_at < %s GROUP BY {$column}",
            $segFromUtc, $toUtc
        ), ARRAY_A);
        foreach ((array) $segRows as $row) {
            $key = (string) $row['segment'];
            $segments[$column][$key === '' ? 'unknown' : $key] = array(
                'sessions' => (int) $row['sessions'], 'price' => (int) $row['price'], 'quote' => (int) $row['quote'],
                'cart' => (int) $row['cart'], 'checkout' => (int) $row['checkout'], 'orders' => (int) $row['orders'],
                'contact' => (int) $row['contact'],
            );
        }
    }
    // 0.26.58: widok „telefon / komputer” — serie dzień po dniu, najczęstsze kategorie (po 12) i data pierwszych danych godzinowych/kategorii.
    foreach ($deviceDays as $date => $counts) $deviceView['series'][] = array_merge(array('day' => $date), $counts);
    foreach (array('pages', 'price_products', 'cart_products') as $key) {
        foreach (D24_ANALYTICS_DEVICES as $dev) {
            arsort($deviceView[$key][$dev], SORT_NUMERIC);
            $deviceView[$key][$dev] = array_slice($deviceView[$key][$dev], 0, 12, true);
        }
    }
    $deviceView['since'] = $deviceSince;
    return array_merge($base, array('ready'=>true,'totals'=>$totals,'series'=>array_values($series),
        'sources'=>$grouped['source'], 'pages'=>$grouped['page'],
        'price_products'=>$grouped['product_price'], 'order_errors'=>$grouped['order_error'],
        'cart_products'=>$grouped['product_cart'], 'ordered_products'=>$grouped['product_order'],
        'ordered_value_cents'=>$grouped['product_order_value'], 'devices'=>$grouped['device'], 'langs'=>$grouped['lang'],
        'hours'=>$hours, 'weekday_hours'=>$weekdayHours, 'segments'=>$segments, 'segment_window_days'=>$segmentWindow, 'session_retention_days'=>D24_ANALYTICS_SESSION_RETENTION_DAYS,
        'previous'=>array('totals'=>$prevTotals, 'series'=>array_values($prevSeries), 'hours'=>$prevHours, 'start'=>$prevStart, 'end'=>$prevEnd),
        'search'=>d24_analytics_search_terms(),
        'device_view'=>$deviceView,
        'abandoned'=>$abandoned, 'data_start'=>$start,'data_end'=>$end, 'generated_at'=>wp_date('c')));
}
