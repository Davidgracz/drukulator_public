<?php
// Atrapa logowania pracowników: ciasteczko „staff” = off (wylogowany) | noperm (bez uprawnienia) | brak (pracownik z uprawnieniem proofs_manage).
if (!defined('ABSPATH')) { exit; }
function d24_staff_install(): bool { return true; }
function d24_staff_gate_is_open(): bool { return true; }
function d24_staff_current_user(bool $fresh = false): ?array
{
    $mode = $_COOKIE['staff'] ?? '';
    if ($mode === 'off') { return null; }
    return array('id' => 7, 'username' => 'dawid', 'display_name' => 'Dawid Gracz', 'permissions' => $mode === 'noperm' ? array('orders_view') : array('proofs_manage'), 'is_admin' => false);
}
function d24_staff_csrf_token(): string { return 'tok-test'; }
function d24_staff_verify_csrf(string $t): bool { return $t === 'tok-test'; }
