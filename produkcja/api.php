<?php
/**
 * Druk24 Produkcja — API aplikacji. Logowanie i uprawnienia te same co w panelu pracowniczym.
 */

declare(strict_types=1);

ini_set('display_errors', '0'); // ostrzeżenia PHP nie mogą psuć odpowiedzi JSON
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, no-cache, must-revalidate, max-age=0');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow');

function d24_jobs_response(bool $success, string $message, int $status = 200, array $extra = array()): void
{
    http_response_code($status);
    echo json_encode(array_merge(array('success' => $success, 'message' => $message), $extra), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}

$wp_load = dirname(__DIR__, 2) . '/wp-load.php';
if (!is_file($wp_load)) {
    d24_jobs_response(false, 'Nie znaleziono WordPressa.', 500);
}
require_once $wp_load;
require_once dirname(__DIR__) . '/staff-auth-lib.php';
require_once __DIR__ . '/lib.php';
require_once __DIR__ . '/ocr.php';

try {
    d24_staff_install();
    if (!d24_jobs_install()) {
        d24_jobs_response(false, 'Nie udało się przygotować tabel w bazie danych.', 500);
    }
    $user = d24_staff_current_user();
    if (!$user) {
        d24_jobs_response(false, 'Sesja wygasła. Zaloguj się ponownie.', 401);
    }
    $perms = d24_jobs_perms($user);
    if (!$perms['view']) {
        d24_jobs_response(false, 'Twoje konto nie ma dostępu do zleceń.', 403);
    }

    $method = (string) ($_SERVER['REQUEST_METHOD'] ?? 'GET');
    if ($method === 'GET') {
        $action = (string) ($_GET['action'] ?? 'board');
        if ($action === 'board') {
            if (!get_transient('d24_jobs_cleanup')) {
                set_transient('d24_jobs_cleanup', 1, 6 * 3600);
                d24_jobs_cleanup();
            }
            $staff = d24_jobs_staff();
            if (!empty($user['is_admin'])) {
                array_unshift($staff, array('id' => (int) $user['id'], 'name' => (string) $user['display_name']));
            }
            $settings = array('number_start' => d24_jobs_number_start(), 'keep_files' => d24_jobs_keep_enabled(), 'files_ok' => true, 'files_error' => '', 'alerts' => d24_jobs_alerts(), 'auto_due' => array_diff_key(d24_jobs_auto_due_settings(), array('since' => 1)), 'hours' => d24_jobs_hours(), 'ocr' => d24_jobs_ocr_key() !== '');
            if ($perms['admin']) {
                try {
                    d24_jobs_files_root();
                } catch (RuntimeException $error) {
                    $settings['files_ok'] = false;
                    $settings['files_error'] = $error->getMessage();
                }
            }
            d24_jobs_response(true, 'OK', 200, array(
                'me' => array(
                    'id' => (int) $user['id'],
                    'name' => (string) $user['display_name'],
                    'is_admin' => $perms['admin'],
                    'can_all' => $perms['all'],
                    'can_act' => $perms['act'],
                    'can_assign' => $perms['assign'],
                ),
                'csrf' => d24_staff_csrf_token(),
                'staff' => $staff,
                'jobs' => d24_jobs_board($user),
                'settings' => $settings,
                'server_time' => d24_jobs_ms(d24_jobs_now()),
            ));
        }
        if ($action === 'job') {
            $job = d24_jobs_detail((string) wp_unslash($_GET['order_id'] ?? ''), $user);
            $job ? d24_jobs_response(true, 'OK', 200, array('job' => $job)) : d24_jobs_response(false, 'Nie znaleziono zlecenia.', 404);
        }
        if ($action === 'next_number') {
            d24_jobs_response(true, 'OK', 200, array('next' => d24_jobs_next_number()));
        }
        if ($action === 'archive') {
            $query = d24_jobs_clean_text(wp_unslash($_GET['q'] ?? ''), 80);
            d24_jobs_response(true, 'OK', 200, array('jobs' => d24_jobs_archive($user, $query)));
        }
        d24_jobs_response(false, 'Nieznana akcja.', 404);
    }

    if ($method !== 'POST') {
        d24_jobs_response(false, 'Niedozwolona metoda.', 405);
    }

    $multipart = stripos((string) ($_SERVER['CONTENT_TYPE'] ?? ''), 'multipart/form-data') === 0;
    if ($multipart && !$_POST && (int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > 0) {
        d24_jobs_response(false, 'Serwer przyjmuje mniejsze fragmenty.', 413); // przekroczony post_max_size
    }
    $data = $multipart ? wp_unslash($_POST) : json_decode((string) file_get_contents('php://input', false, null, 0, 1048576), true);
    if (!is_array($data)) {
        d24_jobs_response(false, 'Nieprawidłowe dane.', 400);
    }
    if (!is_string($data['csrf'] ?? null) || !d24_staff_verify_csrf($data['csrf'])) {
        d24_jobs_response(false, 'Sesja wymaga odświeżenia. Spróbuj jeszcze raz.', 403, array('csrf_expired' => true));
    }
    $action = is_string($data['action'] ?? null) ? $data['action'] : '';
    $text = static fn(string $key): string => is_scalar($data[$key] ?? null) ? (string) $data[$key] : '';

    if ($action === 'create') {
        $result = d24_jobs_create($data, $user);
    } elseif ($action === 'ocr') {
        $result = $multipart
            ? d24_jobs_ocr_image(is_array($_FILES['image'] ?? null) ? $_FILES['image'] : null, $user)
            : d24_jobs_ocr_text($text('text'), $user, !empty($data['csv']));
    } elseif ($action === 'settings') {
        if (!$perms['admin']) {
            d24_jobs_response(false, 'To ustawienie zmienia administrator.', 403);
        }
        $keep = !empty($data['keep_files']);
        if ($keep) {
            d24_jobs_files_root(); // rzuci wyjątek, gdy serwer nie ma gdzie zapisać
        }
        update_option('d24_jobs_keep_files', $keep ? '1' : '0', false);
        $result = d24_jobs_ok($keep ? 'Od teraz pliki klientów zostają przy zleceniach.' : 'Pliki klientów nie będą zachowywane.');
    } elseif ($action === 'number_start') {
        if (!$perms['admin'] && !$perms['all']) {
            d24_jobs_response(false, 'Numerację zmienia osoba z pełnym dostępem.', 403);
        }
        $start = trim($text('start'));
        if (!preg_match('/^\d{1,4}$/', $start) || (int) $start < 1 || (int) $start > 9000) {
            $result = d24_jobs_fail('Wpisz liczbę od 1 do 9000.');
        } else {
            update_option('d24_jobs_number_start', (int) $start, false);
            $result = d24_jobs_ok('Kolejne numery z systemu będą od ' . str_pad((string) (int) $start, 3, '0', STR_PAD_LEFT) . ' albo wyżej.');
        }
    } elseif ($action === 'auto_due') {
        if (!$perms['admin'] && !$perms['all']) {
            d24_jobs_response(false, 'Ten termin zmienia osoba z pełnym dostępem.', 403);
        }
        $result = d24_jobs_save_auto_due($data['on'] ?? false, $data['digital'] ?? null, $data['offset'] ?? null);
    } elseif ($action === 'hours') {
        if (!$perms['admin'] && !$perms['all']) {
            d24_jobs_response(false, 'Godziny otwarcia zmienia osoba z pełnym dostępem.', 403);
        }
        $result = d24_jobs_save_hours($data['week'] ?? null, $data['closed'] ?? array());
    } elseif ($action === 'alerts') {
        $result = d24_jobs_save_alerts($data['pickup_minutes'] ?? null, $data['rules'] ?? null, $user);
    } elseif ($action === 'folder_create') {
        $result = d24_jobs_folder_create($data['name'] ?? '', $data['order_ids'] ?? null, $user);
    } elseif ($action === 'folder_add') {
        $result = d24_jobs_folder_add($data['folder_id'] ?? 0, $data['order_ids'] ?? null, $user);
    } elseif ($action === 'folder_remove') {
        $result = d24_jobs_folder_remove($data['order_ids'] ?? null, $user);
    } elseif ($action === 'folder_rename') {
        $result = d24_jobs_folder_rename($data['folder_id'] ?? 0, $data['name'] ?? '', $user);
    } elseif ($action === 'folder_dissolve') {
        $result = d24_jobs_folder_dissolve($data['folder_id'] ?? 0, $user);
    } elseif ($action === 'folder_move') {
        $result = d24_jobs_folder_move($data['folder_id'] ?? 0, $text('stage'), $user);
    } elseif ($action === 'purge_many') {
        $result = d24_jobs_purge_many(is_array($data['order_ids'] ?? null) ? $data['order_ids'] : array(), $user);
    } elseif ($action === 'file_remove') {
        $result = d24_jobs_remove_file((int) $text('file_id'), $user);
    } else {
        $order = drukulator_orders_get($text('order_id'));
        if (!$order) {
            d24_jobs_response(false, 'Nie znaleziono zlecenia.', 404);
        }
        switch ($action) {
            case 'move':
                $result = d24_jobs_move($order, $text('stage'), $text('before_id'), $user);
                break;
            case 'update':
                $result = d24_jobs_update($order, $text('field'), $data['value'] ?? null, $data, $user);
                break;
            case 'cover':
                $result = d24_jobs_set_cover($order, $text('value'), $user);
                break;
            case 'take':
                $result = d24_jobs_take($order, $user);
                break;
            case 'release':
                $result = d24_jobs_release($order, $user);
                break;
            case 'timer':
                $result = d24_jobs_timer($order, $text('work_action'), $user);
                break;
            case 'confirm':
                $result = d24_jobs_confirm($order, $user);
                break;
            case 'notify_ready':
                $result = d24_jobs_notify_ready($order, $user);
                break;
            case 'undo':
                $result = d24_jobs_undo($order, (int) $text('log_id'), $user);
                break;
            case 'purge':
                $result = d24_jobs_purge($order, $user);
                break;
            case 'upload':
                $chunk = $_FILES['chunk'] ?? null;
                if (!is_array($chunk) || (int) ($chunk['error'] ?? 1) !== UPLOAD_ERR_OK || !is_uploaded_file((string) $chunk['tmp_name'])) {
                    $too_big = is_array($chunk) && in_array((int) ($chunk['error'] ?? 0), array(UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE), true);
                    d24_jobs_response(false, $too_big ? 'Serwer przyjmuje mniejsze fragmenty.' : 'Nie odebrano pliku.', $too_big ? 413 : 400);
                }
                $result = d24_jobs_upload_chunk($order, $user, $text('upload_id'), $text('name'), (int) $text('size'), (int) $text('offset'), (string) $chunk['tmp_name']);
                break;
            default:
                d24_jobs_response(false, 'Nieznana akcja.', 404);
        }
    }

    [$ok, $message, $code, $extra] = $result;
    d24_jobs_response($ok, $message, $code, $extra);
} catch (RuntimeException $error) {
    d24_jobs_response(false, $error->getMessage(), 500);
} catch (Throwable $error) {
    error_log('[Drukulator produkcja] ' . $error->getMessage() . ' @ ' . $error->getFile() . ':' . $error->getLine());
    d24_jobs_response(false, 'Błąd serwera. Spróbuj ponownie.', 500);
}
