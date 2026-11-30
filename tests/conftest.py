import sys
from pathlib import Path

import pandas as pd
import pytest

# Make the repo root importable so tests can use `from src... import ...`
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def products() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "product_id": ["P1", "P2", "P3"],
            "product_name": ["Pen", "Book", "Bag"],
            "category": ["Stationery", "Books", "Accessories"],
            "unit_price": [10.0, 250.0, 799.99],
            "supplier_id": ["S1", "S2", "S3"],
        }
    )


@pytest.fixture
def orders() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3", "O4"],
            "customer_id": ["C1", "C2", "C1", "C3"],
            "product_id": ["P1", "P2", "P3", "P1"],
            "quantity": [3, 1, 2, 10],
            "discount_pct": [0.0, 0.1, 0.05, 0.2],
            "unit_price": [10.0, 250.0, 799.99, 10.0],
            "gross_amount": [30.0, 250.0, 1599.98, 100.0],
            # O3 has a wrong net amount on purpose; clean_orders should fix it
            "net_amount": [30.0, 225.0, 1500.00, 80.0],
        }
    )
