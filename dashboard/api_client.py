"""Streamlit arayüzünün FleetGuard API'siyle güvenli haberleşmesi."""

from __future__ import annotations

from typing import Any

import requests

DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"


def _get(path: str, base_url: str, params: dict[str, Any] | None = None, *, empty_on_404: bool = False) -> tuple[list[dict[str, Any]], str | None]:
    try:
        response = requests.get(f"{base_url.rstrip('/')}{path}", params=params, timeout=4)
        if empty_on_404 and response.status_code == 404:
            return [], None
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            return [], f"API beklenen liste yerine {type(payload).__name__} döndürdü."
        return payload, None
    except (requests.RequestException, ValueError) as error:
        return [], f"API'ye ulaşılamadı: {error}"


def get_vehicles(base_url: str = DEFAULT_API_BASE_URL) -> tuple[list[dict[str, Any]], str | None]:
    return _get("/vehicles", base_url)


def get_alarms(limit: int = 20, base_url: str = DEFAULT_API_BASE_URL) -> tuple[list[dict[str, Any]], str | None]:
    return _get("/alarms", base_url, params={"limit": limit})


def get_history(machine_id: int, base_url: str = DEFAULT_API_BASE_URL) -> tuple[list[dict[str, Any]], str | None]:
    return _get(f"/vehicles/{machine_id}/history", base_url, empty_on_404=True)


def find_new_red_alarms(
    alarms: list[dict[str, Any]], known_alarm_ids: set[int | str]
) -> tuple[list[dict[str, Any]], set[int | str]]:
    """Yeni kırmızı alarmları ve güncellenmiş bilinen kimlik kümesini döndürür."""
    current_ids = {alarm["id"] for alarm in alarms if "id" in alarm}
    new_red = [
        alarm
        for alarm in alarms
        if "id" in alarm and alarm.get("level") == "red" and alarm["id"] not in known_alarm_ids
    ]
    return new_red, known_alarm_ids | current_ids
