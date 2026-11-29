from unittest.mock import Mock

import requests

from dashboard.api_client import find_new_red_alarms, get_history, get_vehicles


def test_api_unavailable_returns_error(monkeypatch):
    def unavailable(*args, **kwargs):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr("dashboard.api_client.requests.get", unavailable)
    values, error = get_vehicles()
    assert values == [] and "offline" in error


def test_missing_history_returns_empty_without_connection_error(monkeypatch):
    response = Mock(status_code=404)
    monkeypatch.setattr("dashboard.api_client.requests.get", lambda *args, **kwargs: response)
    assert get_history(42) == ([], None)
    response.raise_for_status.assert_not_called()


def test_other_http_error_is_not_silently_treated_as_no_history(monkeypatch):
    response = Mock(status_code=500)
    response.raise_for_status.side_effect = requests.HTTPError("server error")
    monkeypatch.setattr("dashboard.api_client.requests.get", lambda *args, **kwargs: response)
    values, error = get_history(42)
    assert values == [] and "server error" in error


def test_new_red_alarms_are_not_repeated():
    alarms = [{"id": 1, "level": "red"}, {"id": 2, "level": "yellow"}]
    new, known = find_new_red_alarms(alarms, set())
    assert [item["id"] for item in new] == [1]
    assert find_new_red_alarms(alarms, known)[0] == []
