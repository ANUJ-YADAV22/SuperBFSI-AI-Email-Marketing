REQUIRED_COLUMNS = ["email", "age", "location", "engagement"]

def validate_csv(df):
    df.columns = [c.lower() for c in df.columns]

    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            raise ValueError(f"Missing column: {col}")

    return df
