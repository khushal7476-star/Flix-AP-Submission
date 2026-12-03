
import pandas as pd
import fitz
from pathlib import Path

# Project paths
DATA_DIR = Path("data")
INVOICE_DIR = DATA_DIR / "invoices"

# Read input files
vendors = pd.read_csv(DATA_DIR / "vendor_master.csv")
history = pd.read_csv(DATA_DIR / "historic_invoices.csv")

# 1. Vendor analysis
print("\n========== VENDOR ANALYSIS ==========")

print("Total vendors:", len(vendors))

print("\nVendor status:")
print(vendors["status"].value_counts())

print("\nInactive vendors:")
print(
    vendors.loc[
        vendors["status"].str.upper() == "INACTIVE",
        ["vendor_id", "vendor_name", "status"]
    ].to_string(index=False)
)

print("\nVendors requiring dual approval:")
print(
    vendors.loc[
        vendors["requires_dual_approval"] == True,
        ["vendor_id", "vendor_name", "spend_threshold_eur"]
    ].to_string(index=False)
)

print("\nApproved currencies:")
print(vendors["approved_currency"].value_counts())


# 2. Historical invoice analysis
print("\n========== HISTORICAL ANALYSIS ==========")

print("Total historical records:", len(history))

print("\nHistorical invoice statuses:")
print(history["status"].value_counts())

print("\nHistorical currencies:")
print(history["currency"].value_counts())

print("\nMissing values:")
print(history.isnull().sum())


# 3. PDF analysis
print("\n========== PDF ANALYSIS ==========")

pdf_files = list(INVOICE_DIR.glob("*.pdf"))

for pdf_file in pdf_files:

    document = fitz.open(pdf_file)

    total_text = ""

    for page in document:
        total_text += page.get_text()

    if len(total_text.strip()) > 50:
        pdf_type = "Digital PDF"
    else:
        pdf_type = "Possibly scanned PDF"

    print(
        pdf_file.name,
        "| Pages:", len(document),
        "| Type:", pdf_type,
        "| Extracted characters:", len(total_text)
    )

    document.close()

print("\nData profiling completed!")
