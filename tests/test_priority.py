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
