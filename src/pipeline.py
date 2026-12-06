"""
End-to-end data pipeline: Extract (paginated API) -> Transform (pandas) -> Load (DuckDB).

Run from the repository root:
    python src/pipeline.py

Outputs
    data/processed/sales_clean.csv        560 cleaned transactions (Q1 + Q2 2026)
    data/processed/customers_clean.csv    60 unique customers
    data/processed/sales_enriched.csv     transactions joined with customer attributes
    data/processed/cleaning_log.csv       every cleaning rule and the number of rows it touched
    data/warehouse.duckdb                 the same tables, queryable with SQL
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "api" / "static"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = ROOT / "data" / "warehouse.duckdb"

# The static API is served as numbered JSON pages: {"page", "page_size", "total", "has_next", "data": [...]}
SALES_ENDPOINTS = {"Q1": "sales_page_{page}.json", "Q2": "sales_q2_page_{page}.json"}
CUSTOMERS_ENDPOINT = "customers.json"
VALID_SEGMENTS = {"Retail", "SME", "Corporate"}


# --------------------------------------------------------------------------- extract
def fetch_paginated(template: str, base_dir: Path = API_DIR) -> pd.DataFrame:
    """Read every page of a paginated endpoint until `has_next` is false."""
    rows, page = [], 1
    while True:
        payload = json.loads((base_dir / template.format(page=page)).read_text(encoding="utf-8"))
        rows.extend(payload["data"])
        if not payload["has_next"]:
            break
        page += 1
    df = pd.DataFrame(rows)
    assert len(df) == payload["total"], f"{template}: expected {payload['total']} rows, got {len(df)}"
    return df


def extract() -> tuple[pd.DataFrame, pd.DataFrame]:
    sales = pd.concat(
        [fetch_paginated(tpl).assign(source_quarter=q) for q, tpl in SALES_ENDPOINTS.items()],
        ignore_index=True,
    )
    customers = pd.DataFrame(json.loads((API_DIR / CUSTOMERS_ENDPOINT).read_text(encoding="utf-8"))["data"])
    return sales, customers


# --------------------------------------------------------------------------- transform
class CleaningLog:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, table: str, issue: str, rule: str, rows_affected: int) -> None:
        self.rows.append({"table": table, "issue": issue, "rule": rule, "rows_affected": int(rows_affected)})

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)


def parse_mixed_dates(s: pd.Series) -> pd.Series:
    """Source mixes ISO (2026-03-02) and Indonesian day-first (02/03/2026) formats."""
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    dayfirst = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(dayfirst)


def transform_sales(raw: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    df = raw.copy()
    t = "sales"

    n = df.duplicated().sum()
    df = df.drop_duplicates().reset_index(drop=True)
    log.add(t, "Exact duplicate rows", "Dropped duplicates (all columns identical)", n)

    non_iso = (~df["transaction_date"].str.match(r"^\d{4}-\d{2}-\d{2}$")).sum()
    df["transaction_date"] = parse_mixed_dates(df["transaction_date"])
    log.add(t, "Mixed date formats (DD/MM/YYYY)", "Parsed both formats into one date type", non_iso)
    assert df["transaction_date"].notna().all(), "unparseable dates remain"

    clean_city = df["city"].str.strip().str.title()
    log.add(t, "Inconsistent city spelling", "Trimmed whitespace and applied Title Case", (clean_city != df["city"]).sum())
    df["city"] = clean_city

    empty_qty = (df["quantity"].str.strip() == "").sum()
    df["quantity"] = pd.to_numeric(df["quantity"].replace("", "1")).astype("int64")
    log.add(t, "Missing quantity", "Imputed 1 (minimum order size)", empty_qty)

    price = pd.to_numeric(df["unit_price"]).astype("int64")
    log.add(t, "Negative unit_price (sign entry error)", "Took absolute value", (price < 0).sum())
    df["unit_price"] = price.abs()

    df["total_amount"] = df["quantity"] * df["unit_price"]
    assert df["transaction_id"].is_unique
    return df


def transform_customers(raw: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    df = raw.copy()
    t = "customers"

    name = df["customer_name"].str.strip().str.split().str.join(" ").str.title()
    name = name.str.replace(r"^Pt\b", "PT", regex=True).str.replace(r"^Cv\b", "CV", regex=True)
    log.add(t, "Extra spaces / inconsistent casing in names", "Collapsed whitespace, Title Case, kept PT/CV prefix", (name != df["customer_name"]).sum())
    df["customer_name"] = name

    seg = df["segment"].str.strip().str.lower().map({"retail": "Retail", "sme": "SME", "corporate": "Corporate"})
    log.add(t, "Segment spelling variants", "Mapped to Retail / SME / Corporate", (seg != df["segment"]).sum())
    assert seg.notna().all(), "unknown segment value"
    df["segment"] = seg

    empty_join = (df["join_date"].str.strip() == "").sum()
    df["join_date"] = pd.to_datetime(df["join_date"].where(df["join_date"].str.strip() != ""), format="%Y-%m-%d")
    log.add(t, "Missing join_date", "Kept as NULL (no reliable way to impute)", empty_join)

    n = df["customer_id"].duplicated().sum()
    df = df.drop_duplicates(subset="customer_id", keep="first").reset_index(drop=True)
    log.add(t, "Duplicate customer_id (same customer, different spelling)", "Kept first record after standardising", n)
    return df


def enrich(sales: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    df = sales.merge(customers, on="customer_id", how="left", validate="many_to_one")
    assert df["segment"].notna().all(), "transactions without a matching customer"
    df["month"] = df["transaction_date"].dt.to_period("M").dt.to_timestamp()
    df["quarter"] = df["transaction_date"].dt.quarter.map(lambda q: f"Q{q}")
    return df


# --------------------------------------------------------------------------- load
def load(tables: dict[str, pd.DataFrame], db_path: Path = DB_PATH) -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)
    with duckdb.connect(str(db_path)) as con:
        for name, df in tables.items():
            con.register("tmp_df", df)
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM tmp_df")
            con.unregister("tmp_df")
            for col in ("transaction_date", "join_date", "month"):
                if col in df.columns and not name.startswith("raw_"):
                    con.execute(f"ALTER TABLE {name} ALTER {col} TYPE DATE")
    for name, df in tables.items():
        if not name.startswith("raw_"):
            df.to_csv(PROCESSED_DIR / f"{name}.csv", index=False, date_format="%Y-%m-%d")


def run() -> dict[str, pd.DataFrame]:
    raw_sales, raw_customers = extract()
    log = CleaningLog()
    sales = transform_sales(raw_sales, log)
    customers = transform_customers(raw_customers, log)
    enriched = enrich(sales, customers)

    # Expected results published with the workshop material
    assert len(sales) == 560 and (sales["source_quarter"] == "Q1").sum() == 300
    assert len(customers) == 60 and set(customers["segment"]) == VALID_SEGMENTS
    assert len(enriched) == len(sales)

    tables = {
        "raw_sales": raw_sales,
        "raw_customers": raw_customers,
        "sales_clean": sales,
        "customers_clean": customers,
        "sales_enriched": enriched,
        "cleaning_log": log.to_frame(),
    }
    load(tables)
    return tables


if __name__ == "__main__":
    out = run()
    for name, df in out.items():
        print(f"{name:<16} {len(df):>4} rows")
    print(f"\nDuckDB warehouse written to {DB_PATH.relative_to(ROOT)}")
    print(out["cleaning_log"].to_string(index=False))
