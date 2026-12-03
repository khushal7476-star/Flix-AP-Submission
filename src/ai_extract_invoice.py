import csv
import json
import re
import urllib.request
from pathlib import Path

import fitz


BASE_DIR = Path(__file__).resolve().parent.parent
INVOICE_DIR = BASE_DIR / "data" / "invoices"
OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "ai_extracted_invoices.csv"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5:1.5b"


def extract_pdf_text(pdf_path):
    """Extract readable text from a PDF invoice."""

    text = ""

    with fitz.open(pdf_path) as document:
        for page in document:
            text += page.get_text() + "\n"

    return text.strip()


def ask_ai_to_extract_invoice_fields(invoice_text):
    """Ask the local AI model to extract structured invoice data."""

    prompt = f"""
You are an Accounts Payable invoice data extraction assistant.

Extract the following fields from the invoice text:

1. vendor_name
2. invoice_number
3. invoice_date
4. po_number
5. currency
6. total_amount

Rules:
- Return only valid JSON.
- Do not guess or invent missing values.
- If a field is missing, return null.
- Do not confuse the buyer/customer with the supplier.
- Extract the final invoice total, not an individual line-item amount.
- Return total_amount as a number without currency symbols or commas.
- Return currency as a three-letter currency code, such as EUR, GBP or CHF.
- Preserve the invoice number exactly as printed.
- If the PO number is blank or missing, return null.

Required JSON structure:
{{
    "vendor_name": null,
    "invoice_number": null,
    "invoice_date": null,
    "po_number": null,
    "currency": null,
    "total_amount": null
}}

INVOICE TEXT:
{invoice_text[:12000]}
"""

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0
        }
    }

    request_data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_URL,
        data=request_data,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=240) as response:
        result = json.loads(response.read().decode("utf-8"))

    ai_response = result["response"]

    return json.loads(ai_response)


def main():

    pdf_files = sorted(INVOICE_DIR.glob("*.pdf"))

    if not pdf_files:
        print("No PDF invoices found.")
        return


    test_files = pdf_files

    results = []

    for pdf_path in test_files:

        print(f"\nProcessing: {pdf_path.name}")

        try:
            invoice_text = extract_pdf_text(pdf_path)

            if not invoice_text:
                print("No readable text found in this PDF.")
                continue

            ai_data = ask_ai_to_extract_invoice_fields(invoice_text)

            ai_data["source_file"] = pdf_path.name
            results.append(ai_data)

            print("AI extraction completed:")
            print(json.dumps(ai_data, indent=4))

        except Exception as error:
            print(f"Error processing {pdf_path.name}: {error}")

    if results:

        fieldnames = [
            "source_file",
            "vendor_name",
            "invoice_number",
            "invoice_date",
            "po_number",
            "currency",
            "total_amount"
        ]

        with open(
            OUTPUT_FILE,
            "w",
            newline="",
            encoding="utf-8"
        ) as csv_file:

            writer = csv.DictWriter(
                csv_file,
                fieldnames=fieldnames
            )

            writer.writeheader()
            writer.writerows(results)

        print("\nAI extraction completed.")
        print(f"Results saved to: {OUTPUT_FILE}")

    else:
        print("\nNo invoice data was extracted.")


if __name__ == "__main__":
    main()