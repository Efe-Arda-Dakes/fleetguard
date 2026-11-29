from api.priority import compute_priority


def test_no_failure_is_green_with_zero_priority() -> None:
    result = compute_priority({"none": 1.0})

    assert result["priority_score"] == 0
    assert result["expected_cost"] == 0
    assert result["level"] == "green"
    assert result["health_score"] == 100
    assert result["component"] == "none"


def test_certain_comp1_failure_is_red() -> None:
    result = compute_priority({"comp1": 1.0})

    assert result["level"] == "red"
    assert result["component"] == "comp1"
    assert result["priority_score"] == 100


def test_more_expensive_component_gets_higher_priority_at_same_probability() -> None:
    expensive = compute_priority({"none": 0.5, "comp1": 0.5})
    cheaper = compute_priority({"none": 0.5, "comp4": 0.5})

    assert expensive["priority_score"] > cheaper["priority_score"]
    assert expensive["expected_cost"] > cheaper["expected_cost"]


def test_contract_scores_are_integers_and_match_api_model():
    from api.main import VehicleStatus

    result = compute_priority({"none": 0.5213, "comp1": 0.1234, "comp2": 0.3553})
    for field in ("health_score", "priority_score", "expected_cost"):
        assert isinstance(result[field], int)
    assert isinstance(result["failure_prob"], float)
    assert VehicleStatus(machine_id=1, last_seen="2015-01-01T06:00:00", **result).component == "comp2"


def test_near_one_probability_sum_is_normalized():
    result = compute_priority({"none": 0.6999995, "comp1": 0.3})
    assert result["failure_prob"] == 0.3
    assert result["level"] == "yellow"


def test_clearly_invalid_probability_total_is_rejected():
    import pytest
    with pytest.raises(ValueError, match="toplamı"):
        compute_priority({"none": 0.5, "comp1": 0.4})
