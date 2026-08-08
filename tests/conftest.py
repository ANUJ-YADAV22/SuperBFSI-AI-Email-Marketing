"""Shared pytest fixtures."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def sample_customers():
    return [
        {
            "name": "Test User A",
            "email": "a@example.com",
            "age": 24,
            "income": 20000,
            "location": "Mumbai",
            "engagement": "high",
            "product_interest": "Credit Card",
        },
        {
            "name": "Test User B",
            "email": "b@example.com",
            "age": 45,
            "income": 90000,
            "location": "Delhi",
            "engagement": "low",
            "product_interest": "Investment Plan",
        },
        {
            "name": "Test User C",
            "email": "c@example.com",
            "age": 33,
            "income": 55000,
            "location": "Pune",
            "engagement": "medium",
            "product_interest": "Insurance Plan",
        },
    ]


@pytest.fixture
def tmp_json_store(tmp_path):
    """A throwaway JSON file path for tests that need file-backed storage."""
    p = tmp_path / "store.json"
    p.write_text("[]")
    return str(p)
