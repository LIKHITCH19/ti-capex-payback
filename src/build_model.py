"""Build the Excel capital model: model/ti_capex_model.xlsx

    python3 src/build_model.py

Every number on the History, Guidance and Peers tabs comes from data/processed (SEC filings and
TI's own releases). Assumptions sit on the Inputs tab in blue. Every calculated cell is an Excel
formula, so changing an input recalculates the model. The Sensitivity tab is the one exception:
Excel cannot run a full payback model per grid cell without data tables, so that grid is computed
here with the same logic (function `engine`) and tests/test_model.py checks the engine against the
live workbook.
"""
import pathlib
import sqlite3

import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "model/ti_capex_model.xlsx"
P = ROOT / "data/processed"

BLUE, GREEN, BLACK = "0000FF", "008000", "000000"
F = "Arial"
HDR = PatternFill("solid", fgColor="1F3864")
KEY = PatternFill("solid", fgColor="FFFF00")
SUB = PatternFill("solid", fgColor="D9E1F2")
MONEY = '$#,##0;($#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
PS = '$0.00;($0.00);"-"'
THIN = Border(bottom=Side(style="thin", color="999999"))

HIST_YEARS = list(range(2016, 2026))
FC_YEARS = list(range(2021, 2036))
CHIPS = {2025: 335}  # FY2025 CHIPS Act incentive proceeds: direct funding plus ITC payments (2026 on the History tab)
SCEN = {  # revenue growth 2027, 2028, 2029, 2030 and later; operating cash flow margin; CHIPS 2027 on/off
    "Bear": ([0.00, 0.02, 0.03, 0.03], 0.40, 0),
    "Base": ([0.10, 0.08, 0.06, 0.06], 0.45, 0),
    "Bull": ([0.15, 0.12, 0.10, 0.08], 0.48, 1),
}
Q4 = {"revenue": 6050, "ocf_margin": 0.477, "capex": 550, "depreciation": 560}
INPUTS = {"rate": 0.09, "shares": 921, "chips_left": 970, "rule": 1.2, "itc_rate": 0.35, "us_share": 0.70, "itc_on": 0}


def font(c, color=BLACK, bold=False, size=10, italic=False):
    c.font = Font(name=F, color=color, bold=bold, size=size, italic=italic)


def header(ws, row, labels, start=1):
    for i, t in enumerate(labels):
        c = ws.cell(row, start + i, t)
        c.fill = HDR
        c.font = Font(name=F, color="FFFFFF", bold=True, size=10)
        c.alignment = Alignment(horizontal="center", wrap_text=True)


def title(ws, text, sub):
    ws["A1"] = text
    font(ws["A1"], bold=True, size=14)
    ws["A2"] = sub
    font(ws["A2"], italic=True, size=9, color="555555")


def load():
    con = sqlite3.connect(ROOT / "data/ti_capex.db")
    a = pd.read_sql("SELECT * FROM v_annual WHERE ticker='TXN'", con).set_index("fiscal_year")
    q = pd.read_sql("SELECT * FROM v_ti_quarterly WHERE period_end >= '2026-01-01' ORDER BY period_end", con)
    peers = pd.read_sql("SELECT * FROM v_peer_ratios WHERE fiscal_year >= 2019 ORDER BY ticker, fiscal_year", con)
    sc = pd.read_csv(P / "guidance_scorecard.csv")
    acc = pd.read_csv(P / "extractor_accuracy.csv")
    return a, q, peers, sc, acc


def engine(a, q, growth, margin, chips27, cap_view=True, horizon=2035, q4=Q4, inp=INPUTS):
    """Same logic as the Payback tab. Returns (payback year or None, NPV in $mm, FCF by year)."""
    hist = a.loc[2016:2020]
    fcf_m = ((hist.operating_cash_flow - hist.capex) / hist.revenue).mean()
    floor = (hist.capex / hist.revenue).mean()
    cap = a.loc[2022, "revenue"]
    rev, fcf = {}, {}
    for y in range(2021, 2026):
        rev[y] = a.loc[y, "revenue"]
        fcf[y] = a.loc[y, "operating_cash_flow"] - a.loc[y, "capex"] + CHIPS.get(y, 0)
    rev[2026] = q.revenue.sum() + q4["revenue"]
    fcf[2026] = (q.operating_cash_flow.sum() + q4["revenue"] * q4["ocf_margin"]
                 - q.capex.sum() - q4["capex"] + 1104)
    g = list(growth) + [growth[-1]] * (horizon - 2030)
    for i, y in enumerate(range(2027, horizon + 1)):
        rev[y] = rev[y - 1] * (1 + g[i])
        capex = rev[y] * max(inp["rule"] * g[i], floor)
        itc = inp["itc_on"] * inp["itc_rate"] * inp["us_share"] * capex
        fcf[y] = rev[y] * margin - capex + (inp["chips_left"] * chips27 if y == 2027 else 0) + itc
    gaps, cum, pay = [], 0.0, None
    for y in range(2021, horizon + 1):
        base_rev = min(rev[y], cap) if cap_view else rev[y]
        gap = fcf[y] - fcf_m * base_rev
        prev, cum = cum, cum + gap
        gaps.append(gap)
        if y > 2025 and cum >= 0 and prev < 0 and pay is None:
            pay = y
    npv = sum(v / (1 + inp["rate"]) ** (i + 1) for i, v in enumerate(gaps))
    return pay, npv, fcf


def build():
    a, q, peers, sc, acc = load()
    wb = Workbook()

    # ---------------- README ----------------
    ws = wb.active
    ws.title = "README"
    title(ws, "Texas Instruments 300mm capex cycle: capital model",
          "Built from SEC filings and TI's own releases. Values in USD millions unless stated.")
    lines = [
        ("Question", "Did TI's 2021 to 2026 capex cycle for its 300mm fabs pay back, and what do 2027 to 2030 look like?"),
        ("Tabs", "Inputs (assumptions), History (SEC actuals), Guidance_vs_Actual, Payback (main model), "
                 "Scenarios, Sensitivity, Peers, AI_Extractor."),
        ("Colors", "Blue text = hardcoded input or source number. Black = formula. Green = link to another tab. "
                   "Yellow fill = key assumption to test."),
        ("Payback method", "Investment = free cash flow TI gave up versus its own 2016 to 2020 free cash flow margin "
                           "(the pre-cycle norm). Return = free cash flow above that norm afterwards."),
        ("Two views", "Strict view: the norm is applied to all revenue, so the new fabs get no credit for growth. "
                      "Capacity view: revenue above the 2022 peak counts as enabled by the new capacity."),
        ("Free cash flow", "TI definition: cash flow from operations minus capex plus CHIPS Act incentive proceeds (direct funding and investment tax credit payments)."),
        ("Sources", "SEC XBRL company facts API (data.sec.gov), TI earnings releases and 10-Q filings, TI call "
                    "transcripts. Full list in data/reference/ti_published_figures.csv."),
        ("Not advice", "Portfolio analysis from public data. Not investment advice."),
    ]
    for i, (k, v) in enumerate(lines, start=4):
        ws.cell(i, 1, k)
        font(ws.cell(i, 1), bold=True)
        ws.cell(i, 2, v)
        font(ws.cell(i, 2))
        ws.cell(i, 2).alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 110

    # ---------------- Inputs ----------------
    wi = wb.create_sheet("Inputs")
    title(wi, "Inputs and scenarios", "Blue cells can be changed. Yellow cells are the key assumptions.")
    header(wi, 3, ["Input", "Value", "Note or source"])
    rows = [
        ("Discount rate", INPUTS["rate"], PCT, "Assumption for NPV, close to a typical cost of capital for a large chipmaker.", True),
        ("Diluted shares (mm)", INPUTS["shares"], "#,##0", "TI Q3 2026 earnings release: 921 million diluted shares.", False),
        ("Q4 2026 revenue", Q4["revenue"], MONEY, "Midpoint of TI's Q4 2026 outlook of $5,800 to $6,300 (Q3 2026 release).", False),
        ("Q4 2026 operating cash flow margin", Q4["ocf_margin"], PCT, "Trailing 12 months to Sep 2026: $9,896 / $20,766 (TI 10-Q).", False),
        ("Q4 2026 capex (our call)", Q4["capex"], MONEY, "Our forecast, made Dec 2 2026 with data through Q3 2026. Q3 2026 was $463.", True),
        ("Q4 2026 depreciation (our call)", Q4["depreciation"], MONEY, "Our forecast. Q3 2026 was $555.", True),
        ("CHIPS direct funding still to come (up to)", INPUTS["chips_left"], MONEY, "Award of up to $1,600 less $630 received ($75 in Q3 2025, $555 in Q1 2026), per TI's Feb 2026 call. Timing depends on milestones.", False),
        ("Capex rule (x long-term growth)", INPUTS["rule"], "0.0x", "TI CFO: capex as % of revenue = 1.2 x long-term growth rate (Feb 2026 capital management call).", False),
        ("Scenario (1 Bear, 2 Base, 3 Bull)", 2, "0", "Drives the Payback tab.", True),
    ]
    for i, (lab, val, fmt, note, key) in enumerate(rows, start=4):
        wi.cell(i, 1, lab)
        c = wi.cell(i, 2, val)
        c.number_format = fmt
        font(c, BLUE)
        if key:
            c.fill = KEY
        wi.cell(i, 3, note)
        for col in (1, 3):
            font(wi.cell(i, col))
    # rows: 4 rate, 5 shares, 6 q4 rev, 7 q4 margin, 8 q4 capex, 9 q4 dep, 10 chips left, 11 rule, 12 scenario,
    # 13 norm, 14 capex floor, 15 capacity cap, 16 ITC rate, 17 qualifying share, 18 ITC on; scenarios from row 21
    wi["A13"], wi["B13"] = "Pre-cycle free cash flow margin", "=History!M13"
    wi["C13"] = "Average 2016 to 2020 (History tab)."
    wi["A14"], wi["B14"] = "Capex floor (% of revenue)", "=History!M14"
    wi["C14"] = "Average 2016 to 2020 capex intensity, used when growth is slow."
    wi["A15"], wi["B15"] = "Capacity cap (2022 revenue)", "=History!H4"
    wi["C15"] = "Capacity view: revenue above this level is credited to the new fabs."
    itc_rows = [(16, "Investment tax credit rate", INPUTS["itc_rate"], PCT, "TI CFO: the ITC is 35% of qualifying U.S. manufacturing capex (Q1 2026 call)."),
                (17, "Share of capex that qualifies (U.S. front end)", INPUTS["us_share"], PCT, "Assumption. TI says more capex is going to assembly and test outside the U.S., which does not qualify."),
                (18, "Add ITC upside to forecast years (1/0)", INPUTS["itc_on"], "0", "Off by default: the forecast cash flow margin may already include part of the ITC. Turn on to see the upside.")]
    for r, lab_, val, fmt, note in itc_rows:
        wi.cell(r, 1, lab_)
        c = wi.cell(r, 2, val)
        c.number_format = fmt
        font(c, BLUE)
        c.fill = KEY
        wi.cell(r, 3, note)
        font(wi.cell(r, 1))
        font(wi.cell(r, 3))
    for r, fmt in ((13, PCT), (14, PCT), (15, MONEY)):
        wi.cell(r, 2).number_format = fmt
        font(wi.cell(r, 2), GREEN)
        font(wi.cell(r, 1))
        font(wi.cell(r, 3))

    header(wi, 21, ["Scenario driver", "Bear", "Base", "Bull", "Selected"])
    drivers = ["Revenue growth 2027", "Revenue growth 2028", "Revenue growth 2029",
               "Revenue growth 2030 and later", "Operating cash flow margin", "Remaining CHIPS direct funding arrives in 2027 (1/0)"]
    for j, name in enumerate(drivers):
        r = 22 + j
        wi.cell(r, 1, name)
        font(wi.cell(r, 1))
        for k, s in enumerate(SCEN):
            g, m, ch = SCEN[s]
            v = g[j] if j < 4 else (m if j == 4 else ch)
            c = wi.cell(r, 2 + k, v)
            c.number_format = PCT if j < 5 else "0"
            font(c, BLUE)
            c.fill = KEY if j in (0, 4) else PatternFill()
        c = wi.cell(r, 5, f"=INDEX(B{r}:D{r},1,$B$12)")
        c.number_format = PCT if j < 5 else "0"
        font(c, bold=True)
    wi["A29"] = ("Scenario values are assumptions. TTM operating cash flow margin was 47.7% at Sep 2026; "
                 "the 2016 to 2020 average was lower. Growth assumptions are ours, not TI guidance.")
    font(wi["A29"], italic=True, size=9, color="555555")
    wi.column_dimensions["A"].width = 36
    wi.column_dimensions["B"].width = 12
    for col in "CDE":
        wi.column_dimensions[col].width = 12
    wi.column_dimensions["C"].width = 90

    # ---------------- History ----------------
    wh = wb.create_sheet("History")
    title(wh, "TI history from SEC filings (USD millions)",
          "Source: SEC XBRL company facts, TI 10-K filings. 2026E = Q1 to Q3 actual (10-Q) plus Q4 inputs.")
    header(wh, 3, ["Metric"] + [str(y) for y in HIST_YEARS] + ["2026E", "2016-20 avg"])
    metrics = [("Revenue", "revenue"), ("Gross profit", "gross_profit"), ("Cash flow from operations", "operating_cash_flow"),
               ("Capex", "capex"), ("Depreciation", "depreciation"), ("CHIPS Act incentive proceeds", None),
               ("Diluted shares (mm)", "diluted_shares")]
    for i, (lab, key) in enumerate(metrics):
        r = 4 + i
        wh.cell(r, 1, lab)
        font(wh.cell(r, 1))
        for j, y in enumerate(HIST_YEARS):
            v = CHIPS.get(y, 0) if key is None else round(float(a.loc[y, key]), 1)
            c = wh.cell(r, 2 + j, v)
            c.number_format = "#,##0" if key == "diluted_shares" else MONEY
            font(c, BLUE)
    # 2026E column L from the quarterly block
    qr = 20
    header(wh, qr - 1, ["2026 quarters (10-Q)", "Revenue", "Gross profit", "Cash flow from operations", "Capex", "Depreciation", "CHIPS incentives"])
    chips_q = [555, 549, 0]
    for i, (_, r) in enumerate(q.iterrows()):
        rr = qr + i
        wh.cell(rr, 1, f"Q{i + 1} 2026 (ended {r.period_end})")
        font(wh.cell(rr, 1))
        for j, v in enumerate([r.revenue, r.gross_profit, r.operating_cash_flow, r.capex, r.depreciation, chips_q[i]]):
            c = wh.cell(rr, 2 + j, round(float(v), 1))
            c.number_format = MONEY
            font(c, BLUE)
    last = qr + len(q) - 1
    wh.cell(last + 1, 1, "Q4 2026 (inputs)")
    font(wh.cell(last + 1, 1), italic=True)
    q4 = {2: "=Inputs!B6", 4: "=Inputs!B6*Inputs!B7", 5: "=Inputs!B8", 6: "=Inputs!B9", 7: 0}
    for col, f in q4.items():
        c = wh.cell(last + 1, col, f)
        c.number_format = MONEY
        font(c, GREEN if isinstance(f, str) else BLUE)
    wh.cell(last + 2, 1, "Q4 gross profit is not forecast; 2026E gross margin uses Q1 to Q3.")
    font(wh.cell(last + 2, 1), italic=True, size=9, color="555555")
    tot = last + 1
    colmap = {4: "B", 5: "C", 6: "D", 7: "E", 8: "F", 9: "G"}  # history row -> quarterly column
    for r, col in colmap.items():
        c = wh.cell(r, 12, f"=SUM({col}{qr}:{col}{tot})")
        c.number_format = MONEY
    wh["L5"] = f"=SUM(C{qr}:C{last})/SUM(B{qr}:B{last})*L4"
    wh["L5"].number_format = MONEY
    wh["L5"].comment = Comment("Q1 to Q3 gross margin applied to full-year revenue.", "model")
    wh["L10"] = "=Inputs!B5"
    font(wh["L10"], GREEN)
    wh["L10"].number_format = "#,##0"
    # derived rows
    derived = [(12, "Free cash flow (TI definition)", "={c}6-{c}7+{c}9", MONEY),
               (13, "Free cash flow margin", "={c}12/{c}4", PCT),
               (14, "Capex % of revenue", "={c}7/{c}4", PCT),
               (15, "Depreciation % of revenue", "={c}8/{c}4", PCT),
               (16, "Gross margin", "={c}5/{c}4", PCT),
               (17, "Free cash flow per share", "={c}12/{c}10", PS)]
    for r, lab, f, fmt in derived:
        wh.cell(r, 1, lab)
        font(wh.cell(r, 1), bold=True)
        for col in range(2, 13):
            c = wh.cell(r, col, f.format(c=L(col)))
            c.number_format = fmt
            font(c)
        if r in (13, 14):
            c = wh.cell(r, 13, f"=AVERAGE(B{r}:F{r})")
            c.number_format = PCT
            font(c, bold=True)
            c.fill = KEY
    wh.column_dimensions["A"].width = 32
    for col in range(2, 14):
        wh.column_dimensions[L(col)].width = 11

    # ---------------- Guidance vs actual ----------------
    wg = wb.create_sheet("Guidance_vs_Actual")
    title(wg, "What TI guided versus what happened (USD billions; free cash flow per share in USD)",
          "Guidance extracted from TI call transcripts (AI extractor + rule checks + hand review). Actuals from SEC filings.")
    header(wg, 3, ["Metric", "Year", "First guide (date)", "First low", "First high", "Last guide (date)",
                   "Last low", "Last high", "Times guided", "Actual", "Status", "vs first midpoint", "vs last midpoint", "Hit?"])
    for i, r in sc.reset_index(drop=True).iterrows():
        rr = 4 + i
        vals = [r.metric, str(r.target_year), r.first_guide_date, r.first_low, r.first_high, r.last_guide_date,
                r.last_low, r.last_high, int(r.times_guided), r.actual, r.actual_status]
        for j, v in enumerate(vals):
            c = wg.cell(rr, 1 + j, v)
            font(c, BLUE if j in (3, 4, 6, 7, 9) else BLACK)
            if j in (3, 4, 6, 7, 9):
                c.number_format = "0.00"
        full = f'K{rr}="full year"'
        wg.cell(rr, 12, f'=IF({full},J{rr}/AVERAGE(D{rr}:E{rr})-1,"open")').number_format = PCT
        wg.cell(rr, 13, f'=IF({full},J{rr}/AVERAGE(G{rr}:H{rr})-1,"open")').number_format = PCT
        wg.cell(rr, 14, f'=IF({full},IF(G{rr}=H{rr},IF(ABS(M{rr})<=0.05,"Yes","No"),'
                        f'IF(AND(J{rr}>=G{rr},J{rr}<=H{rr}),"Yes","No")),"open")')
        for col in (12, 13, 14):
            font(wg.cell(rr, col))
    n = 4 + len(sc)
    wg.cell(n + 1, 1, "Hit = actual inside the last range, or within 5% of a single-number guide. "
                      "2026 is not graded: the analysis uses data through Q3 2026.")
    font(wg.cell(n + 1, 1), italic=True, size=9, color="555555")
    widths = [14, 7, 14, 9, 9, 14, 9, 9, 9, 9, 18, 12, 12, 7]
    for j, w in enumerate(widths):
        wg.column_dimensions[L(1 + j)].width = w

    # ---------------- Payback ----------------
    wp = wb.create_sheet("Payback")
    title(wp, "Payback of the 2021 to 2026 capex cycle (USD millions)",
          "Selected scenario from Inputs!B12. Investment and return measured against TI's own pre-cycle free cash flow margin.")
    header(wp, 4, ["Line"] + [str(y) for y in FC_YEARS])
    hist_col = {y: L(2 + HIST_YEARS.index(y)) for y in range(2021, 2026)}
    lab = {6: "Revenue", 7: "Revenue growth", 8: "Cash flow from operations", 9: "Capex", 10: "CHIPS incentive proceeds",
           11: "Free cash flow", 12: "Free cash flow per share", 14: "Strict view: norm free cash flow",
           15: "Strict view: gap versus norm", 16: "Strict view: cumulative", 17: "Strict view: payback flag",
           19: "Capacity view: revenue the old fabs could serve", 20: "Capacity view: norm free cash flow",
           21: "Capacity view: gap versus norm", 22: "Capacity view: cumulative", 23: "Capacity view: payback flag"}
    for r, t in lab.items():
        wp.cell(r, 1, t)
        font(wp.cell(r, 1), bold=r in (11, 16, 22))
    growth_ref = {2027: "Inputs!$E$22", 2028: "Inputs!$E$23", 2029: "Inputs!$E$24"}
    for j, y in enumerate(FC_YEARS):
        col = L(2 + j)
        prev = L(1 + j)
        if y <= 2025:
            h = hist_col[y]
            f = {6: f"=History!{h}4", 8: f"=History!{h}6", 9: f"=History!{h}7", 10: f"=History!{h}9"}
            for r, v in f.items():
                font(wp.cell(r, 2 + j, v), GREEN)
        elif y == 2026:
            for r, hr in ((6, 4), (8, 6), (9, 7), (10, 9)):
                font(wp.cell(r, 2 + j, f"=History!L{hr}"), GREEN)
        else:
            g = growth_ref.get(y, "Inputs!$E$25")
            wp.cell(7, 2 + j, f"={g}")
            wp.cell(6, 2 + j, f"={prev}6*(1+{col}7)")
            wp.cell(8, 2 + j, f"={col}6*Inputs!$E$26")
            wp.cell(9, 2 + j, f"={col}6*MAX(Inputs!$B$11*{col}7,Inputs!$B$14)")
            chips = "Inputs!$B$10*Inputs!$E$27+" if y == 2027 else ""
            wp.cell(10, 2 + j, f"={chips}Inputs!$B$18*Inputs!$B$16*Inputs!$B$17*{col}9")
        if y > 2021 and y <= 2026:
            wp.cell(7, 2 + j, f"={col}6/{prev}6-1")
        wp.cell(11, 2 + j, f"={col}8-{col}9+{col}10")
        wp.cell(12, 2 + j, f"={col}11/Inputs!$B$5" if y >= 2026 else f"={col}11/History!{hist_col[y]}10")
        wp.cell(14, 2 + j, f"={col}6*Inputs!$B$13")
        wp.cell(15, 2 + j, f"={col}11-{col}14")
        wp.cell(16, 2 + j, f"={col}15" if y == 2021 else f"={prev}16+{col}15")
        wp.cell(17, 2 + j, f'=IF(AND({y}>2025,{col}16>=0,{prev}16<0),{y},"")' if y > 2021 else '=""')
        wp.cell(19, 2 + j, f"=MIN({col}6,Inputs!$B$15)")
        wp.cell(20, 2 + j, f"={col}19*Inputs!$B$13")
        wp.cell(21, 2 + j, f"={col}11-{col}20")
        wp.cell(22, 2 + j, f"={col}21" if y == 2021 else f"={prev}22+{col}21")
        wp.cell(23, 2 + j, f'=IF(AND({y}>2025,{col}22>=0,{prev}22<0),{y},"")' if y > 2021 else '=""')
        for r in range(6, 24):
            c = wp.cell(r, 2 + j)
            c.number_format = PCT if r == 7 else (PS if r == 12 else ("0" if r in (17, 23) else MONEY))
            if c.font.color is None or c.font.color.rgb != "00" + GREEN:
                if not (c.font and c.font.color and c.font.color.rgb == "00008000"):
                    font(c)
    end = L(1 + len(FC_YEARS))
    wp["A26"] = "Summary"
    font(wp["A26"], bold=True, size=12)
    summary = [
        ("Free cash flow given up 2021 to 2025, strict view", "=-SUMIF(B15:F15,\"<0\")", MONEY),
        ("Payback year, strict view", f'=IF(COUNT(B17:{end}17)=0,"Not by 2035",MIN(B17:{end}17))', "0"),
        ("NPV of gaps 2021 to 2035 at start of 2021, strict view", f"=NPV(Inputs!$B$4,B15:{end}15)", MONEY),
        ("Free cash flow given up 2021 to 2025, capacity view", "=-SUMIF(B21:F21,\"<0\")", MONEY),
        ("Payback year, capacity view", f'=IF(COUNT(B23:{end}23)=0,"Not by 2035",MIN(B23:{end}23))', "0"),
        ("NPV of gaps 2021 to 2035 at start of 2021, capacity view", f"=NPV(Inputs!$B$4,B21:{end}21)", MONEY),
        ("2026E free cash flow per share", "=G12", PS),
        ("2027 free cash flow per share", "=H12", PS),
        ("2027 capex", "=H9", MONEY),
    ]
    for i, (t, f, fmt) in enumerate(summary):
        r = 27 + i
        wp.cell(r, 1, t)
        font(wp.cell(r, 1))
        c = wp.cell(r, 2, f)
        c.number_format = fmt
        font(c, bold=True)
        c.fill = SUB
    wp["A37"] = ("Strict view gives the fabs no credit for revenue growth, so it is a floor. The capacity view credits "
                 "revenue above the 2022 peak to the new fabs. Forecast years add investment tax credit upside only if "
                 "Inputs!B18 is 1, and remaining CHIPS direct funding only if the scenario says so.")
    font(wp["A37"], italic=True, size=9, color="555555")
    wp.column_dimensions["A"].width = 52
    for j in range(len(FC_YEARS)):
        wp.column_dimensions[L(2 + j)].width = 10
    wp.freeze_panes = "B5"

    # ---------------- Scenarios ----------------
    wsn = wb.create_sheet("Scenarios")
    title(wsn, "2027 to 2030 by scenario (USD millions)",
          "Each block uses its own scenario column on Inputs, so all three show at once.")
    yrs = [2026, 2027, 2028, 2029, 2030]
    for k, s in enumerate(SCEN):
        base = 4 + k * 9
        sc_col = "BCD"[k]
        header(wsn, base, [s] + [("2026E" if y == 2026 else str(y)) for y in yrs])
        labs = ["Revenue", "Capex", "Cash flow from operations", "CHIPS funding", "Free cash flow", "Free cash flow per share", "Capex % of revenue"]
        for i, t in enumerate(labs):
            wsn.cell(base + 1 + i, 1, t)
            font(wsn.cell(base + 1 + i, 1))
        for j, y in enumerate(yrs):
            col = L(2 + j)
            prev = L(1 + j)
            r = base + 1
            if y == 2026:
                fs = ["=History!L4", "=History!L7", "=History!L6", "=History!L9"]
                for i, f in enumerate(fs):
                    font(wsn.cell(r + i, 2 + j, f), GREEN)
            else:
                g = f"Inputs!${sc_col}${21 + min(y - 2026, 4)}"
                wsn.cell(r, 2 + j, f"={prev}{r}*(1+{g})")
                wsn.cell(r + 1, 2 + j, f"={col}{r}*MAX(Inputs!$B$11*{g},Inputs!$B$14)")
                wsn.cell(r + 2, 2 + j, f"={col}{r}*Inputs!${sc_col}$26")
                chips = f"Inputs!$B$10*Inputs!${sc_col}$27+" if y == 2027 else ""
                wsn.cell(r + 3, 2 + j, f"={chips}Inputs!$B$18*Inputs!$B$16*Inputs!$B$17*{col}{r + 1}")
            wsn.cell(r + 4, 2 + j, f"={col}{r + 2}-{col}{r + 1}+{col}{r + 3}")
            wsn.cell(r + 5, 2 + j, f"={col}{r + 4}/Inputs!$B$5")
            wsn.cell(r + 6, 2 + j, f"={col}{r + 1}/{col}{r}")
            for i in range(7):
                c = wsn.cell(r + i, 2 + j)
                c.number_format = PS if i == 5 else (PCT if i == 6 else MONEY)
                if not (c.font and c.font.color and c.font.color.rgb == "00008000"):
                    font(c)
    wsn["A31"] = "Our forecasts (made Dec 2 2026, data through Q3 2026)"
    font(wsn["A31"], bold=True, size=12)
    header(wsn, 32, ["Forecast", "Our number", "TI's latest guide"])
    calls = [("2026 capex ($mm)", "=History!L7", "$2,000 to $3,000; CFO in Jul 2026: could be above the midpoint"),
             ("2026 depreciation ($mm)", "=History!L8", "$2,200 to $2,400 (Jan 2026)"),
             ("2026 free cash flow per share", "=History!L17", "more than $8 (Feb 2026)"),
             ("2027 capex, Base ($mm)", "=C15", "No 2027 number yet; rule of thumb 1.2 x growth")]
    for i, (t, f, gd) in enumerate(calls):
        r = 33 + i
        wsn.cell(r, 1, t)
        c = wsn.cell(r, 2, f)
        c.number_format = PS if "per share" in t else MONEY
        font(c, GREEN)
        wsn.cell(r, 3, gd)
        for col in (1, 3):
            font(wsn.cell(r, col))
    wsn.column_dimensions["A"].width = 30
    wsn.column_dimensions["C"].width = 14
    for col in "BDEF":
        wsn.column_dimensions[col].width = 12

    # ---------------- Sensitivity ----------------
    wsv = wb.create_sheet("Sensitivity")
    title(wsv, "Payback year and NPV, capacity view: growth versus cash flow margin",
          "Computed by src/build_model.py with the same logic as the Payback tab (checked by tests/test_model.py). "
          "Growth is flat across 2027 to 2035. No further CHIPS direct funding or investment tax credit upside.")
    growths = [0.00, 0.03, 0.06, 0.09, 0.12, 0.15]
    margins = [0.38, 0.41, 0.44, 0.47, 0.50]
    for block, (label, idx, fmt) in enumerate([("Payback year", 0, "0"), ("NPV ($mm, start of 2021)", 1, MONEY)]):
        top = 4 + block * 10
        wsv.cell(top, 1, label)
        font(wsv.cell(top, 1), bold=True)
        header(wsv, top + 1, ["Growth \\ OCF margin"] + [f"{m:.0%}" for m in margins])
        for i, g in enumerate(growths):
            r = top + 2 + i
            c = wsv.cell(r, 1, g)
            c.number_format = PCT
            font(c, bold=True)
            for j, m in enumerate(margins):
                res = engine(a, q, [g] * 4, m, 0)
                v = res[idx] if res[idx] is not None else "after 2035"
                c = wsv.cell(r, 2 + j, round(v) if isinstance(v, float) else v)
                c.number_format = fmt
                font(c, BLUE)
    top = 25
    wsv.cell(top, 1, "Base case with upside toggles (capacity view)")
    font(wsv.cell(top, 1), bold=True)
    header(wsv, top + 1, ["Case", "Payback year", "NPV ($mm)", "2027 FCF per share"])
    g, m, _ = SCEN["Base"]
    cases = [("Base as modeled", dict(INPUTS), 0),
             ("+ remaining CHIPS direct funding in 2027", dict(INPUTS), 1),
             ("+ investment tax credit on forecast capex", {**INPUTS, "itc_on": 1}, 0),
             ("+ both", {**INPUTS, "itc_on": 1}, 1)]
    for i, (lab_, inp, ch) in enumerate(cases):
        pay, npv, fcf = engine(a, q, g, m, ch, inp=inp)
        r = top + 2 + i
        wsv.cell(r, 1, lab_)
        font(wsv.cell(r, 1))
        for j, (v, fmt) in enumerate([(pay or "after 2035", "0"), (round(npv), MONEY), (round(fcf[2027] / inp["shares"], 2), PS)]):
            c = wsv.cell(r, 2 + j, v)
            c.number_format = fmt
            font(c, BLUE)
    wsv.column_dimensions["A"].width = 40
    for j in range(len(margins)):
        wsv.column_dimensions[L(2 + j)].width = 13

    # ---------------- Peers ----------------
    wpe = wb.create_sheet("Peers")
    title(wpe, "Analog peers: capital intensity and cash conversion (fiscal years, SEC filings)",
          "ADI's fiscal year ends early November, Microchip's in March. Free cash flow here excludes government incentives.")
    header(wpe, 3, ["Ticker", "Fiscal year", "Revenue ($mm)", "Capex ($mm)", "Depreciation ($mm)",
                    "Capex % revenue", "Depreciation % revenue", "Gross margin", "FCF margin before CHIPS"])
    for i, r in peers.reset_index(drop=True).iterrows():
        rr = 4 + i
        for j, v in enumerate([r.ticker, str(r.fiscal_year), r.revenue, r.capex, r.depreciation]):
            c = wpe.cell(rr, 1 + j, v if j < 2 else round(float(v), 1))
            font(c, BLUE if j >= 2 else BLACK)
            if j >= 2:
                c.number_format = MONEY
        for j, f in enumerate([f"=D{rr}/C{rr}", f"=E{rr}/C{rr}"]):
            c = wpe.cell(rr, 6 + j, f)
            c.number_format = PCT
            font(c)
        for j, v in enumerate([r.gross_margin_pct, r.fcf_margin_pct_before_chips]):
            c = wpe.cell(rr, 8 + j, v / 100)
            c.number_format = PCT
            font(c, BLUE)
    for j, w in enumerate([8, 10, 13, 12, 14, 12, 14, 12, 14]):
        wpe.column_dimensions[L(1 + j)].width = w
    wpe.freeze_panes = "A4"

    # ---------------- AI extractor ----------------
    wa = wb.create_sheet("AI_Extractor")
    title(wa, "How the guidance table was built",
          "Local model qwen2.5:7b through Ollama read 13 TI transcripts (2023 to Oct 2026); plain rule checks and a hand review followed.")
    header(wa, 3, ["Stage", "Rows", "Correct", "Precision"])
    for i, r in acc.iterrows():
        rr = 4 + i
        wa.cell(rr, 1, r.stage)
        for j, v in enumerate([int(r.rows), int(r.correct)]):
            font(wa.cell(rr, 2 + j, v), BLUE)
        c = wa.cell(rr, 4, f"=C{rr}/B{rr}")
        c.number_format = PCT
        for col in (1, 4):
            font(wa.cell(rr, col))
    v1 = pd.read_csv(P / "extractor_accuracy_v1.csv")
    wa["A9"] = "Version 1 (11 transcripts, first rule set), kept for comparison"
    font(wa["A9"], bold=True)
    header(wa, 10, ["Stage", "Rows", "Correct", "Precision"])
    for i, r in v1.iterrows():
        rr = 11 + i
        wa.cell(rr, 1, r.stage)
        for j, v in enumerate([int(r.rows), int(r.correct)]):
            font(wa.cell(rr, 2 + j, v), BLUE)
        c = wa.cell(rr, 4, f"=C{rr}/B{rr}")
        c.number_format = PCT
        for col in (1, 4):
            font(wa.cell(rr, col))
    wa["A15"] = ("Rule checks: quote is word for word in the transcript and spoken by TI management, metric and year named "
                "nearby, both numbers in the quote and in a sane range, target year not in the past, no duplicates. Rows the rules rejected but a human found "
                "correct were re-quoted by hand from the transcript and marked in data/processed/ti_guidance.csv.")
    font(wa["A15"], italic=True, size=9, color="555555")
    wa.column_dimensions["A"].width = 40

    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"saved {OUT}")
    for s in SCEN:
        g, m, ch = SCEN[s]
        print(s, "capacity view", engine(a, q, g, m, ch)[:2], "strict", engine(a, q, g, m, ch, cap_view=False)[:2])


if __name__ == "__main__":
    build()
