"""Command-line interface: ``rera-guardian <command>``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .rules import DECREE_REFERENCE, assess_renewal

DISCLAIMER = "Not legal advice. Confirm with the official RERA rental index calculator before acting."


def _aed(value: float) -> str:
    return f"AED {value:,.0f}"


def cmd_renewal(args: argparse.Namespace) -> int:
    result = assess_renewal(args.current, args.index_average, args.proposed)
    position = (
        f"{result.pct_below_index:.1f}% below the index average"
        if result.pct_below_index >= 0
        else f"{-result.pct_below_index:.1f}% above the index average"
    )
    lines = [
        f"Current rent        {_aed(result.current_rent)}",
        f"Index average       {_aed(result.index_average)}  ({position})",
        f"Maximum increase    {result.max_increase_pct:.0f}%  ({DECREE_REFERENCE})",
        f"Maximum renewal     {_aed(result.max_renewal_rent)}",
    ]
    if result.proposed_rent is not None:
        lines.append(f"Proposed rent       {_aed(result.proposed_rent)}  (+{result.proposed_increase_pct:.1f}%)")
        if result.is_within_cap:
            lines.append("Verdict             Within the cap")
        else:
            lines.append(f"Verdict             Over the cap by {_aed(result.excess_over_cap)} a year")
    lines += ["", DISCLAIMER]
    print("\n".join(lines))
    return 0 if result.is_within_cap in (None, True) else 2


def cmd_generate(args: argparse.Namespace) -> int:
    from .data import to_sqlite, write_dir
    from .synthetic import generate

    synthetic = generate(seed=args.seed)
    paths = write_dir(synthetic.tables(), args.out)
    for path in paths:
        print(f"wrote {path}")
    if args.db:
        print(f"wrote {to_sqlite(synthetic.tables(), args.db)}")
    print("Synthetic data: illustrative rents and made-up building codes.")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    import pandas as pd

    from .analysis import building_premiums, check_renewals, listing_premiums, premium_summary, renewal_summary
    from .data import load_dir, to_sqlite

    tables = load_dir(args.data)
    if "listings" not in tables and "renewals" not in tables:
        print(f"error: {args.data} has neither listings.csv nor renewals.csv", file=sys.stderr)
        return 1

    pd.set_option("display.width", 120)
    outputs: dict[str, pd.DataFrame] = {}

    if "listings" in tables:
        premiums = listing_premiums(tables["index"], tables["listings"])
        unmatched = int(premiums["index_average"].isna().sum())
        zones = premium_summary(premiums)
        buildings = building_premiums(premiums, min_listings=args.min_listings)
        outputs.update(listing_premiums=premiums, zone_premiums=zones, building_premiums=buildings)
        print("\nNew-listing premium over the index average (a market signal, not a breach)")
        print(
            _fmt(zones, pct=["median_premium_pct", "p25_premium_pct", "p75_premium_pct"], share=["share_above_index"])
        )
        if unmatched:
            print(f"({unmatched} listing(s) had no matching index row and were left out)")

    if "renewals" in tables:
        checked = check_renewals(tables["index"], tables["renewals"])
        summary = renewal_summary(checked)
        outputs.update(renewal_checks=checked, renewal_summary=summary)
        print(f"\nRenewals proposed above the cap ({DECREE_REFERENCE})")
        print(_fmt(summary, pct=["median_proposed_increase_pct"], share=["over_cap_rate"], aed=["excess_aed"]))

    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        for name, df in outputs.items():
            df.to_csv(out / f"{name}.csv", index=False)
        print(f"\nwrote {len(outputs)} report(s) to {out}")
    if args.db:
        to_sqlite({**tables, **outputs}, args.db)
        print(f"wrote {args.db}")
    print(f"\n{DISCLAIMER}")
    return 0


def _fmt(df, pct=(), share=(), aed=()) -> str:
    view = df.copy()
    for column in pct:
        view[column] = view[column].map(lambda v: f"{v:+.1f}%")
    for column in share:
        view[column] = view[column].map(lambda v: f"{v:.0%}")
    for column in aed:
        view[column] = view[column].map(lambda v: f"{v:,.0f}")
    return view.to_string(index=False)


def cmd_app(args: argparse.Namespace) -> int:
    try:
        from .app import create_app
    except ImportError:  # pragma: no cover - depends on optional extra
        print('error: the dashboard needs the "app" extra: pip install "rera-guardian[app]"', file=sys.stderr)
        return 1
    create_app(args.data).run(host=args.host, port=args.port, debug=args.debug)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rera-guardian",
        description="Check Dubai rent renewals against the Decree 43 cap and measure market premiums.",
        epilog=DISCLAIMER,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("renewal", help="check one renewal against the rent-increase cap")
    p.add_argument("--current", type=float, required=True, help="current annual rent, AED")
    p.add_argument("--index-average", type=float, required=True, help="RERA index average for similar units, AED")
    p.add_argument("--proposed", type=float, help="landlord's proposed annual rent, AED")
    p.set_defaults(func=cmd_renewal)

    p = sub.add_parser("generate", help="write a synthetic demo dataset")
    p.add_argument("--out", default="data/sample", help="output folder (default: data/sample)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--db", help="also write a SQLite database here")
    p.set_defaults(func=cmd_generate)

    p = sub.add_parser("analyze", help="analyse index.csv with listings.csv and/or renewals.csv")
    p.add_argument("data", help="folder holding index.csv and listings.csv and/or renewals.csv")
    p.add_argument("--out", help="write report CSVs to this folder")
    p.add_argument("--db", help="write inputs and reports to a SQLite database")
    p.add_argument("--min-listings", type=int, default=5, help="minimum listings to rank a building (default: 5)")
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("app", help="launch the dashboard (needs the app extra)")
    p.add_argument("--data", default="data/sample", help="data folder (default: data/sample)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8050)
    p.add_argument("--debug", action="store_true")
    p.set_defaults(func=cmd_app)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
