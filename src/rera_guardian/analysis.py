"""Market premium and renewal-cap analysis.

Two different questions, kept apart on purpose:

* **Market premium** (:func:`listing_premiums`): how far asking rents on new
  listings sit above the RERA index average. New leases are not capped by
  Decree 43, so a premium is a *market signal* (where the index lags the
  market), not a breach.
* **Renewal check** (:func:`check_renewals`): whether a proposed renewal rent
  exceeds the cap in Decree 43. This one *is* a rule check.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from .data import KEY_COLUMNS, validate
from .rules import BANDS, MAX_INCREASE_PCT


def _band_pct(pct_below: pd.Series) -> pd.Series:
    """Vectorised :func:`rera_guardian.rules.max_increase_pct`."""
    conditions = [pct_below <= upper for upper, _ in BANDS]
    choices = [allowed for _, allowed in BANDS]
    return pd.Series(
        np.select(conditions, choices, default=MAX_INCREASE_PCT),
        index=pct_below.index,
        dtype="float64",
    )


def _attach_index(table: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    merged = table.merge(index, on=KEY_COLUMNS, how="left", validate="many_to_one")
    return merged


def listing_premiums(index: pd.DataFrame, listings: pd.DataFrame) -> pd.DataFrame:
    """Each listing with its index average and premium over it.

    Listings with no matching index row keep ``NaN`` in ``index_average`` and
    ``premium_pct``; count them with ``df["index_average"].isna().sum()``.
    """
    index = validate(index, "index")
    listings = validate(listings, "listings")
    out = _attach_index(listings, index)
    out["premium_pct"] = (out["asking_rent"] - out["index_average"]) / out["index_average"] * 100
    return out


def premium_summary(
    premiums: pd.DataFrame,
    by: Sequence[str] = ("zone",),
) -> pd.DataFrame:
    """Median premium, share of listings above the index and listing count per group."""
    matched = premiums.dropna(subset=["premium_pct"])
    grouped = matched.groupby(list(by), observed=True)
    summary = grouped.agg(
        listings=("premium_pct", "size"),
        median_premium_pct=("premium_pct", "median"),
        p25_premium_pct=("premium_pct", lambda s: s.quantile(0.25)),
        p75_premium_pct=("premium_pct", lambda s: s.quantile(0.75)),
        share_above_index=("premium_pct", lambda s: float((s > 0).mean())),
    ).reset_index()
    return summary.sort_values("median_premium_pct", ascending=False, ignore_index=True)


def building_premiums(premiums: pd.DataFrame, min_listings: int = 3) -> pd.DataFrame:
    """Premium per building, keeping only buildings with ``min_listings`` or more.

    A small minimum avoids ranking a building on one or two listings.
    """
    summary = premium_summary(premiums, by=("zone", "building"))
    return summary[summary["listings"] >= min_listings].reset_index(drop=True)


def check_renewals(index: pd.DataFrame, renewals: pd.DataFrame) -> pd.DataFrame:
    """Check every renewal against the Decree 43 cap.

    Adds ``index_average``, ``pct_below_index``, ``max_increase_pct``,
    ``max_renewal_rent``, ``proposed_increase_pct``, ``within_cap`` and
    ``excess_over_cap`` (AED per year). Renewals with no matching index row get
    ``NaN`` and ``within_cap = <NA>``.
    """
    index = validate(index, "index")
    renewals = validate(renewals, "renewals")
    out = _attach_index(renewals, index)

    out["pct_below_index"] = (out["index_average"] - out["current_rent"]) / out["index_average"] * 100
    out["max_increase_pct"] = _band_pct(out["pct_below_index"]).where(out["index_average"].notna())
    out["max_renewal_rent"] = out["current_rent"] * (1 + out["max_increase_pct"] / 100)
    out["proposed_increase_pct"] = (out["proposed_rent"] - out["current_rent"]) / out["current_rent"] * 100
    within = out["proposed_rent"] <= out["max_renewal_rent"] + 0.5
    out["within_cap"] = within.astype("boolean").mask(out["index_average"].isna())
    out["excess_over_cap"] = (out["proposed_rent"] - out["max_renewal_rent"]).clip(lower=0)
    return out


def renewal_summary(checked: pd.DataFrame, by: Sequence[str] = ("zone",)) -> pd.DataFrame:
    """Contracts, contracts over the cap, breach rate and total excess per group."""
    matched = checked.dropna(subset=["index_average"])
    over = ~matched["within_cap"].astype(bool)
    summary = (
        matched.assign(over_cap=over)
        .groupby(list(by), observed=True)
        .agg(
            contracts=("contract_id", "size"),
            over_cap=("over_cap", "sum"),
            excess_aed=("excess_over_cap", "sum"),
            median_proposed_increase_pct=("proposed_increase_pct", "median"),
        )
        .reset_index()
    )
    summary["over_cap_rate"] = summary["over_cap"] / summary["contracts"]
    return summary.sort_values("over_cap_rate", ascending=False, ignore_index=True)
