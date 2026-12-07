"""Araç 52 demosunu tek komutla başlatır: veritabanını siler, API'yi, paneli ve simülatörü açar."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "fleetguard.db"
API_URL = "http://127.0.0.1:8000"
DEMO_ARGS = ["--machine-ids", "52", "--start", "2015-12-28T00:00:00", "--max-hours", "55", "--interval", "2"]


def commands(python: str = sys.executable) -> dict[str, list[str]]:
    return {
        "api": [python, "-m", "uvicorn", "api.main:app"],
        "panel": [python, "-m", "streamlit", "run", "dashboard/app.py"],
        "simulator": [python, "simulator/simulator.py", *DEMO_ARGS],
    }


def reset_database(path: Path = DB_PATH) -> bool:
    if path.exists():
        path.unlink()
        return True
    return False


def api_is_up(url: str = API_URL) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/vehicles", timeout=2):
            return True
    except OSError:
        return False


def wait_for_api(url: str = API_URL, timeout: float = 60) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if api_is_up(url):
            return True
        time.sleep(0.5)
    return False


def main() -> int:
    if api_is_up():
        print("8000 portunda çalışan bir API var. Önce onu kapatın (Ctrl+C), sonra tekrar deneyin.")
        return 1
    try:
        if reset_database():
            print("fleetguard.db silindi.")
    except PermissionError:
        print("fleetguard.db silinemedi. Açık bir API ya da program kullanıyor olabilir, kapatıp tekrar deneyin.")
        return 1

    cmds = commands()
    processes: list[subprocess.Popen] = []
    try:
        print("API başlatılıyor...")
        processes.append(subprocess.Popen(cmds["api"], cwd=ROOT))
        if not wait_for_api():
            print("API 60 saniye içinde açılmadı. Terminaldeki hata mesajına bakın.")
            return 1
        print("Panel başlatılıyor: http://localhost:8501")
        processes.append(subprocess.Popen(cmds["panel"], cwd=ROOT))
        time.sleep(3)
        print("Araç 52 demosu başlıyor. Yaklaşık 4 dakika sürer. Durdurmak için Ctrl+C.")
        subprocess.run(cmds["simulator"], cwd=ROOT, check=False)
        print("Demo bitti. API ve panel açık kalıyor. Kapatmak için Ctrl+C.")
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Kapatılıyor...")
    finally:
        for process in reversed(processes):
            process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())