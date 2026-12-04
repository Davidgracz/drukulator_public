<?php
/**
 * Strona akceptacji wizualizacji dla klienta. Dostęp przez długi, losowy link z maila (bez logowania).
 *
 *   wizualka.php?t=TOKEN            strona z wizualizacją i przyciskami odpowiedzi
 *   wizualka.php?t=TOKEN&img=N      obraz wersji N (tylko takie, które wyszły do klienta)
 *   wizualka.php?t=TOKEN&img=N&x=ID obraz dodatkowy wersji N (wysyłka z kilkoma obrazami)
 *   wizualka.php?t=TOKEN&a=ok       to samo co strona, z otwartym potwierdzeniem akceptacji (przycisk z maila)
 *   POST                            odpowiedź klienta; sam odczyt strony niczego nie zatwierdza
 */

declare(strict_types=1);

ini_set('display_errors', '0');
header('Cache-Control: private, no-store, max-age=0');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: no-referrer');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');

$wp_load = dirname(__DIR__) . '/wp-load.php';
if (!is_file($wp_load)) {
    http_response_code(500);
    exit('Nie znaleziono WordPressa.');
}
require_once $wp_load;
require_once __DIR__ . '/wizualki-lib.php';

if (!defined('DRUKULATOR_CONTACT_EMAIL')) {
    define('DRUKULATOR_CONTACT_EMAIL', 'biuro@druk24.szczecin.pl');
}

function d24_proofs_public_csrf(string $token, int $version): string
{
    return hash_hmac('sha256', 'proof|' . $token . '|' . $version, wp_salt('nonce'));
}

function d24_proofs_public_page(int $status, string $title, string $body, string $head_extra = ''): void
{
    http_response_code($status);
    header('Content-Type: text/html; charset=utf-8');
    echo '<!doctype html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">';
    echo '<meta name="robots" content="noindex,nofollow,noarchive"><title>' . esc_html($title) . ' – Druk24</title>';
    echo '<style>' . d24_proofs_public_css() . '</style>' . $head_extra . '</head><body><main>';
    echo '<div class="brand">DRUK<span>24</span> <small>Szczecin</small></div>' . $body . '</main></body></html>';
    exit;
}

function d24_proofs_public_css(): string
{
    return <<<'CSS'
:root{color-scheme:light;--ink:#0f172a;--muted:#5b6678;--line:#dbe2ea;--ok:#15803d;--ok-bg:#e8f6ee;--warn:#b45309;--warn-bg:#fdf3dc;--blue:#0b7fc7}
*{box-sizing:border-box}
body{margin:0;background:#eef2f6;color:var(--ink);font:16px/1.6 Arial,Helvetica,sans-serif}
main{width:min(100%,980px);margin:0 auto;padding:22px 14px 56px}
.brand{font-weight:900;font-size:26px;letter-spacing:-1px;margin:4px 2px 18px}
.brand span{color:var(--blue)}
.brand small{font-size:12px;font-weight:700;letter-spacing:.18em;text-transform:uppercase;color:var(--muted);margin-left:6px}
.card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:clamp(16px,3.5vw,28px);box-shadow:0 10px 30px rgba(15,23,42,.06)}
h1{margin:0 0 4px;font-size:clamp(22px,4.4vw,30px);line-height:1.25}
.meta{margin:0 0 18px;color:var(--muted);font-size:14px}
.shot{display:block;margin:0 0 6px;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:#fff}
.shot img{display:block;width:100%;height:auto}
.hint{margin:0 0 22px;color:var(--muted);font-size:13px}
.choice{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:6px 0 4px}
.choice button{font:inherit;font-weight:700;font-size:18px;padding:18px 14px;border-radius:12px;border:2px solid var(--ink);background:#fff;color:var(--ink);cursor:pointer}
.choice button:focus-visible,.send:focus-visible,textarea:focus-visible,input:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.choice .yes{background:var(--ok);border-color:var(--ok);color:#fff}
.choice button[aria-pressed=true]{box-shadow:0 0 0 4px rgba(11,127,199,.35)}
.panel{margin-top:16px;padding:16px;border:1px solid var(--line);border-radius:12px;background:#f8fafc}
.js .panel{display:none}
.js .panel.open{display:block}
.panel h2{margin:0 0 8px;font-size:17px}
.panel p{margin:0 0 12px;color:var(--muted);font-size:14px}
label{display:block;margin:10px 0 5px;font-size:14px;font-weight:700}
textarea,input[type=text]{width:100%;font:inherit;padding:11px 12px;border:1px solid #b9c4d1;border-radius:9px;background:#fff;color:var(--ink)}
textarea{min-height:130px;resize:vertical}
.send{margin-top:14px;font:inherit;font-weight:700;font-size:16px;padding:14px 22px;border:0;border-radius:10px;background:var(--ink);color:#fff;cursor:pointer}
.send.green{background:var(--ok)}
.hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.banner{margin:0 0 18px;padding:14px 16px;border-radius:12px;font-size:15px}
.banner.ok{background:var(--ok-bg);border:1px solid #9fd5b4;color:#14532d}
.banner.warn{background:var(--warn-bg);border:1px solid #efce87;color:#7c3d06}
.banner.err{background:#fde8e8;border:1px solid #f1b0b0;color:#7f1d1d}
.banner strong{display:block;margin-bottom:2px}
.setno{margin:14px 0 6px;font-weight:700;font-size:14px;color:var(--muted)}
.quote{margin:8px 0 0;padding:10px 14px;border-left:4px solid #c3cdd9;background:#fff;white-space:pre-wrap;font-size:14px}
.foot{margin-top:22px;color:var(--muted);font-size:13px}
.foot a{color:#075985}
.again{margin-top:8px;font:inherit;font-size:14px;background:none;border:0;color:#075985;text-decoration:underline;cursor:pointer;padding:0}
@media(max-width:520px){.choice{grid-template-columns:1fr}}
CSS;
}

function d24_proofs_public_stream(array $proof, int $version_no, int $extra_id = 0): void
{
    $public = d24_proofs_public_version($proof);
    $row = $public && $version_no <= (int) $public['version'] ? d24_proofs_version_row((int) $proof['id'], $version_no) : null;
    $path = '';
    if ($row && !empty($row['sent_at'])) {
        if ($extra_id > 0) {   // obraz dodatkowy tej samej, już wysłanej wersji
            $extra = d24_proofs_extra_row((int) $proof['id'], $extra_id);
            $row = $extra && (int) $extra['version'] === $version_no ? $extra : null;
        }
        try {
            $path = $row ? d24_proofs_file_path($row) : '';
        } catch (RuntimeException $ignored) {
            $path = '';
        }
    }
    if ($path === '' || !is_file($path)) {
        http_response_code(404);
        header('Content-Type: text/plain; charset=utf-8');
        exit('Nie ma takiego obrazu.');
    }
    header('Content-Type: image/jpeg');
    header('Content-Length: ' . (string) filesize($path));
    header('Content-Security-Policy: sandbox');
    header('Cache-Control: private, max-age=3600');   // obraz wersji nigdy się nie zmienia
    if (!empty($_GET['dl'])) {
        header('Content-Disposition: attachment; filename="druk24-wizualizacja-v' . $version_no . ($extra_id > 0 ? '-' . $extra_id : '') . '.jpg"');
    }
    while (ob_get_level() > 0) {
        ob_end_clean();
    }
    readfile($path);
    exit;
}

function d24_proofs_public_not_found(): void
{
    d24_proofs_public_page(404, 'Nie znaleziono wizualizacji', '<div class="card"><h1>Nie znaleziono wizualizacji</h1><p>Ten link jest nieprawidłowy albo wizualizacja została już usunięta.</p>'
        . '<p class="foot">Napisz do nas: <a href="mailto:' . esc_attr(DRUKULATOR_CONTACT_EMAIL) . '">' . esc_html(DRUKULATOR_CONTACT_EMAIL) . '</a></p></div>');
}

try {
    if (!d24_proofs_install()) {
        d24_proofs_public_page(503, 'Chwilowa przerwa', '<div class="card"><h1>Chwilowa przerwa</h1><p>Spróbuj za kilka minut.</p></div>');
    }
    $method = (string) ($_SERVER['REQUEST_METHOD'] ?? 'GET');
    $source = $method === 'POST' ? $_POST : $_GET;
    $token = is_string($source['t'] ?? null) ? strtolower(trim((string) wp_unslash($source['t']))) : '';
    $proof = d24_proofs_by_token($token);
    if (!$proof) {
        d24_proofs_public_not_found();
    }

    if ($method === 'GET' && isset($_GET['img'])) {
        d24_proofs_public_stream($proof, (int) $_GET['img'], (int) ($_GET['x'] ?? 0));
    }

    $error = '';
    $input = array('response' => '', 'comment' => '', 'name' => '');
    if ($method === 'POST') {
        $post = wp_unslash($_POST);
        $version_no = (int) ($post['version'] ?? 0);
        $csrf = is_string($post['csrf'] ?? null) ? $post['csrf'] : '';
        $input = array(
            'response' => is_string($post['response'] ?? null) ? $post['response'] : '',
            'comment' => is_string($post['comment'] ?? null) ? $post['comment'] : '',
            'name' => is_string($post['name'] ?? null) ? $post['name'] : '',
        );
        if (!empty($post['website'])) {
            // pole-pułapka dla botów: udajemy sukces
            wp_safe_redirect(d24_proofs_url($proof, '&done=ok'));
            exit;
        }
        if (!hash_equals(d24_proofs_public_csrf($token, $version_no), $csrf)) {
            $error = 'Formularz wygasł. Odśwież stronę i spróbuj jeszcze raz.';
        } else {
            [$ok, $message, $code] = d24_proofs_respond($proof, $version_no, $input['response'], $input['comment'], $input['name']);
            if ($ok) {
                wp_safe_redirect(d24_proofs_url($proof, '&done=' . ($input['response'] === 'ok' ? 'ok' : 'changes')));
                exit;
            }
            $error = $message;
            http_response_code($code >= 400 && $code < 600 ? $code : 400);
            $proof = d24_proofs_by_token($token) ?: $proof;
        }
    }

    $version = d24_proofs_public_version($proof);
    if (!$version) {
        d24_proofs_public_page(200, (string) $proof['title'], '<div class="card"><h1>' . esc_html((string) $proof['title']) . '</h1><p>Ta wizualizacja jest jeszcze w przygotowaniu. Dostaniesz maila, gdy będzie gotowa do akceptacji.</p></div>');
    }
    $version_no = (int) $version['version'];
    $title = (string) $proof['title'];
    $response = (string) $version['response'];
    $done = is_string($_GET['done'] ?? null) ? (string) $_GET['done'] : '';
    $open = is_string($_GET['a'] ?? null) && in_array($_GET['a'], array('ok', 'changes'), true) ? (string) $_GET['a'] : '';
    if ($input['response'] === 'ok' || $input['response'] === 'changes') {
        $open = $input['response'];
    }
    $set = d24_proofs_public_set($proof, $version);
    $many = count($set) > 1;
    $csrf = d24_proofs_public_csrf($token, $version_no);

    $body = '<div class="card">';
    $body .= '<h1>' . esc_html($title) . '</h1>';
    $body .= '<p class="meta">Wizualizacja do akceptacji' . ($version_no > 1 ? ' · wersja ' . $version_no : '') . ' · ' . esc_html(d24_proofs_local($version['sent_at'])) . '</p>';
    if ($error !== '') {
        $body .= '<div class="banner err" role="alert"><strong>Nie udało się zapisać odpowiedzi</strong>' . esc_html($error) . '</div>';
    }
    if ($done === 'ok') {
        $body .= '<div class="banner ok" role="status"><strong>Dziękujemy, wizualizacja zaakceptowana.</strong>Przekazaliśmy to do realizacji. Gdyby coś się zmieniło, napisz lub zadzwoń do nas.</div>';
    } elseif ($done === 'changes') {
        $body .= '<div class="banner warn" role="status"><strong>Dziękujemy, uwagi dotarły do nas.</strong>Naniesiemy poprawki i wyślemy nową wersję do akceptacji.</div>';
    } elseif ($response === 'ok') {
        $body .= '<div class="banner ok"><strong>Ta wersja jest zaakceptowana.</strong>' . ((string) $version['responded_at'] !== '' ? esc_html(d24_proofs_local($version['responded_at'])) : '') . '</div>';
    } elseif ($response === 'changes') {
        $body .= '<div class="banner warn"><strong>Poprosiłeś(-aś) o poprawki.</strong>Pracujemy nad nową wersją.'
            . ((string) $version['response_comment'] !== '' ? '<div class="quote">' . esc_html((string) $version['response_comment']) . '</div>' : '') . '</div>';
    }
    foreach ($set as $index => $image) {
        $img = d24_proofs_url($proof, '&img=' . $version_no . ($image['x'] > 0 ? '&x=' . $image['x'] : ''));
        if ($many) {
            $body .= '<p class="setno">Obraz ' . ($index + 1) . ' z ' . count($set) . '</p>';
        }
        $body .= '<a class="shot" href="' . esc_url($img) . '" target="_blank" rel="noopener"><img src="' . esc_url($img) . '" alt="Wizualizacja' . ($many ? ' ' . ($index + 1) : '') . ': ' . esc_attr($title) . '"></a>';
    }
    $body .= '<p class="hint">Kliknij obraz, aby powiększyć. Kolory na ekranie mogą minimalnie różnić się od gotowego nadruku.</p>';

    $body .= '<form method="post" action="' . esc_url(d24_proofs_url($proof)) . '" id="answer">';
    $body .= '<input type="hidden" name="t" value="' . esc_attr($token) . '"><input type="hidden" name="version" value="' . $version_no . '"><input type="hidden" name="csrf" value="' . esc_attr($csrf) . '">';
    $body .= '<div class="hp" aria-hidden="true"><label>Strona www<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>';
    if ($response === '' && $done === '') {
        $body .= '<h2 style="margin:0 0 8px;font-size:18px">' . ($many ? 'Czy wizualizacje są w porządku?' : 'Czy wizualizacja jest w porządku?') . '</h2>';
        if ($many) {
            $body .= '<p class="hint">Odpowiedź dotyczy wszystkich ' . count($set) . ' obrazów razem. Jeśli wybierasz jeden z nich albo któryś trzeba zmienić, napisz to w uwagach (podaj numer obrazu).</p>';
        }
    } elseif ($done === '') {
        $body .= '<button type="button" class="again" id="again">Chcę zmienić odpowiedź</button>';
    }
    $show_choice = $done === '' ;
    $body .= '<div id="choiceWrap"' . ($response !== '' && $done === '' && $open === '' ? ' hidden' : '') . '>';
    if ($show_choice) {
        $body .= '<div class="choice"><button type="button" class="yes" data-pick="ok" aria-pressed="' . ($open === 'ok' ? 'true' : 'false') . '">Wszystko OK</button>'
            . '<button type="button" data-pick="changes" aria-pressed="' . ($open === 'changes' ? 'true' : 'false') . '">Mam uwagi</button></div>';
        $body .= '<div class="panel' . ($open === 'ok' ? ' open' : '') . '" id="panel-ok"><h2>Potwierdź akceptację</h2>'
            . '<p>' . ($many ? 'Akceptujesz wszystkie ' . count($set) . ' wizualizacje w takiej postaci, w jakiej je widzisz.' : 'Akceptujesz wizualizację w takiej postaci, w jakiej ją widzisz.') . ' Po akceptacji zlecenie idzie do realizacji.</p>'
            . '<label for="okName">Imię i nazwisko (nieobowiązkowo)</label><input type="text" id="okName" name="name" maxlength="80" autocomplete="name" value="' . esc_attr($open === 'ok' ? $input['name'] : '') . '">'
            . '<button type="submit" class="send green" name="response" value="ok">Potwierdzam akceptację</button></div>';
        $body .= '<div class="panel' . ($open === 'changes' ? ' open' : '') . '" id="panel-changes"><h2>Co mamy poprawić?</h2>'
            . '<p>Opisz zmiany własnymi słowami, np. „napis na plecach większy”, „inny kolor koszulki”.' . ($many ? ' Napisz też, którego obrazu dotyczą (np. „obraz 2”) albo który wybierasz.' : '') . '</p>'
            . '<label for="comment">Twoje uwagi</label><textarea id="comment" name="comment" maxlength="2000">' . esc_textarea($open === 'changes' ? $input['comment'] : '') . '</textarea>'
            . '<button type="submit" class="send" name="response" value="changes">Wyślij uwagi</button></div>';
    }
    $body .= '</div></form>';
    $body .= '<p class="foot">Pytania? Odpowiedz na maila albo napisz: <a href="mailto:' . esc_attr(DRUKULATOR_CONTACT_EMAIL) . '">' . esc_html(DRUKULATOR_CONTACT_EMAIL) . '</a></p>';
    $body .= '</div>';
    $body .= <<<'JS'
<script>
(function(){
  document.documentElement.className+=' js';
  var wrap=document.getElementById('choiceWrap'),again=document.getElementById('again'),form=document.getElementById('answer');
  if(!form)return;
  var picks=form.querySelectorAll('[data-pick]');
  function show(kind){
    picks.forEach(function(b){b.setAttribute('aria-pressed',b.dataset.pick===kind?'true':'false')});
    ['ok','changes'].forEach(function(k){var p=document.getElementById('panel-'+k);if(p)p.classList.toggle('open',k===kind)});
    var target=document.getElementById(kind==='ok'?'okName':'comment');
    if(target&&kind)setTimeout(function(){target.focus({preventScroll:false})},0);
  }
  picks.forEach(function(b){b.addEventListener('click',function(){show(b.dataset.pick)})});
  if(again)again.addEventListener('click',function(){wrap.hidden=false;again.hidden=true});
})();
</script>
JS;
    d24_proofs_public_page($error !== '' ? 400 : 200, $title, $body);
} catch (Throwable $error) {
    error_log('[Drukulator wizualka] ' . $error->getMessage() . ' @ ' . $error->getFile() . ':' . $error->getLine());
    d24_proofs_public_page(500, 'Błąd', '<div class="card"><h1>Coś poszło nie tak</h1><p>Spróbuj ponownie za chwilę albo napisz na ' . esc_html(DRUKULATOR_CONTACT_EMAIL) . '.</p></div>');
}
