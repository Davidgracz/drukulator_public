#!/bin/sh
# Sprawdza wtyczkę „Druk24 Cennik” na prawdziwym data/prices.json (bez WordPressa, na atrapach funkcji WP).
# Użycie: sh wtyczka-cennik/tests/run.sh   (wymaga php i python3)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/wp"
ln -s "$REPO" "$TMP/wp/drukulator"
export D24_ABSPATH="$TMP/wp/" D24_OUT="$TMP/out"
php "$HERE/render_all.php" > /dev/null
python3 -I "$HERE/verify.py" | tail -1
python3 -I "$HERE/placement.py" | tail -1
php "$HERE/behav.php"
python3 "$HERE/../tools/podmien_ceny_ulotki_i_plakaty.py" "$HERE/fixtures/ulotki-i-plakaty-oryginal.txt" "$TMP/strona.txt" | head -1
python3 -I "$HERE/page_check_spans.py" "$HERE/fixtures/ulotki-i-plakaty-oryginal.txt" "$TMP/strona.txt" "$REPO/data/prices.json"
for p in plotno:obrazy-na-plotnie oprawa:oprawa; do
  python3 "$HERE/../tools/podmien_ceny_plotno_i_oprawa.py" "${p%%:*}" "$HERE/fixtures/${p##*:}-oryginal.txt" "$TMP/strona.txt" | head -1
  python3 -I "$HERE/page_check_spans.py" "$HERE/fixtures/${p##*:}-oryginal.txt" "$TMP/strona.txt" "$REPO/data/prices.json"
done
for p in sluby:sluby-wesela-imprezy inne:inne; do
  python3 "$HERE/../tools/podmien_ceny_sluby_i_inne.py" "${p%%:*}" "$HERE/fixtures/${p##*:}-oryginal.txt" "$TMP/strona.txt" | head -1
  python3 -I "$HERE/page_check_spans.py" "$HERE/fixtures/${p##*:}-oryginal.txt" "$TMP/strona.txt" "$REPO/data/prices.json"
done
