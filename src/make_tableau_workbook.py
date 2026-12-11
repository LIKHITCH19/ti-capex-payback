"""Write tableau/ti_capex_dashboard.twb: a Tableau Public workbook with four charts and one dashboard.

All four charts read one long table, tableau/dashboard_data.csv (built by make_dashboard_data.py),
and each worksheet filters it on the `chart` column. The XML follows the structure that
Tableau Public 2026.3 itself writes (format manifest, object graph, simple ids, window cards).

Usage: python3 src/make_tableau_workbook.py
Then double-click the .twb (Tableau Public reads the CSV from the folder set in DATA_DIR).
"""
import uuid
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / "tableau"
DATA_DIR = "/Users/likhitch/Documents/ti-capex-payback/tableau"  # absolute path Tableau opens
CSV = "dashboard_data.csv"
DS = "federated.ticapex0dashboard0data0001"
CONN = "textscan.ticapex0dashboard0data0001"
OBJ = "dashboard_data.csv_7C1D2E3F4A5B4C6D8E9F0A1B2C3D4E5F"
D = f"[{DS}]"
HYPER_DBNAME = "/tmp/tableau-temp/#TableauTemp_ticapex0dashboard0data.hyper"  # packaged: Data/Extracts/...

COLUMNS = [  # name, datatype, role, type, caption
    ("chart", "string", "dimension", "nominal", "Chart"),
    ("x", "string", "dimension", "nominal", "X"),
    ("series", "string", "dimension", "nominal", "Series"),
    ("value", "real", "measure", "quantitative", "Value"),
    ("low", "real", "measure", "quantitative", "Low"),
    ("high", "real", "measure", "quantitative", "High"),
]

SHEETS = [
    # title, chart filter value, mark, y-axis title
    ("Capex vs depreciation (USD billions)", "Capex vs depreciation", "Line", "USD billions"),
    ("Free cash flow margin (TI definition)", "FCF margin", "Bar", "% of revenue"),
    ("How the 2026 capex guide moved (USD billions)", "2026 capex guide", "GanttBar", "USD billions (low to high)"),
    ("Capex as % of revenue: TI vs analog peers", "Peer capex intensity", "Line", "% of revenue"),
]

# One colour per series value. TI is the strong colour; peers and reference series are muted.
COLORS = {
    "Capex": "#1f5f8b", "Depreciation": "#9aa5b1",
    "Pre-cycle": "#9aa5b1", "Build cycle": "#1f5f8b", "Estimate": "#7fa7c9",
    "TXN": "#c8102e", "ADI": "#7fa7c9", "MCHP": "#8cc09d", "NXPI": "#c9b37f", "ON": "#b39ccf",
}

DASH = "TI capex payback"


def sid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def relation(indent):
    cols = "\n".join(
        f"{indent}    <column datatype='{t}' name='{n}' ordinal='{i}' />"
        for i, (n, t, *_r) in enumerate(COLUMNS)
    )
    return (
        f"{indent}<relation connection='{CONN}' name='{CSV}' table='[dashboard_data#csv]' type='table'>\n"
        f"{indent}  <columns character-set='UTF-8' header='yes' locale='en_US' separator=','>\n"
        f"{cols}\n{indent}  </columns>\n{indent}</relation>"
    )


def metadata():
    recs = ["""          <metadata-record class='capability'>
            <remote-name />
            <remote-type>0</remote-type>
            <parent-name>[dashboard_data.csv]</parent-name>
            <remote-alias />
            <aggregation>Count</aggregation>
            <contains-null>true</contains-null>
            <attributes>
              <attribute datatype='string' name='character-set'>&quot;UTF-8&quot;</attribute>
              <attribute datatype='string' name='collation'>&quot;en_US&quot;</attribute>
              <attribute datatype='string' name='field-delimiter'>&quot;,&quot;</attribute>
              <attribute datatype='string' name='header-row'>&quot;true&quot;</attribute>
              <attribute datatype='string' name='locale'>&quot;en_US&quot;</attribute>
              <attribute datatype='string' name='single-char'>&quot;&quot;</attribute>
            </attributes>
          </metadata-record>"""]
    for i, (n, t, *_r) in enumerate(COLUMNS):
        if t == "string":
            extra = """            <aggregation>Count</aggregation>
            <scale>1</scale>
            <width>1073741823</width>
            <contains-null>true</contains-null>
            <collation flag='0' name='LEN_RUS' />"""
            rt = 129
        else:
            extra = """            <aggregation>Sum</aggregation>
            <contains-null>true</contains-null>"""
            rt = 5
        recs.append(f"""          <metadata-record class='column'>
            <remote-name>{n}</remote-name>
            <remote-type>{rt}</remote-type>
            <local-name>[{n}]</local-name>
            <parent-name>[dashboard_data.csv]</parent-name>
            <remote-alias>{n}</remote-alias>
            <ordinal>{i}</ordinal>
            <local-type>{t}</local-type>
{extra}
            <object-id>[{OBJ}]</object-id>
          </metadata-record>""")
    return "\n".join(recs)


def extract():
    """Tableau Public only opens workbooks whose data sources are extracts. The hyper path below
    is a temp location; Tableau rebuilds the extract from the CSV when that file is missing."""
    recs = []
    for i, (n, t, *_r) in enumerate(COLUMNS):
        rt, agg = (129, "Count") if t == "string" else (5, "Sum")
        coll = "\n              <collation flag='0' name='LEN_RUS' />" if t == "string" else ""
        recs.append(f"""            <metadata-record class='column'>
              <remote-name>{n}</remote-name>
              <remote-type>{rt}</remote-type>
              <local-name>[{n}]</local-name>
              <parent-name>[Extract]</parent-name>
              <remote-alias>{n}</remote-alias>
              <ordinal>{i}</ordinal>
              <family>{CSV}</family>
              <local-type>{t}</local-type>
              <aggregation>{agg}</aggregation>
              <contains-null>true</contains-null>{coll}
              <object-id>[{OBJ}]</object-id>
            </metadata-record>""")
    recs = "\n".join(recs)
    return f"""      <extract count='-1' enabled='true' object-id='' units='records'>
        <connection access_mode='readonly' author-locale='en_US' class='hyper' dbname={quoteattr(HYPER_DBNAME)} default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' update-time='12/02/2026 09:00:00 PM' username='tableau_internal_user'>
          <relation name='Extract' table='[Extract].[Extract]' type='table' />
          <metadata-records>
{recs}
          </metadata-records>
        </connection>
      </extract>"""


def ds_columns():
    out = [
        "      <column caption='Guide range' datatype='real' name='[Calculation_guide_range]' role='measure' type='quantitative'>",
        "        <calculation class='tableau' formula='SUM([high]) - SUM([low])' />",
        "      </column>",
        f"      <column caption='dashboard_data.csv' datatype='table' name='[__tableau_internal_object_id__].[{OBJ}]' role='measure' type='quantitative' />",
    ]
    for n, t, role, typ, cap in COLUMNS:
        out.append(f"      <column caption='{cap}' datatype='{t}' name='[{n}]' role='{role}' type='{typ}' />")
    # the colour palette below is keyed on this instance, so it has to be declared on the data source
    out.append("      <column-instance column='[series]' derivation='None' name='[none:series:nk]' pivot='key' type='nominal' />")
    return "\n".join(out)


def palette():
    return "\n".join(
        f"            <map to='{c}'>\n              <bucket>&quot;{k}&quot;</bucket>\n            </map>"
        for k, c in COLORS.items())


def datasource():
    return f"""    <datasource caption='TI capex dashboard data' inline='true' name='{DS}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='dashboard_data' name='{CONN}'>
            <connection class='textscan' directory={quoteattr(DATA_DIR)} filename='{CSV}' password='' server='' />
          </named-connection>
        </named-connections>
{relation('        ')}
        <metadata-records>
{metadata()}
        </metadata-records>
      </connection>
      <aliases enabled='yes' />
{ds_columns()}
{extract()}
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
      <style>
        <style-rule element='mark'>
          <encoding attr='color' field='[none:series:nk]' type='palette'>
{palette()}
          </encoding>
        </style-rule>
      </style>
      <semantic-values>
        <semantic-value key='[Country].[Name]' value='&quot;United States&quot;' />
      </semantic-values>
      <object-graph>
        <objects>
          <object caption='dashboard_data.csv' id='{OBJ}'>
            <properties context=''>
{relation('              ')}
            </properties>
            <properties context='extract'>
              <relation name='Extract' table='[Extract].[Extract]' type='table' />
            </properties>
          </object>
        </objects>
      </object-graph>
    </datasource>"""


def col(n):
    _, t, role, typ, cap = next(c for c in COLUMNS if c[0] == n)
    return f"            <column caption='{cap}' datatype='{t}' name='[{n}]' role='{role}' type='{typ}' />"


def inst(n, deriv="None"):
    typ = "quantitative" if deriv != "None" else "nominal"
    pre = {"None": "none", "Sum": "sum"}[deriv]
    k = "qk" if deriv != "None" else "nk"
    return f"            <column-instance column='[{n}]' derivation='{deriv}' name='[{pre}:{n}:{k}]' pivot='key' type='{typ}' />"


def worksheet(title, chart, mark, ytitle):
    deps = [col("chart"), col("x"), col("series"), col("value"),
            inst("chart"), inst("x"), inst("series"), inst("value", "Sum")]
    rows = f"{D}.[sum:value:qk]"
    enc = f"<color column='{D}.[none:series:nk]' />"
    tip_measure = "value"
    if mark == "GanttBar":
        deps = [col("chart"), col("x"), col("value"), col("low"), col("high"),
                "            <column caption='Guide range' datatype='real' name='[Calculation_guide_range]' role='measure' type='quantitative'>\n"
                "              <calculation class='tableau' formula='SUM([high]) - SUM([low])' />\n"
                "            </column>",
                inst("chart"), inst("x"), inst("low", "Sum"), inst("high", "Sum"),
                "            <column-instance column='[Calculation_guide_range]' derivation='User' name='[usr:Calculation_guide_range:qk]' pivot='key' type='quantitative' />"]
        rows = f"{D}.[sum:low:qk]"
        enc = (f"<size column='{D}.[usr:Calculation_guide_range:qk]' />\n"
               f"              <lod column='{D}.[sum:high:qk]' />")
    return f"""    <worksheet name={quoteattr(title)}>
      <layout-options>
        <title>
          <formatted-text>
            <run bold='true' fontcolor='#1f2933' fontsize='12'>{escape(title)}</run>
          </formatted-text>
        </title>
      </layout-options>
      <table>
        <view>
          <datasources>
            <datasource caption='TI capex dashboard data' name='{DS}' />
          </datasources>
          <datasource-dependencies datasource='{DS}'>
{chr(10).join(deps)}
          </datasource-dependencies>
          <filter class='categorical' column='{D}.[none:chart:nk]'>
            <groupfilter function='member' level='[none:chart:nk]' member={quoteattr('"' + chart + '"')} user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' />
          </filter>
          <slices>
            <column>{D}.[none:chart:nk]</column>
          </slices>
          <aggregation value='true' />
        </view>
        <style>
          <style-rule element='axis'>
            <format attr='title' class='0' field='{rows}' scope='rows' value={quoteattr(ytitle)} />
          </style-rule>
          <style-rule element='worksheet'>
            <format attr='display-field-labels' scope='cols' value='false' />
          </style-rule>
        </style>
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='{mark}' />
            <encodings>
              {enc}
            </encodings>
          </pane>
        </panes>
        <rows>{rows}</rows>
        <cols>{D}.[none:x:nk]</cols>
      </table>
      <simple-id uuid='{sid()}' />
    </worksheet>"""


def dashboard():
    zones = []
    pos = [(0, 9000), (50000, 9000), (0, 54500), (50000, 54500)]
    for i, ((title, _c, mark, _y), (x, y)) in enumerate(zip(SHEETS, pos)):
        if mark == "GanttBar":  # one colour, no legend needed
            zones.append(f"          <zone h='45500' id='{10 + i}' name={quoteattr(title)} w='50000' x='{x}' y='{y}' />")
            continue
        zones.append(f"          <zone h='45500' id='{10 + i}' name={quoteattr(title)} w='41000' x='{x}' y='{y}' />")
        zones.append(f"          <zone h='45500' id='{20 + i}' name={quoteattr(title)} pane-specification-id='0' "
                     f"param='{D}.[none:series:nk]' type-v2='color' w='9000' x='{x + 41000}' y='{y}' />")
    head = ("Did TI's 300mm fab bet pay back? Capex, cash flow and guidance, 2016 to 2026E. "
            "Sources: SEC filings, TI releases and call transcripts.")
    return f"""    <dashboard name='{DASH}'>
      <style />
      <size maxheight='900' maxwidth='1300' minheight='900' minwidth='1300' sizing-mode='fixed' />
      <zones>
        <zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
          <zone h='9000' id='2' type-v2='text' w='100000' x='0' y='0'>
            <formatted-text>
              <run bold='true' fontcolor='#1f2933' fontsize='14'>{escape(head)}</run>
            </formatted-text>
          </zone>
{chr(10).join(zones)}
        </zone>
      </zones>
      <simple-id uuid='{sid()}' />
    </dashboard>"""


CARDS = """      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='31'>
            <card type='title' />
          </strip>
        </edge>
      </cards>"""


def windows():
    out = ["  <windows source-height='30'>"]
    for title, *_r in SHEETS:
        out.append(f"    <window class='worksheet' hidden='true' name={quoteattr(title)}>\n{CARDS}\n      <simple-id uuid='{sid()}' />\n    </window>")
    vps = "\n".join(f"        <viewpoint name={quoteattr(t)}>\n          <zoom type='entire-view' />\n        </viewpoint>" for t, *_r in SHEETS)
    out.append(f"""    <window class='dashboard' maximized='true' name='{DASH}'>
      <viewpoints>
{vps}
      </viewpoints>
      <active id='-1' />
      <simple-id uuid='{sid()}' />
    </window>
  </windows>""")
    return "\n".join(out)


def workbook():
    sheets = "\n".join(worksheet(*s) for s in SHEETS)
    return f"""<?xml version='1.0' encoding='utf-8' ?>

<workbook original-version='18.1' source-build='2026.3.0 (20263.26.1022.1645)' source-platform='mac' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <AnimationOnByDefault />
    <MarkAnimation />
    <ObjectModelEncapsulateLegacy />
    <ObjectModelExtractV2 />
    <ObjectModelTableType />
    <SchemaViewerObjectModel />
    <SetMembershipControl />
    <SheetIdentifierTracking />
    <SortTagCleanup />
    <VConnDownstreamExtractsWithWarnings />
    <WindowsPersistSimpleIdentifiers />
  </document-format-change-manifest>
  <preferences>
    <preference name='ui.encoding.shelf.height' value='24' />
    <preference name='ui.shelf.height' value='26' />
  </preferences>
  <datasources>
{datasource()}
  </datasources>
  <worksheets>
{sheets}
  </worksheets>
  <dashboards>
{dashboard()}
  </dashboards>
{windows()}
</workbook>
"""


def main():
    out = TAB / "ti_capex_dashboard.twb"
    out.write_text(workbook(), encoding="utf-8")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
