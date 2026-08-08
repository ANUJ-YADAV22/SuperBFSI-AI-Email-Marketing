from agents.segmentation_agent import segment_customers, segment_customers_rules


def test_rule_based_segments_by_age_and_engagement():
    customers = [
        {"age": 22, "engagement": "high"},
        {"age": 30, "engagement": "low"},
        {"age": 60, "engagement": "medium"},
    ]
    segments = segment_customers_rules(customers)
    assert "young_high" in segments
    assert "middle_low" in segments
    assert "senior_medium" in segments
    assert sum(len(v) for v in segments.values()) == 3


def test_segment_customers_empty_returns_empty_dict():
    assert segment_customers([]) == {}


def test_segment_customers_falls_back_to_rules_for_small_input(sample_customers):
    # Fewer than 4 customers => too small for KMeans, must use rule-based path
    result = segment_customers(sample_customers[:2], use_ml=True)
    total = sum(len(v) for v in result.values())
    assert total == 2


def test_segment_customers_ml_covers_every_customer(sample_customers):
    # Duplicate to get to a KMeans-friendly size
    customers = sample_customers * 3  # 9 customers
    result = segment_customers(customers, use_ml=True)
    total = sum(len(v) for v in result.values())
    assert total == len(customers)
    assert len(result) >= 1


def test_segment_customers_use_ml_false_always_uses_rules(sample_customers):
    customers = sample_customers * 3
    result = segment_customers(customers, use_ml=False)
    # rule-based keys look like "<agegroup>_<engagement>"
    assert all("_" in k for k in result)
