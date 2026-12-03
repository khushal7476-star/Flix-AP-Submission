FLIX Accounts Payable Intelligent Processing

1. Background

The FLIX Accounts Payable Intelligent Processing system is developed in Python.

This system takes a set of PDFs, extracts data from these, analyses the invoices, and performs vendor matching, business rule checking and duplicate invoice checking. It then compiles an exception report which can be analysed by management.

Whilst primarily a Python system, a local AI model is also used, in order to add intelligent analysis and vendor matching functionality.

As noted above, this system operates locally and does not utilise a cloud based AI.

2. Background

Poor manual AP processing can result in:

Duplicate invoices
Incomplete invoice data
Invoices for non-current or unauthorised vendors
Incorrectly matched vendors
Incorrect approvals pathways
Poor exception detection.

Therefore, this project aims to optimise AP processing. Further, it enhances business rule checking and improves analysis of the invoices needing further human intervention.

3. System design

This is a linear, batch driven system comprising:

Invoice input
Python data extraction
AI data extraction
AI enhanced vendor matching
Business rule checking
Duplicate check
Exception detection
Final AP register and management summary

4. Technologies

Technology Function

--- | ---

Python 3.12 Programming language
Pandas Data and CSV processing
PyMuPDF PDF text extraction
Ollama Local AI model execution
Qwen 2.5 1.5B AI data analysis
Regular Expressions Field data extraction
SequenceMatcher Vendor name matching
CSV Data input and output

5. System design

FLIX_AP/

│

├── data/

│ ├── invoices/

│ ├── vendor_master.csv

│ ├── historic_invoices.csv

│ └── data_dictionary.md

│

├── src/

│ ├── extract_all_invoices.py

│ ├── ai_extract_invoice.py

│ ├── compare_extractions.py

│ ├── match_ai_vendors.py

│ ├── validate_invoices.py

│ ├── detect_duplicates.py

│ └── process_exceptions.py

│

├── output/

│

├── main.py

├── README.md

└── .gitignore


6. AI functionality

A Qwen 2.5 1.5B AI model is run locally via Ollama.

The AI is utilised to:

A. Analyse invoice data

Given text data from invoices, the model will recognise:

Vendor

Invoice number
Date of issue
Purchase order number
Currency
Total invoice value.

Where the model does not know data, it is directed to return ‘null’ rather than fabricating data and in a JSON format.

B. Support vendor matching

Having analysed invoices, the extracted vendor name is then matched against the vendor master.

Vendor master and extracted data are both converted to standardised vendor names. String similarity matching is also conducted.

Matching can result in:

MATCHED_EXACT
MATCHED_FUZZY
REVIEW_REQUIRED

Where there is poor confidence in a match, no vendor will be allocated.

7. Business rule checking

Checks are made to ensure:

Vendors are listed within the master list.

Current vendors are highlighted.

Invoice currency is authorised for a given vendor.

Mandatory invoice data has been successfully extracted.

Purchase orders are verified.

EUR valued invoices are checked against a vendor specific EUR value limit.

Multi-approvals are recognised.

Duplicates are compared against both previous and current batches.

Note: Non-EUR invoices are not assessed against EUR value limits using fabricated exchange rates.

8. Duplicate checking

Duplicates are detected by:

Vendor
Standardised invoice number
Previous batches
Current batch

Due to the uncertainty around vendors for some invoices, these are highlighted for review as a reliable duplicate check cannot be reliably undertaken.

9. Exception detection

Exceptions can include:

VENDOR_NOT_FOUND
VENDOR_INACTIVE
MISSING_PO_NUMBER
DUPLICATE_INVOICE
DUPLICATE_CHECK_NOT_COMPLETED
EXTRACTION_FAILED_OR_INCOMPLETE
Invoices can either be:
READY_FOR_APPROVAL

Those that have successfully had data extracted, and then successfully passed business rule and duplicate checks.

OR

ON_HOLD

Those requiring further human analysis and/or amendment.

Multi-approvals and value approvals are pathways for invoice approvals, and are not in themselves exceptions.

Importantly, no automatic invoice approvals or payments are undertaken.

10. System installation and operation

Installation requirements

Python 3.12
Ollama
Qwen 2.5 1.5B AI model
Install Python libraries
powershell

pip install pandas pymupdf

Download AI model
powershell

ollama pull qwen2.5:1.5b
Run Ollama
powershell
ollama serve
Leave Ollama running.
Run the system
From the project root directory:

powershell

python main.py

The master file drives all the system components in turn and outputs final files.

11. Example output

There are 17 PDF invoices in the example analysis set.

Metric Value



Number of invoices processed 17
Ready for approval 14
On-hold 3
AI exact vendor matches 16
AI vendor matches requiring review 1
Duplicates 0
Current vendor invoices 1
Unknown vendor invoices 1
Missing PO numbers 1
Ready invoices requiring multi-approval 1

12. Output files

The following files are output to the output folder:

File Comment

extracted_invoices.csv Invoice data extracted by Python

ai_extracted_invoices.csv Invoice data extracted by AI

ai_vendor_match_results.csv AI supported vendor matches

ai_extraction_comparison.csv Comparison of Python and AI invoice data extractions

validated_invoices.csv Business rule checking results

duplicate_check_results.csv Duplicate checking results

final_ap_register.csv Summary AP processing information

management_summary.txt High level summary of processing

13. Constraints and planned improvements

Constraints

At present, PDF data extraction is only possible if text can be extracted from the PDF. There is as yet no provision for OCR for PDFs which are purely images.

Vendor matching is undertaken using string similarity. Where there is uncertainty about matches, human review is required.

Currently duplicate checking is based on standardised invoice numbers and vendors.

Although the system can produce data for approval pathways, it is not connected to a real approval and/or payment system.

Planned improvements

Addition of OCR for purely image PDFs.

Enhanced detection of near-duplicates.

Human assisted exception review.

Connection to ERP and AP systems.

searching for possibilities of integrating UiPath automation

Automatic generation of audit and processing information.

14. Management and governance

Uncertain and incorrect data is reviewed by humans.

AI generated data should not be considered definitive. Prior to labelling an invoice as ready for approval, financial and business rule checks are undertaken.

On-hold invoices are not part of the ready for approval group.

Project: FLIX Accounts Payable – intelligent processing

Technology: Python and local AI

Operation: Local batch operations.