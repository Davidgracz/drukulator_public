<?php
// Atrapa wysyłki poczty: zapisuje każdą wiadomość do mails.jsonl w katalogu testowym.
if (!defined('ABSPATH')) { exit; }
function d24_mail_send(string $category, string $order_id, $to, string $subject, string $message, $headers = array(), $attachments = array()): bool
{
    $files = array();
    foreach ((array) $attachments as $path) {
        $files[] = array('name' => basename((string) $path), 'exists' => is_file((string) $path), 'size' => is_file((string) $path) ? filesize((string) $path) : 0,
            'jpeg' => is_file((string) $path) && file_get_contents((string) $path, false, null, 0, 3) === "\xFF\xD8\xFF");
    }
    $line = json_encode(array('category' => $category, 'order_id' => $order_id, 'to' => $to, 'subject' => $subject, 'message' => $message, 'headers' => $headers, 'attachments' => $files), JSON_UNESCAPED_UNICODE);
    file_put_contents(getenv('D24_STUB_DIR') . '/mails.jsonl', $line . "\n", FILE_APPEND);
    return getenv('D24_STUB_MAIL_FAIL') !== '1';
}
