from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
import re
import time

import duckdb
import xlsxwriter

# ---- Paths (edit if needed) ----
BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data")
FAMILY = BASE / "family_details_rep_all.parquet"
SURVEY = BASE / "survey_data_CP_2026_rep_all.parquet"
BOOTH_MAP = BASE / "booth_mapping.parquet"
OUTPUT_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/assembly_wise_excel_new")
TEMP_PARQUET = OUTPUT_DIR / "_temp_result.parquet"

START_DATE = "2026-05-05"
SHEET_MAX_ROWS = 500_000      # 5 lakh rows per sheet
MAX_COL_WIDTH = 50
WIDTH_SAMPLE_ROWS = 10_000    # rows sampled to size columns
MAX_WORKERS = max(1, (os.cpu_count() or 2) - 1)   # lower this if RAM runs out


def safe_filename(name, default="Unknown"):
    if name is None:
        return default
    name = re.sub(r"[^\w\s-]", "_", str(name)).strip()
    return re.sub(r"\s+", "_", name) or default


def write_excel(df, path):
    wb = xlsxwriter.Workbook(str(path), {
        "constant_memory": True,
        "strings_to_urls": False,
        "nan_inf_to_errors": True,
    })
    header_fmt = wb.add_format({
        "bold": True, "font_color": "#FFFFFF", "bg_color": "#1F4E78",
        "border": 1, "align": "center", "valign": "vcenter", "text_wrap": True,
    })

    cols = list(df.columns)

    sample = df.head(WIDTH_SAMPLE_ROWS)
    widths = []
    for col in cols:
        longest = sample[col].astype(str).str.len().max() if len(sample) else 0
        widths.append(min(max(len(col), int(longest)) + 2, MAX_COL_WIDTH))

    n_rows = len(df)
    starts = range(0, max(n_rows, 1), SHEET_MAX_ROWS)
    multi = len(starts) > 1

    for n, start in enumerate(starts, start=1):
        chunk = df.iloc[start:start + SHEET_MAX_ROWS]
        ws = wb.add_worksheet("Data" if not multi else f"Data_{n}")

        for i, w in enumerate(widths):
            ws.set_column(i, i, w)
        ws.set_row(0, 22)
        ws.write_row(0, 0, cols, header_fmt)
        ws.freeze_panes(1, 0)
        ws.autofilter(0, 0, len(chunk), len(cols) - 1)

        rows = chunk.astype(object).where(chunk.notna(), None).values.tolist()
        for r, row in enumerate(rows, start=1):
            ws.write_row(r, 0, row)

    wb.close()
    return len(starts)


def process_assembly(district, assembly):
    t0 = time.time()
    con = duckdb.connect()
    # IS NOT DISTINCT FROM also matches NULL district/assembly
    df = con.execute("""
        SELECT * FROM read_parquet(?)
        WHERE "District" IS NOT DISTINCT FROM ?
          AND "Assembly" IS NOT DISTINCT FROM ?
        ORDER BY "Booth"
    """, [str(TEMP_PARQUET), district, assembly]).df()
    con.close()

    district_dir = OUTPUT_DIR / safe_filename(district, "Unknown_District")
    district_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{safe_filename(assembly, 'Unknown_Assembly')}.xlsx"
    out = district_dir / fname

    rows = len(df)
    unique_ids = df["_id"].nunique()
    sheets = write_excel(df.drop(columns="_id"), out)
    return district, assembly, rows, unique_ids, sheets, f"{district_dir.name}/{fname}", time.time() - t0


def main():
    start_all = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()

    # 1) Run the query once
    t0 = time.time()
    con.execute("""
        CREATE TEMP TABLE result AS
        SELECT fd.id                                     AS "_id",
               bami."disrtictName"                       AS "District",
               bami."assemblyName"                       AS "Assembly",
               bami."boothName"                          AS "Booth",
               fd.family_member_name                     AS "Name",
               CAST(fd.family_contact_number AS VARCHAR) AS "Phone No.",
               fd.family_gender                          AS "Gender",
               fd.family_age                             AS "Age",
               fd.family_religion                        AS "Religion",
               fd.family_caste_category                  AS "Caste Category",
               fd.family_sub_caste                       AS "Sub Caste",
               fd.family_employment_status               AS "Employment Status",
               COALESCE(
                   NULLIF(TRIM(fd.family_occupation_member), ''),
                   NULLIF(TRIM(fd.family_previous_occupation), '')) AS "Occupation"
        FROM read_parquet(?) fd
        INNER JOIN read_parquet(?) sdc  ON fd.id = sdc.id
        INNER JOIN read_parquet(?) bami ON sdc.booth_id = bami.id
        WHERE sdc.ready_for_survey = 'Yes'
          AND sdc.standardized_date >= ?
          AND TRY_CAST(fd.family_age AS INTEGER) >= 17
    """, [str(FAMILY), str(SURVEY), str(BOOTH_MAP), START_DATE])

    # Sorted by District/Assembly so each worker's filter only reads
    # the row groups it needs (much faster with many assemblies)
    temp_path = str(TEMP_PARQUET).replace("'", "''")
    con.execute(f"""
        COPY (SELECT * FROM result ORDER BY "District", "Assembly", "Booth")
        TO '{temp_path}' (FORMAT parquet, ROW_GROUP_SIZE 50000)
    """)

    total = con.execute("SELECT count(*) FROM result").fetchone()[0]
    overall_unique = con.execute('SELECT count(DISTINCT "_id") FROM result').fetchone()[0]
    assemblies = con.execute("""
        SELECT DISTINCT "District", "Assembly" FROM result ORDER BY 1, 2
    """).fetchall()
    n_districts = con.execute('SELECT count(DISTINCT "District") FROM result').fetchone()[0]
    con.close()
    print(f"Query done in {time.time() - t0:.1f}s | {total} rows | "
          f"{n_districts} districts | {len(assemblies)} assemblies")
    print(f"Writing Excel files using {MAX_WORKERS} parallel workers...\n")

    # 2) Write assembly files in parallel
    written_total = 0
    unique_total = 0
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = [pool.submit(process_assembly, d, a) for d, a in assemblies]
        for fut in as_completed(futures):
            district, assembly, rows, unique_ids, sheets, fname, secs = fut.result()
            written_total += rows
            unique_total += unique_ids
            print(f"{district} / {assembly}: {rows} rows | {unique_ids} unique IDs | "
                  f"{sheets} sheet(s) | {secs:.1f}s -> {fname}")

    TEMP_PARQUET.unlink(missing_ok=True)

    print("-" * 50)
    print(f"Districts:              {n_districts}")
    print(f"Assemblies:             {len(assemblies)}")
    print(f"Total rows (query):     {total}")
    print(f"Total rows (written):   {written_total}")
    print(f"Unique IDs (sum):       {unique_total}")
    print(f"Unique IDs (overall):   {overall_unique}")
    if written_total != total:
        print("WARNING: written rows do not match query rows!")
    if unique_total != overall_unique:
        print("NOTE: some IDs appear in more than one assembly.")
    print(f"Total time: {time.time() - start_all:.1f}s")
    print(f"Files saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()