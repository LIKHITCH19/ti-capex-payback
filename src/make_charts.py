"""Charts for the README and memo (PNG) plus flat CSVs for Tableau Public.

    python3 src/make_charts.py
"""
import pathlib
import sqlite3

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
IMG = ROOT / "docs/img"
TAB = ROOT / "tableau"
BLUE, ORANGE, AQUA, GRAY, INK, INK2 = "#257de0", "#f47230", "#00b894", "#b3b3b3", "#191919", "#666666"

plt.rcParams.update({
    "text.usetex": False, "axes.formatter.use_mathtext": False,
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#cccccc", "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#eeeeee", "grid.linewidth": 0.8, "axes.axisbelow": True,
})


def finish(fig, ax, title, sub, name):
    ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="bold", pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)
    fig.tight_layout()
    fig.savefig(IMG / name, dpi=160)
    plt.close(fig)


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(exist_ok=True)
    con = sqlite3.connect(ROOT / "data/ti_capex.db")
    wb = load_workbook(ROOT / "model/ti_capex_model.xlsx", data_only=True)
    h = wb["History"]
    years = [str(h.cell(3, c).value) for c in range(2, 13)]
    row = lambda r: [h.cell(r, c).value for c in range(2, 13)]  # noqa: E731
    capex, dep, fcfm = [v / 1000 for v in row(7)], [v / 1000 for v in row(8)], row(13)
    norm = h["M13"].value

    # 1. Capex and depreciation
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = range(len(years))
    ax.bar(x, capex, color=BLUE, width=0.6, label="Capex")
    ax.plot(x, dep, color=ORANGE, linewidth=2, marker="o", markersize=5, label="Depreciation")
    for i in (7, 10):
        ax.annotate(f"${capex[i]:.1f}B", (i, capex[i]), textcoords="offset points", xytext=(0, 4), ha="center", fontsize=9, color=INK)
    ax.annotate(f"${dep[9]:.1f}B", (9, dep[9]), textcoords="offset points", xytext=(-14, 8), ha="center", fontsize=9, color=INK)
    ax.set_xticks(list(x), years)
    ax.set_ylabel("USD billions")
    ax.legend(frameon=False, loc="upper left")
    finish(fig, ax, "TI spent about \\$5B a year on fabs, then cut to about \\$2B",
           "Capex and depreciation, 2016 to 2026E (2026E = Q1 to Q3 actual plus our Q4 forecast). Source: SEC filings", "capex_vs_depreciation.png")

    # 2. Free cash flow margin vs pre-cycle norm
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(x, [v * 100 for v in fcfm], color=[GRAY if i < 5 else BLUE for i in x], width=0.6)
    ax.axhline(norm * 100, color=ORANGE, linewidth=2, linestyle="--")
    ax.text(len(years) - 0.4, norm * 100 + 1.2, f"2016 to 2020 average {norm:.1%}", ha="right", fontsize=9, color=INK)
    for i in (7, 10):
        ax.annotate(f"{fcfm[i]:.1%}", (i, fcfm[i] * 100), textcoords="offset points", xytext=(0, 4), ha="center", fontsize=9, color=INK)
    ax.set_xticks(list(x), years)
    ax.set_ylabel("Free cash flow, % of revenue")
    finish(fig, ax, "Free cash flow margin fell to 7.7% and is now back above the old norm",
           "TI definition: operating cash flow minus capex plus CHIPS Act incentives (2026E includes \\$1.1B). Gray = pre-cycle", "fcf_margin.png")

    # 3. 2026 capex guidance timeline
    g = pd.read_csv(ROOT / "data/processed/ti_guidance.csv")
    g26 = g[(g.metric == "capex") & (g.target_year == 2026)].sort_values("call_date")
    fig, ax = plt.subplots(figsize=(8, 4.2))
    labels = [d[:7] for d in g26.call_date]
    xi = range(len(g26))
    for i, (_, r) in enumerate(g26.iterrows()):
        if r.low == r.high:
            ax.plot(i, r.low, marker="o", color=BLUE, markersize=8)
        else:
            ax.bar(i, r.high - r.low, bottom=r.low, width=0.45, color=BLUE, alpha=0.85)
    ytd = capex[10]
    ax.axhline(ytd, color=ORANGE, linewidth=2, linestyle="--")
    ax.text(0, ytd - 0.32, f"Our 2026 estimate \\${ytd:.1f}B (Q1 to Q3 actual \\$1.65B)", ha="left", fontsize=9, color=INK)
    ax.set_xticks(list(xi), labels, rotation=0, fontsize=8)
    ax.set_ylim(0, 5.6)
    ax.set_ylabel("USD billions")
    finish(fig, ax, "How TI's guide for 2026 capex moved: \\$5B down to \\$2B to \\$3B",
           "Each bar is the range TI gave on that call (dot = single number). Extracted from transcripts", "capex_2026_guidance.png")

    # 4. Peer capex intensity
    pr = pd.read_sql("SELECT ticker, fiscal_year, capex_pct_revenue FROM v_peer_ratios WHERE fiscal_year BETWEEN 2019 AND 2025", con)
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for t, grp in pr.groupby("ticker"):
        ti = t == "TXN"
        ax.plot(grp.fiscal_year, grp.capex_pct_revenue, color=BLUE if ti else GRAY, linewidth=2.5 if ti else 1.5,
                marker="o" if ti else None, markersize=5, zorder=3 if ti else 2)
        last = grp.iloc[-1]
        nudge = {"NXPI": 0.6, "MCHP": -0.6}.get(t, 0)
        ax.text(last.fiscal_year + 0.1, last.capex_pct_revenue + nudge, "TI" if ti else t, fontsize=9,
                color=INK if ti else INK2, va="center")
    ax.set_xlim(2018.8, 2025.7)
    ax.set_ylabel("Capex, % of revenue")
    finish(fig, ax, "No analog peer came close to TI's capital intensity",
           "Capex as % of revenue by fiscal year. ADI ends early Nov, Microchip ends Mar. Source: SEC filings", "peer_capex_intensity.png")

    # Tableau Public extracts
    pd.read_sql("SELECT * FROM v_peer_ratios", con).to_csv(TAB / "peer_ratios.csv", index=False)
    pd.read_csv(ROOT / "data/processed/guidance_timeline.csv").to_csv(TAB / "guidance_timeline.csv", index=False)
    gm = row(16)
    period = ["Pre-cycle" if y < "2021" else ("Estimate" if y == "2026E" else "Build cycle") for y in years]
    hist = pd.DataFrame({"year": years, "capex_b": capex, "depreciation_b": dep, "fcf_margin": fcfm,
                         "gross_margin": gm, "period": period})
    hist.to_csv(TAB / "ti_history.csv", index=False)
    long = [(y, m, round(v, 3)) for y, c, d in zip(years, capex, dep) for m, v in (("Capex", c), ("Depreciation", d))]
    pd.DataFrame(long, columns=["year", "measure", "usd_billions"]).to_csv(TAB / "ti_capex_depreciation_long.csv", index=False)
    g26 = g26.assign(call=g26.call_date.str[:7], mid=(g26.low + g26.high) / 2, range=g26.high - g26.low)
    g26[["call", "call_date", "low", "high", "mid", "range"]].to_csv(TAB / "capex_2026_guidance.csv", index=False)
    print("charts:", sorted(p.name for p in IMG.glob("*.png")))


if __name__ == "__main__":
    main()
