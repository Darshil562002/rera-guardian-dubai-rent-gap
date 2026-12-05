import pandas as pd
import pytest

from rera_guardian.data import SchemaError, load_dir, to_sqlite, validate, write_dir
from rera_guardian.synthetic import generate


def _index(**overrides):
    row = {"zone": "Z", "property_type": "Apartment", "bedrooms": 1, "month": "2025-01", "index_average": 100_000}
    row.update(overrides)
    return pd.DataFrame([row])


def test_validate_casts_types():
    df = validate(_index(bedrooms="2", index_average="90000"), "index")
    assert df["bedrooms"].dtype == "int64"
    assert df["index_average"].iloc[0] == 90_000


def test_missing_column():
    with pytest.raises(SchemaError, match="missing"):
        validate(_index().drop(columns="month"), "index")


@pytest.mark.parametrize("month", ["2025-13", "2025/01", "Jan 2025"])
def test_bad_month(month):
    with pytest.raises(SchemaError, match="YYYY-MM"):
        validate(_index(month=month), "index")


def test_non_positive_rent():
    with pytest.raises(SchemaError, match="positive"):
        validate(_index(index_average=0), "index")


def test_duplicate_index_rows():
    with pytest.raises(SchemaError, match="more than one"):
        validate(pd.concat([_index(), _index()]), "index")


def test_round_trip(tmp_path):
    tables = generate(seed=1, months=2, listings_per_zone=5, renewals_per_zone=5).tables()
    write_dir(tables, tmp_path)
    loaded = load_dir(tmp_path)
    assert set(loaded) == {"index", "listings", "renewals"}
    assert len(loaded["listings"]) == len(tables["listings"])
    db = to_sqlite(loaded, tmp_path / "out.db")
    assert db.exists()


def test_load_dir_requires_index(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_dir(tmp_path)
