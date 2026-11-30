# Capstone 1: Retail Sales Analytics on Databricks

An end-to-end retail sales data pipeline built on Databricks using the **medallion architecture** (Bronze -> Silver -> Gold). Raw CSV files for customers, products, and orders are ingested into Delta tables, validated and cleaned, and modelled into a star schema that powers sales KPIs and business analysis.

## Table of contents

- [Overview](#overview)
- [Architecture](#architecture)
- [ETL pipeline](#etl-pipeline)
  - [Bronze: raw ingestion](#1-bronze-raw-ingestion)
  - [Silver: validation and cleansing](#2-silver-validation-and-cleansing)
  - [Gold: star schema](#3-gold-star-schema)
- [Data model](#data-model)
- [Data quality](#data-quality)
- [Analytics and KPIs](#analytics-and-kpis)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Testing and CI](#testing-and-ci)
- [Roadmap](#roadmap)

## Overview

| Item | Value |
| --- | --- |
| Platform | Databricks (Unity Catalog, Delta Lake) |
| Catalog | `capstone1` |
| Schemas | `retail_bronze`, `retail_silver`, `retail_gold` |
| Source files | `/Volumes/capstone1/retail_bronze/bronze_v/` |
| Languages | PySpark, pandas, Spark SQL |
| Testing | pytest, GitHub Actions |

**Business goal:** give the business a trusted, analysis-ready view of retail sales so it can track revenue, top products, city and category performance, payment mix, and repeat customers.

## Architecture

```text
  Source CSVs (UC Volume)            Bronze                  Silver                     Gold
  ------------------------      ----------------      ---------------------      --------------------
  customers.csv           --->  customers       --->  customers           --->  dim_customer
  products.csv            --->  products        --->  products            --->  dim_product
  retail_orders.csv       --->  orders          --->  retail_orders       --->  fact_sales
                                (raw, as-is)          (validated, cleaned)       (star schema)
                                                                                      |
                                                                                      v
                                                                            KPIs / dashboards / Genie
```

| Layer | Schema | Purpose | Load type |
| --- | --- | --- | --- |
| Bronze | `capstone1.retail_bronze` | Raw copy of source CSVs, no business logic | Full overwrite |
| Silver | `capstone1.retail_silver` | Validated, deduplicated, recalculated data | Full overwrite |
| Gold | `capstone1.retail_gold` | Dimensional model (facts and dimensions) for analytics | `CREATE OR REPLACE` |

## ETL pipeline

The pipeline currently runs in the notebook `notebook/NB1`.

### 1. Bronze: raw ingestion

- Reads `customers.csv`, `products.csv` and `retail_orders.csv` from the Unity Catalog volume `/Volumes/capstone1/retail_bronze/bronze_v/` with Spark (`header=true`, `inferSchema=true`).
- Writes each file as-is to a Delta table in overwrite mode:

| Source file | Bronze table |
| --- | --- |
| `customers.csv` | `retail_bronze.customers` |
| `products.csv` | `retail_bronze.products` |
| `retail_orders.csv` | `retail_bronze.orders` |

### 2. Silver: validation and cleansing

The source data is profiled and validated before it is promoted:

| Check | Rule |
| --- | --- |
| Null values | Count nulls in every column of all three datasets |
| Duplicate keys | `order_id`, `customer_id` and `product_id` must be unique |
| Invalid quantity | `quantity` must be > 0 |
| Invalid price | `unit_price` in products and orders must be >= 0 |
| Referential integrity | Every order's `customer_id` and `product_id` must exist in the master data |
| Price consistency | Order `unit_price` must match the product master price |
| Gross amount | `gross_amount = quantity * unit_price` |
| Net amount | `net_amount = gross_amount * (1 - discount_pct)` |

**Transformations**

- Orders are left-joined to the product master (`unit_price_order` vs `unit_price_product`), so no orders are dropped.
- `calc_gross_amount` and `calc_net_amount` are recalculated from the product master price.
- `net_amount` is overwritten with the recalculated value rounded to 2 decimals. This corrected a small number of source rows with incorrect net amounts.
- `order_date` is cast to `DATE` (`yyyy-MM-dd`).

The same logic lives in `src/transformations.py` (`clean_orders`) so it can be unit tested.

| Silver table | Description |
| --- | --- |
| `retail_silver.customers` | Clean customer master |
| `retail_silver.products` | Clean product master |
| `retail_silver.retail_orders` | Validated orders with recalculated amounts |

### 3. Gold: star schema

Gold tables are built with `CREATE OR REPLACE TABLE ... AS SELECT` from Silver:

| Gold table | Type | Source |
| --- | --- | --- |
| `retail_gold.dim_customer` | Dimension | `retail_silver.customers` |
| `retail_gold.dim_product` | Dimension | `retail_silver.products` |
| `retail_gold.fact_sales` | Fact | `retail_silver.retail_orders` |

After the build, the pipeline checks row counts and makes sure every fact row has a matching customer and product (no orphan keys).

## Data model

```text
                 +------------------+
                 |   dim_customer   |
                 |------------------|
                 | customer_id (PK) |
                 | customer_name    |
                 | city             |
                 | signup_date      |
                 | segment          |
                 +---------+--------+
                           |
+------------------+       |       +------------------+
|   dim_product    |       |       |    fact_sales    |
|------------------|       |       |------------------|
| product_id (PK)  +-------+-------+ order_id (PK)    |
| product_name     |               | order_date       |
| category         |               | customer_id (FK) |
| unit_price       |               | product_id (FK)  |
| supplier_id      |               | quantity         |
+------------------+               | unit_price_order |
                                   | gross_amount     |
                                   | discount_pct     |
                                   | net_amount       |
                                   | payment_method   |
                                   | channel          |
                                   | store_city       |
                                   +------------------+
```

**Grain of `fact_sales`:** one row per order (`order_id`).

## Data quality

Reusable checks are in `src/data_quality.py`. Each function returns the number of failing rows, so 0 means the check passed. Nulls count as failures.

| Function | Rule |
| --- | --- |
| `row_count(df)` | Number of rows (used to check that no rows are lost between layers) |
| `duplicate_count(df, "order_id")` | Order IDs must be unique and not null |
| `non_positive_count(df, "quantity")` | Quantity must be > 0 |
| `negative_count(df, "net_amount")` | Net amount must be >= 0 |
| `run_order_checks(df)` | Runs all of the above and returns a summary dict |

## Analytics and KPIs

The Gold layer answers these business questions:

| KPI / question | Logic |
| --- | --- |
| Total revenue | `SUM(net_amount)` |
| Total orders | `COUNT(DISTINCT order_id)` |
| Total customers | `COUNT(DISTINCT customer_id)` |
| Average order value | `SUM(net_amount) / COUNT(DISTINCT order_id)` |
| Monthly revenue trend | Revenue by `DATE_TRUNC('MONTH', order_date)` |
| Top 10 products | Revenue by product, top 10 |
| City-wise sales | Revenue by customer city |
| Category contribution | Revenue and % share by product category |
| Payment mix | Orders and revenue by `payment_method` |
| Repeat customers | Customers with more than 1 order, by total spend |

## Project structure

```text
capstone_1_retail_sales/
  data/                     # Sample/input data files (CSV)
  notebook/NB1              # Current end-to-end ETL + analysis notebook
  notebooks/                # Databricks notebooks (target location)
  src/
    __init__.py
    data_quality.py         # Reusable data quality checks
    transformations.py      # Silver-layer order cleaning (clean_orders)
  sql/                      # SQL scripts (gold tables, KPI queries)
  tests/
    conftest.py             # Sample data fixtures
    test_data_quality.py    # pytest unit tests
  .github/workflows/
    ci.yml                  # GitHub Actions: run tests on push / PR
  .gitignore
  README.md
  requirements.txt
```

## Getting started

### Prerequisites

- A Databricks workspace with Unity Catalog
- Access to the catalog `capstone1` with the schemas `retail_bronze`, `retail_silver` and `retail_gold`
- The source CSVs uploaded to `/Volumes/capstone1/retail_bronze/bronze_v/`

### Run the pipeline on Databricks

1. Clone this repo into a Databricks Git folder (**Workspace > Create > Git folder**).
2. Open `notebook/NB1` and attach serverless compute or a cluster.
3. Run the cells in order: Bronze -> Silver -> Gold -> KPIs.
4. Check the results in Catalog Explorer under `capstone1.retail_gold`.

### Run the tests locally

```bash
pip install -r requirements.txt
pytest tests -v
```

## Testing and CI

- **Unit tests** (`tests/test_data_quality.py`): 18 pytest tests cover row counts, unique order IDs, positive quantity, non-negative net amount and the net-amount recalculation. Both passing and failing data are tested, including nulls and edge cases such as a net amount of 0.
- **CI** (`.github/workflows/ci.yml`): on every push and pull request to `main`, GitHub Actions sets up Python 3.11 and Java 17, installs `requirements.txt` and runs `pytest`.

## Roadmap

- [ ] Split `NB1` into separate bronze, silver and gold notebooks under `notebooks/`, plus an analysis notebook
- [ ] Use fully qualified table names (`capstone1.<schema>.<table>`) throughout and parameterize the catalog
- [ ] Move gold DDL and KPI queries into `sql/`
- [ ] Add a Declarative Automation Bundle (`databricks.yml` + job YAML) with `dev` and `prod` targets
- [ ] Extend CI to validate and deploy the bundle to Databricks
- [ ] Build an AI/BI dashboard on the Gold layer
