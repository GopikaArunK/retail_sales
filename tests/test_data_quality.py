"""Data quality tests: row counts, unique order IDs, positive quantity, non-negative net amount."""

import numpy as np
import pandas as pd
import pytest

from src.data_quality import (
    duplicate_count,
    negative_count,
    non_positive_count,
    row_count,
    run_order_checks,
)
from src.transformations import clean_orders


# ---------- Row counts ----------

def test_row_count(orders):
    assert row_count(orders) == 4


def test_row_count_empty():
    assert row_count(pd.DataFrame(columns=["order_id"])) == 0


def test_clean_orders_preserves_row_count(orders, products):
    assert row_count(clean_orders(orders, products)) == row_count(orders)


def test_clean_orders_keeps_orders_with_unknown_product(orders, products):
    orders.loc[0, "product_id"] = "UNKNOWN"
    assert row_count(clean_orders(orders, products)) == row_count(orders)


# ---------- Unique order IDs ----------

def test_order_ids_unique(orders):
    assert duplicate_count(orders, "order_id") == 0


def test_duplicate_order_id_detected(orders):
    orders.loc[1, "order_id"] = "O1"
    assert duplicate_count(orders, "order_id") == 1


def test_null_order_id_detected(orders):
    orders["order_id"] = orders["order_id"].astype(object)
    orders.loc[2, "order_id"] = None
    assert duplicate_count(orders, "order_id") == 1


# ---------- Positive quantity ----------

def test_quantity_positive(orders):
    assert non_positive_count(orders, "quantity") == 0


@pytest.mark.parametrize("bad_value", [0, -1, np.nan])
def test_non_positive_quantity_detected(orders, bad_value):
    orders["quantity"] = orders["quantity"].astype(float)
    orders.loc[0, "quantity"] = bad_value
    assert non_positive_count(orders, "quantity") == 1


# ---------- Non-negative net amount ----------

def test_net_amount_non_negative(orders):
    assert negative_count(orders, "net_amount") == 0


def test_zero_net_amount_allowed(orders):
    orders.loc[0, "net_amount"] = 0.0
    assert negative_count(orders, "net_amount") == 0


@pytest.mark.parametrize("bad_value", [-0.01, -100.0, np.nan])
def test_negative_net_amount_detected(orders, bad_value):
    orders.loc[0, "net_amount"] = bad_value
    assert negative_count(orders, "net_amount") == 1


def test_clean_orders_recalculates_net_amount(orders, products):
    cleaned = clean_orders(orders, products).set_index("order_id")
    # O3: 2 * 799.99 * (1 - 0.05) = 1519.981 -> 1519.98
    assert cleaned.loc["O3", "net_amount"] == pytest.approx(1519.98)
    assert negative_count(cleaned.reset_index(), "net_amount") == 0


# ---------- All checks together ----------

def test_run_order_checks_on_clean_data(orders, products):
    result = run_order_checks(clean_orders(orders, products))
    assert result == {
        "row_count": 4,
        "duplicate_order_ids": 0,
        "non_positive_quantity": 0,
        "negative_net_amount": 0,
    }
