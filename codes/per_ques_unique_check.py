import re
from pathlib import Path

import duckdb
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

# ================= CONFIG =================
BASE    = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data")
SUB_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/sub_table_replica")          # <-- change to your sub-table folder

QUESTION_FILE  = Path("/Users/abcom/Downloads/all_questions_statewise_raw_till 31st OCT.xlsx")
QUESTION_SHEET = "State_Level"
OUTPUT_XLSX    = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/option_value_counts/all_options_value_count_updated_final.xlsx"

MAIN_TABLE = "survey_data"
TABLES = {
    "survey_data":      BASE / "survey_data_CP_2026_rep_all.parquet",
    "family_details":   BASE / "family_details_rep_all.parquet",
    "loan_details":     BASE / "loan_details_rep_all.parquet",
    "migrated_details": BASE / "migrated_details_rep_all.parquet",
}
FAMILY_TABLE = "family_details"

# "Question From ..." text in the Excel -> table name above
SOURCE_TO_TABLE = {
    "cp main":   "survey_data",
    "family":    "family_details",
    "loan":      "loan_details",
    "migration": "migrated_details",
}

# Multi-select questions: one row per selected option
SUB_TABLES = {
    "land_type":          {"file": SUB_DIR / "sub_table_land_type_all.parquet",          "level": "main"},
    "urgent_infra_need":  {"file": SUB_DIR / "sub_table_urgent_infra_need_all.parquet",  "level": "main"},
    "common_crime_type":  {"file": SUB_DIR / "sub_table_common_crime_type_all.parquet",  "level": "main"},
    "crime_nature":       {"file": SUB_DIR / "sub_table_crime_nature_all.parquet",       "level": "main"},
    "top5_govt_works":    {"file": SUB_DIR / "sub_table_top5_govt_works_all.parquet",    "level": "main"},
    "first_time_service": {"file": SUB_DIR / "sub_table_first_time_service_all.parquet", "level": "main"},
    "primary_crops":        {"file": SUB_DIR / "sub_table_primary_crops_all.parquet",        "level": "main"},
    "top3_priority_issues": {"file": SUB_DIR / "sub_table_top3_priority_issues_all.parquet", "level": "main"},
    "family_lastest_news_sources": {
        "file": SUB_DIR / "sub_table_family_lastest_news_sources_all.parquet", "level": "family"},
    "family_most_used_social_media_platform": {
        "file": SUB_DIR / "sub_table_family_most_used_social_media_platform_all.parquet", "level": "family"},
}

JOIN_KEY      = "id"
MEMBER_KEY    = "member_index"   # <-- member column name in family table AND family sub-tables
FILTER_COL    = "ready_for_survey"
FILTER_VALUE  = "Yes"
SUB_VALUE_COL = None             # option column in sub-tables; None = auto-detect
MAX_OPTIONS   = 500              # more distinct values than this = treated as free text
# ==========================================
# ================= BANDS =================
INVALID_LABEL = "Could not read value"
OTHER_LABEL   = "Not matching any band"
OUT_LABEL     = "Out of range"

COUNT_BANDS  = ["1", "2", "3 - 4", "5 - 6", "7 - 8", "9 - 10", "11+"]
AGE_BANDS    = ["Less than 6 years", "6 to 14 years", "15 to 17 years", "18 to 25 years",
                "26 to 35 years", "36 to 55 years", "56 to 60 years", "61 to 70 years",
                "71 years and above"]
INCOME_BANDS = ["0 to 5,000", "5,001 to 10,000", "10,001 to 15,000", "15,001 to 25,000",
                "25,001 to 40,000", "40,001 to 60,000", "60,001 to 1,00,000", "Above 1,00,000"]
AGRI_BANDS   = ["0 to 1", "1 to 2.5", "2.5 to 5", "5 to 10", "10 to 25", "25 to 50",
                "50 to 100", "Above 100"]
PLOT_BANDS   = ["0 to 500", "501 to 1,000", "1,001 to 2,000", "2,001 to 5,000",
                "5,001 to 10,000", "10,001 to 25,000", "25,001 – 50,000",
                "50,001 – 1,00,000", "Above 1,00,000"]
SAVING_BANDS = ["0-500", "501-1000", "1,001 - 2,000", "2,001 - 5,000", "5,001 - 10,000",
                "10,001 - 25,000", "25,001 - 50,000", "50,001 - 1,00,000", ">1,00,000"]
SINCE_BANDS_3M = ["Less than 3 months ago", "3months - 6months ago", "6months - 1 year ago",
                  "1 year - 5 years ago", "More than 5 years ago"]

# Unit the non-agricultural land answers are in when no unit is written: "gaj", "sqft" or "acre"
PLOT_UNIT = "gaj"

# question text (as in the Excel) -> bands, in the order they should appear
BAND_QUESTIONS = {
    "How many members are there in the family (including Respondent)": {"bands": COUNT_BANDS},
    "Age of the family member (Automate if birth date given)": {"bands": AGE_BANDS},
    "What is the total monthly income of the family member?": {"bands": INCOME_BANDS},
    "What is the household income from other sources?": {"bands": INCOME_BANDS},
    "Total household income (sum of all members monthly income + other sources)": {"bands": INCOME_BANDS},
    "How long have they suffered from this?": {"bands": [
        "more than 10 years", "5-10 years", "2-5 years", "0-2 years"]},
    "When was the last visit to the treatment centre?": {"bands": [
        "Less than 3 months ago", "1 year - 5 years ago", "6months - 1 year ago",
        "3months - 6months ago", "more than 5 years ago"]},
    "When was the last time the member was admitted to a drug de-addiction or rehabilitation centre?":
        {"bands": SINCE_BANDS_3M},
    "Size of Agricultural Land Owned":           {"bands": AGRI_BANDS, "land": "acre"},
    "Size of Residential Land Owned":            {"bands": PLOT_BANDS, "land": PLOT_UNIT},
    "Size of Non Agricultural Fallow Land Owned": {"bands": PLOT_BANDS, "land": PLOT_UNIT},
    "Size of Industrial Land Owned":             {"bands": PLOT_BANDS, "land": PLOT_UNIT},
    "Size of Institutional Land Owned":          {"bands": PLOT_BANDS, "land": PLOT_UNIT},
    "Size of Other specified Land Owned":          {"bands": PLOT_BANDS, "land": PLOT_UNIT},
    "How many members of your family have migrated internationally for work or study?":
        {"bands": COUNT_BANDS},
    "Age of the migrated Member": {"bands": AGE_BANDS},
    "For how long has he/she migrated from the household?": {"bands": [
        "2-5 Years", "0-2 Years", "5-10 years", "More than 10 years"]},
    "What is the total number of loans the household is currently repaying?": {"bands": [
        "1 loan", "2 loans", "3 loans", "4-5 loans", "More than 5 loans"]},
    "How much loan was taken?": {"bands": [
        "1 - 50,000", "50,001 - 1,00,000", "1,00,001 - 2,00,000", "2,00,001 - 5,00,000",
        "5,00,001 - 10,00,000", "10,00,001 - 25,00,000", "25,00,001 - 50,00,000",
        "50,00,001 - 1,00,00,000", "Above 1,00,00,000"]},
    "When was the last time a family member faced discrimination?": {"bands": [
        "Less than 6 months ago", "1-5 years ago", "6-12 months ago", "More than 5 years ago"]},
    "How much money does the household save every two month because of 300 unit free bijli scheme?":
        {"bands": SAVING_BANDS},
    "How much money did the household save in past 1 year because of free treatment and medicines at the Aam Aadmi Clinic/any sarkari hospital scheme?":
        {"bands": SAVING_BANDS},
    "How much money does the household earn every month because of government pensions for old age/ widows/ disability/ dependent children scheme?":
        {"bands": SAVING_BANDS},
    "How much money does the household save every month because of Free Bus Yatra scheme?":
        {"bands": SAVING_BANDS},
    "In the last week, how many hours of power cuts do you have?": {"bands": [
        "2-6 hours", "1-2 hours", "6-12 hours", "30 mins to 1 hour", "More than 12 hours",
        "Less than 30 mins", "Don't Know", "Almost 0"]},
}

# Optional: force a column to use a question's bands if its Excel text is worded differently
# e.g. {"size_of_residential_land_owned": "Size of Residential Land Owned"}
BAND_COLUMN_OVERRIDES = {}

# land units -> how many make 1 acre
LAND_UNITS = [
    (r"acres?|killas?|kilas?|kille", 1),
    (r"kanals?", 8),
    (r"marlas?", 160),
    (r"biswas?", 40),
    (r"bighas?", 2),
    (r"gaj|sq\.?\s*yards?|sq\.?\s*yds?|square\s*yards?", 4840),
    (r"sq\.?\s*ft|sqft|square\s*f(?:ee|oo)t|feet", 43560),
]
TARGET_PER_ACRE = {"acre": 1, "gaj": 4840, "sqft": 43560}
banded_log = []   # (column, question key, mode, matched %)
# =========================================
# ================= OPTION CLEANUP =================
# Questions whose column name or text matches this get the sub-caste merging below
ALIAS_PATTERN = r"caste"

# Each line = one option. Every spelling in a line is counted under that line.
SUB_CASTE_GROUPS = [
    "Mazhabi, Mazhabi Sikh",
    "Ramdasi, Ravidasi, Ramdasia, Ravidasia",
    "Bauria, Bawaria",
    "Rehgar, Raigar",
    "Batwal, Barwala",
    "Kori, Koli",
    "Barar, Buar, Berar",
    "Dumna, Doom",
    "Marija, Marecha",
    "Gandhila, Gandil, Gondola",
]

# Total household income = sum of members' monthly income + household other-source income
TOTAL_INCOME_Q  = "Total household income (sum of all members monthly income + other sources)"
MEMBER_INCOME_Q = "What is the total monthly income of the family member?"
OTHER_INCOME_Q  = "What is the household income from other sources?"
# ==================================================
# =========================================

class QuestionError(Exception):
    pass

def qident(name):
    return '"' + str(name).replace('"', '""') + '"'

def qpath(p):
    return "'" + str(p).replace("'", "''") + "'"

def frac(a, b):
    return a / b if b else 0

def find_col(cols, name, where):
    for c in cols:
        if c.lower() == name.lower():
            return c
    raise QuestionError(f"Column '{name}' not found in {where}. Columns: {', '.join(cols)}")


# ---------- 1) Question list from the Excel ----------
TITLE_RE = re.compile(
    r"^Table\s+(\d+)\s*\(Seq\s*([^)]*)\)\s*\|\s*Question From\s*(.+?)\s*\|\s*(.+?)\s*$", re.I
)

def load_questions(path, sheet):
    df = pd.read_excel(path, sheet_name=sheet, header=None, dtype=str)
    cells = [str(x).strip() if pd.notna(x) else "" for x in df.iloc[:, 0]]

    def next_text(i):
        for j in range(i + 1, len(cells)):
            if cells[j]:
                return j, cells[j]
        return len(cells), ""

    questions = []
    for i, cell in enumerate(cells):
        m = TITLE_RE.match(cell)
        if m:
            no, seq, source, column = m.groups()
            j, text = next_text(i)
            _, first_row = next_text(j)
            questions.append({
                "no": no, "seq": seq.strip(), "source": source.strip(),
                "column": column.strip(), "text": text, "multi": False,
                "free_text": first_row.lower().startswith("free text"),
            })
        elif cell.lower().startswith("multi-select question") and questions:
            questions[-1]["multi"] = True
    return questions

questions = load_questions(QUESTION_FILE, QUESTION_SHEET)
excel_cols = {q["column"].lower() for q in questions}

print(f"Found {len(questions)} questions in the Excel")


# ---------- 2) DuckDB setup and filtering ----------
con = duckdb.connect()
key = qident(JOIN_KEY)

con.execute(f"""
    CREATE TEMP TABLE main_ids AS
    SELECT DISTINCT CAST({key} AS VARCHAR) AS _id
    FROM read_parquet({qpath(TABLES[MAIN_TABLE])})
    WHERE TRIM(CAST({qident(FILTER_COL)} AS VARCHAR)) = '{FILTER_VALUE}'
""")
print("Surveys with ready_for_survey = Yes:",
      con.execute("SELECT COUNT(*) FROM main_ids").fetchone()[0])

for name, path in TABLES.items():
    con.execute(f"""
        CREATE OR REPLACE TEMP VIEW {name} AS
        SELECT * FROM read_parquet({qpath(path)})
        WHERE CAST({key} AS VARCHAR) IN (SELECT _id FROM main_ids)
    """)

schema = {
    name: [r[0] for r in con.execute(f"DESCRIBE {name}").fetchall()]
    for name in TABLES
}

# Valid (id, member) pairs from the filtered family table
fam_mem = qident(find_col(schema[FAMILY_TABLE], MEMBER_KEY, FAMILY_TABLE))
con.execute(f"""
    CREATE TEMP TABLE family_keys AS
    SELECT DISTINCT CAST({key} AS VARCHAR) AS _id, CAST({fam_mem} AS VARCHAR) AS _m
    FROM {FAMILY_TABLE}
""")

SUB_LOOKUP = {k.lower(): v for k, v in SUB_TABLES.items()}


# ---------- 3) Build _base (_id, _mid, opt) for one question ----------
def base_from_column(table, col):
    c = qident(col)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE _base AS
        SELECT _id, ROW_NUMBER() OVER () AS _mid, opt FROM (
            SELECT CAST({key} AS VARCHAR) AS _id, TRIM(CAST({c} AS VARCHAR)) AS opt
            FROM {table}
        )
        WHERE opt IS NOT NULL AND opt <> ''
    """)

def base_from_sub(question_col, spec):
    path = qpath(spec["file"])
    where = Path(spec["file"]).name
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet({path})").fetchall()]

    s_id = qident(find_col(cols, JOIN_KEY, where))
    key_cols = {JOIN_KEY.lower(), MEMBER_KEY.lower()}

    # option column
    if SUB_VALUE_COL:
        vcol = find_col(cols, SUB_VALUE_COL, where)
    else:
        others = [c for c in cols if c.lower() not in key_cols]
        exact = [c for c in others if c.lower() == question_col.lower()]
        if exact:
            vcol = exact[0]
        elif len(others) == 1:
            vcol = others[0]
        else:
            raise QuestionError(f"Can't tell the option column in {where}. "
                                f"Set SUB_VALUE_COL. Columns: {', '.join(cols)}")
    v = qident(vcol)

    if spec["level"] == "family":
        s_mem = qident(find_col(cols, MEMBER_KEY, where))
        sql = f"""
            SELECT CAST(s.{s_id} AS VARCHAR) AS _id,
                   CAST(s.{s_id} AS VARCHAR) || '|' || CAST(s.{s_mem} AS VARCHAR) AS _mid,
                   TRIM(CAST(s.{v} AS VARCHAR)) AS opt
            FROM read_parquet({path}) s
            JOIN family_keys f
              ON CAST(s.{s_id} AS VARCHAR) = f._id
             AND CAST(s.{s_mem} AS VARCHAR) = f._m
        """
    else:
        sql = f"""
            SELECT CAST(s.{s_id} AS VARCHAR) AS _id,
                   CAST(s.{s_id} AS VARCHAR) AS _mid,
                   TRIM(CAST(s.{v} AS VARCHAR)) AS opt
            FROM read_parquet({path}) s
            WHERE CAST(s.{s_id} AS VARCHAR) IN (SELECT _id FROM main_ids)
        """
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE _base AS
        SELECT * FROM ({sql}) WHERE opt IS NOT NULL AND opt <> ''
    """)

def prepare(q):
    """Builds _base; returns (level, multi) where level is 'main' or 'child'."""
    if match_key(q["text"], [TOTAL_INCOME_Q]):          # <-- new
        build_total_income()                            # <-- new
        return "main", False                            # <-- new
    sub = SUB_LOOKUP.get(q["column"].lower())
    if sub:
        if not Path(sub["file"]).exists():
            raise QuestionError(f"Sub-table file not found: {sub['file']}")
        base_from_sub(q["column"], sub)
        return ("main" if sub["level"] == "main" else "child"), True

    table = SOURCE_TO_TABLE.get(q["source"].lower())
    if table is None:
        raise QuestionError(f"Unknown source '{q['source']}' - add it to SOURCE_TO_TABLE")
    col = find_col(schema[table], q["column"], f"{table} parquet")
    base_from_column(table, col)
    if q["multi"]:
        problems.append((q["column"], "marked multi-select in Excel but has no sub-table"))
    return ("main" if table == MAIN_TABLE else "child"), False

import difflib, math

NUM_RE = r"\d+(?:\.\d+)?"
MULTIPLIERS = [(r"crores?|\bcr\b", 1e7), (r"lakhs?|lacs?|\blac\b", 1e5),
               (r"thousand|\bk\b", 1e3)]
TIME_UNITS = r"year|month|week|day|hour|min"

def _clean(text):
    return (str(text).lower().replace(",", "").replace("₹", "")
            .replace("–", "-").replace("—", "-").strip())

def _plain_float(s):
    try:
        return float(s)
    except ValueError:
        return None

def to_number(text):
    s = _clean(text)
    x = _plain_float(s)
    if x is not None:
        return x
    nums = re.findall(NUM_RE, s)
    if len(nums) != 1:
        return None
    x = float(nums[0])
    for pat, mult in MULTIPLIERS:
        if re.search(pat, s):
            return x * mult
    return x

def to_land(text, target):
    """Land size in the target unit. A number with no unit is taken as already in the target unit."""
    s = _clean(text)
    x = _plain_float(s)
    if x is not None:
        return x
    nums = re.findall(NUM_RE, s)
    units = [(pat, per) for pat, per in LAND_UNITS if re.search(pat, s)]
    acres = None
    if len(nums) == 1:
        if not units:
            return float(nums[0])
        if len(units) == 1:
            acres = float(nums[0]) / units[0][1]
    if acres is None:                       # "1 acre 4 kanal"
        total, pairs = 0.0, 0
        for pat, per in LAND_UNITS:
            for m in re.finditer(rf"({NUM_RE})\s*[\(\-:]?\s*(?:{pat})", s):
                total += float(m.group(1)) / per
                pairs += 1
        if not pairs or pairs != len(nums):
            return None
        acres = total
    return acres * TARGET_PER_ACRE[target]

def parse_label(label):
    """'3 - 4' -> (4, True); 'Less than 6' -> (6, False); 'Above 100' -> (inf, True).
    Returns (upper, upper_inclusive, lower) or None for text-only labels like "Don't Know"."""
    s = _clean(label)
    if re.search(r"almost|approx|about|don'?t know", s):
        return None
    nums = [float(n) for n in re.findall(NUM_RE, s)]
    if len(nums) == 1 and re.search(r"less than|below|under", s):
        return (nums[0], False, 0.0)
    if len(nums) == 1 and re.search(r"more than|above|>|\+|or more", s):
        return (math.inf, True, nums[0])
    if len(nums) == 2 and re.search(r"\bto\b|-", s):
        return (nums[1], True, nums[0])
    if len(nums) == 1:
        return (nums[0], True, nums[0])
    return None

def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())

def make_spec(key, cfg):
    labels = cfg["bands"]
    parsed = {lbl: parse_label(lbl) for lbl in labels}
    units = {u for lbl in labels for u in re.findall(TIME_UNITS, lbl.lower())}
    # mixed units (months + years, mins + hours) -> answers are matched by text only
    numeric = len(units) <= 1 and any(p for p in parsed.values())
    ranges = sorted(((p[0], p[1], lbl) for lbl, p in parsed.items() if p),
                    key=lambda r: (r[0], r[1]))
    lows = [p[2] for p in parsed.values() if p]
    land = cfg.get("land")
    return {
        "key": key, "labels": labels, "numeric": numeric, "ranges": ranges,
        "min": min(lows) if lows else 0,
        "text_map": {_norm(l): l for l in labels},
        "exact_map": {l.strip().lower(): l for l in labels},
        "parse": (lambda v, t=land: to_land(v, t)) if land else to_number,
    }

BAND_SPECS = {k: make_spec(k, v) for k, v in BAND_QUESTIONS.items()}
_Q_INDEX = {re.sub(r"[^a-z0-9]+", " ", k.lower()).strip(): k for k in BAND_SPECS}
used_band_keys = set()

def find_band_spec(q):
    col = q["column"].lower()
    for c, key in BAND_COLUMN_OVERRIDES.items():
        if c.lower() == col:
            return BAND_SPECS[key]
    t = re.sub(r"[^a-z0-9]+", " ", q["text"].lower()).strip()
    if t in _Q_INDEX:
        return BAND_SPECS[_Q_INDEX[t]]
    inside = [k for k in _Q_INDEX if k in t or t in k]
    if inside:
        return BAND_SPECS[_Q_INDEX[max(inside, key=len)]]
    close = difflib.get_close_matches(t, list(_Q_INDEX), n=1, cutoff=0.85)
    return BAND_SPECS[_Q_INDEX[close[0]]] if close else None

def assign_band(value, spec):
    v = str(value).strip()
    if v.lower() in spec["exact_map"]:
        return spec["exact_map"][v.lower()]
    if re.search(r"[a-z]", v.lower()) and _norm(v) in spec["text_map"]:
        return spec["text_map"][_norm(v)]
    if not spec["numeric"]:
        return OTHER_LABEL
    x = spec["parse"](v)
    if x is None:
        return INVALID_LABEL
    if x < spec["min"]:
        return OUT_LABEL
    for hi, incl, label in spec["ranges"]:
        if x < hi or (incl and x == hi):
            return label
    return OUT_LABEL

def apply_bands(q, multi):
    """Replaces opt in _base with band labels. Returns band order, or None if not banded."""
    spec = find_band_spec(q)
    if not spec:
        return None
    if multi:
        print(f"    [band] {q['column']}: skipped - multi-select")
        return None

    df = con.execute("SELECT _id, _mid, opt FROM _base").df()
    raw = df["opt"].astype(str)
    df["opt"] = [assign_band(v, spec) for v in raw]

    bad = df["opt"].isin([INVALID_LABEL, OTHER_LABEL, OUT_LABEL])
    matched = 1 - bad.mean() if len(df) else 1
    mode = "numeric" if spec["numeric"] else "text"
    print(f"    [band] {q['column']} -> '{spec['key'][:60]}' ({mode}, {matched:.0%} matched)")
    if bad.any():
        problems.append((q["column"], f"{bad.sum()} answers not in any band, "
                                      f"e.g. {', '.join(raw[bad].unique()[:5])}"))

    con.register("_banded_df", df)
    con.execute("CREATE OR REPLACE TEMP TABLE _base AS SELECT * FROM _banded_df")
    con.unregister("_banded_df")
    used_band_keys.add(spec["key"])
    banded_log.append((q["column"], spec["key"], mode, matched))
    return spec["labels"]

# ---------- text matching helper ----------
def _qkey(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()

def match_key(text, keys):
    idx = {_qkey(k): k for k in keys}
    t = _qkey(text)
    if t in idx:
        return idx[t]
    inside = [k for k in idx if k in t or t in k]
    if inside:
        return idx[max(inside, key=len)]
    close = difflib.get_close_matches(t, list(idx), n=1, cutoff=0.85)
    return idx[close[0]] if close else None

def replace_base(select_sql):
    con.execute(f"CREATE OR REPLACE TEMP TABLE _base_new AS {select_sql}")
    con.execute("DROP TABLE _base")
    con.execute("ALTER TABLE _base_new RENAME TO _base")


# ---------- option cleanup: spaces, case, sub-caste spellings ----------
def _letters(s):
    return re.sub(r"[^a-z]", "", str(s).lower())

PART_TO_GROUP, WORDS_OF_GROUP = {}, {}
for g in SUB_CASTE_GROUPS:
    parts = [p.strip() for p in g.split(",") if p.strip()]
    canon = ", ".join(parts)
    for p in parts:
        PART_TO_GROUP[_letters(p)] = canon
    PART_TO_GROUP[_letters(canon)] = canon
    WORDS_OF_GROUP[canon] = {_letters(w) for p in parts for w in p.split()}

def alias_for(value):
    v = str(value)
    whole = _letters(v)
    if whole in PART_TO_GROUP:
        return PART_TO_GROUP[whole]
    # "Ramdasi / Ravidasi", "Ravidasia,Ramdasi" -> every piece must belong to the same group
    pieces = [_letters(p) for p in re.split(r"[,/;&|]|\band\b", v) if _letters(p)]
    groups = {PART_TO_GROUP.get(p) for p in pieces}
    if pieces and len(groups) == 1 and None not in groups:
        return groups.pop()
    # "Mazhabi Sikh" written without a comma, "Ramdasi Ravidasi"
    words = [_letters(w) for w in v.split() if _letters(w)]
    for canon, wset in WORDS_OF_GROUP.items():
        if words and all(w in wset for w in words) and any(w in PART_TO_GROUP for w in words):
            return canon
    return None

def clean_options(q):
    # 1) trim, single spaces, ", " after commas; 2) merge case variants (most common spelling wins)
    replace_base(r"""
        WITH c AS (
            SELECT _id, _mid,
                   regexp_replace(regexp_replace(trim(opt), '\s+', ' ', 'g'),
                                  '\s*,\s*([A-Za-z])', ', \1', 'g') AS opt
            FROM _base),
        d AS (SELECT lower(opt) AS k, mode(opt) AS disp FROM c GROUP BY 1)
        SELECT c._id, c._mid, d.disp AS opt FROM c JOIN d ON lower(c.opt) = d.k
    """)

    # 3) sub-caste spellings -> one option
    if re.search(ALIAS_PATTERN, q["column"].lower()) or re.search(ALIAS_PATTERN, q["text"].lower()):
        opts = [r[0] for r in con.execute("SELECT DISTINCT opt FROM _base").fetchall()]
        m = pd.DataFrame([(o, alias_for(o)) for o in opts], columns=["opt", "canon"]).dropna()
        m = m[m["opt"] != m["canon"]]
        if len(m):
            con.register("_alias_df", m)
            replace_base("""
                SELECT b._id, b._mid, COALESCE(a.canon, b.opt) AS opt
                FROM _base b LEFT JOIN _alias_df a ON b.opt = a.opt
            """)
            con.unregister("_alias_df")
            print(f"    [merge] {q['column']}: {len(m)} spellings merged into sub-caste groups")


# ---------- total household income ----------
def build_total_income():
    """_base = one row per household: sum of members' income + other-source income."""
    parts = []
    for qtext in (MEMBER_INCOME_Q, OTHER_INCOME_Q):
        src = next((qq for qq in questions
                    if not match_key(qq["text"], [TOTAL_INCOME_Q])
                    and match_key(qq["text"], [qtext])), None)
        if src is None:
            raise QuestionError(f"Can't find '{qtext}' in the Excel to build total income")
        table = SOURCE_TO_TABLE.get(src["source"].lower())
        col = find_col(schema[table], src["column"], f"{table} parquet")
        df = con.execute(f"""
            SELECT CAST({key} AS VARCHAR) AS _id, TRIM(CAST({qident(col)} AS VARCHAR)) AS v
            FROM {table} WHERE {qident(col)} IS NOT NULL
        """).df()
        df["x"] = [to_number(v) for v in df["v"]]
        bad = df["x"].isna().sum()
        if bad:
            problems.append((TOTAL_INCOME_Q[:40], f"{bad} unreadable values in {col} ignored"))
        parts.append(df.dropna(subset=["x"]).groupby("_id")["x"].sum().rename(col))
        print(f"    [total income] using {table}.{col}")

    total = pd.concat(parts, axis=1).fillna(0).sum(axis=1)   # missing part counts as 0
    out = pd.DataFrame({"_id": total.index.astype(str),
                        "_mid": total.index.astype(str),
                        "opt": [f"{x:.2f}" for x in total.values]})
    con.register("_total_df", out)
    con.execute("CREATE OR REPLACE TEMP TABLE _base AS SELECT * FROM _total_df")
    con.unregister("_total_df")

# ---------- 4) Excel writer ----------
wb = Workbook()
ws = wb.active
ws.title = QUESTION_SHEET

BOLD       = Font(bold=True)
TITLE_FILL = PatternFill("solid", fgColor="FFF2CC")
HEAD_FILL  = PatternFill("solid", fgColor="DDEBF7")
PCT_FMT    = "0.00%"
row_no = 0

def put(values=(), style=None, pct_cols=()):
    global row_no
    row_no += 1
    for j, val in enumerate(values, start=1):
        cell = ws.cell(row=row_no, column=j, value=val)
        if style == "title":
            cell.font, cell.fill = BOLD, TITLE_FILL
        elif style == "header":
            cell.font, cell.fill = BOLD, HEAD_FILL
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        elif style == "total":
            cell.font = BOLD
        if j in pct_cols and isinstance(val, (int, float)):
            cell.number_format = PCT_FMT

MULTI_NOTE = "Multi-select question: % = share of respondents, so the percentages can exceed 100%."
H_MAIN_SINGLE = ["Count", "Percentage"]
H_MAIN_MULTI  = ["Count", "N_count", "Percentage"]
H_CHILD_SINGLE = ["Unique ID Count", "% of the Total", "Member Count", "% of the Total Member Count"]
H_CHILD_MULTI  = ["Unique ID Count", "% of the Total", "Member Count", "N_count", "% of the Total Member Count"]


# ---------- 5) Process every question ----------
problems = []

for q in questions:
    put([f"Table {q['no']} (Seq {q['seq']})  |  Question From {q['source']}  |  {q['column']}"], "title")

    try:
        level, multi = prepare(q)
        band_order = apply_bands(q, multi)  # <-- was apply_bands(q["column"])
        if not band_order:  # <-- new
            clean_options(q)
    except QuestionError as e:
        put([q["text"]], "header")
        put([str(e)])
        put()
        problems.append((q["column"], str(e)))
        print(f"  ! {q['column']}: {e}")
        continue

    n_ids, n_mem = con.execute(
        "SELECT COUNT(DISTINCT _id), COUNT(DISTINCT _mid) FROM _base").fetchone()
    rows = con.execute("""
        SELECT opt, COUNT(DISTINCT _id) AS ids, COUNT(DISTINCT _mid) AS mem
        FROM _base GROUP BY opt
        ORDER BY mem DESC, ids DESC, opt
    """).fetchall()

    if band_order:
        got = {r[0]: r for r in rows}
        rows = [got.get(lbl, (lbl, 0, 0)) for lbl in band_order] + \
               [got[x] for x in (OUT_LABEL, INVALID_LABEL) if x in got]

    # ---- free text / too many values ----
    if not band_order and (q["free_text"] or len(rows) > MAX_OPTIONS):
        label = f"Free text / identifier ({len(rows):,} distinct values) - not tabulated"
        if level == "main":
            put([q["text"]] + H_MAIN_MULTI, "header")
            put([label, n_mem, n_mem, 1.0], pct_cols=(4,))
        else:
            put([q["text"]] + H_CHILD_SINGLE, "header")
            put([label, n_ids, 1.0, n_mem, 1.0], pct_cols=(3, 5))
        if not q["free_text"]:
            problems.append((q["column"], f"{len(rows)} distinct values - written as free text"))
        put()
        continue

    # ---- main table ----
    if level == "main" and not multi:
        put([q["text"]] + H_MAIN_SINGLE, "header")
        for opt, ids, mem in rows:
            put([opt, mem, frac(mem, n_mem)], pct_cols=(3,))
        put(["Total", n_mem, 1.0 if n_mem else 0], "total", pct_cols=(3,))

    elif level == "main" and multi:
        put([q["text"]] + H_MAIN_MULTI, "header")
        for opt, ids, mem in rows:
            put([opt, ids, n_ids, frac(ids, n_ids)], pct_cols=(4,))
        put([MULTI_NOTE])

    # ---- family / loan / migration ----
    elif not multi:
        put([q["text"]] + H_CHILD_SINGLE, "header")
        for opt, ids, mem in rows:
            put([opt, ids, frac(ids, n_ids), mem, frac(mem, n_mem)], pct_cols=(3, 5))
        put(["Total", n_ids, 1.0 if n_ids else 0, n_mem, 1.0 if n_mem else 0],
            "total", pct_cols=(3, 5))

    else:
        put([q["text"]] + H_CHILD_MULTI, "header")
        for opt, ids, mem in rows:
            put([opt, ids, frac(ids, n_ids), mem, n_mem, frac(mem, n_mem)], pct_cols=(3, 6))
        put([MULTI_NOTE])

    put()   # blank row between tables
    print(f"  ok  Table {q['no']:>3}  {q['column']}  ({len(rows)} options)")

ws.column_dimensions["A"].width = 70
for letter in "BCDEF":
    ws.column_dimensions[letter].width = 18

wb.save(OUTPUT_XLSX)
print(f"\nSaved: {OUTPUT_XLSX}")

if problems:
    print("\nCheck these:")
    for col, why in problems:
        print(f"  - {col}: {why}")

print("\nBanded questions:")
for col, key, mode, matched in banded_log:
    print(f"  - {col:40s} {mode:8s} {matched:6.0%}  <- {key[:60]}")

missing = [k for k in BAND_SPECS if k not in used_band_keys]
if missing:
    print("\nBand questions NOT found in the Excel (check wording, or use BAND_COLUMN_OVERRIDES):")
    for k in missing:
        print(f"  - {k}")
