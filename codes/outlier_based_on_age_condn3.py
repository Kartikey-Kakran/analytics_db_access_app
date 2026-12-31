"""
Outlier counts from parquet files, driven by the rules Excel.

Install:  pip install duckdb openpyxl
Run:      python outlier_counts.py
"""
import re
import sys
import duckdb
from openpyxl import load_workbook

# ---------------- EDIT THESE ----------------
# Keys must match the names in ques1_tables / ques2_tables
TABLES = {
    "main": "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/survey_data_CP_2026_rep_all.parquet",
    "family": "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/family_details_rep_all.parquet",
    "migrated": "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/migrated_details_rep_all.parquet",
    "subtable_land_type": "/Users/abcom/Downloads/my_work/CP data Duck DB/sub_table_replica/sub_table_land_type_all.parquet",
}
# Tables with one row per person, and their member column
MEMBER_COLS = {
    "family": "member_index",
    "migrated": "member_index",
}
RULES_XLSX = "/Users/abcom/Downloads/Practical_Outlier_Question_Combinations 3.xlsx"

SHEET = "Outlier Rules"

ID_COL = "id"                    # same name in every table
READY_COL = "ready_for_survey"   # in main
MULTI_SEP = ","                  # separator if first_time_service is multi-select

OUT_XLSX = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/outlier on age new conditions4/outlier_counts.xlsx"
OUT_RECORDS = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/outlier on age new conditions4/outlier_records.csv"
OUT_ID_SUMMARY = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/outlier on age new conditions4/outlier_id_summary.csv"
# --------------------------------------------

con = duckdb.connect()


def q(name):
    """Quote a column or table name."""
    return '"' + name.replace('"', '""') + '"'


def lit(text):
    """Quote a text value."""
    return "'" + str(text).replace("'", "''") + "'"


def norm_py(value):
    return re.sub(r"\s+", " ", str(value).replace("–", "-")).strip().lower()


def norm_sql(ref):
    return (
        f"lower(trim(regexp_replace(replace(CAST({ref} AS VARCHAR), "
        f"'–', '-'), '\\s+', ' ', 'g')))"
    )

def condition(ref, col, option):
    """Turn one Excel option into a SQL condition."""
    opt = norm_py(option)
    number = f"TRY_CAST(replace(CAST({ref} AS VARCHAR), ',', '') AS DOUBLE)"
    text_match = f"{norm_sql(ref)} = {lit(opt)}"

    if col.endswith("_age"):
        nums = re.findall(r"\d+", opt)
        if opt.startswith(("above", "more than")):   # "Above 85 years"
            return f"floor({number}) > {nums[0]}"
        if "above" in opt:                           # "62 years and Above"
            return f"floor({number}) >= {nums[0]}"
        return f"floor({number}) BETWEEN {nums[0]} AND {nums[-1]}"

    # Zero, with or without a unit: 0, 00, 0.0, "Gaj-0", "Kanal-0 Marla-0"
    if re.fullmatch(r"0(\.0+)?( \(explicit.*)?", opt):
        text = f"CAST({ref} AS VARCHAR)"
        return (
            f"(regexp_matches({text}, '0') "
            f"AND NOT regexp_matches({text}, '[1-9]'))"
        )

    # "More than 10", "More than 12 hours", "Above Rs 5,00,000 a month":
    # match the option text, or a larger number if the column is numeric.
    # Durations in years stay text-only.
    m = re.match(r"(?:above|more than)\D*(\d[\d,]*)", opt)
    if m and "year" not in opt:
        limit = m.group(1).replace(",", "")
        return f"({text_match} OR {number} > {limit})"

    if col == "first_time_service":      # exactly one named service
        n = norm_sql(ref)
        return (
            f"({n} <> '' AND NOT contains({n}, {lit(MULTI_SEP)}) "
            f"AND {n} NOT LIKE 'none%' AND {n} NOT LIKE 'other%')"
        )
    return text_match


# ---------- read rules, finding columns by header ----------
wb = load_workbook(RULES_XLSX)
ws = wb[SHEET]
headers = {norm_py(c.value): c.column for c in ws[1] if c.value}

def header(*names):
    """Return the first matching column."""
    for name in names:
        if name in headers:
            return headers[name]
    sys.exit(f"None of the headers {names} found in sheet '{SHEET}'")


H = [
    header("short_name1"),
    header("ques1_tables"),
    header("option / condition 1"),
    header("short_name2", "question 3"),
    header("ques2_tables", "question 4"),
    header("option / condition 2"),
]


H = [header(h) for h in (
    "short_name1", "ques1_tables", "option / condition 1",
    "short_name2", "ques2_tables", "option / condition 2")]
result_col = next((c for h, c in headers.items() if h.startswith("ready_for_survey")), None)

rules = []
for row in range(2, ws.max_row + 1):
    c1, t1, o1, c2, t2, o2 = [ws.cell(row, h).value for h in H]
    if c1 and c2:
        rules.append((row, norm_py(c1), norm_py(t1), o1, norm_py(c2), norm_py(t2), o2))

needed = {}
for _, c1, t1, _, c2, t2, _ in rules:
    needed.setdefault(t1, set()).add(c1)
    needed.setdefault(t2, set()).add(c2)

# ---------- load tables, keeping only ready households ----------
paths = {k.lower(): v for k, v in TABLES.items()}
member_cols = {k.lower(): v for k, v in MEMBER_COLS.items()}
con.execute(f"""
    CREATE TEMP TABLE ready AS
    SELECT DISTINCT CAST({q(ID_COL)} AS VARCHAR) AS _id
    FROM read_parquet({lit(paths['main'])})
    WHERE {norm_sql(q(READY_COL))} = 'yes'
""")
ready = con.execute("SELECT count(*) FROM ready").fetchone()[0]
print(f"Ready households: {ready:,}")

loaded, load_errors = {}, {}
for table, cols in needed.items():
    if table not in paths:
        load_errors[table] = f"Table '{table}' is not listed in TABLES"
        continue
    try:
        src = f"read_parquet({lit(paths[table])})"
        have = {r[0].lower() for r in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()}
        keep = sorted(c for c in cols if c in have)
        mcol = member_cols.get(table)
        if mcol and mcol.lower() in have:
            member = f"CAST(s.{q(mcol)} AS VARCHAR)"
        else:
            member = "NULL::VARCHAR"
            if mcol:
                print(f"NOTE: '{mcol}' not found in {table}; each row is counted as a member")
        select = "".join(f", s.{q(c)}" for c in keep)
        con.execute(f"""
            CREATE TEMP TABLE {q('t_' + table)} AS
            SELECT r._id, {member} AS _member {select}
            FROM {src} s JOIN ready r ON r._id = CAST(s.{q(ID_COL)} AS VARCHAR)
        """)
        loaded[table] = set(keep)
        if keep != sorted(cols):
            print(f"NOTE: {table} is missing {sorted(cols - set(keep))}; it has {sorted(have)}")
    except duckdb.Error as e:
        load_errors[table] = f"Could not load '{table}': {str(e).splitlines()[0]}"

for message in load_errors.values():
    print("WARNING:", message)

# ---------- run rules ----------
con.execute("""
    CREATE TEMP TABLE hits (
        rule_no INT, tables VARCHAR, id VARCHAR, member_index VARCHAR,
        short_name1 VARCHAR, value1 VARCHAR, short_name2 VARCHAR, value2 VARCHAR)
""")

start = ws.max_column + 1
for i, title in enumerate(["ID count", "Member count", "Note"]):
    ws.cell(1, start + i, title)

for rule_no, (row, c1, t1, o1, c2, t2, o2) in enumerate(rules, start=1):
    problems = []
    for c, t in ((c1, t1), (c2, t2)):
        if t in load_errors:
            problems.append(load_errors[t])
        elif c not in loaded[t]:
            problems.append(f"Column '{c}' not found in {t}")
    if problems:
        note = "; ".join(dict.fromkeys(problems))
        ws.cell(row, start + 2, note)
        print(f"Rule {rule_no:>2}: SKIPPED - {note}")
        continue

    same = t1 == t2
    b = "a" if same else "b"
    ref1, ref2 = f"a.{q(c1)}", f"{b}.{q(c2)}"
    w1, w2 = condition(ref1, c1, o1), condition(ref2, c2, o2)
    source = f"{q('t_' + t1)} a"
    if not same:
        source += f" JOIN {q('t_' + t2)} b ON a._id = b._id"
    member = "a._member" if same else "coalesce(a._member, b._member)"
    distinct = "" if same else "DISTINCT"
    label = t1 if same else f"{t1} + {t2}"

    con.execute(f"""
        INSERT INTO hits
        SELECT {distinct} {rule_no}, {lit(label)}, a._id, {member},
               {lit(c1)}, CAST({ref1} AS VARCHAR),
               {lit(c2)}, CAST({ref2} AS VARCHAR)
        FROM {source} WHERE {w1} AND {w2}
    """)
    ids, members = con.execute(
        "SELECT count(DISTINCT id), count(*) FROM hits WHERE rule_no = ?", [rule_no]
    ).fetchone()

    # If zero, check whether each option exists in the data at all
    note = ""
    if ids == 0:
        absent = []
        for c, t, o in ((c1, t1, o1), (c2, t2, o2)):
            n = con.execute(
                f"SELECT count(*) FROM {q('t_' + t)} WHERE {condition(q(c), c, o)}"
            ).fetchone()[0]
            if n == 0:
                absent.append(f"{c} = {o}")
        if absent:
            note = "No rows have: " + "; ".join(absent)

    per_member = t1 in member_cols or t2 in member_cols
    if result_col:
        ws.cell(row, result_col, f"{ids} / {members}" if per_member else ids)
    ws.cell(row, start, ids)
    ws.cell(row, start + 1, members if per_member else None)
    ws.cell(row, start + 2, note)
    shown = f"ids={ids:,}" + (f"  members={members:,}" if per_member else "")
    print(f"Rule {rule_no:>2}: {shown}  [{c1}={o1} | {c2}={o2}] {note}")

# ---------- save ----------
wb.save(OUT_XLSX)
con.execute(
    f"COPY (SELECT * FROM hits ORDER BY rule_no, id, member_index) "
    f"TO {lit(OUT_RECORDS)} (HEADER, DELIMITER ',')"
)
flagged = con.execute("SELECT count(DISTINCT id) FROM hits").fetchone()[0]
print(f"\nHouseholds with at least one outlier: {flagged:,}")
print(f"Saved {OUT_XLSX} and {OUT_RECORDS}")

# ---------- one row per id: outlier members, family size, rules hit ----------
con.execute(f"""
    COPY (
        WITH people AS (
            SELECT DISTINCT id, tables, member_index
            FROM hits
            WHERE tables IN ('family', 'migrated')
        ),
        members AS (
            SELECT id,
                   string_agg(member_index, ',' ORDER BY TRY_CAST(member_index AS DOUBLE))
                       FILTER (WHERE tables = 'family') AS mem,
                   string_agg(member_index, ',' ORDER BY TRY_CAST(member_index AS DOUBLE))
                       FILTER (WHERE tables = 'migrated') AS migrated_mem,
                   count(*) FILTER (WHERE tables = 'family') AS family_outliers,
                   count(*) FILTER (WHERE tables = 'migrated') AS migrated_outliers
            FROM people
            GROUP BY id
        ),
        rule_counts AS (
            SELECT id,
                   count(DISTINCT rule_no) AS rule_count,
                   count(DISTINCT rule_no) FILTER (WHERE tables = 'family') AS family_rules
            FROM hits
            GROUP BY id
        ),
        totals AS (
            SELECT _id AS id, count(DISTINCT _member) AS total_members
            FROM t_family
            GROUP BY _id
        )
        SELECT r.id,
               m.mem,
               m.migrated_mem                   AS "migrated mem",
               t.total_members                  AS "total member on id",
               coalesce(m.family_outliers, 0)   AS "outlier member count",
               coalesce(m.migrated_outliers, 0) AS "migrated outlier count",
               r.family_rules                   AS "family rule count",
               r.rule_count                     AS "rule count"
        FROM rule_counts r
        LEFT JOIN members m ON m.id = r.id
        LEFT JOIN totals t  ON t.id = r.id
        ORDER BY r.rule_count DESC, r.id
    ) TO {lit(OUT_ID_SUMMARY)} (HEADER, DELIMITER ',')
""")

print(f"Saved {OUT_ID_SUMMARY}")


