# RERA Guardian

[![CI](https://github.com/Darshil562002/rera-guardian-dubai-rent-gap/actions/workflows/ci.yml/badge.svg)](https://github.com/Darshil562002/rera-guardian-dubai-rent-gap/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%E2%80%933.13-blue)
![License](https://img.shields.io/badge/license-Apache%202.0-green)

**Check whether a Dubai rent renewal breaks the legal cap, and see where new-listing asks run furthest ahead of the RERA rent index.**

A Python package, command-line tool and dashboard. The renewal rule implements Dubai Decree No. 43 of 2013 and is unit-tested at every band edge.

![Renewal check](docs/renewal-check.png)

> **Data note.** The bundled dataset in `data/sample` is **synthetic**: rents are illustrative and buildings carry made-up codes (`DT-04`). It exists to demonstrate and test the engine. Point the tool at your own data to analyse the real market.

---

## The rule it applies

On **renewal**, Decree No. 43 of 2013 (Article 1) caps the increase based on how far the current rent sits below the average rent for similar units in the RERA Rent Index:

| Current rent vs index average | Maximum increase |
|---|---|
| Up to 10% below, or above the average | 0% |
| 11% to 20% below | 5% |
| 21% to 30% below | 10% |
| 31% to 40% below | 15% |
| More than 40% below | 20% |

The decree does **not** cap the rent on a new lease. So the tool keeps two questions apart:

| | Renewal check | Market premium |
|---|---|---|
| Question | Is the proposed renewal rent over the legal cap? | How far do new-listing asks sit above the index average? |
| Nature | A rule check | A market signal (where the index lags the market) |
| Who uses it | Tenants before signing, landlords and property managers before sending notices | Investors, analysts, policy teams |

## Quick start

```bash
git clone https://github.com/Darshil562002/rera-guardian-dubai-rent-gap
cd rera-guardian-dubai-rent-gap
pip install -e ".[app]"
```

**Check one renewal**

```console
$ rera-guardian renewal --current 80000 --index-average 100000 --proposed 90000
Current rent        AED 80,000
Index average       AED 100,000  (20.0% below the index average)
Maximum increase    5%  (Dubai Decree No. 43 of 2013, Article 1)
Maximum renewal     AED 84,000
Proposed rent       AED 90,000  (+12.5%)
Verdict             Over the cap by AED 6,000 a year
```

The exit code is `2` when a proposal is over the cap, so the check can run inside scripts.

**Analyse a portfolio**

```bash
rera-guardian analyze data/sample --out reports/ --db reports/rera.db
```

Prints the median new-listing premium per zone and the share of renewals proposed above the cap, and writes every table to CSV and SQLite.

**Open the dashboard**

```bash
rera-guardian app --data data/sample   # http://127.0.0.1:8050
```

<p>
<img src="docs/market-premium.png" width="49%" alt="Market premium by zone">
<img src="docs/renewal-audit.png" width="49%" alt="Renewal audit">
</p>

**Use it as a library**

```python
from rera_guardian import assess_renewal, check_renewals

assess_renewal(current_rent=70_000, index_average=100_000, proposed_rent=77_000).is_within_cap  # True
```

## Bring your own data

Put up to three CSV files in a folder. `month` is `YYYY-MM` and rents are annual, in AED.

| File | Columns | Source ideas |
|---|---|---|
| `index.csv` (required) | `zone, property_type, bedrooms, month, index_average` | RERA rental index calculator, DLD Smart Rental Index |
| `listings.csv` | `listing_id, zone, building, property_type, bedrooms, month, asking_rent` | Portal exports or your own listing feed |
| `renewals.csv` | `contract_id, zone, building, property_type, bedrooms, month, current_rent, proposed_rent` | A landlord's, property manager's or tenant group's own contracts |

Inputs are validated on load: missing columns, bad months, non-positive rents and duplicate index rows are rejected with a clear message.

## How it is built

```
src/rera_guardian/
├── rules.py       Decree 43 bands and the single-renewal assessment
├── analysis.py    listing premiums, building ranking, portfolio renewal checks
├── data.py        CSV schemas, validation, SQLite export
├── synthetic.py   reproducible demo data with known injected signals
├── cli.py         rera-guardian command
└── app.py         Dash dashboard
tests/             38 tests: band edges, schemas, analysis, CLI, app
notebooks/         case-study.ipynb, the method walked through end to end
```

- pandas and NumPy only for the core; Dash and Plotly are an optional extra.
- CI runs Ruff and pytest on Python 3.10 to 3.13 for every push and pull request.
- The synthetic generator records what it injected, and a test checks that the engine recovers each zone's premium within 1.5 points and breach rate within 6 points.

## Limits

- Fractional gaps: the decree states whole-percent bands ("11% to 20%"). This tool puts 10.5% below in the 5% band. Check the official RERA calculator for a binding figure.
- The 2025 Smart Rental Index rates individual buildings, so the right "average for similar units" can differ within a zone. Supply index values at the level you have.
- Notice periods and other tenancy-law conditions are out of scope.
- Not legal advice.

---

Darshil Shethia · [LinkedIn](https://www.linkedin.com/in/darshildipenshethia/) · Apache 2.0 licence
