# # from pathlib import Path
# #
# # import duckdb
# # import pandas as pd
# #
# # # ---- Paths (edit if needed) ----
# # BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/raw_data_input_files")
# # FAMILY = BASE / "family_details.parquet"
# # SURVEY = BASE / "survey_data_CP_2026_final.parquet"
# # BOOTH_MAP = "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/booth_ac_map_id.csv"
# # INPUT_CSV = "/Users/abcom/Downloads/booth_filter.csv"   # columns: District, Assembly, Booth
# # OUTPUT_CSV = "/Users/abcom/Downloads/my_work/CP data Duck DB/sub_caste_other_values/family_sub_caste_other_output.csv"
# # UNMATCHED_CSV = BASE / "unmatched_booths.csv"
# #
# # COLS = ["District", "Assembly", "Booth"]
# #
# #
# # def load_filters(path):
# #     # sep=None auto-detects comma or tab
# #     df = pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
# #     df.columns = df.columns.str.strip()
# #     missing = set(COLS) - set(df.columns)
# #     if missing:
# #         raise ValueError(f"Missing columns in input CSV: {sorted(missing)}")
# #     df = df[COLS].dropna()
# #     df = df.apply(lambda s: s.str.strip())
# #     return df.drop_duplicates()
# #
# #
# # def main():
# #     filters = load_filters(INPUT_CSV)
# #     con = duckdb.connect()
# #     con.register("filters", filters)
# #
# #     query = """
# #         SELECT bami."disrtictName", bami."assemblyName", bami."boothName",
# #             fd.id, fd.member_index, fd.family_religion, fd.family_caste_category,
# #                fd.family_sub_caste, fd."family_sub_caste_Other"
# #         FROM filters f
# #         JOIN read_csv_auto(?) bami
# #           ON lower(trim(bami."disrtictName")) = lower(f.District)
# #          AND lower(trim(bami."assemblyName")) = lower(f.Assembly)
# #          AND lower(trim(bami."boothName"))    = lower(f.Booth)
# #         JOIN read_parquet(?) sdcf ON sdcf.booth_id = bami.id
# #         JOIN read_parquet(?) fd   ON fd.id = sdcf.id
# #         WHERE sdcf.ready_for_survey = 'Yes'
# #           -- AND fd.family_sub_caste LIKE 'Other%'
# #         ORDER BY 1, 2, 3
# #     """
# #     result = con.execute(query, [str(BOOTH_MAP), str(SURVEY), str(FAMILY)]).df()
# #     result.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
# #     print(f"Input booths: {len(filters)} | Rows fetched: {len(result)}")
# #     print(f"Saved: {OUTPUT_CSV}")
# #
# #     # Input rows that returned no data
# #     found = {
# #         tuple(str(v).strip().lower() for v in row)
# #         for row in result[["disrtictName", "assemblyName", "boothName"]].itertuples(index=False)
# #     }
# #     keys = [tuple(v.lower() for v in row) for row in filters.itertuples(index=False)]
# #     unmatched = filters[[k not in found for k in keys]]
# #     if not unmatched.empty:
# #         unmatched.to_csv(UNMATCHED_CSV, index=False, encoding="utf-8-sig")
# #         print(f"{len(unmatched)} booths returned no rows, see: {UNMATCHED_CSV}")
# #
# #     con.close()
# #
# #
# # if __name__ == "__main__":
# #     main()
#
#
#
# ########### other handled code ################
#
#
# from pathlib import Path
# import duckdb
# import pandas as pd
#
# # ---- Paths (edit if needed) ----
#
# BASE = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/raw_data_input_files")
# FAMILY = BASE / "family_details.parquet"
# SURVEY = BASE / "survey_data_CP_2026_final.parquet"
# BOOTH_MAP = "/Users/abcom/Downloads/my_work/CP data Duck DB/full_replica_data/booth_ac_map_id.csv"
# INPUT_CSV = "/Users/abcom/Downloads/booth_filter.csv"   # columns: District, Assembly, Booth
# OUTPUT_CSV = "/Users/abcom/Downloads/my_work/CP data Duck DB/sub_caste_other_values/family_sub_caste_other_handled.csv"
# UNMATCHED_CSV = BASE / "unmatched_booths.csv"
#
# COLS = ["District", "Assembly", "Booth"]
#
#
# def load_filters(path):
#     # sep=None auto-detects comma or tab
#     df = pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
#     df.columns = df.columns.str.strip()
#     missing = set(COLS) - set(df.columns)
#     if missing:
#         raise ValueError(f"Missing columns in input CSV: {sorted(missing)}")
#     df = df[COLS].dropna()
#     df = df.apply(lambda s: s.str.strip())
#     return df.drop_duplicates()
#
#
# def main():
#     filters = load_filters(INPUT_CSV)
#     con = duckdb.connect()
#     con.register("filters", filters)
#
#     query = """
#         SELECT bami."disrtictName", bami."assemblyName", bami."boothName",
#                 fd.id, fd.member_index, fd.family_religion, fd.family_caste_category,
#                CASE WHEN regexp_matches(fd.family_sub_caste, '^ *other *[-–—]', 'i')
#                     THEN 'Other'
#                     ELSE fd.family_sub_caste
#                END AS family_sub_caste,
#                CASE WHEN regexp_matches(fd.family_sub_caste, '^ *other *[-–—]', 'i')
#                     THEN coalesce(
#                          nullif(trim(regexp_extract(fd.family_sub_caste, '^ *other *[-–—](.*)$', 1, 'i')), ''),
#                          fd."family_sub_caste_Other")
#                     ELSE fd."family_sub_caste_Other"
#                END AS "family_sub_caste_Other"
#         FROM filters f
#         JOIN read_csv_auto(?) bami
#           ON lower(trim(bami."disrtictName")) = lower(f.District)
#          AND lower(trim(bami."assemblyName")) = lower(f.Assembly)
#          AND lower(trim(bami."boothName"))    = lower(f.Booth)
#         JOIN read_parquet(?) sdcf ON sdcf.booth_id = bami.id
#         JOIN read_parquet(?) fd   ON fd.id = sdcf.id
#         WHERE sdcf.ready_for_survey = 'Yes'
#         ORDER BY 1, 2, 3
#     """
#     result = con.execute(query, [str(BOOTH_MAP), str(SURVEY), str(FAMILY)]).df()
#     result.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
#     print(f"Input booths: {len(filters)} | Rows fetched: {len(result)}")
#     print(f"Saved: {OUTPUT_CSV}")
#
#     # Input rows that returned no data
#     found = {
#         tuple(str(v).strip().lower() for v in row)
#         for row in result[["disrtictName", "assemblyName", "boothName"]].itertuples(index=False)
#     }
#     keys = [tuple(v.lower() for v in row) for row in filters.itertuples(index=False)]
#     unmatched = filters[[k not in found for k in keys]]
#     if not unmatched.empty:
#         unmatched.to_csv(UNMATCHED_CSV, index=False, encoding="utf-8-sig")
#         print(f"{len(unmatched)} booths returned no rows, see: {UNMATCHED_CSV}")
#
#     con.close()
#
#
# if __name__ == "__main__":
#     main()

#
#
#
# import duckdb
# f = "/Users/abcom/Downloads/my_work/CP data Duck DB/raw_data_input_files/survey_data_CP_2026_final.parquet"
#
# # columns related to land
# print([c for c in duckdb.sql(f"SELECT * FROM read_parquet('{f}') LIMIT 0").columns if "land" in c.lower()])
#
# # most common values
# print(duckdb.sql(f"""
#     SELECT CAST(size_of_agri_land_owned AS VARCHAR) AS val, count(*) AS n
#     FROM read_parquet('{f}')
#     WHERE size_of_agri_land_owned IS NOT NULL
#     GROUP BY 1 ORDER BY n DESC LIMIT 30
# """).df())


from pathlib import Path
import pandas as pd

LOGIC_XLSX = "/Users/abcom/Downloads/Vertcals scoring and ranking logics 2.xlsx"
OUT_XLSX = Path("/Users/abcom/Downloads/my_work/CP data Duck DB/vertical_unique_questions__new.xlsx")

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

# Questions added in the main script that are not in any sheet (set to {} to leave out)
# EXTRA_QUESTIONS = {
#     "Household Profile": [
#         "How many members are there in the family (including Respondent)?",
#         "Age of the family member",
#     ],
#     "Financial Comfort": [
#         "What is the household income from other sources?",
#         "Size of Residential Land Owned",
#         "Size of Non Agricultural Fallow Land Owned",
#         "Size of Industrial Land Owned",
#         "Size of Institutional Land Owned",
#         "Size of Commercial Land Owned",
#         "Size of Other specified Land Owned",
#     ],
# }


def main():
    rows = []
    for sheet, vertical in VERTICAL_SHEETS.items():
        df = pd.read_excel(LOGIC_XLSX, sheet_name=sheet, dtype=str)
        df.columns = df.columns.astype(str).str.strip()
        df = df.rename(columns={"Perticular Question": "Question",
                                "Particulars Question": "Question"})
        questions = (df["Question"].dropna().str.strip()
                       .loc[lambda s: s != ""].drop_duplicates().tolist())
        rows += [{"Vertical": vertical, "Question": q} for q in questions]
    #
    # for vertical, questions in EXTRA_QUESTIONS.items():
    #     rows += [{"Vertical": vertical, "Question": q} for q in questions]

    out = pd.DataFrame(rows).drop_duplicates(["Vertical", "Question"])
    out.to_excel(OUT_XLSX, index=False)

    print(out.groupby("Vertical", sort=False).size().to_string())
    print(f"\nTotal: {len(out)} questions | Saved: {OUT_XLSX}")


if __name__ == "__main__":
    main()