"""Dash dashboard: renewal check, market premium and renewal audit.

Run with ``rera-guardian app --data <folder>``.
"""

from __future__ import annotations

from pathlib import Path

import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html

from .analysis import building_premiums, check_renewals, listing_premiums, premium_summary, renewal_summary
from .data import load_dir
from .rules import DECREE_REFERENCE, assess_renewal

INK = "#1f2933"
MUTED = "#616e7c"
ACCENT = "#0b6e4f"
WARN = "#b42318"
BORDER = "#e4e7eb"
FONT = "Inter, -apple-system, Segoe UI, Roboto, sans-serif"

CARD = {"border": f"1px solid {BORDER}", "borderRadius": "8px", "padding": "20px", "background": "white"}
LABEL = {"fontSize": "13px", "color": MUTED, "marginTop": "12px", "display": "block"}


def _figure_layout(fig: go.Figure, title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0, "font": {"size": 15}},
        font={"family": FONT, "color": INK, "size": 12},
        plot_bgcolor="white",
        paper_bgcolor="white",
        margin={"l": 60, "r": 20, "t": 50, "b": 60},
        yaxis={"title": y_title, "gridcolor": BORDER, "zerolinecolor": "#9aa5b1"},
        xaxis={"title": None},
        showlegend=False,
    )
    return fig


def _table(rows: list[dict], headers: dict[str, str]) -> html.Table:
    """A plain HTML table: ``headers`` maps column key to display name."""
    cell = {"padding": "6px 12px", "borderBottom": f"1px solid {BORDER}", "textAlign": "left", "fontSize": "13px"}
    head = html.Tr([html.Th(name, style={**cell, "fontWeight": "600"}) for name in headers.values()])
    body = [html.Tr([html.Td(_fmt_cell(row[key]), style=cell) for key in headers]) for row in rows]
    return html.Table([html.Thead(head), html.Tbody(body)], style={"borderCollapse": "collapse", "width": "100%"})


def _fmt_cell(value) -> str:
    if isinstance(value, float):
        return f"{value:,.0f}" if abs(value) >= 1000 else f"{value:.1f}"
    return str(value)


def create_app(data_dir: str | Path = "data/sample") -> Dash:
    tables = load_dir(data_dir)
    index = tables["index"]
    premiums = listing_premiums(index, tables["listings"]) if "listings" in tables else None
    checked = check_renewals(index, tables["renewals"]) if "renewals" in tables else None

    zones = sorted(index["zone"].unique())
    types = sorted(index["property_type"].unique())
    beds = sorted(index["bedrooms"].unique())
    months = sorted(index["month"].unique())
    is_sample = Path(data_dir).resolve().name == "sample"

    app = Dash(__name__, title="RERA Guardian")

    def dropdown(id_, options, value):
        return dcc.Dropdown(
            id=id_, options=[{"label": str(o), "value": o} for o in options], value=value, clearable=False
        )

    banner = (
        html.Div(
            "Demo mode: synthetic data with illustrative rents and made-up building codes. "
            "Load your own index, listings and renewals to use it for real.",
            style={
                "background": "#fff8e6",
                "border": "1px solid #f5d48a",
                "padding": "10px 14px",
                "borderRadius": "6px",
                "fontSize": "13px",
                "marginBottom": "16px",
            },
        )
        if is_sample
        else None
    )

    renewal_tab = html.Div(
        [
            html.Div(
                [
                    html.Label("Zone", style=LABEL),
                    dropdown("r-zone", zones, zones[0]),
                    html.Label("Property type", style=LABEL),
                    dropdown("r-type", types, types[0]),
                    html.Label("Bedrooms", style=LABEL),
                    dropdown("r-beds", beds, beds[0]),
                    html.Label("Index month", style=LABEL),
                    dropdown("r-month", months, months[-1]),
                    html.Label("Index average, AED/year (from the RERA calculator)", style=LABEL),
                    dcc.Input(id="r-index", type="number", min=1, style={"width": "100%"}),
                    html.Label("Current rent, AED/year", style=LABEL),
                    dcc.Input(id="r-current", type="number", min=1, value=80_000, style={"width": "100%"}),
                    html.Label("Landlord's proposed rent, AED/year", style=LABEL),
                    dcc.Input(id="r-proposed", type="number", min=1, value=90_000, style={"width": "100%"}),
                ],
                style={**CARD, "flex": "1", "minWidth": "260px"},
            ),
            html.Div(id="r-result", style={**CARD, "flex": "2", "minWidth": "320px"}),
        ],
        style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginTop": "16px"},
    )

    tabs = [dcc.Tab(label="Renewal check", value="renewal", children=renewal_tab)]

    if premiums is not None:
        tabs.append(
            dcc.Tab(
                label="Market premium",
                value="premium",
                children=html.Div(
                    [
                        html.P(
                            "How far new-listing asks sit above the index average. New leases are not capped, "
                            "so this shows where the index lags the market. It is not a breach.",
                            style={"color": MUTED, "fontSize": "13px"},
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Label("Property type", style=LABEL),
                                        dropdown("p-type", ["All", *types], "All"),
                                    ],
                                    style={"width": "200px"},
                                ),
                                html.Div(
                                    [html.Label("Bedrooms", style=LABEL), dropdown("p-beds", ["All", *beds], "All")],
                                    style={"width": "200px"},
                                ),
                            ],
                            style={"display": "flex", "gap": "16px"},
                        ),
                        dcc.Graph(id="p-chart", config={"displayModeBar": False}),
                        html.H4("Buildings with the highest median premium (5+ listings)", style={"fontSize": "14px"}),
                        html.Div(id="p-buildings"),
                    ],
                    style={**CARD, "marginTop": "16px"},
                ),
            )
        )

    if checked is not None:
        summary = renewal_summary(checked)
        fig = go.Figure(
            go.Bar(
                x=summary["zone"],
                y=summary["over_cap_rate"] * 100,
                marker_color=WARN,
                text=[f"{v:.0%}" for v in summary["over_cap_rate"]],
                textposition="outside",
            )
        )
        _figure_layout(fig, "Share of renewals proposed above the cap", "% of renewals")
        worst = checked[checked["within_cap"] == False].nlargest(10, "excess_over_cap")  # noqa: E712
        worst = worst[
            [
                "contract_id",
                "zone",
                "building",
                "bedrooms",
                "current_rent",
                "proposed_rent",
                "max_renewal_rent",
                "excess_over_cap",
            ]
        ].round(0)
        worst["bedrooms"] = worst["bedrooms"].astype(int)
        tabs.append(
            dcc.Tab(
                label="Renewal audit",
                value="audit",
                children=html.Div(
                    [
                        html.P(
                            f"Renewals checked against {DECREE_REFERENCE}.", style={"color": MUTED, "fontSize": "13px"}
                        ),
                        dcc.Graph(figure=fig, config={"displayModeBar": False}),
                        html.H4("Largest excess over the cap (AED/year)", style={"fontSize": "14px"}),
                        _table(
                            worst.to_dict("records"),
                            {
                                "contract_id": "Contract",
                                "zone": "Zone",
                                "building": "Building",
                                "bedrooms": "Beds",
                                "current_rent": "Current",
                                "proposed_rent": "Proposed",
                                "max_renewal_rent": "Cap",
                                "excess_over_cap": "Excess",
                            },
                        ),
                    ],
                    style={**CARD, "marginTop": "16px"},
                ),
            )
        )

    app.layout = html.Div(
        [
            html.H1("RERA Guardian", style={"margin": "0", "fontSize": "26px"}),
            html.P(
                "Dubai rent-renewal cap checks and market-premium analysis.", style={"color": MUTED, "marginTop": "4px"}
            ),
            banner,
            dcc.Tabs(value="renewal", children=tabs),
            html.P(
                "Not legal advice. Confirm with the official RERA rental index calculator before acting.",
                style={"color": MUTED, "fontSize": "12px", "marginTop": "24px"},
            ),
        ],
        style={
            "maxWidth": "1100px",
            "margin": "0 auto",
            "padding": "28px 20px",
            "fontFamily": FONT,
            "color": INK,
            "background": "#f7f8fa",
            "minHeight": "100vh",
        },
    )

    lookup = index.set_index(["zone", "property_type", "bedrooms", "month"])["index_average"]

    @app.callback(
        Output("r-index", "value"),
        Input("r-zone", "value"),
        Input("r-type", "value"),
        Input("r-beds", "value"),
        Input("r-month", "value"),
    )
    def fill_index(zone, p_type, n_beds, month):
        try:
            return float(lookup[(zone, p_type, int(n_beds), month)])
        except KeyError:
            return None

    @app.callback(
        Output("r-result", "children"),
        Input("r-index", "value"),
        Input("r-current", "value"),
        Input("r-proposed", "value"),
    )
    def show_result(index_average, current, proposed):
        if not index_average or not current:
            return html.P("Enter the index average and the current rent.", style={"color": MUTED})
        try:
            r = assess_renewal(current, index_average, proposed or None)
        except ValueError as exc:
            return html.P(str(exc), style={"color": WARN})
        where = f"{r.pct_below_index:.1f}% below" if r.pct_below_index >= 0 else f"{-r.pct_below_index:.1f}% above"
        rows = [
            ("Current rent vs index average", f"{where} the average"),
            ("Maximum increase allowed", f"{r.max_increase_pct:.0f}%"),
            ("Maximum renewal rent", f"AED {r.max_renewal_rent:,.0f}"),
        ]
        verdict = None
        if r.proposed_rent is not None:
            rows.append(("Proposed increase", f"{r.proposed_increase_pct:+.1f}%"))
            ok = r.is_within_cap
            verdict = html.Div(
                "Within the cap" if ok else f"Over the cap by AED {r.excess_over_cap:,.0f} a year",
                style={
                    "fontSize": "22px",
                    "fontWeight": "600",
                    "color": ACCENT if ok else WARN,
                    "marginBottom": "12px",
                },
            )
        return [
            verdict,
            html.Table(
                [
                    html.Tr(
                        [
                            html.Td(k, style={"color": MUTED, "padding": "6px 24px 6px 0"}),
                            html.Td(v, style={"fontWeight": "600"}),
                        ]
                    )
                    for k, v in rows
                ]
            ),
            html.P(
                f"Rule: {DECREE_REFERENCE}. Applies to renewals only.",
                style={"color": MUTED, "fontSize": "12px", "marginTop": "16px"},
            ),
        ]

    if premiums is not None:

        @app.callback(
            Output("p-chart", "figure"),
            Output("p-buildings", "children"),
            Input("p-type", "value"),
            Input("p-beds", "value"),
        )
        def update_premium(p_type, n_beds):
            subset = premiums
            if p_type != "All":
                subset = subset[subset["property_type"] == p_type]
            if n_beds != "All":
                subset = subset[subset["bedrooms"] == int(n_beds)]
            zones_df = premium_summary(subset)
            fig = go.Figure(
                go.Bar(
                    x=zones_df["zone"],
                    y=zones_df["median_premium_pct"],
                    marker_color=ACCENT,
                    error_y={
                        "type": "data",
                        "symmetric": False,
                        "color": "#9aa5b1",
                        "array": zones_df["p75_premium_pct"] - zones_df["median_premium_pct"],
                        "arrayminus": zones_df["median_premium_pct"] - zones_df["p25_premium_pct"],
                    },
                    hovertemplate="%{x}<br>median %{y:.1f}%<extra></extra>",
                )
            )
            _figure_layout(
                fig,
                "Median new-listing premium over the index average (bars: 25th to 75th percentile)",
                "% above index average",
            )
            b = building_premiums(subset, min_listings=5).head(15)
            b = b.assign(
                median_premium_pct=b["median_premium_pct"].round(1),
                share_above_index=(b["share_above_index"] * 100).round(0),
            )
            headers = {
                "zone": "Zone",
                "building": "Building",
                "listings": "Listings",
                "median_premium_pct": "Median premium %",
                "share_above_index": "% above index",
            }
            return fig, _table(b.head(10).to_dict("records"), headers)

    return app


def main() -> None:  # pragma: no cover
    create_app().run(debug=True)


if __name__ == "__main__":  # pragma: no cover
    main()
