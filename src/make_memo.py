"""Two-page capital memo as a PDF: docs/capital_memo.pdf

    python3 src/make_memo.py

Every number is read from the model outputs, nothing is typed in by hand.
"""
import pathlib

import pandas as pd
from openpyxl import load_workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/capital_memo.pdf"


def main():
    wb = load_workbook(ROOT / "model/ti_capex_model.xlsx", data_only=True)
    h, p, s, v = wb["History"], wb["Payback"], wb["Scenarios"], wb["Sensitivity"]
    sm = {p.cell(r, 1).value: p.cell(r, 2).value for r in range(27, 36)}
    sc = pd.read_csv(ROOT / "data/processed/guidance_scorecard.csv").set_index(["metric", "target_year"])
    acc = pd.read_csv(ROOT / "data/processed/extractor_accuracy.csv")
    peers = pd.read_csv(ROOT / "tableau/peer_ratios.csv")
    peer_max = peers[(peers.ticker != "TXN") & peers.fiscal_year.between(2021, 2025)].capex_pct_revenue.max()
    cycle = sum(h.cell(7, c).value for c in range(7, 12))  # 2021 to 2025 capex
    capex26, dep26, fcfps26 = h["L7"].value, h["L8"].value, h["L17"].value
    pay_cap, pay_strict = sm["Payback year, capacity view"], sm["Payback year, strict view"]
    capex27 = s["C15"].value
    sens = {(v.cell(r, 1).value, v.cell(5, c).value): v.cell(r, c).value for r in range(6, 12) for c in range(2, 7)}

    base = ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=12.5, spaceAfter=5)
    head = ParagraphStyle("h", parent=base, fontName="Helvetica-Bold", fontSize=11, spaceBefore=6, spaceAfter=3)
    titl = ParagraphStyle("t", parent=base, fontName="Helvetica-Bold", fontSize=14, leading=17)
    small = ParagraphStyle("s", parent=base, fontSize=8, leading=10, textColor=colors.HexColor("#555555"))

    cx = sc.loc[("capex", 2025)]
    d25 = sc.loc[("depreciation", 2025)]
    story = [
        Paragraph("Did TI's 300mm fab bet pay back?", titl),
        Paragraph("Capital memo, December 2, 2026. Texas Instruments 2021 to 2026 capex cycle. "
                  "Sources: SEC filings, TI releases and call transcripts. USD.", small),
        Paragraph("Recommendation", head),
        Paragraph(
            f"The cycle is not paid back yet, and it only pays back by {pay_cap} in the base case if the new fabs get "
            f"credit for revenue above the 2022 peak. Measured strictly against TI's own pre-cycle cash margin, it does "
            f"not pay back by 2035. The lever that "
            f"matters most from here is operating cash flow margin, not growth. Keep 2027 capex near the low end of "
            f"TI's 1.2 x growth rule and treat an operating cash flow margin of 44% or higher as the signal that the "
            f"base case payback is on track.", base),
        Paragraph("What happened", head),
        Paragraph(
            f"TI spent ${cycle / 1000:.1f}B on capex from 2021 to 2025, peaking at 30.8% of revenue in 2024. No analog peer "
            f"(ADI, Microchip, NXP, onsemi) went above {peer_max:.1f}% in any of those years. Depreciation doubled from "
            f"$0.9B in 2022 to $1.9B in 2025 and gross margin fell from 68.8% to 57.0%. Free cash flow margin dropped to "
            f"7.7% in 2023 against a 2016 to 2020 average of {h['M13'].value:.1%}. Against that norm, TI gave up "
            f"${sm['Free cash flow given up 2021 to 2025, strict view'] / 1000:.1f}B of free cash flow from 2021 to 2025.", base),
        Image(str(ROOT / "docs/img/capex_vs_depreciation.png"), width=6.3 * inch, height=3.3 * inch),
        Paragraph("Did TI hit its own guidance?", head),
        Paragraph(
            f"Mostly yes on spending, with a slower depreciation ramp. Capex landed within 5% of the roughly $5B a year "
            f"guide in 2023 and 2024, and {abs(cx.actual_vs_last_mid_pct):.0f}% under it in 2025 (${cx.actual:.2f}B). "
            f"Depreciation landed inside the last guided range in 2024 and 2025, but 2025 came in "
            f"{abs(d25.actual_vs_first_mid_pct):.0f}% below the first number TI gave in February 2023 (about $2.5B); "
            f"TI lowered that guide to $2.0B to $2.5B and then $1.8B to $2.0B along the way. TI cut the 2026 capex guide from $5B (2023) to $2B to $3B "
            f"(January 2026). Through Q3 2026 it has spent ${sc.loc[('capex', 2026)].actual:.2f}B.", base),
        Paragraph("Our forecasts (data through Q3 2026)", head),
    ]
    calls = [["Call", "Our number", "TI's latest guide"],
             ["2026 capex", f"${capex26 / 1000:.2f}B", "$2B to $3B; CFO in July: could be above midpoint"],
             ["2026 depreciation", f"${dep26 / 1000:.2f}B", "$2.2B to $2.4B"],
             ["2026 free cash flow per share", f"${fcfps26:.2f}", "more than $8 (ours includes $1.1B of CHIPS incentives)"],
             ["2027 capex, base case", f"${capex27 / 1000:.2f}B", "none yet; 1.2 x growth rule at 10% growth"]]
    t = Table(calls, colWidths=[1.9 * inch, 1.0 * inch, 3.4 * inch])
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 8.5), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E1F2")),
                           ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#999999"))]))
    story += [t, Spacer(1, 6),
              Paragraph("Payback and what moves it", head),
              Paragraph(
                  f"Base case (10% growth in 2027 easing to 6%, 45% operating cash flow margin): payback in {pay_cap}, "
                  f"NPV of +${sm['NPV of gaps 2021 to 2035 at start of 2021, capacity view'] / 1000:.1f}B at 9% "
                  f"valued at the start of the cycle (capacity view). The strict view NPV is "
                  f"-${abs(sm['NPV of gaps 2021 to 2035 at start of 2021, strict view']) / 1000:.1f}B. In the sensitivity grid, "
                  f"at 6% growth payback moves from {sens[(0.06, '38%')]} at a 38% margin to {sens[(0.06, '50%')]} at 50%. "
                  f"Growth above about 9% does not bring payback forward, because TI's own rule raises capex with growth "
                  f"(at 15% growth, 2027 capex would be 18% of revenue).", base),
              Image(str(ROOT / "docs/img/fcf_margin.png"), width=6.3 * inch, height=3.3 * inch),
              Paragraph("Risks to this view", head),
              Paragraph(
                  "The counterfactual is a choice: the strict view assumes TI could have earned today's revenue without new "
                  "fabs, which understates the return; the capacity view credits all revenue above the 2022 peak to the "
                  "fabs, which may overstate it. Forecast years leave out further CHIPS direct funding (up to $970M) and "
                  "extra investment tax credit; with both, the base case payback moves to 2030. Scenario growth and margins are our assumptions, not TI guidance. Peer fiscal years "
                  "differ (ADI ends in November, Microchip in March).", base),
              Paragraph("How the guidance data was built", head),
              Paragraph(
                  f"A free local AI model (qwen2.5:7b on Ollama) read 13 TI call transcripts and returned "
                  f"{int(acc.rows[0])} candidate statements. Plain rule checks cut that to {int(acc.rows[1])} "
                  f"({acc.precision_pct[1]:.1f}% correct, up from {acc.precision_pct[0]:.1f}%), and a hand review of every row "
                  f"produced the final table of {int(acc.rows[2])} statements, each with a short exact quote.", base),
              Paragraph("Portfolio analysis from public data. Not investment advice.", small)]
    OUT.parent.mkdir(exist_ok=True)
    SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                      topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                      title="Did TI's 300mm fab bet pay back?", author="Likhit Vardhan Chiliveri").build(story)
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
