import json

import pytest

from data_loader import load_customers, load_from_json, summarise_customers


def test_load_from_json_fills_defaults(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps([{"email": "x@example.com"}]))
    customers = load_from_json(str(f))
    assert len(customers) == 1
    c = customers[0]
    assert c["name"] == "Valued Customer"
    assert c["age"] == 35
    assert c["engagement"] == "medium"


def test_load_from_json_missing_required_field_is_skipped(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps([{"email": ""}, {"email": "ok@example.com"}]))
    customers = load_from_json(str(f))
    assert len(customers) == 1
    assert customers[0]["email"] == "ok@example.com"


def test_load_from_json_normalises_income_with_commas(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps([{"email": "x@example.com", "income": "45,000"}]))
    customers = load_from_json(str(f))
    assert customers[0]["income"] == 45000.0


def test_load_from_json_purchase_history_string_becomes_list(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps([{"email": "x@example.com", "purchase_history": "loan, card"}]))
    customers = load_from_json(str(f))
    assert customers[0]["purchase_history"] == ["loan", "card"]


def test_load_customers_rejects_unsupported_extension(tmp_path):
    f = tmp_path / "c.txt"
    f.write_text("not real data")
    with pytest.raises(ValueError):
        load_customers(str(f))


def test_load_customers_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_customers(str(tmp_path / "does_not_exist.json"))


def test_summarise_customers_empty_list():
    assert summarise_customers([]) == {}


def test_summarise_customers_computes_stats(sample_customers):
    summary = summarise_customers(sample_customers)
    assert summary["total"] == 3
    assert summary["avg_age"] == pytest.approx((24 + 45 + 33) / 3, rel=1e-3)
    assert summary["engagement_distribution"] == {"high": 1, "low": 1, "medium": 1}
    assert set(summary["locations"]) == {"Mumbai", "Delhi", "Pune"}
