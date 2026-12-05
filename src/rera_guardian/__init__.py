"""RERA Guardian: Dubai rent-renewal cap checks and market-premium analysis."""

from .analysis import (
    building_premiums,
    check_renewals,
    listing_premiums,
    premium_summary,
    renewal_summary,
)
from .rules import RenewalAssessment, assess_renewal, max_increase_pct, pct_below_index

__all__ = [
    "RenewalAssessment",
    "assess_renewal",
    "building_premiums",
    "check_renewals",
    "listing_premiums",
    "max_increase_pct",
    "pct_below_index",
    "premium_summary",
    "renewal_summary",
]

__version__ = "1.0.0"
