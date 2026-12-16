<?php
/**
 * Druk24 Produkcja — logika aplikacji produkcyjnej.
 *
 * Zlecenia to te same wiersze, których używa panel pracowniczy i strona statusu klienta
 * (tabela drukulator_orders). Aplikacja dokłada obok własne tabele: etap i kolejność na tablicy,
 * termin z godziną, pliki oraz dziennik zmian z cofaniem.
 */

declare(strict_types=1);

if (!defined('ABSPATH')) {
    exit;
}

require_once dirname(__DIR__) . '/order-status-lib.php';
require_once dirname(__DIR__) . '/production-lib.php';
require_once __DIR__ . '/thumb-lib.php';

const D24_JOBS_DB_VERSION = '1.3';
const D24_JOBS_DEFAULT_TIME = '17:00:00';          // termin z panelu bez godziny
const D24_JOBS_FILE_KEEP_DAYS = 30;                // po wydaniu / anulowaniu
const D24_JOBS_MAX_FILE_BYTES = 524288000;         // 500 MB na plik dodawany przez zespół
const D24_JOBS_MAX_CHUNK = 8388608;
const D24_JOBS_STALE_READY_DAYS = 3;               // starsze „gotowe” sprzed aplikacji idą do archiwum
const D24_JOBS_EXTENSIONS = array('pdf', 'jpg', 'jpeg', 'png', 'webp', 'tif', 'tiff', 'svg', 'ai', 'eps', 'psd', 'cdr', 'zip', 'indd', 'idml', 'docx', 'doc', 'xlsx', 'pptx', 'txt', 'csv', 'rar', '7z', 'heic');

function d24_jobs_stages(): array
{
    return array('new' => 'Do wzięcia', 'prep' => 'Przygotowanie', 'print' => 'Druk', 'finish' => 'Wykończenie', 'ready' => 'Gotowe', 'done' => 'Wydane', 'cancelled' => 'Anulowane');
}

function d24_jobs_holds(): array
{
    return array('', 'Czeka na pliki', 'Czeka na akceptację klienta', 'Czeka na materiał', 'Maszyna stoi');
}

function d24_jobs_pickups(): array
{
    return array('Odbiór osobisty', 'Dostawa na terenie Szczecina', 'Wysyłka kurierska (do ustalenia)');
}

function d24_jobs_table(string $name): string
{
    global $wpdb;
    return $wpdb->prefix . 'drukulator_job' . $name; // jobs, job_files, job_log
}

function d24_jobs_install(): bool
{
    if ((string) get_option('d24_jobs_db_version', '') === D24_JOBS_DB_VERSION) {
        return true;
    }
    if (!drukulator_orders_install() || !d24_production_install()) {
        return false;
    }
    global $wpdb;
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    $charset = $wpdb->get_charset_collate();
    $jobs = d24_jobs_table('s');
    $files = d24_jobs_table('_files');
    $log = d24_jobs_table('_log');

    dbDelta("CREATE TABLE {$jobs} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        order_id varchar(64) NOT NULL,
        stage varchar(16) NOT NULL DEFAULT 'new',
        pos double NOT NULL DEFAULT 0,
        due_at datetime NULL DEFAULT NULL,
        first_due_at datetime NULL DEFAULT NULL,
        hold varchar(60) NOT NULL DEFAULT '',
        source varchar(40) NOT NULL DEFAULT 'Drukulator',
        file_path varchar(500) NOT NULL DEFAULT '',
        cover varchar(16) NOT NULL DEFAULT '',
        folder_id bigint(20) unsigned NOT NULL DEFAULT 0,
        released_at datetime NULL DEFAULT NULL,
        updated_at datetime NOT NULL,
        PRIMARY KEY  (id),
        UNIQUE KEY order_id (order_id),
        KEY stage (stage),
        KEY folder_id (folder_id)
    ) {$charset};");

    dbDelta("CREATE TABLE {$files} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        order_id varchar(64) NOT NULL,
        original_name varchar(255) NOT NULL,
        storage_name varchar(80) NOT NULL,
        size bigint(20) unsigned NOT NULL DEFAULT 0,
        source varchar(16) NOT NULL DEFAULT 'zespol',
        added_by varchar(190) NOT NULL DEFAULT '',
        created_at datetime NOT NULL,
        removed_at datetime NULL DEFAULT NULL,
        PRIMARY KEY  (id),
        KEY order_id (order_id)
    ) {$charset};");

    dbDelta("CREATE TABLE {$log} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        order_id varchar(64) NOT NULL,
        actor_key varchar(100) NOT NULL DEFAULT '',
        actor_name varchar(190) NOT NULL DEFAULT '',
        message varchar(500) NOT NULL,
        undo_values longtext NOT NULL,
        after_values longtext NOT NULL,
        undone tinyint(1) NOT NULL DEFAULT 0,
        created_at datetime NOT NULL,
        PRIMARY KEY  (id),
        KEY order_id (order_id)
    ) {$charset};");

    $numbers = d24_jobs_table('_numbers');
    dbDelta("CREATE TABLE {$numbers} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        order_id varchar(64) NOT NULL,
        period date NOT NULL,
        seq int(10) unsigned NOT NULL,
        manual tinyint(1) NOT NULL DEFAULT 0,
        PRIMARY KEY  (id),
        UNIQUE KEY order_id (order_id),
        UNIQUE KEY period_seq (period, seq)
    ) {$charset};");

    // Teczki (0.26.51): zlecenia połączone w grupę. Zlecenie zna swoją teczkę przez jobs.folder_id (0 = bez teczki).
    $folders = d24_jobs_table('_folders');
    dbDelta("CREATE TABLE {$folders} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        name varchar(80) NOT NULL,
        created_by varchar(190) NOT NULL DEFAULT '',
        created_at datetime NOT NULL,
        PRIMARY KEY  (id)
    ) {$charset};");

    foreach (array($jobs, $files, $log, $numbers, $folders) as $table) {
        if ($wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $table)) !== $table) {
            return false;
        }
    }
    update_option('d24_jobs_db_version', D24_JOBS_DB_VERSION, false);
    return true;
}

/* ---------- czas ---------- */

function d24_jobs_now(): string
{
    return (string) current_time('mysql');
}

function d24_jobs_ms(string $local): ?int
{
    if ($local === '' || strpos($local, '0000') === 0) {
        return null;
    }
    $date = DateTimeImmutable::createFromFormat('!Y-m-d H:i:s', $local, wp_timezone());
    return $date ? $date->getTimestamp() * 1000 : null;
}

function d24_jobs_local(int $ms): string
{
    return (new DateTimeImmutable('@' . intdiv($ms, 1000)))->setTimezone(wp_timezone())->format('Y-m-d H:i:s');
}

function d24_jobs_days_ago(int $days): string
{
    $now = DateTimeImmutable::createFromFormat('!Y-m-d H:i:s', d24_jobs_now(), wp_timezone());
    return $now->modify('-' . $days . ' days')->format('Y-m-d H:i:s');
}

/* ---------- numer zlecenia jak na kartce: rok.miesiąc_kolejny, np. 26.12_010 ---------- */

function d24_jobs_number_label(string $period, int $seq): string
{
    return substr($period, 2, 2) . '.' . substr($period, 5, 2) . '_' . str_pad((string) $seq, 3, '0', STR_PAD_LEFT);
}

/** „26.12_10” (także ze spacjami, jak na kartce) → ['2026-12-01', 10]. */
function d24_jobs_parse_number(string $text): ?array
{
    $text = (string) preg_replace('/\s+/u', '', $text);
    if (!preg_match('/^(\d{2})\.(\d{1,2})_(\d{1,4})$/', $text, $m) || (int) $m[2] < 1 || (int) $m[2] > 12 || (int) $m[3] < 1) {
        return null;
    }
    return array(sprintf('20%02d-%02d-01', (int) $m[1], (int) $m[2]), (int) $m[3]);
}

function d24_jobs_numbers(array $ids): array
{
    $out = array();
    foreach (d24_jobs_by_order(d24_jobs_table('_numbers'), $ids) as $row) {
        $out[(string) $row['order_id']] = d24_jobs_number_label((string) $row['period'], (int) $row['seq']);
    }
    return $out;
}

/** Kto ma dany numer: ['order_id' => ..., 'manual' => 0|1] albo null. */
function d24_jobs_number_owner(string $period, int $seq): ?array
{
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT order_id, manual FROM ' . d24_jobs_table('_numbers') . ' WHERE period = %s AND seq = %d', $period, $seq), ARRAY_A);
    return is_array($row) ? $row : null;
}

/** Od którego numeru system liczy sam — np. 500, gdy niższe są już wydrukowane na kartkach. */
function d24_jobs_number_start(): int
{
    return max(1, min(9000, (int) get_option('d24_jobs_number_start', 1)));
}

/** Następny numer w bieżącym miesiącu: największy dotąd + 1, nie mniej niż „numery z systemu od”. */
function d24_jobs_next_number(): array
{
    global $wpdb;
    d24_jobs_number_all();
    $period = substr(d24_jobs_now(), 0, 7) . '-01';
    $seq = max(d24_jobs_number_start(), 1 + (int) $wpdb->get_var($wpdb->prepare('SELECT MAX(seq) FROM ' . d24_jobs_table('_numbers') . ' WHERE period = %s', $period)));
    $number = d24_jobs_number_label($period, $seq);
    return array('number' => $number, 'prefix' => substr($number, 0, 6), 'suffix' => substr($number, 6));
}

/** Zapis, który przy zajętym numerze zwraca false zamiast wypisywać błąd bazy. */
function d24_jobs_number_insert(string $order_id, string $period, int $seq, bool $manual): bool
{
    global $wpdb;
    $previous = method_exists($wpdb, 'suppress_errors') ? $wpdb->suppress_errors(true) : null;
    try {
        $ok = $wpdb->insert(d24_jobs_table('_numbers'), array('order_id' => $order_id, 'period' => $period, 'seq' => $seq, 'manual' => $manual ? 1 : 0), array('%s', '%s', '%d', '%d')) !== false;
    } catch (Throwable $taken) {
        $ok = false;
    }
    if ($previous !== null) {
        $wpdb->suppress_errors($previous);
    }
    return $ok;
}

/** Następny wolny numer w miesiącu dla zlecenia, które numeru jeszcze nie ma. */
function d24_jobs_number_auto(string $order_id, string $period): void
{
    global $wpdb;
    $table = d24_jobs_table('_numbers');
    for ($try = 0; $try < 5; $try++) {
        $seq = max(d24_jobs_number_start(), 1 + (int) $wpdb->get_var($wpdb->prepare("SELECT MAX(seq) FROM {$table} WHERE period = %s", $period)));
        if (d24_jobs_number_insert($order_id, $period, $seq, false) || $wpdb->get_var($wpdb->prepare("SELECT id FROM {$table} WHERE order_id = %s", $order_id))) {
            return;
        }
    }
}

/** Numer wpisany przez człowieka. False, gdy ma go już inne zlecenie. */
function d24_jobs_set_number(string $order_id, string $label): bool
{
    global $wpdb;
    $parsed = d24_jobs_parse_number($label);
    if (!$parsed) {
        return false;
    }
    [$period, $seq] = $parsed;
    $owner = d24_jobs_number_owner($period, $seq);
    if ($owner && $owner['order_id'] !== $order_id) {
        return false;
    }
    $table = d24_jobs_table('_numbers');
    $old = $wpdb->get_row($wpdb->prepare("SELECT * FROM {$table} WHERE order_id = %s", $order_id), ARRAY_A);
    $wpdb->delete($table, array('order_id' => $order_id), array('%s'));
    if (d24_jobs_number_insert($order_id, $period, $seq, true)) {
        return true;
    }
    if ($old) {
        d24_jobs_number_insert($order_id, (string) $old['period'], (int) $old['seq'], !empty($old['manual']));
    }
    return false;
}

/**
 * Numer wydrukowany na kartce ma pierwszeństwo przed nadanym przez system:
 * zlecenie, które dostało go automatycznie, przechodzi na następny wolny.
 */
function d24_jobs_number_claim(string $order_id, string $period, int $seq, array $user): void
{
    global $wpdb;
    $owner = d24_jobs_number_owner($period, $seq);
    $moved = $owner && !(int) $owner['manual'] && $owner['order_id'] !== $order_id ? (string) $owner['order_id'] : '';
    if ($moved !== '') {
        $wpdb->delete(d24_jobs_table('_numbers'), array('order_id' => $moved), array('%s'));
    }
    d24_jobs_number_insert($order_id, $period, $seq, true);
    if ($moved !== '') {
        d24_jobs_number_auto($moved, $period);
        $new = d24_jobs_numbers(array($moved))[$moved] ?? '';
        // Wpis „od systemu”, żeby nie zrobił z dodającego kartkę autora cudzego zlecenia.
        d24_jobs_log($moved, array('id' => 0, 'username' => 'system', 'display_name' => 'System'), 'Numer ' . d24_jobs_number_label($period, $seq) . ' jest na kartce (' . ($user['display_name'] ?? '') . '), to zlecenie ma teraz ' . $new);
    }
}

/** Nadaje numery wszystkim zleceniom bez numeru, w kolejności przyjścia. Miesiąc w numerze = miesiąc przyjęcia. */
function d24_jobs_number_all(): void
{
    global $wpdb;
    $orders = drukulator_orders_table_name();
    $numbers = d24_jobs_table('_numbers');
    // Porcjami: przy pierwszym uruchomieniu w bazie może być dużo starszych zleceń.
    for ($batch = 0; $batch < 10; $batch++) {
        $rows = (array) $wpdb->get_results("SELECT o.order_id, o.created_at FROM {$orders} o LEFT JOIN {$numbers} n ON n.order_id = o.order_id WHERE n.id IS NULL ORDER BY o.created_at ASC, o.id ASC LIMIT 1000", ARRAY_A);
        foreach ($rows as $row) {
            d24_jobs_number_auto((string) $row['order_id'], substr((string) $row['created_at'], 0, 7) . '-01');
        }
        if (count($rows) < 1000) {
            break;
        }
    }
}

/* ---------- uprawnienia ---------- */

function d24_jobs_perms(array $user): array
{
    $admin = !empty($user['is_admin']);
    $list = (array) ($user['permissions'] ?? array());
    $has = static fn(string $p): bool => $admin || in_array($p, $list, true);
    $all = $has('orders_production');
    return array(
        'view' => $has('orders_view'),
        'all' => $all,                                   // zmienia każde zlecenie
        'assign' => $all || $has('orders_assign'),
        'act' => $all || $has('orders_status') || $has('orders_rename') || $has('orders_notes') || $has('orders_assign'),
        'admin' => $admin,
    );
}

function d24_jobs_actor_key(array $user): string
{
    return (int) ($user['id'] ?? 0) . ':' . (string) ($user['username'] ?? '');
}

function d24_jobs_is_mine(array $order, array $user): bool
{
    if (($order['assigned_staff_id'] ?? null) === null || (int) $order['assigned_staff_id'] !== (int) ($user['id'] ?? 0)) {
        return false;
    }
    // Administratorzy WordPressa mają id 0 — rozróżniamy ich po nazwie.
    return (int) $user['id'] !== 0 || (string) $order['assigned_name'] === (string) $user['display_name'];
}

function d24_jobs_unassigned(array $order): bool
{
    return ($order['assigned_staff_id'] ?? null) === null;
}

/** Osoba wykonująca ma pełną kontrolę nad swoim zleceniem, niezależnie od terminu i etapu. */
function d24_jobs_can_edit(array $order, array $user): bool
{
    $perms = d24_jobs_perms($user);
    return $perms['view'] && ($perms['all'] || d24_jobs_is_mine($order, $user));
}

function d24_jobs_can_take(array $order, array $user): bool
{
    $perms = d24_jobs_perms($user);
    if (!$perms['view'] || d24_jobs_is_mine($order, $user)) {
        return false;
    }
    return d24_jobs_unassigned($order) ? $perms['act'] : $perms['assign'];
}

/* ---------- odczyt ---------- */

function d24_jobs_row(string $order_id): ?array
{
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT * FROM ' . d24_jobs_table('s') . ' WHERE order_id = %s LIMIT 1', $order_id), ARRAY_A);
    return is_array($row) ? $row : null;
}

/** Etap na tablicy wynika ze statusu (może go zmienić stary panel) i z etapu zapisanego w aplikacji. */
function d24_jobs_stage(array $order, ?array $job): string
{
    $status = (string) ($order['status'] ?? 'received');
    $stage = $job ? (string) $job['stage'] : '';
    if ($status === 'cancelled') {
        return 'cancelled';
    }
    if ($status === 'ready') {
        if ($stage === 'done' || $stage === 'ready') {
            return $stage;
        }
        if (!$job && (string) $order['updated_at'] < d24_jobs_days_ago(D24_JOBS_STALE_READY_DAYS)) {
            return 'done';
        }
        return 'ready';
    }
    if ($status === 'production') {
        return in_array($stage, array('prep', 'print', 'finish'), true) ? $stage : 'prep';
    }
    return 'new';
}

function d24_jobs_due(array $order, ?array $job): string
{
    $date = (string) ($order['due_date'] ?? '');
    if ($date === '' || $date === '0000-00-00') {
        return '';
    }
    if ($job && !empty($job['due_at']) && substr((string) $job['due_at'], 0, 10) === $date) {
        return (string) $job['due_at'];
    }
    return $date . ' ' . d24_jobs_fit_time($date, D24_JOBS_DEFAULT_TIME);
}

/* ---------- termin wykonania ustawiany automatycznie (tylko tablica produkcji; klient go nie widzi) ---------- */

/** Ustawienia: włączone, dni na cyfrę, dni na offset oraz od kiedy (starych zleceń nie ruszamy). */
function d24_jobs_auto_due_settings(): array
{
    $saved = get_option('d24_jobs_auto_due', array());
    $saved = is_array($saved) ? $saved : array();
    $since = (string) get_option('d24_jobs_auto_due_since', '');
    if ($since === '') {
        $since = d24_jobs_now();
        update_option('d24_jobs_auto_due_since', $since, false);
    }
    return array(
        'on' => !array_key_exists('on', $saved) || !empty($saved['on']),
        'digital' => max(1, min(60, (int) ($saved['digital'] ?? 1))),
        'offset' => max(1, min(60, (int) ($saved['offset'] ?? 7))),
        'since' => $since,
    );
}

function d24_jobs_save_auto_due($on, $digital, $offset): array
{
    foreach (array($digital, $offset) as $days) {
        if (!is_scalar($days) || !preg_match('/^\d{1,2}$/', trim((string) $days)) || (int) $days < 1 || (int) $days > 60) {
            return d24_jobs_fail('Dni wpisz liczbą od 1 do 60.');
        }
    }
    update_option('d24_jobs_auto_due', array('on' => !empty($on), 'digital' => (int) $digital, 'offset' => (int) $offset), false);
    return d24_jobs_ok(!empty($on) ? 'Termin ustawi się sam: cyfra ' . (int) $digital . ' dn., offset ' . (int) $offset . ' dn.' : 'Termin nie będzie ustawiany automatycznie.');
}

/* ---------- godziny otwarcia drukarni: terminy ustawiane przez system nie wypadają w dni wolne ani po zamknięciu ---------- */

const D24_JOBS_WEEKDAYS = array('poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota', 'niedziela');
const D24_JOBS_MAX_CLOSED_DATES = 200;

/** Jak na stronie druk24.szczecin.pl: poniedziałek–piątek 8:00–18:00. */
function d24_jobs_hours_defaults(): array
{
    $week = array();
    for ($day = 0; $day < 7; $day++) {
        $week[] = array('open' => $day < 5, 'from' => '08:00', 'to' => '18:00');
    }
    return array('week' => $week, 'closed' => array());
}

/** Czyści godziny otwarcia (tydzień od poniedziałku + daty wolne). Zwraca tablicę albo komunikat, co jest nie tak. */
function d24_jobs_clean_hours($week, $closed)
{
    if (!is_array($week) || count($week) !== 7) {
        return 'Brakuje któregoś dnia tygodnia.';
    }
    $time = '/^([01]\d|2[0-3]):[0-5]\d$/';
    $clean = array();
    $any_open = false;
    foreach (array_values($week) as $index => $day) {
        $name = D24_JOBS_WEEKDAYS[$index];
        if (!is_array($day)) {
            return 'Nieprawidłowe dane dla dnia: ' . $name . '.';
        }
        $open = !empty($day['open']);
        $from = is_string($day['from'] ?? null) ? trim($day['from']) : '';
        $to = is_string($day['to'] ?? null) ? trim($day['to']) : '';
        if (!preg_match($time, $from) || !preg_match($time, $to)) {
            if ($open) {
                return ucfirst($name) . ': wpisz godziny otwarcia i zamknięcia (np. 08:00 i 18:00).';
            }
            $from = '08:00';   // dzień zamknięty: godziny nie mają znaczenia, zostają domyślne
            $to = '18:00';
        }
        if ($open && $from >= $to) {
            return ucfirst($name) . ': zamknięcie musi być po otwarciu.';
        }
        $any_open = $any_open || $open;
        $clean[] = array('open' => $open, 'from' => $from, 'to' => $to);
    }
    if (!$any_open) {
        return 'Przynajmniej jeden dzień tygodnia musi być otwarty.';
    }
    if ($closed === null || $closed === '') {
        $closed = array();
    }
    if (!is_array($closed) || count($closed) > D24_JOBS_MAX_CLOSED_DATES) {
        return 'Dni wolnych może być najwyżej ' . D24_JOBS_MAX_CLOSED_DATES . '.';
    }
    $dates = array();
    foreach ($closed as $date) {
        $date = is_string($date) ? trim($date) : '';
        $parsed = preg_match('/^\d{4}-\d{2}-\d{2}$/', $date) ? DateTimeImmutable::createFromFormat('!Y-m-d', $date) : false;
        if (!$parsed || $parsed->format('Y-m-d') !== $date || (int) substr($date, 0, 4) < 2000 || (int) substr($date, 0, 4) > 2100) {
            return 'Nieprawidłowa data dnia wolnego.';
        }
        $dates[$date] = true;
    }
    $dates = array_keys($dates);
    sort($dates);
    return array('week' => $clean, 'closed' => $dates);
}

function d24_jobs_hours(): array
{
    $saved = get_option('d24_jobs_hours', null);
    if (is_array($saved)) {
        $clean = d24_jobs_clean_hours($saved['week'] ?? null, $saved['closed'] ?? array());
        if (is_array($clean)) {
            return $clean;
        }
    }
    return d24_jobs_hours_defaults();
}

function d24_jobs_save_hours($week, $closed): array
{
    $clean = d24_jobs_clean_hours($week, $closed);
    if (!is_array($clean)) {
        return d24_jobs_fail($clean);
    }
    update_option('d24_jobs_hours', $clean, false);
    $open = array();
    foreach ($clean['week'] as $index => $day) {
        if ($day['open']) {
            $open[] = substr(D24_JOBS_WEEKDAYS[$index], 0, 3) . '. ' . $day['from'] . '–' . $day['to'];
        }
    }
    return d24_jobs_ok('Godziny otwarcia zapisane: ' . implode(', ', $open) . ($clean['closed'] ? '; dni wolne: ' . count($clean['closed']) : '') . '.');
}

/** Godziny otwarcia w dniu (Y-m-d) jako array('08:00', '18:00') albo null, gdy zamknięte. */
function d24_jobs_open_window(string $date, ?array $hours = null): ?array
{
    $hours = $hours ?? d24_jobs_hours();
    if (in_array($date, $hours['closed'], true)) {
        return null;
    }
    try {
        $number = (int) (new DateTimeImmutable($date))->format('N');   // 1 = poniedziałek … 7 = niedziela
    } catch (Exception $error) {
        return null;
    }
    $day = $hours['week'][$number - 1] ?? null;
    return $day && $day['open'] ? array($day['from'], $day['to']) : null;
}

/** Data po N dniach otwartych od podanej (jak WORKDAY w Excelu): piątek + 1 = poniedziałek. Null, gdy nic nie jest otwarte. */
function d24_jobs_open_days_after(string $date, int $days, ?array $hours = null): ?string
{
    $hours = $hours ?? d24_jobs_hours();
    try {
        $cursor = new DateTimeImmutable($date);
    } catch (Exception $error) {
        return null;
    }
    $left = max(0, $days);
    for ($step = 0; $step < 900 && $left > 0; $step++) {
        $cursor = $cursor->modify('+1 day');
        if (d24_jobs_open_window($cursor->format('Y-m-d'), $hours)) {
            $left--;
        }
    }
    return $left === 0 ? $cursor->format('Y-m-d') : null;
}

/** Godzina (HH:MM:SS) w dniu otwartym mieści się w godzinach pracy; w dniu zamkniętym zostaje taka, jaka była. */
function d24_jobs_fit_time(string $date, string $time, ?array $hours = null): string
{
    $window = d24_jobs_open_window($date, $hours);
    if (!$window) {
        return $time;
    }
    $hm = substr($time, 0, 5);
    $fit = $hm < $window[0] ? $window[0] : ($hm > $window[1] ? $window[1] : $hm);
    return $fit === $hm ? $time : $fit . ':00';
}

/** „offset” tylko dla druku offsetowego. „Papier offsetowy 80 g” to papier, a nie sposób druku. */
function d24_jobs_print_kind($items): string
{
    foreach (d24_jobs_items($items) as $item) {
        $text = (string) $item['title'] . ' ' . (string) $item['description'];
        foreach ((array) $item['details'] as $detail) {
            $text .= ' ' . $detail[0] . ' ' . $detail[1];
        }
        if (preg_match('/(?<![\p{L}\p{N}])(?<!papier )(?<!papieru )(?<!papierze )(?<!papierem )offsetow\p{L}*/iu', $text)) {
            return 'offset';
        }
    }
    return 'digital';
}

/**
 * Termin wykonania dla zamówienia bez terminu: data przyjęcia + dni otwarte (cyfra albo offset) o domyślnej godzinie
 * (17:00, a gdy drukarnia zamyka wcześniej, to o zamknięciu).
 * Tylko dla zamówień z chwili po włączeniu funkcji i tylko otwartych. Zwraca null, gdy nic nie ustawiać.
 */
function d24_jobs_auto_due(array $order): ?array
{
    $settings = d24_jobs_auto_due_settings();
    $created = (string) ($order['created_at'] ?? '');
    $date = (string) ($order['due_date'] ?? '');
    if (!$settings['on'] || ($date !== '' && $date !== '0000-00-00') || $created === '' || $created < $settings['since']
        || in_array((string) ($order['status'] ?? ''), array('ready', 'cancelled'), true) || !d24_jobs_items($order['items'] ?? array())) {
        return null;
    }
    $kind = d24_jobs_print_kind($order['items'] ?? array());
    $days = (int) $settings[$kind];
    $hours = d24_jobs_hours();
    $date = d24_jobs_open_days_after(substr($created, 0, 10), $days, $hours);
    if ($date === null) {   // nie ma żadnego dnia otwartego: wtedy zwykłe dni kalendarzowe
        try {
            $date = (new DateTimeImmutable(substr($created, 0, 10)))->modify('+' . $days . ' days')->format('Y-m-d');
        } catch (Exception $error) {
            return null;
        }
    }
    return array('due' => $date . ' ' . d24_jobs_fit_time($date, D24_JOBS_DEFAULT_TIME, $hours), 'kind' => $kind, 'days' => $days);
}

function d24_jobs_default_pos(array $order): float
{
    $ms = d24_jobs_ms((string) ($order['created_at'] ?? ''));
    return $ms === null ? 0.0 : (float) intdiv($ms, 1000);
}

function d24_jobs_items($raw): array
{
    $items = is_array($raw) ? $raw : (json_decode((string) $raw, true) ?: array());
    $out = array();
    foreach ($items as $item) {
        if (!is_array($item)) {
            continue;
        }
        $details = array();
        foreach ((array) ($item['details'] ?? array()) as $detail) {
            if (is_array($detail) && count($detail) >= 2) {
                $details[] = array((string) $detail[0], (string) $detail[1]);
            }
        }
        $out[] = array(
            'title' => (string) ($item['title'] ?? 'Produkt'),
            'description' => (string) ($item['description'] ?? ''),
            'price' => (float) ($item['price'] ?? 0),
            'details' => $details,
        );
    }
    return $out;
}

/** Wszystkie pola, które aplikacja może zmieniać — w jednej, porównywalnej postaci (też do cofania). */
function d24_jobs_values(array $order, ?array $job, ?string $number = null): array
{
    if ($number === null) {
        $number = d24_jobs_numbers(array((string) $order['order_id']))[(string) $order['order_id']] ?? '';
    }
    return array(
        'number' => $number,
        'stage' => d24_jobs_stage($order, $job),
        'status' => (string) $order['status'],
        'pos' => $job ? (float) $job['pos'] : d24_jobs_default_pos($order),
        'due' => d24_jobs_due($order, $job),
        'priority' => (string) ($order['priority'] ?? 'normal'),
        'hold' => $job && (string) $job['hold'] !== '' ? (string) $job['hold'] : ((string) $order['status'] === 'awaiting_files' ? 'Czeka na pliki' : ''),
        'assignee_id' => ($order['assigned_staff_id'] ?? null) === null ? null : (int) $order['assigned_staff_id'],
        'assignee_name' => (string) ($order['assigned_name'] ?? ''),
        'title' => (string) ($order['order_name'] ?? ''),
        'customer_name' => (string) ($order['customer_name'] ?? ''),
        'customer_email' => (string) ($order['customer_email'] ?? ''),
        'customer_phone' => (string) ($order['customer_phone'] ?? ''),
        'pickup' => (string) ($order['pickup'] ?? ''),
        'items' => d24_jobs_items($order['items'] ?? array()),
        'total' => (float) ($order['total'] ?? 0),
        'internal_note' => (string) ($order['internal_note'] ?? ''),
        'file_path' => $job ? (string) $job['file_path'] : '',
        'cover' => $job ? d24_jobs_cover_mode((string) ($job['cover'] ?? '')) : '',
        'folder' => $job ? (int) ($job['folder_id'] ?? 0) : 0,
    );
}

function d24_jobs_public(array $order, ?array $job, array $user, int $file_count = 0, ?string $number = null): array
{
    $values = d24_jobs_values($order, $job, $number);
    $first = $job ? (string) ($job['first_due_at'] ?? '') : $values['due'];
    $items = $values['items'];
    $title = trim($values['title']);
    if ($title === '') {
        $title = $items ? $items[0]['title'] . (count($items) > 1 ? ' (+' . (count($items) - 1) . ')' : '') : (string) $order['order_id'];
    }
    $statuses = drukulator_order_statuses();
    $work_started = (string) ($order['work_started_at'] ?? '');
    return array_merge($values, array(
        'id' => (string) $order['order_id'],
        'display_title' => $title,
        'status_label' => (string) ($statuses[$values['status']] ?? $values['status']),
        'due' => d24_jobs_ms($values['due']),
        'first_due' => d24_jobs_ms($first),
        'mine' => d24_jobs_is_mine($order, $user),
        'can_edit' => d24_jobs_can_edit($order, $user),
        'can_take' => d24_jobs_can_take($order, $user),
        'customer_notes' => (string) ($order['notes'] ?? ''),
        'discount' => (float) ($order['discount'] ?? 0),
        'promo_code' => (string) ($order['promo_code'] ?? ''),
        'source' => $job ? (string) $job['source'] : 'Drukulator',
        'created' => d24_jobs_ms((string) $order['created_at']),
        'work_seconds' => (int) ($order['work_seconds'] ?? 0),
        'work_started' => d24_jobs_ms($work_started),
        'mailed' => !empty($order['ready_notified_at']),
        'files_count' => $file_count,
        'folder' => isset(d24_jobs_folders()[$values['folder']]) ? $values['folder'] : 0,
        'folder_name' => (string) (d24_jobs_folders()[$values['folder']]['name'] ?? ''),
    ));
}

/** Ustawienie miniatury zlecenia: '' = pierwszy obraz z plików (domyślnie), 'none' = bez miniatury, liczba = wybrany plik. */
function d24_jobs_cover_mode(string $stored): string
{
    if ($stored === 'none') {
        return 'none';
    }
    return ctype_digit($stored) && (int) $stored > 0 ? (string) (int) $stored : '';
}

/** Który plik pokazać jako miniaturę, gdy $files to nieusunięte pliki zlecenia od najstarszego. Wybrany plik, którego już nie ma, ustępuje automatowi. */
function d24_jobs_cover_id(array $files, string $mode): ?int
{
    $mode = d24_jobs_cover_mode($mode);
    if ($mode === 'none') {
        return null;
    }
    $images = array_values(array_filter($files, static fn(array $f): bool => d24_jobs_image_name((string) $f['original_name'])));
    foreach ($images as $file) {
        if ($mode !== '' && (int) $file['id'] === (int) $mode) {
            return (int) $file['id'];
        }
    }
    return $images ? (int) $images[0]['id'] : null;
}

function d24_jobs_by_order(string $table, array $ids, string $sql_tail = ''): array
{
    global $wpdb;
    if (!$ids) {
        return array();
    }
    $marks = implode(', ', array_fill(0, count($ids), '%s'));
    return (array) $wpdb->get_results($wpdb->prepare("SELECT * FROM {$table} WHERE order_id IN ({$marks}) {$sql_tail}", ...$ids), ARRAY_A);
}

function d24_jobs_collect(array $orders, array $user): array
{
    $ids = array_map(static fn($o) => (string) $o['order_id'], $orders);
    $jobs = array();
    foreach (d24_jobs_by_order(d24_jobs_table('s'), $ids) as $row) {
        $jobs[(string) $row['order_id']] = $row;
    }
    $counts = array();
    $listed = array();
    foreach (d24_jobs_by_order(d24_jobs_table('_files'), $ids, 'AND removed_at IS NULL ORDER BY id ASC') as $row) {
        $key = (string) $row['order_id'];
        $counts[$key] = ($counts[$key] ?? 0) + 1;
        $listed[$key][] = array('id' => (int) $row['id'], 'original_name' => (string) $row['original_name']);
    }
    d24_jobs_number_all();
    $numbers = d24_jobs_numbers($ids);
    foreach ($orders as $index => $order) {
        $id = (string) $order['order_id'];
        if (!isset($jobs[$id]) && d24_jobs_auto_due($order)) {
            $jobs[$id] = d24_jobs_ensure($order);
            if (!empty($jobs[$id]['due_at'])) {
                $orders[$index]['due_date'] = substr((string) $jobs[$id]['due_at'], 0, 10);
            }
        }
    }
    $proofs = d24_jobs_proof_marks($ids, $user);
    return array_map(static function (array $order) use ($jobs, $counts, $listed, $numbers, $proofs, $user): array {
        $id = (string) $order['order_id'];
        $job = d24_jobs_public($order, $jobs[$id] ?? null, $user, $counts[$id] ?? 0, $numbers[$id] ?? '');
        $job['cover_id'] = d24_jobs_cover_id($listed[$id] ?? array(), (string) $job['cover']);   // plik z miniaturą na kafelku
        $job['proof'] = $proofs[$id] ?? null;   // wizualizacje dla klienta (aplikacja Wizualki): ['count' => n, 'status' => …]
        return $job;
    }, array_values($orders));
}

/** Wizualki są osobną aplikacją; Produkcja pokazuje ich stan tylko komuś, kto ma do nich dostęp. */
function d24_jobs_proofs_available(array $user): bool
{
    $lib = dirname(__DIR__) . '/wizualki-lib.php';
    if (!is_file($lib)) {
        return false;
    }
    try {
        require_once $lib;
        return d24_proofs_can($user) && d24_proofs_install();
    } catch (Throwable $error) {
        error_log('[Drukulator produkcja] wizualki: ' . $error->getMessage());
        return false;
    }
}

function d24_jobs_proof_marks(array $ids, array $user): array
{
    if (!$ids || !d24_jobs_proofs_available($user)) {
        return array();
    }
    try {
        return d24_proofs_marks($ids);
    } catch (Throwable $error) {
        return array();
    }
}

/** Wizualizacje jednego zlecenia dla karty w Produkcji; null, gdy ktoś nie ma do nich dostępu. */
function d24_jobs_proofs_for(string $order_id, array $user): ?array
{
    if (!d24_jobs_proofs_available($user)) {
        return null;
    }
    try {
        return array_map(static fn(array $p): array => array(
            'id' => (int) $p['id'],
            'title' => (string) $p['title'],
            'kind' => (string) $p['kind'],
            'status' => (string) $p['status'],
            'version' => (int) $p['version'],
            'unseen' => (bool) $p['unseen'],
            'updated_at' => $p['updated_at'],
        ), d24_proofs_for_order($order_id));
    } catch (Throwable $error) {
        return null;
    }
}

function d24_jobs_board(array $user): array
{
    global $wpdb;
    $table = drukulator_orders_table_name();
    $open = (array) $wpdb->get_results("SELECT * FROM {$table} WHERE status NOT IN ('ready', 'cancelled') ORDER BY created_at DESC LIMIT 500", ARRAY_A);
    $ready = (array) $wpdb->get_results("SELECT * FROM {$table} WHERE status = 'ready' ORDER BY updated_at DESC LIMIT 150", ARRAY_A);
    $jobs = d24_jobs_collect(array_merge($open, $ready), $user);
    $jobs = array_values(array_filter($jobs, static fn($j) => $j['stage'] !== 'done' && $j['stage'] !== 'cancelled'));
    usort($jobs, static fn($a, $b) => $a['pos'] <=> $b['pos']);
    return $jobs;
}

function d24_jobs_archive(array $user, string $query = ''): array
{
    global $wpdb;
    $table = drukulator_orders_table_name();
    $sql = "SELECT * FROM {$table} WHERE status IN ('ready', 'cancelled')";
    if ($query !== '') {
        $like = '%' . $wpdb->esc_like($query) . '%';
        $match = $wpdb->prepare('order_id LIKE %s OR order_name LIKE %s OR customer_name LIKE %s OR customer_phone LIKE %s OR customer_email LIKE %s', $like, $like, $like, $like, $like);
        $by_folder = $wpdb->prepare('SELECT j.order_id FROM ' . d24_jobs_table('s') . ' j INNER JOIN ' . d24_jobs_table('_folders') . ' f ON f.id = j.folder_id WHERE f.name LIKE %s', $like);
        $match .= " OR order_id IN ({$by_folder})";
        if (preg_match('/^(\d{2})\.(\d{1,2})(?:_(\d{1,4}))?$/', $query, $m)) {
            d24_jobs_number_all();
            $by_number = $wpdb->prepare('SELECT order_id FROM ' . d24_jobs_table('_numbers') . ' WHERE period = %s', sprintf('20%02d-%02d-01', (int) $m[1], (int) $m[2]));
            if (isset($m[3])) {
                $by_number .= $wpdb->prepare(' AND seq = %d', (int) $m[3]);
            }
            $match .= " OR order_id IN ({$by_number})";
        }
        $sql .= " AND ({$match})";
    }
    $rows = (array) $wpdb->get_results($sql . ' ORDER BY updated_at DESC LIMIT 300', ARRAY_A);
    $jobs = array_filter(d24_jobs_collect($rows, $user), static fn($j) => $j['stage'] === 'done' || $j['stage'] === 'cancelled');
    return array_slice(array_values($jobs), 0, 100);
}

function d24_jobs_detail(string $order_id, array $user): ?array
{
    global $wpdb;
    $order = drukulator_orders_get($order_id);
    if (!$order) {
        return null;
    }
    d24_jobs_number_all();
    $files = array_map(static fn($f) => array(
        'id' => (int) $f['id'],
        'name' => (string) $f['original_name'],
        'size' => (int) $f['size'],
        'source' => (string) $f['source'],
        'added_by' => (string) $f['added_by'],
        'image' => d24_jobs_image_name((string) $f['original_name']),
    ), d24_jobs_by_order(d24_jobs_table('_files'), array($order_id), 'AND removed_at IS NULL ORDER BY id ASC'));
    $rows = (array) $wpdb->get_results($wpdb->prepare('SELECT * FROM ' . d24_jobs_table('_log') . ' WHERE order_id = %s ORDER BY id DESC LIMIT 60', $order_id), ARRAY_A);
    $undo_id = 0;
    foreach ($rows as $row) {
        if (!(int) $row['undone'] && (string) $row['undo_values'] !== '') {
            if (d24_jobs_can_undo($row, $order, $user)) {
                $undo_id = (int) $row['id'];
            }
            break;
        }
    }
    $log = array_map(static fn($r) => array(
        'id' => (int) $r['id'],
        'who' => (string) $r['actor_name'],
        'text' => (string) $r['message'],
        'at' => d24_jobs_ms((string) $r['created_at']),
    ), $rows);
    $job = d24_jobs_public($order, d24_jobs_row($order_id), $user, count($files));
    $job['can_add_files'] = d24_jobs_can_add_files($order, $user);
    $job['files'] = $files;
    $job['cover_id'] = d24_jobs_cover_id(array_map(static fn(array $f): array => array('id' => $f['id'], 'original_name' => $f['name']), $files), (string) $job['cover']);
    $job['log'] = $log;
    $job['undo_id'] = $undo_id;
    $proofs = d24_jobs_proofs_for($order_id, $user);
    $job['proofs_can'] = $proofs !== null;
    $job['proofs'] = $proofs ?? array();
    return $job;
}

/* ---------- zapis ---------- */

function d24_jobs_ensure(array $order, bool $auto_due = true): array
{
    $order_id = (string) $order['order_id'];
    $job = d24_jobs_row($order_id);
    if ($job) {
        return $job;
    }
    global $wpdb;
    $values = d24_jobs_values($order, null);
    $auto = $values['due'] === '' && $auto_due ? d24_jobs_auto_due($order) : null;
    if ($auto) {
        $values['due'] = $auto['due'];
    }
    $created = $wpdb->insert(d24_jobs_table('s'), array(
        'order_id' => $order_id,
        'stage' => $values['stage'],
        'pos' => $values['pos'],
        'due_at' => $values['due'] !== '' ? $values['due'] : null,
        'first_due_at' => $values['due'] !== '' && !$auto ? $values['due'] : null,   // automatyczny termin to szacunek, nie „pierwotny”
        'hold' => '',
        'source' => 'Drukulator',
        'file_path' => '',
        'updated_at' => d24_jobs_now(),
    ), array('%s', '%s', '%f', '%s', '%s', '%s', '%s', '%s', '%s'));
    if ($auto && $created !== false) {
        $wpdb->update(drukulator_orders_table_name(), array('due_date' => substr($auto['due'], 0, 10)), array('order_id' => $order_id), array('%s'), array('%s'));
        d24_jobs_log_auto_due($order_id, $auto);
    }
    return (array) d24_jobs_row($order_id);
}

function d24_jobs_log_auto_due(string $order_id, array $auto): void
{
    d24_jobs_log($order_id, array('id' => 0, 'username' => 'system', 'display_name' => 'System'),
        'Termin ustawiony automatycznie: ' . ($auto['kind'] === 'offset' ? 'offset' : 'cyfra') . ', ' . $auto['days'] . ($auto['days'] === 1 ? ' dzień otwarty' : ' dni otwarte') . ' od przyjęcia.');
}

/** Dla zlecenia dodanego ręcznie bez terminu; wywoływane po wpisie o autorze, bo to on wskazuje, kto dodał zlecenie. */
function d24_jobs_set_auto_due(string $order_id): void
{
    global $wpdb;
    $order = drukulator_orders_get($order_id);
    $auto = $order ? d24_jobs_auto_due($order) : null;
    if (!$auto || !empty(d24_jobs_ensure($order, false)['due_at'])) {
        return;
    }
    $wpdb->update(drukulator_orders_table_name(), array('due_date' => substr($auto['due'], 0, 10)), array('order_id' => $order_id), array('%s'), array('%s'));
    $wpdb->update(d24_jobs_table('s'), array('due_at' => $auto['due']), array('order_id' => $order_id), array('%s'), array('%s'));
    d24_jobs_log_auto_due($order_id, $auto);
}

/** Zapisuje podane pola (te same klucze co d24_jobs_values). */
function d24_jobs_write(string $order_id, array $values, array $actor): bool
{
    global $wpdb;
    $order = drukulator_orders_get($order_id);
    if (!$order) {
        return false;
    }
    $job = d24_jobs_ensure($order);
    $now = d24_jobs_now();
    if (array_key_exists('number', $values) && !d24_jobs_set_number($order_id, (string) $values['number'])) {
        return false;
    }

    $order_data = array();
    $order_formats = array();
    $map = array(
        'priority' => array('priority', '%s'), 'assignee_name' => array('assigned_name', '%s'), 'title' => array('order_name', '%s'),
        'customer_name' => array('customer_name', '%s'), 'customer_email' => array('customer_email', '%s'),
        'customer_phone' => array('customer_phone', '%s'), 'pickup' => array('pickup', '%s'),
        'total' => array('total', '%f'), 'internal_note' => array('internal_note', '%s'),
    );
    foreach ($map as $key => [$column, $format]) {
        if (array_key_exists($key, $values)) {
            $order_data[$column] = $values[$key];
            $order_formats[] = $format;
        }
    }
    if (array_key_exists('assignee_id', $values)) {
        $order_data['assigned_staff_id'] = $values['assignee_id'];
        $order_formats[] = '%d';
    }
    if (array_key_exists('items', $values)) {
        $order_data['items'] = wp_json_encode($values['items'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        $order_formats[] = '%s';
    }

    $job_data = array();
    $job_formats = array();
    if (array_key_exists('due', $values)) {
        $due = (string) $values['due'];
        $order_data['due_date'] = $due !== '' ? substr($due, 0, 10) : null;
        $order_formats[] = '%s';
        $job_data['due_at'] = $due !== '' ? $due : null;
        $job_formats[] = '%s';
        if (empty($job['first_due_at']) && $due !== '') {
            $job_data['first_due_at'] = $due;
            $job_formats[] = '%s';
        }
    }
    foreach (array('pos' => '%f', 'hold' => '%s', 'file_path' => '%s', 'cover' => '%s') as $key => $format) {
        if (array_key_exists($key, $values)) {
            $job_data[$key] = $values[$key];
            $job_formats[] = $format;
        }
    }
    if (array_key_exists('folder', $values)) {
        $job_data['folder_id'] = max(0, (int) $values['folder']);
        $job_formats[] = '%d';
    }
    if (array_key_exists('stage', $values)) {
        $job_data['stage'] = $values['stage'];
        $job_formats[] = '%s';
        $job_data['released_at'] = $values['stage'] === 'done' ? $now : null;
        $job_formats[] = '%s';
    }

    $old_status = (string) $order['status'];
    $new_status = (string) ($values['status'] ?? $old_status);
    $statuses = drukulator_order_statuses();
    if ($new_status !== $old_status && isset($statuses[$new_status])) {
        // Historia widoczna dla klienta; notatki publicznej nie ruszamy.
        $history = is_array($order['history']) ? $order['history'] : array();
        $history[] = array('status' => $new_status, 'label' => $statuses[$new_status], 'at' => $now, 'note' => '');
        $order_data['status'] = $new_status;
        $order_formats[] = '%s';
        $order_data['history'] = wp_json_encode($history, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        $order_formats[] = '%s';
    }

    $order_data['updated_at'] = $now;
    $order_formats[] = '%s';
    if ($wpdb->update(drukulator_orders_table_name(), $order_data, array('order_id' => $order_id), $order_formats, array('%s')) === false) {
        return false;
    }
    $job_data['updated_at'] = $now;
    $job_formats[] = '%s';
    if ($wpdb->update(d24_jobs_table('s'), $job_data, array('order_id' => $order_id), $job_formats, array('%s')) === false) {
        return false;
    }
    if ($new_status !== $old_status) {
        // Liczniki i historia w starym panelu zostają spójne.
        d24_production_status_changed($order_id, $old_status, $new_status, $actor);
    }
    return true;
}

function d24_jobs_log(string $order_id, array $actor, string $message, array $undo = array(), array $after = array()): int
{
    global $wpdb;
    $wpdb->insert(d24_jobs_table('_log'), array(
        'order_id' => $order_id,
        'actor_key' => d24_jobs_actor_key($actor),
        'actor_name' => (string) ($actor['display_name'] ?? 'System'),
        'message' => function_exists('mb_substr') ? mb_substr($message, 0, 480, 'UTF-8') : substr($message, 0, 480),
        'undo_values' => $undo ? wp_json_encode($undo, JSON_UNESCAPED_UNICODE) : '',
        'after_values' => $after ? wp_json_encode($after, JSON_UNESCAPED_UNICODE) : '',
        'undone' => 0,
        'created_at' => d24_jobs_now(),
    ), array('%s', '%s', '%s', '%s', '%s', '%s', '%d', '%s'));
    return (int) $wpdb->insert_id;
}

/** Zapis zmian + wpis w dzienniku z danymi do cofnięcia. Zwraca id wpisu (0 = nic się nie zmieniło) albo -1 przy błędzie. */
function d24_jobs_apply(string $order_id, array $changes, array $actor, string $message): int
{
    $order = drukulator_orders_get($order_id);
    if (!$order) {
        return -1;
    }
    $before = d24_jobs_values($order, d24_jobs_row($order_id));
    $undo = array();
    $after = array();
    foreach ($changes as $key => $value) {
        if (!d24_jobs_same($before[$key] ?? null, $value)) {
            $undo[$key] = $before[$key] ?? null;
            $after[$key] = $value;
        }
    }
    if (!$after) {
        return 0;
    }
    if (!d24_jobs_write($order_id, $after, $actor)) {
        return -1;
    }
    return d24_jobs_log($order_id, $actor, $message, $undo, $after);
}

function d24_jobs_same($a, $b): bool
{
    if (is_float($a) || is_float($b)) {
        return is_numeric($a) && is_numeric($b) && abs((float) $a - (float) $b) < 0.001;
    }
    if (is_array($a) || is_array($b)) {
        if (!is_array($a) || !is_array($b) || count($a) !== count($b)) {
            return false;
        }
        foreach ($a as $key => $value) {
            if (!array_key_exists($key, $b) || !d24_jobs_same($value, $b[$key])) {
                return false;
            }
        }
        return true;
    }
    return $a === $b;
}

function d24_jobs_can_undo(array $entry, array $order, array $user): bool
{
    if (d24_jobs_can_edit($order, $user)) {
        return true;
    }
    // Własną zmianę (np. „Oddaję”) można cofnąć przez 15 minut.
    $fresh = (d24_jobs_ms(d24_jobs_now()) ?? 0) - (d24_jobs_ms((string) $entry['created_at']) ?? 0) <= 900000;
    return $fresh && (string) $entry['actor_key'] === d24_jobs_actor_key($user) && d24_jobs_perms($user)['act'];
}

/* ---------- akcje (każda zwraca [ok, komunikat, kod HTTP, dodatkowe dane]) ---------- */

function d24_jobs_fail(string $message, int $code = 400, array $extra = array()): array
{
    return array(false, $message, $code, $extra);
}

function d24_jobs_ok(string $message, array $extra = array()): array
{
    return array(true, $message, 200, $extra);
}

function d24_jobs_when(string $local): string
{
    if ($local === '') {
        return 'bez terminu';
    }
    return substr($local, 8, 2) . '.' . substr($local, 5, 2) . ' ' . substr($local, 11, 5);
}

function d24_jobs_move(array $order, string $stage, string $before_id, array $user): array
{
    $stages = d24_jobs_stages();
    if (!isset($stages[$stage])) {
        return d24_jobs_fail('Nieznany etap.');
    }
    $order_id = (string) $order['order_id'];
    $current = d24_jobs_values($order, d24_jobs_row($order_id));
    // Niczyje zlecenie może przesunąć każdy, kto obsługuje zlecenia; wejście w produkcję przypisuje je do niego.
    $free = d24_jobs_unassigned($order) && $stage !== 'cancelled' && d24_jobs_can_take($order, $user);
    $takes = $free && in_array($stage, array('prep', 'print', 'finish'), true);
    if (!d24_jobs_can_edit($order, $user) && !$free) {
        return d24_jobs_fail('To zlecenie prowadzi ktoś inny. Przejmij je albo poproś o uprawnienie.', 403);
    }

    // Kolejność w kolumnie docelowej.
    $column = array_values(array_filter(d24_jobs_board($user), static fn($j) => $j['stage'] === $stage && $j['id'] !== $order_id));
    $index = null;
    foreach ($column as $i => $other) {
        if ($other['id'] === $before_id) {
            $index = $i;
            break;
        }
    }
    if ($index === null) {
        $last = $column ? (float) $column[count($column) - 1]['pos'] : null;
        $pos = $last === null ? $current['pos'] : $last + 1.0;
    } elseif ($index === 0) {
        $pos = $column[0]['pos'] - 1.0;
    } else {
        if ($column[$index]['pos'] - $column[$index - 1]['pos'] < 0.01) {
            global $wpdb;
            foreach ($column as $i => $other) {
                $column[$i]['pos'] = $column[0]['pos'] + $i * 10.0;
                d24_jobs_ensure((array) drukulator_orders_get($other['id']));
                $wpdb->update(d24_jobs_table('s'), array('pos' => $column[$i]['pos']), array('order_id' => $other['id']), array('%f'), array('%s'));
            }
        }
        $pos = ($column[$index - 1]['pos'] + $column[$index]['pos']) / 2;
    }

    $status = (string) $order['status'];
    if ($stage === 'new') {
        $status = in_array($status, array('received', 'confirmed', 'awaiting_files'), true) ? $status : 'confirmed';
    } elseif ($stage === 'ready' || $stage === 'done') {
        $status = 'ready';
    } elseif ($stage === 'cancelled') {
        $status = 'cancelled';
    } else {
        $status = 'production';
    }

    $changes = array('stage' => $stage, 'pos' => (float) $pos, 'status' => $status);
    if ($takes) {
        $changes['assignee_id'] = (int) $user['id'];
        $changes['assignee_name'] = d24_jobs_clean_text($user['display_name'], 160);
    }
    if (in_array($stage, array('ready', 'done', 'cancelled'), true)) {
        $changes['hold'] = '';
    }
    $message = $current['stage'] === $stage ? 'Zmieniona kolejność' : $stages[$current['stage']] . ' → ' . $stages[$stage] . ($takes ? ', bierze ' . $user['display_name'] : '');
    $log = d24_jobs_apply($order_id, $changes, $user, $message);
    if ($log < 0) {
        return d24_jobs_fail('Nie udało się zapisać.', 500);
    }
    $fresh = drukulator_orders_get($order_id);
    $ask_mail = $stage === 'ready' && $current['stage'] !== 'ready' && $fresh && is_email((string) $fresh['customer_email']) && empty($fresh['ready_notified_at']);
    return d24_jobs_ok($message, array('log_id' => $log, 'ask_mail' => $ask_mail));
}

function d24_jobs_clean_text($value, int $max, bool $multiline = false): string
{
    if (!is_scalar($value)) {
        return '';
    }
    $text = $multiline ? sanitize_textarea_field((string) $value) : sanitize_text_field((string) $value);
    return function_exists('mb_substr') ? mb_substr($text, 0, $max, 'UTF-8') : substr($text, 0, $max);
}

function d24_jobs_clean_items($raw): ?array
{
    if (!is_array($raw) || count($raw) > 30) {
        return null;
    }
    $items = array();
    foreach ($raw as $item) {
        if (!is_array($item)) {
            return null;
        }
        $price = $item['price'] ?? 0;
        if (is_string($price)) {
            $price = str_replace(array(' ', "\xc2\xa0", 'zł', ','), array('', '', '', '.'), $price);
        }
        if ($price === '' || $price === null) {
            $price = 0;
        }
        if (!is_numeric($price) || (float) $price < 0 || (float) $price > 1000000) {
            return null;
        }
        $details = array();
        foreach (array_slice((array) ($item['details'] ?? array()), 0, 30) as $detail) {
            if (!is_array($detail) || count($detail) < 2) {
                continue;
            }
            $label = d24_jobs_clean_text($detail[0] ?? '', 80);
            $value = d24_jobs_clean_text($detail[1] ?? '', 300);
            if ($label !== '' || $value !== '') {
                $details[] = array($label, $value);
            }
        }
        $title = d24_jobs_clean_text($item['title'] ?? '', 190);
        $items[] = array(
            'title' => $title !== '' ? $title : 'Produkt',
            'description' => d24_jobs_clean_text($item['description'] ?? '', 2000, true),
            'price' => round((float) $price, 2),
            'details' => $details,
        );
    }
    return $items;
}

function d24_jobs_money($value): ?float
{
    if (is_string($value)) {
        $value = str_replace(array(' ', "\xc2\xa0", 'zł', ','), array('', '', '', '.'), $value);
    }
    if (!is_numeric($value) || (float) $value < 0 || (float) $value > 10000000) {
        return null;
    }
    return round((float) $value, 2);
}

function d24_jobs_assignee_name(?int $id, array $user): ?string
{
    if ($id === null) {
        return '';
    }
    if ($id === (int) $user['id']) {
        return d24_jobs_clean_text($user['display_name'], 160);
    }
    foreach (d24_jobs_staff() as $staff) {
        if ($staff['id'] === $id) {
            return $staff['name'];
        }
    }
    return null;
}

/** Osoby, którym można przypisać zlecenie. */
function d24_jobs_staff(): array
{
    $out = array();
    foreach (d24_staff_list_users() as $staff) {
        if (!empty($staff['active']) && in_array('orders_view', (array) $staff['permissions'], true)) {
            $out[] = array('id' => (int) $staff['id'], 'name' => (string) $staff['display_name']);
        }
    }
    return $out;
}

/** Czy użytkownik zmieniał to, co faktycznie jest w bazie (porównanie surowe i po czyszczeniu). */
function d24_jobs_expected(array $current, string $field, $seen): bool
{
    $actual = $current[$field] ?? null;
    $candidates = array($seen);
    if ($field === 'due') {
        $actual = d24_jobs_ms((string) $actual);
    } elseif ($field === 'urgent') {
        $actual = $current['priority'] === 'urgent';
    } elseif ($field === 'items') {
        $candidates = array(d24_jobs_items($seen), d24_jobs_clean_items($seen));
    } elseif ($field === 'total') {
        $candidates = array(d24_jobs_money($seen));
    } elseif (is_string($seen)) {
        $candidates[] = sanitize_text_field($seen);
        $candidates[] = sanitize_textarea_field($seen);
    }
    foreach ($candidates as $candidate) {
        if (d24_jobs_same($actual, $candidate)) {
            return true;
        }
    }
    return false;
}

/** Jedna zmiana pola z karty zlecenia. $expect = wartość, którą widział użytkownik (ochrona przed nadpisaniem cudzej zmiany). */
function d24_jobs_update(array $order, string $field, $value, array $request, array $user): array
{
    $order_id = (string) $order['order_id'];
    if ($field === 'number') {
        d24_jobs_number_all(); // żeby było z czego cofnąć i z czym porównać
    }
    $current = d24_jobs_values($order, d24_jobs_row($order_id));
    $assigning = $field === 'assignee_id';
    if (!d24_jobs_can_edit($order, $user) && !($assigning && d24_jobs_perms($user)['assign'])) {
        return d24_jobs_fail('To zlecenie prowadzi ktoś inny. Przejmij je, żeby je zmieniać.', 403);
    }
    if (array_key_exists('expect', $request) && !d24_jobs_expected($current, $field, $request['expect'])) {
        return d24_jobs_fail('Ktoś zmienił to pole w międzyczasie. Pokazuję aktualne dane.', 409);
    }

    $changes = array();
    $labels = array('title' => 'Nazwa', 'customer_name' => 'Klient', 'customer_email' => 'E-mail', 'customer_phone' => 'Telefon', 'pickup' => 'Odbiór', 'internal_note' => 'Notatka', 'file_path' => 'Ścieżka do plików');
    $message = '';
    if (isset($labels[$field])) {
        // WordPress odrzuca zapis dłuższy niż kolumna, więc limity muszą zgadzać się ze schematem.
        $limits = array('internal_note' => 4000, 'file_path' => 500, 'customer_phone' => 80, 'pickup' => 120);
        $clean = d24_jobs_clean_text($value, $limits[$field] ?? 190, $field === 'internal_note');
        if ($field === 'customer_email' && $clean !== '' && !is_email($clean)) {
            return d24_jobs_fail('Nieprawidłowy adres e-mail.');
        }
        $changes[$field] = $clean;
        $message = $field === 'internal_note' ? 'Zmieniona notatka' : $labels[$field] . ': ' . ($clean !== '' ? $clean : 'puste');
    } elseif ($field === 'number') {
        $parsed = is_string($value) ? d24_jobs_parse_number($value) : null;
        if (!$parsed) {
            return d24_jobs_fail('Numer ma mieć postać rok.miesiąc_kolejny, np. 26.12_010.');
        }
        $owner = d24_jobs_number_owner($parsed[0], $parsed[1]);
        $changes['number'] = d24_jobs_number_label($parsed[0], $parsed[1]);
        if ($owner && $owner['order_id'] !== $order_id) {
            return d24_jobs_fail('Numer ' . $changes['number'] . ' ma już inne zlecenie.', 409);
        }
        $message = 'Numer: ' . $current['number'] . ' → ' . $changes['number'];
    } elseif ($field === 'due') {
        if ($value !== null && (!is_numeric($value) || $value < 946684800000 || $value > 4102444800000)) {
            return d24_jobs_fail('Nieprawidłowy termin.');
        }
        $changes['due'] = $value === null ? '' : d24_jobs_local((int) $value);
        $message = 'Termin: ' . d24_jobs_when($current['due']) . ' → ' . d24_jobs_when($changes['due']);
    } elseif ($field === 'urgent') {
        $changes['priority'] = $value ? 'urgent' : 'normal';
        $message = $value ? 'Oznaczone jako pilne' : 'Zdjęte „pilne”';
    } elseif ($field === 'hold') {
        if (!in_array($value, d24_jobs_holds(), true)) {
            return d24_jobs_fail('Nieznany powód wstrzymania.');
        }
        $changes['hold'] = $value;
        if ($value === '' && $current['status'] === 'awaiting_files') {
            $changes['status'] = 'confirmed'; // pliki dotarły
        }
        $message = $value === '' ? 'Wznowione' : 'Wstrzymane: ' . $value;
    } elseif ($assigning) {
        $id = $value === null || $value === '' ? null : (int) $value;
        $name = d24_jobs_assignee_name($id, $user);
        if ($name === null) {
            return d24_jobs_fail('Nie znaleziono aktywnego pracownika.');
        }
        $changes['assignee_id'] = $id;
        $changes['assignee_name'] = $name;
        $message = 'Kto robi: ' . ($name !== '' ? $name : 'nikt');
    } elseif ($field === 'total') {
        $total = d24_jobs_money($value);
        if ($total === null) {
            return d24_jobs_fail('Nieprawidłowa kwota.');
        }
        $changes['total'] = $total;
        $message = 'Kwota razem: ' . number_format($total, 2, ',', ' ') . ' zł';
    } elseif ($field === 'items') {
        $items = d24_jobs_clean_items($value);
        if ($items === null || !$items) {
            return d24_jobs_fail('Zlecenie musi mieć od 1 do 30 pozycji z poprawnymi cenami.');
        }
        $sum = static fn(array $list): float => array_sum(array_column($list, 'price'));
        $changes['items'] = $items;
        // Dostawa i rabat siedzą w sumie — przesuwamy ją tylko o różnicę cen pozycji.
        $changes['total'] = max(0.0, round($current['total'] + $sum($items) - $sum($current['items']), 2));
        $message = 'Zmienione pozycje zlecenia';
    } else {
        return d24_jobs_fail('Nie można zmienić tego pola.');
    }

    $log = d24_jobs_apply($order_id, $changes, $user, $message);
    return $log < 0 ? d24_jobs_fail('Nie udało się zapisać.', 500) : d24_jobs_ok($message, array('log_id' => $log));
}

/** Miniatura zlecenia na tablicy: 'auto' (pierwszy obraz z plików), 'none' albo id pliku-obrazu tego zlecenia. */
function d24_jobs_set_cover(array $order, string $value, array $user): array
{
    if (!d24_jobs_can_add_files($order, $user)) {
        return d24_jobs_fail('Miniaturę ustawia osoba, która robi to zlecenie.', 403);
    }
    $order_id = (string) $order['order_id'];
    if ($value === 'auto' || $value === '') {
        $mode = '';
        $message = 'Miniatura: automatycznie (pierwszy obraz)';
    } elseif ($value === 'none') {
        $mode = 'none';
        $message = 'Miniatura: wyłączona';
    } elseif (ctype_digit($value) && (int) $value > 0) {
        $file = d24_jobs_file((int) $value);
        if (!$file || (string) $file['order_id'] !== $order_id || !d24_jobs_image_name((string) $file['original_name'])) {
            return d24_jobs_fail('Ten plik nie jest obrazem z tego zlecenia (obsługujemy JPG, PNG, WebP, GIF i SVG).', 409);
        }
        $mode = (string) (int) $value;
        $message = 'Miniatura: ' . $file['original_name'];
    } else {
        return d24_jobs_fail('Nieprawidłowy wybór miniatury.');
    }
    $log = d24_jobs_apply($order_id, array('cover' => $mode), $user, $message);
    return $log < 0 ? d24_jobs_fail('Nie udało się zapisać.', 500) : d24_jobs_ok($message, array('log_id' => $log));
}

function d24_jobs_take(array $order, array $user): array
{
    if (!d24_jobs_can_take($order, $user)) {
        return d24_jobs_fail(d24_jobs_is_mine($order, $user) ? 'To zlecenie jest już Twoje.' : 'To zlecenie ma już kogoś: ' . $order['assigned_name'] . '.', 403);
    }
    $log = d24_jobs_apply((string) $order['order_id'], array('assignee_id' => (int) $user['id'], 'assignee_name' => d24_jobs_clean_text($user['display_name'], 160)), $user, 'Bierze ' . $user['display_name']);
    return $log < 0 ? d24_jobs_fail('Nie udało się zapisać.', 500) : d24_jobs_ok('Zlecenie jest Twoje.', array('log_id' => $log));
}

function d24_jobs_release(array $order, array $user): array
{
    if (!d24_jobs_can_edit($order, $user)) {
        return d24_jobs_fail('Nie możesz oddać cudzego zlecenia.', 403);
    }
    if (!empty($order['work_started_at'])) {
        d24_production_work((string) $order['order_id'], 'pause', $user);
    }
    $log = d24_jobs_apply((string) $order['order_id'], array('assignee_id' => null, 'assignee_name' => ''), $user, 'Oddane przez ' . $user['display_name']);
    return $log < 0 ? d24_jobs_fail('Nie udało się zapisać.', 500) : d24_jobs_ok('Zlecenie oddane.', array('log_id' => $log));
}

function d24_jobs_timer(array $order, string $action, array $user): array
{
    if (!d24_jobs_can_edit($order, $user)) {
        return d24_jobs_fail('Czas mierzy osoba, która robi zlecenie.', 403);
    }
    [$ok, $message] = d24_production_work((string) $order['order_id'], $action, $user);
    if ($ok) {
        d24_jobs_log((string) $order['order_id'], $user, $action === 'start' ? 'Rozpoczęta praca' : 'Zatrzymany pomiar czasu');
    }
    return $ok ? d24_jobs_ok($message) : d24_jobs_fail($message, 409);
}

function d24_jobs_confirm(array $order, array $user): array
{
    if (!d24_jobs_can_edit($order, $user) && !d24_jobs_can_take($order, $user)) {
        return d24_jobs_fail('Brak uprawnień.', 403);
    }
    if ((string) $order['status'] !== 'received') {
        return d24_jobs_fail('To zamówienie jest już potwierdzone.', 409);
    }
    $log = d24_jobs_apply((string) $order['order_id'], array('status' => 'confirmed'), $user, 'Potwierdzone z klientem');
    return $log < 0 ? d24_jobs_fail('Nie udało się zapisać.', 500) : d24_jobs_ok('Zamówienie potwierdzone.', array('log_id' => $log));
}

function d24_jobs_notify_ready(array $order, array $user): array
{
    if (!d24_jobs_can_edit($order, $user)) {
        return d24_jobs_fail('Brak uprawnień.', 403);
    }
    if ((string) $order['status'] !== 'ready') {
        return d24_jobs_fail('Najpierw przesuń zlecenie na „Gotowe”.', 409);
    }
    if (!empty($order['ready_notified_at'])) {
        return d24_jobs_fail('Klient został już powiadomiony.', 409);
    }
    $result = drukulator_orders_ready_email($order);
    if (empty($result['sent'])) {
        return d24_jobs_fail((string) ($result['message'] ?? 'Nie udało się wysłać wiadomości.'), 502);
    }
    d24_jobs_log((string) $order['order_id'], $user, 'Wysłany e-mail „gotowe do odbioru”');
    return d24_jobs_ok('Wiadomość przekazana do wysłania.');
}

/* ---------- teczki (0.26.51): zlecenia połączone w grupę ---------- */

/** Wszystkie teczki: id => wiersz. W obrębie jednego żądania odczyt jest podręczny; $fresh = true wczytuje na nowo. */
function d24_jobs_folders(bool $fresh = false): array
{
    static $cache = null;
    if ($cache === null || $fresh) {
        global $wpdb;
        $cache = array();
        foreach ((array) $wpdb->get_results('SELECT * FROM ' . d24_jobs_table('_folders') . ' ORDER BY id ASC', ARRAY_A) as $row) {
            $cache[(int) $row['id']] = $row;
        }
    }
    return $cache;
}

/** Teczki bez żadnego zlecenia (np. po usunięciu zleceń) znikają. */
function d24_jobs_folders_prune(): void
{
    global $wpdb;
    $wpdb->query('DELETE FROM ' . d24_jobs_table('_folders') . ' WHERE id NOT IN (SELECT folder_id FROM ' . d24_jobs_table('s') . ' WHERE folder_id > 0)');
    d24_jobs_folders(true);
}

function d24_jobs_word_orders(int $n): string
{
    $last = $n % 10;
    $tens = $n % 100;
    return $n === 1 ? 'zlecenie' : (($last >= 2 && $last <= 4 && ($tens < 12 || $tens > 14)) ? 'zlecenia' : 'zleceń');
}

function d24_jobs_folder_ids($raw): array
{
    $ids = array();
    foreach (is_array($raw) ? $raw : array() as $id) {
        if (is_string($id) && $id !== '' && strlen($id) <= 64 && !in_array($id, $ids, true)) {
            $ids[] = $id;
        }
    }
    return array_slice($ids, 0, 100);
}

function d24_jobs_folder_lower(string $text): string
{
    return function_exists('mb_strtolower') ? mb_strtolower($text, 'UTF-8') : strtolower($text);
}

/** Id teczki o tej nazwie (bez względu na wielkość liter), pomijając $except; 0 = brak. */
function d24_jobs_folder_named(string $name, int $except = 0): int
{
    foreach (d24_jobs_folders() as $id => $row) {
        if ($id !== $except && d24_jobs_folder_lower((string) $row['name']) === d24_jobs_folder_lower($name)) {
            return (int) $id;
        }
    }
    return 0;
}

/** Zmienia teczkę kilku zleceń ($folder_id 0 = wyjęcie z teczki). Zwraca [zmienione, pominięte]. Każde zlecenie dostaje wpis w historii z możliwością cofnięcia. */
function d24_jobs_folder_assign(array $order_ids, int $folder_id, array $user): array
{
    $changed = 0;
    $skipped = 0;
    $folders = d24_jobs_folders();
    foreach ($order_ids as $order_id) {
        $order = drukulator_orders_get($order_id);
        if (!$order) {
            $skipped++;
            continue;
        }
        $before = (int) d24_jobs_values($order, d24_jobs_row($order_id))['folder'];
        if ($before === $folder_id) {
            $skipped++;
            continue;
        }
        $message = $folder_id > 0
            ? 'Dodano do teczki „' . ($folders[$folder_id]['name'] ?? '') . '”'
            : 'Wyjęto z teczki „' . ($folders[$before]['name'] ?? '') . '”';
        d24_jobs_apply($order_id, array('folder' => $folder_id), $user, $message) < 0 ? $skipped++ : $changed++;
    }
    return array($changed, $skipped);
}

function d24_jobs_folder_guard(array $user): ?array
{
    return d24_jobs_perms($user)['act'] ? null : d24_jobs_fail('Teczkami zajmuje się osoba, która obsługuje zlecenia.', 403);
}

function d24_jobs_folder_create($name_raw, $raw_ids, array $user): array
{
    if ($denied = d24_jobs_folder_guard($user)) {
        return $denied;
    }
    $name = trim(d24_jobs_clean_text($name_raw, 60));
    $ids = d24_jobs_folder_ids($raw_ids);
    if ($name === '') {
        return d24_jobs_fail('Wpisz nazwę teczki.');
    }
    if (!$ids) {
        return d24_jobs_fail('Zaznacz zlecenia, które mają trafić do teczki.');
    }
    d24_jobs_folders_prune();
    if (d24_jobs_folder_named($name)) {
        return d24_jobs_fail('Teczka „' . $name . '” już jest. Wybierz ją z listy albo wpisz inną nazwę.', 409);
    }
    global $wpdb;
    if (!$wpdb->insert(d24_jobs_table('_folders'), array('name' => $name, 'created_by' => d24_jobs_clean_text($user['display_name'] ?? '', 190), 'created_at' => d24_jobs_now()), array('%s', '%s', '%s'))) {
        return d24_jobs_fail('Nie udało się założyć teczki.', 500);
    }
    $folder_id = (int) $wpdb->insert_id;
    d24_jobs_folders(true);
    [$changed] = d24_jobs_folder_assign($ids, $folder_id, $user);
    if (!$changed) {
        d24_jobs_folders_prune();
        return d24_jobs_fail('Nie znaleziono zleceń do teczki.', 404);
    }
    return d24_jobs_ok('Teczka „' . $name . '”: ' . $changed . ' ' . d24_jobs_word_orders($changed) . '.', array('folder_id' => $folder_id, 'changed' => $changed));
}

function d24_jobs_folder_add($folder_id, $raw_ids, array $user): array
{
    if ($denied = d24_jobs_folder_guard($user)) {
        return $denied;
    }
    $folder_id = (int) $folder_id;
    $folder = d24_jobs_folders()[$folder_id] ?? null;
    $ids = d24_jobs_folder_ids($raw_ids);
    if (!$folder) {
        return d24_jobs_fail('Nie znaleziono teczki.', 404);
    }
    if (!$ids) {
        return d24_jobs_fail('Zaznacz zlecenia, które mają trafić do teczki.');
    }
    [$changed, $skipped] = d24_jobs_folder_assign($ids, $folder_id, $user);
    if (!$changed) {
        return d24_jobs_fail($skipped > 0 ? 'Te zlecenia już są w teczce „' . $folder['name'] . '”.' : 'Nie znaleziono zleceń.', $skipped > 0 ? 409 : 404);
    }
    return d24_jobs_ok('Dodano do teczki „' . $folder['name'] . '”: ' . $changed . ' ' . d24_jobs_word_orders($changed) . '.', array('folder_id' => $folder_id, 'changed' => $changed));
}

function d24_jobs_folder_remove($raw_ids, array $user): array
{
    if ($denied = d24_jobs_folder_guard($user)) {
        return $denied;
    }
    $ids = d24_jobs_folder_ids($raw_ids);
    if (!$ids) {
        return d24_jobs_fail('Wskaż zlecenia do wyjęcia z teczki.');
    }
    [$changed] = d24_jobs_folder_assign($ids, 0, $user);
    if (!$changed) {
        return d24_jobs_fail('Te zlecenia nie są w żadnej teczce.', 409);
    }
    d24_jobs_folders_prune();
    return d24_jobs_ok('Wyjęto z teczki: ' . $changed . ' ' . d24_jobs_word_orders($changed) . '.', array('changed' => $changed));
}

function d24_jobs_folder_rename($folder_id, $name_raw, array $user): array
{
    if ($denied = d24_jobs_folder_guard($user)) {
        return $denied;
    }
    $folder_id = (int) $folder_id;
    $folder = d24_jobs_folders()[$folder_id] ?? null;
    $name = trim(d24_jobs_clean_text($name_raw, 60));
    if (!$folder) {
        return d24_jobs_fail('Nie znaleziono teczki.', 404);
    }
    if ($name === '') {
        return d24_jobs_fail('Wpisz nazwę teczki.');
    }
    if (d24_jobs_folder_named($name, $folder_id)) {
        return d24_jobs_fail('Teczka „' . $name . '” już jest. Wpisz inną nazwę.', 409);
    }
    global $wpdb;
    if ($wpdb->update(d24_jobs_table('_folders'), array('name' => $name), array('id' => $folder_id), array('%s'), array('%d')) === false) {
        return d24_jobs_fail('Nie udało się zmienić nazwy.', 500);
    }
    d24_jobs_folders(true);
    return d24_jobs_ok('Teczka nazywa się teraz „' . $name . '”.', array('folder_id' => $folder_id));
}

/** Rozwiązanie teczki: zlecenia zostają, jak były, znika tylko grupa. */
function d24_jobs_folder_dissolve($folder_id, array $user): array
{
    if ($denied = d24_jobs_folder_guard($user)) {
        return $denied;
    }
    global $wpdb;
    $folder_id = (int) $folder_id;
    $folder = d24_jobs_folders()[$folder_id] ?? null;
    if (!$folder) {
        return d24_jobs_fail('Nie znaleziono teczki.', 404);
    }
    $members = (array) $wpdb->get_results($wpdb->prepare('SELECT order_id FROM ' . d24_jobs_table('s') . ' WHERE folder_id = %d', $folder_id), ARRAY_A);
    $count = 0;
    foreach ($members as $member) {
        $order_id = (string) $member['order_id'];
        if (d24_jobs_write($order_id, array('folder' => 0), $user)) {
            d24_jobs_log($order_id, $user, 'Rozwiązano teczkę „' . $folder['name'] . '”');
            $count++;
        }
    }
    $wpdb->delete(d24_jobs_table('_folders'), array('id' => $folder_id), array('%d'));
    d24_jobs_folders(true);
    return d24_jobs_ok('Teczka „' . $folder['name'] . '” rozwiązana. ' . ucfirst(d24_jobs_word_orders($count)) . ' zostają na tablicy: ' . $count . '.', array('changed' => $count));
}

/** Przesuwa wszystkie zlecenia z teczki, które są na tablicy, na wskazany etap (każde według swoich uprawnień, na koniec kolumny). */
function d24_jobs_folder_move($folder_id, string $stage, array $user): array
{
    if ($denied = d24_jobs_folder_guard($user)) {
        return $denied;
    }
    $folder_id = (int) $folder_id;
    $folder = d24_jobs_folders()[$folder_id] ?? null;
    $stages = d24_jobs_stages();
    if (!$folder) {
        return d24_jobs_fail('Nie znaleziono teczki.', 404);
    }
    if (!isset($stages[$stage]) || $stage === 'cancelled') {
        return d24_jobs_fail('Nieznany etap.');
    }
    $members = array_values(array_filter(d24_jobs_board($user), static fn($j) => (int) $j['folder'] === $folder_id && $j['stage'] !== $stage));
    if (!$members) {
        return d24_jobs_fail('Wszystkie zlecenia z teczki są już na etapie „' . $stages[$stage] . '” (albo zostały wydane).', 409);
    }
    $moved = 0;
    $refused = 0;
    foreach ($members as $job) {
        $order = drukulator_orders_get((string) $job['id']);
        if ($order && d24_jobs_move($order, $stage, '', $user)[0]) {
            $moved++;
        } else {
            $refused++;
        }
    }
    if (!$moved) {
        return d24_jobs_fail('Nie możesz przesunąć tych zleceń: prowadzi je ktoś inny.', 403);
    }
    $message = 'Teczka „' . $folder['name'] . '”: ' . $moved . ' ' . d24_jobs_word_orders($moved) . ' → ' . $stages[$stage] . '.';
    if ($refused) {
        $message .= ' Pominięto ' . $refused . ', bo prowadzi je ktoś inny.';
    }
    return d24_jobs_ok($message, array('changed' => $moved, 'skipped' => $refused));
}

function d24_jobs_undo(array $order, int $log_id, array $user): array
{
    global $wpdb;
    $order_id = (string) $order['order_id'];
    $entry = $wpdb->get_row($wpdb->prepare('SELECT * FROM ' . d24_jobs_table('_log') . " WHERE order_id = %s AND undone = 0 AND undo_values <> '' ORDER BY id DESC LIMIT 1", $order_id), ARRAY_A);
    if (!$entry || (int) $entry['id'] !== $log_id) {
        return d24_jobs_fail('Można cofnąć tylko ostatnią zmianę, a od tego czasu pojawiła się nowsza.', 409);
    }
    if (!d24_jobs_can_undo($entry, $order, $user)) {
        return d24_jobs_fail('Nie możesz cofnąć tej zmiany.', 403);
    }
    $undo = json_decode((string) $entry['undo_values'], true);
    $after = json_decode((string) $entry['after_values'], true);
    if (!is_array($undo) || !is_array($after)) {
        return d24_jobs_fail('Brak danych do cofnięcia.', 409);
    }
    $current = d24_jobs_values($order, d24_jobs_row($order_id));
    foreach ($after as $key => $value) {
        // Etap wynika ze statusu; jeśli ktoś ruszył zlecenie w starym panelu, nie nadpisujemy.
        $now_value = $current[$key] ?? null;
        $numbers_match = is_numeric($value) && is_numeric($now_value) && abs((float) $now_value - (float) $value) < 0.001;
        if (!$numbers_match && !d24_jobs_same($now_value, $value)) {
            return d24_jobs_fail('Nie da się cofnąć: zlecenie zmieniło się później.', 409);
        }
    }
    if (!d24_jobs_write($order_id, $undo, $user)) {
        return d24_jobs_fail('Nie udało się zapisać.', 500);
    }
    $wpdb->update(d24_jobs_table('_log'), array('undone' => 1), array('id' => (int) $entry['id']), array('%d'), array('%d'));
    d24_jobs_log($order_id, $user, 'Cofnięto: ' . $entry['message']);
    return d24_jobs_ok('Cofnięte.');
}

function d24_jobs_create(array $data, array $user): array
{
    $perms = d24_jobs_perms($user);
    if (!$perms['view'] || !$perms['act']) {
        return d24_jobs_fail('Nie masz uprawnień do tworzenia zleceń.', 403);
    }
    $items = d24_jobs_clean_items($data['items'] ?? null);
    if ($items === null || !$items) {
        return d24_jobs_fail('Dodaj przynajmniej jedną pozycję (maks. 30) z poprawną ceną.');
    }
    $name = d24_jobs_clean_text($data['customer_name'] ?? '', 190);
    $email = d24_jobs_clean_text($data['customer_email'] ?? '', 190);
    $phone = d24_jobs_clean_text($data['customer_phone'] ?? '', 80);
    if ($name === '') {
        return d24_jobs_fail('Wpisz, dla kogo jest zlecenie.');
    }
    if ($email !== '' && !is_email($email)) {
        return d24_jobs_fail('Nieprawidłowy adres e-mail.');
    }
    $pickup = in_array($data['pickup'] ?? '', d24_jobs_pickups(), true) ? $data['pickup'] : d24_jobs_pickups()[0];
    $total = ($data['total'] ?? '') === '' ? round(array_sum(array_column($items, 'price')), 2) : d24_jobs_money($data['total']);
    if ($total === null) {
        return d24_jobs_fail('Nieprawidłowa kwota razem.');
    }
    $due = '';
    if (isset($data['due']) && $data['due'] !== null) {
        if (!is_numeric($data['due']) || $data['due'] < 946684800000 || $data['due'] > 4102444800000) {
            return d24_jobs_fail('Nieprawidłowy termin.');
        }
        $due = d24_jobs_local((int) $data['due']);
    }
    $assignee = isset($data['assignee_id']) && $data['assignee_id'] !== '' ? (int) $data['assignee_id'] : null;
    if ($assignee !== null && $assignee !== (int) $user['id'] && !$perms['assign']) {
        return d24_jobs_fail('Możesz przypisać zlecenie tylko do siebie.', 403);
    }
    $assignee_name = d24_jobs_assignee_name($assignee, $user);
    if ($assignee_name === null) {
        return d24_jobs_fail('Nie znaleziono aktywnego pracownika.');
    }
    $sources = array('Lada', 'Telefon', 'E-mail', 'Papier', 'Inne');
    $source = in_array($data['source'] ?? '', $sources, true) ? $data['source'] : 'Lada';
    $number = null;
    $wanted = $data['number'] ?? '';
    if (!is_string($wanted) || trim($wanted) !== '') {
        $number = is_string($wanted) ? d24_jobs_parse_number($wanted) : null;
        if (!$number) {
            return d24_jobs_fail('Numer ma mieć postać rok.miesiąc_kolejny, np. 26.12_010. Zostaw puste, żeby nadał się sam.');
        }
        d24_jobs_number_all();
        $owner = d24_jobs_number_owner($number[0], $number[1]);
        $label = d24_jobs_number_label($number[0], $number[1]);
        if ($owner && (int) $owner['manual']) {
            return d24_jobs_fail('Numer ' . $label . ' jest już zajęty.', 409);
        }
        if ($owner && $source !== 'Papier') {
            return d24_jobs_fail('Numer ' . $label . ' ma zlecenie ponumerowane przez system. Jeśli to numer z kartki, wybierz „Skąd przyszło: Papier”.', 409);
        }
    }

    $order_id = 'D24-' . wp_date('Ymd-His') . '-' . strtoupper(wp_generate_password(4, false, false));
    $stored = drukulator_orders_store(array(
        'order_id' => $order_id,
        'total' => $total,
        'items' => $items,
        'customer_name' => $name,
        'customer_email' => $email,
        'customer_phone' => $phone,
        'pickup' => $pickup,
        'notes' => d24_jobs_clean_text($data['customer_notes'] ?? '', 3000, true),
        'promo_code' => '',
        'discount' => 0,
    ), wp_generate_password(40, false, false));
    if (!$stored) {
        return d24_jobs_fail('Nie udało się zapisać zlecenia w bazie.', 500);
    }
    $order = drukulator_orders_get($order_id);
    if ($number) {
        d24_jobs_number_claim($order_id, $number[0], $number[1], $user);
    }
    d24_jobs_number_all();
    d24_jobs_ensure($order, false);
    global $wpdb;
    $wpdb->update(d24_jobs_table('s'), array('source' => $source), array('order_id' => $order_id), array('%s'), array('%s'));
    $saved = d24_jobs_write($order_id, array_merge(array(
        'status' => 'confirmed',          // przyjęte osobiście — bez e-maili do klienta
        'stage' => 'new',
        'priority' => !empty($data['urgent']) ? 'urgent' : 'normal',
        'assignee_id' => $assignee,
        'assignee_name' => $assignee_name,
        'title' => d24_jobs_clean_text($data['title'] ?? '', 190),
        'internal_note' => d24_jobs_clean_text($data['internal_note'] ?? '', 4000, true),
        'file_path' => d24_jobs_clean_text($data['file_path'] ?? '', 500),
    ), $due !== '' ? array('due' => $due) : array()), $user);   // bez terminu zostaje ten ustawiony automatycznie
    if (!$saved) {
        return d24_jobs_fail('Zlecenie zapisane, ale bez części danych. Sprawdź je na tablicy.', 500, array('order_id' => $order_id));
    }
    d24_jobs_log($order_id, $user, 'Zlecenie dodane ręcznie (' . $source . ')');
    if ($due === '') {
        d24_jobs_set_auto_due($order_id);
    }
    d24_production_event($order_id, 'job_created', $user);
    $label = d24_jobs_numbers(array($order_id))[$order_id] ?? $order_id;
    return d24_jobs_ok('Dodane zlecenie ' . $label . '.', array('order_id' => $order_id, 'number' => $label));
}

/* ---------- progi alarmów przed odbiorem ---------- */

function d24_jobs_alert_defaults(): array
{
    return array(
        'pickup_minutes' => 15,   // tyle trwa „czas odbioru”, potem „po terminie”
        'rules' => array(
            array('product' => '', 'max_qty' => 500, 'yellow' => 120, 'orange' => 60, 'red' => 30),
            array('product' => '', 'max_qty' => 2000, 'yellow' => 240, 'orange' => 120, 'red' => 60),
            array('product' => '', 'max_qty' => 0, 'yellow' => 480, 'orange' => 240, 'red' => 120),
        ),
    );
}

/** Zwraca uporządkowane progi albo komunikat, co jest nie tak. max_qty 0 = bez limitu. */
function d24_jobs_clean_alerts($pickup, $rules)
{
    $number = static function ($value, int $min, int $max): ?int {
        if (!is_int($value) && !(is_string($value) && preg_match('/^\d{1,9}$/', $value))) {
            return null;
        }
        $value = (int) $value;
        return $value >= $min && $value <= $max ? $value : null;
    };
    $minutes = $number($pickup, 1, 240);
    if ($minutes === null) {
        return 'Czas odbioru musi mieć od 1 do 240 minut.';
    }
    if (!is_array($rules) || !$rules || count($rules) > 40) {
        return 'Potrzebny jest przynajmniej jeden próg (maks. 40).';
    }
    $clean = array();
    foreach (array_values($rules) as $index => $rule) {
        $row = 'Próg ' . ($index + 1) . ': ';
        if (!is_array($rule)) {
            return $row . 'błędne dane.';
        }
        $max = $number($rule['max_qty'] ?? 0, 0, 10000000);
        $yellow = $number($rule['yellow'] ?? null, 1, 10080);
        $orange = $number($rule['orange'] ?? null, 1, 10080);
        $red = $number($rule['red'] ?? null, 1, 10080);
        if ($max === null || $yellow === null || $orange === null || $red === null) {
            return $row . 'wpisz liczby całkowite (minuty od 1 do 10080).';
        }
        if ($yellow < $orange || $orange < $red) {
            return $row . 'żółty musi być najwcześniej, potem pomarańczowy, na końcu czerwony.';
        }
        $product = is_scalar($rule['product'] ?? '') ? (string) ($rule['product'] ?? '') : '';
        $clean[] = array('product' => d24_jobs_clean_text($product, 60), 'max_qty' => $max, 'yellow' => $yellow, 'orange' => $orange, 'red' => $red);
    }
    return array('pickup_minutes' => $minutes, 'rules' => $clean);
}

function d24_jobs_alerts(): array
{
    $saved = get_option('d24_jobs_alerts', null);
    if (is_array($saved)) {
        $clean = d24_jobs_clean_alerts($saved['pickup_minutes'] ?? null, $saved['rules'] ?? null);
        if (is_array($clean)) {
            return $clean;
        }
    }
    return d24_jobs_alert_defaults();
}

function d24_jobs_save_alerts($pickup, $rules, array $user): array
{
    if (!d24_jobs_perms($user)['all']) {
        return d24_jobs_fail('Progi alarmów zmienia osoba z uprawnieniem do terminów.', 403);
    }
    $clean = d24_jobs_clean_alerts($pickup, $rules);
    if (!is_array($clean)) {
        return d24_jobs_fail($clean);
    }
    update_option('d24_jobs_alerts', $clean, false);
    return d24_jobs_ok('Progi alarmów zapisane.');
}

/* ---------- pliki ---------- */

function d24_jobs_keep_enabled(): bool
{
    return (string) get_option('d24_jobs_keep_files', '0') === '1';
}

/**
 * Katalog na pliki. Najpierw poza stroną WWW (nie da się go otworzyć adresem).
 * Gdy serwer widzi stronę jako cały dysk (hosting w „klatce”) albo nie pozwala pisać obok niej,
 * folder leży w wp-content i pilnują go reguły .htaccess, losowe nazwy plików i sprawdzenie dostępu z internetu.
 */
function d24_jobs_files_root(): string
{
    $forbidden = array();
    $whole = false;   // strona to cały widoczny dysk: „poza stroną” nie istnieje
    foreach (array((string) ($_SERVER['DOCUMENT_ROOT'] ?? ''), ABSPATH) as $path) {
        $real = $path !== '' ? @realpath($path) : false;
        if ($real === false) {
            continue;
        }
        $real = rtrim($real, '/\\');
        if ($real === '') {
            $whole = true;
        } else {
            $forbidden[] = $real;
        }
    }
    $custom = defined('D24_JOBS_FILES_DIR') && D24_JOBS_FILES_DIR !== '' ? (string) D24_JOBS_FILES_DIR : '';
    if (!$whole) {
        $candidates = array();
        if ($custom !== '') {
            $candidates[] = $custom;
        } else {
            foreach (array_reverse($forbidden) as $base) {
                $candidates[] = dirname($base) . DIRECTORY_SEPARATOR . 'drukulator-pliki-zlecen';
            }
        }
        foreach ($candidates as $dir) {
            $exists = @is_dir($dir);
            $parent = @realpath($exists ? $dir : dirname($dir));
            if ($parent === false) {
                continue;
            }
            $planned = $exists ? $parent : $parent . DIRECTORY_SEPARATOR . basename($dir);
            foreach ($forbidden as $base) {
                if ($planned === $base || strpos($planned, $base . DIRECTORY_SEPARATOR) === 0) {
                    continue 2;
                }
            }
            if (($exists || @mkdir($dir, 0700, true)) && @is_writable($dir)) {
                return (string) realpath($dir);
            }
        }
    }
    if ($whole || $custom === '') {
        $content = defined('WP_CONTENT_DIR') ? (string) WP_CONTENT_DIR : rtrim(ABSPATH, '/\\') . '/wp-content';
        return d24_jobs_files_inside($custom !== '' ? $custom : rtrim($content, '/\\') . DIRECTORY_SEPARATOR . 'drukulator-pliki-zlecen');
    }
    throw new RuntimeException('Serwer nie pozwala zapisać plików poza stroną. Ustaw D24_JOBS_FILES_DIR w wp-config.php.');
}

/** Folder wewnątrz strony: blokada w .htaccess, pusty index.html i jednorazowy test, czy z internetu da się go otworzyć. */
function d24_jobs_files_inside(string $dir): string
{
    $problem = 'Serwer nie pozwala zapisać plików na stronie. Poproś hosting o zapisywalny folder i wpisz go w wp-config.php jako D24_JOBS_FILES_DIR.';
    if (!@is_dir($dir) && !@mkdir($dir, 0700, true) && !@is_dir($dir)) {
        throw new RuntimeException($problem);
    }
    $real = @realpath($dir);
    if ($real === false || !@is_writable($real)) {
        throw new RuntimeException($problem);
    }
    $rules = array(
        '.htaccess' => "Require all denied\n<IfModule !mod_authz_core.c>\nOrder allow,deny\nDeny from all\n</IfModule>\n",
        'index.html' => '',
    );
    foreach ($rules as $name => $body) {
        if (!is_file($real . DIRECTORY_SEPARATOR . $name)) {
            @file_put_contents($real . DIRECTORY_SEPARATOR . $name, $body);
        }
    }
    if ((string) get_option('d24_jobs_files_probe', '') === md5($real) || get_transient('d24_jobs_files_probe_wait')) {
        return $real;
    }
    $site = @realpath(ABSPATH);
    $site = $site === false ? false : rtrim($site, '/\\');
    if ($site === false || strpos($real . DIRECTORY_SEPARATOR, $site . DIRECTORY_SEPARATOR) !== 0) {
        return $real;   // nie da się ustalić adresu, zostają reguły i losowe nazwy
    }
    $token = bin2hex(random_bytes(12));
    $probe = $real . DIRECTORY_SEPARATOR . 'probe-' . $token . '.txt';
    if (@file_put_contents($probe, $token) === false) {
        return $real;
    }
    try {
        $path = str_replace(DIRECTORY_SEPARATOR, '/', ltrim(substr($real, strlen($site)), '/\\'));
        $answer = wp_remote_get(site_url('/' . $path . '/probe-' . $token . '.txt'), array('timeout' => 6, 'redirection' => 2, 'sslverify' => false));
    } finally {
        @unlink($probe);
    }
    if (is_wp_error($answer)) {
        set_transient('d24_jobs_files_probe_wait', 1, HOUR_IN_SECONDS);   // serwer nie łączy się sam ze sobą, zostają reguły i losowe nazwy
        return $real;
    }
    if ((int) wp_remote_retrieve_response_code($answer) === 200 && trim((string) wp_remote_retrieve_body($answer)) === $token) {
        throw new RuntimeException('Folder na pliki da się otworzyć z internetu, bo serwer pomija reguły .htaccess. Poproś hosting o folder poza stroną i wpisz go w wp-config.php jako D24_JOBS_FILES_DIR.');
    }
    update_option('d24_jobs_files_probe', md5($real), false);
    return $real;
}

function d24_jobs_dir(string $name): string
{
    $dir = d24_jobs_files_root() . DIRECTORY_SEPARATOR . preg_replace('/[^A-Za-z0-9_-]/', '', $name);
    if (!is_dir($dir) && !@mkdir($dir, 0700) && !is_dir($dir)) {
        throw new RuntimeException('Nie można utworzyć katalogu na pliki.');
    }
    return $dir;
}

function d24_jobs_file_name(string $name): string
{
    $name = sanitize_file_name(basename(str_replace('\\', '/', $name)));
    return function_exists('mb_substr') ? mb_substr($name, -200, null, 'UTF-8') : substr($name, -200);
}

function d24_jobs_register_file(string $order_id, string $storage, string $name, int $size, string $source, string $added_by): bool
{
    global $wpdb;
    return $wpdb->insert(d24_jobs_table('_files'), array(
        'order_id' => $order_id,
        'original_name' => $name,
        'storage_name' => $storage,
        'size' => $size,
        'source' => $source,
        'added_by' => $added_by,
        'created_at' => d24_jobs_now(),
    ), array('%s', '%s', '%s', '%d', '%s', '%s', '%s')) !== false;
}

/** Wywoływane z send-order.php po przyjęciu maila: kopiuje załączniki klienta do zlecenia. */
function d24_jobs_keep_attachments(string $order_id, array $paths, array $names): int
{
    if (!d24_jobs_keep_enabled() || !$paths || !d24_jobs_install()) {
        return 0;
    }
    $dir = d24_jobs_dir($order_id);
    $kept = 0;
    foreach (array_values($paths) as $index => $path) {
        if (!is_file($path)) {
            continue;
        }
        $storage = bin2hex(random_bytes(16)) . '.bin';
        if (!@copy($path, $dir . DIRECTORY_SEPARATOR . $storage)) {
            continue;
        }
        @chmod($dir . DIRECTORY_SEPARATOR . $storage, 0600);
        $name = d24_jobs_file_name((string) ($names[$index] ?? basename($path)));
        if (d24_jobs_register_file($order_id, $storage, $name !== '' ? $name : 'plik', (int) filesize($path), 'klient', 'Klient')) {
            $kept++;
        }
    }
    return $kept;
}

/**
 * Pliki dokłada ten, kto robi zlecenie; do niczyjego — każdy, kto obsługuje zlecenia;
 * osoba, która przed chwilą dodała zlecenie dla kogoś innego, może jeszcze dosłać pliki.
 */
function d24_jobs_can_add_files(array $order, array $user): bool
{
    if (d24_jobs_can_edit($order, $user) || (d24_jobs_unassigned($order) && d24_jobs_can_take($order, $user))) {
        return true;
    }
    $perms = d24_jobs_perms($user);
    if (!$perms['view'] || !$perms['act']) {
        return false;
    }
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT actor_key, created_at FROM ' . d24_jobs_table('_log') . ' WHERE order_id = %s ORDER BY id ASC LIMIT 1', (string) $order['order_id']), ARRAY_A);
    return is_array($row)
        && (string) $row['actor_key'] === d24_jobs_actor_key($user)
        && (d24_jobs_ms(d24_jobs_now()) ?? 0) - (d24_jobs_ms((string) $row['created_at']) ?? 0) <= 7200000;
}

/** Wysyłka w kawałkach: hosting może ograniczać wielkość pojedynczego żądania. */
function d24_jobs_upload_chunk(array $order, array $user, string $upload_id, string $name, int $size, int $offset, string $chunk_path): array
{
    if (!d24_jobs_can_add_files($order, $user)) {
        return d24_jobs_fail('Pliki dodaje osoba, która robi zlecenie.', 403);
    }
    $order_id = (string) $order['order_id'];
    $name = d24_jobs_file_name($name);
    $extension = strtolower((string) pathinfo($name, PATHINFO_EXTENSION));
    if (!preg_match('/\A[a-f0-9]{32}\z/', $upload_id) || $name === '' || !in_array($extension, D24_JOBS_EXTENSIONS, true)) {
        return d24_jobs_fail('Tego typu pliku nie można dodać.');
    }
    $chunk = is_file($chunk_path) ? (int) filesize($chunk_path) : 0;
    if ($size <= 0 || $size > D24_JOBS_MAX_FILE_BYTES) {
        return d24_jobs_fail('Plik może mieć od 1 bajta do 500 MB.');
    }
    if ($chunk <= 0 || $chunk > D24_JOBS_MAX_CHUNK || $offset < 0 || $offset + $chunk > $size) {
        return d24_jobs_fail('Nieprawidłowy fragment pliku.');
    }
    try {
        $part = d24_jobs_dir('_parts') . DIRECTORY_SEPARATOR . hash('sha256', $order_id . '|' . d24_jobs_actor_key($user) . '|' . $upload_id) . '.part';
        $handle = @fopen($part, 'c+b');
        if (!$handle || !flock($handle, LOCK_EX)) {
            return d24_jobs_fail('Nie można zapisać pliku.', 500);
        }
        $have = (int) fstat($handle)['size'];
        if ($offset !== $have) {
            flock($handle, LOCK_UN);
            fclose($handle);
            return d24_jobs_fail('Wznawiam wysyłkę.', 409, array('received' => $have));
        }
        fseek($handle, $offset);
        $source = fopen($chunk_path, 'rb');
        $written = stream_copy_to_stream($source, $handle);
        fclose($source);
        fflush($handle);
        flock($handle, LOCK_UN);
        fclose($handle);
        if ($written !== $chunk) {
            return d24_jobs_fail('Zapisano tylko część fragmentu. Sprawdź miejsce na serwerze.', 500);
        }
        $received = $offset + $chunk;
        if ($received < $size) {
            return d24_jobs_ok('Fragment zapisany.', array('received' => $received, 'done' => false));
        }
        $storage = bin2hex(random_bytes(16)) . '.bin';
        $target = d24_jobs_dir($order_id) . DIRECTORY_SEPARATOR . $storage;
        if (!rename($part, $target)) {
            return d24_jobs_fail('Nie można zapisać pliku.', 500);
        }
        @chmod($target, 0600);
        d24_jobs_register_file($order_id, $storage, $name, $size, 'zespol', (string) $user['display_name']);
        d24_jobs_log($order_id, $user, 'Dodany plik: ' . $name);
        return d24_jobs_ok('Dodany plik ' . $name . '.', array('received' => $received, 'done' => true));
    } catch (RuntimeException $error) {
        return d24_jobs_fail($error->getMessage(), 500);
    }
}

function d24_jobs_file(int $id): ?array
{
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT * FROM ' . d24_jobs_table('_files') . ' WHERE id = %d AND removed_at IS NULL', $id), ARRAY_A);
    return is_array($row) ? $row : null;
}

function d24_jobs_file_path(array $file): string
{
    return d24_jobs_dir((string) $file['order_id']) . DIRECTORY_SEPARATOR . basename((string) $file['storage_name']);
}

function d24_jobs_drop_file(array $file): void
{
    global $wpdb;
    try {
        @unlink(d24_jobs_file_path($file));
    } catch (RuntimeException $ignored) {
        return;
    }
    d24_jobs_thumb_drop((int) $file['id']);
    $wpdb->update(d24_jobs_table('_files'), array('removed_at' => d24_jobs_now()), array('id' => (int) $file['id']), array('%s'), array('%d'));
}

function d24_jobs_remove_file(int $file_id, array $user): array
{
    $file = d24_jobs_file($file_id);
    $order = $file ? drukulator_orders_get((string) $file['order_id']) : null;
    if (!$file || !$order) {
        return d24_jobs_fail('Nie ma takiego pliku.', 404);
    }
    if (!d24_jobs_can_edit($order, $user)) {
        return d24_jobs_fail('Plik usuwa osoba, która robi zlecenie.', 403);
    }
    d24_jobs_drop_file($file);
    d24_jobs_log((string) $file['order_id'], $user, 'Usunięty plik: ' . $file['original_name']);
    return d24_jobs_ok('Plik usunięty.', array('order_id' => (string) $file['order_id']));
}

/**
 * 0.26.42: trwale usuwa zlecenie (np. próbne albo założone omyłkowo): wiersz zamówienia, pliki (też z dysku), historię,
 * numer i wpisy produkcji. Zamówienie ze sklepu jest też odejmowane ze statystyk (przyjęte zapytania, wartość, produkty),
 * a użyty kod rabatowy wraca do puli. Tylko administrator albo osoba z pełnym dostępem do produkcji; nie da się tego cofnąć.
 */
function d24_jobs_purge(array $order, array $user): array
{
    $perms = d24_jobs_perms($user);
    if (!$perms['all']) {
        return d24_jobs_fail('Zlecenie usuwa administrator albo osoba z pełnym dostępem do produkcji.', 403);
    }
    global $wpdb;
    $order_id = (string) $order['order_id'];
    $label = d24_jobs_numbers(array($order_id))[$order_id] ?? $order_id;

    // Najpierw samo zamówienie: gdy się nie uda, nic innego nie zostaje ruszone.
    if ($wpdb->delete(drukulator_orders_table_name(), array('order_id' => $order_id), array('%s')) === false) {
        return d24_jobs_fail('Nie udało się usunąć zlecenia z bazy. Spróbuj ponownie.', 500);
    }

    $counted = false;
    $analytics = dirname(__DIR__) . '/analytics-v2-lib.php';
    if (is_file($analytics)) {
        require_once $analytics;
        $counted = d24_analytics_forget_order($order_id, $order);
    }
    $promo_lib = dirname(__DIR__) . '/promo-lib.php';
    if ((string) ($order['promo_code'] ?? '') !== '' && (float) ($order['discount'] ?? 0) > 0 && is_file($promo_lib)) {
        require_once $promo_lib;
        $promo = d24_promo_find_by_code((string) $order['promo_code']);
        if ($promo) {
            d24_promo_release((int) $promo['id'], (float) $order['discount']);
        }
    }

    foreach ((array) $wpdb->get_results($wpdb->prepare('SELECT * FROM ' . d24_jobs_table('_files') . ' WHERE order_id = %s', $order_id), ARRAY_A) as $file) {
        d24_jobs_drop_file($file);
    }
    try {
        $dir = d24_jobs_files_root() . DIRECTORY_SEPARATOR . preg_replace('/[^A-Za-z0-9_-]/', '', $order_id);
        if (is_dir($dir)) {
            @rmdir($dir);
        }
    } catch (RuntimeException $ignored) {
        // Brak katalogu na pliki nie blokuje usuwania.
    }
    foreach (array('_files', '_log', '_numbers', 's') as $suffix) {
        $wpdb->delete(d24_jobs_table($suffix), array('order_id' => $order_id), array('%s'));
    }
    if (d24_production_install()) {
        $wpdb->delete(d24_production_events_table(), array('order_id' => $order_id), array('%s'));
    }

    $monitor = dirname(__DIR__) . '/monitoring-lib.php';
    if (is_file($monitor)) {
        require_once $monitor;
        if (function_exists('d24_monitor_log')) {
            d24_monitor_log('order_deleted', 'info', 'Usunięto zlecenie z panelu produkcji', $order_id, array(
                'staff' => (string) ($user['username'] ?? ''), 'note' => $counted ? 'odjęte ze statystyk' : 'nie było w statystykach',
            ));
        }
    }
    return d24_jobs_ok('Zlecenie ' . $label . ' usunięte na stałe' . ($counted ? ' i odjęte ze statystyk.' : '. Nie było policzone w statystykach sklepu.'), array('order_id' => $order_id, 'counted' => $counted));
}

/**
 * Usuwa kilka zleceń naraz (zaznaczone na tablicy albo w archiwum). Każde idzie przez d24_jobs_purge, więc dostaje
 * te same zabezpieczenia i to samo odejmowanie od statystyk; jedno nieudane nie wstrzymuje reszty.
 */
function d24_jobs_purge_many(array $ids, array $user): array
{
    if (!d24_jobs_perms($user)['all']) {
        return d24_jobs_fail('Zlecenia usuwa administrator albo osoba z pełnym dostępem do produkcji.', 403);
    }
    $clean = array();
    foreach ($ids as $id) {
        if (is_string($id) && $id !== '' && strlen($id) <= 80) {
            $clean[$id] = $id;
        }
    }
    $clean = array_values($clean);
    if (!$clean) {
        return d24_jobs_fail('Nie zaznaczono żadnego zlecenia.', 400);
    }
    if (count($clean) > 200) {
        return d24_jobs_fail('Naraz można usunąć najwyżej 200 zleceń.', 400);
    }
    $removed = array();
    $counted = 0;
    $missing = 0;
    $failed = 0;
    foreach ($clean as $id) {
        $order = drukulator_orders_get($id);
        if (!$order) {
            $missing++;
            continue;
        }
        $result = d24_jobs_purge($order, $user);
        if ($result[0]) {
            $removed[] = $id;
            $counted += !empty($result[3]['counted']) ? 1 : 0;
        } else {
            $failed++;
        }
    }
    if (!$removed) {
        return $failed
            ? d24_jobs_fail('Nie udało się usunąć zaznaczonych zleceń. Spróbuj ponownie.', 500)
            : d24_jobs_fail('Nie znaleziono zaznaczonych zleceń (mogły już zostać usunięte).', 404);
    }
    $n = count($removed);
    $last = $n % 10;
    $tens = $n % 100;
    $word = $n === 1 ? 'zlecenie' : (($last >= 2 && $last <= 4 && ($tens < 12 || $tens > 14)) ? 'zlecenia' : 'zleceń');
    $message = 'Usunięto na stałe ' . $n . ' ' . $word . '. Odjęto ze statystyk sklepu: ' . $counted . '.';
    if ($failed) {
        $message .= ' Nie udało się usunąć: ' . $failed . '. Spróbuj jeszcze raz.';
    }
    if ($missing) {
        $message .= ' Już nie istniało: ' . $missing . '.';
    }
    return d24_jobs_ok($message, array('removed' => $removed, 'counted' => $counted, 'failed' => $failed));
}

/** Usuwa pliki 30 dni po wydaniu/anulowaniu oraz porzucone wysyłki. */
function d24_jobs_cleanup(): void
{
    global $wpdb;
    // Dziennik zmian zawiera dane klientów — trzymamy go tak długo jak same zlecenia.
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_jobs_table('_log') . ' WHERE created_at < %s', d24_jobs_days_ago(DRUKULATOR_ORDERS_RETENTION_MONTHS * 30)));
    d24_jobs_folders_prune();
    // Numery skasowanych zleceń.
    $wpdb->query('DELETE FROM ' . d24_jobs_table('_numbers') . ' WHERE order_id NOT IN (SELECT order_id FROM ' . drukulator_orders_table_name() . ')');
    $limit = d24_jobs_days_ago(D24_JOBS_FILE_KEEP_DAYS);
    $files = (array) $wpdb->get_results('SELECT * FROM ' . d24_jobs_table('_files') . ' WHERE removed_at IS NULL ORDER BY id ASC LIMIT 500', ARRAY_A);
    foreach ($files as $file) {
        $order = drukulator_orders_get((string) $file['order_id']);
        if (!$order) {
            $expired = (string) $file['created_at'] < $limit;
        } else {
            $job = d24_jobs_row((string) $file['order_id']);
            $stage = d24_jobs_stage($order, $job);
            $closed_at = $stage === 'done' && $job && !empty($job['released_at']) ? (string) $job['released_at'] : (string) $order['updated_at'];
            $expired = ($stage === 'done' || $stage === 'cancelled') && $closed_at < $limit;
        }
        if ($expired) {
            d24_jobs_drop_file($file);
        }
    }
    try {
        foreach (glob(d24_jobs_dir('_parts') . DIRECTORY_SEPARATOR . '*.part') ?: array() as $part) {
            if (filemtime($part) < time() - 86400) {
                @unlink($part);
            }
        }
    } catch (RuntimeException $ignored) {
        // Brak katalogu na pliki nie blokuje tablicy.
    }
}
