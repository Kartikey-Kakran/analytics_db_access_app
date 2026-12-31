"""
Count by district, assembly, booth, religion, caste, subcaste.

Install:  pip install duckdb
Run:      python caste_count.py
"""
import csv
import re
import unicodedata
from pathlib import Path
import subprocess
import duckdb

# ---------------- EDIT THESE ----------------
BASE = "/Users/abcom/Downloads/my_work/CP data Duck DB"
MAIN = f"{BASE}/raw_data_input_files/survey_data_CP_2026_final.parquet"
FAMILY = f"{BASE}/raw_data_input_files/family_details.parquet"   # CHECK
BOOTH = f"/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/booth_mapping.parquet"                               # CHECK
SUBCASTE_LIST = f"/Users/abcom/Downloads/subcaste_183.rtf"   # one subcaste per line, no header

# Columns in booth_mapping
DISTRICT, ASSEMBLY, BOOTH_NAME = "disrtictName", "assemblyName", "boothName"
# Columns in family_details
RELIGION, CASTE, SUBCASTE = "family_religion", "family_caste_category", "family_sub_caste"          # CHECK

COUNT_BY = "members"    # "members" or "households"
ONLY_READY = True       # keep only ready_for_survey = 'Yes'
EXPECTED = 183

# Fix spellings found in the unmatched file: "wrong name": "name in the 183 list"
CORRECTIONS = {
    # "Jatt Sikh": "Jat Sikh",
}
# Exact spelling to show in the output
EXPECTED_NAMES = [
    "Mazhabi,Mazhabi Sikh",
    "Ramdasi,Ravidasi, Ramdasia,Ravidasia",
    "Bauria,Bawaria",
    "Rehgar,Raigar",
    "Batwal,Barwala",
    "Kori, Koli",
    "Barar,Buar,Berar",
    "Dumna,Doom",
    "Marija,Marecha",
    "Gandhila,Gandil,Gondola",
    "Barai,",
    "Bhedkut",
    "Bhedkut,",
    "Ghirath,",
    "Ghumiar,",
    "Kabirpanthi,",
    "Kahar,",
    "Ramgarhia,",
    "Saifi,",
    "Soni,",
    "Turkhan,",
]

OUT_CSV = f"{BASE}/outputs/subcaste data/caste_subcaste_count_updated.csv"
UNMATCHED_CSV = f"{BASE}/outputs/subcaste data/subcaste_unmatched_updated.csv"
# --------------------------------------------

OTHER = "Other"
OTHER_RE = re.compile(
    r'^(others?|ਹੋਰ|अन्य)'
    r'(\s*\([^)]*\).*|\s*[-:–—].*|\s+((pls|please)\.?\s+)?specify.*)?$',
    re.IGNORECASE,
)


def lit(text):
    return "'" + str(text).replace("'", "''") + "'"


def ident(name):
    return '"' + name.replace('"', '""') + '"'


def sql_id(col):
    """Id as text, so that 123 and 123.0 still join."""
    return f"regexp_replace(trim(CAST({col} AS VARCHAR)), '\\.0$', '')"


def sql_text(col):
    return f"nullif(trim(CAST({col} AS VARCHAR)), '')"


def clean(value):
    """Tidy spaces, turn blanks into None and 'Other (specify)' into 'Other'."""
    if value is None:
        return None
    text = " ".join(unicodedata.normalize("NFKC", str(value)).split())
    if text.lower() in ("", "null", "none", "nan"):
        return None
    return OTHER if OTHER_RE.match(text) else text

def key(text):
    """Match ignoring upper/lower case and spaces around commas."""
    return re.sub(r"\s*,\s*", ",", text).strip().casefold()


def save_csv(path, header, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"Saved {path}")


if COUNT_BY not in ("members", "households"):
    raise SystemExit("COUNT_BY must be 'members' or 'households'")

# ---- Load the approved subcaste list ----
allowed = {}
# for line in Path(SUBCASTE_LIST).read_text(encoding="utf-8-sig").splitlines():
if SUBCASTE_LIST.lower().endswith(".rtf"):
    list_text = subprocess.run(
        ["textutil", "-convert", "txt", "-encoding", "UTF-8", "-stdout", SUBCASTE_LIST],
        check=True, capture_output=True,
    ).stdout.decode("utf-8-sig")
else:
    list_text = Path(SUBCASTE_LIST).read_text(encoding="utf-8-sig")

for line in list_text.splitlines():
    name = clean(line.strip().strip('"'))
    if name:
        allowed.setdefault(key(name), name)

print(f"Subcastes in list: {len(allowed)} (expected {EXPECTED})")
if len(allowed) != EXPECTED:
    print("  WARNING: list does not have the expected number of unique names")
if key(OTHER) not in allowed:
    print("  WARNING: 'Other' is not in the list, so it will be an extra value")
    allowed[key(OTHER)] = OTHER

for name in EXPECTED_NAMES:
    if key(name) in allowed:
        allowed[key(name)] = name
    else:
        print(f"  WARNING: expected name is not in the 183 list: {name}")

corrections = {}
for wrong, right in CORRECTIONS.items():
    if key(clean(right)) not in allowed:
        raise SystemExit(f"Correction target not in subcaste list: {right}")
    corrections[key(clean(wrong))] = key(clean(right))

# ---- Check the columns ----
con = duckdb.connect()


def check_columns(path, needed):
    found = [r[0] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet({lit(path)})").fetchall()]
    missing = [c for c in needed if c.lower() not in {f.lower() for f in found}]
    if missing:
        raise SystemExit(f"Columns not found in {path}: {missing}\n"
                         "Available columns:\n  " + "\n  ".join(found))


check_columns(MAIN, ["id", "booth_id"] + (["ready_for_survey"] if ONLY_READY else []))
check_columns(BOOTH, ["id", DISTRICT, ASSEMBLY, BOOTH_NAME])
check_columns(FAMILY, ["id", "member_index", RELIGION, CASTE, SUBCASTE])

# ---- Load the three files ----
where = "WHERE ready_for_survey = 'Yes'" if ONLY_READY else ""
con.execute(f"""
    CREATE TEMP TABLE main_s AS
    SELECT DISTINCT {sql_id('id')} AS id, {sql_id('booth_id')} AS booth_id
    FROM read_parquet({lit(MAIN)}) {where}
""")
con.execute(f"""
    CREATE TEMP TABLE booth AS
    SELECT DISTINCT {sql_id('id')} AS booth_id,
        {sql_text(ident(DISTRICT))} AS district,
        {sql_text(ident(ASSEMBLY))} AS assembly,
        {sql_text(ident(BOOTH_NAME))} AS booth
    FROM read_parquet({lit(BOOTH)})
""")
con.execute(f"""
    CREATE TEMP TABLE fam AS
    SELECT DISTINCT {sql_id('id')} AS id,
        coalesce(CAST(member_index AS VARCHAR), '') AS member_index,
        CAST({ident(RELIGION)} AS VARCHAR) AS raw_religion,
        CAST({ident(CASTE)} AS VARCHAR) AS raw_caste,
        CAST({ident(SUBCASTE)} AS VARCHAR) AS raw_subcaste
    FROM read_parquet({lit(FAMILY)})
    WHERE {sql_id('id')} IN (SELECT id FROM main_s)
""")

# ---- Apply the caste / subcaste rules to each distinct combination ----
mapping = []
for raw in con.execute(
    "SELECT DISTINCT raw_religion, raw_caste, raw_subcaste FROM fam"
).fetchall():
    religion, caste, subcaste = map(clean, raw)
    religion = religion or OTHER
    caste = caste or OTHER
    unmatched = None
    if caste == OTHER or subcaste is None:
        subcaste = OTHER
    else:
        k = corrections.get(key(subcaste), key(subcaste))
        if k in allowed:
            subcaste = allowed[k]
        else:
            unmatched, subcaste = subcaste, OTHER
    mapping.append((*raw, religion, caste, subcaste, unmatched))

if not mapping:
    raise SystemExit("No family rows matched the main file. Check the id columns.")

con.execute("""
    CREATE TEMP TABLE map (
        raw_religion VARCHAR, raw_caste VARCHAR, raw_subcaste VARCHAR,
        religion VARCHAR, caste VARCHAR, subcaste VARCHAR, unmatched VARCHAR)
""")
con.execute(
    "INSERT INTO map SELECT " + ", ".join(["unnest(?::VARCHAR[])"] * 7),
    [list(col) for col in zip(*mapping)],
)

# ---- Join everything ----
con.execute("""
    CREATE TEMP TABLE joined AS
    SELECT f.id, f.id || '|' || f.member_index AS member_id,
        b.booth_id AS matched_booth, b.district, b.assembly, b.booth,
        m.religion, m.caste, m.subcaste, m.unmatched
    FROM fam f
    JOIN main_s s ON s.id = f.id
    LEFT JOIN booth b ON b.booth_id = s.booth_id
    JOIN map m
      ON  m.raw_religion IS NOT DISTINCT FROM f.raw_religion
      AND m.raw_caste    IS NOT DISTINCT FROM f.raw_caste
      AND m.raw_subcaste IS NOT DISTINCT FROM f.raw_subcaste
""")

unit = "member_id" if COUNT_BY == "members" else "id"
result = con.execute(f"""
    SELECT district, assembly, booth, religion, caste, subcaste,
           count(DISTINCT {unit}) AS n
    FROM joined GROUP BY ALL
    ORDER BY district, assembly, booth, religion, caste, subcaste
""").fetchall()
unmatched_rows = con.execute(f"""
    SELECT caste, unmatched, count(DISTINCT {unit}) AS n
    FROM joined WHERE unmatched IS NOT NULL
    GROUP BY ALL ORDER BY n DESC
""").fetchall()

# ---- Checks ----
def one(sql):
    return con.execute(sql).fetchone()[0]


print(f"\nSurveys in main: {one('SELECT count(DISTINCT id) FROM main_s'):,}")
print("Surveys with no family rows (not in output): "
      f"{one('SELECT count(DISTINCT id) FROM main_s WHERE id NOT IN (SELECT id FROM fam)'):,}")
print("Surveys with no booth match (blank district/assembly/booth): "
      f"{one('SELECT count(DISTINCT id) FROM joined WHERE matched_booth IS NULL'):,}")
print("Booth ids with more than one name/district/assembly: "
      f"{one('SELECT count(*) FROM (SELECT booth_id FROM booth GROUP BY 1 HAVING count(*) > 1)'):,}")
print(f"Members: {one('SELECT count(DISTINCT member_id) FROM joined'):,}  "
      # f"with blank caste: {one('SELECT count(DISTINCT member_id) FROM joined WHERE caste IS NULL'):,}")
      f"with caste Other: {one('SELECT count(DISTINCT member_id) FROM joined WHERE caste = $$Other$$'):,}")
print(f"Unique {COUNT_BY}: {one(f'SELECT count(DISTINCT {unit}) FROM joined'):,}  "
      f"sum of count column: {sum(r[-1] for r in result):,}")
print(f"Unique subcastes in output: {len({r[5] for r in result})}")
print(f"Caste + subcaste pairs not in list, set to Other: {len(unmatched_rows):,}\n")

save_csv(OUT_CSV, ["district", "assembly", "booth", "religion", "caste",
                   "subcaste", "count"], result)
save_csv(UNMATCHED_CSV, ["caste", "subcaste", "count"], unmatched_rows)