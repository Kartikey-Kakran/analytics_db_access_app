#
# import duckdb
# from openpyxl import Workbook
# from openpyxl.styles import (
#     Font,
#     PatternFill,
#     Border,
#     Side,
#     Alignment
# )
# from openpyxl.worksheet.table import Table, TableStyleInfo
# from openpyxl.utils import get_column_letter
#
# # ==========================================
# # CONFIGURATION
# # ==========================================
#
# OUTPUT_FILE = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/adhoc_data_req/hosiarpur/all_count.xlsx"
# # SHEET_NAME = "District Report"
#
# # Replace only this SQL query whenever required
# QUERY = """
#
# WITH income_data AS (
#     SELECT
#         bami."disrtictName" AS district,
#         fd.family_gender AS gender,
#         (
#             COALESCE(fd.family_total_monthly_income, 0)
#             + COALESCE(sdc.house_hold_income_other_sources, 0)
#         ) AS total_monthly_income
#     FROM read_parquet('family_details_rep_all.parquet') fd
#     INNER JOIN read_parquet('survey_data_CP_2026_rep_all.parquet') sdc
#         ON fd.id = sdc.id
#     INNER JOIN read_parquet('booth_mapping.parquet') bami
#         ON sdc.booth_id = bami.id
#     INNER JOIN read_parquet('migrated_details_rep_all.parquet') md
#         ON sdc.id = md.id
#     INNER JOIN read_parquet('loan_details_rep_all.parquet') ld
#         ON sdc.id = ld.id
#     WHERE sdc.ready_for_survey = 'Yes'
#         AND md.migrated_reason_for_intl_migration = 'for studies'
#         AND ld.income_loan_purpose = 'Education'
#         AND bami."disrtictName" = 'Hoshiarpur'
# )
#
# SELECT
#     district,
#     CASE
#         WHEN total_monthly_income <= 5000 THEN '0 to 5,000'
#         WHEN total_monthly_income <= 10000 THEN '5,001 to 10,000'
#         WHEN total_monthly_income <= 15000 THEN '10,001 to 15,000'
#         WHEN total_monthly_income <= 25000 THEN '15,001 to 25,000'
#         WHEN total_monthly_income <= 40000 THEN '25,001 to 40,000'
#         WHEN total_monthly_income <= 60000 THEN '40,001 to 60,000'
#         WHEN total_monthly_income <= 100000 THEN '60,001 to 1,00,000'
#         ELSE 'Above 1,00,000'
#     END AS income_band,
#     COUNT(*) AS total_count,
#     ROUND(
#         COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
#         2
#     ) AS percentage
# FROM income_data
# GROUP BY
#     district,
#     income_band
# ORDER BY
#     MIN(total_monthly_income);
#
# """
#
# # ==========================================
# # EXECUTE DUCKDB QUERY
# # ==========================================
#
# print("Executing DuckDB query...")
#
# con = duckdb.connect()
#
# result = con.execute(QUERY)
# columns = [desc[0] for desc in result.description]
# rows = result.fetchall()
#
# con.close()
#
# print(f"Query completed. Rows fetched: {len(rows)}")
#
# # ==========================================
# # CREATE EXCEL WORKBOOK
# # ==========================================
# #
# # wb = Workbook()
# # ws = wb.active
# # ws.title = SHEET_NAME
#
# wb = Workbook()
# ws = wb.active
#
# # Write headers
# ws.append(columns)
#
# # Write data
# for row in rows:
#     ws.append(list(row))
#
# # ==========================================
# # HEADER FORMATTING
# # ==========================================
#
# header_fill = PatternFill(
#     start_color="1F4E78",
#     end_color="1F4E78",
#     fill_type="solid"
# )
#
# header_font = Font(
#     name="Arial",
#     size=11,
#     bold=True,
#     color="FFFFFF"
# )
#
# for cell in ws[1]:
#     cell.fill = header_fill
#     cell.font = header_font
#     cell.alignment = Alignment(
#         horizontal="center",
#         vertical="center"
#     )
#
# ws.row_dimensions[1].height = 25
#
# # ==========================================
# # DATA FORMATTING
# # ==========================================
#
# for row_index in range(2, ws.max_row + 1):
#
#     for cell in ws[row_index]:
#
#         cell.font = Font(
#             name="Arial",
#             size=10
#         )
#
#         cell.alignment = Alignment(
#             vertical="center"
#         )
#
#         # Alternating row colors
#         if row_index % 2 == 0:
#             cell.fill = PatternFill(
#                 start_color="EAF2F8",
#                 end_color="EAF2F8",
#                 fill_type="solid"
#             )
#
# # ==========================================
# # AUTO COLUMN WIDTH
# # ==========================================
#
# for column_cells in ws.columns:
#
#     max_length = 0
#     column_letter = get_column_letter(
#         column_cells[0].column
#     )
#
#     for cell in column_cells:
#
#         if cell.value is not None:
#             max_length = max(
#                 max_length,
#                 len(str(cell.value))
#             )
#
#     # Minimum width 12, maximum width 50
#     adjusted_width = min(
#         max(max_length + 4, 12),
#         50
#     )
#
#     ws.column_dimensions[column_letter].width = adjusted_width
#
# # ==========================================
# # EXCEL TABLE WITH FILTERS
# # ==========================================
#
# if ws.max_row >= 2 and ws.max_column >= 1:
#
#     table_ref = f"A1:{get_column_letter(ws.max_column)}{ws.max_row}"
#
#     tab = Table(
#         displayName="ReportTable",
#         ref=table_ref
#     )
#
#     style = TableStyleInfo(
#         name="TableStyleMedium2",
#         showFirstColumn=False,
#         showLastColumn=False,
#         showRowStripes=True,
#         showColumnStripes=False
#     )
#
#     tab.tableStyleInfo = style
#     ws.add_table(tab)
#
# # ==========================================
# # FREEZE HEADER
# # ==========================================
#
# ws.freeze_panes = "A2"
#
# # ==========================================
# # ALIGNMENT AND BORDERS
# # ==========================================
#
# thin_border = Border(
#     bottom=Side(
#         style="thin",
#         color="D9E2F3"
#     )
# )
#
# for row in ws.iter_rows(min_row=2):
#
#     for cell in row:
#         cell.border = thin_border
#
# # ==========================================
# # SAVE EXCEL FILE
# # ==========================================
#
# wb.save(OUTPUT_FILE)
#
# print("-----------------------------------")
# print("Excel export completed successfully!")
# print(f"File: {OUTPUT_FILE}")
# print(f"Total records: {len(rows)}")
# print("-----------------------------------")


##### new format ######
#
#
# import duckdb
# from openpyxl import Workbook
# from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
# from openpyxl.utils import get_column_letter
#
# # ==========================================
# # CONFIGURATION
# # ==========================================
#
# OUTPUT_FILE = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/adhoc_data_req/hosiarpur/dist_count_new.xlsx"
#
# # Column order in Excel (must match the labels in the SQL CASE)
# INCOME_BANDS = [
#     "0 to 5,000",
#     "5,001 to 10,000",
#     "10,001 to 15,000",
#     "15,001 to 25,000",
#     "25,001 to 40,000",
#     "40,001 to 60,000",
#     "60,001 to 1,00,000",
#     "Above 1,00,000",
# ]
#
# QUERY = """
# WITH income_data AS (
#     SELECT
#         bami."disrtictName" AS district,
#         (
#             COALESCE(fd.family_total_monthly_income, 0)
#             + COALESCE(sdc.house_hold_income_other_sources, 0)
#         ) AS total_monthly_income
#     FROM read_parquet('family_details_rep_all.parquet') fd
#     INNER JOIN read_parquet('survey_data_CP_2026_rep_all.parquet') sdc
#         ON fd.id = sdc.id
#     INNER JOIN read_parquet('booth_mapping.parquet') bami
#         ON sdc.booth_id = bami.id
#     INNER JOIN read_parquet('migrated_details_rep_all.parquet') md
#         ON sdc.id = md.id
#     INNER JOIN read_parquet('loan_details_rep_all.parquet') ld
#         ON sdc.id = ld.id
#     WHERE sdc.ready_for_survey = 'Yes'
#         AND md.migrated_reason_for_intl_migration = 'for studies'
#         AND ld.income_loan_purpose = 'Education'
#         and sdc.has_pending_loans = 'Yes'
#         AND bami."disrtictName" = 'Hoshiarpur'
# )
#
# SELECT
#     district,
#     CASE
#         WHEN total_monthly_income <= 5000 THEN '0 to 5,000'
#         WHEN total_monthly_income <= 10000 THEN '5,001 to 10,000'
#         WHEN total_monthly_income <= 15000 THEN '10,001 to 15,000'
#         WHEN total_monthly_income <= 25000 THEN '15,001 to 25,000'
#         WHEN total_monthly_income <= 40000 THEN '25,001 to 40,000'
#         WHEN total_monthly_income <= 60000 THEN '40,001 to 60,000'
#         WHEN total_monthly_income <= 100000 THEN '60,001 to 1,00,000'
#         ELSE 'Above 1,00,000'
#     END AS income_band,
#     COUNT(*) AS total_count,
#     ROUND(
#         COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY district),
#         2
#     ) AS percentage
# FROM income_data
# GROUP BY district, income_band
# ORDER BY district;
# """
#
# # ==========================================
# # EXECUTE QUERY
# # ==========================================
#
# print("Executing DuckDB query...")
#
# con = duckdb.connect()
# rows = con.execute(QUERY).fetchall()
# con.close()
#
# print(f"Query completed. Rows fetched: {len(rows)}")
#
# # ==========================================
# # PIVOT: {district: {band: (count, percentage)}}
# # ==========================================
#
# pivot = {}
# for district, band, count, pct in rows:
#     pivot.setdefault(district, {})[band] = (count, float(pct))
#
# # ==========================================
# # CREATE WORKBOOK AND HEADERS
# # ==========================================
#
# wb = Workbook()
# ws = wb.active
#
# HEADER_ROWS = 3
# last_col = 1 + len(INCOME_BANDS) * 2
#
# # "district" spans all three header rows
# ws.cell(row=1, column=1, value="district")
# ws.merge_cells(start_row=1, start_column=1, end_row=HEADER_ROWS, end_column=1)
#
# # "income_band" spans all band columns
# ws.cell(row=1, column=2, value="income_band")
# ws.merge_cells(start_row=1, start_column=2, end_row=1, end_column=last_col)
#
# # Each band spans its total_count and percentage columns
# for i, band in enumerate(INCOME_BANDS):
#     col = 2 + i * 2
#     ws.cell(row=2, column=col, value=band)
#     ws.merge_cells(start_row=2, start_column=col, end_row=2, end_column=col + 1)
#     ws.cell(row=3, column=col, value="total_count")
#     ws.cell(row=3, column=col + 1, value="percentage")
#
# # ==========================================
# # WRITE DATA
# # ==========================================
#
# for district, bands in pivot.items():
#     line = [district]
#     for band in INCOME_BANDS:
#         line.extend(bands.get(band, (0, 0)))
#     ws.append(line)
#
# # ==========================================
# # FORMATTING
# # ==========================================
#
# header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
# alt_fill = PatternFill(start_color="EAF2F8", end_color="EAF2F8", fill_type="solid")
# header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
# data_font = Font(name="Arial", size=10)
# center = Alignment(horizontal="center", vertical="center")
# left = Alignment(horizontal="left", vertical="center")
#
# side = Side(style="thin", color="BFBFBF")
# border = Border(left=side, right=side, top=side, bottom=side)
#
# for row in ws.iter_rows(min_row=1, max_row=HEADER_ROWS, max_col=last_col):
#     for cell in row:
#         cell.fill = header_fill
#         cell.font = header_font
#         cell.alignment = center
#         cell.border = border
#
# for row in ws.iter_rows(min_row=HEADER_ROWS + 1, max_col=last_col):
#     for cell in row:
#         cell.font = data_font
#         cell.border = border
#         cell.alignment = left if cell.column == 1 else center
#         if cell.row % 2 == 0:
#             cell.fill = alt_fill
#         if cell.column > 1:
#             # Even columns = total_count, odd columns = percentage
#             cell.number_format = "0" if cell.column % 2 == 0 else "0.00"
#
# for r in range(1, HEADER_ROWS + 1):
#     ws.row_dimensions[r].height = 22
#
# ws.column_dimensions["A"].width = 20
# for c in range(2, last_col + 1):
#     ws.column_dimensions[get_column_letter(c)].width = 14
#
# # Keep headers and the district column visible
# ws.freeze_panes = "B4"
#
# # ==========================================
# # SAVE
# # ==========================================
#
# wb.save(OUTPUT_FILE)
#
# print("Excel export completed successfully!")
# print(f"File: {OUTPUT_FILE}")
# print(f"Total districts: {len(pivot)}")
#
#
# Final ###########################

import duckdb
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

# ==========================================
# CONFIGURATION
# ==========================================

OUTPUT_FILE = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/adhoc_data_req/hosiarpur/member_count.xlsx"

# One sheet is created for each district listed here
SPECIFIC_DISTRICTS = ["Hoshiarpur"]

STATE_NAME = "Punjab"

# Column order in Excel (must match the labels in the SQL CASE)
INCOME_BANDS = [
    "0 to 5,000",
    "5,001 to 10,000",
    "10,001 to 15,000",
    "15,001 to 25,000",
    "25,001 to 40,000",
    "40,001 to 60,000",
    "60,001 to 1,00,000",
    "Above 1,00,000",
]

# # No district filter here: all three sheets are built from this one result
QUERY = """
WITH family_income AS (
    -- One row per household
    SELECT
        id,
        SUM(COALESCE(family_total_monthly_income, 0)) AS family_income
    FROM read_parquet('family_details_rep_all.parquet')
    GROUP BY id
),

income_data AS (
    -- One row per member who migrated for studies
    SELECT
        COALESCE(bami."disrtictName", 'Unknown') AS district,
        (
            fi.family_income
            + COALESCE(sdc.house_hold_income_other_sources, 0)
        ) AS total_monthly_income
    FROM read_parquet('migrated_details_rep_all.parquet') md
    INNER JOIN read_parquet('survey_data_CP_2026_rep_all.parquet') sdc
        ON md.id = sdc.id
    INNER JOIN family_income fi
        ON sdc.id = fi.id
    INNER JOIN read_parquet('booth_mapping.parquet') bami
        ON sdc.booth_id = bami.id
    WHERE sdc.ready_for_survey = 'Yes'
        AND sdc.has_pending_loans = 'Yes'
        AND md.migrated_reason_for_intl_migration = 'for studies'
        -- Household has at least one education loan
        AND EXISTS (
            SELECT 1
            FROM read_parquet('loan_details_rep_all.parquet') ld
            WHERE ld.id = sdc.id
                AND ld.income_loan_purpose = 'Education'
        )
)

SELECT
    district,
    CASE
        WHEN total_monthly_income <= 5000 THEN '0 to 5,000'
        WHEN total_monthly_income <= 10000 THEN '5,001 to 10,000'
        WHEN total_monthly_income <= 15000 THEN '10,001 to 15,000'
        WHEN total_monthly_income <= 25000 THEN '15,001 to 25,000'
        WHEN total_monthly_income <= 40000 THEN '25,001 to 40,000'
        WHEN total_monthly_income <= 60000 THEN '40,001 to 60,000'
        WHEN total_monthly_income <= 100000 THEN '60,001 to 1,00,000'
        ELSE 'Above 1,00,000'
    END AS income_band,
    COUNT(*) AS total_count
FROM income_data
GROUP BY district, income_band
ORDER BY district;
"""
#
# ####### unique id count ########
# QUERY = """
# WITH family_income AS (
#     -- One row per household
#     SELECT
#         id,
#         SUM(COALESCE(family_total_monthly_income, 0)) AS family_income
#     FROM read_parquet('family_details_rep_all.parquet')
#     GROUP BY id
# ),
#
# income_data AS (
#     SELECT
#         sdc.id,
#         COALESCE(bami."disrtictName", 'Unknown') AS district,
#         (
#             fi.family_income
#             + COALESCE(sdc.house_hold_income_other_sources, 0)
#         ) AS total_monthly_income
#     FROM read_parquet('survey_data_CP_2026_rep_all.parquet') sdc
#     INNER JOIN family_income fi
#         ON sdc.id = fi.id
#     INNER JOIN read_parquet('booth_mapping.parquet') bami
#         ON sdc.booth_id = bami.id
#     WHERE sdc.ready_for_survey = 'Yes'
#         AND sdc.has_pending_loans = 'Yes'
#         -- At least one member migrated abroad for studies
#         AND EXISTS (
#             SELECT 1
#             FROM read_parquet('migrated_details_rep_all.parquet') md
#             WHERE md.id = sdc.id
#                 AND md.migrated_reason_for_intl_migration = 'for studies'
#         )
#         -- At least one education loan
#         AND EXISTS (
#             SELECT 1
#             FROM read_parquet('loan_details_rep_all.parquet') ld
#             WHERE ld.id = sdc.id
#                 AND ld.income_loan_purpose = 'Education'
#         )
# )
#
# SELECT
#     district,
#     CASE
#         WHEN total_monthly_income <= 5000 THEN '0 to 5,000'
#         WHEN total_monthly_income <= 10000 THEN '5,001 to 10,000'
#         WHEN total_monthly_income <= 15000 THEN '10,001 to 15,000'
#         WHEN total_monthly_income <= 25000 THEN '15,001 to 25,000'
#         WHEN total_monthly_income <= 40000 THEN '25,001 to 40,000'
#         WHEN total_monthly_income <= 60000 THEN '40,001 to 60,000'
#         WHEN total_monthly_income <= 100000 THEN '60,001 to 1,00,000'
#         ELSE 'Above 1,00,000'
#     END AS income_band,
#     COUNT(DISTINCT id) AS total_count
# FROM income_data
# GROUP BY district, income_band
# ORDER BY district;
# """
#

# ==========================================
# EXECUTE QUERY
# ==========================================

print("Executing DuckDB query...")

con = duckdb.connect()
rows = con.execute(QUERY).fetchall()
con.close()

print(f"Query completed. Rows fetched: {len(rows)}")

# ==========================================
# BUILD DISTRICT AND STATE COUNTS
# ==========================================

district_counts = {}
state_counts = {}

for district, band, count in rows:
    district_counts.setdefault(district, {})[band] = count
    state_counts[band] = state_counts.get(band, 0) + count

# ==========================================
# STYLES
# ==========================================

HEADER_ROWS = 3
LAST_COL = 1 + len(INCOME_BANDS) * 2

header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
alt_fill = PatternFill(start_color="EAF2F8", end_color="EAF2F8", fill_type="solid")
header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
data_font = Font(name="Arial", size=10)
center = Alignment(horizontal="center", vertical="center")
left = Alignment(horizontal="left", vertical="center")
side = Side(style="thin", color="BFBFBF")
border = Border(left=side, right=side, top=side, bottom=side)

# ==========================================
# SHEET WRITER
# ==========================================

def write_sheet(wb, sheet_name, first_header, data):
    """data = {row label: {income band: count}}"""
    ws = wb.create_sheet(title=sheet_name[:31])

    # Headers
    ws.cell(row=1, column=1, value=first_header)
    ws.merge_cells(start_row=1, start_column=1, end_row=HEADER_ROWS, end_column=1)

    ws.cell(row=1, column=2, value="Members migrated for studies having pending loans")
    ws.merge_cells(start_row=1, start_column=2, end_row=1, end_column=LAST_COL)

    for i, band in enumerate(INCOME_BANDS):
        col = 2 + i * 2
        ws.cell(row=2, column=col, value=band)
        ws.merge_cells(start_row=2, start_column=col, end_row=2, end_column=col + 1)
        ws.cell(row=3, column=col, value="total_count")
        ws.cell(row=3, column=col + 1, value="percentage")

    # Data (percentage is within each row)
    for row_number, (label, bands) in enumerate(data.items(), start=HEADER_ROWS + 1):
        row_total = sum(bands.values())
        ws.cell(row=row_number, column=1, value=label)
        for i, band in enumerate(INCOME_BANDS):
            count = bands.get(band, 0)
            pct = round(count * 100 / row_total, 2) if row_total else 0
            col = 2 + i * 2
            ws.cell(row=row_number, column=col, value=count)
            ws.cell(row=row_number, column=col + 1, value=pct)

    # Header formatting
    for row in ws.iter_rows(min_row=1, max_row=HEADER_ROWS, max_col=LAST_COL):
        for cell in row:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center
            cell.border = border

    # Data formatting
    for row_number in range(HEADER_ROWS + 1, HEADER_ROWS + 1 + len(data)):
        for col in range(1, LAST_COL + 1):
            cell = ws.cell(row=row_number, column=col)
            cell.font = data_font
            cell.border = border
            cell.alignment = left if col == 1 else center
            if row_number % 2 == 0:
                cell.fill = alt_fill
            if col > 1:
                cell.number_format = "0" if col % 2 == 0 else "0.00"

    # Sizes and frozen headers
    for r in range(1, HEADER_ROWS + 1):
        ws.row_dimensions[r].height = 22
    ws.column_dimensions["A"].width = 24
    for c in range(2, LAST_COL + 1):
        ws.column_dimensions[get_column_letter(c)].width = 14
    ws.freeze_panes = "B4"

# ==========================================
# CREATE THE SHEETS
# ==========================================

wb = Workbook()
wb.remove(wb.active)  # remove the default empty sheet

# 1. Specific district(s)
for name in SPECIFIC_DISTRICTS:
    if name not in district_counts:
        print(f"WARNING: no data found for district '{name}'")
    write_sheet(wb, name, "district", {name: district_counts.get(name, {})})

# 2. All districts
write_sheet(wb, "District Wise", "district", district_counts)

# 3. State total
write_sheet(wb, "State Level", "state", {STATE_NAME: state_counts})

# ==========================================
# SAVE
# ==========================================

wb.save(OUTPUT_FILE)

print("Excel export completed successfully!")
print(f"File: {OUTPUT_FILE}")
print(f"Sheets: {wb.sheetnames}")
print(f"Total districts: {len(district_counts)}")
print(f"State total count: {sum(state_counts.values())}")
