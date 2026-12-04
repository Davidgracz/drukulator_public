<?php
/**
 * Druk24 Produkcja — miniatury zleceń: rozpoznanie obrazu po zawartości pliku i mała kopia (dłuższy bok 240 px) w GD.
 * Miniatury leżą w folderze `_thumbs` obok plików zleceń (poza stroną) i znikają razem z plikiem.
 * Nie zależy od Wizualek ani od niczego poza lib.php.
 */

declare(strict_types=1);

const D24_JOBS_THUMB_SIZE = 240;
const D24_JOBS_THUMB_MAX_PIXELS = 40000000;
const D24_JOBS_THUMB_MAX_SVG = 524288;

/** Czy nazwa wygląda na obraz, który da się pokazać jako miniaturę (rozstrzyga potem zawartość pliku). */
function d24_jobs_image_name(string $name): bool
{
    return in_array(strtolower((string) pathinfo($name, PATHINFO_EXTENSION)), array('jpg', 'jpeg', 'png', 'webp', 'gif', 'svg'), true);
}

/** Typ obrazu po samej zawartości (rozszerzenie można podrobić); pusty, gdy to nie obraz obsługiwany jako miniatura. */
function d24_jobs_sniff_image(string $path): string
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
function d24_jobs_jpeg_orientation(string $path): int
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
            if ($ifd < 0 || $ifd + 2 > $length) {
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
function d24_jobs_memory_free(): ?int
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

/** Miniatura rastrowego obrazu przez GD: ['type' => …, 'data' => …] albo null, gdy się nie da (brak GD, za duży obraz, uszkodzony plik). */
function d24_jobs_thumb_build(string $path, string $type): ?array
{
    $loaders = array('image/png' => 'imagecreatefrompng', 'image/jpeg' => 'imagecreatefromjpeg', 'image/webp' => 'imagecreatefromwebp', 'image/gif' => 'imagecreatefromgif');
    if (!function_exists('imagecreatetruecolor') || !isset($loaders[$type]) || !function_exists($loaders[$type])) {
        return null;
    }
    $info = @getimagesize($path);
    if (!$info || $info[0] < 1 || $info[1] < 1 || $info[0] * $info[1] > D24_JOBS_THUMB_MAX_PIXELS) {
        return null;
    }
    $free = d24_jobs_memory_free();
    if ($free !== null && $info[0] * $info[1] * 6 > $free) {
        return null;   // nie ryzykujemy błędu „Allowed memory size exhausted”
    }
    $source = @$loaders[$type]($path);
    if (!$source) {
        return null;
    }
    $scale = min(1.0, D24_JOBS_THUMB_SIZE / max($info[0], $info[1]));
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
        $turn = array(3 => 180, 6 => -90, 8 => 90)[d24_jobs_jpeg_orientation($path)] ?? 0;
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

function d24_jobs_thumb_path(int $file_id, string $type): string
{
    return d24_jobs_dir('_thumbs') . DIRECTORY_SEPARATOR . $file_id . ($type === 'image/png' ? '.png' : '.jpg');
}

/**
 * Miniatura pliku zlecenia: ['type' => …, 'data' => …] albo null, gdy to nie obraz albo nie da się go zmniejszyć.
 * Zmniejszony obraz zapisuje się na dysku, więc każdy plik jest dekodowany tylko raz. SVG zwracamy bez zmian (jest mały).
 */
function d24_jobs_thumb(array $file): ?array
{
    $id = (int) $file['id'];
    try {
        foreach (array('image/jpeg', 'image/png') as $cached) {
            $cache = d24_jobs_thumb_path($id, $cached);
            if (is_file($cache)) {
                $data = (string) @file_get_contents($cache);
                if ($data !== '') {
                    return array('type' => $cached, 'data' => $data);
                }
            }
        }
    } catch (RuntimeException $ignored) {
        // Nie ma gdzie trzymać miniatur: zrobimy ją od nowa i nie zapiszemy.
    }
    $path = d24_jobs_file_path($file);
    if (!is_file($path)) {
        return null;
    }
    $type = d24_jobs_sniff_image($path);
    if ($type === '') {
        return null;
    }
    if ($type === 'image/svg+xml') {
        $size = (int) @filesize($path);
        return $size > 0 && $size <= D24_JOBS_THUMB_MAX_SVG ? array('type' => $type, 'data' => (string) @file_get_contents($path)) : null;
    }
    $thumb = d24_jobs_thumb_build($path, $type);
    if ($thumb) {
        try {
            $target = d24_jobs_thumb_path($id, $thumb['type']);
            $temp = $target . '.' . bin2hex(random_bytes(4)) . '.tmp';
            if (@file_put_contents($temp, $thumb['data']) !== false) {
                @chmod($temp, 0600);
                if (!@rename($temp, $target)) {
                    @unlink($temp);
                }
            }
        } catch (RuntimeException $ignored) {
            // Miniatura i tak trafia do odpowiedzi; zabraknie tylko zapisu na później.
        }
    }
    return $thumb;
}

/** Kasuje zapisaną miniaturę razem z plikiem zlecenia. */
function d24_jobs_thumb_drop(int $file_id): void
{
    try {
        foreach (array('image/jpeg', 'image/png') as $type) {
            @unlink(d24_jobs_thumb_path($file_id, $type));
        }
    } catch (RuntimeException $ignored) {
        // Brak folderu na pliki: nie ma też czego kasować.
    }
}
