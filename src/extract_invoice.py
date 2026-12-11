import fitz
import re
import json
from pathlib import Path

invoice_folder = Path("data/invoices")

pdf_files = sorted(invoice_folder.glob("*.pdf"))
invoice_path = pdf_files[0]

document = fitz.open(invoice_path)

invoice_text = ""

for page in document:
    invoice_text += page.get_text()

document.close()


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


if invoice_data["total_amount"]:
    invoice_data["total_amount"] = float(
        invoice_data["total_amount"].replace(",", "")
    )


print("\n========== STRUCTURED INVOICE DATA ==========")

print(json.dumps(invoice_data, indent=4))