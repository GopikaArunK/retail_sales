"""Reusable data quality checks for retail orders (pandas DataFrames).

Each function returns the number of offending rows, so 0 means the check passed.
Null values count as failures.
"""

import pandas as pd


def row_count(df: pd.DataFrame) -> int:
    """Number of rows in the DataFrame."""
    return len(df)


def duplicate_count(df: pd.DataFrame, column: str = "order_id") -> int:
    """Rows whose key is a repeat of an earlier row, or is null."""
    return int(df[column].duplicated().sum() + df[column].isna().sum())


def non_positive_count(df: pd.DataFrame, column: str = "quantity") -> int:
    """Rows where the value is <= 0 or null."""
    return int((~(df[column] > 0)).sum())


def negative_count(df: pd.DataFrame, column: str = "net_amount") -> int:
    """Rows where the value is < 0 or null."""
    return int((~(df[column] >= 0)).sum())


def run_order_checks(df: pd.DataFrame) -> dict:
    """Run all order checks and return a summary of failing row counts."""
    return {
        "row_count": row_count(df),
        "duplicate_order_ids": duplicate_count(df, "order_id"),
        "non_positive_quantity": non_positive_count(df, "quantity"),
        "negative_net_amount": negative_count(df, "net_amount"),
    }
