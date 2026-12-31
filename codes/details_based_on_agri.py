"""
Add person, address, area and farming details to the filtered members.

Install:  pip install duckdb openpyxl
Run:      python farmer_details.py
# """
# import csv
# import difflib
# import sys
#
# import duckdb
# from openpyxl import Workbook
# from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
#
# # ---------------- EDIT THESE ----------------
# BASE = "/Users/abcom/Downloads/my_work/CP data Duck DB"
# PICKED = f"{BASE}/outputs/outlier_agri/farmer_or_land.csv"
# OUT = f"{BASE}/outputs/outlier_agri/farmer_details_final_updated"   # extension is added
# ROWS_PER_SHEET = 500_000     # 5 lakh rows, then a new sheet starts
#
# TABLES = {
#     "family": f"{BASE}/full_replica_data/family_details_rep_all.parquet",
#     "main": f"{BASE}/full_replica_data/survey_data_CP_2026_rep_all.parquet",
#     "loan": f"{BASE}/full_replica_data/loan_details_rep_all.parquet",
#     "area": f"{BASE}/full_replica_data/booth_mapping.parquet",     # file with assembly and district
# }
#
# # How the area file links to main (e.g. both "id", or both "booth_code")
# AREA_KEY = "id"          # column in the area file
# MAIN_AREA_KEY = "booth_id"     # matching column in main
#
# OCCUPATION = ["family_occupation_member", "family_previous_occupation"]
#
# # (heading in output, table, short name)
# # A list of short names is merged into one cell, separated by commas
# COLUMNS = [
#     ("Household ID", "family", "id"),
#     ("Name of the person", "family", "family_member_name"),
#     ("Age", "family", "family_age"),
#     ("Gender", "family", "family_gender"),
#     ("Address", "main", "full_address"),
#     ("Assembly", "area", "assemblyName"),
#     ("District", "area", "disrtictName"),
#     ("Mobile Number", "family", "family_contact_number"),
#     ("Employment Status", "family", "family_employment_status"),
#     ("Current/Past Occupation", "family", OCCUPATION),
#     ("Size of Agricultural Land Owned", "main", "size_of_agri_land_owned"),
#     ("Size of Non-Agriculture (Fallow Land) owned", "main", "size_of_non_agri_fallow_land"),
#     ("What types of crops do you primarily cultivate?", "main", "primary_crops"),
#     ("Would you like to diversify from paddy/wheat?", "main", "diversify_from_paddy_wheat"),
#     ("Do you face water shortages for irrigation?", "main", "irrigation_water_shortage"),
#     ("Have you seen an improvement in canal irrigation since the Bhagwant Mann "
#      "govt. came to power in 2022?", "main", "canal_irrigation_improved"),
#     ("How many hours of electricity do you receive for your farms each day?",
#      "main", "farm_electricity_hours"),
#     ("Has the electricity situation for farming/Agriculture improved since the "
#      "Bhagwant Mann-led Punjab government came to power?",
#      "main", "farm_electricity_improved"),
# ]
#
# # (heading in output, short name in loan table, how to combine the loans)
# # "list" = comma separated, "sum" = added up into one number
# LOAN_COLUMNS = [
#     ("Purpose of loan", "income_loan_purpose", "list"),
#     ("Pending loan amount", "income_loan_taken_amount", "list"),
#     ("Total Loan amount", "income_loan_taken_amount", "sum"),
#     ("Source of loan", "income_loan_source", "list"),
#     ("Face difficulty in repaying loan (Yes/No)", "income_loan_repayment_difficulty", "list"),
# ]
# # --------------------------------------------
#
# con = duckdb.connect()
#
#
# def q(name):
#     return '"' + name.replace('"', '""') + '"'
#
#
# def lit(text):
#     return "'" + str(text).replace("'", "''") + "'"
#
#
# def as_list(cols):
#     return [cols] if isinstance(cols, str) else list(cols)
#
#
# # ---------- check all column names first ----------
# problems, types = [], {}
# for table, path in TABLES.items():
#     try:
#         rows = con.execute(f"DESCRIBE SELECT * FROM read_parquet({lit(path)})").fetchall()
#         types[table] = {r[0].lower(): r[1] for r in rows}
#     except duckdb.Error as e:
#         problems.append(f"Cannot read '{table}': {str(e).splitlines()[0]}")
#
# needed = {
#     "family": {"id", "member_index", *OCCUPATION},
#     "main": {"id", MAIN_AREA_KEY.lower()},
#     "area": {AREA_KEY.lower()},
#     "loan": {"id", *(c.lower() for _, c, _ in LOAN_COLUMNS)},
# }
# for _, table, cols in COLUMNS:
#     needed[table].update(c.lower() for c in as_list(cols))
#
# for table, cols in needed.items():
#     if table not in types:
#         continue
#     have = list(types[table])
#     for col in sorted(cols):
#         if col in types[table]:
#             continue
#         words = [w for w in col.split("_") if len(w) > 3]
#         similar = difflib.get_close_matches(col, have, n=5, cutoff=0.5)
#         similar += [c for c in have if any(w in c for w in words)]
#         similar = list(dict.fromkeys(similar))[:12]
#         problems.append(f"{table}: '{col}' not found. Similar: {', '.join(similar) or '-'}")
#
# if problems:
#     sys.exit("Fix these first:\n  - " + "\n  - ".join(problems))
#
# # ---------- load only the needed rows and columns ----------
# con.execute(f"""
#     CREATE TEMP TABLE picked AS
#     SELECT DISTINCT id, member_index
#     FROM read_csv({lit(PICKED)}, header = true, all_varchar = true)
# """)
#
#
# def load(table, keys, where=""):
#     """Load one row per key, so joins cannot repeat a person."""
#     exprs = [f"CAST({q(k)} AS VARCHAR)" for k in keys]
#     key_select = ", ".join(f"{e} AS _k{i}" for i, e in enumerate(exprs))
#     cols = ", ".join(q(c) for c in sorted(needed[table]))
#     con.execute(f"""
#         CREATE TEMP TABLE {q('t_' + table)} AS
#         SELECT DISTINCT ON ({', '.join(exprs)}) {key_select}, {cols}
#         FROM read_parquet({lit(TABLES[table])}) {where}
#     """)
#
#
# only_picked = "WHERE CAST(id AS VARCHAR) IN (SELECT id FROM picked)"
# load("family", ["id", "member_index"], only_picked)
# load("main", ["id"], only_picked)
# load("area", [AREA_KEY])
#
# # One row per household, with its loans combined in the same order everywhere
# AMOUNT = r"^\d{1,3}(,\d{2,3})*,\d{3}(\.\d+)?$"      # 50,000 or 1,50,000
# loan_exprs = []
# for i, (heading, col, mode) in enumerate(LOAN_COLUMNS):
#     text = f"nullif(trim(CAST({q(col)} AS VARCHAR)), '')"
#     number = f"TRY_CAST(replace({text}, ',', '') AS DOUBLE)"
#     if mode == "sum":
#         loan_exprs.append(f"sum({number}) AS c{i}")
#         bad = con.execute(f"""
#             SELECT count(*) FROM read_parquet({lit(TABLES['loan'])})
#             {only_picked} AND {text} IS NOT NULL AND {number} IS NULL
#         """).fetchone()[0]
#         if bad:
#             print(f"WARNING: {bad:,} loans have a non-numeric '{col}', left out of the total")
#     else:
#         # Remove commas inside amounts, so 1,50,000 stays one value
#         clean = (
#             f"CASE WHEN regexp_matches({text}, {lit(AMOUNT)}) "
#             f"THEN replace({text}, ',', '') ELSE {text} END"
#         )
#         loan_exprs.append(
#             f"string_agg(coalesce({clean}, '-'), ', ' ORDER BY file_row_number) AS c{i}"
#         )
#
# con.execute(f"""
#     CREATE TEMP TABLE t_loan AS
#     SELECT CAST(id AS VARCHAR) AS _k0, {', '.join(loan_exprs)}
#     FROM read_parquet({lit(TABLES['loan'])}, file_row_number = true)
#     {only_picked}
#     GROUP BY 1
# """)
#
# # ---------- build the output ----------
# ALIAS = {"family": "f", "main": "m", "area": "a"}
#
#
# def value_sql(table, cols):
#     def ref(c):
#         return f"{ALIAS[table]}.{q(c)}"
#
#     def is_list(c):
#         return types[table][c.lower()].endswith("[]")
#
#     names = as_list(cols)
#     if names == ["id"]:
#         return f"CAST({ref('id')} AS VARCHAR)"
#     if len(names) == 1 and not is_list(names[0]):
#         return ref(names[0])
#     parts = [
#         f"array_to_string({ref(c)}, ', ')" if is_list(c)
#         else f"nullif(trim(CAST({ref(c)} AS VARCHAR)), '')"
#         for c in names
#     ]
#     return f"nullif(concat_ws(', ', {', '.join(parts)}), '')"
#
#
# joins = f"""
#     FROM picked p
#     LEFT JOIN t_family f ON f._k0 = p.id AND f._k1 = p.member_index
#     LEFT JOIN t_main m ON m._k0 = p.id
#     LEFT JOIN t_loan l ON l._k0 = p.id
#     LEFT JOIN t_area a ON a._k0 = CAST(m.{q(MAIN_AREA_KEY)} AS VARCHAR)
# """
#
# filled = " AND ".join(
#     f"nullif(trim(CAST(f.{q(c)} AS VARCHAR)), '') IS NOT NULL" for c in OCCUPATION
# )
# total, no_family, no_main, no_area, both = con.execute(f"""
#     SELECT count(*),
#            count(*) FILTER (WHERE f._k0 IS NULL),
#            count(*) FILTER (WHERE m._k0 IS NULL),
#            count(*) FILTER (WHERE a._k0 IS NULL),
#            count(*) FILTER (WHERE {filled})
#     {joins}
# """).fetchone()
#
# # select = ", ".join(value_sql(t, c) for _, t, c in COLUMNS)
# select = ", ".join(
#     [value_sql(t, c) for _, t, c in COLUMNS]
#     + [f"l.c{i}" for i in range(len(LOAN_COLUMNS))]
# )
# result = con.execute(f"""
#     SELECT {select} {joins}
#     ORDER BY p.id, TRY_CAST(p.member_index AS DOUBLE)
# """)
# # headings = [h for h, _, _ in COLUMNS]
# headings = [h for h, _, _ in COLUMNS] + [h for h, _, _ in LOAN_COLUMNS]
#
# def batches():
#     while rows := result.fetchmany(10_000):
#         yield from rows
#
# out_file = OUT + ".xlsx"
# wb = Workbook(write_only=True)
#
#
# def new_sheet(number):
#     sheet = wb.create_sheet(f"Details_{number}")
#     sheet.freeze_panes = "A2"     # keep headings visible while scrolling
#     sheet.append(headings)
#     return sheet
#
#
# ws = new_sheet(1)
# sheets = 1
# for n, row in enumerate(batches()):
#     if n and n % ROWS_PER_SHEET == 0:
#         sheets += 1
#         ws = new_sheet(sheets)
#         print(f"Started sheet {sheets} at row {n + 1:,}")
#     ws.append([
#         ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v for v in row
#     ])
# wb.save(out_file)
# print(f"Sheets: {sheets}")
#
# print(f"Rows (one per person): {total:,}")
# print(f"No match in family: {no_family:,} | main: {no_main:,} | area: {no_area:,}")
# print(f"Members with BOTH current and previous occupation: {both:,}")
# print(f"Saved {out_file}")



####################### separate files for each table #####################################



import csv
import difflib
import sys

import duckdb
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
import textwrap

from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# ---------------- EDIT THESE ----------------
BASE = "/Users/abcom/Downloads/my_work/CP data Duck DB"
PICKED = f"{BASE}/outputs/outlier_agri/farmer_or_land.csv"
OUT = f"{BASE}/outputs/outlier_agri/final_up/farmer_details_final_updated"   # extension is added
ROWS_PER_SHEET = 500_000     # 5 lakh rows, then a new sheet starts

TABLES = {
    "family": f"{BASE}/full_replica_data/family_details_rep_all.parquet",
    "main": f"{BASE}/full_replica_data/survey_data_CP_2026_rep_all.parquet",
    "loan": f"{BASE}/full_replica_data/loan_details_rep_all.parquet",
    "area": f"{BASE}/full_replica_data/booth_mapping.parquet",     # file with assembly and district
}

# How the area file links to main (e.g. both "id", or both "booth_code")
AREA_KEY = "id"          # column in the area file
MAIN_AREA_KEY = "booth_id"     # matching column in main

OCCUPATION = ["family_occupation_member", "family_previous_occupation"]

# (heading in output, table, short name)
# A list of short names is merged into one cell, separated by commas
COLUMNS = [
    ("Household ID", "family", "id"),
    ("Member Index", "family", "member_index"),
    ("Name of the person", "family", "family_member_name"),
    ("Age", "family", "family_age"),
    ("Gender", "family", "family_gender"),
    ("Address", "main", "full_address"),
    ("Assembly", "area", "assemblyName"),
    ("District", "area", "disrtictName"),
    ("Mobile Number", "family", "family_contact_number"),
    ("Employment Status", "family", "family_employment_status"),
    ("Current/Past Occupation", "family", OCCUPATION),
    ("Size of Agricultural Land Owned (in acre)", "main", "size_of_agri_land_owned"),
    ("Size of Non-Agriculture (Fallow Land) owned (in sq ft)", "main", "size_of_non_agri_fallow_land"),
    ("What types of crops do you primarily cultivate?", "main", "primary_crops"),
    ("Would you like to diversify from paddy/wheat?", "main", "diversify_from_paddy_wheat"),
    ("Do you face water shortages for irrigation?", "main", "irrigation_water_shortage"),
    ("Have you seen an improvement in canal irrigation since the Bhagwant Mann "
     "govt. came to power in 2022?", "main", "canal_irrigation_improved"),
    ("How many hours of electricity do you receive for your farms each day?",
     "main", "farm_electricity_hours"),
    ("Has the electricity situation for farming/Agriculture improved since the "
     "Bhagwant Mann-led Punjab government came to power?",
     "main", "farm_electricity_improved"),
]

# (heading in output, short name in loan table, how to combine the loans)
# "list" = comma separated, "sum" = added up into one number
LOAN_COLUMNS = [
    ("Purpose of loan", "income_loan_purpose", "list"),
    ("Pending loan amount", "income_loan_taken_amount", "list"),
    ("Total Loan amount", "income_loan_taken_amount", "sum"),
    ("Source of loan", "income_loan_source", "list"),
    ("Face difficulty in repaying loan (Yes/No)", "income_loan_repayment_difficulty", "list"),
]

# Land sizes converted to acres: how many of each unit make 1 acre
BIGHA_PER_ACRE = 2     # CONFIRM: 2, 1.6 (pucca) or 4.8 (kachha)

UNITS_PER_ACRE = {
    "acre": 1,
    "kanal": 8,
    "marla": 160,
    "bigha": BIGHA_PER_ACRE,
    "biswe": BIGHA_PER_ACRE * 20,     # 20 biswe = 1 bigha
    "gaj": 4840,
}
# LAND_COLS = ["size_of_agri_land_owned", "size_of_non_agri_fallow_land"]
# Column: what to multiply acres by (1 = acres, 43560 = sq ft)
LAND_COLS = {
    "size_of_agri_land_owned": 1,
    "size_of_non_agri_fallow_land": 43560,
}

# Household ids to leave out of both files
EXCLUDE_IDS = [
    1284933, 4580940, 564721, 2951385,
    3677791, 4549229, 1243787, 4752162,
]
# --------------------------------------------

con = duckdb.connect()


def q(name):
    return '"' + name.replace('"', '""') + '"'


def lit(text):
    return "'" + str(text).replace("'", "''") + "'"


def as_list(cols):
    return [cols] if isinstance(cols, str) else list(cols)


# ---------- check all column names first ----------
problems, types = [], {}
for table, path in TABLES.items():
    try:
        rows = con.execute(f"DESCRIBE SELECT * FROM read_parquet({lit(path)})").fetchall()
        types[table] = {r[0].lower(): r[1] for r in rows}
    except duckdb.Error as e:
        problems.append(f"Cannot read '{table}': {str(e).splitlines()[0]}")

needed = {
    "family": {"id", "member_index", *OCCUPATION},
    "main": {"id", MAIN_AREA_KEY.lower()},
    "area": {AREA_KEY.lower()},
    "loan": {"id", *(c.lower() for _, c, _ in LOAN_COLUMNS)},
}
for _, table, cols in COLUMNS:
    needed[table].update(c.lower() for c in as_list(cols))

for table, cols in needed.items():
    if table not in types:
        continue
    have = list(types[table])
    for col in sorted(cols):
        if col in types[table]:
            continue
        words = [w for w in col.split("_") if len(w) > 3]
        similar = difflib.get_close_matches(col, have, n=5, cutoff=0.5)
        similar += [c for c in have if any(w in c for w in words)]
        similar = list(dict.fromkeys(similar))[:12]
        problems.append(f"{table}: '{col}' not found. Similar: {', '.join(similar) or '-'}")

if problems:
    sys.exit("Fix these first:\n  - " + "\n  - ".join(problems))

# ---------- load only the needed rows and columns ----------
con.execute(f"""
    CREATE TEMP TABLE picked AS
    SELECT DISTINCT id, member_index
    FROM read_csv({lit(PICKED)}, header = true, all_varchar = true)
""")

if EXCLUDE_IDS:
    exclude = sorted({str(i).strip() for i in EXCLUDE_IDS})
    exclude_sql = ", ".join(map(lit, exclude))
    found = {r[0] for r in con.execute(
        f"SELECT DISTINCT id FROM picked WHERE id IN ({exclude_sql})"
    ).fetchall()}
    people = con.execute(
        f"SELECT count(*) FROM picked WHERE id IN ({exclude_sql})"
    ).fetchone()[0]
    con.execute(f"DELETE FROM picked WHERE id IN ({exclude_sql})")
    print(f"Excluded {len(found)} of {len(exclude)} ids ({people:,} people)")
    missing = [i for i in exclude if i not in found]
    if missing:
        print(f"   Not in the filtered list: {', '.join(missing)}")

def load(table, keys, where=""):
    """Load one row per key, so joins cannot repeat a person."""
    exprs = [f"CAST({q(k)} AS VARCHAR)" for k in keys]
    key_select = ", ".join(f"{e} AS _k{i}" for i, e in enumerate(exprs))
    cols = ", ".join(q(c) for c in sorted(needed[table]))
    con.execute(f"""
        CREATE TEMP TABLE {q('t_' + table)} AS
        SELECT DISTINCT ON ({', '.join(exprs)}) {key_select}, {cols}
        FROM read_parquet({lit(TABLES[table])}) {where}
    """)


only_picked = "WHERE CAST(id AS VARCHAR) IN (SELECT id FROM picked)"
load("family", ["id", "member_index"], only_picked)
load("main", ["id"], only_picked)
load("area", [AREA_KEY])

# One row per household, with its loans combined in the same order everywhere
AMOUNT = r"^\d{1,3}(,\d{2,3})*,\d{3}(\.\d+)?$"      # 50,000 or 1,50,000
loan_exprs = []
for i, (heading, col, mode) in enumerate(LOAN_COLUMNS):
    text = f"nullif(trim(CAST({q(col)} AS VARCHAR)), '')"
    number = f"TRY_CAST(replace({text}, ',', '') AS DOUBLE)"
    if mode == "sum":
        loan_exprs.append(f"sum({number}) AS c{i}")
        bad = con.execute(f"""
            SELECT count(*) FROM read_parquet({lit(TABLES['loan'])})
            {only_picked} AND {text} IS NOT NULL AND {number} IS NULL
        """).fetchone()[0]
        if bad:
            print(f"WARNING: {bad:,} loans have a non-numeric '{col}', left out of the total")
    else:
        # Remove commas inside amounts, so 1,50,000 stays one value
        clean = (
            f"CASE WHEN regexp_matches({text}, {lit(AMOUNT)}) "
            f"THEN replace({text}, ',', '') ELSE {text} END"
        )
        loan_exprs.append(
            f"string_agg(coalesce({clean}, '-'), ', ' ORDER BY file_row_number) AS c{i}"
        )

con.execute(f"""
    CREATE TEMP TABLE t_loan AS
    SELECT CAST(id AS VARCHAR) AS _k0, {', '.join(loan_exprs)}
    FROM read_parquet({lit(TABLES['loan'])}, file_row_number = true)
    {only_picked}
    GROUP BY 1
""")

# ---------- build the output ----------
ALIAS = {"family": "f", "main": "m", "area": "a"}

def acre_sql(ref, multiply=1):
    """Convert 'Kanal-2' or 'Kanal-2 Marla-5' to acres."""
    text = f"lower(replace(CAST({ref} AS VARCHAR), ',', ''))"
    after_unit = r"[a-z]*\s*[-:]?\s*"
    number = r"\d*\.?\d+"
    parts = []
    for unit, per_acre in UNITS_PER_ACRE.items():
        pattern = lit(unit + after_unit + "(" + number + ")")
        parts.append(
            f"coalesce(TRY_CAST(nullif(regexp_extract({text}, {pattern}, 1), '') "
            f"AS DOUBLE), 0) / {per_acre}"
        )
    known = "(" + "|".join(UNITS_PER_ACRE) + ")" + after_unit + number
    rest = f"regexp_replace({text}, {lit(known)}, '', 'g')"
    # Blank if there is no known unit, or a number is left that we cannot read
    return (
        f"CASE WHEN regexp_matches({text}, {lit(known)}) "
        f"AND NOT regexp_matches({rest}, '[0-9]') "
        f"THEN round(({' + '.join(parts)}) * {multiply}, 4) END"
    )

def value_sql(table, cols):
    def ref(c):
        return f"{ALIAS[table]}.{q(c)}"

    def is_list(c):
        return types[table][c.lower()].endswith("[]")

    names = as_list(cols)
    if len(names) == 1 and names[0].lower() in LAND_COLS:
        return acre_sql(ref(names[0]), LAND_COLS[names[0].lower()])
    if names == ["id"]:
        return f"CAST({ref('id')} AS VARCHAR)"
    if len(names) == 1 and not is_list(names[0]):
        return ref(names[0])
    parts = [
        f"array_to_string({ref(c)}, ', ')" if is_list(c)
        else f"nullif(trim(CAST({ref(c)} AS VARCHAR)), '')"
        for c in names
    ]
    return f"nullif(concat_ws(', ', {', '.join(parts)}), '')"


joins = f"""
    FROM picked p
    LEFT JOIN t_family f ON f._k0 = p.id AND f._k1 = p.member_index
    LEFT JOIN t_main m ON m._k0 = p.id
    LEFT JOIN t_loan l ON l._k0 = p.id
    LEFT JOIN t_area a ON a._k0 = CAST(m.{q(MAIN_AREA_KEY)} AS VARCHAR)
"""

filled = " AND ".join(
    f"nullif(trim(CAST(f.{q(c)} AS VARCHAR)), '') IS NOT NULL" for c in OCCUPATION
)
total, no_family, no_main, no_area, both = con.execute(f"""
    SELECT count(*),
           count(*) FILTER (WHERE f._k0 IS NULL),
           count(*) FILTER (WHERE m._k0 IS NULL),
           count(*) FILTER (WHERE a._k0 IS NULL),
           count(*) FILTER (WHERE {filled})
    {joins}
""").fetchone()

# select = ", ".join(value_sql(t, c) for _, t, c in COLUMNS)
# Check the land conversion
for col in LAND_COLS:
    bigha = con.execute(
        f"SELECT count(*) FROM t_main WHERE CAST({q(col)} AS VARCHAR) ILIKE '%bigha%'"
    ).fetchone()[0]
    unread = con.execute(f"""
        SELECT CAST({q(col)} AS VARCHAR), count(*) FROM t_main
        WHERE trim(CAST({q(col)} AS VARCHAR)) <> '' AND {acre_sql(q(col))} IS NULL
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchall()
    print(f"{col}: {bigha:,} in bigha, {sum(n for _, n in unread):,} not converted")
    for value, n in unread[:10]:
        print(f"   {value!r}: {n:,}")

# ---------- save two Excel files ----------
MIN_WIDTH, MAX_WIDTH = 12, 45     # column width limits


def write_excel(out_file, headings, sql):
    """Write a query to formatted Excel, with a new sheet every ROWS_PER_SHEET rows."""
    result = con.execute(sql)
    rows = result.fetchmany(10_000)

    # Column widths, based on the first 10,000 rows
    widths = []
    for i, heading in enumerate(headings):
        longest = max((len(str(r[i])) for r in rows if r[i] is not None), default=0)
        longest_word = max(len(w) for w in heading.split())
        widths.append(min(max(longest, longest_word, MIN_WIDTH), MAX_WIDTH) + 2)
    header_lines = max(
        len(textwrap.wrap(h, int(w) - 2)) for h, w in zip(headings, widths)
    )

    wb = Workbook(write_only=True)
    last_col = get_column_letter(len(headings))

    def new_sheet(number):
        # Widths and frozen panes must be set before any row is written
        sheet = wb.create_sheet(f"Details_{number}")
        sheet.freeze_panes = "A2"
        for i, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(i)].width = width
        sheet.row_dimensions[1].height = 16 * header_lines + 6
        cells = []
        for heading in headings:
            cell = WriteOnlyCell(sheet, value=heading)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E78")
            cell.alignment = Alignment(
                horizontal="center", vertical="center", wrap_text=True
            )
            cells.append(cell)
        sheet.append(cells)
        return sheet

    sheets, count, in_sheet = 1, 0, 0
    ws = new_sheet(1)
    while rows:
        for row in rows:
            if in_sheet == ROWS_PER_SHEET:
                ws.auto_filter.ref = f"A1:{last_col}{in_sheet + 1}"
                sheets += 1
                in_sheet = 0
                ws = new_sheet(sheets)
            ws.append([
                ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v
                for v in row
            ])
            count += 1
            in_sheet += 1
        rows = result.fetchmany(10_000)
    ws.auto_filter.ref = f"A1:{last_col}{in_sheet + 1}"
    wb.save(out_file)
    print(f"Saved {out_file}: {count:,} rows, {sheets} sheet(s)")

# File 1: one row per person, family columns + assembly and district
family_cols = [c for c in COLUMNS if c[1] in ("family", "area")]
write_excel(
    OUT + "_family.xlsx",
    [h for h, _, _ in family_cols],
    f"""
    SELECT {', '.join(value_sql(t, c) for _, t, c in family_cols)}
    {joins}
    ORDER BY p.id, TRY_CAST(p.member_index AS DOUBLE)
    """,
)

# File 2: one row per household, main columns + loan columns
# main_cols = [c for c in COLUMNS if c[1] == "main"]
main_cols = [c for c in COLUMNS if c[1] in ("main", "area")]
main_select = ", ".join(
    ["p.id"]
    + [value_sql(t, c) for _, t, c in main_cols]
    + [f"l.c{i}" for i in range(len(LOAN_COLUMNS))]
)

write_excel(
    OUT + "_main.xlsx",
    ["Household ID"] + [h for h, _, _ in main_cols] + [h for h, _, _ in LOAN_COLUMNS],
    f"""
    SELECT {main_select}
    FROM (SELECT DISTINCT id FROM picked) p
    LEFT JOIN t_main m ON m._k0 = p.id
    LEFT JOIN t_loan l ON l._k0 = p.id
    LEFT JOIN t_area a ON a._k0 = CAST(m.{q(MAIN_AREA_KEY)} AS VARCHAR)
    ORDER BY p.id
    """,
)

print(f"\nPeople: {total:,}")
print(f"No match in family: {no_family:,} | main: {no_main:,} | area: {no_area:,}")
print(f"Members with BOTH current and previous occupation: {both:,}")