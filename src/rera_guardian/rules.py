"""Dubai rent-increase rules for lease renewals.

Implements Article 1 of Dubai Decree No. 43 of 2013 ("Determining Rent Increase
for Real Property"). On renewal, the maximum increase depends on how far the
current rent sits *below* the average rental value of similar units, as given
by the RERA Rent Index (Article 3):

=====================================  ==========================
Current rent vs. index average         Maximum increase on renewal
=====================================  ==========================
Up to 10% below (or above the average)  0%
11% to 20% below                        5% of current rent
21% to 30% below                        10% of current rent
31% to 40% below                        15% of current rent
More than 40% below                     20% of current rent
=====================================  ==========================

The decree states the bands in whole percentages ("up to 10%", "11% to 20%").
This module treats each band as running up to and including its upper bound,
so a rent 10.5% below the average falls in the 5% band. That is an
interpretation for fractional gaps, not a ruling: check the official RERA
calculator for a binding answer.

The decree governs renewals only. It does not cap the rent asked on a new lease.
"""

from __future__ import annotations

from dataclasses import dataclass

#: (upper bound of "% below index average", max increase %) in ascending order.
#: Anything beyond the last bound gets :data:`MAX_INCREASE_PCT`.
BANDS: tuple[tuple[float, float], ...] = (
    (10.0, 0.0),
    (20.0, 5.0),
    (30.0, 10.0),
    (40.0, 15.0),
)
MAX_INCREASE_PCT = 20.0

DECREE_REFERENCE = "Dubai Decree No. 43 of 2013, Article 1"


@dataclass(frozen=True)
class RenewalAssessment:
    """Result of checking a renewal against the rent-increase bands."""

    current_rent: float
    index_average: float
    pct_below_index: float
    max_increase_pct: float
    max_renewal_rent: float
    proposed_rent: float | None = None

    @property
    def proposed_increase_pct(self) -> float | None:
        if self.proposed_rent is None:
            return None
        return (self.proposed_rent - self.current_rent) / self.current_rent * 100

    @property
    def is_within_cap(self) -> bool | None:
        """``True`` if the proposed rent is at or under the cap, ``None`` if no proposal."""
        if self.proposed_rent is None:
            return None
        # Allow for rounding to the dirham.
        return self.proposed_rent <= self.max_renewal_rent + 0.5

    @property
    def excess_over_cap(self) -> float | None:
        """AED per year the proposal exceeds the cap (0 if compliant)."""
        if self.proposed_rent is None:
            return None
        return max(0.0, self.proposed_rent - self.max_renewal_rent)


def pct_below_index(current_rent: float, index_average: float) -> float:
    """How far ``current_rent`` sits below ``index_average``, in percent.

    Negative when the current rent is above the index average.
    """
    _require_positive(current_rent=current_rent, index_average=index_average)
    return (index_average - current_rent) / index_average * 100


def max_increase_pct(current_rent: float, index_average: float) -> float:
    """Maximum permitted renewal increase, as a % of the current rent."""
    gap = pct_below_index(current_rent, index_average)
    for upper_bound, allowed in BANDS:
        if gap <= upper_bound:
            return allowed
    return MAX_INCREASE_PCT


def assess_renewal(
    current_rent: float,
    index_average: float,
    proposed_rent: float | None = None,
) -> RenewalAssessment:
    """Check a renewal against the Decree 43 bands.

    Args:
        current_rent: Annual rent on the expiring contract (AED).
        index_average: Average annual rent for similar units from the RERA
            Rent Index (AED).
        proposed_rent: Annual rent the landlord proposes on renewal (AED),
            optional.
    """
    if proposed_rent is not None:
        _require_positive(proposed_rent=proposed_rent)
    gap = pct_below_index(current_rent, index_average)
    allowed = max_increase_pct(current_rent, index_average)
    return RenewalAssessment(
        current_rent=float(current_rent),
        index_average=float(index_average),
        pct_below_index=gap,
        max_increase_pct=allowed,
        max_renewal_rent=current_rent * (1 + allowed / 100),
        proposed_rent=None if proposed_rent is None else float(proposed_rent),
    )


def _require_positive(**values: float) -> None:
    for name, value in values.items():
        if value is None or value <= 0:
            raise ValueError(f"{name} must be a positive number, got {value!r}")
