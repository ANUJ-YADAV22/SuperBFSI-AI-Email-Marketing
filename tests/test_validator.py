import pandas as pd
import pytest

from utils.validator import validate_csv


def test_validate_csv_passes_with_required_columns():
    df = pd.DataFrame({"Email": ["a@x.com"], "Age": [30], "Location": ["Pune"], "Engagement": ["high"]})
    result = validate_csv(df)
    # columns get lowercased
    assert list(result.columns) == ["email", "age", "location", "engagement"]


def test_validate_csv_raises_on_missing_column():
    df = pd.DataFrame({"email": ["a@x.com"], "age": [30]})
    with pytest.raises(ValueError, match="Missing column"):
        validate_csv(df)
