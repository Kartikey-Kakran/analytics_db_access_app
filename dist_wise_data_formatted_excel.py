# from pathlib import Path
# import re
# import duckdb
# import pandas as pd
#
# # ---- Paths (edit if needed) ----
# BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data")
# FAMILY = BASE / "family_details_rep_all.parquet"
# SURVEY = BASE / "survey_data_CP_2026_rep_all.parquet"
# BOOTH_MAP = BASE / "booth_mapping.parquet"
# OUTPUT_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/district_wise_output_excel")
#
# START_DATE = "2026-05-05"
# SHEET_MAX_ROWS = 500_000   # 5 lakh rows per sheet
# MAX_COL_WIDTH = 50
#
#
# def safe_filename(name):
#     name = re.sub(r"[^\w\s-]", "_", str(name)).strip()
#     return re.sub(r"\s+", "_", name) or "Unknown"
#
#
# def write_excel(df, path):
#     with pd.ExcelWriter(
#         path,
#         engine="xlsxwriter",
#         engine_kwargs={"options": {"strings_to_urls": False}},
#     ) as writer:
#         wb = writer.book
#         header_fmt = wb.add_format({
#             "bold": True, "font_color": "#FFFFFF", "bg_color": "#1F4E78",
#             "border": 1, "align": "center", "valign": "vcenter", "text_wrap": True,
#         })
#
#         # Split into sheets of 5 lakh rows each
#         chunks = [df.iloc[i:i + SHEET_MAX_ROWS] for i in range(0, max(len(df), 1), SHEET_MAX_ROWS)]
#
#         for n, chunk in enumerate(chunks, start=1):
#             sheet = "Data" if len(chunks) == 1 else f"Data_{n}"
#             chunk.to_excel(writer, sheet_name=sheet, index=False, startrow=1, header=False)
#             ws = writer.sheets[sheet]
#
#             # Header: bold, coloured, taller row
#             for col_idx, col in enumerate(chunk.columns):
#                 ws.write(0, col_idx, col, header_fmt)
#             ws.set_row(0, 22)
#
#             # Column widths based on the longest value, capped
#             for col_idx, col in enumerate(chunk.columns):
#                 longest = chunk[col].astype(str).str.len().max() if len(chunk) else 0
#                 width = min(max(len(col), longest) + 2, MAX_COL_WIDTH)
#                 ws.set_column(col_idx, col_idx, width)
#
#             # Freeze header row and add filter dropdowns
#             ws.freeze_panes(1, 0)
#             ws.autofilter(0, 0, len(chunk), len(chunk.columns) - 1)
#
#     return len(chunks)
#
#
# def main():
#     OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
#     con = duckdb.connect()
#
#     # Run the query once and keep the result in a temp table
#     con.execute("""
#         CREATE TEMP TABLE result AS
#         SELECT fd.id                                     AS "_id",
#                bami."disrtictName"                       AS "District",
#                bami."assemblyName"                       AS "Assembly",
#                bami."boothName"                          AS "Booth",
#                fd.family_member_name                     AS "Name",
#                CAST(fd.family_contact_number AS VARCHAR) AS "Phone No.",
#                fd.family_gender                          AS "Gender",
#                fd.family_age                             AS "Age",
#                fd.family_religion                        AS "Religion",
#                fd.family_caste_category                  AS "Caste Category",
#                fd.family_sub_caste                       AS "Sub Caste",
#                fd.family_employment_status               AS "Employment Status",
#                fd.family_occupation_member               AS "Current Occupation",
#                fd.family_previous_occupation             AS "Previous Occupation"
#         FROM read_parquet(?) fd
#         INNER JOIN read_parquet(?) sdc  ON fd.id = sdc.id
#         INNER JOIN read_parquet(?) bami ON sdc.booth_id = bami.id
#         WHERE sdc.ready_for_survey = 'Yes'
#           AND sdc.standardized_date >= ?
#     """, [str(FAMILY), str(SURVEY), str(BOOTH_MAP), START_DATE])
#
#     total = con.execute("SELECT count(*) FROM result").fetchone()[0]
#     districts = [r[0] for r in con.execute(
#         'SELECT DISTINCT "District" FROM result ORDER BY 1').fetchall()]
#
#     written_total = 0
#     unique_total = 0
#
#     for district in districts:
#         if district is None:
#             df = con.execute("""
#                 SELECT * FROM result WHERE "District" IS NULL
#                 ORDER BY "Assembly", "Booth"
#             """).df()
#             fname = "Unknown_District.xlsx"
#         else:
#             df = con.execute("""
#                 SELECT * FROM result WHERE "District" = ?
#                 ORDER BY "Assembly", "Booth"
#             """, [district]).df()
#             fname = f"{safe_filename(district)}.xlsx"
#
#         unique_ids = df["_id"].nunique()
#         written_total += len(df)
#         unique_total += unique_ids
#
#         out = OUTPUT_DIR / fname
#         sheets = write_excel(df.drop(columns="_id"), out)
#         print(f"{district}: {len(df)} rows | {unique_ids} unique IDs | {sheets} sheet(s) -> {out.name}")
#
#     overall_unique = con.execute('SELECT count(DISTINCT "_id") FROM result').fetchone()[0]
#
#     print("-" * 50)
#     print(f"Districts:              {len(districts)}")
#     print(f"Total rows (query):     {total}")
#     print(f"Total rows (written):   {written_total}")
#     print(f"Unique IDs (sum):       {unique_total}")
#     print(f"Unique IDs (overall):   {overall_unique}")
#     if written_total != total:
#         print("WARNING: written rows do not match query rows!")
#     if unique_total != overall_unique:
#         print("NOTE: some IDs appear in more than one district.")
#     print(f"Files saved in: {OUTPUT_DIR}")
#     con.close()
#
#
# if __name__ == "__main__":
#     main()


#### faster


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
OUTPUT_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/district_wise_output_excel")
TEMP_PARQUET = OUTPUT_DIR / "_temp_result.parquet"

START_DATE = "2026-05-05"
SHEET_MAX_ROWS = 500_000      # 5 lakh rows per sheet
MAX_COL_WIDTH = 50
WIDTH_SAMPLE_ROWS = 10_000    # rows sampled to size columns
MAX_WORKERS = max(1, (os.cpu_count() or 2) - 1)   # lower this if RAM runs out


def safe_filename(name):
    name = re.sub(r"[^\w\s-]", "_", str(name)).strip()
    return re.sub(r"\s+", "_", name) or "Unknown"


def write_excel(df, path):
    wb = xlsxwriter.Workbook(str(path), {
        "constant_memory": True,      # fast, low memory; rows written in order
        "strings_to_urls": False,
        "nan_inf_to_errors": True,
    })
    header_fmt = wb.add_format({
        "bold": True, "font_color": "#FFFFFF", "bg_color": "#1F4E78",
        "border": 1, "align": "center", "valign": "vcenter", "text_wrap": True,
    })

    cols = list(df.columns)

    # Column widths from a sample, not the full data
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

        # NaN -> None (blank cell), then write rows in order
        rows = chunk.astype(object).where(chunk.notna(), None).values.tolist()
        for r, row in enumerate(rows, start=1):
            ws.write_row(r, 0, row)

    wb.close()
    return len(starts)


def process_district(district):
    t0 = time.time()
    con = duckdb.connect()
    if district is None:
        df = con.execute("""
            SELECT * FROM read_parquet(?) WHERE "District" IS NULL
            ORDER BY "Assembly", "Booth"
        """, [str(TEMP_PARQUET)]).df()
        fname = "Unknown_District.xlsx"
    else:
        df = con.execute("""
            SELECT * FROM read_parquet(?) WHERE "District" = ?
            ORDER BY "Assembly", "Booth"
        """, [str(TEMP_PARQUET), district]).df()
        fname = f"{safe_filename(district)}.xlsx"
    con.close()

    rows = len(df)
    unique_ids = df["_id"].nunique()
    sheets = write_excel(df.drop(columns="_id"), OUTPUT_DIR / fname)
    return district, rows, unique_ids, sheets, fname, time.time() - t0


def main():
    start_all = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()

    # 1) Run the query once and save the result to a temp parquet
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
               fd.family_occupation_member               AS "Current Occupation",
               fd.family_previous_occupation             AS "Previous Occupation"
        FROM read_parquet(?) fd
        INNER JOIN read_parquet(?) sdc  ON fd.id = sdc.id
        INNER JOIN read_parquet(?) bami ON sdc.booth_id = bami.id
        WHERE sdc.ready_for_survey = 'Yes'
          AND sdc.standardized_date >= ?
    """, [str(FAMILY), str(SURVEY), str(BOOTH_MAP), START_DATE])

    temp_path = str(TEMP_PARQUET).replace("'", "''")
    con.execute(f"COPY result TO '{temp_path}' (FORMAT parquet)")

    total = con.execute("SELECT count(*) FROM result").fetchone()[0]
    overall_unique = con.execute('SELECT count(DISTINCT "_id") FROM result').fetchone()[0]
    districts = [r[0] for r in con.execute(
        'SELECT DISTINCT "District" FROM result ORDER BY 1').fetchall()]
    con.close()
    print(f"Query done in {time.time() - t0:.1f}s | {total} rows | {len(districts)} districts")
    print(f"Writing Excel files using {MAX_WORKERS} parallel workers...\n")

    # 2) Write district files in parallel
    written_total = 0
    unique_total = 0
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = [pool.submit(process_district, d) for d in districts]
        for fut in as_completed(futures):
            district, rows, unique_ids, sheets, fname, secs = fut.result()
            written_total += rows
            unique_total += unique_ids
            print(f"{district}: {rows} rows | {unique_ids} unique IDs | "
                  f"{sheets} sheet(s) | {secs:.1f}s -> {fname}")

    TEMP_PARQUET.unlink(missing_ok=True)

    print("-" * 50)
    print(f"Districts:              {len(districts)}")
    print(f"Total rows (query):     {total}")
    print(f"Total rows (written):   {written_total}")
    print(f"Unique IDs (sum):       {unique_total}")
    print(f"Unique IDs (overall):   {overall_unique}")
    if written_total != total:
        print("WARNING: written rows do not match query rows!")
    if unique_total != overall_unique:
        print("NOTE: some IDs appear in more than one district.")
    print(f"Total time: {time.time() - start_all:.1f}s")
    print(f"Files saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()