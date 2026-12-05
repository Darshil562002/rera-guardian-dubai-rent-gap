"""Input schemas, CSV loading and SQLite export.

Three tables drive the engine. Any source can feed them (a scrape, a DLD
export, a client's own portfolio) as long as the columns match.

``index``     zone, property_type, bedrooms, month, index_average
``listings``  listing_id, zone, building, property_type, bedrooms, month, asking_rent
``renewals``  contract_id, zone, building, property_type, bedrooms, month,
              current_rent, proposed_rent

``month`` is ``YYYY-MM``. Rents are annual, in AED.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path

import pandas as pd

KEY_COLUMNS = ["zone", "property_type", "bedrooms", "month"]

SCHEMAS: dict[str, dict[str, str]] = {
    "index": {
        "zone": "string",
        "property_type": "string",
        "bedrooms": "int64",
        "month": "string",
        "index_average": "float64",
    },
    "listings": {
        "listing_id": "string",
        "zone": "string",
        "building": "string",
        "property_type": "string",
        "bedrooms": "int64",
        "month": "string",
        "asking_rent": "float64",
    },
    "renewals": {
        "contract_id": "string",
        "zone": "string",
        "building": "string",
        "property_type": "string",
        "bedrooms": "int64",
        "month": "string",
        "current_rent": "float64",
        "proposed_rent": "float64",
    },
}

RENT_COLUMNS = {"index_average", "asking_rent", "current_rent", "proposed_rent"}


class SchemaError(ValueError):
    """Raised when an input table does not match its schema."""


def validate(df: pd.DataFrame, table: str) -> pd.DataFrame:
    """Return a copy of ``df`` with the schema's columns, cast to the right types.

    Raises:
        SchemaError: if columns are missing, values cannot be cast, rents are
            not positive, or ``month`` is not ``YYYY-MM``.
    """
    if table not in SCHEMAS:
        raise KeyError(f"unknown table {table!r}; expected one of {sorted(SCHEMAS)}")
    schema = SCHEMAS[table]
    missing = [c for c in schema if c not in df.columns]
    if missing:
        raise SchemaError(f"{table}: missing column(s) {missing}")

    out = df[list(schema)].copy()
    for column, dtype in schema.items():
        try:
            out[column] = out[column].astype(dtype)
        except (TypeError, ValueError) as exc:
            raise SchemaError(f"{table}.{column}: cannot read values as {dtype}") from exc

    if out[list(schema)].isna().any().any():
        bad = out.columns[out.isna().any()].tolist()
        raise SchemaError(f"{table}: empty values in {bad}")

    for column in RENT_COLUMNS & set(schema):
        if (out[column] <= 0).any():
            raise SchemaError(f"{table}.{column}: rents must be positive")

    if not out["month"].str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
        raise SchemaError(f"{table}.month: expected YYYY-MM")

    if table == "index" and out.duplicated(KEY_COLUMNS).any():
        raise SchemaError("index: more than one index_average per zone/type/bedrooms/month")

    return out


def load_csv(path: str | Path, table: str) -> pd.DataFrame:
    """Read and validate one table from a CSV file."""
    return validate(pd.read_csv(path, dtype=str), table)


def load_dir(directory: str | Path, *, require: tuple[str, ...] = ("index",)) -> dict[str, pd.DataFrame]:
    """Load ``index.csv``, ``listings.csv`` and ``renewals.csv`` from a folder.

    Tables listed in ``require`` must exist; the others are loaded if present.
    """
    directory = Path(directory)
    tables: dict[str, pd.DataFrame] = {}
    for table in SCHEMAS:
        path = directory / f"{table}.csv"
        if path.exists():
            tables[table] = load_csv(path, table)
        elif table in require:
            raise FileNotFoundError(f"{path} not found")
    return tables


def write_dir(tables: Mapping[str, pd.DataFrame], directory: str | Path) -> list[Path]:
    """Write tables as ``<name>.csv`` into ``directory``."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, df in tables.items():
        path = directory / f"{name}.csv"
        df.to_csv(path, index=False)
        paths.append(path)
    return paths


def to_sqlite(tables: Mapping[str, pd.DataFrame], db_path: str | Path) -> Path:
    """Write tables into a SQLite database, replacing tables of the same name."""
    db_path = Path(db_path)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="replace", index=False)
    return db_path
