
import re
from pathlib import Path

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent

DATA_FOLDER = PROJECT_DIR / "data"
OUTPUT_FOLDER = PROJECT_DIR / "output"

EXTRACTED_FILE = OUTPUT_FOLDER / "extracted_invoices.csv"
VENDOR_FILE = DATA_FOLDER / "vendor_master.csv"
AI_VENDOR_FILE = OUTPUT_FOLDER / "ai_vendor_match_results.csv"

VALIDATION_FILE = OUTPUT_FOLDER / "validated_invoices.csv"


def load_data():

    required_files = [
        EXTRACTED_FILE,
        VENDOR_FILE,
        AI_VENDOR_FILE
    ]

    for file_path in required_files:
        if not file_path.exists():
            raise FileNotFoundError(
                f"Required file not found: {file_path.name}. "
                "Run the extraction and AI vendor matching modules first."
            )

    invoices = pd.read_csv(EXTRACTED_FILE)
    vendors = pd.read_csv(VENDOR_FILE)
    ai_matches = pd.read_csv(AI_VENDOR_FILE)

    for dataframe in [invoices, vendors, ai_matches]:
        dataframe.columns = dataframe.columns.str.strip()

    if invoices["source_file"].duplicated().any():
        raise ValueError("Duplicate source_file records in extracted invoices.")

    if ai_matches["source_file"].duplicated().any():
        raise ValueError("Duplicate source_file records in AI vendor results.")

    ai_matches = ai_matches.rename(columns={
        "vendor_id": "ai_vendor_id",
        "vendor_master_name": "ai_vendor_master_name",
        "vendor_status": "ai_vendor_status",
        "approved_currency": "ai_approved_currency",
        "requires_dual_approval": "ai_requires_dual_approval",
        "spend_threshold_eur": "ai_spend_threshold_eur",
        "match_status": "ai_match_status",
        "match_method": "ai_match_method",
        "match_score": "ai_match_score",
        "suggested_vendor": "ai_suggested_vendor"
    })

    ai_columns = [
        "source_file",
        "ai_vendor_id",
        "ai_vendor_master_name",
        "ai_match_status",
        "ai_match_method",
        "ai_match_score",
        "ai_suggested_vendor"
    ]

    for column in ai_columns:
        if column not in ai_matches.columns:
            raise ValueError(
                f"Missing column in AI vendor results: {column}"
            )

    invoices = invoices.merge(
        ai_matches[ai_columns],
        on="source_file",
        how="left",
        validate="one_to_one"
    )

    return invoices, vendors


def extract_vendor_id(source_file):

    if pd.isna(source_file):
        return None

    match = re.search(
        r"_(V\d{3})_",
        str(source_file),
        re.IGNORECASE
    )

    if match:
        return match.group(1).upper()

    return None


def is_missing(value):

    if pd.isna(value):
        return True

    return str(value).strip() == ""


def to_boolean(value):

    if isinstance(value, bool):
        return value

    if pd.isna(value):
        return False

    return str(value).strip().upper() in [
        "TRUE", "YES", "1"
    ]


def validate_invoice(invoice, vendors):

    exceptions = []

    filename_vendor_id = extract_vendor_id(
        invoice["source_file"]
    )

    ai_vendor_id = invoice["ai_vendor_id"]

    ai_match_status = str(
        invoice["ai_match_status"]
    ).strip().upper()

    accepted_ai_statuses = [
        "MATCHED_EXACT",
        "MATCHED_FUZZY"
    ]

    if filename_vendor_id:

        vendor_id = filename_vendor_id
        vendor_match_method = "FILENAME_VENDOR_ID"
        vendor_match_status = "MATCHED_FILENAME"

    elif (
        not is_missing(ai_vendor_id)
        and ai_match_status in accepted_ai_statuses
    ):

        vendor_id = str(ai_vendor_id).strip().upper()
        vendor_match_method = "AI_VENDOR_MATCH"
        vendor_match_status = ai_match_status

    else:

        vendor_id = None
        vendor_match_method = "NONE"
        vendor_match_status = (
            ai_match_status
            if ai_match_status
            else "REVIEW_REQUIRED"
        )

    vendor_status = "UNKNOWN"
    matched_vendor_name = None
    approved_currency = None

    vendor_requires_dual_approval = False
    dual_approval_required = False
    senior_approval_required = False
    limit_dual_approval_required = False

    spend_threshold_eur = None
    limit_utilization_pct = None

    threshold_approval_required = False
    threshold_check_status = "NOT_EVALUATED"

    invoice_currency = (
        str(invoice["currency"]).strip().upper()
        if not is_missing(invoice["currency"])
        else None
    )

    matching_vendor = vendors[
        vendors["vendor_id"].astype(str).str.strip().str.upper()
        == str(vendor_id).strip().upper()
    ] if vendor_id else pd.DataFrame()

    if matching_vendor.empty:

        exceptions.append("VENDOR_NOT_FOUND")

    else:

        vendor = matching_vendor.iloc[0]

        matched_vendor_name = vendor["vendor_name"]

        vendor_status = str(
            vendor["status"]
        ).strip().upper()

        approved_currency = str(
            vendor["approved_currency"]
        ).strip().upper()

        if vendor_status != "ACTIVE":
            exceptions.append("VENDOR_INACTIVE")

        if invoice_currency:
            if invoice_currency != approved_currency:
                exceptions.append("CURRENCY_MISMATCH")

        vendor_requires_dual_approval = to_boolean(
            vendor["requires_dual_approval"]
        )

        threshold_value = vendor["spend_threshold_eur"]

        if is_missing(threshold_value):

            threshold_check_status = "NOT_EVALUATED_NO_LIMIT"

        else:

            spend_threshold_eur = float(threshold_value)

            if invoice_currency != "EUR":

                threshold_check_status = "NOT_EVALUATED_NON_EUR"

            elif is_missing(invoice["total_amount"]):

                threshold_check_status = (
                    "NOT_EVALUATED_MISSING_AMOUNT"
                )

            else:

                invoice_amount = float(
                    invoice["total_amount"]
                )

                if spend_threshold_eur > 0:

                    limit_utilization_pct = (
                        invoice_amount / spend_threshold_eur
                    ) * 100

                    threshold_check_status = "EVALUATED"

                    if limit_utilization_pct >= 100:

                        limit_dual_approval_required = True

                    elif limit_utilization_pct >= 80:

                        senior_approval_required = True

                else:

                    threshold_check_status = "NOT_EVALUATED_INVALID_LIMIT"

        threshold_approval_required = (
            senior_approval_required
            or limit_dual_approval_required
        )

    dual_approval_required = (
        vendor_requires_dual_approval
        or limit_dual_approval_required
    )

    mandatory_fields = {
        "invoice_number": "MISSING_INVOICE_NUMBER",
        "invoice_date": "MISSING_INVOICE_DATE",
        "po_number": "MISSING_PO_NUMBER",
        "total_amount": "MISSING_TOTAL_AMOUNT",
        "currency": "MISSING_CURRENCY"
    }

    for field, exception_name in mandatory_fields.items():

        if is_missing(invoice[field]):
            exceptions.append(exception_name)

    if str(invoice["extraction_status"]).strip().upper() != "SUCCESS":

        exceptions.append("EXTRACTION_REVIEW_REQUIRED")

    exceptions = list(dict.fromkeys(exceptions))

    if exceptions:
        validation_status = "REVIEW_REQUIRED"
    else:
        validation_status = "VALIDATED"

    if dual_approval_required:

        approval_routing = "DUAL_APPROVAL"

    elif senior_approval_required:

        approval_routing = "SENIOR_APPROVAL"

    else:

        approval_routing = "STANDARD_APPROVAL"

    return {

        "vendor_id": vendor_id,
        "vendor_match_status": vendor_match_status,
        "vendor_match_method": vendor_match_method,
        "vendor_match_score": invoice["ai_match_score"],
        "suggested_vendor_name": invoice["ai_suggested_vendor"],

        "matched_vendor_name": matched_vendor_name,
        "vendor_status": vendor_status,
        "approved_currency": approved_currency,

        "vendor_requires_dual_approval": vendor_requires_dual_approval,
        "dual_approval_required": dual_approval_required,
        "senior_approval_required": senior_approval_required,
        "limit_dual_approval_required": limit_dual_approval_required,

        "spend_threshold_eur": spend_threshold_eur,
        "limit_utilization_pct": limit_utilization_pct,
        "threshold_approval_required": threshold_approval_required,
        "threshold_check_status": threshold_check_status,

        "approval_routing": approval_routing,
        "validation_status": validation_status,
        "exceptions": "; ".join(exceptions)
    }


def main():

    print("\nStarting invoice business validation...\n")

    invoices, vendors = load_data()

    validation_results = []

    for index, invoice in invoices.iterrows():

        print(
            f"Validating {index + 1}/{len(invoices)}: "
            f"{invoice['source_file']}"
        )

        result = validate_invoice(invoice, vendors)

        validation_results.append(result)

    validation_df = pd.DataFrame(validation_results)

    final_df = pd.concat(
        [
            invoices.reset_index(drop=True),
            validation_df
        ],
        axis=1
    )

    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    final_df.to_csv(
        VALIDATION_FILE,
        index=False
    )

    validated_count = (
        final_df["validation_status"] == "VALIDATED"
    ).sum()

    review_count = (
        final_df["validation_status"] == "REVIEW_REQUIRED"
    ).sum()

    inactive_count = (
        final_df["exceptions"].str.contains(
            "VENDOR_INACTIVE",
            na=False
        )
    ).sum()

    unknown_count = (
        final_df["exceptions"].str.contains(
            "VENDOR_NOT_FOUND",
            na=False
        )
    ).sum()

    dual_approval_count = (
        final_df["dual_approval_required"] == True
    ).sum()

    senior_approval_count = (
        final_df["senior_approval_required"] == True
    ).sum()

    standard_approval_count = (
        final_df["approval_routing"] == "STANDARD_APPROVAL"
    ).sum()

    print("\n-----------------------------------")
    print("VALIDATION SUMMARY")
    print("-----------------------------------")

    print(f"Total invoices              : {len(final_df)}")
    print(f"Validated invoices          : {validated_count}")
    print(f"Review required             : {review_count}")
    print(f"Inactive vendor invoices    : {inactive_count}")
    print(f"Unknown vendor invoices     : {unknown_count}")
    print(f"Standard approval           : {standard_approval_count}")
    print(f"Senior approval             : {senior_approval_count}")
    print(f"Dual approval               : {dual_approval_count}")

    print("\nVendor matching methods:")

    print(
        final_df["vendor_match_method"].value_counts().to_string()
    )

    print("\nExceptions identified:")

    exception_rows = final_df[
        final_df["exceptions"] != ""
    ]

    if exception_rows.empty:

        print("No exceptions found.")

    else:

        print(
            exception_rows[
                [
                    "source_file",
                    "vendor_id",
                    "vendor_match_status",
                    "exceptions"
                ]
            ].to_string(index=False)
        )

    print("\nApproval routing:")

    print(
        final_df["approval_routing"].value_counts().to_string()
    )

    print("\nValidation report saved at:")
    print(VALIDATION_FILE)

    print("\nBusiness validation completed.")


if __name__ == "__main__":
    main()
