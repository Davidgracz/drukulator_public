"""0.26.58: analityka wg urządzenia — godziny, kategorie, wyszukiwania i kliknięcia w telefon / e-mail osobno dla telefonu, tabletu i komputera;
sesje z kontaktem w lejku; aktualizacja bazy 2.3 → 2.4 (atrapa WordPressa z SQLite)."""
import shutil,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
if not shutil.which('php'):
    print('UWAGA: brak php — pominięto test analityki wg urządzenia'); raise SystemExit(0)
for mode in ('fresh','upgrade'):
    r=subprocess.run(['php',str(root/'tests/analytics_device_02658_harness.php'),str(root),mode],capture_output=True,text=True)
    assert r.returncode==0,(mode,r.stdout,r.stderr)
    assert f'OK {mode}' in r.stdout,r.stdout
for f in ('analytics-v2-lib.php','analytics-track.php','staff-api.php'):
    lint=subprocess.run(['php','-l',str(root/f)],capture_output=True,text=True); assert lint.returncode==0,f+lint.stdout+lint.stderr
print('PASS analytics_device_02658',flush=True)
