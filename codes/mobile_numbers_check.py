# import pandas as pd
# import re
#
# # ================= CONFIGURATION =================
#
# input_file = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/outlier_agri/farmer_details_final.csv"
# output_file = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/outlier_agri/mobile_validation_report.xlsx"
#
# mobile_col = "Mobile Number"
# household_col = "Household ID"
#
# # Minimum consecutive digits for sequential validation
# sequence_length = 6
#
# # Known placeholder / test numbers
# placeholder_numbers = {
#     "0000000000",
#     "1111111111",
#     "1234567890",
#     "0123456789",
#     "9876543210",
#     "9999999999",
#     "9000000000",
#     "8888888888",
#     "7777777777",
#     "6666666666",
#     "1234512345",
#     "9999900000"
# }
#
# # ================= READ EXCEL =================
#
# df = pd.read_csv(
#     input_file,
#     dtype={mobile_col: str, household_col: str}
# )
#
# # Normalize mobile numbers
# mobile = (
#     df[mobile_col]
#     .fillna("")
#     .str.strip()
#     .str.replace(r"\.0$", "", regex=True)
# )
#
# df["normalized_mobile"] = mobile
#
# # ================= VALIDATION =================
#
# # 1. Invalid length or non-numeric value
# df["invalid_length"] = ~mobile.str.fullmatch(r"[0-9]{10}")
#
# # 2. Invalid prefix
# df["invalid_prefix"] = ~mobile.str.match(r"^[6789]")
#
# # 3. All-same digit
# df["all_same_digit"] = mobile.str.fullmatch(r"([0-9])\1{9}")
#
# # 4. Sequential digit run
# ascending = "01234567890123456789"
# descending = "98765432109876543210"
#
# sequences = {
#     seq[i:i + sequence_length]
#     for seq in [ascending, descending]
#     for i in range(len(seq) - sequence_length + 1)
# }
#
# sequence_pattern = "|".join(sorted(sequences))
#
# df["sequential_digit_run"] = mobile.str.contains(
#     sequence_pattern,
#     regex=True,
#     na=False
# )
#
# # 5. Known placeholder / test value
# df["known_placeholder"] = mobile.isin(placeholder_numbers)
#
# # 6. Same number across different households
# eligible = (
#     mobile.str.fullmatch(r"[0-9]{10}")
#     & df[household_col].notna()
#     & df[household_col].str.strip().ne("")
# )
#
# household_counts = (
#     df.loc[eligible]
#     .groupby("normalized_mobile")[household_col]
#     .nunique()
# )
#
# df["unique_household_count"] = (
#     mobile.map(household_counts)
#     .fillna(0)
#     .astype(int)
# )
#
# df["same_number_different_households"] = (
#     df["unique_household_count"] > 1
# )
#
# # ================= FINAL STATUS =================
#
# validation_rules = {
#     "invalid_length": "Invalid length",
#     "invalid_prefix": "Invalid prefix",
#     "all_same_digit": "All-same digit",
#     "sequential_digit_run": "Sequential digit run",
#     "known_placeholder": "Known placeholder / test value",
#     "same_number_different_households":
#         "Same number across different households"
# }
#
# validation_cols = list(validation_rules.keys())
#
# df["total_violations"] = df[validation_cols].sum(axis=1)
#
# df["validation_status"] = df["total_violations"].map(
#     lambda x: "Invalid" if x > 0 else "Valid"
# )
#
# df["validation_reason"] = df[validation_cols].apply(
#     lambda row: " | ".join(
#         validation_rules[col]
#         for col in validation_cols
#         if row[col]
#     ),
#     axis=1
# )
#
# # ================= SUMMARY =================
#
# summary = pd.DataFrame({
#     "Validation Rule": list(validation_rules.values()),
#     "Invalid Record Count": [
#         df[col].sum() for col in validation_cols
#     ]
# })
#
# summary["Percentage"] = (
#     summary["Invalid Record Count"] / len(df) * 100
# ).round(2)
#
# invalid_df = df[df["validation_status"] == "Invalid"]
# valid_df = df[df["validation_status"] == "Valid"]
#
# # ================= EXPORT =================
# # ================= EXPORT =================
#
# MAX_ROWS = 500000
#
# def export_to_excel(data, writer, sheet_name):
#
#     if data.empty:
#         data.to_excel(
#             writer,
#             sheet_name=sheet_name,
#             index=False
#         )
#         return
#
#     if len(data) <= MAX_ROWS:
#         data.to_excel(
#             writer,
#             sheet_name=sheet_name,
#             index=False
#         )
#         return
#
#     for i, start in enumerate(range(0, len(data), MAX_ROWS), 1):
#
#         chunk = data.iloc[start:start + MAX_ROWS]
#
#         chunk.to_excel(
#             writer,
#             sheet_name=f"{sheet_name}_{i}",
#             index=False
#         )
#
#         print(
#             f"Exported {sheet_name}_{i}: "
#             f"{len(chunk):,} records",
#             flush=True
#         )
#
#
# with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
#
#     export_to_excel(summary, writer, "Validation Summary")
#
#     export_to_excel(df, writer, "All Records")
#
#     export_to_excel(invalid_df, writer, "Invalid Records")
#
#     export_to_excel(valid_df, writer, "Valid Records")
#
#
# print(f"\nReport saved: {output_file}")
# # ================= PRINT RESULTS =================
#
# print(f"Total records   : {len(df):,}")
# print(f"Valid records   : {len(valid_df):,}")
# print(f"Invalid records : {len(invalid_df):,}")
#
# print("\nValidation Summary:")
# print(summary.to_string(index=False))
#
# print(f"\nReport saved: {output_file}")



import pandas as pd
import os

# ================= CONFIGURATION =================

input_file = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/outlier_agri/final_up/farmer_details_final_updated_family.xlsx"
reference_file = "/Users/abcom/Downloads/suspicious_to_valid_FINAL_v2_fixed.csv"

output_dir = "/Users/abcom/Downloads/my_work/CP data Duck DB/outputs/outlier_agri/final_up/mobile_validation_output"

id_col = "Household ID"
ref_id_col = "id"

mobile_col = "Mobile Number"

# Assuming id uniquely identifies a household

household_col = "Household ID"
assembly_col = "Assembly"
sequence_length = 7

os.makedirs(output_dir, exist_ok=True)
# ================= MERGE ALL SHEETS =================

print("Reading input Excel sheets...", flush=True)

sheets = pd.read_excel(
    input_file,
    sheet_name=None,
    dtype={
        id_col: str,
        mobile_col: str
    }
)

for sheet_name, sheet_df in sheets.items():
    print(f"{sheet_name}: {len(sheet_df):,} records")

df = pd.concat(
    sheets.values(),
    ignore_index=True
)

del sheets

print(f"Total merged records: {len(df):,}")
# ================= REFERENCE ID CORRECTION =================

reference_df = pd.read_csv(
    reference_file,
    dtype={ref_id_col: str}
)

# Normalize input household IDs
df[id_col] = (
    df[id_col]
    .astype("string")
    .str.strip()
    .str.replace(r"\.0$", "", regex=True)
)

# Normalize reference IDs
reference_ids = set(
    reference_df[ref_id_col]
    .astype("string")
    .str.strip()
    .str.replace(r"\.0$", "", regex=True)
    .dropna()
)

reference_ids.discard("")

# Match Household ID from input with id from reference
matched_mask = df[id_col].isin(reference_ids)

# Count existing mobile numbers that will be replaced
numbers_to_null = (
    matched_mask
    & df[mobile_col].notna()
    & df[mobile_col].str.strip().ne("")
)

# Audit flag
df["matched_reference_id"] = matched_mask

# Replace mobile numbers with NULL
df.loc[matched_mask, mobile_col] = pd.NA

print("\nREFERENCE ID CORRECTION SUMMARY")
print(f"Unique reference IDs : {len(reference_ids):,}")
print(f"Matched records      : {matched_mask.sum():,}")
print(f"Unmatched records    : {(~matched_mask).sum():,}")
print(f"Numbers set to NULL  : {numbers_to_null.sum():,}")
# ================= NORMALIZATION =================

mobile = (
    df[mobile_col]
    .astype("string")
    .str.strip()
    .str.replace(r"\.0$", "", regex=True)
)

# Convert blank values to NULL
mobile = mobile.replace("", pd.NA)

df["normalized_mobile"] = mobile

# Only validate non-NULL mobile numbers
available = mobile.notna()

# ================= PLACEHOLDERS =================

placeholder_numbers = {
    "0000000000",
    "1111111111",
    "1234567890",
    "0123456789",
    "9876543210",
    "9999999999",
    "9000000000",
    "8888888888",
    "7777777777",
    "6666666666",
    "1234512345",
    "9999900000"
}
# ================= VALIDATION RULES =================

# 1. Invalid length
df["invalid_length"] = (
    available
    & ~mobile.str.fullmatch(r"[0-9]{10}", na=False)
)

# 2. Invalid prefix
df["invalid_prefix"] = (
    available
    & ~mobile.str.match(r"^[6789]", na=False)
)

# 3. All-same digit
df["all_same_digit"] = mobile.str.fullmatch(
    r"([0-9])\1{9}",
    na=False
)

# 4. Sequential digit run (7+ ascending digits only)
ascending = "0123456789"

sequences = [
    ascending[i:i + sequence_length]
    for i in range(len(ascending) - sequence_length + 1)
]

sequence_pattern = "|".join(sequences)

df["sequential_digit_run"] = mobile.str.contains(
    sequence_pattern,
    regex=True,
    na=False
)

print("All four validation rules completed.", flush=True)

# ================= VALIDATION STATUS =================
validation_rules = {
    "invalid_length": "Invalid length",
    "invalid_prefix": "Invalid prefix",
    "all_same_digit": "All-same digit",
    "sequential_digit_run": "Sequential digit run"
}

validation_cols = list(validation_rules.keys())

df["total_violations"] = df[validation_cols].sum(axis=1)

df["validation_status"] = "Valid"

df.loc[
    df["total_violations"] > 0,
    "validation_status"
] = "Invalid"

df.loc[
    ~available,
    "validation_status"
] = "Not Available"

# Generate validation reasons
df["validation_reason"] = ""

for col, reason in validation_rules.items():

    mask = df[col]

    df.loc[mask, "validation_reason"] = (
        df.loc[mask, "validation_reason"]
        + reason + " | "
    )

df["validation_reason"] = (
    df["validation_reason"].str.rstrip(" |")
)

df.loc[
    ~available,
    "validation_reason"
] = "Mobile number not available"

df.loc[
    matched_mask,
    "validation_reason"
] = "Mobile number set to NULL based on reference ID"

# ================= REPLACE INVALID NUMBERS WITH NULL =================

invalid_mask = df["validation_status"].eq("Invalid")

# Preserve original invalid numbers for auditing
df["original_invalid_mobile"] = df[mobile_col].where(invalid_mask)

# Replace invalid mobile numbers with NULL
df.loc[invalid_mask, mobile_col] = pd.NA

# Create final availability flag
df["final_mobile_available"] = (
    df[mobile_col].notna()
    & df[mobile_col].astype("string").str.strip().ne("")
)

print(f"Invalid numbers converted to NULL: {invalid_mask.sum():,}")
print(f"Final available numbers: {df['final_mobile_available'].sum():,}")
print(f"Final unavailable numbers: {(~df['final_mobile_available']).sum():,}")
# ================= SUMMARY =================

summary = pd.DataFrame({
    "Validation Rule": list(validation_rules.values()),
    "Invalid Record Count": [
        df[col].sum() for col in validation_cols
    ]
})

available_count = int(available.sum())

summary["Percentage"] = (
    (
        summary["Invalid Record Count"]
        / available_count * 100
    ).round(2)
    if available_count > 0 else 0
)

invalid_df = df[df["validation_status"] == "Invalid"]

valid_df = df[df["validation_status"] == "Valid"]

null_df = df[df["validation_status"] == "Not Available"]

overall_summary = pd.DataFrame({
    "Metric": [
        "Total merged records",
        "Unique reference IDs",
        "Matched reference records",
        "Mobile numbers replaced with NULL",
        "Total NULL mobile numbers",
        "Mobile numbers checked",
        "Valid mobile numbers",
        "Invalid mobile numbers"
    ],
    "Count": [
        len(df),
        len(reference_ids),
        matched_mask.sum(),
        numbers_to_null.sum(),
        len(null_df),
        available_count,
        len(valid_df),
        len(invalid_df)
    ]
})

print("\nOVERALL SUMMARY")
print(overall_summary.to_string(index=False))

print("\nVALIDATION SUMMARY")
print(summary.to_string(index=False))

# ================= ASSEMBLY WISE SUMMARY =================
assembly_summary = (
    df.groupby("Assembly", dropna=False)
    .agg(
        total_records=(id_col, "size"),

        mobile_available=("final_mobile_available", "sum"),

        reference_ids_matched=("matched_reference_id", "sum"),

        invalid_length=("invalid_length", "sum"),

        invalid_prefix=("invalid_prefix", "sum"),

        all_same_digit=("all_same_digit", "sum"),

        sequential_digit_run=("sequential_digit_run", "sum"),

        invalid_numbers_removed=(
            "validation_status",
            lambda x: (x == "Invalid").sum()
        )
    )
    .reset_index()
)

assembly_summary["mobile_not_available"] = (
    assembly_summary["total_records"]
    - assembly_summary["mobile_available"]
)

assembly_summary["availability_percentage"] = (
    assembly_summary["mobile_available"]
    / assembly_summary["total_records"] * 100
).round(2)

print(assembly_summary.to_string(index=False))

print("\nASSEMBLY WISE MOBILE NUMBER SUMMARY")
print(assembly_summary.to_string(index=False))

# ================= EXPORT =================

print("\nExporting results...", flush=True)

df.to_csv(
    f"{output_dir}/all_records.csv",
    index=False
)

invalid_df.to_csv(
    f"{output_dir}/invalid_records.csv",
    index=False
)

valid_df.to_csv(
    f"{output_dir}/valid_records.csv",
    index=False
)

null_df.to_csv(
    f"{output_dir}/null_mobile_records.csv",
    index=False
)

df.loc[matched_mask].to_csv(
    f"{output_dir}/reference_id_matched_records.csv",
    index=False
)
with pd.ExcelWriter(
    f"{output_dir}/validation_summary.xlsx",
    engine="openpyxl"
) as writer:

    overall_summary.to_excel(
        writer,
        sheet_name="Overall Summary",
        index=False
    )

    summary.to_excel(
        writer,
        sheet_name="Rule Wise Summary",
        index=False
    )

    assembly_summary.to_excel(
        writer,
        sheet_name="Assembly Wise Summary",
        index=False
    )

print(f"\nAll reports saved in: {output_dir}")
print("Process completed successfully.")