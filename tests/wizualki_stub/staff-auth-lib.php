<?php
// Atrapa logowania pracowników: ciasteczko „staff” = off (wylogowany) | noperm (tylko podgląd zleceń, bez wizualizacji)
// | worker (zlecenia: podgląd i statusy, bez pełnego dostępu) | full (wizualizacje + zlecenia z pełnym dostępem) | brak (pracownik tylko z uprawnieniem proofs_manage).
if (!defined('ABSPATH')) { exit; }
function d24_staff_install(): bool { return true; }
function d24_staff_gate_is_open(): bool { return true; }
function d24_staff_current_user(bool $fresh = false): ?array
{
    $mode = $_COOKIE['staff'] ?? '';
    if ($mode === 'off') { return null; }
    $permissions = array('noperm' => array('orders_view'), 'worker' => array('orders_view', 'orders_status'), 'full' => array('proofs_manage', 'orders_view', 'orders_production'))[$mode] ?? array('proofs_manage');
    if ($mode === 'worker') { // pracownik od zleceń, bez pełnego dostępu (obsługuje zlecenia, ale cudzych nie przesuwa)
        return array('id' => 8, 'username' => 'ola', 'display_name' => 'Ola Pracownik', 'permissions' => $permissions, 'is_admin' => false);
    }
    return array('id' => 7, 'username' => 'dawid', 'display_name' => 'Dawid Gracz', 'permissions' => $permissions, 'is_admin' => false);
}
function d24_staff_csrf_token(): string { return 'tok-test'; }
function d24_staff_verify_csrf(string $t): bool { return $t === 'tok-test'; }
function d24_staff_list_users(): array
{
    return array(array('id' => 7, 'display_name' => 'Dawid Gracz', 'active' => true, 'permissions' => array('proofs_manage', 'orders_view', 'orders_production')));
}
function d24_staff_can(string $permission): bool
{
    $user = d24_staff_current_user();
    return $user && (!empty($user['is_admin']) || in_array($permission, (array) $user['permissions'], true));
}
function d24_staff_permissions_catalog(): array { return array('orders_view' => 'Podgląd zleceń', 'orders_production' => 'Produkcja'); }
