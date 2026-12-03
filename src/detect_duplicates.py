
import re
from pathlib import Path

import pandas as pd


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent

DATA_FOLDER = PROJECT_DIR / "data"
OUTPUT_FOLDER = PROJECT_DIR / "output"

EXTRACTED_FILE = OUTPUT_FOLDER / "extracted_invoices.csv"
HISTORIC_FILE = DATA_FOLDER / "historic_invoices.csv"

OUTPUT_FILE = OUTPUT_FOLDER / "duplicate_check_results.csv"


# --------------------------------------------------
# 2. NORMALIZE VALUES
# --------------------------------------------------

def normalize_text(value):
    """
    Removes spaces and special characters from invoice IDs.

    Example:
    INV-2025-03701 -> INV202503701
    inv 2025 03701 -> INV202503701
    """

    if pd.isna(value):
        return ""

    return re.sub(
        r"[^A-Z0-9]",
        "",
        str(value).upper()
    )


def normalize_vendor_id(value):
    """
    Standardizes vendor IDs.
    """

    if pd.isna(value):
        return ""

    return str(value).strip().upper()


# --------------------------------------------------
# 3. EXTRACT VENDOR ID FROM FILENAME
# --------------------------------------------------

def extract_vendor_id(source_file):
    """
    Example:
    INV-2025-03701_V001_EuroFuel.pdf

    Returns:
    V001
    """

    if pd.isna(source_file):
        return ""

    match = re.search(
        r"_(V\d{3})_",
        str(source_file),
        re.IGNORECASE
    )

    if match:
        return match.group(1).upper()

    return ""


# --------------------------------------------------
# 4. LOAD INPUT FILES
# --------------------------------------------------

def load_data():

    if not EXTRACTED_FILE.exists():

        raise FileNotFoundError(
            "Extracted invoices file not found. "
            "Run extract_all_invoices.py first."
        )

    if not HISTORIC_FILE.exists():

        raise FileNotFoundError(
            "Historic invoices file not found."
        )

    invoices = pd.read_csv(EXTRACTED_FILE)

    historic = pd.read_csv(HISTORIC_FILE)

    # Standardize column names.
    invoices.columns = (
        invoices.columns.str.strip().str.lower()
    )

    historic.columns = (
        historic.columns.str.strip().str.lower()
    )

    # Validate required columns.
    required_invoice_columns = [
        "source_file",
        "invoice_number"
    ]

    required_historic_columns = [
        "vendor_id",
        "invoice_id"
    ]

    missing_invoice_columns = [
        column
        for column in required_invoice_columns
        if column not in invoices.columns
    ]

    missing_historic_columns = [
        column
        for column in required_historic_columns
        if column not in historic.columns
    ]

    if missing_invoice_columns:

        raise ValueError(
            f"Missing columns in extracted invoices: "
            f"{missing_invoice_columns}"
        )

    if missing_historic_columns:

        raise ValueError(
            f"Missing columns in historic invoices: "
            f"{missing_historic_columns}"
        )

    return invoices, historic


# --------------------------------------------------
# 5. CHECK HISTORICAL DUPLICATES
# --------------------------------------------------

def check_historical_duplicates(invoices, historic):

    """
    Compares current invoices against historical records.

    Matching criteria:
    Vendor ID + normalized invoice ID.

    Note:
    Historical file uses invoice_id.
    Extracted file uses invoice_number.
    """

    historic_keys = set()

    # Build historical lookup keys.
    for _, record in historic.iterrows():

        vendor_id = normalize_vendor_id(
            record["vendor_id"]
        )

        invoice_number = normalize_text(
            record["invoice_id"]
        )

        if vendor_id and invoice_number:

            historic_keys.add(
                (vendor_id, invoice_number)
            )

    results = []

    # Compare current invoices with historical records.
    for _, invoice in invoices.iterrows():

        vendor_id = extract_vendor_id(
            invoice["source_file"]
        )

        invoice_number = normalize_text(
            invoice["invoice_number"]
        )

        key = (vendor_id, invoice_number)

        if not vendor_id or not invoice_number:

            results.append(
                "NOT_CHECKED_MISSING_KEY"
            )

        elif key in historic_keys:

            results.append(
                "HISTORICAL_DUPLICATE"
            )

        else:

            results.append(
                "NOT_FOUND_IN_HISTORY"
            )

    return results


# --------------------------------------------------
# 6. CHECK DUPLICATES WITHIN CURRENT BATCH
# --------------------------------------------------

def check_batch_duplicates(invoices):

    """
    Identifies repeated vendor ID + invoice number
    combinations within the current batch.
    """

    results = []

    seen = set()

    for _, invoice in invoices.iterrows():

        vendor_id = extract_vendor_id(
            invoice["source_file"]
        )

        invoice_number = normalize_text(
            invoice["invoice_number"]
        )

        key = (vendor_id, invoice_number)

        if not vendor_id or not invoice_number:

            results.append(
                "NOT_CHECKED_MISSING_KEY"
            )

        elif key in seen:

            results.append(
                "BATCH_DUPLICATE"
            )

        else:

            seen.add(key)

            results.append(
                "UNIQUE_IN_BATCH"
            )

    return results


# --------------------------------------------------
# 7. DETERMINE FINAL DUPLICATE STATUS
# --------------------------------------------------

def get_final_status(row):

    if row["historical_duplicate_status"] == "HISTORICAL_DUPLICATE":

        return "DUPLICATE"

    if row["batch_duplicate_status"] == "BATCH_DUPLICATE":

        return "DUPLICATE"

    if (
        row["historical_duplicate_status"]
        == "NOT_CHECKED_MISSING_KEY"
        or
        row["batch_duplicate_status"]
        == "NOT_CHECKED_MISSING_KEY"
    ):

        return "REVIEW_REQUIRED"

    return "UNIQUE"


# --------------------------------------------------
# 8. MAIN DUPLICATE DETECTION PROCESS
# --------------------------------------------------

def main():

    print("\nStarting duplicate invoice detection...\n")

    # Load the input files.
    invoices, historic = load_data()

    print(f"Current invoices loaded : {len(invoices)}")

    print(f"Historical records loaded: {len(historic)}")

    # Historical duplicate check.
    invoices["historical_duplicate_status"] = (
        check_historical_duplicates(
            invoices,
            historic
        )
    )

    # Current batch duplicate check.
    invoices["batch_duplicate_status"] = (
        check_batch_duplicates(
            invoices
        )
    )

    # Final duplicate status.
    invoices["duplicate_status"] = invoices.apply(
        get_final_status,
        axis=1
    )

    # --------------------------------------------------
    # 9. SAVE OUTPUT
    # --------------------------------------------------

    OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    invoices.to_csv(
        OUTPUT_FILE,
        index=False
    )

    # --------------------------------------------------
    # 10. SUMMARY
    # --------------------------------------------------

    historical_duplicates = (
        invoices["historical_duplicate_status"]
        == "HISTORICAL_DUPLICATE"
    ).sum()

    batch_duplicates = (
        invoices["batch_duplicate_status"]
        == "BATCH_DUPLICATE"
    ).sum()

    unique_count = (
        invoices["duplicate_status"]
        == "UNIQUE"
    ).sum()

    review_count = (
        invoices["duplicate_status"]
        == "REVIEW_REQUIRED"
    ).sum()

    duplicate_count = (
        invoices["duplicate_status"]
        == "DUPLICATE"
    ).sum()

    print("\n-----------------------------------")
    print("DUPLICATE DETECTION SUMMARY")
    print("-----------------------------------")

    print(f"Total invoices          : {len(invoices)}")

    print(f"Historical duplicates  : {historical_duplicates}")

    print(f"Batch duplicates       : {batch_duplicates}")

    print(f"Total duplicate invoices: {duplicate_count}")

    print(f"Unique invoices        : {unique_count}")

    print(f"Review required        : {review_count}")

    # --------------------------------------------------
    # 11. DISPLAY DUPLICATE RECORDS
    # --------------------------------------------------

    print("\nDuplicate records:")

    duplicate_rows = invoices[
        invoices["duplicate_status"] == "DUPLICATE"
    ]

    if duplicate_rows.empty:

        print("No duplicates found.")

    else:

        print(
            duplicate_rows[
                [
                    "source_file",
                    "invoice_number",
                    "historical_duplicate_status",
                    "batch_duplicate_status",
                    "duplicate_status"
                ]
            ].to_string(index=False)
        )

    # --------------------------------------------------
    # 12. SAVE LOCATION
    # --------------------------------------------------

    print("\nOutput saved at:")

    print(OUTPUT_FILE)

    print("\nDuplicate detection completed successfully.")


# --------------------------------------------------
# 13. EXECUTION STARTS HERE
# --------------------------------------------------

if __name__ == "__main__":

    main()
