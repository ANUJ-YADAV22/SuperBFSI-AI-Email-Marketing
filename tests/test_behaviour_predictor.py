import pytest

from models.behaviour_predictor import get_predictor

EXPECTED_KEYS = {"best_product", "best_tone", "best_time", "conversion_score"}


def test_predictor_returns_expected_keys(sample_customers):
    predictor = get_predictor()
    result = predictor.predict(sample_customers[0])
    assert EXPECTED_KEYS.issubset(result.keys())


def test_conversion_score_is_probability(sample_customers):
    predictor = get_predictor()
    for customer in sample_customers:
        result = predictor.predict(customer)
        assert 0.0 <= result["conversion_score"] <= 1.0


def test_predictor_handles_missing_optional_fields():
    predictor = get_predictor()
    minimal_customer = {"email": "min@example.com", "age": 30}
    result = predictor.predict(minimal_customer)
    assert EXPECTED_KEYS.issubset(result.keys())


def test_predictor_is_deterministic_for_same_input(sample_customers):
    predictor = get_predictor()
    r1 = predictor.predict(sample_customers[0])
    r2 = predictor.predict(sample_customers[0])
    assert r1 == r2
