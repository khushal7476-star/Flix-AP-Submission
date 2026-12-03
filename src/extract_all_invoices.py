
import re
from pathlib import Path

import fitz
import pandas as pd


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent

INVOICE_FOLDER = PROJECT_DIR / "data" / "invoices"
OUTPUT_FOLDER = PROJECT_DIR / "output"
OUTPUT_FILE = OUTPUT_FOLDER / "extracted_invoices.csv"


# --------------------------------------------------
# 2. EXTRACT TEXT FROM PDF
# --------------------------------------------------

def extract_pdf_text(pdf_path):
    """
    Reads text from every page of a PDF and combines it.
    """

    text = ""

    try:
        with fitz.open(pdf_path) as document:
            for page in document:
                text += page.get_text("text") + "\n"

    except Exception as error:
        print(f"Error reading {pdf_path.name}: {error}")
        return ""

    return text


# --------------------------------------------------
# 3. GENERIC FIELD EXTRACTION
# --------------------------------------------------

def extract_value(pattern, text):
    """
    Extracts the first matching value using a regular expression.
    """

    match = re.search(
        pattern,
        text,
        re.IGNORECASE | re.MULTILINE
    )

    if match:
        return match.group(1).strip()

    return None


# --------------------------------------------------
# 4. EXTRACT INVOICE NUMBER
# --------------------------------------------------

def extract_invoice_number(text):
    return extract_value(
        r"^[ \t]*(?:Invoice Number|Invoice No\.?|Invoice #)"
        r"[ \t]*:[ \t]*([A-Z0-9][A-Z0-9/-]*)",
        text
    )


# --------------------------------------------------
# 5. EXTRACT INVOICE DATE
# --------------------------------------------------

def extract_invoice_date(text):
    return extract_value(
        r"^[ \t]*(?:Invoice Date|Date)"
        r"[ \t]*:[ \t]*"
        r"([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}"
        r"|[0-9]{4}-[0-9]{2}-[0-9]{2})",
        text
    )


# --------------------------------------------------
# 6. EXTRACT PURCHASE ORDER NUMBER
# --------------------------------------------------

def extract_po_number(text):
    """
    Extracts PO Reference or PO Ref.

    Horizontal whitespace is used deliberately so a blank PO field
    cannot accidentally capture the next line, such as 'Bill To'.
    """

    return extract_value(
        r"^[ \t]*PO[ \t]+(?:Reference|Ref)"
        r"[ \t]*:[ \t]*([A-Z0-9][A-Z0-9-]*)[ \t]*$",
        text
    )


# --------------------------------------------------
# 7. EXTRACT VENDOR NAME
# --------------------------------------------------

def extract_vendor_name(text, pdf_path):
    """
    First tries common vendor/supplier labels.
    If none is found, uses the filename as a fallback.
    """

    vendor_name = extract_value(
        r"^[ \t]*(?:Vendor Name|Vendor|Supplier Name|Supplier)"
        r"[ \t]*:[ \t]*(.+?)[ \t]*$",
        text
    )

    if vendor_name:
        return vendor_name.strip()

    # Fallback: use the filename if the PDF has no vendor label.
    # Example: INV-2025-03701_V001_EuroFuel.pdf
    filename = pdf_path.stem

    parts = filename.split("_")

    if len(parts) >= 3:
        return parts[2].replace("-", " ").strip()

    return None


# --------------------------------------------------
# 8. EXTRACT TOTAL AMOUNT AND CURRENCY
# --------------------------------------------------

def extract_total(text):
    """
    Finds the TOTAL section and extracts its amount and currency.

    Handles amounts split across PDF text lines, for example:
    €10,010.4
    6

    Result: 10010.46 EUR
    """

    match = re.search(
        r"(?ims)^[ \t]*TOTAL\b(.*?)(?=Payment Details|IBAN:|\Z)",
        text
    )

    if not match:
        return None, None

    total_text = match.group(1)

    # Identify currency.
    currency_match = re.search(
        r"€|£|\$|\bEUR\b|\bGBP\b|\bCHF\b|\bUSD\b",
        total_text,
        re.IGNORECASE
    )

    currency_mapping = {
        "€": "EUR",
        "£": "GBP",
        "$": "USD",
        "EUR": "EUR",
        "GBP": "GBP",
        "CHF": "CHF",
        "USD": "USD"
    }

    currency = None

    if currency_match:
        currency_key = currency_match.group().upper()
        currency = currency_mapping.get(currency_key)

    # Keep digits, commas and decimal points.
    # Removing line breaks joins split numbers together.
    amount_text = re.sub(r"[^\d,.]", "", total_text)

    # Remove thousands separators.
    amount_text = amount_text.replace(",", "")

    try:
        amount = float(amount_text)
    except (ValueError, TypeError):
        amount = None

    return amount, currency


# --------------------------------------------------
# 9. PROCESS A SINGLE INVOICE
# --------------------------------------------------

def process_invoice(pdf_path):
    """
    Extracts required invoice fields from one PDF.
    """

    invoice_text = extract_pdf_text(pdf_path)

    if not invoice_text.strip():
        return {
            "source_file": pdf_path.name,
            "vendor_name": None,
            "invoice_number": None,
            "invoice_date": None,
            "po_number": None,
            "total_amount": None,
            "currency": None,
            "extraction_status": "REVIEW_REQUIRED"
        }

    vendor_name = extract_vendor_name(invoice_text, pdf_path)

    invoice_number = extract_invoice_number(invoice_text)

    invoice_date = extract_invoice_date(invoice_text)

    po_number = extract_po_number(invoice_text)

    total_amount, currency = extract_total(invoice_text)

    # Required fields for successful extraction.
    required_fields = [
        vendor_name,
        invoice_number,
        invoice_date,
        po_number,
        total_amount,
        currency
    ]

    if all(value is not None and value != "" for value in required_fields):
        extraction_status = "SUCCESS"
    else:
        extraction_status = "REVIEW_REQUIRED"

    return {
        "source_file": pdf_path.name,
        "vendor_name": vendor_name,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "po_number": po_number,
        "total_amount": total_amount,
        "currency": currency,
        "extraction_status": extraction_status
    }


# --------------------------------------------------
# 10. PROCESS ALL INVOICES
# --------------------------------------------------

def main():

    print("\nStarting invoice extraction...\n")

    if not INVOICE_FOLDER.exists():
        print(f"Invoice folder not found: {INVOICE_FOLDER}")
        return

    pdf_files = sorted(INVOICE_FOLDER.glob("*.pdf"))

    if not pdf_files:
        print("No PDF invoices found.")
        return

    results = []

    for index, pdf_path in enumerate(pdf_files, start=1):

        print(
            f"Processing {index}/{len(pdf_files)}: "
            f"{pdf_path.name}"
        )

        invoice_data = process_invoice(pdf_path)

        results.append(invoice_data)

    # Convert extracted records into a DataFrame.
    df = pd.DataFrame(results)

    # Create output folder if it does not exist.
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    # Save results to CSV.
    df.to_csv(OUTPUT_FILE, index=False)

    # Display summary.
    success_count = (
        df["extraction_status"] == "SUCCESS"
    ).sum()

    review_count = (
        df["extraction_status"] == "REVIEW_REQUIRED"
    ).sum()

    print("\n-----------------------------------")
    print("INVOICE EXTRACTION SUMMARY")
    print("-----------------------------------")

    print(f"Total invoices processed : {len(df)}")
    print(f"Successfully extracted   : {success_count}")
    print(f"Requires manual review   : {review_count}")

    print("\nOutput saved at:")
    print(OUTPUT_FILE)

    print("\nExtraction completed.")


# --------------------------------------------------
# 11. EXECUTION STARTS HERE
# --------------------------------------------------

if __name__ == "__main__":
    main()
