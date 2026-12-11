
from pathlib import Path

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent

OUTPUT_FOLDER = PROJECT_DIR / "output"

EXTRACTED_FILE = OUTPUT_FOLDER / "extracted_invoices.csv"
VALIDATED_FILE = OUTPUT_FOLDER / "validated_invoices.csv"
DUPLICATE_FILE = OUTPUT_FOLDER / "duplicate_check_results.csv"

FINAL_REGISTER_FILE = OUTPUT_FOLDER / "final_ap_register.csv"
SUMMARY_FILE = OUTPUT_FOLDER / "management_summary.txt"


def is_missing(value):
    """Check whether a value is empty or missing."""

    if pd.isna(value):
        return True

    return str(value).strip() == ""


def to_boolean(value):
    """Convert CSV boolean values into Python booleans."""

    if isinstance(value, bool):
        return value

    if pd.isna(value):
        return False

    return str(value).strip().upper() in [
        "TRUE", "YES", "1"
    ]


def load_data():

    required_files = [
        EXTRACTED_FILE,
        VALIDATED_FILE,
        DUPLICATE_FILE
    ]

    for file_path in required_files:

        if not file_path.exists():

            raise FileNotFoundError(
                f"Required file not found: {file_path.name}. "
                "Run the previous modules first."
            )

    extracted = pd.read_csv(EXTRACTED_FILE)
    validated = pd.read_csv(VALIDATED_FILE)
    duplicates = pd.read_csv(DUPLICATE_FILE)

    for dataframe in [extracted, validated, duplicates]:

        dataframe.columns = (
            dataframe.columns.str.strip().str.lower()
        )

    return extracted, validated, duplicates


def combine_results(extracted, validated, duplicates):

    """
    Combine extraction, vendor validation and
    duplicate detection using source_file.
    """

    required_validation_columns = [
        "source_file",
        "validation_status",
        "exceptions",
        "approval_routing",
        "vendor_id",
        "matched_vendor_name",
        "vendor_status",
        "vendor_requires_dual_approval",
        "dual_approval_required",
        "senior_approval_required",
        "limit_dual_approval_required",
        "spend_threshold_eur",
        "limit_utilization_pct",
        "threshold_approval_required",
        "threshold_check_status"
    ]

    required_duplicate_columns = [
        "source_file",
        "historical_duplicate_status",
        "batch_duplicate_status",
        "duplicate_status"
    ]

    if "source_file" not in extracted.columns:

        raise ValueError(
            "source_file column missing in extracted invoices."
        )

    for column in required_validation_columns:

        if column not in validated.columns:

            raise ValueError(
                f"Missing column in validated_invoices.csv: {column}"
            )

    for column in required_duplicate_columns:

        if column not in duplicates.columns:

            raise ValueError(
                f"Missing column in duplicate_check_results.csv: {column}"
            )

    if validated["source_file"].duplicated().any():

        raise ValueError(
            "Duplicate source_file records in validation output."
        )

    if duplicates["source_file"].duplicated().any():

        raise ValueError(
            "Duplicate source_file records in duplicate output."
        )

    validation_data = validated[
        required_validation_columns
    ].copy()

    duplicate_data = duplicates[
        required_duplicate_columns
    ].copy()

    final_df = extracted.merge(
        validation_data,
        on="source_file",
        how="left",
        validate="one_to_one"
    )

    final_df = final_df.merge(
        duplicate_data,
        on="source_file",
        how="left",
        validate="one_to_one"
    )

    return final_df


def identify_exceptions(row):

    exceptions = []

    extraction_status = str(
        row["extraction_status"]
    ).strip().upper()

    validation_status = str(
        row["validation_status"]
    ).strip().upper()

    validation_exceptions = row["exceptions"]

    specific_validation_exceptions = []

    if not is_missing(validation_exceptions):

        specific_validation_exceptions = [
            item.strip()
            for item in str(validation_exceptions).split(";")
            if item.strip()
        ]

    specific_validation_exceptions = [
        item
        for item in specific_validation_exceptions
        if item != "EXTRACTION_REVIEW_REQUIRED"
    ]

    exceptions.extend(
        specific_validation_exceptions
    )

    if (
        extraction_status != "SUCCESS"
        and not specific_validation_exceptions
    ):

        exceptions.append(
            "EXTRACTION_FAILED_OR_INCOMPLETE"
        )

    if (
        validation_status != "VALIDATED"
        and not specific_validation_exceptions
    ):

        exceptions.append(
            "VALIDATION_NOT_COMPLETED"
        )

    duplicate_status = str(
        row["duplicate_status"]
    ).strip().upper()

    if duplicate_status == "DUPLICATE":

        exceptions.append(
            "DUPLICATE_INVOICE"
        )

    elif duplicate_status != "UNIQUE":

        exceptions.append(
            "DUPLICATE_CHECK_NOT_COMPLETED"
        )

    return list(dict.fromkeys(exceptions))


def determine_processing_status(row):

    """
    An invoice can proceed only when:

    1. Extraction is successful.
    2. Business validation is successful.
    3. Duplicate detection confirms uniqueness.
    4. No exceptions remain.
    """

    if row["final_exceptions"]:

        return "ON_HOLD"

    if str(row["extraction_status"]).strip().upper() != "SUCCESS":

        return "ON_HOLD"

    if str(row["validation_status"]).strip().upper() != "VALIDATED":

        return "ON_HOLD"

    if str(row["duplicate_status"]).strip().upper() != "UNIQUE":

        return "ON_HOLD"

    return "READY_FOR_APPROVAL"


def process_invoices(final_df):

    final_df["final_exceptions"] = final_df.apply(
        identify_exceptions,
        axis=1
    )

    final_df["exception_summary"] = (
        final_df["final_exceptions"].apply(
            lambda items: "; ".join(items)
        )
    )

    final_df["processing_status"] = final_df.apply(
        determine_processing_status,
        axis=1
    )

    final_df["approval_status"] = final_df.apply(
        lambda row: (
            row["approval_routing"]
            if row["processing_status"] == "READY_FOR_APPROVAL"
            else "NOT_ELIGIBLE_PENDING_REVIEW"
        ),
        axis=1
    )

    return final_df


def generate_management_summary(final_df):

    total_invoices = len(final_df)

    ready_count = (
        final_df["processing_status"]
        == "READY_FOR_APPROVAL"
    ).sum()

    hold_count = (
        final_df["processing_status"]
        == "ON_HOLD"
    ).sum()

    duplicate_count = (
        final_df["duplicate_status"]
        == "DUPLICATE"
    ).sum()

    inactive_vendor_count = (
        final_df["exception_summary"].str.contains(
            "VENDOR_INACTIVE",
            na=False
        )
    ).sum()

    unknown_vendor_count = (
        final_df["exception_summary"].str.contains(
            "VENDOR_NOT_FOUND",
            na=False
        )
    ).sum()

    missing_po_count = (
        final_df["exception_summary"].str.contains(
            "MISSING_PO_NUMBER",
            na=False
        )
    ).sum()

    ready_invoices = final_df[
        final_df["processing_status"] == "READY_FOR_APPROVAL"
    ]

    standard_approval_count = (
        ready_invoices["approval_status"]
        == "STANDARD_APPROVAL"
    ).sum()

    senior_approval_count = (
        ready_invoices["approval_status"]
        == "SENIOR_APPROVAL"
    ).sum()

    dual_approval_count = (
        ready_invoices["approval_status"]
        == "DUAL_APPROVAL"
    ).sum()

    exception_counts = {}

    for exception_list in final_df["final_exceptions"]:

        for exception in exception_list:

            exception_counts[exception] = (
                exception_counts.get(exception, 0) + 1
            )

    summary_lines = [

        "FLIX ACCOUNTS PAYABLE - MANAGEMENT SUMMARY",

        "=" * 55,

        "",

        "1. OVERALL PROCESSING SUMMARY",

        f"Total invoices processed: {total_invoices}",

        f"Ready for approval: {ready_count}",

        f"On hold for review: {hold_count}",

        "",

        "2. KEY CONTROL FINDINGS",

        f"Duplicate invoices: {duplicate_count}",

        f"Inactive vendor invoices: {inactive_vendor_count}",

        f"Unknown vendor invoices: {unknown_vendor_count}",

        f"Invoices with missing PO: {missing_po_count}",

        "",

        "3. APPROVAL ROUTING SUMMARY",

        f"Standard approval: {standard_approval_count}",

        f"Senior approval: {senior_approval_count}",

        f"Dual approval: {dual_approval_count}",

        "",

        "Approval routing rules:",

        "Below 80% of vendor limit: Standard approval.",

        "80% to below 100% of vendor limit: Senior approval.",

        "100% or more of vendor limit: Dual approval.",

        "Vendors already flagged for dual approval always require dual approval.",

        "Non-EUR invoices are not compared directly with EUR limits.",

        "",

        "4. EXCEPTION BREAKDOWN"

    ]

    if exception_counts:

        for exception, count in sorted(
            exception_counts.items()
        ):

            summary_lines.append(
                f"{exception}: {count}"
            )

    else:

        summary_lines.append(
            "No exceptions identified."
        )

    summary_lines.extend([

        "",

        "5. PROCESSING CONTROL",

        "Invoices marked ON_HOLD must not proceed for approval.",

        "Invoices marked READY_FOR_APPROVAL may enter the approval workflow.",

        "Approval routing is separate from invoice validation and exception status.",

        "This pipeline does not execute invoice approval or payment.",

        "",

        "=" * 55

    ])

    summary_text = "\n".join(summary_lines)

    OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        SUMMARY_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(summary_text)

    return summary_text


def main():

    print("\nStarting AP exception management...\n")

    extracted, validated, duplicates = load_data()

    print("Input files loaded successfully.")

    final_df = combine_results(
        extracted,
        validated,
        duplicates
    )

    print("Invoice records combined successfully.")

    final_df = process_invoices(final_df)

    print("Exception processing completed.")

    OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    final_df.to_csv(
        FINAL_REGISTER_FILE,
        index=False
    )

    summary = generate_management_summary(
        final_df
    )

    print("\n" + summary)

    print("\n-----------------------------------")
    print("OUTPUT FILES GENERATED")
    print("-----------------------------------")

    print(FINAL_REGISTER_FILE)

    print(SUMMARY_FILE)

    print("\nAP exception management completed successfully.")


if __name__ == "__main__":

    main()
