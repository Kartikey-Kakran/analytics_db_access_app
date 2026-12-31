"""
Farmer members + member 1 of land-owning households with no farmer.

Install:  pip install duckdb
Run:      python farmer_or_land.py
"""
from pathlib import Path

import duckdb

# ---------------- EDIT THESE ----------------
BASE = "/Users/abcom/Downloads/my_work/CP data Duck DB"
MAIN = f"{BASE}/full_replica_data/survey_data_CP_2026_rep_all.parquet"
FAMILY = f"{BASE}/full_replica_data/family_details_rep_all.parquet"
LAND = f"{BASE}/sub_table_replica/sub_table_land_type_all.parquet"

OCCUPATIONS = ["Farmer", "Agricultural Labour"]
LAND_TYPES = ["Agriculture (Owned)"]
LAND_MEMBER = 1     # member to pick for land-only households

OUT_CSV = f"{BASE}/outputs/outlier_agri/farmer_or_land.csv"
# --------------------------------------------


def lit(text):
    return "'" + str(text).replace("'", "''") + "'"


occupations = ", ".join(map(lit, OCCUPATIONS))
land_types = ", ".join(map(lit, LAND_TYPES))

con = duckdb.connect()

# Family members of ready households, marked farmer or not
con.execute(f"""
    CREATE TEMP TABLE fam AS
    SELECT DISTINCT
        CAST(fm.id AS VARCHAR) AS id,
        fm.member_index,
        fm.family_occupation_member,
        fm.family_previous_occupation,
        coalesce(
            fm.family_occupation_member IN ({occupations})
            OR fm.family_previous_occupation IN ({occupations}),
            false) AS is_farmer
    FROM read_parquet({lit(FAMILY)}) fm
    WHERE CAST(fm.id AS VARCHAR) IN (
        SELECT CAST(id AS VARCHAR)
        FROM read_parquet({lit(MAIN)})
        WHERE ready_for_survey = 'Yes'
    )
""")

# Households with the land type and no farmer member
con.execute(f"""
    CREATE TEMP TABLE land_only AS
    SELECT DISTINCT id FROM fam
    WHERE id IN (
        SELECT CAST(id AS VARCHAR)
        FROM read_parquet({lit(LAND)})
        WHERE land_type IN ({land_types})
    )
    AND id NOT IN (SELECT id FROM fam WHERE is_farmer)
""")

con.execute(f"""
    CREATE TEMP TABLE result AS
    SELECT
        id, member_index,
        family_occupation_member, family_previous_occupation,
        CASE WHEN is_farmer THEN 'occupation' ELSE 'land owned' END AS reason
    FROM fam
    WHERE is_farmer
       OR (TRY_CAST(member_index AS DOUBLE) = {LAND_MEMBER}
           AND id IN (SELECT id FROM land_only))
""")

Path(OUT_CSV).parent.mkdir(parents=True, exist_ok=True)
con.execute(f"""
    COPY (SELECT * FROM result ORDER BY id, TRY_CAST(member_index AS DOUBLE))
    TO {lit(OUT_CSV)} (HEADER, DELIMITER ',')
""")

for reason, ids, rows in con.execute("""
    SELECT reason, count(DISTINCT id), count(*)
    FROM result GROUP BY reason ORDER BY reason
""").fetchall():
    print(f"{reason}: ids={ids:,}  members={rows:,}")

missing = con.execute("""
    SELECT count(*) FROM land_only
    WHERE id NOT IN (SELECT id FROM result)
""").fetchone()[0]
print(f"Land-only ids with no member_index {LAND_MEMBER} (not in output): {missing:,}")
print(f"Saved {OUT_CSV}")