"""Order transformations used to build the silver layer (mirrors notebook NB1)."""

import pandas as pd


def clean_orders(orders: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """Validate order prices against the product master and recalculate amounts.

    - Joins orders to products on product_id (left join, so no orders are dropped).
    - calc_gross_amount = quantity * product unit price
    - calc_net_amount   = calc_gross_amount * (1 - discount_pct)
    - net_amount is replaced by calc_net_amount rounded to 2 decimals.
    """
    result = orders.merge(
        products[["product_id", "unit_price"]],
        on="product_id",
        how="left",
        suffixes=("_order", "_product"),
    )
    result["calc_gross_amount"] = result["quantity"] * result["unit_price_product"]
    result["calc_net_amount"] = result["calc_gross_amount"] * (1 - result["discount_pct"])
    result["net_amount"] = result["calc_net_amount"].round(2)
    return result
