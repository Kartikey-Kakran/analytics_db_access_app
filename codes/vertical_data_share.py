# from pathlib import Path
# import re
# import duckdb
# import pandas as pd
# from openpyxl import Workbook
# from openpyxl.styles import Alignment, Font, Border, Side, PatternFill
# from openpyxl.utils import get_column_letter
#
# # ---------------- Paths (edit if needed) ----------------
# BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data")
# FAMILY = BASE / "family_details_rep_all.parquet"
# SURVEY = BASE / "survey_data_CP_2026_rep_all.parquet"
# LOAN = BASE / "loan_details_rep_all.parquet"
# BOOTH_MAP = "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/booth_ac_map_id.csv"
# INPUT_CSV = "/Users/abcom/Downloads/district_filter.csv"       # one column: District
# LOGIC_XLSX = "/Users/abcom/Downloads/Vertcals scoring and ranking logics 2.xlsx"
# OUT_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/vertical_option_counts")
# UNMATCHED_XLSX = OUT_DIR / "unmatched_districts.xlsx"
#
# USE_DISTRICT_FILTER = False         # False = all districts
#
# LOAN_KEY = "id"                    # column in loan parquet that matches survey id
#
# # Sheet name in the workbook -> vertical name shown in output
# VERTICAL_SHEETS = {
#     "Agriculture": "Agriculture",
#     "Education": "Education",
#     "Employment": "Employment",
#     "Financial Comfort": "Financial Comfort",
#     "Govt Rating": "Govt Rating",
#     "Healthcare": "Healthcare",
#     "Law and Order": "Law and Order",
#     "Power_Electricity": "Power_Electricity",
#     "Water_Resource_&_Sanitation": "Water_Resource_&_Sanitation",
#     "Social_discrimination": "Social_Discrimination",
# }
#
# # Questions with "Question Category" filled (select_max / select_min) are treated
# # as multi-select automatically. Add any other multi-select short_names here.
# MULTI_SELECT_EXTRA = set()         # e.g. {"yudh_nashe_impact"}
#
#
# # ---------------- Helpers ----------------
# def norm(s):
#     """Normalise text for matching: lower case, straight quotes, single spaces."""
#     s = str(s).replace("\u2019", "'").replace("\u2018", "'").lower()
#     return re.sub(r"\s+", " ", s).strip()
#
#
# def fmt_qid(x):
#     """17.399999999999999 -> 17.4 ; keeps 1.2.13, 8.10 etc. as they are."""
#     s = str(x).strip()
#     if re.fullmatch(r"\d+\.\d{6,}", s):
#         s = f"{float(s):.2f}".rstrip("0").rstrip(".")
#     return s
#
#
# def safe_name(s):
#     """File/sheet-safe name: Water_Resource_&_Sanitation -> Water_Resource_and_Sanitation"""
#     s = s.replace("&", "and")
#     s = re.sub(r"[^A-Za-z0-9 _.-]", "", s).strip().replace(" ", "_")
#     return re.sub(r"_+", "_", s)
#
#
# def load_filters(path):
#     df = pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
#     df.columns = df.columns.str.strip()
#     if "District" not in df.columns:
#         raise ValueError("Input CSV must have a 'District' column")
#     df = df[["District"]].dropna()
#     df["District"] = df["District"].str.strip()
#     return df.drop_duplicates()
#
#
# def load_question_map(path):
#     """One row per Vertical x short_name x Option, read from the vertical sheets."""
#     frames = []
#     for sheet, vertical in VERTICAL_SHEETS.items():
#         df = pd.read_excel(path, sheet_name=sheet, dtype=str)
#         df.columns = df.columns.astype(str).str.strip()
#         df = df.rename(columns={"Perticular Question": "Question",
#                                 "Particulars Question": "Question"})
#         df = df[["Question Number", "Question", "short_name",
#                  "Question Category", "Option Name"]].copy()
#         df = df[df["short_name"].notna() & df["Option Name"].notna()]
#         df = df.apply(lambda s: s.str.strip() if s.dtype == object else s)
#         df["Vertical"] = vertical
#         df["Question ID"] = df["Question Number"].map(fmt_qid)
#         frames.append(df)
#
#     q = pd.concat(frames, ignore_index=True)
#     q = q.rename(columns={"Option Name": "Option"})
#     q["opt_norm"] = q["Option"].map(norm)
#     q["opt_order"] = q.groupby(["Vertical", "short_name"]).cumcount().astype(float)
#     q["v_order"] = q["Vertical"].map({v: i for i, v in enumerate(VERTICAL_SHEETS.values())})
#     q["q_order"] = q.groupby("Vertical").cumcount()
#     q = q.drop_duplicates(["Vertical", "short_name", "opt_norm"])
#
#     # Numeric questions (income, savings, loan amount, land size...) have no options to count
#     numeric = set(q.loc[q["Option"].str.contains(r"^(max|min)\b|numeric", case=False, regex=True),
#                         "short_name"])
#     multi = set(q.loc[q["Question Category"].notna() & (q["Question Category"] != ""),
#                       "short_name"]) | MULTI_SELECT_EXTRA
#     q = q[~q["short_name"].isin(numeric)]
#     return q, multi, numeric
#
#
# def write_merged_report(df, path, merge_cols, pct_col="% of respondent", sheet_name="Report"):
#     """Writes df to Excel and merges repeated values in merge_cols (hierarchically)."""
#     wb = Workbook()
#     ws = wb.active
#     ws.title = sheet_name[:31]
#
#     headers = list(df.columns)
#     ws.append(headers)
#     for row in df.itertuples(index=False):
#         ws.append(list(row))
#
#     thin = Side(style="thin", color="999999")
#     border = Border(left=thin, right=thin, top=thin, bottom=thin)
#     center = Alignment(horizontal="center", vertical="center", wrap_text=True)
#
#     for c in range(1, len(headers) + 1):
#         cell = ws.cell(1, c)
#         cell.font = Font(bold=True)
#         cell.fill = PatternFill("solid", fgColor="D9E1F2")
#         cell.alignment = center
#
#     pct_idx = headers.index(pct_col) + 1
#     for r in range(2, len(df) + 2):
#         for c in range(1, len(headers) + 1):
#             ws.cell(r, c).border = border
#         ws.cell(r, pct_idx).number_format = "0.00"
#
#     # Merge runs: a column merges only while it AND all columns to its left are the same
#     n = len(df)
#     vals = df[merge_cols].astype(str).values
#     for ci, col in enumerate(merge_cols):
#         col_idx = headers.index(col) + 1
#         start = 0
#         for i in range(1, n + 1):
#             if i == n or tuple(vals[i][:ci + 1]) != tuple(vals[start][:ci + 1]):
#                 if i - start > 1:
#                     ws.merge_cells(start_row=start + 2, start_column=col_idx,
#                                    end_row=i + 1, end_column=col_idx)
#                 ws.cell(start + 2, col_idx).alignment = center
#                 start = i
#
#     widths = {"Question": 60, "Options": 45}
#     for c, h in enumerate(headers, start=1):
#         ws.column_dimensions[get_column_letter(c)].width = widths.get(h, 18)
#
#     ws.freeze_panes = "A2"
#     wb.save(path)
#
#
# # ---------------- Main ----------------
# def main():
#     OUT_DIR.mkdir(parents=True, exist_ok=True)
#     qmap, multi, numeric = load_question_map(LOGIC_XLSX)
#
#     con = duckdb.connect()
#     if USE_DISTRICT_FILTER:
#         filters = load_filters(INPUT_CSV)
#         con.register("filters", filters)
#         geo_join = """
#             FROM filters f
#             JOIN read_csv_auto(?) bami
#               ON lower(trim(bami."disrtictName")) = lower(f.District)
#         """
#     else:
#         geo_join = "FROM read_csv_auto(?) bami"
#
#     # Household (CP Main) level
#     con.execute(f"""
#         CREATE TEMP TABLE hh AS
#         SELECT trim(bami."disrtictName") AS _district, sdcf.*
#         {geo_join}
#         JOIN read_parquet(?) sdcf ON sdcf.booth_id = bami.id
#         WHERE sdcf.ready_for_survey = 'Yes'
#     """, [str(BOOTH_MAP), str(SURVEY)])
#
#     # Member (Family table) level
#     con.execute("""
#         CREATE TEMP TABLE fam AS
#         SELECT h._district, fd.*
#         FROM hh h
#         JOIN read_parquet(?) fd ON fd.id = h.id
#     """, [str(FAMILY)])
#
#     # Loan level (one row per loan)
#     con.execute(f"""
#         CREATE TEMP TABLE loan AS
#         SELECT h._district, ld.*
#         FROM hh h
#         JOIN read_parquet(?) ld ON ld."{LOAN_KEY}" = h.id
#     """, [str(LOAN)])
#
#     fam_cols = set(con.execute("SELECT * FROM fam LIMIT 0").df().columns)
#     loan_cols = set(con.execute("SELECT * FROM loan LIMIT 0").df().columns)
#     hh_cols = set(con.execute("SELECT * FROM hh LIMIT 0").df().columns)
#
#     # Source priority: family table -> loan table -> survey (CP Main)
#     skip = {"id", LOAN_KEY, "_district"}
#     wanted = sorted(qmap["short_name"].unique())
#     in_fam = [c for c in wanted if c in fam_cols and c not in skip]
#     in_loan = [c for c in wanted if c not in in_fam and c in loan_cols and c not in skip]
#     in_hh = [c for c in wanted if c not in in_fam and c not in in_loan and c in hh_cols]
#     not_found = [c for c in wanted if c not in in_fam + in_loan + in_hh]
#
#     # Unpivot all question columns into (district, short_name, answer)
#     parts = []
#     for table, cols in (("fam", in_fam), ("loan", in_loan), ("hh", in_hh)):
#         if not cols:
#             continue
#         casts = ", ".join(f'CAST("{c}" AS VARCHAR) AS "{c}"' for c in cols)
#         names = ", ".join(f'"{c}"' for c in cols)
#         parts.append(f"""
#             SELECT _district, short_name, trim(answer) AS answer
#             FROM (UNPIVOT (SELECT _district, {casts} FROM {table})
#                   ON {names} INTO NAME short_name VALUE answer)
#         """)
#     if not parts:
#         raise RuntimeError("None of the question columns were found in the parquet files.")
#
#     grp = con.execute(f"""
#         SELECT _district AS District, short_name, answer, count(*) AS n
#         FROM ({" UNION ALL ".join(parts)})
#         WHERE answer IS NOT NULL AND answer <> ''
#         GROUP BY ALL
#     """).df()
#     grp["answer_norm"] = grp["answer"].map(norm)
#
#     # Respondents = members / loans / households who answered that question in the district
#     resp = (grp.groupby(["District", "short_name"], as_index=False)["n"].sum()
#                .rename(columns={"n": "Respondents"}))
#
#     opts = (qmap[["short_name", "Option", "opt_norm", "opt_order"]]
#             .sort_values("opt_order").drop_duplicates(["short_name", "opt_norm"]))
#
#     # Single-select: exact match; values not in the Excel list kept as their own option
#     single = grp[~grp["short_name"].isin(multi)].merge(
#         opts, left_on=["short_name", "answer_norm"], right_on=["short_name", "opt_norm"], how="left")
#     single["Option"] = single["Option"].fillna(single["answer"])
#     single["opt_order"] = single["opt_order"].fillna(999.0)
#     s_counts = single.groupby(["District", "short_name", "Option", "opt_order"],
#                               as_index=False)["n"].sum()
#
#     # Multi-select: a respondent counts for every option contained in their answer
#     m = grp[grp["short_name"].isin(multi)].merge(opts, on="short_name")
#     m = m[[o in a for o, a in zip(m["opt_norm"], m["answer_norm"])]]
#     m_counts = m.groupby(["District", "short_name", "Option", "opt_order"],
#                          as_index=False)["n"].sum()
#
#     counts = pd.concat([s_counts, m_counts], ignore_index=True)
#
#     # Zero-fill every Excel option for every district x question
#     grid = resp[["District", "short_name"]].merge(
#         opts[["short_name", "Option", "opt_order"]], on="short_name")
#     full = grid.merge(counts, on=["District", "short_name", "Option", "opt_order"], how="outer")
#     full["n"] = full["n"].fillna(0).astype(int)
#     full = full.merge(resp, on=["District", "short_name"])
#     full["% of respondent"] = (full["n"] / full["Respondents"] * 100).round(2)
#     full = full.rename(columns={"n": "Count"})
#
#     # Attach vertical / question info (one question can sit in several verticals)
#     qmeta = (qmap[["Vertical", "v_order", "Question ID", "Question", "short_name", "q_order"]]
#              .drop_duplicates(["Vertical", "short_name"]))
#     final = (qmeta.merge(full, on="short_name")
#                   .sort_values(["District", "v_order", "q_order", "opt_order"]))
#
#     # Final report layout
#     # final["Question"] = final["Question ID"] + "  " + final["Question"]
#     final = final.rename(columns={"Option": "Options"})
#     out_cols = ["District", "Vertical", "Question", "Options", "Count", "% of respondent"]
#     report = final[out_cols].reset_index(drop=True)
#
#     # ---------- One Excel file per vertical ----------
#     print(f"Questions from family: {len(in_fam)} | loan: {len(in_loan)} | survey: {len(in_hh)}")
#     for vertical in VERTICAL_SHEETS.values():
#         vdf = report[report["Vertical"] == vertical].reset_index(drop=True)
#         if vdf.empty:
#             print(f"No data for vertical: {vertical}")
#             continue
#
#         name = safe_name(vertical)
#         out_xlsx = OUT_DIR / f"{name}_option_counts.xlsx"
#         write_merged_report(vdf, out_xlsx,
#                             merge_cols=["District", "Vertical", "Question"],
#                             sheet_name=name)
#         print(f"Saved: {out_xlsx}  ({len(vdf)} rows)")
#
#     if in_loan:
#         print("Taken from loan table:", in_loan)
#     if numeric:
#         print("Skipped numeric questions (no options):", sorted(numeric))
#     if not_found:
#         print("Columns not found in any parquet:", not_found)
#
#     # Districts in the input that returned no data
#     if USE_DISTRICT_FILTER:
#         found = {r[0] for r in con.execute(
#             "SELECT DISTINCT lower(_district) FROM hh").fetchall()}
#         unmatched = filters[~filters["District"].str.lower().isin(found)]
#         if not unmatched.empty:
#             unmatched.to_excel(UNMATCHED_XLSX, index=False)
#             print(f"{len(unmatched)} districts returned no rows, see: {UNMATCHED_XLSX}")
#
#     con.close()
#
#
# if __name__ == "__main__":
#     main()


########## sub table fixed ################
#
# from pathlib import Path
# import re
# import duckdb
# import pandas as pd
# from openpyxl import Workbook
# from openpyxl.styles import Alignment, Font, Border, Side, PatternFill
# from openpyxl.utils import get_column_letter
#
# # ---------------- Paths (edit if needed) ----------------
# BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data")
# FAMILY = BASE / "family_details_rep_all.parquet"
# SURVEY = BASE / "survey_data_CP_2026_rep_all.parquet"
# LOAN = BASE / "loan_details_rep_all.parquet"          # put the correct path here
# BOOTH_MAP = "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/booth_ac_map_id.csv"
# INPUT_CSV = "/Users/abcom/Downloads/district_filter.csv"       # one column: District
# LOGIC_XLSX = "/Users/abcom/Downloads/Vertcals scoring and ranking logics 2.xlsx"
# OUT_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/vertical_option_counts__final")
# UNMATCHED_XLSX = OUT_DIR / "unmatched_districts.xlsx"
#
# USE_DISTRICT_FILTER = False         # False = all districts
#
# # ---------------- Multi-choice sub-tables (EDIT THIS) ----------------
# # short_name : {
# #     "file":      parquet path of the sub-table,
# #     "level":     "family" (join id + member_index) | "loan" (join id + member_index) | "main" (join id),
# #     "value_col": column in the sub-table holding the selected option (default = short_name)
# # }
# SUB_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/sub_table_replica")   # folder where the sub_table_*.parquet files are (change if different)
#
# SUB_TABLES = {
#     # ---- used by your vertical sheets ----
#     "land_type":          {"file": SUB_DIR / "sub_table_land_type_all.parquet",          "level": "main"},
#     "urgent_infra_need":  {"file": SUB_DIR / "sub_table_urgent_infra_need_all.parquet",  "level": "main"},
#     "common_crime_type":  {"file": SUB_DIR / "sub_table_common_crime_type_all.parquet",  "level": "main"},
#     "crime_nature":       {"file": SUB_DIR / "sub_table_crime_nature_all.parquet",       "level": "main"},
#     "top5_govt_works":    {"file": SUB_DIR / "sub_table_top5_govt_works_all.parquet",    "level": "main"},
#     "first_time_service": {"file": SUB_DIR / "sub_table_first_time_service_all.parquet", "level": "main"},
#
#     # ---- not in any vertical sheet yet (ignored until added to a sheet) ----
#     "primary_crops":        {"file": SUB_DIR / "sub_table_primary_crops_all.parquet",        "level": "main"},
#     "top3_priority_issues": {"file": SUB_DIR / "sub_table_top3_priority_issues_all.parquet", "level": "main"},
#     "family_lastest_news_sources": {
#         "file": SUB_DIR / "sub_table_family_lastest_news_sources_all.parquet", "level": "family"},
#     "family_most_used_social_media_platform": {
#         "file": SUB_DIR / "sub_table_family_most_used_social_media_platform_all.parquet", "level": "family"},
# }
#
# LEVEL_INFO = {                     # level -> (parent temp table, join keys)
#     "family": ("fam",  ["id", "member_index"]),
#     "loan":   ("loan", ["id", "member_index"]),
#     "main":   ("hh",   ["id"]),
# }
#
# # Sheet name in the workbook -> vertical name shown in output
# VERTICAL_SHEETS = {
#     "Agriculture": "Agriculture",
#     "Education": "Education",
#     "Employment": "Employment",
#     "Financial Comfort": "Financial Comfort",
#     "Govt Rating": "Govt Rating",
#     "Healthcare": "Healthcare",
#     "Law and Order": "Law and Order",
#     "Power_Electricity": "Power_Electricity",
#     "Water_Resource_&_Sanitation": "Water_Resource_&_Sanitation",
#     "Social_discrimination": "Social_Discrimination",
# }
#
#
# # ---------------- Helpers ----------------
# def safe_name(s):
#     """File/sheet-safe name: Water_Resource_&_Sanitation -> Water_Resource_and_Sanitation"""
#     s = s.replace("&", "and")
#     s = re.sub(r"[^A-Za-z0-9 _.-]", "", s).strip().replace(" ", "_")
#     return re.sub(r"_+", "_", s)
#
#
# def load_filters(path):
#     df = pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
#     df.columns = df.columns.str.strip()
#     if "District" not in df.columns:
#         raise ValueError("Input CSV must have a 'District' column")
#     df = df[["District"]].dropna()
#     df["District"] = df["District"].str.strip()
#     return df.drop_duplicates()
#
#
# def load_question_map(path):
#     """
#     From the vertical sheets take ONLY: vertical, short_name, question text, order,
#     and which questions are numeric / multi-select. Options are NOT taken from here.
#     """
#     frames = []
#     for sheet, vertical in VERTICAL_SHEETS.items():
#         df = pd.read_excel(path, sheet_name=sheet, dtype=str)
#         df.columns = df.columns.astype(str).str.strip()
#         df = df.rename(columns={"Perticular Question": "Question",
#                                 "Particulars Question": "Question"})
#         df = df[["Question", "short_name", "Question Category", "Option Name"]].copy()
#         df = df[df["short_name"].notna()]
#         df = df.apply(lambda s: s.str.strip() if s.dtype == object else s)
#         df["Vertical"] = vertical
#         frames.append(df)
#
#     q = pd.concat(frames, ignore_index=True)
#
#     # Numeric questions (income, savings, loan amount, land size...) -> skipped
#     numeric = set(q.loc[q["Option Name"].fillna("").str.contains(
#         r"^(?:max|min)\b|numeric", case=False, regex=True), "short_name"])
#     multi = set(q.loc[q["Question Category"].notna() & (q["Question Category"] != ""),
#                       "short_name"])
#
#     qmeta = q.drop_duplicates(["Vertical", "short_name"]).copy()
#     qmeta["v_order"] = qmeta["Vertical"].map({v: i for i, v in enumerate(VERTICAL_SHEETS.values())})
#     qmeta["q_order"] = qmeta.groupby("Vertical").cumcount()
#     qmeta = qmeta[~qmeta["short_name"].isin(numeric)]
#     return qmeta[["Vertical", "v_order", "Question", "short_name", "q_order"]], multi, numeric
#
#
# def sub_table_counts(con, wanted, loan_ok):
#     """Counts for multi-choice questions read from their own sub-table parquet."""
#     counts, resps, used = [], [], []
#     for sn, cfg in SUB_TABLES.items():
#         if sn not in wanted:
#             continue
#         f = Path(cfg["file"])
#         level = cfg["level"]
#         if not f.exists():
#             print(f"WARNING: sub-table not found for {sn}: {f}")
#             continue
#         if level == "loan" and not loan_ok:
#             print(f"WARNING: loan table missing, skipped sub-table question: {sn}")
#             continue
#
#         parent, keys = LEVEL_INFO[level]
#         val = cfg.get("value_col", sn)
#         on = " AND ".join(f's."{k}" = p."{k}"' for k in keys)
#         rkey = " || '|' || ".join(f'CAST(s."{k}" AS VARCHAR)' for k in keys)
#
#         con.execute(f"""
#             CREATE OR REPLACE TEMP TABLE sub_tmp AS
#             SELECT DISTINCT p._district AS District, {rkey} AS rkey,
#                    trim(CAST(s."{val}" AS VARCHAR)) AS answer
#             FROM read_parquet(?) s
#             JOIN {parent} p ON {on}
#             WHERE s."{val}" IS NOT NULL AND trim(CAST(s."{val}" AS VARCHAR)) <> ''
#         """, [str(f)])
#
#         c = con.execute("""SELECT District, answer, count(DISTINCT rkey) AS n
#                            FROM sub_tmp GROUP BY ALL""").df()
#         r = con.execute("""SELECT District, count(DISTINCT rkey) AS Respondents
#                            FROM sub_tmp GROUP BY ALL""").df()
#         c["short_name"] = sn
#         r["short_name"] = sn
#         counts.append(c)
#         resps.append(r)
#         used.append(sn)
#
#     cols_c = ["District", "short_name", "answer", "n"]
#     cols_r = ["District", "short_name", "Respondents"]
#     c_all = pd.concat(counts, ignore_index=True)[cols_c] if counts else pd.DataFrame(columns=cols_c)
#     r_all = pd.concat(resps, ignore_index=True)[cols_r] if resps else pd.DataFrame(columns=cols_r)
#     return c_all, r_all, used
#
#
# def write_merged_report(df, path, merge_cols, pct_col="% of respondent", sheet_name="Report"):
#     """Writes df to Excel and merges repeated values in merge_cols (hierarchically)."""
#     wb = Workbook()
#     ws = wb.active
#     ws.title = sheet_name[:31]
#
#     headers = list(df.columns)
#     ws.append(headers)
#     for row in df.itertuples(index=False):
#         ws.append(list(row))
#
#     thin = Side(style="thin", color="999999")
#     border = Border(left=thin, right=thin, top=thin, bottom=thin)
#     center = Alignment(horizontal="center", vertical="center", wrap_text=True)
#
#     for c in range(1, len(headers) + 1):
#         cell = ws.cell(1, c)
#         cell.font = Font(bold=True)
#         cell.fill = PatternFill("solid", fgColor="D9E1F2")
#         cell.alignment = center
#
#     pct_idx = headers.index(pct_col) + 1
#     for r in range(2, len(df) + 2):
#         for c in range(1, len(headers) + 1):
#             ws.cell(r, c).border = border
#         ws.cell(r, pct_idx).number_format = "0.00"
#
#     # Merge runs: a column merges only while it AND all columns to its left are the same
#     n = len(df)
#     vals = df[merge_cols].astype(str).values
#     for ci, col in enumerate(merge_cols):
#         col_idx = headers.index(col) + 1
#         start = 0
#         for i in range(1, n + 1):
#             if i == n or tuple(vals[i][:ci + 1]) != tuple(vals[start][:ci + 1]):
#                 if i - start > 1:
#                     ws.merge_cells(start_row=start + 2, start_column=col_idx,
#                                    end_row=i + 1, end_column=col_idx)
#                 ws.cell(start + 2, col_idx).alignment = center
#                 start = i
#
#     widths = {"Question": 60, "Options": 45}
#     for c, h in enumerate(headers, start=1):
#         ws.column_dimensions[get_column_letter(c)].width = widths.get(h, 18)
#
#     ws.freeze_panes = "A2"
#     wb.save(path)
#
#
# # ---------------- Main ----------------
# def main():
#     OUT_DIR.mkdir(parents=True, exist_ok=True)
#     qmeta, multi, numeric = load_question_map(LOGIC_XLSX)
#
#     con = duckdb.connect()
#     if USE_DISTRICT_FILTER:
#         filters = load_filters(INPUT_CSV)
#         con.register("filters", filters)
#         geo_join = """
#             FROM filters f
#             JOIN read_csv_auto(?) bami
#               ON lower(trim(bami."disrtictName")) = lower(f.District)
#         """
#     else:
#         geo_join = "FROM read_csv_auto(?) bami"
#
#     # Household (CP Main) level
#     con.execute(f"""
#         CREATE TEMP TABLE hh AS
#         SELECT trim(bami."disrtictName") AS _district, sdcf.*
#         {geo_join}
#         JOIN read_parquet(?) sdcf ON sdcf.booth_id = bami.id
#         WHERE sdcf.ready_for_survey = 'Yes'
#     """, [str(BOOTH_MAP), str(SURVEY)])
#
#     # Member (Family table) level
#     con.execute("""
#         CREATE TEMP TABLE fam AS
#         SELECT h._district, fd.*
#         FROM hh h
#         JOIN read_parquet(?) fd ON fd.id = h.id
#     """, [str(FAMILY)])
#
#     # Loan level (one row per loan) - skipped if file not found
#     loan_ok = Path(LOAN).exists()
#     if loan_ok:
#         con.execute("""
#             CREATE TEMP TABLE loan AS
#             SELECT h._district, ld.*
#             FROM hh h
#             JOIN read_parquet(?) ld ON ld.id = h.id
#         """, [str(LOAN)])
#     else:
#         print(f"WARNING: loan file not found, loan questions skipped: {LOAN}")
#         con.execute("CREATE TEMP TABLE loan AS SELECT _district FROM hh LIMIT 0")
#
#     wanted = sorted(qmeta["short_name"].unique())
#
#     # ---- Multi-choice questions from their sub-tables ----
#     sub_c, sub_r, sub_used = sub_table_counts(con, set(wanted), loan_ok)
#
#     # ---- All other questions from parent tables (distinct values = options) ----
#     fam_cols = set(con.execute("SELECT * FROM fam LIMIT 0").df().columns)
#     loan_cols = set(con.execute("SELECT * FROM loan LIMIT 0").df().columns)
#     hh_cols = set(con.execute("SELECT * FROM hh LIMIT 0").df().columns)
#
#     skip = {"id", "member_index", "_district"}
#     rest = [c for c in wanted if c not in sub_used]
#     in_fam = [c for c in rest if c in fam_cols and c not in skip]
#     in_loan = [c for c in rest if c not in in_fam and c in loan_cols and c not in skip]
#     in_hh = [c for c in rest if c not in in_fam and c not in in_loan and c in hh_cols]
#     not_found = [c for c in rest if c not in in_fam + in_loan + in_hh]
#
#     multi_no_sub = sorted(set(rest) & multi - set(not_found))
#     if multi_no_sub:
#         print("WARNING: multi-select without sub-table, counted by raw stored value:", multi_no_sub)
#
#     parts = []
#     for table, cols in (("fam", in_fam), ("loan", in_loan), ("hh", in_hh)):
#         if not cols:
#             continue
#         casts = ", ".join(f'CAST("{c}" AS VARCHAR) AS "{c}"' for c in cols)
#         names = ", ".join(f'"{c}"' for c in cols)
#         parts.append(f"""
#             SELECT _district, short_name, trim(answer) AS answer
#             FROM (UNPIVOT (SELECT _district, {casts} FROM {table})
#                   ON {names} INTO NAME short_name VALUE answer)
#         """)
#
#     if parts:
#         grp = con.execute(f"""
#             SELECT _district AS District, short_name, answer, count(*) AS n
#             FROM ({" UNION ALL ".join(parts)})
#             WHERE answer IS NOT NULL AND answer <> ''
#             GROUP BY ALL
#         """).df()
#         resp = (grp.groupby(["District", "short_name"], as_index=False)["n"].sum()
#                    .rename(columns={"n": "Respondents"}))
#     else:
#         grp = pd.DataFrame(columns=["District", "short_name", "answer", "n"])
#         resp = pd.DataFrame(columns=["District", "short_name", "Respondents"])
#
#     if grp.empty and sub_c.empty:
#         raise RuntimeError("No question data found in any parquet.")
#
#     # ---- Combine: options = distinct answers found in data ----
#     counts = pd.concat([grp, sub_c], ignore_index=True).rename(
#         columns={"answer": "Options", "n": "Count"})
#     resp = pd.concat([resp, sub_r], ignore_index=True)
#
#     full = counts.merge(resp, on=["District", "short_name"])
#     full["% of respondent"] = (full["Count"] / full["Respondents"] * 100).round(2)
#
#     # Same option order in every district: by total count across all districts (desc)
#     order = (full.groupby(["short_name", "Options"], as_index=False)["Count"].sum()
#                  .rename(columns={"Count": "_total"}))
#     full = full.merge(order, on=["short_name", "Options"])
#
#     # ---- Attach vertical / question info ----
#     final = (qmeta.merge(full, on="short_name")
#                   .sort_values(["District", "v_order", "q_order", "_total", "Options"],
#                                ascending=[True, True, True, False, True]))
#
#     out_cols = ["District", "Vertical", "Question", "Options", "Count", "% of respondent"]
#     report = final[out_cols].reset_index(drop=True)
#
#     # ---------- One Excel file per vertical ----------
#     print(f"Questions from family: {len(in_fam)} | loan: {len(in_loan)} | "
#           f"survey: {len(in_hh)} | sub-tables: {len(sub_used)}")
#     for vertical in VERTICAL_SHEETS.values():
#         vdf = report[report["Vertical"] == vertical].reset_index(drop=True)
#         if vdf.empty:
#             print(f"No data for vertical: {vertical}")
#             continue
#
#         name = safe_name(vertical)
#         out_xlsx = OUT_DIR / f"{name}_option_counts.xlsx"
#         write_merged_report(vdf, out_xlsx,
#                             merge_cols=["District", "Vertical", "Question"],
#                             sheet_name=name)
#         print(f"Saved: {out_xlsx}  ({len(vdf)} rows)")
#
#     if sub_used:
#         print("Taken from sub-tables:", sub_used)
#     if in_loan:
#         print("Taken from loan table:", in_loan)
#     if numeric:
#         print("Skipped numeric questions:", sorted(numeric))
#     if not_found:
#         print("Columns not found in any parquet:", not_found)
#
#     # Districts in the input that returned no data
#     if USE_DISTRICT_FILTER:
#         found = {r[0] for r in con.execute(
#             "SELECT DISTINCT lower(_district) FROM hh").fetchall()}
#         unmatched = filters[~filters["District"].str.lower().isin(found)]
#         if not unmatched.empty:
#             unmatched.to_excel(UNMATCHED_XLSX, index=False)
#             print(f"{len(unmatched)} districts returned no rows, see: {UNMATCHED_XLSX}")
#
#     con.close()
#
#
# if __name__ == "__main__":
#     main()



##########################  final new code #################################

from pathlib import Path
import re
import duckdb
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

# ---------------- Paths (edit if needed) ----------------
BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data")
FAMILY = BASE / "family_details_rep_all.parquet"
SURVEY = BASE / "survey_data_CP_2026_rep_all.parquet"
LOAN = BASE / "loan_details_rep_all.parquet"          # put the correct path here
BOOTH_MAP = "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/booth_ac_map_id.csv"
INPUT_CSV = "/Users/abcom/Downloads/district_filter.csv"       # one column: District
LOGIC_XLSX = "/Users/abcom/Downloads/Vertcals scoring and ranking logics 2.xlsx"
OUT_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/vertical_option_counts__all")
UNMATCHED_XLSX = OUT_DIR / "unmatched_districts.xlsx"

USE_DISTRICT_FILTER = False # False = all districts

# ---------------- Multi-choice sub-tables ----------------
SUB_DIR = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/sub_table_replica")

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

LEVEL_INFO = {                     # level -> (parent temp table, join keys)
    "family": ("fam",  ["id", "member_index"]),
    "loan":   ("loan", ["id", "member_index"]),
    "main":   ("hh",   ["id"]),
}

# ---------------- Verticals ----------------
# Sheet name in the workbook -> vertical name shown in output
VERTICAL_SHEETS = {
    "Agriculture": "Agriculture",
    "Education": "Education",
    "Employment": "Employment",
    "Financial Comfort": "Financial Comfort",
    "Govt Rating": "Govt Rating",
    "Healthcare": "Healthcare",
    "Law and Order": "Law and Order",
    "Power_Electricity": "Power_Electricity",
    "Water_Resource_&_Sanitation": "Water_Resource_&_Sanitation",
    "Social_discrimination": "Social_Discrimination",
}

# Questions not in any vertical sheet: short_name -> (vertical, question text)
EXTRA_QUESTIONS = {
    "no_of_members": ("Household Profile",
                      "How many members are there in the family (including Respondent)?"),
    "family_age": ("Household Profile", "Age of the family member"),
    "house_hold_income_other_sources": ("Financial Comfort",
                                        "What is the household income from other sources?"),
    "size_of_residential_land":     ("Financial Comfort", "Size of Residential Land Owned"),
    "size_of_non_agri_fallow_land": ("Financial Comfort", "Size of Non Agricultural Fallow Land Owned"),
    "size_of_industrial_land":      ("Financial Comfort", "Size of Industrial Land Owned"),
    "size_of_inst_land":            ("Financial Comfort", "Size of Institutional Land Owned"),
    "size_of_commercial_land":      ("Financial Comfort", "Size of Commercial Land Owned"),
    "size_of_other_land":           ("Financial Comfort", "Size of Other specified Land Owned"),
}

OUTPUT_VERTICALS = list(dict.fromkeys(
    list(VERTICAL_SHEETS.values()) + [v for v, _ in EXTRA_QUESTIONS.values()]))

# ---------------- Numeric bands ----------------
# Each band: (label, upper_limit) -> value <= upper_limit
#            (label, upper_limit, False) -> value < upper_limit
#            (label, None) -> everything above (last band)
# "lo": values below this are labelled "Below <lo>"
BANDS_MEMBERS = {"lo": 1, "bands": [
    ("1", 1), ("2", 2), ("3 - 4", 4), ("5 - 6", 6), ("7 - 8", 8),
    ("9 - 10", 10), ("11+", None)]}

BANDS_AGE = {"lo": 0, "bands": [
    ("Less than 6 years", 5), ("6 to 14 years", 14), ("15 to 17 years", 17),
    ("18 to 25 years", 25), ("26 to 35 years", 35), ("36 to 55 years", 55),
    ("56 to 60 years", 60), ("61 to 70 years", 70), ("71 years and above", None)]}

BANDS_INCOME = {"lo": 0, "bands": [
    ("0 to 5,000", 5000), ("5,001 to 10,000", 10000), ("10,001 to 15,000", 15000),
    ("15,001 to 25,000", 25000), ("25,001 to 40,000", 40000), ("40,001 to 60,000", 60000),
    ("60,001 to 1,00,000", 100000), ("Above 1,00,000", None)]}

BANDS_ACRE = {"lo": 0, "bands": [
    ("0 to 1", 1), ("1 to 2.5", 2.5), ("2.5 to 5", 5), ("5 to 10", 10),
    ("10 to 25", 25), ("25 to 50", 50), ("50 to 100", 100), ("Above 100", None)]}

BANDS_SQFT = {"lo": 0, "bands": [
    ("0 to 500", 500), ("501 to 1,000", 1000), ("1,001 to 2,000", 2000),
    ("2,001 to 5,000", 5000), ("5,001 to 10,000", 10000), ("10,001 to 25,000", 25000),
    ("25,001 – 50,000", 50000), ("50,001 – 1,00,000", 100000), ("Above 1,00,000", None)]}

BANDS_LOAN = {"lo": 1, "bands": [
    ("1 - 50,000", 50000), ("50,001 - 1,00,000", 100000),
    ("1,00,001 - 2,00,000", 200000), ("2,00,001 - 5,00,000", 500000),
    ("5,00,001 - 10,00,000", 1000000), ("10,00,001 - 25,00,000", 2500000),
    ("25,00,001 - 50,00,000", 5000000), ("50,00,001 - 1,00,00,000", 10000000),
    ("Above 1,00,00,000", None)]}

BANDS_LOAN_COUNT = {"lo": 1, "bands": [
    ("1 loan", 1), ("2 loans", 2), ("3 loans", 3), ("4-5 loans", 5),
    ("More than 5 loans", None)]}

BANDS_SAVINGS = {"lo": 0, "bands": [
    ("0-500", 500), ("501-1000", 1000), ("1,001 - 2,000", 2000), ("2,001 - 5,000", 5000),
    ("5,001 - 10,000", 10000), ("10,001 - 25,000", 25000), ("25,001 - 50,000", 50000),
    ("50,001 - 1,00,000", 100000), (">1,00,000", None)]}

# short_name -> band settings
#   "land": "acre" / "sqft" -> convert using the unit column first
#   "floor": True -> use whole number (for age)
NUMERIC_QUESTIONS = {
    "no_of_members":                   {"bands": BANDS_MEMBERS},
    "family_age":                      {"bands": BANDS_AGE, "floor": True},
    "family_total_monthly_income":     {"bands": BANDS_INCOME},
    "house_hold_income_other_sources": {"bands": BANDS_INCOME},
    "size_of_agri_land_owned":         {"bands": BANDS_ACRE, "land": "acre"},
    "size_of_residential_land":        {"bands": BANDS_SQFT, "land": "sqft"},
    "size_of_non_agri_fallow_land":    {"bands": BANDS_SQFT, "land": "sqft"},
    "size_of_industrial_land":         {"bands": BANDS_SQFT, "land": "sqft"},
    "size_of_inst_land":               {"bands": BANDS_SQFT, "land": "sqft"},
    "size_of_commercial_land":         {"bands": BANDS_SQFT, "land": "sqft"},
    "size_of_other_land":              {"bands": BANDS_SQFT, "land": "sqft"},
    "income_loan_taken_amount":        {"bands": BANDS_LOAN},
    "2_months_saving_free_bijli_scheme":      {"bands": BANDS_SAVINGS},
    "bus_monthly_savings":                    {"bands": BANDS_SAVINGS},
    "save_in_one_year_free_treatment_scheme": {"bands": BANDS_SAVINGS},
    "pension_monthly_income":                 {"bands": BANDS_SAVINGS},
    "total_no_loans_repaying": {"bands": BANDS_LOAN_COUNT},
}

# Numeric questions shown as their exact whole-number value (1, 2, 3...)
RAW_NUMERIC = set()

# ---------------- Land units ----------------
# Unit column for each land question (CHECK these names in your survey parquet).
LAND_UNIT_COL = {sn: f"{sn}_unit" for sn, c in NUMERIC_QUESTIONS.items() if c.get("land")}
# Unit assumed if the unit column does not exist / is empty
LAND_DEFAULT_UNIT = {sn: "acre" for sn in LAND_UNIT_COL}
LAND_DEFAULT_UNIT["size_of_residential_land"] = "marla"

# 1 unit = how many sq ft  (Punjab: 1 marla = 272.25 sq ft, 1 kanal = 20 marla, 1 acre = 8 kanal)
# 1 acre = 8 Kanal = 160 Marla = 40 Biswa = 2 Bigha = 4,840 Gaj = 43,560 sq ft
UNIT_TO_SQFT = {
    "acre": 43560, "acres": 43560, "killa": 43560, "kila": 43560,
    "bigha": 21780, "bighas": 21780,
    "kanal": 5445, "kanals": 5445,
    "biswa": 1089, "biswas": 1089, "biswe": 1089,
    "marla": 272.25, "marlas": 272.25,
    "gaj": 9, "sqyd": 9, "sqyard": 9, "sqyards": 9, "squareyard": 9, "squareyards": 9,
    "sqft": 1, "sqfeet": 1, "squarefeet": 1, "squarefoot": 1, "feet": 1, "ft": 1,
    "sqm": 10.7639, "sqmt": 10.7639, "sqmeter": 10.7639, "squaremeter": 10.7639,
    "squaremetre": 10.7639,
    "hectare": 107639.1, "hectares": 107639.1,
}
TARGET_SQFT = {"acre": 43560, "sqft": 1}


# ---------------- Helpers ----------------
def safe_name(s):
    """File/sheet-safe name: Water_Resource_&_Sanitation -> Water_Resource_and_Sanitation"""
    s = s.replace("&", "and")
    s = re.sub(r"[^A-Za-z0-9 _.-]", "", s).strip().replace(" ", "_")
    return re.sub(r"_+", "_", s)


def sql_str(s):
    return "'" + str(s).replace("'", "''") + "'"


def load_filters(path):
    df = pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
    df.columns = df.columns.str.strip()
    if "District" not in df.columns:
        raise ValueError("Input CSV must have a 'District' column")
    df = df[["District"]].dropna()
    df["District"] = df["District"].str.strip()
    return df.drop_duplicates()


def load_question_map(path):
    """Vertical, short_name, question text and order. Options are NOT taken from Excel."""
    frames = []
    for sheet, vertical in VERTICAL_SHEETS.items():
        df = pd.read_excel(path, sheet_name=sheet, dtype=str)
        df.columns = df.columns.astype(str).str.strip()
        df = df.rename(columns={"Perticular Question": "Question",
                                "Particulars Question": "Question"})
        df = df[["Question", "short_name", "Question Category", "Option Name"]].copy()
        df = df[df["short_name"].notna()]
        df = df.apply(lambda s: s.str.strip() if s.dtype == object else s)
        df["Vertical"] = vertical
        frames.append(df)

    q = pd.concat(frames, ignore_index=True)

    numeric = set(q.loc[q["Option Name"].fillna("").str.contains(
        r"^(?:max|min)\b|numeric", case=False, regex=True), "short_name"])
    multi = set(q.loc[q["Question Category"].notna() & (q["Question Category"] != ""),
                      "short_name"])

    qmeta = q.drop_duplicates(["Vertical", "short_name"])[["Vertical", "Question", "short_name"]].copy()
    qmeta["q_order"] = qmeta.groupby("Vertical").cumcount()

    # Extra questions (not in any sheet) go at the end of their vertical
    extra = pd.DataFrame([{"Vertical": v, "Question": t, "short_name": sn}
                          for sn, (v, t) in EXTRA_QUESTIONS.items()])
    if not extra.empty:
        extra["q_order"] = 1000 + extra.groupby("Vertical").cumcount()
        qmeta = pd.concat([qmeta, extra], ignore_index=True).drop_duplicates(["Vertical", "short_name"])

    qmeta["v_order"] = qmeta["Vertical"].map({v: i for i, v in enumerate(OUTPUT_VERTICALS)})

    # Numeric questions with no bands defined are skipped
    numeric_skip = numeric - set(NUMERIC_QUESTIONS) - RAW_NUMERIC
    qmeta = qmeta[~qmeta["short_name"].isin(numeric_skip)]
    return qmeta[["Vertical", "v_order", "Question", "short_name", "q_order"]], multi, numeric_skip


def band_case(v, spec):
    """SQL CASE that turns numeric expression v into a band label."""
    parts = []
    lo = spec.get("lo")
    if lo is not None:
        parts.append(f"WHEN {v} < {lo} THEN {sql_str(f'Below {lo}')}")
    closed = False
    for b in spec["bands"]:
        label, hi = b[0], b[1]
        inclusive = b[2] if len(b) > 2 else True
        if hi is None:
            parts.append(f"ELSE {sql_str(label)}")
            closed = True
            break
        parts.append(f"WHEN {v} {'<=' if inclusive else '<'} {hi} THEN {sql_str(label)}")
    if not closed:
        parts.append("ELSE 'Above range'")
    return "CASE " + " ".join(parts) + " END"


def unit_factor_sql(ucol, target):
    """SQL expression: multiply value by this to convert its unit to the target unit."""
    t = TARGET_SQFT[target]
    whens = " ".join(f"WHEN {sql_str(k)} THEN {v / t}" for k, v in UNIT_TO_SQFT.items())
    return f"""(CASE regexp_replace(lower(CAST("{ucol}" AS VARCHAR)), '[^a-z]', '', 'g') {whens} END)"""

LAND_UNIT_FIRST = re.compile(r"([a-z][a-z .]*?)\s*[-:]\s*(\d+(?:\.\d+)?)")   # Acre-2, Kanal-4.5
LAND_NUM_FIRST = re.compile(r"(\d+(?:\.\d+)?)\s*([a-z][a-z .]*)?")           # 2 Acre, 5 kanal



def band_label(v, spec):
    """Python version of band_case: number -> band label."""
    lo = spec.get("lo")
    if lo is not None and v < lo:
        return f"Below {lo}"
    for b in spec["bands"]:
        label, hi = b[0], b[1]
        inclusive = b[2] if len(b) > 2 else True
        if hi is None:
            return label
        if (v <= hi) if inclusive else (v < hi):
            return label
    return "Above range"

def land_to_sqft(text, default_unit):
    """'Acre-2' / 'Kanal-4 Marla-5' / '2 Acre' -> sq ft. Returns (sqft, None) or (None, error)."""
    s = str(text).lower().replace(",", "").strip()

    pairs = [(num, unit) for unit, num in LAND_UNIT_FIRST.findall(s)]
    if not pairs:
        pairs = LAND_NUM_FIRST.findall(s)
    if not pairs:
        return None, "Invalid value"

    total = 0.0
    for num, unit in pairs:
        u = re.sub(r"[^a-z]", "", unit or "") or default_unit
        if u not in UNIT_TO_SQFT:
            return None, "Unknown unit"
        total += float(num) * UNIT_TO_SQFT[u]
    return total, None


def land_counts(con, table, sn, cfg):
    """Land question with value + unit in the same text field."""
    df = con.execute(f"""
        SELECT _district AS District, trim(CAST("{sn}" AS VARCHAR)) AS val, count(*) AS n
        FROM {table}
        WHERE "{sn}" IS NOT NULL AND trim(CAST("{sn}" AS VARCHAR)) <> ''
        GROUP BY ALL
    """).df()
    default = LAND_DEFAULT_UNIT.get(sn, cfg["land"])
    target = TARGET_SQFT[cfg["land"]]

    parsed = {v: land_to_sqft(v, default) for v in df["val"].unique()}
    labels, bad = [], {}
    for v in df["val"]:
        sqft, err = parsed[v]
        if err:
            bad[v] = err
            labels.append(err)
        else:
            labels.append(band_label(sqft / target, cfg["bands"]))
    if bad:
        units = sorted({re.sub(r"[^a-z]", "", v.lower().split("-")[0]) for v, e in bad.items()
                        if e == "Unknown unit"})
        print(f"WARNING: {sn} - {len(bad)} values could not be read. "
              f"Unknown units: {units} | samples: {list(bad.items())[:5]}")

    df["answer"] = labels
    df["short_name"] = sn
    return df.groupby(["District", "short_name", "answer"], as_index=False)["n"].sum()


def numeric_counts(con, wanted, sources):
    """Banded counts for numeric questions. sources = [(table, column_set), ...] in priority order."""
    frames, used = [], []
    for sn in list(NUMERIC_QUESTIONS) + sorted(RAW_NUMERIC):
        if sn not in wanted:
            continue
        table, cols = next(((t, c) for t, c in sources if sn in c), (None, None))
        if table is None:
            continue

        cfg = NUMERIC_QUESTIONS.get(sn, {})
        # Land with no separate unit column -> read number + unit from the text
        if cfg.get("land") and LAND_UNIT_COL.get(sn) not in cols:
            frames.append(land_counts(con, table, sn, cfg))
            used.append(sn)
            continue
        raw = f"""TRY_CAST(replace(trim(CAST("{sn}" AS VARCHAR)), ',', '') AS DOUBLE)"""
        fac = "1"

        if cfg.get("land"):
            target = cfg["land"]
            ucol = LAND_UNIT_COL.get(sn)
            default = LAND_DEFAULT_UNIT.get(sn, target)
            const = UNIT_TO_SQFT[default] / TARGET_SQFT[target]
            if ucol in cols:
                fac = f"""COALESCE({unit_factor_sql(ucol, target)},
                          CASE WHEN "{ucol}" IS NULL OR trim(CAST("{ucol}" AS VARCHAR)) = ''
                               THEN {const} END)"""
                unknown = con.execute(f"""
                    SELECT DISTINCT CAST("{ucol}" AS VARCHAR) AS unit FROM {table}
                    WHERE "{sn}" IS NOT NULL AND {fac} IS NULL""").df()
                if not unknown.empty:
                    print(f"WARNING: unknown land units in {ucol}: {unknown['unit'].tolist()}"
                          f" -> add them to UNIT_TO_SQFT")
            else:
                fac = str(const)
                print(f"WARNING: unit column '{ucol}' not found, {sn} assumed in '{default}'")

        v = f"({raw} * {fac})"
        if cfg.get("floor"):
            v = f"floor({v})"

        if sn in RAW_NUMERIC:
            label = f"CAST(CAST(round({raw}) AS BIGINT) AS VARCHAR)"
        else:
            label = band_case(v, cfg["bands"])

        expr = f"""CASE WHEN {raw} IS NULL THEN 'Invalid value'
                        WHEN ({fac}) IS NULL THEN 'Unknown unit'
                        ELSE {label} END"""
        df = con.execute(f"""
            SELECT _district AS District, {sql_str(sn)} AS short_name, {expr} AS answer, count(*) AS n
            FROM {table}
            WHERE "{sn}" IS NOT NULL AND trim(CAST("{sn}" AS VARCHAR)) <> ''
            GROUP BY ALL
        """).df()
        frames.append(df)
        used.append(sn)

    cols_c = ["District", "short_name", "answer", "n"]
    out = pd.concat(frames, ignore_index=True)[cols_c] if frames else pd.DataFrame(columns=cols_c)
    return out, used


def sub_table_counts(con, wanted, loan_ok):
    """Counts for multi-choice questions read from their own sub-table parquet."""
    counts, resps, used = [], [], []
    for sn, cfg in SUB_TABLES.items():
        if sn not in wanted:
            continue
        f = Path(cfg["file"])
        level = cfg["level"]
        if not f.exists():
            print(f"WARNING: sub-table not found for {sn}: {f}")
            continue
        if level == "loan" and not loan_ok:
            print(f"WARNING: loan table missing, skipped sub-table question: {sn}")
            continue

        parent, keys = LEVEL_INFO[level]
        val = cfg.get("value_col", sn)
        on = " AND ".join(f's."{k}" = p."{k}"' for k in keys)
        rkey = " || '|' || ".join(f'CAST(s."{k}" AS VARCHAR)' for k in keys)

        con.execute(f"""
            CREATE OR REPLACE TEMP TABLE sub_tmp AS
            SELECT DISTINCT p._district AS District, {rkey} AS rkey,
                   trim(CAST(s."{val}" AS VARCHAR)) AS answer
            FROM read_parquet(?) s
            JOIN {parent} p ON {on}
            WHERE s."{val}" IS NOT NULL AND trim(CAST(s."{val}" AS VARCHAR)) <> ''
        """, [str(f)])

        c = con.execute("""SELECT District, answer, count(DISTINCT rkey) AS n
                           FROM sub_tmp GROUP BY ALL""").df()
        r = con.execute("""SELECT District, count(DISTINCT rkey) AS Respondents
                           FROM sub_tmp GROUP BY ALL""").df()
        c["short_name"] = sn
        r["short_name"] = sn
        counts.append(c)
        resps.append(r)
        used.append(sn)

    cols_c = ["District", "short_name", "answer", "n"]
    cols_r = ["District", "short_name", "Respondents"]
    c_all = pd.concat(counts, ignore_index=True)[cols_c] if counts else pd.DataFrame(columns=cols_c)
    r_all = pd.concat(resps, ignore_index=True)[cols_r] if resps else pd.DataFrame(columns=cols_r)
    return c_all, r_all, used


def write_merged_report(df, path, merge_cols, pct_col="% of respondent", sheet_name="Report"):
    """Writes df to Excel and merges repeated values in merge_cols (hierarchically)."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    headers = list(df.columns)
    ws.append(headers)
    for row in df.itertuples(index=False):
        ws.append(list(row))

    thin = Side(style="thin", color="999999")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for c in range(1, len(headers) + 1):
        cell = ws.cell(1, c)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="D9E1F2")
        cell.alignment = center

    pct_idx = headers.index(pct_col) + 1
    for r in range(2, len(df) + 2):
        for c in range(1, len(headers) + 1):
            ws.cell(r, c).border = border
        ws.cell(r, pct_idx).number_format = "0.00"

    # Merge runs: a column merges only while it AND all columns to its left are the same
    n = len(df)
    vals = df[merge_cols].astype(str).values
    for ci, col in enumerate(merge_cols):
        col_idx = headers.index(col) + 1
        start = 0
        for i in range(1, n + 1):
            if i == n or tuple(vals[i][:ci + 1]) != tuple(vals[start][:ci + 1]):
                if i - start > 1:
                    ws.merge_cells(start_row=start + 2, start_column=col_idx,
                                   end_row=i + 1, end_column=col_idx)
                ws.cell(start + 2, col_idx).alignment = center
                start = i

    widths = {"Question": 60, "Options": 45}
    for c, h in enumerate(headers, start=1):
        ws.column_dimensions[get_column_letter(c)].width = widths.get(h, 18)

    ws.freeze_panes = "A2"
    wb.save(path)


# ---------------- Main ----------------
def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    qmeta, multi, numeric_skip = load_question_map(LOGIC_XLSX)

    con = duckdb.connect()
    if USE_DISTRICT_FILTER:
        filters = load_filters(INPUT_CSV)
        con.register("filters", filters)
        geo_join = """
            FROM filters f
            JOIN read_csv_auto(?) bami
              ON lower(trim(bami."disrtictName")) = lower(f.District)
        """
    else:
        geo_join = "FROM read_csv_auto(?) bami"

    # Household (CP Main) level
    con.execute(f"""
        CREATE TEMP TABLE hh AS
        SELECT trim(bami."disrtictName") AS _district, sdcf.*
        {geo_join}
        JOIN read_parquet(?) sdcf ON sdcf.booth_id = bami.id
        WHERE sdcf.ready_for_survey = 'Yes'
    """, [str(BOOTH_MAP), str(SURVEY)])

    # Member (Family table) level
    con.execute("""
        CREATE TEMP TABLE fam AS
        SELECT h._district, fd.*
        FROM hh h
        JOIN read_parquet(?) fd ON fd.id = h.id
    """, [str(FAMILY)])

    # Loan level - skipped if file not found
    loan_ok = Path(LOAN).exists()
    if loan_ok:
        con.execute("""
            CREATE TEMP TABLE loan AS
            SELECT h._district, ld.*
            FROM hh h
            JOIN read_parquet(?) ld ON ld.id = h.id
        """, [str(LOAN)])
    else:
        print(f"WARNING: loan file not found, loan questions skipped: {LOAN}")
        con.execute("CREATE TEMP TABLE loan AS SELECT _district FROM hh LIMIT 0")

    fam_cols = set(con.execute("SELECT * FROM fam LIMIT 0").df().columns)
    loan_cols = set(con.execute("SELECT * FROM loan LIMIT 0").df().columns)
    hh_cols = set(con.execute("SELECT * FROM hh LIMIT 0").df().columns)
    skip = {"id", "member_index", "_district"}
    sources = [("fam", fam_cols - skip), ("loan", loan_cols - skip), ("hh", hh_cols - skip)]

    wanted = set(qmeta["short_name"].unique())

    # ---- 1. Multi-choice questions from sub-tables ----
    sub_c, sub_r, sub_used = sub_table_counts(con, wanted, loan_ok)

    # ---- 2. Numeric questions -> bands ----
    num_c, num_used = numeric_counts(con, wanted, sources)
    num_r = (num_c.groupby(["District", "short_name"], as_index=False)["n"].sum()
                  .rename(columns={"n": "Respondents"}))

    # ---- 3. All other questions: distinct values = options ----
    rest = sorted(wanted - set(sub_used) - set(num_used))
    in_fam = [c for c in rest if c in sources[0][1]]
    in_loan = [c for c in rest if c not in in_fam and c in sources[1][1]]
    in_hh = [c for c in rest if c not in in_fam and c not in in_loan and c in sources[2][1]]
    not_found = [c for c in rest if c not in in_fam + in_loan + in_hh]

    multi_no_sub = sorted((set(rest) & multi) - set(not_found))
    if multi_no_sub:
        print("WARNING: multi-select without sub-table, counted by raw stored value:", multi_no_sub)

    parts = []
    for table, cols in (("fam", in_fam), ("loan", in_loan), ("hh", in_hh)):
        if not cols:
            continue
        casts = ", ".join(f'CAST("{c}" AS VARCHAR) AS "{c}"' for c in cols)
        names = ", ".join(f'"{c}"' for c in cols)
        parts.append(f"""
            SELECT _district, short_name, trim(answer) AS answer
            FROM (UNPIVOT (SELECT _district, {casts} FROM {table})
                  ON {names} INTO NAME short_name VALUE answer)
        """)

    if parts:
        grp = con.execute(f"""
            SELECT _district AS District, short_name, answer, count(*) AS n
            FROM ({" UNION ALL ".join(parts)})
            WHERE answer IS NOT NULL AND answer <> ''
            GROUP BY ALL
        """).df()
    else:
        grp = pd.DataFrame(columns=["District", "short_name", "answer", "n"])
    grp_r = (grp.groupby(["District", "short_name"], as_index=False)["n"].sum()
                .rename(columns={"n": "Respondents"}))

    # ---- Combine ----
    counts = pd.concat([grp, sub_c, num_c], ignore_index=True).rename(
        columns={"answer": "Options", "n": "Count"})
    if counts.empty:
        raise RuntimeError("No question data found in any parquet.")
    resp = pd.concat([grp_r, sub_r, num_r], ignore_index=True)

    full = counts.merge(resp, on=["District", "short_name"])
    full["% of respondent"] = (full["Count"] / full["Respondents"] * 100).round(2)

    # ---- Option order: bands in defined order, raw numbers ascending, others by total count ----
    band_rank = {(sn, b[0]): i for sn, cfg in NUMERIC_QUESTIONS.items()
                 for i, b in enumerate(cfg["bands"]["bands"])}
    totals = full.groupby(["short_name", "Options"])["Count"].sum().to_dict()

    def rank(sn, opt):
        if sn in NUMERIC_QUESTIONS:
            return band_rank.get((sn, opt), 900)
        if sn in RAW_NUMERIC:
            try:
                return float(opt)
            except ValueError:
                return 900
        return -totals[(sn, opt)]

    full["_rank"] = [rank(s, o) for s, o in zip(full["short_name"], full["Options"])]

    # ---- Attach vertical / question info ----
    final = (qmeta.merge(full, on="short_name")
                  .sort_values(["District", "v_order", "q_order", "_rank", "Options"]))

    out_cols = ["District", "Vertical", "Question", "Options", "Count", "% of respondent"]
    report = final[out_cols].reset_index(drop=True)

    # ---------- One Excel file per vertical ----------
    print(f"Questions -> family: {len(in_fam)} | loan: {len(in_loan)} | survey: {len(in_hh)} | "
          f"sub-tables: {len(sub_used)} | banded numeric: {len(num_used)}")
    for vertical in OUTPUT_VERTICALS:
        vdf = report[report["Vertical"] == vertical].reset_index(drop=True)
        if vdf.empty:
            print(f"No data for vertical: {vertical}")
            continue

        name = safe_name(vertical)
        out_xlsx = OUT_DIR / f"{name}_option_counts.xlsx"
        write_merged_report(vdf, out_xlsx,
                            merge_cols=["District", "Vertical", "Question"],
                            sheet_name=name)
        print(f"Saved: {out_xlsx}  ({len(vdf)} rows)")

    if sub_used:
        print("Taken from sub-tables:", sub_used)
    if num_used:
        print("Banded numeric questions:", num_used)
    if numeric_skip:
        print("Skipped numeric questions (no bands defined):", sorted(numeric_skip))
    if not_found:
        print("Columns not found in any parquet:", not_found)

    # Districts in the input that returned no data
    if USE_DISTRICT_FILTER:
        found = {r[0] for r in con.execute(
            "SELECT DISTINCT lower(_district) FROM hh").fetchall()}
        unmatched = filters[~filters["District"].str.lower().isin(found)]
        if not unmatched.empty:
            unmatched.to_excel(UNMATCHED_XLSX, index=False)
            print(f"{len(unmatched)} districts returned no rows, see: {UNMATCHED_XLSX}")

    con.close()


if __name__ == "__main__":
    main()