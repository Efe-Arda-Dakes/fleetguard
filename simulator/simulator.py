"""CSV telemetrisini FleetGuard API'sine zaman ölçekli gönderen IoT simülatörü."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd
import requests

REQUIRED_COLUMNS = ("machineID", "datetime", "volt", "rotate", "pressure", "vibration")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="FleetGuard telemetri simülatörü")
    parser.add_argument(
        "--csv", type=Path, default=Path("data/raw/PdM_telemetry.csv"),
        help="PdM_telemetry.csv dosyasının yolu",
    )
    parser.add_argument("--api-base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--machines", type=int, default=10, help="Demo için araç sayısı")
    parser.add_argument("--machine-ids", type=int, nargs="+", help="Gönderilecek belirli makine numaraları")
    parser.add_argument("--interval", type=float, default=1.0, help="Her veri saati arasındaki bekleme")
    parser.add_argument("--start", help="ISO 8601 başlangıç zamanı, örn. 2015-06-10")
    parser.add_argument("--max-hours", type=int, help="Demo için gönderilecek en fazla saat")
    parser.add_argument("--retry-delay", type=float, default=2.0, help="API hatasından sonra bekleme")
    return parser.parse_args()


def load_telemetry(csv_path: Path, machine_count: int, start: str | None, selected_ids: list[int] | None = None) -> pd.DataFrame:
    if machine_count <= 0:
        raise ValueError("--machines pozitif olmalıdır")
    if not csv_path.exists():
        raise FileNotFoundError(f"Telemetri dosyası bulunamadı: {csv_path}")

    data = pd.read_csv(csv_path, parse_dates=["datetime"])
    missing = set(REQUIRED_COLUMNS) - set(data.columns)
    if missing:
        raise ValueError(f"CSV'de eksik sütunlar var: {', '.join(sorted(missing))}")

    machine_ids = selected_ids if selected_ids else sorted(data["machineID"].unique())[:machine_count]
    data = data.loc[data["machineID"].isin(machine_ids), list(REQUIRED_COLUMNS)].copy()
    if start:
        start_time = pd.Timestamp(start)
        data = data.loc[data["datetime"] >= start_time]
    return data.sort_values(["datetime", "machineID"]).reset_index(drop=True)


def telemetry_payload(row: pd.Series) -> dict[str, int | float | str]:
    return {
        "machineID": int(row.machineID),
        "datetime": pd.Timestamp(row.datetime).isoformat(),
        "volt": float(row.volt),
        "rotate": float(row.rotate),
        "pressure": float(row.pressure),
        "vibration": float(row.vibration),
    }


def run_simulation(args: argparse.Namespace) -> None:
    if args.interval < 0 or args.retry_delay < 0 or (args.max_hours is not None and args.max_hours <= 0):
        raise ValueError("Bekleme süreleri negatif, saat sayısı sıfır veya negatif olamaz")
    data = load_telemetry(args.csv, args.machines, args.start, args.machine_ids)
    if data.empty:
        raise ValueError("Seçilen araçlar ve başlangıç tarihi için telemetri bulunamadı")

    endpoint = f"{args.api_base_url.rstrip('/')}/telemetry"
    session = requests.Session()
    for hour_index, (timestamp, rows) in enumerate(data.groupby("datetime", sort=True), start=1):
        if args.max_hours is not None and hour_index > args.max_hours:
            break
        for row in rows.itertuples(index=False):
            payload = telemetry_payload(pd.Series(row._asdict()))
            try:
                response = session.post(endpoint, json=payload, timeout=5)
                response.raise_for_status()
                result = response.json()
                print(
                    f"{timestamp:%Y-%m-%d %H:%M} makine={payload['machineID']} "
                    f"seviye={result.get('level', '?')} skor={result.get('priority_score', '?')}"
                )
            except (requests.RequestException, ValueError) as error:
                print(f"API gönderimi başarısız: {error}; {args.retry_delay:g} sn sonra devam ediliyor.", file=sys.stderr)
                time.sleep(args.retry_delay)
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        run_simulation(parse_args())
    except (FileNotFoundError, ValueError) as error:
        print(f"Simülatör başlatılamadı: {error}", file=sys.stderr)
        raise SystemExit(2) from error
