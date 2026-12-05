import pandas as pd
import pytest

from rera_guardian.analysis import (
    building_premiums,
    check_renewals,
    listing_premiums,
    premium_summary,
    renewal_summary,
)
from rera_guardian.synthetic import generate

KEY = {"property_type": "Apartment", "bedrooms": 1, "month": "2025-01"}


@pytest.fixture
def index():
    return pd.DataFrame(
        [
            {"zone": "A", **KEY, "index_average": 100_000},
            {"zone": "B", **KEY, "index_average": 50_000},
        ]
    )


def test_listing_premium(index):
    listings = pd.DataFrame(
        [
            {"listing_id": "1", "zone": "A", "building": "A-01", **KEY, "asking_rent": 120_000},
            {"listing_id": "2", "zone": "B", "building": "B-01", **KEY, "asking_rent": 50_000},
            {"listing_id": "3", "zone": "C", "building": "C-01", **KEY, "asking_rent": 70_000},
        ]
    )
    out = listing_premiums(index, listings)
    assert out.loc[0, "premium_pct"] == pytest.approx(20)
    assert out.loc[1, "premium_pct"] == pytest.approx(0)
    assert out["index_average"].isna().sum() == 1  # zone C has no index row
    summary = premium_summary(out)
    assert list(summary["zone"]) == ["A", "B"]


def test_check_renewals(index):
    renewals = pd.DataFrame(
        [
            # 20% below -> 5% cap -> 84,000 max; 90,000 is over by 6,000
            {
                "contract_id": "r1",
                "zone": "A",
                "building": "A-01",
                **KEY,
                "current_rent": 80_000,
                "proposed_rent": 90_000,
            },
            # 10% below -> 0% cap
            {
                "contract_id": "r2",
                "zone": "B",
                "building": "B-01",
                **KEY,
                "current_rent": 45_000,
                "proposed_rent": 45_000,
            },
            # no index row
            {
                "contract_id": "r3",
                "zone": "C",
                "building": "C-01",
                **KEY,
                "current_rent": 45_000,
                "proposed_rent": 60_000,
            },
        ]
    )
    out = check_renewals(index, renewals).set_index("contract_id")
    assert out.loc["r1", "max_increase_pct"] == 5
    assert bool(out.loc["r1", "within_cap"]) is False
    assert out.loc["r1", "excess_over_cap"] == pytest.approx(6_000)
    assert bool(out.loc["r2", "within_cap"]) is True
    assert pd.isna(out.loc["r3", "within_cap"])

    summary = renewal_summary(out.reset_index()).set_index("zone")
    assert summary.loc["A", "over_cap"] == 1
    assert summary.loc["B", "over_cap"] == 0
    assert "C" not in summary.index


def test_engine_recovers_injected_signal():
    """On synthetic data the engine should recover what was injected, and nothing more."""
    data = generate(seed=7, listings_per_zone=400, renewals_per_zone=400)
    zones = premium_summary(listing_premiums(data.index, data.listings)).set_index("zone")
    for zone, injected in data.truth["premium"].items():
        assert zones.loc[zone, "median_premium_pct"] == pytest.approx(injected * 100, abs=1.5)

    rates = renewal_summary(check_renewals(data.index, data.renewals)).set_index("zone")
    for zone, injected in data.truth["breach_rate"].items():
        assert rates.loc[zone, "over_cap_rate"] == pytest.approx(injected, abs=0.06)


def test_building_premiums_respects_minimum():
    data = generate(seed=3)
    premiums = listing_premiums(data.index, data.listings)
    assert (building_premiums(premiums, min_listings=10)["listings"] >= 10).all()


def test_synthetic_uses_no_real_building_names():
    data = generate(seed=0)
    assert data.listings["building"].str.fullmatch(r"[A-Z]+-\d{2}").all()
