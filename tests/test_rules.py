import pytest

from rera_guardian.rules import assess_renewal, max_increase_pct, pct_below_index


@pytest.mark.parametrize(
    ("current", "expected"),
    [
        (120_000, 0),  # above the average
        (100_000, 0),  # at the average
        (90_000, 0),  # exactly 10% below: top of band a
        (89_500, 5),  # 10.5% below: treated as band b
        (80_000, 5),  # exactly 20% below
        (79_000, 10),
        (70_000, 10),  # exactly 30% below
        (65_000, 15),
        (60_000, 15),  # exactly 40% below
        (59_900, 20),
        (30_000, 20),
    ],
)
def test_bands(current, expected):
    assert max_increase_pct(current, 100_000) == expected


def test_pct_below_index_is_negative_above_average():
    assert pct_below_index(110_000, 100_000) == pytest.approx(-10)


def test_assessment_without_proposal():
    r = assess_renewal(75_000, 100_000)
    assert r.max_increase_pct == 10
    assert r.max_renewal_rent == pytest.approx(82_500)
    assert r.is_within_cap is None
    assert r.excess_over_cap is None


def test_assessment_over_cap():
    r = assess_renewal(80_000, 100_000, 90_000)
    assert r.max_renewal_rent == pytest.approx(84_000)
    assert r.proposed_increase_pct == pytest.approx(12.5)
    assert r.is_within_cap is False
    assert r.excess_over_cap == pytest.approx(6_000)


def test_assessment_at_cap_is_within():
    r = assess_renewal(70_000, 100_000, 77_000)
    assert r.is_within_cap is True
    assert r.excess_over_cap == 0


@pytest.mark.parametrize("bad", [0, -1, None])
def test_rejects_non_positive(bad):
    with pytest.raises(ValueError):
        assess_renewal(bad, 100_000)
    with pytest.raises(ValueError):
        assess_renewal(80_000, bad)
