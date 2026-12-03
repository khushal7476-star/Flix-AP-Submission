
import fitz
import re
import json
from pathlib import Path

# 1. Locate and open the invoice
invoice_folder = Path("data/invoices")

pdf_files = sorted(invoice_folder.glob("*.pdf"))
invoice_path = pdf_files[0]

document = fitz.open(invoice_path)

# 2. Extract raw text
invoice_text = ""

for page in document:
    invoice_text += page.get_text()

document.close()


# 3. Extract individual fields using Regex

def extract_value(pattern, text):
    match = re.search(pattern, text, re.IGNORECASE)

    if match:
        return match.group(1).strip()

    return None


invoice_data = {

    "vendor_name": invoice_text.splitlines()[0].strip(),

    "invoice_number": extract_value(
        r"Invoice Number:\s*(\S+)", invoice_text
    ),

    "invoice_date": extract_value(
        r"Invoice Date:\s*(\d{4}-\d{2}-\d{2})", invoice_text
    ),

    "po_number": extract_value(
        r"PO Reference:\s*(\S+)", invoice_text
    ),

    "total_amount": extract_value(
    r"(?im)^\s*TOTAL\s*€?\s*([\d,]+\.\d{2})\s*$",
    invoice_text
),
    "currency": "EUR"
}


# 4. Convert total amount into a numeric value

if invoice_data["total_amount"]:
    invoice_data["total_amount"] = float(
        invoice_data["total_amount"].replace(",", "")
    )


# 5. Display structured invoice data

print("\n========== STRUCTURED INVOICE DATA ==========")

print(json.dumps(invoice_data, indent=4))

