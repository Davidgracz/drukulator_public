"""0.26.56: adres nadawcy maili z wizualizacją — domyślnie koszulki@druk24.szczecin.pl (odpowiedzi klientów trafiają do skrzynki koszulek),
stała D24_PROOFS_FROM_EMAIL go zmienia, a pusta albo niepoprawna przywraca adres biura."""
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
checks = 0
fails = []
def check(cond, label):
    global checks
    checks += 1
    if not cond:
        fails.append(label); print('FAIL', label, flush=True)

script = f'''<?php
$mode = $argv[1] ?? '';
if ($mode === 'empty') define('D24_PROOFS_FROM_EMAIL', '');
if ($mode === 'bad') define('D24_PROOFS_FROM_EMAIL', 'to-nie-adres');
if ($mode === 'custom') define('D24_PROOFS_FROM_EMAIL', 'inne@druk24.szczecin.pl');
require {str(root / 'tests/wizualki_stub/wp-load.php')!r};
require {str(root / 'wizualki-lib.php')!r};
echo d24_proofs_sender_email('biuro@druk24.szczecin.pl');
'''
with tempfile.NamedTemporaryFile('w', suffix='.php', delete=False) as handle:
    handle.write(script)
    path = handle.name
def sender(mode):
    out = subprocess.run(['php', path, mode], capture_output=True, text=True).stdout.strip().splitlines()
    return out[-1] if out else ''
check(sender('default') == 'koszulki@druk24.szczecin.pl', 'domyślnie koszulki@')
check(sender('custom') == 'inne@druk24.szczecin.pl', 'stała D24_PROOFS_FROM_EMAIL zmienia nadawcę')
check(sender('empty') == 'biuro@druk24.szczecin.pl', 'pusta stała przywraca adres biura')
check(sender('bad') == 'biuro@druk24.szczecin.pl', 'niepoprawny adres przywraca adres biura')
Path(path).unlink(missing_ok=True)
print(f'{checks} sprawdzeń, {len(fails)} błędów')
raise SystemExit(1 if fails else 0)
