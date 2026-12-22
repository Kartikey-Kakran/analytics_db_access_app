from pathlib import Path
import re
import duckdb

# ---- Paths (edit if needed) ----
BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data")
FAMILY = BASE / "family_details_rep_all.parquet"
SURVEY = BASE / "survey_data_CP_2026_rep_all.parquet"
BOOTH_MAP = BASE / "booth_mapping.parquet"
OUTPUT_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/district_wise_output")

START_DATE = "2026-05-05"


def safe_filename(name):
    # Keep letters (any language), digits, spaces, - and _ ; replace everything else
    name = re.sub(r"[^\w\s-]", "_", str(name)).strip()
    return re.sub(r"\s+", "_", name) or "Unknown"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()

    # Run the query once and keep the result in a temp table
    con.execute("""
        CREATE TEMP TABLE result AS
        SELECT bami."disrtictName"                     AS "District",
               bami."assemblyName"                     AS "Assembly",
               bami."boothName"                        AS "Booth",
               fd.family_member_name                   AS "Name",
               CAST(fd.family_contact_number AS VARCHAR) AS "Phone No.",
               fd.family_gender                        AS "Gender",
               fd.family_age                           AS "Age",
               fd.family_religion                      AS "Religion",
               fd.family_caste_category                AS "Caste Category",
               fd.family_sub_caste                     AS "Sub Caste",
               fd.family_employment_status             AS "Employment Status",
               fd.family_occupation_member             AS "Current Occupation",
               fd.family_previous_occupation           AS "Previous Occupation"
        FROM read_parquet(?) fd
        INNER JOIN read_parquet(?) sdc  ON fd.id = sdc.id
        INNER JOIN read_parquet(?) bami ON sdc.booth_id = bami.id
        WHERE sdc.ready_for_survey = 'Yes'
          AND sdc.standardized_date >= ?
    """, [str(FAMILY), str(SURVEY), str(BOOTH_MAP), START_DATE])

    total = con.execute("SELECT count(*) FROM result").fetchone()[0]
    print(f"Total rows: {total}")

    districts = [r[0] for r in con.execute(
        'SELECT DISTINCT "District" FROM result ORDER BY 1').fetchall()]

    written_total=0

    for district in districts:
        if district is None:
            df = con.execute("""
                SELECT * FROM result WHERE "District" IS NULL
                ORDER BY "Assembly", "Booth"
            """).df()
            fname = "Unknown_District.csv"
        else:
            df = con.execute("""
                SELECT * FROM result WHERE "District" = ?
                ORDER BY "Assembly", "Booth"
            """, [district]).df()
            fname = f"{safe_filename(district)}.csv"

        out = OUTPUT_DIR / fname
        df.to_csv(out, index=False, encoding="utf-8-sig")  # utf-8-sig so Excel shows Hindi text correctly
        written_total += len(df)
        print(f"{district}: {len(df)} rows -> {out.name}")

    print("-" * 40)
    print(f"Districts:            {len(districts)}")
    print(f"Total rows (query):   {total}")
    print(f"Total rows (written): {written_total}")
    if written_total != total:
        print("WARNING: written rows do not match query rows!")
    print(f"Files saved in: {OUTPUT_DIR}")
    con.close()


if __name__ == "__main__":
    main()