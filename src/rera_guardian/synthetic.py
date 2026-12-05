"""Synthetic demo data.

Everything here is simulated. Rent levels are illustrative, not taken from the
RERA index, and buildings carry made-up codes (``MAR-03``) rather than real
names. The generator records what it injected (:attr:`SyntheticData.truth`) so
the engine can be tested on whether it recovers a known premium and a known
breach rate, which is the only claim synthetic data can support.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

#: zone -> (code, illustrative 1-bed apartment index average, AED/year)
ZONES: dict[str, tuple[str, float]] = {
    "Business Bay": ("BB", 95_000),
    "Jumeirah Village Circle": ("JVC", 65_000),
    "Downtown Dubai": ("DT", 130_000),
    "Dubai Marina": ("MAR", 110_000),
    "Palm Jumeirah": ("PJ", 170_000),
    "International City": ("IC", 42_000),
}
PROPERTY_TYPES = {"Apartment": 1.0, "Villa": 1.6}
BEDROOMS = (1, 2, 3)

#: Default injected mean premium of new-listing asks over the index average.
DEFAULT_PREMIUMS: dict[str, float] = {
    "Downtown Dubai": 0.22,
    "Dubai Marina": 0.18,
    "Palm Jumeirah": 0.12,
    "Business Bay": 0.05,
    "Jumeirah Village Circle": 0.02,
    "International City": 0.0,
}

#: Default share of renewals where the landlord proposes more than the cap.
DEFAULT_BREACH_RATES: dict[str, float] = {
    "Downtown Dubai": 0.30,
    "Dubai Marina": 0.25,
    "Palm Jumeirah": 0.15,
    "Business Bay": 0.10,
    "Jumeirah Village Circle": 0.08,
    "International City": 0.05,
}


@dataclass
class SyntheticData:
    index: pd.DataFrame
    listings: pd.DataFrame
    renewals: pd.DataFrame
    truth: dict[str, dict[str, float]] = field(default_factory=dict)

    def tables(self) -> dict[str, pd.DataFrame]:
        return {"index": self.index, "listings": self.listings, "renewals": self.renewals}


def generate(
    seed: int = 42,
    start: str = "2025-01",
    months: int = 12,
    listings_per_zone: int = 120,
    renewals_per_zone: int = 80,
    buildings_per_zone: int = 6,
    premiums: dict[str, float] | None = None,
    breach_rates: dict[str, float] | None = None,
) -> SyntheticData:
    """Build a reproducible synthetic index, listing set and renewal set."""
    rng = np.random.default_rng(seed)
    premiums = {**DEFAULT_PREMIUMS, **(premiums or {})}
    breach_rates = {**DEFAULT_BREACH_RATES, **(breach_rates or {})}
    month_labels = pd.period_range(start=start, periods=months, freq="M").strftime("%Y-%m").tolist()

    index_rows = []
    for zone, (_, base) in ZONES.items():
        for p_type, type_mult in PROPERTY_TYPES.items():
            for beds in BEDROOMS:
                for i, month in enumerate(month_labels):
                    drift = 1 + 0.004 * i  # gentle index drift across the year
                    value = base * type_mult * (1 + 0.35 * (beds - 1)) * drift
                    index_rows.append((zone, p_type, beds, month, round(value, -2)))
    index = pd.DataFrame(index_rows, columns=["zone", "property_type", "bedrooms", "month", "index_average"])
    lookup = index.set_index(["zone", "property_type", "bedrooms", "month"])["index_average"]

    def draw_unit(zone: str) -> tuple[str, str, int, str, float]:
        code = ZONES[zone][0]
        building = f"{code}-{rng.integers(1, buildings_per_zone + 1):02d}"
        p_type = rng.choice(list(PROPERTY_TYPES), p=[0.8, 0.2])
        beds = int(rng.choice(BEDROOMS, p=[0.45, 0.35, 0.2]))
        month = rng.choice(month_labels)
        return building, str(p_type), beds, str(month), float(lookup[(zone, p_type, beds, month)])

    listing_rows = []
    for zone in ZONES:
        for _ in range(listings_per_zone):
            building, p_type, beds, month, avg = draw_unit(zone)
            ask = avg * (1 + rng.normal(premiums[zone], 0.06))
            listing_rows.append((building, zone, p_type, beds, month, round(ask, -2)))
    listings = pd.DataFrame(
        listing_rows, columns=["building", "zone", "property_type", "bedrooms", "month", "asking_rent"]
    )
    listings.insert(0, "listing_id", [f"L{n:05d}" for n in range(1, len(listings) + 1)])

    from .rules import max_increase_pct  # local import keeps module import light

    renewal_rows = []
    for zone in ZONES:
        for _ in range(renewals_per_zone):
            building, p_type, beds, month, avg = draw_unit(zone)
            current = round(avg * rng.uniform(0.55, 1.10), -2)
            cap = max_increase_pct(current, avg)
            if rng.random() < breach_rates[zone]:
                proposed = current * (1 + (cap + rng.uniform(3, 15)) / 100)
            else:
                proposed = current * (1 + rng.uniform(0, cap) / 100)
            renewal_rows.append((building, zone, p_type, beds, month, current, float(np.floor(proposed / 100) * 100)))
    renewals = pd.DataFrame(
        renewal_rows,
        columns=["building", "zone", "property_type", "bedrooms", "month", "current_rent", "proposed_rent"],
    )
    renewals.insert(0, "contract_id", [f"R{n:05d}" for n in range(1, len(renewals) + 1)])

    order = ["zone", "property_type", "bedrooms", "month"]
    listings = listings[["listing_id", "zone", "building", *order[1:], "asking_rent"]]
    renewals = renewals[["contract_id", "zone", "building", *order[1:], "current_rent", "proposed_rent"]]

    return SyntheticData(
        index=index,
        listings=listings,
        renewals=renewals,
        truth={"premium": premiums, "breach_rate": breach_rates},
    )
