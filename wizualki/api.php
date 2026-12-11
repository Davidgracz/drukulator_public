<?php
/**
 * Druk24 Wizualki — API aplikacji. Logowanie i uprawnienia jak w panelu pracowniczym (uprawnienie „proofs_manage”).
 */

declare(strict_types=1);

ini_set('display_errors', '0'); // ostrzeżenia PHP nie mogą psuć odpowiedzi JSON
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, no-cache, must-revalidate, max-age=0');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow');

function d24_proofs_api_response(bool $success, string $message, int $status = 200, array $extra = array()): void
{
    http_response_code($status);
    echo json_encode(array_merge(array('success' => $success, 'message' => $message), $extra), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}

$wp_load = dirname(__DIR__, 2) . '/wp-load.php';
if (!is_file($wp_load)) {
    d24_proofs_api_response(false, 'Nie znaleziono WordPressa.', 500);
}
require_once $wp_load;
require_once dirname(__DIR__) . '/staff-auth-lib.php';
require_once dirname(__DIR__) . '/wizualki-lib.php';

try {
    d24_staff_install();
    if (!d24_proofs_install()) {
        d24_proofs_api_response(false, 'Nie udało się przygotować tabel w bazie danych.', 500);
    }
    $user = d24_staff_current_user();
    if (!$user) {
        d24_proofs_api_response(false, 'Sesja wygasła. Zaloguj się ponownie.', 401);
    }
    if (!d24_proofs_can($user)) {
        d24_proofs_api_response(false, 'Twoje konto nie ma dostępu do wizualizacji.', 403);
    }

    $method = (string) ($_SERVER['REQUEST_METHOD'] ?? 'GET');
    if ($method === 'GET') {
        $action = (string) ($_GET['action'] ?? 'list');
        if ($action === 'list') {
            if (!get_transient('d24_proofs_cleanup')) {
                set_transient('d24_proofs_cleanup', 1, 6 * 3600);
                d24_proofs_cleanup();
            }
            $files_ok = true;
            $files_error = '';
            try {
                d24_proofs_dir();
            } catch (RuntimeException $error) {
                $files_ok = false;
                $files_error = $error->getMessage();
            }
            d24_proofs_api_response(true, 'OK', 200, array(
                'me' => array('id' => (int) $user['id'], 'name' => (string) $user['display_name'], 'is_admin' => !empty($user['is_admin']), 'can_orders' => d24_proofs_can_orders($user)),
                'csrf' => d24_staff_csrf_token(),
                'proofs' => d24_proofs_list(),
                'files_ok' => $files_ok,
                'files_error' => $files_error,
            ));
        }
        if ($action === 'detail') {
            $id = (int) ($_GET['id'] ?? 0);
            $detail = d24_proofs_detail($id);
            if (!$detail) {
                d24_proofs_api_response(false, 'Nie znaleziono wizualizacji.', 404);
            }
            d24_proofs_mark_seen($id);
            $detail['unseen'] = false;
            d24_proofs_api_response(true, 'OK', 200, array('proof' => $detail));
        }
        if ($action === 'orders' || $action === 'order') {
            if (!d24_proofs_can_orders($user)) {
                d24_proofs_api_response(false, 'Twoje konto nie ma dostępu do zleceń.', 403);
            }
            if ($action === 'orders') {
                d24_proofs_api_response(true, 'OK', 200, array('orders' => d24_proofs_orders_search($user, d24_proofs_clean_text(wp_unslash($_GET['q'] ?? ''), 80))));
            }
            $job = d24_proofs_order_get((string) wp_unslash($_GET['order_id'] ?? ''), $user);
            if (!$job) {
                d24_proofs_api_response(false, 'Nie znaleziono zlecenia.', 404);
            }
            d24_proofs_api_response(true, 'OK', 200, array(
                'order' => d24_proofs_order_card($job),
                'files' => d24_proofs_order_files($job),
                'proofs' => array_map(static fn(array $p): array => array_diff_key($p, array('token' => 1)), d24_proofs_for_order((string) $job['id'])),
            ));
        }
        d24_proofs_api_response(false, 'Nieznana akcja.', 404);
    }

    if ($method !== 'POST') {
        d24_proofs_api_response(false, 'Niedozwolona metoda.', 405);
    }

    $multipart = stripos((string) ($_SERVER['CONTENT_TYPE'] ?? ''), 'multipart/form-data') === 0;
    if ($multipart && !$_POST && (int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > 0) {
        d24_proofs_api_response(false, 'Serwer odrzucił tak duży zapis. Usuń największe grafiki albo zmniejsz je i spróbuj jeszcze raz.', 413); // przekroczony post_max_size
    }
    $data = $multipart ? wp_unslash($_POST) : json_decode((string) file_get_contents('php://input', false, null, 0, 1048576), true);
    if (!is_array($data)) {
        d24_proofs_api_response(false, 'Nieprawidłowe dane.', 400);
    }
    if (!is_string($data['csrf'] ?? null) || !d24_staff_verify_csrf($data['csrf'])) {
        d24_proofs_api_response(false, 'Sesja wymaga odświeżenia. Spróbuj jeszcze raz.', 403, array('csrf_expired' => true));
    }
    $action = is_string($data['action'] ?? null) ? $data['action'] : '';
    $text = static fn(string $key): string => is_scalar($data[$key] ?? null) ? (string) $data[$key] : '';

    if ($action === 'save') {
        $image = null;
        $file = $_FILES['image'] ?? null;
        if (is_array($file) && (int) ($file['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_NO_FILE) {
            if ((int) $file['error'] !== UPLOAD_ERR_OK || !is_uploaded_file((string) $file['tmp_name'])) {
                $too_big = in_array((int) $file['error'], array(UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE), true);
                d24_proofs_api_response(false, $too_big ? 'Serwer odrzucił obraz jako zbyt duży. Spróbuj z mniejszą wizualizacją.' : 'Nie odebrano obrazu.', $too_big ? 413 : 400);
            }
            $image = (string) $file['tmp_name'];
        }
        $result = d24_proofs_save((int) $text('id'), $data, $image, $user);
    } elseif ($action === 'extra_add') {
        $file = $_FILES['image'] ?? null;
        if (!is_array($file) || (int) ($file['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK || !is_uploaded_file((string) $file['tmp_name'])) {
            $too_big = is_array($file) && in_array((int) ($file['error'] ?? 0), array(UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE), true);
            d24_proofs_api_response(false, $too_big ? 'Serwer odrzucił obraz jako zbyt duży. Spróbuj z mniejszym plikiem.' : 'Nie odebrano obrazu.', $too_big ? 413 : 400);
        }
        $result = d24_proofs_extra_add((int) $text('id'), (string) $file['tmp_name'], $text('label'), $user, (int) $text('page'));
    } elseif ($action === 'extra_attach') {
        $result = d24_proofs_extra_attach((int) $text('id'), (int) $text('from'), $user);
    } elseif ($action === 'extra_remove') {
        $result = d24_proofs_extra_remove((int) $text('id'), (int) $text('image_id'), $user);
    } elseif ($action === 'send') {
        $result = d24_proofs_send((int) $text('id'), $text('subject'), $text('message'), $user);
    } elseif ($action === 'delete') {
        $result = d24_proofs_delete((int) $text('id'), $user);
    } elseif ($action === 'seen') {
        d24_proofs_mark_seen((int) $text('id'));
        $result = d24_proofs_result(true, 'OK');
    } else {
        d24_proofs_api_response(false, 'Nieznana akcja.', 404);
    }

    [$ok, $message, $code, $extra] = $result;
    d24_proofs_api_response($ok, $message, $code, $extra);
} catch (RuntimeException $error) {
    d24_proofs_api_response(false, $error->getMessage(), 500);
} catch (Throwable $error) {
    error_log('[Drukulator wizualki] ' . $error->getMessage() . ' @ ' . $error->getFile() . ':' . $error->getLine());
    d24_proofs_api_response(false, 'Błąd serwera. Spróbuj ponownie.', 500);
}
