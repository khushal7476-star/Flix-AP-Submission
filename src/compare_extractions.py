import pandas as pd
import re
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

PYTHON_FILE = OUTPUT_DIR / "extracted_invoices.csv"
AI_FILE = OUTPUT_DIR / "ai_extracted_invoices.csv"

COMPARISON_FILE = OUTPUT_DIR / "ai_extraction_comparison.csv"


def load_data():

    if not PYTHON_FILE.exists():
        raise FileNotFoundError(
            f"Python extraction file not found: {PYTHON_FILE}"
        )

    if not AI_FILE.exists():
        raise FileNotFoundError(
            f"AI extraction file not found: {AI_FILE}"
        )

    python_df = pd.read_csv(PYTHON_FILE)
    ai_df = pd.read_csv(AI_FILE)

    required_columns = [
        "source_file",
        "vendor_name",
        "invoice_number",
        "invoice_date",
        "po_number",
        "currency",
        "total_amount"
    ]

    for column in required_columns:

        if column not in python_df.columns:
            raise ValueError(
                f"Column '{column}' missing in Python extraction file."
            )

        if column not in ai_df.columns:
            raise ValueError(
                f"Column '{column}' missing in AI extraction file."
            )

    return python_df, ai_df


def normalize_text(value):

    if pd.isna(value):
        return None

    value = str(value).strip().lower()

    suffixes = [
        "gmbh",
        "ag",
        "srl",
        "s.r.l",
        "s.a.",
        "sa",
        "ltd",
        "limited",
        "llc",
        "inc"
    ]

    for suffix in suffixes:

        value = re.sub(
            rf"\b{re.escape(suffix)}\b",
            "",
            value
        )

    value = re.sub(r"[^a-z0-9]", "", value)

    return value if value else None


def normalize_date(value):

    if pd.isna(value):
        return None

    date_value = pd.to_datetime(
        value,
        errors="coerce"
    )

    if pd.isna(date_value):
        return str(value).strip()

    return date_value.strftime("%Y-%m-%d")


def normalize_amount(value):

    if pd.isna(value):
        return None

    try:
        return round(float(value), 2)

    except (ValueError, TypeError):
        return None


def compare_field(python_value, ai_value, field_name):

    if field_name in ["vendor_name"]:
        python_value = normalize_text(python_value)
        ai_value = normalize_text(ai_value)

    elif field_name in ["invoice_number", "po_number"]:
        if pd.isna(python_value):
            python_value = None
        else:
            python_value = str(python_value).strip().upper()

        if pd.isna(ai_value):
            ai_value = None
        else:
            ai_value = str(ai_value).strip().upper()

    elif field_name == "invoice_date":
        python_value = normalize_date(python_value)
        ai_value = normalize_date(ai_value)

    elif field_name == "total_amount":
        python_value = normalize_amount(python_value)
        ai_value = normalize_amount(ai_value)

    elif field_name == "currency":
        python_value = normalize_text(python_value)
        ai_value = normalize_text(ai_value)

    return python_value == ai_value


def main():

    python_df, ai_df = load_data()

    print("\n========== EXTRACTION COMPARISON ==========")

    print("Python extraction records:", len(python_df))
    print("AI extraction records:", len(ai_df))

    if python_df["source_file"].duplicated().any():
        raise ValueError(
            "Duplicate source_file values found in Python output."
        )

    if ai_df["source_file"].duplicated().any():
        raise ValueError(
            "Duplicate source_file values found in AI output."
        )

    merged_df = pd.merge(
        python_df,
        ai_df,
        on="source_file",
        how="outer",
        suffixes=("_python", "_ai"),
        indicator=True
    )

    fields = [
        "vendor_name",
        "invoice_number",
        "invoice_date",
        "po_number",
        "currency",
        "total_amount"
    ]

    results = []

    for _, row in merged_df.iterrows():

        result = {
            "source_file": row["source_file"]
        }

        if row["_merge"] != "both":

            result["record_match"] = "NOT_MATCHED"
            result["mismatch_fields"] = "RECORD_MISSING"

            for field in fields:
                result[f"{field}_match"] = False

            result["overall_status"] = "REVIEW_REQUIRED"

        else:

            result["record_match"] = "MATCHED"

            mismatches = []

            for field in fields:

                python_value = row[f"{field}_python"]
                ai_value = row[f"{field}_ai"]

                is_match = compare_field(
                    python_value,
                    ai_value,
                    field
                )

                result[f"{field}_match"] = is_match

                if not is_match:
                    mismatches.append(field)

            result["mismatch_fields"] = (
                ", ".join(mismatches)
                if mismatches
                else "NONE"
            )

            if not mismatches:

                result["overall_status"] = "MATCHED"

            elif "total_amount" in mismatches:

                result["overall_status"] = "FINANCIAL_MISMATCH"

            else:

                result["overall_status"] = "REVIEW_REQUIRED"

        for field in fields:

            result[f"{field}_python"] = row.get(
                f"{field}_python"
            )

            result[f"{field}_ai"] = row.get(
                f"{field}_ai"
            )

        results.append(result)

    comparison_df = pd.DataFrame(results)

    comparison_df.to_csv(
        COMPARISON_FILE,
        index=False
    )

    total_records = len(comparison_df)

    matched_records = (
        comparison_df["overall_status"] == "MATCHED"
    ).sum()

    financial_mismatches = (
        comparison_df["overall_status"] == "FINANCIAL_MISMATCH"
    ).sum()

    review_records = (
        comparison_df["overall_status"] == "REVIEW_REQUIRED"
    ).sum()

    print("\n========== COMPARISON SUMMARY ==========")

    print("Total invoices compared:", total_records)
    print("Fully matched invoices:", matched_records)
    print("Financial mismatches:", financial_mismatches)
    print("Other records requiring review:", review_records)

    print("\n========== FIELD-WISE AGREEMENT ==========")

    for field in fields:

        match_count = comparison_df[
            f"{field}_match"
        ].sum()

        percentage = (
            match_count / total_records * 100
            if total_records > 0
            else 0
        )

        print(
            f"{field}: {match_count}/{total_records} "
            f"({percentage:.2f}%)"
        )

    print("\nComparison report generated successfully!")

    print("Output file:")
    print(COMPARISON_FILE)


if __name__ == "__main__":
    main()