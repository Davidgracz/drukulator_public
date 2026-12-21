<?php
/**
 * Druk24 Wizualki — wizualizacje do akceptacji przez klienta.
 *
 * Pracownik przygotowuje wizualizację (np. koszulki z nadrukiem) w aplikacji wizualki/, wysyła ją klientowi
 * mailem z linkiem, a klient na stronie wizualka.php klika „Wszystko OK” albo opisuje poprawki.
 * Odpowiedź wraca do biura mailem i na listę w aplikacji.
 *
 * Tabele: drukulator_proofs (jedna wizualizacja = jeden klient) i drukulator_proof_versions
 * (kolejne wersje; plik JPG, opis edytora, wysyłka i odpowiedź klienta).
 * Pliki leżą poza stroną, w podfolderze „wizualki” katalogu na pliki zleceń (d24_jobs_files_root()).
 */

declare(strict_types=1);

if (!defined('ABSPATH')) {
    exit;
}

require_once __DIR__ . '/mail-audit-lib.php';
require_once __DIR__ . '/produkcja/lib.php';

const D24_PROOFS_DB_VERSION = '1.3';
const D24_PROOFS_PERMISSION = 'proofs_manage';
const D24_PROOFS_MAX_IMAGE_BYTES = 12582912;   // 12 MB na jeden JPG
const D24_PROOFS_MAX_SPEC_BYTES = 3500000;     // opis edytora wraz z wgranymi grafikami (starsze serwery MySQL mają pakiet 4 MB)
const D24_PROOFS_KEEP_SPEC_VERSIONS = 3;       // starsze wersje tracą opis edytora (zostaje sam obraz)
const D24_PROOFS_KEEP_DAYS = 365;              // od ostatniej zmiany
const D24_PROOFS_MAX_RESPONSES = 10;           // tyle razy klient może zmienić odpowiedź na jedną wersję
const D24_PROOFS_MAX_EXTRAS = 7;               // obrazów dodatkowych w jednej wysyłce (razem z głównym: 8)
const D24_PROOFS_MAX_PAGES = 8;                // stron w edytorze = obrazów w wysyłce (strona 1 jest obrazem głównym)
const D24_PROOFS_MAX_SET_BYTES = 20971520;     // wszystkie obrazy jednej wysyłki razem (idą w załącznikach maila)
const D24_PROOFS_ORDER_IMAGE_MAX = 41943040;   // grafiki ze zlecenia większe niż 40 MB nie trafiają do edytora

function d24_proofs_table(): string
{
    global $wpdb;
    return $wpdb->prefix . 'drukulator_proofs';
}

function d24_proofs_versions_table(): string
{
    global $wpdb;
    return $wpdb->prefix . 'drukulator_proof_versions';
}

function d24_proofs_images_table(): string
{
    global $wpdb;
    return $wpdb->prefix . 'drukulator_proof_images';
}

function d24_proofs_has_column(string $table, string $column): bool
{
    global $wpdb;
    return (bool) $wpdb->get_var($wpdb->prepare("SHOW COLUMNS FROM {$table} LIKE %s", $column));
}

function d24_proofs_install(): bool
{
    if ((string) get_option('d24_proofs_db_version', '') === D24_PROOFS_DB_VERSION) {
        return true;
    }
    global $wpdb;
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    $charset = $wpdb->get_charset_collate();
    $proofs = d24_proofs_table();
    $versions = d24_proofs_versions_table();
    $images = d24_proofs_images_table();
    dbDelta("CREATE TABLE {$proofs} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        token char(32) NOT NULL,
        title varchar(190) NOT NULL DEFAULT '',
        customer_name varchar(120) NOT NULL DEFAULT '',
        customer_email varchar(190) NOT NULL DEFAULT '',
        order_ref varchar(64) NOT NULL DEFAULT '',
        order_id varchar(64) NOT NULL DEFAULT '',
        kind varchar(16) NOT NULL DEFAULT 'tshirt',
        status varchar(12) NOT NULL DEFAULT 'draft',
        version int(10) unsigned NOT NULL DEFAULT 0,
        unseen tinyint(1) NOT NULL DEFAULT 0,
        created_by varchar(120) NOT NULL DEFAULT '',
        created_at datetime NOT NULL,
        updated_at datetime NOT NULL,
        sent_at datetime NULL DEFAULT NULL,
        responded_at datetime NULL DEFAULT NULL,
        PRIMARY KEY  (id),
        UNIQUE KEY token (token),
        KEY updated_at (updated_at),
        KEY status (status),
        KEY order_id (order_id)
    ) {$charset};");
    dbDelta("CREATE TABLE {$versions} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        proof_id bigint(20) unsigned NOT NULL,
        version int(10) unsigned NOT NULL,
        file varchar(64) NOT NULL DEFAULT '',
        bytes int(10) unsigned NOT NULL DEFAULT 0,
        width int(10) unsigned NOT NULL DEFAULT 0,
        height int(10) unsigned NOT NULL DEFAULT 0,
        spec longtext NULL,
        subject varchar(190) NOT NULL DEFAULT '',
        message text NULL,
        created_by varchar(120) NOT NULL DEFAULT '',
        created_at datetime NOT NULL,
        sent_at datetime NULL DEFAULT NULL,
        send_count int(10) unsigned NOT NULL DEFAULT 0,
        response varchar(10) NOT NULL DEFAULT '',
        response_comment text NULL,
        response_name varchar(120) NOT NULL DEFAULT '',
        responded_at datetime NULL DEFAULT NULL,
        response_log longtext NULL,
        PRIMARY KEY  (id),
        UNIQUE KEY proof_version (proof_id,version)
    ) {$charset};");
    // Obrazy dodatkowe wersji (zestaw wysyłany klientowi jednym mailem); obraz główny zostaje w tabeli wersji.
    dbDelta("CREATE TABLE {$images} (
        id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
        proof_id bigint(20) unsigned NOT NULL,
        version int(10) unsigned NOT NULL,
        pos int(10) unsigned NOT NULL DEFAULT 0,
        file varchar(64) NOT NULL DEFAULT '',
        bytes int(10) unsigned NOT NULL DEFAULT 0,
        width int(10) unsigned NOT NULL DEFAULT 0,
        height int(10) unsigned NOT NULL DEFAULT 0,
        label varchar(120) NOT NULL DEFAULT '',
        source_proof bigint(20) unsigned NOT NULL DEFAULT 0,
        page int(10) unsigned NOT NULL DEFAULT 0,
        created_by varchar(120) NOT NULL DEFAULT '',
        created_at datetime NOT NULL,
        PRIMARY KEY  (id),
        KEY proof_version (proof_id,version)
    ) {$charset};");
    // page: 0 = obraz dodany ręcznie (plik albo inna wizualizacja), 2 i więcej = strona narysowana w edytorze (strona 1 to obraz główny)
    if (!d24_proofs_has_column($images, 'page')) {
        $wpdb->query("ALTER TABLE {$images} ADD COLUMN page int(10) unsigned NOT NULL DEFAULT 0");
    }
    foreach (array($proofs, $versions, $images) as $table) {
        if ($wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $table)) !== $table) {
            return false;
        }
    }
    if (!d24_proofs_has_column($images, 'page')) {
        return false;
    }
    update_option('d24_proofs_db_version', D24_PROOFS_DB_VERSION, false);
    return true;
}

/** Wynik operacji: [powodzenie, komunikat, kod HTTP, dodatkowe pola]. */
function d24_proofs_result(bool $ok, string $message, int $code = 200, array $extra = array()): array
{
    return array($ok, $message, $code, $extra);
}

function d24_proofs_can(?array $user): bool
{
    return is_array($user) && (!empty($user['is_admin']) || in_array(D24_PROOFS_PERMISSION, (array) ($user['permissions'] ?? array()), true));
}

function d24_proofs_now(): string
{
    return gmdate('Y-m-d H:i:s');
}

/** Czas z bazy (UTC) → ISO dla przeglądarki. */
function d24_proofs_iso($utc): ?string
{
    $utc = (string) $utc;
    return $utc === '' ? null : str_replace(' ', 'T', $utc) . 'Z';
}

/** Czas z bazy (UTC) → „2.12.2026 14:05” w czasie strony. */
function d24_proofs_local($utc): string
{
    $ts = strtotime((string) $utc . ' UTC');
    return $ts ? (string) wp_date('j.m.Y H:i', $ts) : '';
}

function d24_proofs_clean_text($value, int $max): string
{
    $text = is_scalar($value) ? sanitize_text_field((string) $value) : '';
    return function_exists('mb_substr') ? mb_substr($text, 0, $max) : substr($text, 0, $max);
}

function d24_proofs_clean_multiline($value, int $max): string
{
    $text = is_scalar($value) ? sanitize_textarea_field((string) $value) : '';
    $text = str_replace("\r\n", "\n", $text);
    return function_exists('mb_substr') ? mb_substr($text, 0, $max) : substr($text, 0, $max);
}

function d24_proofs_dir(): string
{
    $dir = d24_jobs_files_root() . DIRECTORY_SEPARATOR . 'wizualki';
    if (!is_dir($dir) && !@mkdir($dir, 0700, true) && !is_dir($dir)) {
        throw new RuntimeException('Serwer nie pozwala zapisać wizualizacji. Sprawdź ustawienie folderu na pliki zleceń (D24_JOBS_FILES_DIR).');
    }
    return $dir;
}

function d24_proofs_file_path(array $version): string
{
    $name = (string) ($version['file'] ?? '');
    return preg_match('/^[a-f0-9]{32}\.jpg$/', $name) ? d24_proofs_dir() . DIRECTORY_SEPARATOR . $name : '';
}

function d24_proofs_drop_file(array $version): void
{
    try {
        $path = d24_proofs_file_path($version);
        if ($path !== '' && is_file($path)) {
            @unlink($path);
        }
    } catch (RuntimeException $ignored) {
        // brak folderu = brak plików do usunięcia
    }
}

/** Sprawdza, czy plik to rozsądny JPG. Zwraca [szerokość, wysokość] albo rzuca InvalidArgumentException z komunikatem dla człowieka. */
function d24_proofs_check_image(string $path): array
{
    $bytes = is_file($path) ? (int) filesize($path) : 0;
    if ($bytes < 1000) {
        throw new InvalidArgumentException('Nie odebrano obrazu wizualizacji.');
    }
    if ($bytes > D24_PROOFS_MAX_IMAGE_BYTES) {
        throw new InvalidArgumentException('Obraz jest za duży (limit 12 MB).');
    }
    $head = (string) file_get_contents($path, false, null, 0, 3);
    $info = $head === "\xFF\xD8\xFF" ? @getimagesize($path) : false;
    if (!$info || (int) $info[2] !== IMAGETYPE_JPEG) {
        throw new InvalidArgumentException('Obraz musi być plikiem JPG.');
    }
    [$w, $h] = array((int) $info[0], (int) $info[1]);
    if ($w < 500 || $h < 300 || $w > 8000 || $h > 8000) {
        throw new InvalidArgumentException('Obraz ma nietypowy rozmiar (od 500×300 do 8000×8000 pikseli).');
    }
    return array($w, $h);
}

function d24_proofs_get(int $id): ?array
{
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT * FROM ' . d24_proofs_table() . ' WHERE id = %d', $id), ARRAY_A);
    return is_array($row) ? $row : null;
}

function d24_proofs_by_token(string $token): ?array
{
    if (!preg_match('/^[a-f0-9]{32}$/', $token)) {
        return null;
    }
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT * FROM ' . d24_proofs_table() . ' WHERE token = %s', $token), ARRAY_A);
    return is_array($row) ? $row : null;
}

function d24_proofs_version_row(int $proof_id, int $version): ?array
{
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT * FROM ' . d24_proofs_versions_table() . ' WHERE proof_id = %d AND version = %d', $proof_id, $version), ARRAY_A);
    return is_array($row) ? $row : null;
}

/* ---------- zestaw obrazów jednej wysyłki: obraz główny + obrazy dodatkowe ---------- */

/** „2 obrazy”, „5 obrazów” — liczba z poprawną odmianą. */
function d24_proofs_images_word(int $n): string
{
    $few = $n % 10 >= 2 && $n % 10 <= 4 && ($n % 100 < 12 || $n % 100 > 14);
    return $n . ' ' . ($n === 1 ? 'obraz' : ($few ? 'obrazy' : 'obrazów'));
}

/** Kolejność obrazów dodatkowych: najpierw strony z edytora (strona 2, 3…), potem dodane ręcznie, każde w kolejności dodawania. */
function d24_proofs_extras_order(): string
{
    return 'ORDER BY (page = 0) ASC, page ASC, pos ASC, id ASC';
}

/** Obrazy dodatkowe wersji: strony z edytora, potem dodane ręcznie. */
function d24_proofs_extras(int $proof_id, int $version): array
{
    global $wpdb;
    return (array) $wpdb->get_results($wpdb->prepare('SELECT * FROM ' . d24_proofs_images_table() . ' WHERE proof_id = %d AND version = %d ' . d24_proofs_extras_order(), $proof_id, $version), ARRAY_A);
}

function d24_proofs_extra_row(int $proof_id, int $image_id): ?array
{
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare('SELECT * FROM ' . d24_proofs_images_table() . ' WHERE proof_id = %d AND id = %d', $proof_id, $image_id), ARRAY_A);
    return is_array($row) ? $row : null;
}

function d24_proofs_set_bytes(array $version, array $extras): int
{
    return (int) $version['bytes'] + array_sum(array_map(static fn(array $e): int => (int) $e['bytes'], $extras));
}

function d24_proofs_extra_insert(int $proof_id, int $version, string $stored, int $bytes, int $width, int $height, string $label, int $source, string $author, int $page = 0): int
{
    global $wpdb;
    $pos = (int) $wpdb->get_var($wpdb->prepare('SELECT COALESCE(MAX(pos), 0) + 1 FROM ' . d24_proofs_images_table() . ' WHERE proof_id = %d AND version = %d', $proof_id, $version));
    $ok = $wpdb->insert(d24_proofs_images_table(), array(
        'proof_id' => $proof_id, 'version' => $version, 'pos' => $pos, 'file' => $stored, 'bytes' => $bytes, 'width' => $width, 'height' => $height,
        'label' => d24_proofs_clean_text($label, 120), 'source_proof' => $source, 'page' => $page, 'created_by' => $author, 'created_at' => d24_proofs_now(),
    ), array('%d', '%d', '%d', '%s', '%d', '%d', '%d', '%s', '%d', '%d', '%s', '%s'));
    return $ok ? (int) $wpdb->insert_id : 0;
}

/**
 * Nowa wersja dziedziczy zestaw poprzedniej (pliki są kopiowane, więc każda wersja ma własne).
 * $skip_pages: pomija strony z edytora, bo aplikacja zaraz wgra je od nowa z poprawionego opisu.
 */
function d24_proofs_copy_extras(int $proof_id, int $from_version, int $to_version, bool $skip_pages = false): void
{
    try {
        $dir = d24_proofs_dir();
    } catch (RuntimeException $error) {
        return;
    }
    foreach (d24_proofs_extras($proof_id, $from_version) as $row) {
        if ($skip_pages && (int) $row['page'] > 0) {
            continue;
        }
        $source = d24_proofs_file_path($row);
        if ($source === '' || !is_file($source)) {
            continue;
        }
        $stored = bin2hex(random_bytes(16)) . '.jpg';
        if (!@copy($source, $dir . DIRECTORY_SEPARATOR . $stored)) {
            continue;
        }
        @chmod($dir . DIRECTORY_SEPARATOR . $stored, 0600);
        d24_proofs_extra_insert($proof_id, $to_version, $stored, (int) $row['bytes'], (int) $row['width'], (int) $row['height'], (string) $row['label'], (int) $row['source_proof'], (string) $row['created_by'], (int) $row['page']);
    }
}

/** Usuwa z wersji strony narysowane w edytorze (obrazy ręczne zostają). */
function d24_proofs_drop_pages(int $proof_id, int $version): void
{
    global $wpdb;
    foreach (d24_proofs_extras($proof_id, $version) as $row) {
        if ((int) $row['page'] > 0) {
            $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_proofs_images_table() . ' WHERE id = %d', (int) $row['id']));
            d24_proofs_drop_file($row);
        }
    }
}

/** Zestaw można zmieniać, dopóki klient nie odpowiedział na wersję. Zwraca [wizualizacja, wersja, obrazy dodatkowe, błąd]. */
function d24_proofs_set_context(int $id): array
{
    $proof = d24_proofs_get($id);
    if (!$proof) {
        return array(null, null, array(), d24_proofs_result(false, 'Nie znaleziono wizualizacji.', 404));
    }
    $version = d24_proofs_version_row($id, (int) $proof['version']);
    if (!$version) {
        return array($proof, null, array(), d24_proofs_result(false, 'Ta wizualizacja nie ma jeszcze żadnej wersji.', 422));
    }
    if ((string) $version['response'] !== '') {
        return array($proof, $version, array(), d24_proofs_result(false, 'Klient już odpowiedział na tę wersję. Zapisz nową wersję (Popraw), żeby zmienić zestaw obrazów.', 409));
    }
    return array($proof, $version, d24_proofs_extras($id, (int) $version['version']), null);
}

/** Sprawdza limity zestawu przed dodaniem obrazu o danym rozmiarze; zwraca wynik z błędem albo null. */
function d24_proofs_set_limits(array $version, array $extras, int $bytes): ?array
{
    if (count($extras) >= D24_PROOFS_MAX_EXTRAS) {
        return d24_proofs_result(false, 'W jednej wysyłce może być najwyżej ' . d24_proofs_images_word(D24_PROOFS_MAX_EXTRAS + 1) . '.', 422);
    }
    if (d24_proofs_set_bytes($version, $extras) + $bytes > D24_PROOFS_MAX_SET_BYTES) {
        return d24_proofs_result(false, 'Obrazy tej wysyłki ważyłyby razem za dużo (limit ' . (int) (D24_PROOFS_MAX_SET_BYTES / 1048576) . ' MB, bo idą w załącznikach maila).', 413);
    }
    return null;
}

/**
 * Dodaje do wysyłki kolejny obraz (JPG przygotowany przez aplikację).
 * $page >= 2: obraz jest stroną narysowaną w edytorze; ponowny zapis tej samej strony zastępuje poprzedni obraz.
 */
function d24_proofs_extra_add(int $id, string $image_path, string $label, array $user, int $page = 0): array
{
    if ($page !== 0 && ($page < 2 || $page > D24_PROOFS_MAX_PAGES)) {
        return d24_proofs_result(false, 'Strona z edytora ma numer od 2 do ' . D24_PROOFS_MAX_PAGES . '.', 422);
    }
    [$proof, $version, $extras, $error] = d24_proofs_set_context($id);
    if ($error) {
        return $error;
    }
    $replaced = array();
    if ($page > 0) {
        $replaced = array_values(array_filter($extras, static fn(array $e): bool => (int) $e['page'] === $page));
        $extras = array_values(array_filter($extras, static fn(array $e): bool => (int) $e['page'] !== $page));
    }
    try {
        [$width, $height] = d24_proofs_check_image($image_path);
    } catch (InvalidArgumentException $failure) {
        return d24_proofs_result(false, $failure->getMessage(), 422);
    }
    $bytes = (int) filesize($image_path);
    if ($limit = d24_proofs_set_limits($version, $extras, $bytes)) {
        return $limit;
    }
    $stored = bin2hex(random_bytes(16)) . '.jpg';
    $target = d24_proofs_dir() . DIRECTORY_SEPARATOR . $stored;
    $moved = is_uploaded_file($image_path) ? move_uploaded_file($image_path, $target) : copy($image_path, $target);
    if (!$moved) {
        throw new RuntimeException('Nie udało się zapisać obrazu na serwerze.');
    }
    @chmod($target, 0600);
    $author = d24_proofs_clean_text($user['display_name'] ?? '', 120);
    if ($page > 0 && trim($label) === '') {
        $label = 'Strona ' . $page;
    }
    if (!d24_proofs_extra_insert($id, (int) $version['version'], $stored, $bytes, $width, $height, $label, 0, $author, $page)) {
        d24_proofs_drop_file(array('file' => $stored));
        throw new RuntimeException('Nie udało się zapisać obrazu w bazie.');
    }
    global $wpdb;
    foreach ($replaced as $old) {
        $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_proofs_images_table() . ' WHERE id = %d', (int) $old['id']));
        d24_proofs_drop_file($old);
    }
    return d24_proofs_result(true, ($page > 0 ? 'Zapisano stronę ' . $page . ' w wysyłce' : 'Dodano obraz do wysyłki') . ' (razem: ' . d24_proofs_images_word(count($extras) + 2) . ').', 200, array('images' => count($extras) + 2));
}

/** Dołącza do wysyłki aktualny obraz innej wizualizacji (np. zrobionej w edytorze). Kopia, więc późniejsze zmiany tamtej nic tu nie zmieniają. */
function d24_proofs_extra_attach(int $id, int $from_id, array $user): array
{
    [$proof, $version, $extras, $error] = d24_proofs_set_context($id);
    if ($error) {
        return $error;
    }
    if ($from_id === $id) {
        return d24_proofs_result(false, 'Nie można dołączyć wizualizacji do samej siebie.', 422);
    }
    $source = d24_proofs_get($from_id);
    $source_version = $source ? d24_proofs_version_row($from_id, (int) $source['version']) : null;
    if (!$source || !$source_version) {
        return d24_proofs_result(false, 'Nie znaleziono wizualizacji do dołączenia.', 404);
    }
    $path = d24_proofs_file_path($source_version);
    if ($path === '' || !is_file($path)) {
        return d24_proofs_result(false, 'Nie ma pliku tamtej wizualizacji na serwerze.', 410);
    }
    if ($limit = d24_proofs_set_limits($version, $extras, (int) $source_version['bytes'])) {
        return $limit;
    }
    $stored = bin2hex(random_bytes(16)) . '.jpg';
    $target = d24_proofs_dir() . DIRECTORY_SEPARATOR . $stored;
    if (!@copy($path, $target)) {
        throw new RuntimeException('Nie udało się zapisać obrazu na serwerze.');
    }
    @chmod($target, 0600);
    $author = d24_proofs_clean_text($user['display_name'] ?? '', 120);
    if (!d24_proofs_extra_insert($id, (int) $version['version'], $stored, (int) $source_version['bytes'], (int) $source_version['width'], (int) $source_version['height'], (string) $source['title'], $from_id, $author)) {
        d24_proofs_drop_file(array('file' => $stored));
        throw new RuntimeException('Nie udało się zapisać obrazu w bazie.');
    }
    return d24_proofs_result(true, 'Dołączono „' . (string) $source['title'] . '” (razem: ' . d24_proofs_images_word(count($extras) + 2) . ').', 200, array('images' => count($extras) + 2));
}

function d24_proofs_extra_remove(int $id, int $image_id, array $user): array
{
    [$proof, $version, $extras, $error] = d24_proofs_set_context($id);
    if ($error) {
        return $error;
    }
    $row = d24_proofs_extra_row($id, $image_id);
    if (!$row || (int) $row['version'] !== (int) $version['version']) {
        return d24_proofs_result(false, 'Nie ma takiego obrazu w tej wysyłce.', 404);
    }
    global $wpdb;
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_proofs_images_table() . ' WHERE id = %d', $image_id));
    d24_proofs_drop_file($row);
    return d24_proofs_result(true, 'Usunięto obraz z wysyłki (razem: ' . d24_proofs_images_word(count($extras)) . ').', 200, array('images' => count($extras)));
}

function d24_proofs_url(array $proof, string $query = ''): string
{
    return home_url('/' . basename(__DIR__) . '/wizualka.php?t=' . (string) $proof['token'] . $query);
}

function d24_proofs_status_label(string $status): string
{
    return array('draft' => 'Szkic', 'sent' => 'Czeka na klienta', 'approved' => 'Zaakceptowana', 'changes' => 'Klient prosi o poprawki')[$status] ?? $status;
}

function d24_proofs_log(array $version): array
{
    $log = json_decode((string) ($version['response_log'] ?? ''), true);
    return is_array($log) ? array_values(array_filter($log, 'is_array')) : array();
}

/** Skrót wizualizacji na listę w aplikacji. */
function d24_proofs_summary(array $row): array
{
    return array(
        'id' => (int) $row['id'],
        'title' => (string) $row['title'],
        'customer_name' => (string) $row['customer_name'],
        'customer_email' => (string) $row['customer_email'],
        'order_ref' => (string) $row['order_ref'],
        'order_id' => (string) ($row['order_id'] ?? ''),
        'kind' => (string) $row['kind'],
        'status' => (string) $row['status'],
        'version' => (int) $row['version'],
        'unseen' => (int) $row['unseen'] === 1,
        'created_by' => (string) $row['created_by'],
        'updated_at' => d24_proofs_iso($row['updated_at']),
        'sent_at' => d24_proofs_iso($row['sent_at'] ?? ''),
        'responded_at' => d24_proofs_iso($row['responded_at'] ?? ''),
        'token' => (string) $row['token'],
    );
}

function d24_proofs_list(): array
{
    global $wpdb;
    $rows = (array) $wpdb->get_results('SELECT * FROM ' . d24_proofs_table() . ' ORDER BY updated_at DESC, id DESC LIMIT 300', ARRAY_A);
    return array_map('d24_proofs_summary', $rows);
}

function d24_proofs_unseen_count(): int
{
    global $wpdb;
    return (int) $wpdb->get_var('SELECT COUNT(*) FROM ' . d24_proofs_table() . ' WHERE unseen = 1');
}

/* ---------- powiązanie ze zleceniami z Produkcji ---------- */

/** Czy konto ma też wgląd w zlecenia (uprawnienie Produkcji „orders_view”). */
function d24_proofs_can_orders(?array $user): bool
{
    return is_array($user) && d24_jobs_perms($user)['view'];
}

/** Zlecenie z Produkcji (z plikami) albo null, gdy go nie ma. */
function d24_proofs_order_get(string $order_id, array $user): ?array
{
    if ($order_id === '' || !d24_jobs_install()) {
        return null;
    }
    $job = d24_jobs_detail($order_id, $user);
    return is_array($job) ? $job : null;
}

/** Skrót zlecenia dla edytora i listy wyboru. */
function d24_proofs_order_card(array $job): array
{
    return array(
        'id' => (string) $job['id'],
        'number' => (string) ($job['number'] ?? ''),
        'title' => (string) ($job['display_title'] ?? ''),
        'customer_name' => (string) ($job['customer_name'] ?? ''),
        'customer_email' => (string) ($job['customer_email'] ?? ''),
        'stage' => (string) ($job['stage'] ?? ''),
        'files' => (int) ($job['files_count'] ?? 0),
    );
}

/** Typ obrazu po rozszerzeniu pliku; pusty, gdy przeglądarka takiego pliku w edytorze nie pokaże (PDF, AI, PSD, TIFF…). */
function d24_proofs_image_type(string $name): string
{
    $ext = strtolower((string) pathinfo($name, PATHINFO_EXTENSION));
    return array('png' => 'image/png', 'jpg' => 'image/jpeg', 'jpeg' => 'image/jpeg', 'webp' => 'image/webp', 'gif' => 'image/gif', 'svg' => 'image/svg+xml')[$ext] ?? '';
}

/** Pliki zlecenia z oznaczeniem, które da się wstawić do edytora. */
function d24_proofs_order_files(array $job): array
{
    $out = array();
    foreach ((array) ($job['files'] ?? array()) as $file) {
        $name = (string) $file['name'];
        $size = (int) $file['size'];
        $type = d24_proofs_image_type($name);
        $reason = $type === '' ? 'format' : ($size > D24_PROOFS_ORDER_IMAGE_MAX ? 'size' : '');
        $out[] = array(
            'id' => (int) $file['id'],
            'name' => $name,
            'size' => $size,
            'source' => (string) ($file['source'] ?? ''),
            'image' => $reason === '',
            'reason' => $reason,
        );
    }
    return $out;
}

/** Lista zleceń do wyboru: otwarte na tablicy, a po wpisaniu frazy także zakończone. */
function d24_proofs_orders_search(array $user, string $query): array
{
    if (!d24_jobs_install()) {
        return array();
    }
    $needle = function_exists('mb_strtolower') ? mb_strtolower(trim($query), 'UTF-8') : strtolower(trim($query));
    $jobs = d24_jobs_board($user);
    if ($needle !== '') {
        $jobs = array_values(array_filter($jobs, static function (array $job) use ($needle): bool {
            $hay = implode(' ', array((string) ($job['number'] ?? ''), (string) ($job['display_title'] ?? ''), (string) ($job['customer_name'] ?? ''), (string) ($job['customer_email'] ?? ''), (string) $job['id']));
            return strpos(function_exists('mb_strtolower') ? mb_strtolower($hay, 'UTF-8') : strtolower($hay), $needle) !== false;
        }));
    }
    usort($jobs, static fn(array $a, array $b): int => (int) ($b['created'] ?? 0) <=> (int) ($a['created'] ?? 0));
    $jobs = array_slice($jobs, 0, 40);
    if ($needle !== '' && count($jobs) < 40) {
        $seen = array_flip(array_map(static fn(array $job): string => (string) $job['id'], $jobs));
        foreach (d24_jobs_archive($user, trim($query)) as $job) {
            if (!isset($seen[(string) $job['id']]) && count($jobs) < 40) {
                $jobs[] = $job;
            }
        }
    }
    return array_map('d24_proofs_order_card', $jobs);
}

/** Plik zlecenia (id z listy plików Produkcji) razem ze ścieżką na dysku; null, gdy go nie ma. */
function d24_proofs_order_file(int $file_id): ?array
{
    if ($file_id <= 0 || !d24_jobs_install()) {
        return null;
    }
    $file = d24_jobs_file($file_id);
    if (!$file) {
        return null;
    }
    try {
        $path = d24_jobs_file_path($file);
    } catch (RuntimeException $error) {
        return null;
    }
    return is_file($path) ? array('path' => $path, 'name' => (string) $file['original_name'], 'order_id' => (string) $file['order_id']) : null;
}

/** Typ obrazu po samej zawartości pliku (rozszerzenie można podrobić); pusty, gdy to nie obraz obsługiwany w edytorze. */
function d24_proofs_sniff_image(string $path): string
{
    $head = (string) @file_get_contents($path, false, null, 0, 2048);
    if (strncmp($head, "\x89PNG\r\n\x1a\n", 8) === 0) {
        return 'image/png';
    }
    if (strncmp($head, "\xFF\xD8\xFF", 3) === 0) {
        return 'image/jpeg';
    }
    if (strncmp($head, 'GIF8', 4) === 0) {
        return 'image/gif';
    }
    if (strlen($head) >= 12 && substr($head, 0, 4) === 'RIFF' && substr($head, 8, 4) === 'WEBP') {
        return 'image/webp';
    }
    if (stripos(ltrim($head, "\xEF\xBB\xBF \t\r\n"), '<') === 0 && stripos($head, '<svg') !== false) {
        return 'image/svg+xml';
    }
    return '';
}

/** Obrót zapisany w EXIF JPG (1 = bez obrotu); aparat telefonu często zapisuje zdjęcie „na boku”. */
function d24_proofs_jpeg_orientation(string $path): int
{
    $data = (string) @file_get_contents($path, false, null, 0, 65536);
    if (strlen($data) < 12 || strncmp($data, "\xFF\xD8", 2) !== 0) {
        return 1;
    }
    $pos = 2;
    $length = strlen($data);
    while ($pos + 4 <= $length && $data[$pos] === "\xFF") {
        $marker = ord($data[$pos + 1]);
        if ($marker === 0xDA || $marker === 0xD9) {
            break;
        }
        $size = (ord($data[$pos + 2]) << 8) | ord($data[$pos + 3]);
        if ($marker === 0xE1 && substr($data, $pos + 4, 6) === "Exif\0\0") {
            $tiff = $pos + 10;
            $little = substr($data, $tiff, 2) === 'II';
            $u16 = static fn(int $at): int => $little ? (ord($data[$at + 1]) << 8) | ord($data[$at]) : (ord($data[$at]) << 8) | ord($data[$at + 1]);
            $u32 = static fn(int $at): int => $little
                ? (ord($data[$at + 3]) << 24) | (ord($data[$at + 2]) << 16) | (ord($data[$at + 1]) << 8) | ord($data[$at])
                : (ord($data[$at]) << 24) | (ord($data[$at + 1]) << 16) | (ord($data[$at + 2]) << 8) | ord($data[$at + 3]);
            if ($tiff + 8 > $length) {
                return 1;
            }
            $ifd = $tiff + $u32($tiff + 4);
            if ($ifd + 2 > $length) {
                return 1;
            }
            $count = $u16($ifd);
            for ($i = 0; $i < $count && $ifd + 2 + $i * 12 + 12 <= $length; $i++) {
                $entry = $ifd + 2 + $i * 12;
                if ($u16($entry) === 0x0112) {
                    $value = $u16($entry + 8);
                    return $value >= 1 && $value <= 8 ? $value : 1;
                }
            }
            return 1;
        }
        $pos += 2 + $size;
    }
    return 1;
}

/** Zapas pamięci PHP w bajtach (null = bez limitu). */
function d24_proofs_memory_free(): ?int
{
    $raw = trim((string) ini_get('memory_limit'));
    if ($raw === '' || $raw === '-1') {
        return null;
    }
    $number = (float) $raw;
    $unit = strtolower(substr($raw, -1));
    $limit = (int) ($unit === 'g' ? $number * 1073741824 : ($unit === 'm' ? $number * 1048576 : ($unit === 'k' ? $number * 1024 : $number)));
    return max(0, $limit - memory_get_usage());
}

/** Miniatura grafiki ze zlecenia (dłuższy bok 240 px) przez GD: ['type' => …, 'data' => …] albo null, gdy się nie da. */
function d24_proofs_thumbnail(string $path, string $type): ?array
{
    $loaders = array('image/png' => 'imagecreatefrompng', 'image/jpeg' => 'imagecreatefromjpeg', 'image/webp' => 'imagecreatefromwebp', 'image/gif' => 'imagecreatefromgif');
    if (!function_exists('imagecreatetruecolor') || !isset($loaders[$type]) || !function_exists($loaders[$type])) {
        return null;
    }
    $info = @getimagesize($path);
    if (!$info || $info[0] < 1 || $info[1] < 1 || $info[0] * $info[1] > 40000000) {
        return null;
    }
    $free = d24_proofs_memory_free();
    if ($free !== null && $info[0] * $info[1] * 6 > $free) {
        return null;   // nie ryzykujemy błędu „Allowed memory size exhausted”
    }
    $source = @$loaders[$type]($path);
    if (!$source) {
        return null;
    }
    $scale = min(1.0, 240 / max($info[0], $info[1]));
    $w = max(1, (int) round($info[0] * $scale));
    $h = max(1, (int) round($info[1] * $scale));
    $thumb = imagecreatetruecolor($w, $h);
    $alpha = $type !== 'image/jpeg';
    if ($alpha) {
        imagealphablending($thumb, false);
        imagesavealpha($thumb, true);
        imagefill($thumb, 0, 0, imagecolorallocatealpha($thumb, 255, 255, 255, 127));
    }
    imagecopyresampled($thumb, $source, 0, 0, 0, 0, $w, $h, $info[0], $info[1]);
    imagedestroy($source);
    if (!$alpha && function_exists('imagerotate')) {
        $turn = array(3 => 180, 6 => -90, 8 => 90)[d24_proofs_jpeg_orientation($path)] ?? 0;
        if ($turn !== 0) {
            $rotated = imagerotate($thumb, $turn, 0);
            if ($rotated) {
                imagedestroy($thumb);
                $thumb = $rotated;
            }
        }
    }
    ob_start();
    $alpha ? imagepng($thumb, null, 6) : imagejpeg($thumb, null, 82);
    $data = (string) ob_get_clean();
    imagedestroy($thumb);
    return $data === '' ? null : array('type' => $alpha ? 'image/png' : 'image/jpeg', 'data' => $data);
}

/** Wizualizacje przypięte do zlecenia, od najnowszej. */
function d24_proofs_for_order(string $order_id): array
{
    if ($order_id === '') {
        return array();
    }
    global $wpdb;
    $rows = (array) $wpdb->get_results($wpdb->prepare('SELECT * FROM ' . d24_proofs_table() . ' WHERE order_id = %s ORDER BY updated_at DESC, id DESC LIMIT 50', $order_id), ARRAY_A);
    return array_map('d24_proofs_summary', $rows);
}

/**
 * Stan wizualizacji dla kart na tablicy: id zlecenia => ['count' => n, 'status' => …].
 * Status zbiorczy: poprawki > czeka na klienta > szkic > zaakceptowana (gdy wszystkie zaakceptowane).
 */
function d24_proofs_marks(array $order_ids): array
{
    $order_ids = array_values(array_filter(array_map('strval', $order_ids), static fn(string $id): bool => $id !== ''));
    if (!$order_ids) {
        return array();
    }
    global $wpdb;
    $marks = implode(', ', array_fill(0, count($order_ids), '%s'));
    $rows = (array) $wpdb->get_results($wpdb->prepare('SELECT order_id, status FROM ' . d24_proofs_table() . " WHERE order_id IN ({$marks})", ...$order_ids), ARRAY_A);
    $rank = array('changes' => 4, 'sent' => 3, 'draft' => 2, 'approved' => 1);
    $out = array();
    foreach ($rows as $row) {
        $key = (string) $row['order_id'];
        $status = (string) $row['status'];
        $out[$key] = $out[$key] ?? array('count' => 0, 'status' => $status);
        $out[$key]['count']++;
        if (($rank[$status] ?? 0) > ($rank[$out[$key]['status']] ?? 0)) {
            $out[$key]['status'] = $status;
        }
    }
    return $out;
}

/** Wpis w historii zlecenia w Produkcji. Błąd zapisu nigdy nie psuje wizualizacji. */
function d24_proofs_order_log(string $order_id, array $actor, string $message): void
{
    if ($order_id === '') {
        return;
    }
    try {
        if (d24_jobs_install()) {
            d24_jobs_log($order_id, $actor, $message);
        }
    } catch (Throwable $error) {
        error_log('[Drukulator wizualki] dziennik zlecenia: ' . $error->getMessage());
    }
}

/** Pełne dane jednej wizualizacji: wersje z odpowiedziami klienta i opis edytora ostatniej wersji. */
function d24_proofs_detail(int $id): ?array
{
    $proof = d24_proofs_get($id);
    if (!$proof) {
        return null;
    }
    global $wpdb;
    $rows = (array) $wpdb->get_results($wpdb->prepare('SELECT * FROM ' . d24_proofs_versions_table() . ' WHERE proof_id = %d ORDER BY version ASC', $id), ARRAY_A);
    $extras = array();
    foreach ((array) $wpdb->get_results($wpdb->prepare('SELECT * FROM ' . d24_proofs_images_table() . ' WHERE proof_id = %d ' . d24_proofs_extras_order(), $id), ARRAY_A) as $image) {
        $extras[(int) $image['version']][] = array(
            'id' => (int) $image['id'],
            'label' => (string) $image['label'],
            'width' => (int) $image['width'],
            'height' => (int) $image['height'],
            'bytes' => (int) $image['bytes'],
            'from_proof' => (int) $image['source_proof'],
            'page' => (int) $image['page'],
        );
    }
    $versions = array();
    foreach ($rows as $row) {
        $versions[] = array(
            'extras' => $extras[(int) $row['version']] ?? array(),
            'version' => (int) $row['version'],
            'bytes' => (int) $row['bytes'],
            'width' => (int) $row['width'],
            'height' => (int) $row['height'],
            'created_by' => (string) $row['created_by'],
            'created_at' => d24_proofs_iso($row['created_at']),
            'sent_at' => d24_proofs_iso($row['sent_at'] ?? ''),
            'send_count' => (int) $row['send_count'],
            'subject' => (string) $row['subject'],
            'message' => (string) ($row['message'] ?? ''),
            'response' => (string) $row['response'],
            'response_comment' => (string) ($row['response_comment'] ?? ''),
            'response_name' => (string) $row['response_name'],
            'responded_at' => d24_proofs_iso($row['responded_at'] ?? ''),
            'log' => d24_proofs_log($row),
            'has_spec' => (string) ($row['spec'] ?? '') !== '',
        );
    }
    $latest = $rows ? $rows[count($rows) - 1] : null;
    $detail = d24_proofs_summary($proof);
    $detail['url'] = d24_proofs_url($proof);
    $detail['versions'] = $versions;
    $detail['spec'] = $latest ? (string) ($latest['spec'] ?? '') : '';
    return $detail;
}

/**
 * Zapis wizualizacji. $id = 0 tworzy nową (obraz jest wtedy wymagany).
 * Obraz zapisany do nowej wersji, gdy poprzednia już poszła do klienta; nadpisuje wersję, której klient jeszcze nie dostał.
 */
function d24_proofs_save(int $id, array $data, ?string $image_path, array $user): array
{
    $title = d24_proofs_clean_text($data['title'] ?? '', 190);
    if ($title === '') {
        return d24_proofs_result(false, 'Wpisz nazwę wizualizacji, np. „Koszulki Kinderland”.', 422);
    }
    $email = sanitize_email(d24_proofs_clean_text($data['customer_email'] ?? '', 190));
    if (trim((string) ($data['customer_email'] ?? '')) !== '' && ($email === '' || !is_email($email))) {
        return d24_proofs_result(false, 'Adres e-mail klienta wygląda na błędny.', 422);
    }
    $name = d24_proofs_clean_text($data['customer_name'] ?? '', 120);
    $order_ref = d24_proofs_clean_text($data['order_ref'] ?? '', 64);
    $link = array_key_exists('order_id', $data) ? d24_proofs_clean_text($data['order_id'], 64) : null;   // null = bez zmiany
    $kind = ($data['kind'] ?? 'tshirt') === 'image' ? 'image' : 'tshirt';
    // pages: ile stron ma edytor (aplikacja wgra strony 2… osobno). Brak pola = nic nie wiadomo o stronach, zestaw bez zmian.
    $pages = isset($data['pages']) && is_scalar($data['pages']) && is_numeric($data['pages']) ? max(1, min(D24_PROOFS_MAX_PAGES, (int) $data['pages'])) : null;
    $spec = '';
    if (isset($data['spec']) && is_string($data['spec']) && $data['spec'] !== '') {
        if (strlen($data['spec']) > D24_PROOFS_MAX_SPEC_BYTES) {
            return d24_proofs_result(false, 'Wizualizacja zawiera za dużo danych (wgrane grafiki są zbyt duże).', 413);
        }
        if (!is_array(json_decode($data['spec'], true))) {
            return d24_proofs_result(false, 'Nieprawidłowy opis wizualizacji.', 422);
        }
        $spec = $data['spec'];
    }

    $proof = null;
    if ($id > 0) {
        $proof = d24_proofs_get($id);
        if (!$proof) {
            return d24_proofs_result(false, 'Nie znaleziono wizualizacji.', 404);
        }
    } elseif ($image_path === null) {
        return d24_proofs_result(false, 'Brak obrazu wizualizacji.', 422);
    }

    $stored_link = $proof ? (string) ($proof['order_id'] ?? '') : '';
    $order_id = $link ?? $stored_link;
    if ($order_id !== '' && $order_id === $stored_link) {
        $order_ref = (string) $proof['order_ref'];   // numer powiązanego zlecenia pochodzi z Produkcji
    } elseif ($order_id !== '') {
        if (!d24_proofs_can_orders($user)) {
            return d24_proofs_result(false, 'Twoje konto nie ma dostępu do zleceń.', 403);
        }
        $job = d24_proofs_order_get($order_id, $user);
        if (!$job) {
            return d24_proofs_result(false, 'Nie znaleziono tego zlecenia w Produkcji.', 422);
        }
        $order_ref = (string) ($job['number'] ?? '') !== '' ? (string) $job['number'] : $order_id;
    }

    $width = $height = $bytes = 0;
    $stored = '';
    if ($image_path !== null) {
        try {
            [$width, $height] = d24_proofs_check_image($image_path);
            $bytes = (int) filesize($image_path);
            $stored = bin2hex(random_bytes(16)) . '.jpg';
            $target = d24_proofs_dir() . DIRECTORY_SEPARATOR . $stored;
            $moved = is_uploaded_file($image_path) ? move_uploaded_file($image_path, $target) : copy($image_path, $target);
            if (!$moved) {
                throw new RuntimeException('Nie udało się zapisać obrazu na serwerze.');
            }
            @chmod($target, 0600);
        } catch (InvalidArgumentException $error) {
            return d24_proofs_result(false, $error->getMessage(), 422);
        }
    }

    global $wpdb;
    $now = d24_proofs_now();
    $author = d24_proofs_clean_text($user['display_name'] ?? '', 120);
    $versions = d24_proofs_versions_table();
    $replaced = null;
    $carry_from = null;   // numer wersji, z której nowa dziedziczy obrazy dodatkowe
    $version_no = 0;
    $reset_pages = false;   // strony z edytora w tej wersji są do zastąpienia nowymi

    try {
        if (!$proof) {
            $token = bin2hex(random_bytes(16));
            $inserted = $wpdb->insert(d24_proofs_table(), array(
                'token' => $token, 'title' => $title, 'customer_name' => $name, 'customer_email' => $email, 'order_ref' => $order_ref,
                'order_id' => $order_id, 'kind' => $kind, 'status' => 'draft', 'version' => 1, 'unseen' => 0, 'created_by' => $author,
                'created_at' => $now, 'updated_at' => $now,
            ), array('%s', '%s', '%s', '%s', '%s', '%s', '%s', '%s', '%d', '%d', '%s', '%s', '%s'));
            if (!$inserted) {
                throw new RuntimeException('Nie udało się zapisać wizualizacji w bazie.');
            }
            $id = (int) $wpdb->insert_id;
            $version_no = 1;
            $ok = $wpdb->insert($versions, array(
                'proof_id' => $id, 'version' => 1, 'file' => $stored, 'bytes' => $bytes, 'width' => $width, 'height' => $height,
                'spec' => $spec, 'created_by' => $author, 'created_at' => $now,
            ), array('%d', '%d', '%s', '%d', '%d', '%d', '%s', '%s', '%s'));
            if (!$ok) {
                $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_proofs_table() . ' WHERE id = %d', $id));
                throw new RuntimeException('Nie udało się zapisać wersji w bazie.');
            }
        } else {
            $update = array('title' => $title, 'customer_name' => $name, 'customer_email' => $email, 'order_ref' => $order_ref, 'order_id' => $order_id, 'updated_at' => $now);
            $formats = array('%s', '%s', '%s', '%s', '%s', '%s');
            $version_no = (int) $proof['version'];
            if ($stored !== '') {
                $latest = d24_proofs_version_row($id, $version_no);
                if ($latest && empty($latest['sent_at'])) {
                    // wersja jeszcze nie wyszła do klienta: poprawiamy ją na miejscu
                    $replaced = $latest;
                    $reset_pages = $pages !== null;
                    $done = $wpdb->query($wpdb->prepare(
                        'UPDATE ' . $versions . ' SET file = %s, bytes = %d, width = %d, height = %d, spec = %s, created_by = %s, created_at = %s WHERE id = %d',
                        $stored, $bytes, $width, $height, $spec, $author, $now, (int) $latest['id']
                    ));
                    if ($done === false) {
                        $replaced = null;   // zostaje stary plik: baza go jeszcze używa
                        throw new RuntimeException('Nie udało się zapisać wersji w bazie.');
                    }
                } else {
                    $carry_from = $version_no;
                    $version_no++;
                    $ok = $wpdb->insert($versions, array(
                        'proof_id' => $id, 'version' => $version_no, 'file' => $stored, 'bytes' => $bytes, 'width' => $width, 'height' => $height,
                        'spec' => $spec, 'created_by' => $author, 'created_at' => $now,
                    ), array('%d', '%d', '%s', '%d', '%d', '%d', '%s', '%s', '%s'));
                    if (!$ok) {
                        throw new RuntimeException('Nie udało się zapisać nowej wersji w bazie.');
                    }
                    $update['version'] = $version_no;
                    $update['status'] = 'draft';
                    $update['unseen'] = 0;
                    $update['responded_at'] = null;
                    $formats = array_merge($formats, array('%d', '%s', '%d', '%s'));
                    // najstarsze wersje nie muszą trzymać ciężkiego opisu edytora
                    $wpdb->query($wpdb->prepare(
                        'UPDATE ' . $versions . " SET spec = '' WHERE proof_id = %d AND version <= %d",
                        $id, $version_no - D24_PROOFS_KEEP_SPEC_VERSIONS
                    ));
                }
            }
            $ok = $wpdb->update(d24_proofs_table(), $update, array('id' => $id), $formats, array('%d'));
            if ($ok === false) {
                throw new RuntimeException('Nie udało się zapisać zmian w bazie.');
            }
        }
    } catch (RuntimeException $error) {
        if ($stored !== '') {
            d24_proofs_drop_file(array('file' => $stored));
        }
        throw $error;
    }
    if ($carry_from !== null) {
        d24_proofs_copy_extras($id, $carry_from, $version_no, $pages !== null);
    }
    if ($reset_pages) {
        d24_proofs_drop_pages($id, $version_no);
    }
    if ($replaced) {
        d24_proofs_drop_file($replaced);
    }
    if ($stored_link !== $order_id) {
        if ($stored_link !== '') {
            d24_proofs_order_log($stored_link, $user, 'Wizualizacja „' . $title . '” odpięta od zlecenia.');
        }
        if ($order_id !== '') {
            d24_proofs_order_log($order_id, $user, 'Wizualizacja „' . $title . '” przypisana do zlecenia.');
        }
    }
    return d24_proofs_result(true, $stored !== '' ? 'Zapisano wersję ' . $version_no . '.' : 'Zapisano dane.', 200, array('id' => $id, 'version' => $version_no));
}

/**
 * Adres ukrytej kopii (Bcc) każdego maila z wizualizacją wysłanego do klienta. Domyślnie osobna skrzynka koszulek,
 * żeby ślad nie wpadał do skrzynki biura. Można go zmienić stałą D24_PROOFS_COPY_EMAIL w wp-config.php;
 * pusta stała ('') wyłącza kopię. Niepoprawny adres jest pomijany.
 */
function d24_proofs_copy_email(): string
{
    $email = defined('D24_PROOFS_COPY_EMAIL') ? trim((string) D24_PROOFS_COPY_EMAIL) : 'koszulki@druk24.szczecin.pl';
    return ($email !== '' && is_email($email)) ? $email : '';
}

/**
 * Adres nadawcy maili z wizualizacją (From i Reply-To). Klienci odpowiadają na maila zamiast klikać przyciski, więc odpowiedzi
 * mają trafiać do skrzynki koszulek, a nie do biura. Domyślnie koszulki@druk24.szczecin.pl; można go zmienić stałą
 * D24_PROOFS_FROM_EMAIL w wp-config.php. Pusta stała ('') albo niepoprawny adres = wraca adres biura ($fallback).
 */
function d24_proofs_sender_email(string $fallback): string
{
    $email = defined('D24_PROOFS_FROM_EMAIL') ? trim((string) D24_PROOFS_FROM_EMAIL) : 'koszulki@druk24.szczecin.pl';
    return ($email !== '' && is_email($email)) ? $email : $fallback;
}

function d24_proofs_default_subject(array $proof): string
{
    return 'Wizualizacja do akceptacji – ' . (string) $proof['title'];
}

/** Dwa przyciski w mailu: prowadzą na stronę akceptacji (sam odczyt maila niczego nie zatwierdza). */
function d24_proofs_button(string $href, string $label, string $bg, string $color): string
{
    return '<a href="' . esc_url($href) . '" style="display:inline-block;margin:0 8px 10px 0;padding:14px 24px;border-radius:10px;background:' . $bg
        . ';color:' . $color . ';font-weight:700;font-size:16px;text-decoration:none;">' . esc_html($label) . '</a>';
}

/** @param array $extras obrazy dodatkowe wersji (wiersze tabeli obrazów); mail pokazuje wszystkie, po kolei */
function d24_proofs_mail_html(array $proof, int $version, string $message, array $extras = array()): string
{
    $contact = defined('DRUKULATOR_CONTACT_EMAIL') ? (string) DRUKULATOR_CONTACT_EMAIL : 'biuro@druk24.szczecin.pl';
    $page = d24_proofs_url($proof);
    $img = d24_proofs_url($proof, '&img=' . $version);
    $total = count($extras) + 1;
    $urls = array($img);
    foreach ($extras as $extra) {
        $urls[] = d24_proofs_url($proof, '&img=' . $version . '&x=' . (int) $extra['id']);
    }
    $html = '<!doctype html><html lang="pl"><head><meta charset="UTF-8"></head>';
    $html .= '<body style="margin:0;padding:0;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#111827;">';
    $html .= '<div style="max-width:680px;margin:0 auto;padding:24px 14px;"><div style="background:#ffffff;border:1px solid #d7dee8;border-radius:14px;padding:26px;">';
    $html .= '<div style="font-size:15px;line-height:1.7;">' . nl2br(esc_html($message)) . '</div>';
    foreach ($urls as $index => $url) {
        $html .= '<div style="margin:' . ($index === 0 ? '22px' : '14px') . ' 0 6px;">'
            . ($total > 1 ? '<div style="margin:0 0 6px;font-size:13px;font-weight:700;color:#475569;">Obraz ' . ($index + 1) . ' z ' . $total . '</div>' : '')
            . '<a href="' . esc_url($page) . '"><img src="' . esc_url($url) . '" alt="Wizualizacja' . ($total > 1 ? ' ' . ($index + 1) : '') . ' – ' . esc_attr((string) $proof['title'])
            . '" width="620" style="display:block;width:100%;max-width:620px;height:auto;border:1px solid #d7dee8;border-radius:8px;"></a></div>';
    }
    $html .= '<div style="margin:0 0 18px;font-size:13px;color:#64748b;">' . ($total > 1 ? 'Wszystkie obrazy (' . $total . ') są też w załącznikach tej wiadomości.' : 'Wizualizacja jest też w załączniku tej wiadomości.') . '</div>';
    $html .= '<div style="margin:22px 0 4px;font-size:15px;font-weight:700;">' . ($total > 1 ? 'Czy wizualizacje są w porządku?' : 'Czy wizualizacja jest w porządku?') . '</div>';
    $html .= '<div style="margin:12px 0 8px;">' . d24_proofs_button($page . '&a=ok', 'Wszystko OK', '#15803d', '#ffffff')
        . d24_proofs_button($page . '&a=changes', 'Mam uwagi', '#f1f5f9', '#0f172a') . '</div>';
    $html .= '<div style="font-size:13px;color:#64748b;line-height:1.6;">Przyciski otwierają stronę, na której potwierdzasz wybór' . ($total > 1 ? ' (odpowiedź dotyczy wszystkich obrazów razem; jeśli któryś ma być inny albo wybierasz jeden z nich, napisz to w uwagach)' : '') . '. Możesz też po prostu odpowiedzieć na tę wiadomość.</div>';
    $html .= '<div style="margin-top:22px;padding-top:16px;border-top:1px solid #d7dee8;font-size:13px;color:#475569;"><strong>Druk24 Szczecin</strong> · ' . esc_html($contact) . '</div>';
    $html .= '</div></div></body></html>';
    return $html;
}

/** Wysyła ostatnią wersję do klienta (albo ponawia wysyłkę, gdy klient jeszcze nie odpowiedział). */
function d24_proofs_send(int $id, string $subject, string $message, array $user): array
{
    $proof = d24_proofs_get($id);
    if (!$proof) {
        return d24_proofs_result(false, 'Nie znaleziono wizualizacji.', 404);
    }
    $email = sanitize_email((string) $proof['customer_email']);
    if ($email === '' || !is_email($email)) {
        return d24_proofs_result(false, 'Uzupełnij poprawny adres e-mail klienta.', 422);
    }
    $version_no = (int) $proof['version'];
    $version = d24_proofs_version_row($id, $version_no);
    if (!$version) {
        return d24_proofs_result(false, 'Ta wizualizacja nie ma jeszcze żadnej wersji.', 422);
    }
    if ((string) $version['response'] !== '') {
        return d24_proofs_result(false, 'Klient już odpowiedział na tę wersję. Zapisz nową wersję, żeby wysłać ją ponownie.', 409);
    }
    $subject = d24_proofs_clean_text($subject, 190);
    $subject = $subject !== '' ? $subject : d24_proofs_default_subject($proof);
    $message = trim(d24_proofs_clean_multiline($message, 4000));
    if ($message === '') {
        return d24_proofs_result(false, 'Wpisz treść wiadomości do klienta.', 422);
    }
    $path = d24_proofs_file_path($version);
    if ($path === '' || !is_file($path)) {
        return d24_proofs_result(false, 'Nie ma pliku tej wersji na serwerze. Zapisz wizualizację jeszcze raz.', 410);
    }
    $extras = d24_proofs_extras($id, $version_no);
    $extra_paths = array();
    foreach ($extras as $extra) {
        $extra_path = d24_proofs_file_path($extra);
        if ($extra_path === '' || !is_file($extra_path)) {
            return d24_proofs_result(false, 'Brakuje na serwerze jednego z obrazów tej wysyłki („' . (string) $extra['label'] . '”). Usuń go z wysyłki i dodaj jeszcze raz.', 410);
        }
        $extra_paths[] = $extra_path;
    }
    $total = count($extras) + 1;
    $contact = defined('DRUKULATOR_CONTACT_EMAIL') ? (string) DRUKULATOR_CONTACT_EMAIL : 'biuro@druk24.szczecin.pl';
    $sender = d24_proofs_sender_email($contact);   // 0.26.56v: z koszulki@ — odpowiedzi klientów trafiają do skrzynki koszulek
    $headers = array(
        'Content-Type: text/html; charset=UTF-8',
        'From: Druk24 <' . $sender . '>',
        'Reply-To: Druk24 <' . $sender . '>',
    );
    $copy = d24_proofs_copy_email();
    if ($copy !== '' && strcasecmp($copy, $email) !== 0) {
        $headers[] = 'Bcc: ' . $copy;   // ukryta kopia na osobną skrzynkę = ślad tego, co poszło do klienta
    }
    // Załącznik dostaje sensowną nazwę: wp_mail bierze ją z nazwy pliku, więc robimy tymczasową kopię.
    $slug = strtolower(preg_replace('/[^a-zA-Z0-9]+/', '-', remove_accents_safe((string) $proof['title'])) ?? '');
    $slug = trim($slug, '-') !== '' ? trim($slug, '-') : 'wizualizacja';
    $tmp_dir = function_exists('get_temp_dir') ? rtrim((string) get_temp_dir(), '/\\') : sys_get_temp_dir();
    $attachment_dir = $tmp_dir . DIRECTORY_SEPARATOR . 'druk24-' . bin2hex(random_bytes(4));
    $prepared = @mkdir($attachment_dir, 0700, true);
    $attachments = array();
    $made = array();
    foreach (array_merge(array($path), $extra_paths) as $index => $source) {
        $target = $attachment_dir . DIRECTORY_SEPARATOR . 'druk24-' . $slug . '-v' . $version_no . ($total > 1 ? '-' . ($index + 1) : '') . '.jpg';
        if ($prepared && @copy($source, $target)) {
            $made[] = $target;
            $attachments[] = $target;
        } else {
            $attachments[] = $source;   // bez ładnej nazwy, ale obraz i tak dociera
        }
    }
    try {
        $sent = d24_mail_send('customer_proof', 'W' . $id, $email, $subject, d24_proofs_mail_html($proof, $version_no, $message, $extras), $headers, $attachments);
    } finally {
        foreach ($made as $file) {
            @unlink($file);
        }
        if ($prepared) {
            @rmdir($attachment_dir);
        }
    }
    if (!$sent) {
        return d24_proofs_result(false, 'Serwer pocztowy nie przyjął wiadomości. Spróbuj za chwilę.', 502);
    }
    global $wpdb;
    $now = d24_proofs_now();
    $wpdb->query($wpdb->prepare(
        'UPDATE ' . d24_proofs_versions_table() . ' SET sent_at = %s, send_count = send_count + 1, subject = %s, message = %s WHERE id = %d',
        $now, $subject, $message, (int) $version['id']
    ));
    $wpdb->update(d24_proofs_table(), array('status' => 'sent', 'sent_at' => $now, 'updated_at' => $now), array('id' => $id), array('%s', '%s', '%s'), array('%d'));
    $again = !empty($version['sent_at']);
    d24_proofs_order_log((string) ($proof['order_id'] ?? ''), $user, 'Wizualizacja „' . (string) $proof['title'] . '” (wersja ' . $version_no . ($total > 1 ? ', ' . d24_proofs_images_word($total) : '') . ') ' . ($again ? 'wysłana ponownie' : 'wysłana') . ' do klienta.');
    return d24_proofs_result(true, ($again ? 'Wysłano ponownie do ' : 'Wysłano do ') . $email . '.', 200, array('sent_at' => d24_proofs_iso($now)));
}

/** remove_accents() z WordPressa, a poza nim prosta tablica dla polskich liter. */
function remove_accents_safe(string $text): string
{
    if (function_exists('remove_accents')) {
        return remove_accents($text);
    }
    return strtr($text, array('ą' => 'a', 'ć' => 'c', 'ę' => 'e', 'ł' => 'l', 'ń' => 'n', 'ó' => 'o', 'ś' => 's', 'ź' => 'z', 'ż' => 'z',
        'Ą' => 'A', 'Ć' => 'C', 'Ę' => 'E', 'Ł' => 'L', 'Ń' => 'N', 'Ó' => 'O', 'Ś' => 'S', 'Ź' => 'Z', 'Ż' => 'Z'));
}

function d24_proofs_mark_seen(int $id): void
{
    global $wpdb;
    $wpdb->query($wpdb->prepare('UPDATE ' . d24_proofs_table() . ' SET unseen = 0 WHERE id = %d AND unseen = 1', $id));
}

function d24_proofs_delete(int $id, ?array $actor = null): array
{
    $proof = d24_proofs_get($id);
    if (!$proof) {
        return d24_proofs_result(false, 'Nie znaleziono wizualizacji.', 404);
    }
    global $wpdb;
    $rows = (array) $wpdb->get_results($wpdb->prepare('SELECT file FROM ' . d24_proofs_versions_table() . ' WHERE proof_id = %d', $id), ARRAY_A);
    foreach ($rows as $row) {
        d24_proofs_drop_file($row);
    }
    foreach ((array) $wpdb->get_results($wpdb->prepare('SELECT file FROM ' . d24_proofs_images_table() . ' WHERE proof_id = %d', $id), ARRAY_A) as $row) {
        d24_proofs_drop_file($row);
    }
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_proofs_images_table() . ' WHERE proof_id = %d', $id));
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_proofs_versions_table() . ' WHERE proof_id = %d', $id));
    $wpdb->query($wpdb->prepare('DELETE FROM ' . d24_proofs_table() . ' WHERE id = %d', $id));
    if ($actor) {
        d24_proofs_order_log((string) ($proof['order_id'] ?? ''), $actor, 'Wizualizacja „' . (string) $proof['title'] . '” usunięta.');
    }
    return d24_proofs_result(true, 'Usunięto wizualizację.');
}

/** Raz na kilka godzin: wizualizacje bez zmian od roku znikają razem z plikami. */
function d24_proofs_cleanup(): void
{
    global $wpdb;
    $limit = gmdate('Y-m-d H:i:s', time() - D24_PROOFS_KEEP_DAYS * 86400);
    $old = (array) $wpdb->get_results($wpdb->prepare('SELECT id FROM ' . d24_proofs_table() . ' WHERE updated_at < %s LIMIT 100', $limit), ARRAY_A);
    foreach ($old as $row) {
        d24_proofs_delete((int) $row['id']);
    }
}

/** Wersja widoczna dla klienta: ostatnia, która do niego wyszła (szkic nowszej wersji pozostaje ukryty). */
function d24_proofs_public_version(array $proof): ?array
{
    global $wpdb;
    $row = $wpdb->get_row($wpdb->prepare(
        'SELECT * FROM ' . d24_proofs_versions_table() . ' WHERE proof_id = %d AND sent_at IS NOT NULL ORDER BY version DESC LIMIT 1',
        (int) $proof['id']
    ), ARRAY_A);
    return is_array($row) ? $row : null;
}

/** Obrazy wersji widoczne dla klienta: najpierw główny, potem dodatkowe. Każdy: ['x' => id obrazu dodatkowego albo 0]. */
function d24_proofs_public_set(array $proof, array $version): array
{
    $set = array(array('x' => 0, 'label' => ''));
    foreach (d24_proofs_extras((int) $proof['id'], (int) $version['version']) as $extra) {
        $set[] = array('x' => (int) $extra['id'], 'label' => (string) $extra['label']);
    }
    return $set;
}

/** Odpowiedź klienta ze strony wizualka.php. */
function d24_proofs_respond(array $proof, int $version_no, string $response, string $comment, string $name): array
{
    if (!in_array($response, array('ok', 'changes'), true)) {
        return d24_proofs_result(false, 'Wybierz, czy wizualizacja jest w porządku.', 422);
    }
    $version = d24_proofs_public_version($proof);
    if (!$version) {
        return d24_proofs_result(false, 'Ta wizualizacja nie jest jeszcze do akceptacji.', 409);
    }
    if ($version_no !== (int) $version['version']) {
        return d24_proofs_result(false, 'Przygotowaliśmy w międzyczasie nowszą wersję. Odśwież stronę i odpowiedz jeszcze raz.', 409);
    }
    $comment = trim(d24_proofs_clean_multiline($comment, 2000));
    $name = d24_proofs_clean_text($name, 80);
    if ($response === 'changes' && mb_strlen($comment) < 3) {
        return d24_proofs_result(false, 'Napisz, co mamy poprawić.', 422);
    }
    $log = d24_proofs_log($version);
    if (count($log) >= D24_PROOFS_MAX_RESPONSES) {
        return d24_proofs_result(false, 'Odpowiedź była już wiele razy zmieniana. Napisz do nas na ' . (defined('DRUKULATOR_CONTACT_EMAIL') ? DRUKULATOR_CONTACT_EMAIL : 'biuro@druk24.szczecin.pl') . '.', 429);
    }
    $previous = (string) $version['response'];
    $now = d24_proofs_now();
    $log[] = array('at' => d24_proofs_iso($now), 'response' => $response, 'comment' => $comment, 'name' => $name);
    global $wpdb;
    $wpdb->query($wpdb->prepare(
        'UPDATE ' . d24_proofs_versions_table() . ' SET response = %s, response_comment = %s, response_name = %s, responded_at = %s, response_log = %s WHERE id = %d',
        $response, $comment, $name, $now, wp_json_encode($log, JSON_UNESCAPED_UNICODE), (int) $version['id']
    ));
    $update = array('responded_at' => $now, 'updated_at' => $now, 'unseen' => 1);
    $formats = array('%s', '%s', '%d');
    if ((int) $proof['version'] === $version_no) {   // gdy w aplikacji czeka już szkic nowszej wersji, jego status zostaje
        $update['status'] = $response === 'ok' ? 'approved' : 'changes';
        $formats[] = '%s';
    }
    $wpdb->update(d24_proofs_table(), $update, array('id' => (int) $proof['id']), $formats, array('%d'));
    $notified = d24_proofs_notify_office($proof, $version_no, $response, $comment, $name, $previous);
    d24_proofs_order_log((string) ($proof['order_id'] ?? ''), array('id' => 0, 'username' => 'klient', 'display_name' => 'Klient'),
        'Wizualizacja „' . (string) $proof['title'] . '” (wersja ' . $version_no . '): ' . ($response === 'ok' ? 'klient zaakceptował.' : 'klient prosi o poprawki.'));
    return d24_proofs_result(true, 'Dziękujemy, odpowiedź została zapisana.', 200, array('notified' => $notified));
}

function d24_proofs_notify_office(array $proof, int $version_no, string $response, string $comment, string $name, string $previous): bool
{
    $contact = defined('DRUKULATOR_CONTACT_EMAIL') ? (string) DRUKULATOR_CONTACT_EMAIL : 'biuro@druk24.szczecin.pl';
    $ok = $response === 'ok';
    $who = trim(((string) $proof['customer_name'] !== '' ? (string) $proof['customer_name'] : (string) $proof['customer_email']) . ($name !== '' ? ' (podpisał/a: ' . $name . ')' : ''));
    $subject = ($ok ? 'Wizualizacja zaakceptowana – ' : 'Uwagi do wizualizacji – ') . (string) $proof['title'];
    $app = home_url('/' . basename(__DIR__) . '/wizualki/?id=' . (int) $proof['id']);
    $html = '<!doctype html><html lang="pl"><head><meta charset="UTF-8"></head><body style="margin:0;padding:0;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#111827;">';
    $html .= '<div style="max-width:640px;margin:0 auto;padding:24px 14px;"><div style="background:#ffffff;border:1px solid #d7dee8;border-radius:14px;padding:24px;">';
    $html .= '<div style="display:inline-block;padding:6px 11px;border-radius:999px;font-size:13px;font-weight:700;background:' . ($ok ? '#dcfce7;color:#166534' : '#fef3c7;color:#92400e') . ';">'
        . ($ok ? 'ZAAKCEPTOWANA' : 'DO POPRAWY') . '</div>';
    $html .= '<h1 style="margin:14px 0 8px;font-size:22px;">' . esc_html((string) $proof['title']) . ' – wersja ' . $version_no . '</h1>';
    $html .= '<p style="margin:0 0 10px;line-height:1.6;">Klient: <strong>' . esc_html($who) . '</strong>' . ((string) $proof['customer_email'] !== '' ? ' &lt;' . esc_html((string) $proof['customer_email']) . '&gt;' : '') . '</p>';
    if ((string) $proof['order_ref'] !== '') {
        $html .= '<p style="margin:0 0 10px;">Zlecenie: <strong>' . esc_html((string) $proof['order_ref']) . '</strong></p>';
    }
    $set = count(d24_proofs_extras((int) $proof['id'], $version_no)) + 1;
    if ($set > 1) {
        $html .= '<p style="margin:0 0 10px;">Wysyłka miała <strong>' . esc_html(d24_proofs_images_word($set)) . '</strong>; odpowiedź dotyczy całego zestawu (szczegóły w uwagach klienta).</p>';
    }
    if ($previous !== '' && $previous !== $response) {
        $html .= '<p style="margin:0 0 10px;color:#92400e;">Klient zmienił odpowiedź (wcześniej: ' . ($previous === 'ok' ? 'zaakceptowana' : 'uwagi') . ').</p>';
    }
    if ($comment !== '') {
        $html .= '<div style="margin:14px 0;padding:14px 16px;border-left:4px solid ' . ($ok ? '#15803d' : '#f59e0b') . ';background:#f8fafc;line-height:1.6;">'
            . '<strong>' . ($ok ? 'Dopisek klienta:' : 'Co poprawić:') . '</strong><br>' . nl2br(esc_html($comment)) . '</div>';
    }
    $html .= '<p style="margin:18px 0 0;"><a href="' . esc_url($app) . '" style="display:inline-block;padding:12px 20px;border-radius:9px;background:#0f172a;color:#ffffff;text-decoration:none;font-weight:700;">Otwórz w aplikacji</a></p>';
    $html .= '</div></div></body></html>';
    $headers = array('Content-Type: text/html; charset=UTF-8', 'From: Druk24 <' . $contact . '>');
    $customer = sanitize_email((string) $proof['customer_email']);
    if ($customer !== '' && is_email($customer)) {
        $headers[] = 'Reply-To: ' . $customer;
    }
    try {
        return d24_mail_send('office_proof', 'W' . (int) $proof['id'], $contact, $subject, $html, $headers);
    } catch (Throwable $error) {
        error_log('[Drukulator wizualki] ' . $error->getMessage());
        return false;
    }
}
